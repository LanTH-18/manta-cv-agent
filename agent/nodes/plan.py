"""Node 3 (plan): thinking model builds a fact-grounded tailoring plan before writing."""
from __future__ import annotations

import asyncio
import json

from agent.state import AgentState
from schemas import ParsedJD, TailorPlan, TraceEntry
from tools.gap_closing import ground_plan
from tools.llm import chat_json_traced
from tools.prompts import guideline_prompt, render_skill


async def plan_node(state: AgentState) -> dict:
    """Analyze JD vs source CV and produce a TailorPlan."""
    jd = ParsedJD.model_validate(state["current_jd"])
    prompt = render_skill(
        "plan",
        gap_closing=render_skill("gap_closing"),
        guidelines_block=guideline_prompt(state),
    )
    payload = json.dumps({"jd": jd.model_dump(), "source_cv": state["cv"]}, ensure_ascii=False)
    result = await asyncio.to_thread(chat_json_traced, prompt, payload, role="thinking", agent="plan")
    plan = ground_plan(TailorPlan.model_validate(result.data), jd, state["cv"])
    trace = list(state.get("trace") or [])
    trace.append(
        TraceEntry(
            node="plan",
            model=result.model,
            role=result.role,
            revision=0,
            duration_ms=result.duration_ms,
            summary=(
                f"Checked {len(plan.matches)} requirements, "
                f"{sum(m.status != 'matched' for m in plan.matches)} need more evidence"
            ),
        ).model_dump(mode="json")
    )
    return {"plan": plan.model_dump(mode="json"), "trace": trace}
