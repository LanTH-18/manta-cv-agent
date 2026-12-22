"""Node 4 (tailor): thinking model writes or revises the CV draft from plan + feedback."""
from __future__ import annotations

import asyncio
import json

from agent.state import AgentState
from schemas import CVOutput, MatchReport, ParsedJD, RequirementMatch, TraceEntry
from tools.llm import chat_json_traced
from tools.prompts import load_cv_guidelines, render_guidelines_block, render_skill


def _guidelines_block(state: AgentState) -> str:
    raw = state.get("guidelines")
    if raw is None:
        raw = load_cv_guidelines(state.get("guidelines_path"))
    block = render_guidelines_block(raw)
    return ("\n\n" + block + "\n") if block else ""


def _plan_block(plan: dict | None) -> str:
    if not plan:
        return ""
    return "\nTAILORING PLAN (follow this strategy):\n" + json.dumps(plan, ensure_ascii=False, indent=2) + "\n"


def _feedback_block(feedback: list[str], previous_markdown: str) -> str:
    if not feedback and not previous_markdown:
        return ""
    parts: list[str] = ["\nREVISION FEEDBACK (you MUST address every item below):"]
    for idx, note in enumerate(feedback, start=1):
        parts.append(f"{idx}. {note}")
    if previous_markdown:
        parts.append("\nPREVIOUS DRAFT CV (revise from this while staying 100% faithful to SOURCE CV):\n" + previous_markdown)
    return "\n".join(parts) + "\n"


async def tailor_node(state: AgentState) -> dict:
    """Draft or revise the tailored CV markdown and requirement match report."""
    jd = ParsedJD.model_validate(state["current_jd"])
    has_prior_draft = state.get("draft") is not None
    revision = (state.get("revision") or 0) + (1 if has_prior_draft else 0)
    prev_md = (
        (state.get("draft") or {}).get("markdown")
        or state.get("previous_markdown")
        or ""
    )

    prompt = render_skill(
        "tailor",
        guidelines_block=_guidelines_block(state),
        plan_block=_plan_block(state.get("plan")),
        feedback_block=_feedback_block(list(state.get("feedback") or []), prev_md),
        jd_json=jd.model_dump_json(),
        cv=state["cv"],
    )
    result = await asyncio.to_thread(chat_json_traced, prompt, role="thinking", agent="tailor")
    data = result.data
    matches = [RequirementMatch.model_validate(m) for m in data.get("matches", [])]
    report = MatchReport(jd=jd, matches=matches)
    draft = CVOutput(
        company=jd.company,
        role=jd.role,
        markdown=(data.get("markdown") or "").strip(),
        gap_report=report,
    ).model_dump(mode="json")

    trace = list(state.get("trace") or [])
    trace.append(
        TraceEntry(
            node="tailor",
            model=result.model,
            role=result.role,
            revision=revision,
            duration_ms=result.duration_ms,
            reasoning=result.reasoning,
            summary=f"Drafted {len(draft['markdown'])} chars, {len(matches)} requirement matches",
        ).model_dump(mode="json")
    )
    return {"draft": draft, "revision": revision, "trace": trace}
