"""Node 2 (parse): fast-model extraction of company, role, summary, and requirements."""
from __future__ import annotations

import asyncio

from agent.state import AgentState
from schemas import ParsedJD, TraceEntry
from tools.llm import chat_json_traced
from tools.prompts import render_skill


async def parse_node(state: AgentState) -> dict:
    """Extract structured ParsedJD objects from raw scraped/loaded pages."""
    jds: list[dict] = []
    trace: list[dict] = list(state.get("trace") or [])
    for page in state.get("raw_pages") or []:
        prompt = render_skill("parse", jd_markdown=page["markdown"])
        result = await asyncio.to_thread(chat_json_traced, prompt, role="fast", agent="parse")
        jd = ParsedJD.model_validate({**result.data, "url": page["url"]})
        jds.append(jd.model_dump(mode="json"))
        trace.append(
            TraceEntry(
                node="parse",
                model=result.model,
                role=result.role,
                duration_ms=result.duration_ms,
                reasoning=result.reasoning,
                summary=f"Parsed {jd.company} — {jd.role} ({len(jd.requirements)} requirements)",
            ).model_dump(mode="json")
        )
    return {"jds": jds, "trace": trace}
