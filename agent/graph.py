"""LangGraph wiring for Manta CV Agent.

Main graph:
    intake -> parse -> select_jd
        ├── (cached folder) -> finalize_jd
        └── (new job)       -> plan -> tailor -> verify
                                         ▲         │
                                         └─(retry)─┘
                                                   └──(pass or max_revisions) -> finalize_jd
    finalize_jd -> (more JDs?) -> select_jd | END

Revision graph (used by Discord "Request changes" modal / CLI feedback):
    tailor -> verify --(retry)--> tailor
                  └──(pass or max_revisions) -> finalize_revision -> END
"""
from __future__ import annotations

import os
from pathlib import Path

from langgraph.graph import END, StateGraph

from agent.nodes.intake import intake_node
from agent.nodes.parse import parse_node
from agent.nodes.plan import plan_node
from agent.nodes.tailor import tailor_node
from agent.nodes.verify import verify_node
from agent.state import AgentState
from schemas import CVOutput, MatchReport, ParsedJD
from tools.output_layout import try_load_existing


def default_max_revisions() -> int:
    raw = (os.getenv("AGENT_MAX_REVISIONS") or "2").strip()
    try:
        return max(0, min(5, int(raw)))
    except ValueError:
        return 2


def select_jd_node(state: AgentState) -> dict:
    """Pick the next parsed JD and check if an output folder already exists on disk."""
    idx = state.get("current_index") or 0
    jds = state.get("jds") or []
    if idx >= len(jds):
        return {"current_jd": {}}

    raw = jds[idx]
    jd = ParsedJD.model_validate(raw)
    out_root = Path(state.get("output_dir") or "outputs")
    existing = try_load_existing(out_root, jd.company, jd.role)
    if existing:
        cached_item = (
            CVOutput(
                company=jd.company,
                role=jd.role,
                markdown=existing["markdown"],
                gap_report=MatchReport.model_validate(existing["gap_report"]),
            ).model_dump(mode="json")
            | {"cached": True}
        )
        for extra in ("plan", "critique", "revisions", "trace"):
            if extra in existing:
                cached_item[extra] = existing[extra]
        return {
            "current_jd": raw,
            "draft": cached_item,
            "plan": existing.get("plan"),
            "critique": existing.get("critique"),
            "feedback": [],
            "previous_markdown": "",
            "revision": existing.get("revisions", 0),
        }

    return {
        "current_jd": raw,
        "plan": None,
        "draft": None,
        "critique": None,
        "feedback": [],
        "previous_markdown": "",
        "revision": 0,
    }


def _route_after_select(state: AgentState) -> str:
    if not state.get("current_jd"):
        return "done"
    if (state.get("draft") or {}).get("cached"):
        return "cached"
    return "plan"


def _route_after_verify(state: AgentState) -> str:
    critique = state.get("critique") or {}
    revision = state.get("revision") or 0
    max_rev = state.get("max_revisions")
    if max_rev is None:
        max_rev = default_max_revisions()
    if not critique.get("passed", True) and revision < max_rev:
        return "retry"
    return "finalize"


def _attach_metadata(state: AgentState) -> dict:
    draft = dict(state["draft"])
    if not draft.get("cached"):
        draft["plan"] = state.get("plan")
        draft["critique"] = state.get("critique")
        draft["revisions"] = state.get("revision") or 0
        draft["trace"] = list(state.get("trace") or [])
    return draft


def finalize_jd_node(state: AgentState) -> dict:
    """Append the completed (or cached) draft to outputs and advance the JD index."""
    outputs = list(state.get("outputs") or [])
    outputs.append(_attach_metadata(state))
    return {
        "outputs": outputs,
        "current_index": (state.get("current_index") or 0) + 1,
        "trace": [],
    }


def _route_after_finalize(state: AgentState) -> str:
    idx = state.get("current_index") or 0
    jds = state.get("jds") or []
    return "next" if idx < len(jds) else "done"


def finalize_revision_node(state: AgentState) -> dict:
    """Return the revised single-JD draft with updated critique and trace."""
    return {"outputs": [_attach_metadata(state)]}


def build_graph():
    """Compile the full agentic graph: intake -> parse -> [plan -> tailor <-> verify]."""
    graph = StateGraph(AgentState)
    graph.add_node("intake", intake_node)
    graph.add_node("parse", parse_node)
    graph.add_node("select_jd", select_jd_node)
    graph.add_node("plan", plan_node)
    graph.add_node("tailor", tailor_node)
    graph.add_node("verify", verify_node)
    graph.add_node("finalize_jd", finalize_jd_node)

    graph.set_entry_point("intake")
    graph.add_edge("intake", "parse")
    graph.add_edge("parse", "select_jd")
    graph.add_conditional_edges(
        "select_jd",
        _route_after_select,
        {"cached": "finalize_jd", "plan": "plan", "done": END},
    )
    graph.add_edge("plan", "tailor")
    graph.add_edge("tailor", "verify")
    graph.add_conditional_edges(
        "verify",
        _route_after_verify,
        {"retry": "tailor", "finalize": "finalize_jd"},
    )
    graph.add_conditional_edges(
        "finalize_jd",
        _route_after_finalize,
        {"next": "select_jd", "done": END},
    )
    return graph.compile()


def build_revision_graph():
    """Compile the human-feedback revision loop: tailor <-> verify -> finalize."""
    graph = StateGraph(AgentState)
    graph.add_node("tailor", tailor_node)
    graph.add_node("verify", verify_node)
    graph.add_node("finalize_revision", finalize_revision_node)

    graph.set_entry_point("tailor")
    graph.add_edge("tailor", "verify")
    graph.add_conditional_edges(
        "verify",
        _route_after_verify,
        {"retry": "tailor", "finalize": "finalize_revision"},
    )
    graph.add_edge("finalize_revision", END)
    return graph.compile()
