import json
import re
from collections.abc import AsyncGenerator
from urllib.parse import urlparse

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel

from config import settings
from extractor.ai_parser import extract_profile
from extractor.brochure import BrochureResult, BrochureTone, generate_brochure
from extractor.comparator import ComparisonMatrix, compare_companies
from extractor.crawler import (MIN_TEXT_LENGTH, combine_page_texts, crawl,
                               extract_relevant_links, extract_visible_text,
                               fetch_rendered, fetch_static, fetch_subpages,
                               validate_public_url)
from extractor.validator import VerifiedCompanyProfile, verify_profile

app = FastAPI(title="Web Intelligence Extractor")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _sse_event(stage: str, detail: str, data: dict | None = None) -> str:
    payload = {"stage": stage, "detail": detail, "data": data}
    return f"data: {json.dumps(payload)}\n\n"


class ExtractRequest(BaseModel):
    url: str


class CompareRequest(BaseModel):
    url_a: str
    url_b: str


class BrochureRequest(BaseModel):
    url: str
    tone: BrochureTone = "professional"


class BrochureFromProfileRequest(BaseModel):
    profile: VerifiedCompanyProfile
    tone: BrochureTone = "professional"


def _safe_filename(company_name: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9_-]+", "-", company_name.strip().lower()).strip("-")
    return f"{slug or 'company'}-brochure.md"


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/extract", response_model=VerifiedCompanyProfile)
async def extract_company(req: ExtractRequest) -> VerifiedCompanyProfile:
    try:
        raw_text = await crawl(req.url)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    profile = await extract_profile(raw_text)
    return verify_profile(profile, raw_text)


@app.post("/compare", response_model=ComparisonMatrix)
async def compare_two_companies(req: CompareRequest) -> ComparisonMatrix:
    try:
        return await compare_companies(req.url_a, req.url_b)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/brochure", response_model=BrochureResult)
async def create_brochure(req: BrochureRequest) -> BrochureResult:
    try:
        raw_text = await crawl(req.url)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    profile = await extract_profile(raw_text)
    verified = verify_profile(profile, raw_text)
    return await generate_brochure(verified, tone=req.tone)


@app.post("/brochure/from-profile", response_model=BrochureResult)
async def create_brochure_from_profile(
    req: BrochureFromProfileRequest,
) -> BrochureResult:
    return await generate_brochure(req.profile, tone=req.tone)


@app.post("/brochure/export")
async def export_brochure_markdown(req: BrochureRequest) -> Response:
    result = await create_brochure(req)
    filename = _safe_filename(result.company_name)
    return Response(
        content=result.markdown,
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.get("/extract/stream")
async def stream_extract(
    url: str = Query(...),
) -> (
    StreamingResponse
):  # Query(...) → Tells FastAPI this value must come from the URL query parameters. (...) → Required parameter. The user must provide it.

    async def event_generator() -> AsyncGenerator[str, None]:
        try:
            yield _sse_event("scanning", f"Validating and fetching {url}...")
            safe_url = validate_public_url(url)
            html = await fetch_static(safe_url)
            text = extract_visible_text(html)

            if len(text) < MIN_TEXT_LENGTH:
                yield _sse_event(
                    "rendering_js", "Page looks dynamic; launching headless Chromium..."
                )
                rendered_html = await fetch_rendered(safe_url)
                rendered_text = extract_visible_text(rendered_html)
                if len(rendered_text) > len(text):
                    html = rendered_html
                    text = rendered_text

            yield _sse_event(
                "discovering",
                "Scanning for relevant subpages (About, Products, Pricing, Careers)...",
            )
            sub_urls = extract_relevant_links(html, safe_url)
            if sub_urls:
                paths = ", ".join(urlparse(u).path or "/" for u in sub_urls)
                yield _sse_event(
                    "crawling_subpages",
                    f"Fetching {len(sub_urls)} subpage(s): {paths}...",
                )
                subpages = await fetch_subpages(sub_urls)
            else:
                yield _sse_event(
                    "crawling_subpages",
                    "No additional subpages found; analyzing landing page.",
                )
                subpages = []

            combined_text = combine_page_texts([(safe_url, text), *subpages])
            page_count = 1 + len(subpages)

            yield _sse_event(
                "extracting",
                f"Extracting structured CompanyProfile from {page_count} page(s) ({len(combined_text):,} chars)...",
            )
            profile = await extract_profile(combined_text)

            yield _sse_event(
                "verifying",
                "Cross-checking claims against crawled text and attaching citations...",
            )
            verified = verify_profile(profile, combined_text)

            yield _sse_event(
                "done",
                f"Extraction complete ({page_count} page(s) analyzed).",
                verified.model_dump(),
            )
        except Exception as exc:
            yield _sse_event("error", str(exc))

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
