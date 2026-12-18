"""LangGraph pipeline: scrape JD → parse facts → tailor CV.

LLM steps use tools/llm.chat_json and skills/*.md. Entry points call pipeline.run_for_profile().
"""
from __future__ import annotations

import asyncio
from pathlib import Path

from langgraph.graph import END, StateGraph
from typing_extensions import TypedDict

from schemas import CVOutput, MatchReport, ParsedJD, RequirementMatch
from tools.jd_loader import load_jd_file
from tools.llm import chat_json
from tools.output_layout import try_load_existing
from tools.prompts import load_cv_guidelines, render_guidelines_block, render_skill
from tools.scraper import scrape_jd

_GRAPH = None


class State(TypedDict, total=False):
    """Shared bag passed from node to node. total=False means every key is optional."""

    urls: list[str]
    jd_files: list[dict]  # {"name", "bytes"}
    cv: str
    guidelines: str
    guidelines_path: str
    output_dir: str
    jds: list[dict]
    outputs: list[dict]


async def scrape(state: State):
    """Node 1: turn URLs and uploaded files into {url, markdown, error} pages."""
    urls = state.get("urls") or []
    files = state.get("jd_files") or []
    scraped = await asyncio.gather(*(scrape_jd(url) for url in urls))
    loaded = [load_jd_file(f["name"], f["bytes"]) for f in files]
    return {"jds": [*scraped, *loaded]}


def parse(state: State):
    """Node 2: LLM extracts company, role, summary, requirements from each JD."""
    jds = []
    for page in state["jds"]:
        if page["error"]:
            raise RuntimeError(f"Could not scrape {page['url']}: {page['error']}")
        data = chat_json(render_skill("parse", jd_markdown=page["markdown"]))
        jds.append({**data, "url": page["url"]})
    return {"jds": jds}


def tailor(state: State):
    """Node 3: match JD vs profile CV — or reuse a saved folder for that job."""
    outputs = []
    out_root = Path(state.get("output_dir") or "outputs")
    guidelines_block = render_guidelines_block(
        state.get("guidelines") or load_cv_guidelines(state.get("guidelines_path"))
    )
    for raw in state["jds"]:
        jd = ParsedJD.model_validate(raw)
        existing = try_load_existing(out_root, jd.company, jd.role)
        if existing:
            outputs.append(
                CVOutput(
                    company=jd.company,
                    role=jd.role,
                    markdown=existing["markdown"],
                    gap_report=MatchReport.model_validate(existing["gap_report"]),
                ).model_dump(mode="json")
                | {"cached": True}
            )
            continue
        data = chat_json(
            render_skill(
                "tailor",
                guidelines_block=("\n\n" + guidelines_block + "\n") if guidelines_block else "",
                jd_json=jd.model_dump_json(),
                cv=state["cv"],
            )
        )
        matches = [RequirementMatch.model_validate(m) for m in data.get("matches", [])]
        report = MatchReport(jd=jd, matches=matches)
        outputs.append(
            CVOutput(
                company=jd.company,
                role=jd.role,
                markdown=data.get("markdown", ""),
                gap_report=report,
            ).model_dump(mode="json")
        )
    return {"outputs": outputs}


def build_graph():
    """Compile the three-node graph."""
    graph = StateGraph(State)
    graph.add_node("scrape", scrape)
    graph.add_node("parse", parse)
    graph.add_node("tailor", tailor)
    graph.set_entry_point("scrape")
    graph.add_edge("scrape", "parse")
    graph.add_edge("parse", "tailor")
    graph.add_edge("tailor", END)
    return graph.compile()


def get_graph():
    """Compile once per process; Discord and CLI reuse the same graph."""
    global _GRAPH
    if _GRAPH is None:
        _GRAPH = build_graph()
    return _GRAPH