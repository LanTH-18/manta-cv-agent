"""Per-JD folders under outputs/: <company-role-slug>/{cv.md, gaps.json, cv.pdf}."""
from __future__ import annotations

import json
import re
from pathlib import Path


def jd_slug(company: str, role: str) -> str:
    """Turn 'Aitomatic' + 'Forward Deployed Engineer' into a folder name."""
    return re.sub(r"[^a-z0-9]+", "-", f"{company}-{role}".lower()).strip("-") or "cv"


def jd_output_dir(base: Path, company: str, role: str) -> Path:
    folder = base / jd_slug(company, role)
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def output_paths(base: Path, company: str, role: str) -> dict[str, Path]:
    """Paths for one job. Does not create the folder (safe for cache lookups)."""
    folder = base / jd_slug(company, role)
    return {
        "folder": folder,
        "md": folder / "cv.md",
        "report": folder / "gaps.json",
        "pdf": folder / "cv.pdf",
    }


def _load_folder_output(folder: Path, company: str, role: str) -> dict | None:
    """Read cv.md (+ gaps.json if present). None if there is no usable draft."""
    paths = {
        "folder": folder,
        "md": folder / "cv.md",
        "report": folder / "gaps.json",
        "pdf": folder / "cv.pdf",
    }
    if not paths["md"].is_file():
        return None
    markdown = paths["md"].read_text(encoding="utf-8").strip()
    if not markdown:
        return None
    if paths["report"].is_file():
        try:
            gap_report = json.loads(paths["report"].read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            gap_report = {"jd": {"company": company, "role": role, "url": ""}, "matches": []}
    else:
        gap_report = {"jd": {"company": company, "role": role, "url": ""}, "matches": []}
    return {
        "company": company,
        "role": role,
        "markdown": markdown,
        "gap_report": gap_report,
        "cached": True,
        **paths,
    }


def try_load_existing(base: Path, company: str, role: str) -> dict | None:
    """Return saved cv.md + gaps.json for this company/role, or None."""
    folder = base / jd_slug(company, role)
    loaded = _load_folder_output(folder, company, role)
    if not loaded:
        return None
    paths = output_paths(base, company, role)
    loaded.update(paths)
    return loaded


def find_existing_by_url(base: Path, url: str) -> dict | None:
    """Match a prior run by the JD URL stored inside gaps.json."""
    url = (url or "").strip()
    if not url or not base.is_dir():
        return None
    for folder in sorted(base.iterdir()):
        if not folder.is_dir():
            continue
        report = folder / "gaps.json"
        md = folder / "cv.md"
        if not report.is_file() or not md.is_file():
            continue
        try:
            data = json.loads(report.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            continue
        jd = data.get("jd") or {}
        if (jd.get("url") or "").strip() != url:
            continue
        company = jd.get("company") or folder.name
        role = jd.get("role") or ""
        loaded = _load_folder_output(folder, company, role)
        if loaded:
            loaded.update(output_paths(base, company, role))
            return loaded
    return None


def cached_outputs_for_urls(base: Path, urls: list[str]) -> list[dict] | None:
    """If every URL already has a saved folder, return those drafts; else None."""
    if not urls:
        return None
    hits: list[dict] = []
    for url in urls:
        hit = find_existing_by_url(base, url)
        if not hit:
            return None
        hits.append(hit)
    return hits


def write_draft_outputs(base: Path, item: dict) -> dict[str, Path]:
    """Write cv.md and gaps.json for a new draft. PDF is created later on Approve."""
    paths = output_paths(base, item["company"], item["role"])
    paths["folder"].mkdir(parents=True, exist_ok=True)
    paths["md"].write_text(item["markdown"], encoding="utf-8")
    paths["report"].write_text(json.dumps(item["gap_report"], ensure_ascii=False, indent=2), encoding="utf-8")
    return paths
