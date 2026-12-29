"""Per-job artifacts and verified URL cache. No candidate data belongs in the image."""
from __future__ import annotations

import hashlib
import json
import os
import re
from pathlib import Path

from schemas import MatchReport, TailorPlan
from tools.gap_closing import gap_guide


def jd_slug(company: str, role: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", f"{company}-{role}".lower()).strip("-") or "cv"


def default_resume_pdf_basename() -> str:
    raw = (os.getenv("RESUME_PDF_BASENAME") or "LanHuynh_Resume").strip()
    return raw.removesuffix(".pdf") or "LanHuynh_Resume"


def resume_basename_from_cv_filename(filename: str) -> str:
    """Basename for /cvcook uploads (e.g. jane-doe_Resume)."""
    stem = Path(filename or "upload").stem
    clean = re.sub(r"[^a-zA-Z0-9_-]+", "_", stem).strip("_") or "Tailored"
    if clean.lower() in ("cv", "resume"):
        return "Tailored_Resume"
    if not clean.lower().endswith("resume"):
        clean = f"{clean}_Resume"
    return clean


def upload_output_dir(base: Path, filename: str, cv: str) -> Path:
    """Do not share drafts or pending PDFs between different uploads named resume.pdf."""
    stem = re.sub(r"[^\w-]+", "_", Path(filename).stem).strip("_") or "upload"
    return base / stem / hashlib.sha256(cv.encode()).hexdigest()[:16]


def output_paths(
    base: Path,
    company: str,
    role: str,
    pdf_basename: str | None = None,
    job_ref: str = "",
) -> dict[str, Path]:
    folder = base / jd_slug(company, role)
    if job_ref and (folder / "gaps.json").is_file():
        saved = _read_json(folder / "gaps.json").get("jd")
        if not isinstance(saved, dict) or saved.get("url") != job_ref:
            folder = base / f"{folder.name}-{hashlib.sha256(job_ref.encode()).hexdigest()[:12]}"
    basename = Path(pdf_basename or default_resume_pdf_basename()).name.removesuffix(".pdf")
    return {
        "folder": folder,
        "md": folder / "cv.md",
        "report": folder / "gaps.json",
        "guide": folder / "gap_closing.md",
        "trace": folder / "trace.json",
        "pdf": folder / f"{basename}.pdf",
    }


def _read_json(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def cached_outputs_for_urls(base: Path, urls: list[str], cache_key: str, pdf_base: str) -> dict[str, dict]:
    """Scan once per batch. Legacy, incomplete and failed runs are cache misses."""
    hits = {}
    if not urls:
        return hits
    for report in base.glob("*/gaps.json"):
        data = _read_json(report)
        jd = data.get("jd")
        if not isinstance(jd, dict) or jd.get("url") not in urls:
            continue
        trace = _read_json(report.parent / "trace.json")
        review = trace.get("critique")
        if trace.get("cache_key") != cache_key or not isinstance(review, dict) or review.get("passed") is not True:
            continue
        try:
            parsed = MatchReport.model_validate(data)
            plan = TailorPlan.model_validate({**trace["plan"], "matches": parsed.matches})
            paths = output_paths(base, parsed.jd.company, parsed.jd.role, pdf_base, parsed.jd.url)
            if paths["folder"] != report.parent or not all(
                paths[key].is_file() for key in ("pdf", "guide", "md")
            ):
                continue
            markdown = paths["md"].read_text(encoding="utf-8")
        except (OSError, ValueError, KeyError, TypeError):
            continue
        if not parsed.matches or hashlib.sha256(markdown.encode()).hexdigest() != trace.get("draft_hash"):
            continue
        hits[parsed.jd.url] = {
            "company": parsed.jd.company, "role": parsed.jd.role, "cached": True,
            "markdown": markdown, "gap_report": data, "plan": plan.model_dump(),
            "critique": trace["critique"], "revisions": trace.get("revisions", 0),
            "trace": trace.get("trace", []), "paths": paths,
        }
    return hits


def write_draft_outputs(
    base: Path,
    item: dict,
    pdf_basename: str | None = None,
    cache_key: str = "",
) -> dict[str, Path]:
    """Keep review material separate. Never attach a stale PDF to a failed revision."""
    report = MatchReport.model_validate(item["gap_report"])
    paths = output_paths(base, item["company"], item["role"], pdf_basename, report.jd.url)
    paths["folder"].mkdir(parents=True, exist_ok=True)
    paths["trace"].unlink(missing_ok=True)
    paths["md"].write_text(item["markdown"], encoding="utf-8")
    paths["report"].write_text(report.model_dump_json(indent=2), encoding="utf-8")
    paths["guide"].write_text(gap_guide(report), encoding="utf-8")
    trace_payload = {
        key: item[key]
        for key in ("critique", "revisions", "trace")
        if key in item and item[key] is not None
    }
    trace_payload["plan"] = {k: v for k, v in (item.get("plan") or {}).items() if k != "matches"}
    trace_payload["cache_key"] = cache_key
    trace_payload["draft_hash"] = hashlib.sha256(item["markdown"].encode()).hexdigest()
    if (item.get("critique") or {}).get("passed") is True:
        paths["pdf"].write_bytes(item["pdf_bytes"])
    else:
        paths["pdf"].unlink(missing_ok=True)
    paths["trace"].write_text(json.dumps(trace_payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return paths
