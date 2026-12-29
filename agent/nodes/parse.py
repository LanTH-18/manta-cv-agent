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
    trace: list[dict] = []
    prompt = render_skill("parse")
    for page in state.get("raw_pages") or []:
        result = await asyncio.to_thread(chat_json_traced, prompt, page["markdown"], role="fast", agent="parse")
        jd = ParsedJD.model_validate({**result.data, "url": page["url"]})
        if not jd.requirements:
            raise ValueError("No job requirements found. Upload the complete job description as a file.")
        jds.append(jd.model_dump(mode="json"))
        trace.append(
            TraceEntry(
                node="parse",
                model=result.model,
                role=result.role,
                duration_ms=result.duration_ms,
                summary=f"Parsed {jd.company} — {jd.role} ({len(jd.requirements)} requirements)",
            ).model_dump(mode="json")
        )
    return {"jds": jds, "parse_traces": trace}
