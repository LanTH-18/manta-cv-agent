from __future__ import annotations

from pathlib import Path


def load_cv_guidelines() -> str:
    path = Path("cv_guidelines.md")
    return path.read_text(encoding="utf-8").strip() if path.is_file() else ""


def load_skill(state: str) -> str:
    path = Path("skills") / f"{state}.md"
    return path.read_text(encoding="utf-8").strip() if path.is_file() else ""


def with_skill(state: str, prompt: str) -> str:
    skill = load_skill(state)
    return f"{skill}\n\n{prompt}" if skill else prompt