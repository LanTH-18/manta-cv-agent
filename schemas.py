"""Pydantic shapes for JD parse, tailoring plan, verification critique, and CV output."""
from pydantic import BaseModel, Field


class ParsedJD(BaseModel):
    """Structured job description after the parse node."""

    url: str
    company: str = "Unknown company"
    role: str = "Unknown role"
    summary: str = ""
    requirements: list[str] = Field(default_factory=list)


class RequirementMatch(BaseModel):
    """One JD requirement compared against the source CV."""

    requirement: str
    evidence: list[str] = Field(default_factory=list)
    status: str = "gap"  # matched, partial, or gap


class MatchReport(BaseModel):
    """Saved as outputs/<slug>/gaps.json."""

    jd: ParsedJD
    matches: list[RequirementMatch] = Field(default_factory=list)


class TailorPlan(BaseModel):
    """Agentic strategy produced by the plan node before writing CV markdown."""

    target_positioning: str = ""
    priority_requirements: list[str] = Field(default_factory=list)
    selected_evidence: list[str] = Field(default_factory=list)
    explicit_gaps: list[str] = Field(default_factory=list)
    drop_for_space: list[str] = Field(default_factory=list)
    structure_notes: list[str] = Field(default_factory=list)


class Critique(BaseModel):
    """Result of the verify node (deterministic checks + fact-grounding critic)."""

    passed: bool = True
    page_count: int = 0
    unsupported_claims: list[str] = Field(default_factory=list)
    missing_sections: list[str] = Field(default_factory=list)
    fix_instructions: list[str] = Field(default_factory=list)


class TraceEntry(BaseModel):
    """Lightweight audit record saved in outputs/<slug>/trace.json."""

    node: str
    model: str = ""
    role: str = ""
    revision: int = 0
    duration_ms: int = 0
    reasoning: str = ""
    summary: str = ""


class CVOutput(BaseModel):
    """One tailored draft returned by the agent."""

    company: str
    role: str
    markdown: str
    gap_report: MatchReport
    plan: TailorPlan | None = None
    critique: Critique | None = None
    revisions: int = 0
    trace: list[TraceEntry] = Field(default_factory=list)
