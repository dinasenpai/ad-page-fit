"""Fetches a landing page and extracts a compact, readable text representation.

Keeping this separate from analyzer.py means it's easy to swap in a
headless-browser fetch (Playwright/Selenium) later for JS-heavy pages without
touching the prompt construction logic.
"""

import httpx
from bs4 import BeautifulSoup

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)

MAX_CHARS = 12000  # keep the prompt payload reasonable

# Tags that never contain reader-facing content
STRIP_TAGS = ["script", "style", "noscript", "svg", "iframe", "template"]


class PageFetchError(Exception):
    """Raised when the landing page can't be fetched or parsed."""


async def fetch_page_content(url: str) -> dict:
    """Fetch a URL and return a dict with title, meta description, and
    a structured text extraction (hero/headings/body/CTAs).
    """
    try:
        async with httpx.AsyncClient(
            follow_redirects=True, timeout=15.0, headers={"User-Agent": USER_AGENT}
        ) as client:
            resp = await client.get(url)
            resp.raise_for_status()
    except httpx.TimeoutException as exc:
        raise PageFetchError(f"Timed out fetching {url}") from exc
    except httpx.HTTPStatusError as exc:
        raise PageFetchError(
            f"Landing page returned HTTP {exc.response.status_code}"
        ) from exc
    except httpx.RequestError as exc:
        raise PageFetchError(f"Could not reach {url}: {exc}") from exc

    soup = BeautifulSoup(resp.text, "html.parser")

    for tag_name in STRIP_TAGS:
        for tag in soup.find_all(tag_name):
            tag.decompose()

    title = soup.title.get_text(strip=True) if soup.title else None

    meta_desc_tag = soup.find("meta", attrs={"name": "description"})
    meta_description = (
        meta_desc_tag.get("content", "").strip() if meta_desc_tag else None
    )

    # Headings carry the page's structural promise (H1 = above-the-fold claim)
    headings = []
    for level in ["h1", "h2", "h3"]:
        for tag in soup.find_all(level):
            text = tag.get_text(separator=" ", strip=True)
            if text:
                headings.append(f"{level.upper()}: {text}")

    # CTA-ish elements: buttons, links styled as buttons, form submits
    cta_texts = set()
    for tag in soup.find_all(["button", "a"]):
        text = tag.get_text(strip=True)
        if text and 1 <= len(text) <= 40:
            cta_texts.add(text)
    for tag in soup.find_all("input", attrs={"type": "submit"}):
        val = tag.get("value", "").strip()
        if val:
            cta_texts.add(val)

    # General visible body text, deduplicated and capped
    body_text = soup.get_text(separator=" \n ", strip=True)
    body_text = " ".join(body_text.split())  # collapse whitespace
    if len(body_text) > MAX_CHARS:
        body_text = body_text[:MAX_CHARS] + " ...[truncated]"

    return {
        "title": title,
        "meta_description": meta_description,
        "headings": headings[:40],
        "ctas": list(cta_texts)[:25],
        "body_text": body_text,
        "url": str(resp.url),
    }
