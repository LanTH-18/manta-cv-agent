"""Node 3 (plan): thinking model builds a fact-grounded tailoring plan before writing."""
from __future__ import annotations

import asyncio

from agent.state import AgentState
from schemas import ParsedJD, TailorPlan, TraceEntry
from tools.llm import chat_json_traced
from tools.prompts import load_cv_guidelines, render_guidelines_block, render_skill


def _guidelines_text(state: AgentState) -> str:
    raw = state.get("guidelines")
    if raw is None:
        raw = load_cv_guidelines(state.get("guidelines_path"))
    block = render_guidelines_block(raw)
    return ("\n\n" + block + "\n") if block else ""


async def plan_node(state: AgentState) -> dict:
    """Analyze JD vs source CV and produce a TailorPlan."""
    jd = ParsedJD.model_validate(state["current_jd"])
    prompt = render_skill(
        "plan",
        guidelines_block=_guidelines_text(state),
        jd_json=jd.model_dump_json(),
        cv=state["cv"],
    )
    result = await asyncio.to_thread(chat_json_traced, prompt, role="thinking", agent="plan")
    plan = TailorPlan.model_validate(result.data)
    trace = list(state.get("trace") or [])
    trace.append(
        TraceEntry(
            node="plan",
            model=result.model,
            role=result.role,
            revision=0,
            duration_ms=result.duration_ms,
            reasoning=result.reasoning,
            summary=(
                f"Prioritized {len(plan.priority_requirements)} reqs, "
                f"{len(plan.selected_evidence)} evidence items, "
                f"{len(plan.explicit_gaps)} gaps"
            ),
        ).model_dump(mode="json")
    )
    return {"plan": plan.model_dump(mode="json"), "trace": trace}
