from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel
from extractor.ai_parser import extract_profile
from extractor.crawler import crawl,extract_visible_text, fetch_rendered, fetch_static, validate_public_url
from extractor.validator import VerifiedCompanyProfile, verify_profile
from extractor.comparator import ComparisonMatrix, compare_companies
from fastapi.middleware.cors import CORSMiddleware
import json
import re
from collections.abc import AsyncGenerator
from fastapi.middleware.cors import CORSMiddleware
from extractor.brochure import BrochureResult, BrochureTone, generate_brochure
from extractor.comparator import ComparisonMatrix, compare_companies


app = FastAPI(title="Web Intelligence Extractor")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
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
async def create_brochure_from_profile(req: BrochureFromProfileRequest) -> BrochureResult:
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
async def stream_extract(url: str = Query(...)) -> StreamingResponse: #Query(...) → Tells FastAPI this value must come from the URL query parameters. (...) → Required parameter. The user must provide it.

    async def event_generator() -> AsyncGenerator[str, None]:
        try:
            yield _sse_event("scanning", f"Validating and fetching {url}...")
            safe_url = validate_public_url(url)
            html = await fetch_static(safe_url)
            text = extract_visible_text(html)

            if len(text) < 300:
                yield _sse_event("rendering_js", "Page looks dynamic; launching headless Chromium...")
                rendered_html = await fetch_rendered(safe_url)
                rendered_text = extract_visible_text(rendered_html)
                if len(rendered_text) > len(text):
                    text = rendered_text

            yield _sse_event("extracting", "Extracting structured CompanyProfile with AI...")
            profile = await extract_profile(text)

            yield _sse_event("verifying", "Cross-checking claims and attaching citations...")
            verified = verify_profile(profile, text)

            yield _sse_event("done", "Extraction complete.", verified.model_dump())
        except Exception as exc:
            yield _sse_event("error", str(exc))

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )