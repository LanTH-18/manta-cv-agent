"""Shared tailor run for CLI and Discord.

Resolves cache vs graph, writes new drafts, and returns items with file paths.
"""
from __future__ import annotations

from pathlib import Path

from agent import get_graph
from tools.output_layout import cached_outputs_for_urls, output_paths, write_draft_outputs
from tools.profiles import Profile


async def run_for_profile(
    person: Profile,
    urls: list[str] | None = None,
    jd_files: list[dict] | None = None,
    output_dir: Path | None = None,
    cv: str | None = None,
) -> list[dict]:
    """Tailor one profile against one or more JDs. Reuses saved drafts when possible."""
    urls = urls or []
    jd_files = jd_files or []
    out_root = Path(output_dir) if output_dir else person.output_dir()
    out_root.mkdir(parents=True, exist_ok=True)

    outputs: list[dict] | None = None
    # URL-only requests can skip scrape/LLM when every JD URL is already on disk.
    if urls and not jd_files:
        outputs = cached_outputs_for_urls(out_root, urls)

    if outputs is None:
        payload: dict = {
            "urls": urls,
            "cv": cv if cv is not None else person.read_cv(),
            "guidelines": person.read_guidelines(),
            "output_dir": str(out_root),
        }
        if jd_files:
            payload["jd_files"] = jd_files
        result = await get_graph().ainvoke(payload)
        outputs = result["outputs"]

    prepared: list[dict] = []
    for item in outputs:
        cached = bool(item.get("cached"))
        paths = (
            output_paths(out_root, item["company"], item["role"])
            if cached
            else write_draft_outputs(out_root, item)
        )
        prepared.append({**item, "cached": cached, "paths": paths})
    return prepared
