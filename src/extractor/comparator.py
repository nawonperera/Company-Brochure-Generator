import asyncio
import json

import instructor
from openai import AsyncOpenAI
from pydantic import BaseModel, Field

from config import settings
from extractor.ai_parser import extract_profile
from extractor.crawler import crawl
from extractor.validator import VerifiedCompanyProfile, verify_profile


class FeatureComparison(BaseModel):
    dimension: str = Field(
        description="Category compared, e.g. Pricing, Target Audience, Core Strength"
    )
    company_a_summary: str
    company_b_summary: str


class ComparisonMatrix(BaseModel):
    company_a_name: str
    company_b_name: str
    comparison_rows: list[FeatureComparison]
    key_differentiator: str = Field(
        description="Main strategic difference grounded in the two profiles"
    )


_client = instructor.from_openai(
    AsyncOpenAI(
        api_key=settings.GOOGLE_API_KEY,
        base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
    )
)


async def _extract_and_verify(url: str) -> VerifiedCompanyProfile:
    raw_text = await crawl(url)
    profile = await extract_profile(raw_text)
    return verify_profile(profile, raw_text)


async def compare_companies(url_a: str, url_b: str) -> ComparisonMatrix:
    """Crawl, extract, and verify two sites concurrently, then diff them."""
    profile_a, profile_b = await asyncio.gather(
        _extract_and_verify(url_a),
        _extract_and_verify(url_b),
    )

    payload = json.dumps(
        {
            "company_a": profile_a.model_dump(),
            "company_b": profile_b.model_dump(),
        },
        indent=2,
    )

    return await _client.chat.completions.create(
        model=settings.GOOGLE_MODEL,
        response_model=ComparisonMatrix,
        messages=[
            {
                "role": "system",
                "content": (
                    "Compare Company A and Company B strictly using the two verified JSON profiles. "
                    "If a field is marked [UNVERIFIED], explicitly note that it is unverified."
                ),
            },
            {"role": "user", "content": payload},
        ],
    )
