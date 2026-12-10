from extractor.ai_parser import CompanyProfile, LeadershipMember, ProductItem
from extractor.validator import verify_profile


def test_verify_profile_flags_hallucinations() -> None:
    raw = (
        "Acme Corp builds WidgetX starting at $50/mo. Leadership: Kamal Karunathilake."
    )
    profile = CompanyProfile(
        company_name="Acme Corp",
        summary="Builds WidgetX.",
        core_products=[
            ProductItem(name="WidgetX", description="Main product", price="$50/mo"),
            ProductItem(name="GhostApp", description="Invented", price="$999"),
        ],
        leadership_team=[LeadershipMember(name="Kamal Karunathilake", role="CEO")],
    )

    result = verify_profile(profile, raw)
    assert result.company_name.verified is True
    assert result.core_products[0]["price"]["verified"] is True
    assert result.core_products[1]["name"]["verified"] is False
    assert "[UNVERIFIED]" in result.core_products[1]["name"]["value"]
