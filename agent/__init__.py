"""Manta CV Agent — LangGraph agentic thinking engine."""
from __future__ import annotations

from agent.graph import build_graph, build_revision_graph, default_max_revisions

_GRAPH = None
_REVISION_GRAPH = None


def get_graph():
    """Compile main graph once per process; Discord and CLI reuse it."""
    global _GRAPH
    if _GRAPH is None:
        _GRAPH = build_graph()
    return _GRAPH


def get_revision_graph():
    """Compile revision graph once per process for human-in-the-loop edits."""
    global _REVISION_GRAPH
    if _REVISION_GRAPH is None:
        _REVISION_GRAPH = build_revision_graph()
    return _REVISION_GRAPH


__all__ = [
    "build_graph",
    "build_revision_graph",
    "default_max_revisions",
    "get_graph",
    "get_revision_graph",
]
