import asyncio
import ipaddress
import socket
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup
from playwright.async_api import async_playwright

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    )
}
MIN_TEXT_LENGTH = 300

RELEVANT_LINK_KEYWORDS = (
    "about",
    "company",
    "product",
    "service",
    "feature",
    "solution",
    "pricing",
    "plan",
    "career",
    "team",
    "leadership",
    "customer",
    "use-case",
    "enterprise",
    "platform",
)

IGNORED_LINK_KEYWORDS = (
    "privacy",
    "terms",
    "cookie",
    "legal",
    "gdpr",
    "login",
    "log-in",
    "signin",
    "sign-in",
    "signup",
    "sign-up",
    "register",
    "forgot",
    "status",
    "support",
    "help",
)

IGNORED_EXTENSIONS = (
    ".pdf",
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".webp",
    ".svg",
    ".ico",
    ".css",
    ".js",
    ".xml",
    ".json",
    ".zip",
    ".mp4",
    ".mp3",
)


def validate_public_url(url: str) -> str:
    """Block non-HTTP(S) schemes and private/internal IPs (SSRF protection)."""
    url = url.strip()
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ValueError(f"Invalid URL: {url}")

    try:
        addr_info = socket.getaddrinfo(parsed.hostname, None)
    except socket.gaierror as exc:
        raise ValueError(f"Could not resolve hostname: {parsed.hostname}") from exc

    for entry in addr_info:
        raw_ip = entry[4][0]
        if not isinstance(raw_ip, str):
            continue
        ip_str = raw_ip.split("%")[0]
        ip = ipaddress.ip_address(ip_str)
        if (
            ip.is_private
            or ip.is_loopback
            or ip.is_link_local
            or ip.is_reserved
            or ip.is_multicast
        ):
            raise ValueError(f"Blocked unsafe IP address {ip} for URL {url}")

    return url


def extract_visible_text(html: str) -> str:
    """Strip scripts/styles and return clean visible text."""
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "noscript", "svg"]):
        tag.decompose()
    return soup.get_text(separator="\n", strip=True)


def extract_relevant_links(html: str, base_url: str, max_links: int = 4) -> list[str]:
    """Select high-signal same-domain subpages (About, Products, Pricing, Careers)."""
    soup = BeautifulSoup(html, "html.parser")
    base_parsed = urlparse(base_url)
    base_host = (base_parsed.hostname or "").lower()
    base_clean = (
        f"{base_parsed.scheme}://{base_parsed.netloc}{base_parsed.path.rstrip('/')}"
    )

    scored: dict[str, tuple[int, int]] = {}
    for tag in soup.find_all("a", href=True):
        href = str(tag["href"]).strip()
        if not href or href.startswith(("#", "mailto:", "tel:", "javascript:")):
            continue

        resolved = urljoin(base_url, href)
        parsed = urlparse(resolved)
        clean_url = parsed._replace(fragment="", query="").geturl()

        if parsed.scheme not in ("http", "https"):
            continue
        if (parsed.hostname or "").lower() != base_host:
            continue
        if clean_url.rstrip("/") == base_clean:
            continue
        if parsed.path.lower().endswith(IGNORED_EXTENSIONS):
            continue

        label = f"{parsed.path} {tag.get_text(' ', strip=True)}".lower()
        if any(bad in label for bad in IGNORED_LINK_KEYWORDS):
            continue

        score = sum(1 for kw in RELEVANT_LINK_KEYWORDS if kw in label)
        if score <= 0:
            continue

        candidate = (score, -len(parsed.path))
        if clean_url not in scored or candidate > scored[clean_url]:
            scored[clean_url] = candidate

    ranked = sorted(scored.items(), key=lambda item: item[1], reverse=True)
    return [url for url, _ in ranked[:max_links]]


async def fetch_static(url: str, max_redirects: int = 3) -> str:
    """Fast lane: fetch HTML with httpx while validating every redirect target."""
    current_url = url
    async with httpx.AsyncClient(timeout=10.0, follow_redirects=False) as client:
        for _ in range(max_redirects + 1):
            validate_public_url(current_url)
            response = await client.get(current_url, headers=HEADERS)
            if response.is_redirect and "location" in response.headers:
                current_url = urljoin(current_url, response.headers["location"])
                continue
            response.raise_for_status()
            return response.text
    raise ValueError("Too many redirects")


async def fetch_rendered(url: str) -> str:
    """Heavy lane: render JavaScript SPAs with headless Chromium."""
    validate_public_url(url)
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        try:
            page = await browser.new_page(user_agent=HEADERS["User-Agent"])
            await page.goto(url, wait_until="networkidle", timeout=20000)
            return await page.content()
        finally:
            await browser.close()


async def fetch_page(url: str) -> tuple[str, str, bool]:
    """Fetch a single page (static first, Playwright fallback), returning (html, text, used_js)."""
    safe_url = validate_public_url(url)
    html = await fetch_static(safe_url)
    text = extract_visible_text(html)

    if len(text) < MIN_TEXT_LENGTH:
        rendered_html = await fetch_rendered(safe_url)
        rendered_text = extract_visible_text(rendered_html)
        if len(rendered_text) > len(text):
            return rendered_html, rendered_text, True

    return html, text, False


async def fetch_subpages(urls: list[str]) -> list[tuple[str, str]]:
    """Fetch multiple subpages concurrently, skipping individual pages that fail."""
    if not urls:
        return []

    async def _safe_fetch(target_url: str) -> tuple[str, str] | None:
        try:
            _, text, _ = await fetch_page(target_url)
            return (target_url, text) if text else None
        except Exception:
            return None

    results = await asyncio.gather(*[_safe_fetch(u) for u in urls])
    return [item for item in results if item is not None]


def combine_page_texts(pages: list[tuple[str, str]]) -> str:
    """Format crawled pages into one labeled document for extraction & citation."""
    return "\n\n---\n\n".join(
        f"[Source: {page_url}]\n{page_text}" for page_url, page_text in pages
    )


async def crawl(url: str, max_subpages: int = 4) -> str:
    """Crawl landing page plus top relevant same-domain subpages concurrently."""
    safe_url = validate_public_url(url)
    html, landing_text, _ = await fetch_page(safe_url)
    sub_urls = extract_relevant_links(html, safe_url, max_links=max_subpages)
    subpages = await fetch_subpages(sub_urls)
    return combine_page_texts([(safe_url, landing_text), *subpages])
