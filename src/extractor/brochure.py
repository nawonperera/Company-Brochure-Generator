import json
from typing import Any, Literal
from openai import AsyncOpenAI
from pydantic import BaseModel
from config import settings
from extractor.validator import VerifiedCompanyProfile

BrochureTone = Literal["professional", "humorous", "concise"] #Literal means a variable can only accept specific, predefined values, preventing other values from being used.

TONE_INSTRUCTIONS: dict[BrochureTone, str] = {
    "professional": "Write in a clear, polished, trustworthy corporate tone suitable for customers and investors.",
    "humorous": "Write in a witty, entertaining, lightly humorous tone while keeping every factual claim accurate.",
    "concise": "Write a crisp, scannable executive summary brochure using tight bullet points.",
}

_client = AsyncOpenAI(
    api_key=settings.GOOGLE_API_KEY,
    base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
)


class BrochureResult(BaseModel):
    company_name: str
    tone: BrochureTone
    markdown: str


def _clean_unverified_prefix(value: str) -> str:
    return value.removeprefix("[UNVERIFIED] ").strip()


def build_verified_facts(profile: VerifiedCompanyProfile) -> dict[str, Any]:
    """Keep only verified claims from VerifiedCompanyProfile so brochures never repeat hallucinations."""
    verified_products: list[dict[str, str | None]] = []
    for product in profile.core_products:
        name_field = product.get("name") or {}
        if not name_field.get("verified"):
            continue
        price_field = product.get("price")
        verified_price = (price_field.get("value") if isinstance(price_field, dict) and price_field.get("verified") else None)
        verified_products.append(
            {
                "name": name_field["value"],
                "description": product.get("description", ""),
                "price": verified_price,
            }
        )

    verified_leaders: list[dict[str, str]] = []
    for leader in profile.leadership_team:
        name_field = leader.get("name") or {}
        if not name_field.get("verified"):
            continue
        verified_leaders.append(
            {
                "name": name_field["value"],
                "role": leader.get("role", ""),
            }
        )

    return {
        "company_name": _clean_unverified_prefix(profile.company_name.value),
        "company_name_verified": profile.company_name.verified,
        "summary": profile.summary,
        "core_products": verified_products,
        "leadership_team": verified_leaders,
    }


def _strip_code_fences(text: str) -> str:
    stripped = text.strip()
    if stripped.startswith("```"):
        lines = stripped.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        return "\n".join(lines).strip()
    return stripped


async def generate_brochure(profile: VerifiedCompanyProfile,tone: BrochureTone = "professional") -> BrochureResult:
    """Generate a Markdown company brochure grounded strictly in verified profile facts."""
    facts = build_verified_facts(profile)
    tone_instruction = TONE_INSTRUCTIONS[tone]

    response = await _client.chat.completions.create(
        model=settings.GOOGLE_MODEL,
        messages=[
            {
                "role": "system",
                "content": (
                    "You are a company brochure writer. "
                    f"{tone_instruction} "
                    "Use ONLY the verified facts provided in JSON. "
                    "Do not invent products, prices, people, or statistics. "
                    "If a section like leadership or pricing has no entries, omit that section. "
                    "Respond in clean Markdown without wrapping the output in code blocks."
                ),
            },
            {
                "role": "user",
                "content": (
                    "Create a structured Markdown brochure (Overview, Products & Services, "
                    "and Leadership if present) from these verified company facts:\n\n"
                    f"{json.dumps(facts, indent=2)}"
                ),
            },
        ],
    )

    raw_markdown = response.choices[0].message.content or ""
    return BrochureResult(
        company_name=facts["company_name"],
        tone=tone,
        markdown=_strip_code_fences(raw_markdown),
    )
