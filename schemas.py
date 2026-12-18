"""Pydantic shapes for JD parse output, gap matching, and the tailored CV."""
from pydantic import BaseModel, Field


class ParsedJD(BaseModel):
    """Structured job description after the parse node."""

    url: str
    company: str = "Unknown company"
    role: str = "Unknown role"
    summary: str = ""
    requirements: list[str] = Field(default_factory=list)


class RequirementMatch(BaseModel):
    """One JD requirement compared against the master CV."""

    requirement: str
    evidence: list[str] = Field(default_factory=list)
    status: str = "gap"  # matched, partial, or gap


class MatchReport(BaseModel):
    """Saved as outputs/<slug>/gaps.json."""

    jd: ParsedJD
    matches: list[RequirementMatch] = Field(default_factory=list)


class TailoredBullet(BaseModel):
    """Unused leftover shape; kept so older notes that mention it still make sense."""

    text: str
    source_evidence: str


class CVOutput(BaseModel):
    """One tailored draft returned by the tailor node."""

    company: str
    role: str
    markdown: str
    gap_report: MatchReport
