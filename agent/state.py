"""Shared LangGraph state for the agentic CV tailoring workflow."""
from __future__ import annotations

from typing_extensions import TypedDict


class AgentState(TypedDict, total=False):
    """Typed state passed across intake -> parse -> plan -> tailor -> verify."""

    # Inputs
    urls: list[str]
    jd_files: list[dict]  # {"name", "bytes"}
    cv: str
    guidelines: str
    guidelines_path: str
    max_revisions: int

    # Batch tracking across 1..N JDs
    raw_pages: list[dict]
    jds: list[dict]
    parse_traces: list[dict]
    current_index: int
    outputs: list[dict]

    # Active JD thinking loop state
    current_jd: dict
    plan: dict | None
    draft: dict | None
    critique: dict | None
    feedback: list[str]
    previous_markdown: str
    revision: int
    trace: list[dict]
