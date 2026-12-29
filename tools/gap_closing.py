"""Ground the planner's matches in the source and keep coaching out of the CV."""
from __future__ import annotations

import re

from schemas import MatchReport, ParsedJD, RequirementMatch, TailorPlan


def _plain(text: str) -> str:
    return " ".join(re.sub(r"\*\*|__|`", "", text).split()).casefold()


def _source_quote(quote: str, source: str) -> bool:
    # A substring alone can turn “Google” into “Go” or “120%” into “20%”.
    text = _plain(quote)
    return bool(text and re.search(r"(?<!\w)" + re.escape(text) + r"(?!\w)", source))


def ground_plan(plan: TailorPlan, jd: ParsedJD, cv: str) -> TailorPlan:
    """Keep one row per JD requirement. A missing or invalid quote cannot prove a match."""
    source = _plain(cv)
    requirements = {_plain(req): req for req in jd.requirements}
    ranked = (_plain(req) for req in plan.priority_requirements)
    priority = list(dict.fromkeys(requirements[key] for key in ranked if key in requirements))
    rows = {_plain(row.requirement): row for row in plan.matches}
    matches = []
    for requirement in dict.fromkeys([*priority, *requirements.values()]):
        row = rows.get(_plain(requirement)) or RequirementMatch(requirement=requirement)
        quotes = [q.strip() for q in row.evidence if _source_quote(q, source)]
        if row.status == "gap" or not quotes:
            status = "gap"
            quotes = []
        elif len(quotes) < len(row.evidence):
            status = "partial"
        else:
            status = row.status
        match = RequirementMatch(requirement=requirement, status=status, evidence=quotes)
        if status != "matched":
            match.missing = row.missing.strip() or f"Insufficient verified evidence for: {requirement}"
            match.question = row.question.strip() or (
                "Which project, responsibility or credential demonstrates this requirement?"
            )
            match.next_step = row.next_step.strip() or (
                "Check your records for a specific example and add it to your source CV only if true."
            )
        matches.append(match)
    return plan.model_copy(update={"matches": matches, "priority_requirements": priority})


def writer_context(plan: TailorPlan) -> dict:
    """Only send the writer priorities, omissions and supported facts, never future work."""
    return plan.model_dump(exclude={
        "matches": {"__all__": {"missing", "question", "next_step"}},
    })


def gap_guide(report: MatchReport) -> str:
    lines = [
        f"# Gap-closing plan: {report.jd.company} — {report.jd.role}",
        "",
        "For your preparation only. A gap means the CV lacks proof, not necessarily experience.",
        "Add only verified facts to your source CV, then rerun. Keep practice separate from paid work.",
    ]
    open_items = [row for row in report.matches if row.status != "matched"]
    if not open_items:
        lines.extend(["", "No open gaps identified. Check the evidence before applying."])
    for number, row in enumerate(open_items, 1):
        lines.extend(["", f"## {number}. {row.requirement} ({row.status})", ""])
        if row.evidence:
            lines.append(f"- **Use now:** {'; '.join(row.evidence)}")
        lines.extend([
            f"- **Missing proof:** {row.missing}",
            f"- **Check your experience:** {row.question}",
            f"- **Next step:** {row.next_step}",
        ])
    return "\n".join(lines) + "\n"
