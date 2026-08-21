"""URL scraping tool — extracts clean main text from any URL."""
from __future__ import annotations

import re

import httpx
import structlog
from bs4 import BeautifulSoup

logger = structlog.get_logger(__name__)

MAX_CONTENT_CHARS = 4000
TIMEOUT = 12.0

_NOISE_TAGS = {"script", "style", "nav", "footer", "header", "aside", "form", "iframe"}


async def scrape_url(url: str) -> str:
    """
    Fetch and extract the main readable text content from a URL.
    Removes navigation, scripts, and boilerplate. Returns up to 4000 characters.

    Args:
        url: Full URL to scrape (must start with http:// or https://)
    """
    if not url.startswith(("http://", "https://")):
        return f"Invalid URL: must start with http:// or https://"

    logger.info("web_scrape", url=url)

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (compatible; SynapseBot/1.0; research intelligence platform)"
        )
    }

    try:
        async with httpx.AsyncClient(
            timeout=TIMEOUT,
            follow_redirects=True,
            headers=headers,
        ) as client:
            response = await client.get(url)
            response.raise_for_status()

        content_type = response.headers.get("content-type", "")
        if "text/html" not in content_type and "text/plain" not in content_type:
            return f"Unsupported content type: {content_type}"

        soup = BeautifulSoup(response.text, "lxml")

        for tag in soup(_NOISE_TAGS):
            tag.decompose()

        # Prefer article or main content
        main = (
            soup.find("article")
            or soup.find("main")
            or soup.find(id=re.compile(r"content|main|article", re.I))
            or soup.body
        )

        if main is None:
            return "Could not extract content from page."

        text = main.get_text(separator="\n", strip=True)
        # Collapse excessive whitespace
        text = re.sub(r"\n{3,}", "\n\n", text)
        text = re.sub(r" {2,}", " ", text)

        if len(text) > MAX_CONTENT_CHARS:
            text = text[:MAX_CONTENT_CHARS] + f"\n\n[... content truncated at {MAX_CONTENT_CHARS} chars]"

        return f"Content from {url}:\n\n{text}"

    except httpx.TimeoutException:
        return f"Request timed out after {TIMEOUT}s: {url}"
    except httpx.HTTPStatusError as e:
        return f"HTTP {e.response.status_code} error fetching {url}"
    except Exception as e:
        logger.error("web_scrape_error", url=url, error=str(e))
        return f"Scraping failed: {e}"
