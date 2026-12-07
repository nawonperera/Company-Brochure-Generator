import pytest
from extractor.crawler import extract_visible_text, validate_public_url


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
    html = "<html><body><script>alert(1)</script><h1>Acme</h1><p>Hello</p></body></html>"
    text = extract_visible_text(html)
    assert "alert" not in text
    assert "Acme" in text
    assert "Hello" in text


def test_validate_public_url_strips_whitespace() -> None:
    assert validate_public_url("  https://example.com  ") == "https://example.com"
