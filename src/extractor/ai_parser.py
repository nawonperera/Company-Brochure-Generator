import instructor
from openai import AsyncOpenAI
from pydantic import BaseModel, Field
from config import settings


class ProductItem(BaseModel):
    name: str = Field(description="Exact name of the product or service")
    description: str = Field(description="Short summary grounded in the source text")
    price: str | None = Field(
        default=None,
        description="Exact price string if stated in text (e.g. '$50/mo'), else null",
    )


class LeadershipMember(BaseModel):
    name: str = Field(description="Full name of the leader")
    role: str = Field(description="Exact title or role if stated")


class CompanyProfile(BaseModel):
    company_name: str
    summary: str = Field(description="1-2 sentence overview based strictly on text")
    core_products: list[ProductItem] = Field(default_factory=list)
    leadership_team: list[LeadershipMember] = Field(default_factory=list)


_client = instructor.from_openai(
    AsyncOpenAI(
        api_key=settings.GOOGLE_API_KEY,
        base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
    )
)


async def extract_profile(raw_text: str) -> CompanyProfile:
    """Extract a validated CompanyProfile from crawled website text."""
    trimmed_text = raw_text[:15000]
    return await _client.chat.completions.create(
        model=settings.GOOGLE_MODEL,
        response_model=CompanyProfile,
        messages=[
            {
                "role": "system",
                "content": (
                    "Extract company intelligence strictly from the provided text. "
                    "Never invent prices, products, or people."
                ),
            },
            {"role": "user", "content": trimmed_text},
        ],
    )
