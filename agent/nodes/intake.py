"""Node 1 (intake): fetch JD URLs and read uploaded JD files."""
from __future__ import annotations

import asyncio

from agent.state import AgentState
from tools.jd_loader import load_jd_file
from tools.scraper import scrape_jd


async def intake_node(state: AgentState) -> dict:
    """Turn JD URLs and uploaded files into uniform {url, markdown, error} pages."""
    urls = state.get("urls") or []
    files = state.get("jd_files") or []
    scraped = await asyncio.gather(*(scrape_jd(url) for url in urls))
    loaded = [load_jd_file(f["name"], f["bytes"]) for f in files]
    pages = [*scraped, *loaded]
    for page in pages:
        if page.get("error"):
            raise RuntimeError(f"Could not read JD '{page['url']}': {page['error']}")
    return {"raw_pages": pages, "current_index": 0, "outputs": []}
