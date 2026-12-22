"""Node 5 (verify): deterministic PDF/structure checks + thinking-model fact critic."""
from __future__ import annotations

import asyncio
import re

from agent.state import AgentState
from schemas import Critique, ParsedJD, TraceEntry
from tools.llm import chat_json_traced
from tools.pdf_exporter import MAX_PAGES, count_pages
from tools.prompts import render_skill

_H1 = re.compile(r"^#\s+\S+", re.MULTILINE)
_H2 = re.compile(r"^##\s+\S+", re.MULTILINE)


def _deterministic_checks(markdown_text: str) -> tuple[int, list[str], list[str]]:
    """Run fast, zero-cost checks before invoking the critic LLM."""
    missing: list[str] = []
    fixes: list[str] = []
    text = (markdown_text or "").strip()

    if not text:
        missing.append("empty_markdown")
        fixes.append("Draft markdown is empty. Produce a complete tailored CV in Markdown.")
        return 0, missing, fixes

    if not _H1.search(text):
        missing.append("name_heading")
        fixes.append("Start the CV with a top-level `# Full Name` heading.")
    if not _H2.search(text):
        missing.append("section_headings")
        fixes.append("Include `##` Markdown section headings (e.g. Summary, Core Skills, Experience).")

    page_count = 0
    try:
        page_count = count_pages(text)
    except Exception:
        # Allow local runs without WeasyPrint system libs to continue cleanly.
        page_count = 0

    if page_count > MAX_PAGES:
        fixes.append(
            f"Draft rendered to {page_count} A4 pages (maximum is {MAX_PAGES}). "
            "Trim older roles, shorten bullets to 1 line each, and reduce blank lines "
            f"so the rendered PDF fits within {MAX_PAGES} pages."
        )

    return page_count, missing, fixes


async def verify_node(state: AgentState) -> dict:
    """Verify page budget, Markdown structure, and fact-grounding against SOURCE CV."""
    jd = ParsedJD.model_validate(state["current_jd"])
    draft = state["draft"]
    markdown_text = draft.get("markdown", "")
    revision = state.get("revision") or 0

    page_count, missing_sections, det_fixes = await asyncio.to_thread(
        _deterministic_checks, markdown_text
    )

    prompt = render_skill(
        "verify",
        jd_json=jd.model_dump_json(),
        cv=state["cv"],
        draft_markdown=markdown_text,
    )
    result = await asyncio.to_thread(chat_json_traced, prompt, role="thinking", agent="verify")
    data = result.data

    unsupported = [str(x).strip() for x in (data.get("unsupported_claims") or []) if str(x).strip()]
    llm_fixes = [str(x).strip() for x in (data.get("fix_instructions") or []) if str(x).strip()]
    llm_passed = bool(data.get("passed", len(unsupported) == 0))

    all_fixes = [*det_fixes, *llm_fixes]
    if unsupported and not llm_fixes:
        all_fixes.extend(f"Remove or correct unsupported claim: {claim}" for claim in unsupported)

    passed = (
        not missing_sections
        and (page_count == 0 or page_count <= MAX_PAGES)
        and llm_passed
        and not unsupported
    )

    critique = Critique(
        passed=passed,
        page_count=page_count,
        unsupported_claims=unsupported,
        missing_sections=missing_sections,
        fix_instructions=all_fixes,
    )

    feedback = list(state.get("feedback") or [])
    if not passed:
        feedback.extend(all_fixes)

    trace = list(state.get("trace") or [])
    trace.append(
        TraceEntry(
            node="verify",
            model=result.model,
            role=result.role,
            revision=revision,
            duration_ms=result.duration_ms,
            reasoning=result.reasoning,
            summary=(
                f"passed={passed}, pages={page_count or '?'}/{MAX_PAGES}, "
                f"unsupported={len(unsupported)}, fixes={len(all_fixes)}"
            ),
        ).model_dump(mode="json")
    )

    return {
        "critique": critique.model_dump(mode="json"),
        "feedback": feedback,
        "trace": trace,
    }
