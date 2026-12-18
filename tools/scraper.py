import asyncio


async def scrape_jd(url: str) -> dict:
    """Fetch a JD as clean Markdown; retain URL and error details on failure."""
    try:
        from crawl4ai import AsyncWebCrawler

        async with AsyncWebCrawler(verbose=False) as crawler:
            result = await crawler.arun(url=url)
        content = getattr(getattr(result, "markdown", None), "fit_markdown", None)
        content = content or getattr(result, "markdown", "") or ""
        if not content:
            return {"url": url, "markdown": "", "error": "Page returned no readable content"}
        return {"url": url, "markdown": str(content), "error": None}
    except Exception as exc:
        return {"url": url, "markdown": "", "error": f"{type(exc).__name__}: {exc}"}


def scrape_jd_sync(url: str) -> dict:
    return asyncio.run(scrape_jd(url))
