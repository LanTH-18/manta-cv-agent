"""Per-JD folders under outputs/: <company-role>/{cv.md, gaps.json, trace.json, <resume>.pdf}."""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

from tools.pdf_exporter import export_pdf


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


def _pdf_path(folder: Path, basename: str) -> Path:
    target = folder / f"{basename}.pdf"
    legacy = folder / "cv.pdf"
    if target.is_file():
        return target
    if legacy.is_file():
        return legacy
    return target


def output_paths(
    base: Path,
    company: str,
    role: str,
    pdf_basename: str | None = None,
) -> dict[str, Path]:
    folder = base / jd_slug(company, role)
    basename = (pdf_basename or default_resume_pdf_basename()).strip().removesuffix(".pdf")
    return {
        "folder": folder,
        "md": folder / "cv.md",
        "report": folder / "gaps.json",
        "trace": folder / "trace.json",
        "pdf": _pdf_path(folder, basename),
        "pdf_basename": basename,
    }


def _empty_report(company: str, role: str) -> dict:
    return {"jd": {"company": company, "role": role, "url": ""}, "matches": []}


def _load_folder_output(folder: Path, company: str, role: str) -> dict | None:
    md = folder / "cv.md"
    if not md.is_file():
        return None
    markdown = md.read_text(encoding="utf-8").strip()
    if not markdown:
        return None
    report_path = folder / "gaps.json"
    gap_report = _empty_report(company, role)
    if report_path.is_file():
        try:
            gap_report = json.loads(report_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            pass
    item: dict = {
        "company": company,
        "role": role,
        "markdown": markdown,
        "gap_report": gap_report,
        "cached": True,
    }
    trace_path = folder / "trace.json"
    if trace_path.is_file():
        try:
            saved_trace = json.loads(trace_path.read_text(encoding="utf-8"))
            if isinstance(saved_trace, dict):
                for key in ("plan", "critique", "revisions", "trace"):
                    if key in saved_trace:
                        item[key] = saved_trace[key]
        except json.JSONDecodeError:
            pass
    return item


def try_load_existing(base: Path, company: str, role: str) -> dict | None:
    """Return saved cv.md + gaps.json (+ optional trace.json) for this job, or None."""
    return _load_folder_output(base / jd_slug(company, role), company, role)


def find_existing_by_url(base: Path, url: str) -> dict | None:
    """Match a prior run by the JD URL stored inside gaps.json."""
    url = (url or "").strip()
    if not url or not base.is_dir():
        return None
    for folder in sorted(base.iterdir()):
        report = folder / "gaps.json"
        if not folder.is_dir() or not report.is_file() or not (folder / "cv.md").is_file():
            continue
        try:
            data = json.loads(report.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            continue
        jd = data.get("jd") or {}
        if (jd.get("url") or "").strip() != url:
            continue
        loaded = _load_folder_output(folder, jd.get("company") or folder.name, jd.get("role") or "")
        if loaded:
            return loaded
    return None


def cached_outputs_for_urls(base: Path, urls: list[str]) -> list[dict] | None:
    """If every URL already has a saved folder, return those drafts; else None."""
    if not urls:
        return None
    hits = []
    for url in urls:
        hit = find_existing_by_url(base, url)
        if not hit:
            return None
        hits.append(hit)
    return hits


def write_draft_outputs(
    base: Path,
    item: dict,
    pdf_basename: str | None = None,
) -> dict[str, Path]:
    """Write cv.md, gaps.json, trace.json, and LanHuynh_Resume.pdf (or configured basename)."""
    paths = output_paths(base, item["company"], item["role"], pdf_basename)
    paths["folder"].mkdir(parents=True, exist_ok=True)
    paths["md"].write_text(item["markdown"], encoding="utf-8")
    paths["report"].write_text(
        json.dumps(item["gap_report"], ensure_ascii=False, indent=2), encoding="utf-8"
    )
    trace_payload = {
        key: item[key]
        for key in ("plan", "critique", "revisions", "trace")
        if key in item and item[key] is not None
    }
    if trace_payload:
        paths["trace"].write_text(
            json.dumps(trace_payload, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    pdf_out = paths["folder"] / f"{paths['pdf_basename']}.pdf"
    paths["pdf"] = pdf_out
    try:
        export_pdf(item["markdown"], pdf_out)
    except ValueError:
        pass  # still >2 pages — Approve after revise, or Request changes
    return paths
