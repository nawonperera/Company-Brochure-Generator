from urllib.parse import urljoin, urlparse
import socket
import ipaddress
from bs4 import BeautifulSoup
import httpx
from playwright.async_api import async_playwright

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    )
}
MIN_TEXT_LENGTH = 300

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
        if (ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast):
            raise ValueError(f"Blocked unsafe IP address {ip} for URL {url}")

    return url


def extract_visible_text(html: str) -> str:
    """Strip scripts/styles and return clean visible text."""
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "noscript", "svg"]):
        tag.decompose()
    return soup.get_text(separator="\n", strip=True)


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
            

async def crawl(url: str) -> str:
    """Try fast static fetch first; fall back to Playwright if page looks empty."""
    safe_url = validate_public_url(url)
    html = await fetch_static(safe_url)
    text = extract_visible_text(html)

    if len(text) < MIN_TEXT_LENGTH:
        rendered_html = await fetch_rendered(safe_url)
        rendered_text = extract_visible_text(rendered_html)
        if len(rendered_text) > len(text):
            return rendered_text

    return text