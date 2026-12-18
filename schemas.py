from pydantic import BaseModel, Field


class ParsedJD(BaseModel):
    url: str
    company: str = "Unknown company"
    role: str = "Unknown role"
    summary: str = ""
    requirements: list[str] = Field(default_factory=list)


class RequirementMatch(BaseModel):
    requirement: str
    evidence: list[str] = Field(default_factory=list)
    status: str = "gap"  # matched, partial, gap


class MatchReport(BaseModel):
    jd: ParsedJD
    matches: list[RequirementMatch] = Field(default_factory=list)


class TailoredBullet(BaseModel):
    text: str
    source_evidence: str


class CVOutput(BaseModel):
    company: str
    role: str
    markdown: str
    gap_report: MatchReport
