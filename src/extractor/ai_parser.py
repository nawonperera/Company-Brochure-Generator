import instructor
from openai import AsyncOpenAI
from pydantic import BaseModel, Field

from config import settings


class ProductItem(BaseModel):
    name: str = Field(description="Exact name of the product or service from the text")
    description: str = Field(
        description="Clear 1-2 sentence summary grounded in the source text"
    )
    price: str | None = Field(
        default=None,
        description="Exact price string if stated in text (e.g. '$50/mo'), else null",
    )


class LeadershipMember(BaseModel):
    name: str = Field(description="Full name of the leader")
    role: str = Field(description="Exact title or role if stated")


class CompanyProfile(BaseModel):
    company_name: str = Field(description="Exact company name as written in the text")
    tagline: str | None = Field(
        default=None,
        description="Exact short tagline or positioning headline if stated, else null",
    )
    summary: str = Field(
        description="3-4 sentence executive overview grounded strictly in the crawled pages"
    )
    core_products: list[ProductItem] = Field(default_factory=list)
    key_capabilities: list[str] = Field(
        default_factory=list,
        description="Key product capabilities, features, or differentiators copied closely from the text",
    )
    target_audience: list[str] = Field(
        default_factory=list,
        description="Customer segments, industries, or user groups explicitly mentioned",
    )
    use_cases: list[str] = Field(
        default_factory=list,
        description="Concrete workflows or use cases mentioned in the text",
    )
    pricing_summary: str | None = Field(
        default=None,
        description="Summary of pricing tiers, free plans, or enterprise options if stated, else null",
    )
    leadership_team: list[LeadershipMember] = Field(default_factory=list)
    company_culture_and_careers: str | None = Field(
        default=None,
        description="Company mission, values, or hiring/careers highlights if stated, else null",
    )


_client = instructor.from_openai(
    AsyncOpenAI(
        api_key=settings.GOOGLE_API_KEY,
        base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
    )
)


async def extract_profile(raw_text: str) -> CompanyProfile:
    """Extract a validated CompanyProfile from crawled website text."""
    trimmed_text = raw_text[:45000]
    return await _client.chat.completions.create(
        model=settings.GOOGLE_MODEL,
        response_model=CompanyProfile,
        messages=[
            {
                "role": "system",
                "content": (
                    "Extract thorough company intelligence strictly from the provided crawled pages. "
                    "Never invent prices, products, people, or claims. "
                    "For company_name, product names, prices, leader names, target_audience, "
                    "key_capabilities, and use_cases, use exact phrases from the text whenever possible."
                ),
            },
            {"role": "user", "content": trimmed_text},
        ],
    )
