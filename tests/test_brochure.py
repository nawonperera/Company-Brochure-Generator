from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from extractor import brochure
from extractor.validator import VerifiedCompanyProfile, VerifiedField


def _sample_verified_profile() -> VerifiedCompanyProfile:
    return VerifiedCompanyProfile(
        company_name=VerifiedField(
            value="Acme Corp",
            verified=True,
            citation="Acme Corp builds WidgetX starting at $50/mo.",
        ),
        summary="Acme Corp builds WidgetX for modern teams.",
        core_products=[
            {
                "name": {
                    "value": "WidgetX",
                    "verified": True,
                    "citation": "builds WidgetX",
                },
                "description": "Main product",
                "price": {
                    "value": "$50/mo",
                    "verified": True,
                    "citation": "starting at $50/mo",
                },
            },
            {
                "name": {
                    "value": "RealNoPrice",
                    "verified": True,
                    "citation": "RealNoPrice",
                },
                "description": "Second product",
                "price": {
                    "value": "[UNVERIFIED] $999",
                    "verified": False,
                    "citation": None,
                },
            },
            {
                "name": {
                    "value": "[UNVERIFIED] GhostApp",
                    "verified": False,
                    "citation": None,
                },
                "description": "Invented product",
                "price": None,
            },
        ],
        leadership_team=[
            {
                "name": {
                    "value": "Jane Doe",
                    "verified": True,
                    "citation": "CEO Jane Doe",
                },
                "role": "CEO",
            },
            {
                "name": {
                    "value": "[UNVERIFIED] Fake Person",
                    "verified": False,
                    "citation": None,
                },
                "role": "CTO",
            },
        ],
    )


def test_build_verified_facts_filters_unverified_claims() -> None:
    profile = _sample_verified_profile()
    profile.tagline = VerifiedField(
        value="Automate everything", verified=True, citation="Automate everything"
    )
    profile.key_capabilities = [
        VerifiedField(value="Fast setup", verified=True, citation="Fast setup"),
        VerifiedField(value="[UNVERIFIED] Quantum AI", verified=False, citation=None),
    ]
    profile.target_audience = [
        VerifiedField(value="Modern teams", verified=True, citation="modern teams"),
    ]
    profile.use_cases = [
        VerifiedField(
            value="Workflow automation", verified=True, citation="Workflow automation"
        ),
    ]
    profile.pricing_summary = "Starts at $50/mo."
    profile.company_culture_and_careers = "Remote-first engineering culture."

    facts = brochure.build_verified_facts(profile)

    assert facts["company_name"] == "Acme Corp"
    assert facts["tagline"] == "Automate everything"
    assert [p["name"] for p in facts["core_products"]] == ["WidgetX", "RealNoPrice"]
    assert facts["core_products"][0]["price"] == "$50/mo"
    assert facts["core_products"][1]["price"] is None
    assert facts["key_capabilities"] == ["Fast setup"]
    assert facts["target_audience"] == ["Modern teams"]
    assert facts["use_cases"] == ["Workflow automation"]
    assert facts["pricing_summary"] == "Starts at $50/mo."
    assert facts["company_culture_and_careers"] == "Remote-first engineering culture."
    assert facts["leadership_team"] == [{"name": "Jane Doe", "role": "CEO"}]


def test_strip_code_fences_removes_markdown_wrapper() -> None:
    wrapped = "```markdown\n# Acme Corp\n\nGreat products.\n```"
    assert brochure._strip_code_fences(wrapped) == "# Acme Corp\n\nGreat products."


"""==Notes==
        @pytest.mark.asyncio is a decorator from the pytest-asyncio  
        plugin.
        It tells pytest that the test function is asynchronous       
        (defined
        with `async def`) and should be run inside an asyncio event  
        loop,
        allowing you to use `await` inside your test.
"""
"""==Notes==
    `monkeypatch: pytest.MonkeyPatch` is a built-in pytest fixture   
    passed into the test function, with a type annotation.           
    - `monkeypatch` lets you safely replace or modify functions,     
    attributes, environment variables, or dictionary items during a  
    test (for example, faking an API call), and automatically        
    restores them after the test finishes.
    - `pytest.MonkeyPatch` is the type hint for IDE autocomplete and 
    static type checkers.
    """
@pytest.mark.asyncio
async def test_generate_brochure_returns_clean_markdown(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_response = SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(
                    content="```markdown\n# Acme Corp\n\n## Overview\nBuilds WidgetX.\n```"
                )
            )
        ]
    )
    mock_create = AsyncMock(return_value=fake_response)
    monkeypatch.setattr(brochure._client.chat.completions, "create", mock_create)

    result = await brochure.generate_brochure(
        _sample_verified_profile(), tone="concise"
    )

    assert result.company_name == "Acme Corp"
    assert result.tone == "concise"
    assert result.markdown == "# Acme Corp\n\n## Overview\nBuilds WidgetX."
    mock_create.assert_awaited_once()
