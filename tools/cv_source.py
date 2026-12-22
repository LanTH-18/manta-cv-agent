"""Normalize master CV text before plan/tailor/verify (metadata stays on disk, not in prompts)."""
from __future__ import annotations

import re

# Master CV may list optional headline titles for the owner's notes; never send to the agent.
_TARGET_TITLES_LINE = re.compile(
    r"^\s*(\*\*)?Target titles(\*\*)?(\s*\([^)]*\))?\s*:",
    re.IGNORECASE,
)


def prepare_cv_for_agent(cv_text: str) -> str:
    """Drop master-only lines (e.g. Target titles) so output follows the JD role."""
    kept: list[str] = []
    for line in cv_text.splitlines():
        if _TARGET_TITLES_LINE.match(line.strip()):
            continue
        kept.append(line)
    text = "\n".join(kept).strip()
    return f"{text}\n" if text else ""