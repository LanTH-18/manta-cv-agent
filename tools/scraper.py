"""Fetch a public JD URL as markdown via crawl4ai, with a lightweight HTTP fallback."""
from __future__ import annotations

import asyncio
import html
import re
import urllib.request

_SCRIPT_STYLE = re.compile(r"<(script|style|noscript)[^>]*>[\s\S]*?</\1>", re.IGNORECASE)
_TAG = re.compile(r"<[^>]+>")
_BLANK_LINES = re.compile(r"\n{3,}")
_USER_AGENT = "Mozilla/5.0 (compatible; MantaCVAgent/1.0)"


def _fallback_http_fetch(url: str) -> str:
    """Simple HTTP fetch + tag strip when Chromium/crawl4ai fails or returns empty text."""
    req = urllib.request.Request(url, headers={"User-Agent": _USER_AGENT})
    with urllib.request.urlopen(req, timeout=20) as resp:
        raw = resp.read(2 * 1024 * 1024).decode("utf-8", errors="ignore")
    cleaned = _SCRIPT_STYLE.sub("\n", raw)
    cleaned = re.sub(r"</?(p|div|li|br|h[1-6]|tr)[^>]*>", "\n", cleaned, flags=re.IGNORECASE)
    text = html.unescape(_TAG.sub(" ", cleaned))
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.splitlines()]
    compact = "\n".join(line for line in lines if line)
    return _BLANK_LINES.sub("\n\n", compact).strip()


async def scrape_jd(url: str) -> dict:
    """Always return {url, markdown, error} so the intake node treats pages uniformly."""
    primary_error: str | None = None
    try:
        from crawl4ai import AsyncWebCrawler

        async with AsyncWebCrawler(verbose=False) as crawler:
            result = await crawler.arun(url=url)
        content = getattr(getattr(result, "markdown", None), "fit_markdown", None)
        content = content or getattr(result, "markdown", "") or ""
        if content.strip():
            return {"url": url, "markdown": str(content), "error": None}
        primary_error = "Page returned no readable content"
    except Exception as exc:
        primary_error = f"{type(exc).__name__}: {exc}"

    try:
        fallback_text = await asyncio.to_thread(_fallback_http_fetch, url)
        if len(fallback_text) >= 120:
            return {"url": url, "markdown": fallback_text, "error": None}
    except Exception:
        pass

    return {
        "url": url,
        "markdown": "",
        "error": f"{primary_error}. Upload the JD as a file (.pdf, .docx, .md, .txt) instead.",
    }
