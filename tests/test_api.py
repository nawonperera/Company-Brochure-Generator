from unittest.mock import AsyncMock

import httpx
import pytest

from api import main as api_main
from config import Settings
from extractor.ai_parser import CompanyProfile
from extractor.brochure import BrochureResult
from extractor.validator import VerifiedCompanyProfile, VerifiedField


def _sample_verified() -> VerifiedCompanyProfile:
    return VerifiedCompanyProfile(
        company_name=VerifiedField(
            value="Acme Corp", verified=True, citation="Acme Corp"
        ),
        summary="Acme Corp builds WidgetX.",
        core_products=[],
        leadership_team=[],
    )


@pytest.mark.asyncio
async def test_post_brochure_returns_json(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        api_main, "crawl", AsyncMock(return_value="Acme Corp builds WidgetX.")
    )
    monkeypatch.setattr(
        api_main,
        "extract_profile",
        AsyncMock(
            return_value=CompanyProfile(
                company_name="Acme Corp", summary="Acme Corp builds WidgetX."
            )
        ),
    )
    monkeypatch.setattr(
        api_main,
        "generate_brochure",
        AsyncMock(
            return_value=BrochureResult(
                company_name="Acme Corp",
                tone="concise",
                markdown="# Acme Corp\n\nBuilds WidgetX.",
            )
        ),
    )

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=api_main.app),
        base_url="http://test",
    ) as client:
        response = await client.post(
            "/brochure",
            json={"url": "https://example.com", "tone": "concise"},
        )

    assert response.status_code == 200
    assert response.json() == {
        "company_name": "Acme Corp",
        "tone": "concise",
        "markdown": "# Acme Corp\n\nBuilds WidgetX.",
    }


@pytest.mark.asyncio
async def test_post_brochure_blocks_unsafe_url() -> None:
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=api_main.app),
        base_url="http://test",
    ) as client:
        response = await client.post(
            "/brochure",
            json={"url": "http://127.0.0.1:8000", "tone": "professional"},
        )

    assert response.status_code == 400


@pytest.mark.asyncio
async def test_post_brochure_from_profile_skips_crawl(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    mock_crawl = AsyncMock()
    monkeypatch.setattr(api_main, "crawl", mock_crawl)
    monkeypatch.setattr(
        api_main,
        "generate_brochure",
        AsyncMock(
            return_value=BrochureResult(
                company_name="Acme Corp",
                tone="humorous",
                markdown="# Acme Corp\n\nWitty brochure.",
            )
        ),
    )

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=api_main.app),
        base_url="http://test",
    ) as client:
        response = await client.post(
            "/brochure/from-profile",
            json={"profile": _sample_verified().model_dump(), "tone": "humorous"},
        )

    assert response.status_code == 200
    assert response.json()["tone"] == "humorous"
    mock_crawl.assert_not_awaited()


@pytest.mark.asyncio
async def test_post_brochure_export_returns_markdown_file(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        api_main, "crawl", AsyncMock(return_value="Acme Corp builds WidgetX.")
    )
    monkeypatch.setattr(
        api_main,
        "extract_profile",
        AsyncMock(
            return_value=CompanyProfile(
                company_name="Acme Corp", summary="Acme Corp builds WidgetX."
            )
        ),
    )
    monkeypatch.setattr(
        api_main,
        "generate_brochure",
        AsyncMock(
            return_value=BrochureResult(
                company_name="Acme Corp",
                tone="professional",
                markdown="# Acme Corp\n\n## Overview\nBuilds WidgetX.",
            )
        ),
    )

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=api_main.app),
        base_url="http://test",
    ) as client:
        response = await client.post(
            "/brochure/export",
            json={"url": "https://example.com", "tone": "professional"},
        )

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/markdown")
    assert (
        response.headers["content-disposition"]
        == 'attachment; filename="acme-corp-brochure.md"'
    )
    assert response.text == "# Acme Corp\n\n## Overview\nBuilds WidgetX."


@pytest.mark.asyncio
async def test_health_endpoint_returns_ok() -> None:
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=api_main.app),
        base_url="http://test",
    ) as client:
        response = await client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_settings_parses_cors_origins() -> None:
    s = Settings(
        GOOGLE_API_KEY="test-key",  # pyright: ignore[reportCallIssue]
        CORS_ORIGINS="https://app.example.com, https://www.example.com ",
    )
    assert s.cors_origins_list == ["https://app.example.com", "https://www.example.com"]
