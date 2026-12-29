"""Plan once per JD, reuse the evidence map through bounded writing and review."""
from __future__ import annotations

import os

from langgraph.graph import END, StateGraph

from agent.nodes.intake import intake_node
from agent.nodes.parse import parse_node
from agent.nodes.plan import plan_node
from agent.nodes.tailor import tailor_node
from agent.nodes.verify import verify_node
from agent.state import AgentState


def default_max_revisions() -> int:
    raw = (os.getenv("AGENT_MAX_REVISIONS") or "2").strip()
    try:
        return max(0, min(5, int(raw)))
    except ValueError:
        return 2


def select_jd_node(state: AgentState) -> dict:
    """Reset per-job state. Cache identity is checked once, before graph execution."""
    idx = state.get("current_index") or 0
    jds = state.get("jds") or []
    if idx >= len(jds):
        return {"current_jd": {}}

    return {
        "current_jd": jds[idx],
        "trace": state["parse_traces"][idx:idx + 1],
        "plan": None,
        "draft": None,
        "critique": None,
        "feedback": [],
        "previous_markdown": "",
        "revision": 0,
    }


def _route_after_verify(state: AgentState) -> str:
    critique = state.get("critique") or {}
    revision = state.get("revision") or 0
    max_rev = state.get("max_revisions")
    if max_rev is None:
        max_rev = default_max_revisions()
    if not critique.get("passed") and revision < max_rev:
        return "retry"
    return "finalize"


def _attach_metadata(state: AgentState) -> dict:
    draft = dict(state["draft"])
    draft["plan"] = state.get("plan")
    draft["critique"] = state.get("critique")
    draft["revisions"] = state.get("revision") or 0
    draft["trace"] = list(state.get("trace") or [])
    return draft


def finalize_jd_node(state: AgentState) -> dict:
    """Append the completed draft to outputs and advance the JD index."""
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
    graph.add_edge("select_jd", "plan")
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
    """Reuse a current plan, or rebuild it for a legacy draft lacking matches."""
    graph = StateGraph(AgentState)
    graph.add_node("plan", plan_node)
    graph.add_node("tailor", tailor_node)
    graph.add_node("verify", verify_node)
    graph.add_node("finalize_revision", finalize_revision_node)

    graph.set_conditional_entry_point(
        lambda state: "tailor" if (state.get("plan") or {}).get("matches") else "plan",
        {"plan": "plan", "tailor": "tailor"},
    )
    graph.add_edge("plan", "tailor")
    graph.add_edge("tailor", "verify")
    graph.add_conditional_edges(
        "verify",
        _route_after_verify,
        {"retry": "tailor", "finalize": "finalize_revision"},
    )
    graph.add_edge("finalize_revision", END)
    return graph.compile()
