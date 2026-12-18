"""Per-JD output folders under the configured outputs root."""
from __future__ import annotations

import json
import re
from pathlib import Path


def jd_slug(company: str, role: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", f"{company}-{role}".lower()).strip("-") or "cv"


def jd_output_dir(base: Path, company: str, role: str) -> Path:
    folder = base / jd_slug(company, role)
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def write_draft_outputs(base: Path, item: dict) -> dict[str, Path]:
    """Write cv.md and gaps.json; return paths including reserved cv.pdf path."""
    folder = jd_output_dir(base, item["company"], item["role"])
    md = folder / "cv.md"
    report = folder / "gaps.json"
    pdf = folder / "cv.pdf"
    md.write_text(item["markdown"], encoding="utf-8")
    report.write_text(json.dumps(item["gap_report"], ensure_ascii=False, indent=2), encoding="utf-8")
    return {"folder": folder, "md": md, "report": report, "pdf": pdf}