"""Shared tailor and revision runs for CLI and Discord.

Resolves cache vs agent graph, writes drafts (cv.md, gaps.json, trace.json),
and supports human-in-the-loop revision without re-scraping or re-parsing.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import os
from pathlib import Path

from agent import default_max_revisions, get_graph, get_revision_graph
from tools.cv_source import prepare_cv_for_agent
from tools.llm import AGENT_NAMES, llm_model, llm_reasoning_effort
from tools.output_layout import (
    cached_outputs_for_urls,
    default_resume_pdf_basename,
    write_draft_outputs,
)
from tools.prompts import load_cv_guidelines, skill_prompt_body


def default_cv_path() -> Path:
    return Path(os.getenv("MASTER_CV_PATH", "master_cv.md"))


def default_output_dir() -> Path:
    return Path(os.getenv("OUTPUT_DIR", "outputs"))


def read_default_cv() -> str:
    path = default_cv_path()
    if not path.is_file():
        raise FileNotFoundError(f"Master CV not found: {path}")
    return path.read_text(encoding="utf-8")


def _cache_key(cv: str, guidelines: str, limit: int) -> str:
    """Invalidate old drafts on input or generation changes without persisting source text."""
    skills = (*AGENT_NAMES, "gap_closing", "guidelines", "json_reply")
    models = []
    for name in AGENT_NAMES:
        role = "fast" if name == "parse" else "thinking"
        models.append((llm_model(role, name), llm_reasoning_effort(role, name)))
    inputs = [cv, guidelines, limit, models, [skill_prompt_body(name) for name in skills]]
    return hashlib.sha256(json.dumps(inputs, ensure_ascii=False).encode()).hexdigest()


async def _prepare_output(
    item: dict, root: Path, cv: str, guidelines: str, pdf_base: str, cache_key: str,
) -> dict:
    paths = item.get("paths") or await asyncio.to_thread(
        write_draft_outputs, root, item, pdf_base, cache_key
    )
    # The PDF has been written; CLI and Discord only need its path.
    item.pop("pdf_bytes", None)
    return {
        **item,
        "cached": bool(item.get("cached")),
        "paths": paths,
        "out_root": root,
        "cv_source": cv,
        "guidelines": guidelines,
        "resume_pdf_basename": pdf_base,
    }


async def run_tailor(
    cv: str,
    urls: list[str] | None = None,
    jd_files: list[dict] | None = None,
    output_dir: Path | None = None,
    guidelines: str | None = None,
    max_revisions: int | None = None,
    resume_pdf_basename: str | None = None,
) -> list[dict]:
    """Tailor one CV against one or more JDs. Reuses saved drafts when possible."""
    cv = prepare_cv_for_agent(cv)
    pdf_base = resume_pdf_basename or default_resume_pdf_basename()
    if not cv:
        raise ValueError("Provide a non-empty source CV.")
    urls = list(dict.fromkeys(urls or []))
    jd_files = jd_files or []
    if not urls and not jd_files:
        raise ValueError("Provide a job URL or job description file.")
    out_root = Path(output_dir) if output_dir else default_output_dir()
    out_root.mkdir(parents=True, exist_ok=True)
    effective_guidelines = guidelines if guidelines is not None else load_cv_guidelines()

    limit = default_max_revisions() if max_revisions is None else max_revisions
    cache_key = _cache_key(cv, effective_guidelines, limit)
    hits = await asyncio.to_thread(cached_outputs_for_urls, out_root, urls, cache_key, pdf_base)
    pending = [url for url in urls if url not in hits]
    generated = []
    if pending or jd_files:
        payload: dict = {
            "urls": pending,
            "cv": cv,
            "guidelines": effective_guidelines,
            "max_revisions": limit,
            "jd_files": jd_files,
        }
        steps = 4 + (len(pending) + len(jd_files)) * (5 + 2 * limit)
        result = await get_graph().ainvoke(payload, config={"recursion_limit": steps})
        generated = result["outputs"]

    # Intake preserves the order of URLs, followed by attachments.
    fresh = iter(generated)
    outputs = [hits[url] if url in hits else next(fresh) for url in urls]
    outputs.extend(fresh)
    return [
        await _prepare_output(item, out_root, cv, effective_guidelines, pdf_base, cache_key)
        for item in outputs
    ]


async def revise_tailor(
    *,
    jd: dict,
    cv: str,
    previous_markdown: str,
    user_feedback: str,
    output_dir: Path | None = None,
    guidelines: str = "",
    plan: dict | None = None,
    max_revisions: int | None = None,
    resume_pdf_basename: str | None = None,
) -> dict:
    """Re-run tailor -> verify using human feedback without re-scraping or re-parsing."""
    cv = prepare_cv_for_agent(cv)
    if not cv:
        raise ValueError("Provide a non-empty source CV.")
    pdf_base = resume_pdf_basename or default_resume_pdf_basename()
    out_root = Path(output_dir) if output_dir else default_output_dir()
    out_root.mkdir(parents=True, exist_ok=True)
    limit = default_max_revisions() if max_revisions is None else max_revisions
    payload: dict = {
        "current_jd": jd,
        "cv": cv,
        "guidelines": guidelines,
        "plan": plan,
        "draft": None,
        "previous_markdown": previous_markdown,
        "feedback": [user_feedback.strip()],
        "revision": 0,
        "max_revisions": limit,
        "trace": [],
    }
    result = await get_revision_graph().ainvoke(payload)
    item = result["outputs"][0]
    return await _prepare_output(
        item, out_root, cv, guidelines, pdf_base, _cache_key(cv, guidelines, limit)
    )
