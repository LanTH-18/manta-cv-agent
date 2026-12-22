"""Shared tailor and revision runs for CLI and Discord.

Resolves cache vs agent graph, writes drafts (cv.md, gaps.json, trace.json),
and supports human-in-the-loop revision without re-scraping or re-parsing.
"""
from __future__ import annotations

import os
from pathlib import Path

from agent import default_max_revisions, get_graph, get_revision_graph
from tools.cv_source import prepare_cv_for_agent
from tools.output_layout import (
    cached_outputs_for_urls,
    default_resume_pdf_basename,
    output_paths,
    write_draft_outputs,
)
from tools.prompts import load_cv_guidelines


def default_cv_path() -> Path:
    return Path(os.getenv("MASTER_CV_PATH", "master_cv.md"))


def default_output_dir() -> Path:
    return Path(os.getenv("OUTPUT_DIR", "outputs"))


def read_default_cv() -> str:
    path = default_cv_path()
    if not path.is_file():
        raise FileNotFoundError(f"Master CV not found: {path}")
    return prepare_cv_for_agent(path.read_text(encoding="utf-8"))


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
    urls = urls or []
    jd_files = jd_files or []
    out_root = Path(output_dir) if output_dir else default_output_dir()
    out_root.mkdir(parents=True, exist_ok=True)
    effective_guidelines = guidelines if guidelines is not None else load_cv_guidelines()

    outputs: list[dict] | None = None
    # URL-only requests can skip scrape/LLM when every JD URL is already on disk.
    if urls and not jd_files:
        outputs = cached_outputs_for_urls(out_root, urls)

    if outputs is None:
        payload: dict = {
            "urls": urls,
            "cv": cv,
            "guidelines": effective_guidelines,
            "output_dir": str(out_root),
            "max_revisions": default_max_revisions() if max_revisions is None else max_revisions,
        }
        if jd_files:
            payload["jd_files"] = jd_files
        result = await get_graph().ainvoke(payload)
        outputs = result["outputs"]

    prepared: list[dict] = []
    for item in outputs:
        cached = bool(item.get("cached"))
        paths = (
            output_paths(out_root, item["company"], item["role"], pdf_base)
            if cached
            else write_draft_outputs(out_root, item, pdf_base)
        )
        prepared.append(
            {
                **item,
                "cached": cached,
                "paths": paths,
                "out_root": out_root,
                "cv_source": cv,
                "guidelines": effective_guidelines,
                "resume_pdf_basename": pdf_base,
            }
        )
    return prepared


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
    pdf_base = resume_pdf_basename or default_resume_pdf_basename()
    out_root = Path(output_dir) if output_dir else default_output_dir()
    out_root.mkdir(parents=True, exist_ok=True)
    payload: dict = {
        "current_jd": jd,
        "cv": cv,
        "guidelines": guidelines,
        "output_dir": str(out_root),
        "plan": plan,
        "draft": None,
        "previous_markdown": previous_markdown,
        "feedback": [user_feedback.strip()],
        "revision": 0,
        "max_revisions": default_max_revisions() if max_revisions is None else max_revisions,
        "trace": [],
    }
    result = await get_revision_graph().ainvoke(payload)
    item = result["outputs"][0]
    paths = write_draft_outputs(out_root, item, pdf_base)
    return {
        **item,
        "cached": False,
        "paths": paths,
        "out_root": out_root,
        "cv_source": cv,
        "guidelines": guidelines,
        "resume_pdf_basename": pdf_base,
    }
