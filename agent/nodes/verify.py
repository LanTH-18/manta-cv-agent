"""Node 5 (verify): deterministic PDF/structure checks + thinking-model fact critic."""
from __future__ import annotations

import asyncio
import json
import re

from agent.state import AgentState
from schemas import Critique, TailorPlan, TraceEntry
from tools.gap_closing import writer_context
from tools.llm import chat_json_traced
from tools.pdf_exporter import MAX_PAGES, pdf_bytes, render_document
from tools.prompts import render_skill

_H1 = re.compile(r"^#[ \t]+\S+", re.MULTILINE)
_H2 = re.compile(r"^##[ \t]+\S+", re.MULTILINE)


def _deterministic_checks(markdown_text: str):
    """Return the laid-out document, missing sections, and mandatory edits."""
    missing: list[str] = []
    fixes: list[str] = []
    text = (markdown_text or "").strip()

    if not text:
        missing.append("empty_markdown")
        fixes.append("Draft markdown is empty. Produce a complete tailored CV in Markdown.")
        return None, missing, fixes

    if not _H1.match(text) or len(_H1.findall(text)) != 1:
        missing.append("name_heading")
        fixes.append("Start the CV with a top-level `# Full Name` heading.")
    if not _H2.search(text):
        missing.append("section_headings")
        fixes.append("Include `##` Markdown section headings (e.g. Summary, Core Skills, Experience).")

    if re.search(r"(?im)^(?:#+\s*|\*\*)?(?:target titles|gap[- ]closing plan|missing proof)\b", text):
        fixes.append("Remove target titles and gap coaching. Keep only employer-facing CV content.")

    document = render_document(text)
    page_count = len(document.pages)
    if page_count > MAX_PAGES:
        fixes.append(
            f"Draft rendered to {page_count} A4 pages (hard maximum is {MAX_PAGES}). "
            "Drop all unrelated sections/items first (e.g. interests, hobbies, events, off-topic bullets), "
            "then tighten older roles and blank lines while keeping polished JD-relevant experience intact "
            f"so the rendered PDF fits strictly within {MAX_PAGES} A4 pages."
        )

    return document, missing, fixes


async def verify_node(state: AgentState) -> dict:
    """Verify page budget, Markdown structure, and fact-grounding against SOURCE CV."""
    draft = state["draft"]
    markdown_text = draft.get("markdown", "")
    revision = state.get("revision") or 0

    document, missing_sections, det_fixes = await asyncio.to_thread(
        _deterministic_checks, markdown_text
    )

    page_count = len(document.pages) if document is not None else 0
    if not page_count and not det_fixes:
        det_fixes.append("No printable pages. Return a complete CV in plain Markdown.")
    # Don't spend a critic call on a draft that already requires a layout rewrite.
    result = None
    if not det_fixes:
        payload = json.dumps({
            "jd": state["current_jd"],
            "source_cv": state["cv"],
            "matches": writer_context(TailorPlan.model_validate(state["plan"]))["matches"],
            "draft": markdown_text,
        }, ensure_ascii=False)
        result = await asyncio.to_thread(
            chat_json_traced, render_skill("verify"), payload, role="thinking", agent="verify"
        )
        review = Critique.model_validate(result.data)
    else:
        review = Critique(passed=False, fix_instructions=det_fixes)

    unsupported = review.unsupported_claims
    all_fixes = list(review.fix_instructions)
    passed = review.passed and not unsupported and not all_fixes
    if not passed and not all_fixes:
        all_fixes = [f"Correct unsupported claim: {claim}" for claim in unsupported] or [
            "Recheck each claim against the source and foreground the strongest relevant evidence."
        ]

    critique = Critique(
        passed=passed,
        page_count=page_count,
        unsupported_claims=unsupported,
        missing_sections=missing_sections,
        fix_instructions=all_fixes,
    )

    feedback = list(state.get("feedback") or [])
    if not passed:
        feedback = list(dict.fromkeys([*feedback, *all_fixes]))

    trace = list(state.get("trace") or [])
    trace.append(
        TraceEntry(
            node="verify",
            model=result.model if result else "",
            role=result.role if result else "layout",
            revision=revision,
            duration_ms=result.duration_ms if result else 0,
            summary=(
                f"passed={passed}, pages={page_count or '?'}/{MAX_PAGES}, "
                f"unsupported={len(unsupported)}, fixes={len(all_fixes)}"
            ),
        ).model_dump(mode="json")
    )

    if passed:
        draft = {**draft, "pdf_bytes": await asyncio.to_thread(pdf_bytes, document)}
    return {
        "draft": draft,
        "critique": critique.model_dump(mode="json"),
        "feedback": feedback,
        "trace": trace,
    }
