# Web Intelligence Extractor & Company Brochure Generator

An AI powered full stack application that crawls company websites (including JavaScript SPAs and key subpages), extracts structured company intelligence, deterministically verifies claims against source text with citations, compares competitors, and generates grounded Markdown brochures.

## Features

- **SSRF Safe Hybrid Multi-Page Crawler (`src/extractor/crawler.py`)**: Validates public HTTP(S) URLs and redirects against private/internal IPs, fetches static HTML with `httpx`, falls back to headless Chromium (`playwright`) for dynamic SPAs, and concurrently crawls up to 4 relevant same-domain subpages (About, Products, Pricing, Careers).
- **Structured AI Extraction (`src/extractor/ai_parser.py`)**: Uses `instructor` + `AsyncOpenAI` (configured for Google's Gemini OpenAI-compatible endpoint) and Pydantic (`CompanyProfile`) to extract products, pricing, capabilities, target audience, use cases, leadership, and culture highlights.
- **Deterministic Citation Verifier (`src/extractor/validator.py`)**: Cross-checks extracted claims against the crawled source text, attaching verbatim context snippets (`citation`) or marking missing claims `[UNVERIFIED]`.
- **Verified Markdown Brochure Generator (`src/extractor/brochure.py`)**: Drops `[UNVERIFIED]` items before writing structured Markdown brochures in `professional`, `humorous`, or `concise` tones.
- **Competitor Comparison (`src/extractor/comparator.py`)**: Crawls, extracts, and verifies two company URLs concurrently into a `ComparisonMatrix` (`POST /compare`).
- **Real-Time Streaming UI (`frontend/app/page.tsx`)**: Next.js interface streaming live Server-Sent Events (`GET /extract/stream`), generating brochures via `/brochure/from-profile`, toggling **Preview / Raw Markdown**, copying to clipboard, and exporting `.md` files.
- **Docker & Cloud Ready**: Separate production Dockerfiles for the FastAPI + Playwright backend and Next.js frontend, wired together with `docker-compose.yml`.

## Tech Stack

- **Backend**: Python `>=3.14`, `uv`, FastAPI, Uvicorn, Pydantic Settings, `httpx`, BeautifulSoup4, Playwright, `instructor`, `openai` (Gemini endpoint)
- **Frontend**: Next.js `16.5`, React `19`, TypeScript, Tailwind CSS `4`
- **Testing**: `pytest`, `pytest-asyncio`
- **Containers**: Docker, Docker Compose

## Project Structure

```text
.
├── src/
│   ├── config.py                  # Pydantic Settings (.env + env var config)
│   ├── api/
│   │   └── main.py                # FastAPI routes & SSE streaming endpoint
│   └── extractor/
│       ├── crawler.py             # SSRF validation, httpx/Playwright hybrid + subpage crawler
│       ├── ai_parser.py           # Structured CompanyProfile extraction via instructor
│       ├── validator.py           # Deterministic citation verification engine
│       ├── brochure.py            # Verified-facts Markdown brochure generator
│       └── comparator.py          # Concurrent two-company ComparisonMatrix builder
├── frontend/
│   ├── app/
│   │   ├── layout.tsx             # Root Next.js layout
│   │   ├── page.tsx               # Streaming extractor & brochure preview/export UI
│   │   └── globals.css            # Tailwind CSS styles
│   ├── Dockerfile                 # Multi-stage Next.js production image
│   └── package.json
├── tests/
│   ├── test_api.py                # FastAPI endpoint & settings tests
│   ├── test_brochure.py           # Brochure filtering & generation tests
│   ├── test_crawler.py            # SSRF, HTML cleaning, & subpage link ranking tests
│   └── test_validator.py          # Citation verification tests
├── legacy/                        # Original notebook & prototype scraper
├── Dockerfile                     # Backend Python 3.14 + Playwright image
├── docker-compose.yml             # Runs api (8000) + frontend (3000) together
├── pyproject.toml                 # Python dependencies, pyright & pytest config
└── .env.example                   # Environment variable template
```

## Setup & Local Development

### 1. Configure environment variables

Copy `.env.example` to `.env` and add your Gemini API key:

```env
GOOGLE_API_KEY=YOUR_GEMINI_API_KEY
GOOGLE_MODEL=gemini-3.5-flash-lite
CORS_ORIGINS=http://localhost:3000,http://127.0.0.1:3000
```

### 2. Run the Backend (FastAPI)

```powershell
uv sync
uv run playwright install chromium
$env:PYTHONPATH = "src"
uv run uvicorn api.main:app --reload --port 8000
```

Interactive API docs are available at `http://127.0.0.1:8000/docs`.

### 3. Run the Frontend (Next.js)

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:3000`.

## Running with Docker Compose

Run both the backend (`http://localhost:8000`) and frontend (`http://localhost:3000`) in containers:

```powershell
docker compose up --build
```

Stop and remove the containers:

```powershell
docker compose down
```

## API Endpoints

| Method | Path | Description |
| :--- | :--- | :--- |
| `GET` | `/health` | Health check (`{"status": "ok"}`) |
| `GET` | `/extract/stream?url=...` | SSE stream of crawl, extract, and verify stages |
| `POST` | `/extract` | Extract and verify a `VerifiedCompanyProfile` from `{"url": "..."}` |
| `POST` | `/compare` | Compare `{"url_a": "...", "url_b": "..."}` into a `ComparisonMatrix` |
| `POST` | `/brochure` | Crawl, verify, and generate a `BrochureResult` JSON from `{"url": "...", "tone": "..."}` |
| `POST` | `/brochure/from-profile` | Generate a brochure directly from an existing `VerifiedCompanyProfile` |
| `POST` | `/brochure/export` | Same as `/brochure`, returning a downloadable `.md` attachment |

## Running Tests & Checks

```powershell
# Backend tests
uv run pytest -v

# Frontend lint & production build
cd frontend
npm run lint
npm run build
```
