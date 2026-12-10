import re

from pydantic import BaseModel, Field

from extractor.ai_parser import CompanyProfile


class VerifiedField(BaseModel):
    value: str
    verified: bool
    citation: str | None = None


class VerifiedCompanyProfile(BaseModel):
    company_name: VerifiedField
    tagline: VerifiedField | None = None
    summary: str
    core_products: list[dict] = Field(default_factory=list)
    key_capabilities: list[VerifiedField] = Field(default_factory=list)
    target_audience: list[VerifiedField] = Field(default_factory=list)
    use_cases: list[VerifiedField] = Field(default_factory=list)
    pricing_summary: str | None = None
    leadership_team: list[dict] = Field(default_factory=list)
    company_culture_and_careers: str | None = None


def find_citation(claim: str, raw_text: str, window: int = 60) -> str | None:
    """Find claim in raw_text (ignoring case/extra whitespace) and return snippet."""
    words = claim.split()
    if not words:
        return None

    pattern = r"\s+".join(re.escape(word) for word in words)
    match = re.search(pattern, raw_text, flags=re.IGNORECASE)
    if not match:
        return None

    start = max(0, match.start() - window)
    end = min(len(raw_text), match.end() + window)
    return raw_text[start:end].replace("\n", " ").strip()


def _verify_value(value: str, raw_text: str) -> VerifiedField:
    citation = find_citation(value, raw_text)
    if citation:
        return VerifiedField(value=value, verified=True, citation=citation)
    return VerifiedField(value=f"[UNVERIFIED] {value}", verified=False, citation=None)


def verify_profile(profile: CompanyProfile, raw_text: str) -> VerifiedCompanyProfile:
    """Cross-check extracted fields against raw_text and attach citations."""
    verified_products = []
    for product in profile.core_products:
        name_check = _verify_value(product.name, raw_text)
        price_check = _verify_value(product.price, raw_text) if product.price else None
        verified_products.append(
            {
                "name": name_check.model_dump(),
                "description": product.description,
                "price": price_check.model_dump() if price_check else None,
            }
        )

    verified_leaders = []
    for leader in profile.leadership_team:
        name_check = _verify_value(leader.name, raw_text)
        verified_leaders.append(
            {
                "name": name_check.model_dump(),
                "role": leader.role,
            }
        )

    return VerifiedCompanyProfile(
        company_name=_verify_value(profile.company_name, raw_text),
        tagline=_verify_value(profile.tagline, raw_text) if profile.tagline else None,
        summary=profile.summary,
        core_products=verified_products,
        key_capabilities=[
            _verify_value(item, raw_text) for item in profile.key_capabilities
        ],
        target_audience=[
            _verify_value(item, raw_text) for item in profile.target_audience
        ],
        use_cases=[_verify_value(item, raw_text) for item in profile.use_cases],
        pricing_summary=profile.pricing_summary,
        leadership_team=verified_leaders,
        company_culture_and_careers=profile.company_culture_and_careers,
    )
