# Company Brochure Generator

An AI-powered tool that scrapes a company's website, automatically identifies relevant pages (such as About, Careers, and Company info), and generates a structured Markdown brochure using OpenAI.

## Features

- **Automated Web Scraping**: Extracts text content and hyperlinks from target company URLs (`scraper.py`).
- **Smart Link Selection**: Uses an LLM with JSON mode to filter and select relevant subpages while ignoring irrelevant links (e.g., Privacy Policy, Terms of Service).
- **Streaming Brochure Generation**: Synthesizes landing page and subpage content into a company brochure in Markdown, with support for live token streaming in Jupyter.

## Tech Stack

- **Python** (`>=3.14`)
- **uv** for dependency and environment management
- **OpenAI API** (`openai`)
- **BeautifulSoup4** & **Requests** for HTML parsing and fetching
- **python-dotenv** for environment configuration

## Project Structure

```text
.
├── Company_Brochure_Generator.ipynb   # Interactive workflow & streaming brochure generator
├── scraper.py                         # Website content and link extraction helpers
├── main.py                            # Default package entrypoint
├── pyproject.toml                     # Project metadata and dependencies
└── uv.lock                            # Locked dependency versions
```

## Setup & Usage

1. **Install dependencies with `uv`:**
   ```powershell
   uv sync
   ```

2. **Set your OpenAI API key:**
   Create a `.env` file in the project root:
   ```env
   OPENAI_API_KEY=your_openai_api_key_here
   ```

3. **Run the notebook:**
   Open `Company_Brochure_Generator.ipynb`, select the `.venv` Python kernel, and run the cells. Or launch Jupyter with:
   ```powershell
   uv run --with jupyter jupyter lab
   ```
