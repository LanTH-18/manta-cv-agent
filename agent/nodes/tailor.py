"""Node 4 (tailor): thinking model writes or revises the CV draft from plan + feedback."""
from __future__ import annotations

import asyncio
import json

from agent.state import AgentState
from schemas import CVOutput, MatchReport, ParsedJD, TailorPlan, TraceEntry
from tools.gap_closing import writer_context
from tools.llm import chat_json_traced
from tools.prompts import guideline_prompt, render_skill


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

    plan = TailorPlan.model_validate(state["plan"])
    prompt = render_skill("tailor", guidelines_block=guideline_prompt(state))
    payload = json.dumps({
        "jd": jd.model_dump(),
        "source_cv": state["cv"],
        "plan": writer_context(plan),
        "feedback": state.get("feedback", []),
        "previous_draft": prev_md,
    }, ensure_ascii=False)
    result = await asyncio.to_thread(chat_json_traced, prompt, payload, role="thinking", agent="tailor")
    report = MatchReport(jd=jd, matches=plan.matches)
    draft = CVOutput(
        company=jd.company,
        role=jd.role,
        markdown=(result.data.get("markdown") or "").strip(),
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
            summary=f"Drafted {len(draft['markdown'])} chars",
        ).model_dump(mode="json")
    )
    return {"draft": draft, "revision": revision, "trace": trace}
