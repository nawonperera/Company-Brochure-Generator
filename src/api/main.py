from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from extractor.ai_parser import extract_profile
from extractor.crawler import crawl
from extractor.validator import VerifiedCompanyProfile, verify_profile

app = FastAPI(title="Web Intelligence Extractor")


class ExtractRequest(BaseModel):
    url: str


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
