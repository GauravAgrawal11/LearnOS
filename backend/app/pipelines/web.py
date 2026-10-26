import re
from typing import Any

from bs4 import BeautifulSoup

from app.core.logging import get_logger
from app.core.ssrf import safe_fetch_url

logger = get_logger(__name__)


def extract_web_content(url: str) -> dict[str, Any]:
    """
    Safely fetches a web page via SSRF-protected HTTP request, extracts title,
    meta description, headings, and cleaned main article text.
    """
    _, _, content_bytes = safe_fetch_url(url, timeout=15.0, max_bytes=10 * 1024 * 1024)
    html_content = content_bytes.decode("utf-8", errors="replace")

    soup = BeautifulSoup(html_content, "html.parser")

    # Remove non-content elements
    for element in soup(["script", "style", "nav", "footer", "header", "noscript", "aside", "svg"]):
        element.decompose()

    # Extract title
    title = ""
    if soup.title and soup.title.string:
        title = soup.title.string.strip()
    elif soup.find("h1"):
        h1 = soup.find("h1")
        if h1 and h1.text:
            title = h1.text.strip()
    if not title:
        title = url

    # Extract main text
    paragraphs = []
    for p in soup.find_all(["p", "h1", "h2", "h3", "h4", "li"]):
        text = p.get_text(separator=" ", strip=True)
        # Collapse whitespace
        text = re.sub(r"\s+", " ", text)
        if len(text) > 20:  # Skip trivial fragments
            paragraphs.append(text)

    clean_text = "\n\n".join(paragraphs)

    return {
        "title": title,
        "url": url,
        "text": clean_text,
        "paragraphs": paragraphs,
        "char_count": len(clean_text),
    }
