import pytest

from extractor.crawler import (extract_relevant_links, extract_visible_text,
                               validate_public_url)


@pytest.mark.parametrize(
    "bad_url",
    [
        "http://127.0.0.1:8000",
        "http://localhost/admin",
        "http://169.254.169.254/latest/meta-data/",
        "ftp://example.com/file",
    ],
)
def test_validate_public_url_blocks_unsafe_targets(bad_url: str) -> None:
    with pytest.raises(ValueError):
        validate_public_url(bad_url)


def test_extract_visible_text_removes_scripts() -> None:
    html = (
        "<html><body><script>alert(1)</script><h1>Acme</h1><p>Hello</p></body></html>"
    )
    text = extract_visible_text(html)
    assert "alert" not in text
    assert "Acme" in text
    assert "Hello" in text


def test_validate_public_url_strips_whitespace() -> None:
    assert validate_public_url("  https://example.com  ") == "https://example.com"


def test_extract_relevant_links_filters_and_ranks() -> None:
    html = """
    <html><body>
      <a href="/about">About Us</a>
      <a href="/pricing">Pricing</a>
      <a href="/privacy-policy">Privacy Policy</a>
      <a href="/terms">Terms</a>
      <a href="https://otherdomain.com/about">External</a>
      <a href="/assets/brochure.pdf">Brochure PDF</a>
      <a href="/careers">Careers</a>
    </body></html>
    """
    links = extract_relevant_links(html, "https://example.com")
    assert "https://example.com/about" in links
    assert "https://example.com/pricing" in links
    assert "https://example.com/careers" in links
    assert all(
        "privacy" not in u
        and "terms" not in u
        and "otherdomain" not in u
        and ".pdf" not in u
        for u in links
    )
