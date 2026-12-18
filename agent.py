"""LangGraph pipeline: scrape JD → parse facts → tailor CV.

Entry points: discord_bot.py (/cvforge) and cli.py.
Prompts live in skills/*.md; this file only wires the steps.
"""
from pathlib import Path

from langgraph.graph import END, StateGraph
from typing_extensions import TypedDict

from schemas import CVOutput, MatchReport, ParsedJD, RequirementMatch
from tools.jd_loader import load_jd_file
from tools.llm import chat_json
from tools.output_layout import try_load_existing
from tools.prompts import load_cv_guidelines, render_guidelines_block, render_skill
from tools.scraper import scrape_jd


class State(TypedDict, total=False):
    """Shared bag passed from node to node. total=False means every key is optional."""

    urls: list[str]  # JD links from Discord/CLI
    jd_files: list[dict]  # uploads: {"name", "bytes"}
    cv: str  # full text of master_cv.md
    guidelines: str  # optional override; otherwise loaded from cv_guidelines.md
    output_dir: str  # where drafts are saved; also used to skip re-tailoring
    jds: list[dict]  # after scrape: raw pages; after parse: structured JD dicts
    outputs: list[dict]  # one tailored CV (or cached reuse) per JD


async def scrape(state: State):
    """Node 1: turn URLs and uploaded files into {url, markdown, error} pages."""
    import asyncio

    urls = state.get("urls") or []
    files = state.get("jd_files") or []
    # URLs can be fetched in parallel; files are local and cheap to read.
    scraped = await asyncio.gather(*(scrape_jd(url) for url in urls))
    loaded = [load_jd_file(f["name"], f["bytes"]) for f in files]
    return {"jds": [*scraped, *loaded]}


def parse(state: State):
    """Node 2: LLM extracts company, role, summary, requirements from each JD."""
    jds = []
    for page in state["jds"]:
        if page["error"]:
            raise RuntimeError(f"Could not scrape {page['url']}: {page['error']}")
        # Prompt body is skills/parse.md; {{jd_markdown}} is filled in here.
        data = chat_json(render_skill("parse", jd_markdown=page["markdown"]))
        jds.append({**data, "url": page["url"]})
    return {"jds": jds}


def tailor(state: State):
    """Node 3: match JD vs master CV and write a draft — or reuse a saved folder."""
    outputs = []
    out_root = Path(state.get("output_dir") or "outputs")
    # Local cv_guidelines.md is wrapped by skills/guidelines.md when the file exists.
    guidelines_block = render_guidelines_block(state.get("guidelines") or load_cv_guidelines())
    for raw in state["jds"]:
        jd = ParsedJD.model_validate(raw)
        # Folder name is a slug of company + role, e.g. outputs/aitomatic-fde/
        existing = try_load_existing(out_root, jd.company, jd.role)
        if existing:
            outputs.append(
                CVOutput(
                    company=jd.company,
                    role=jd.role,
                    markdown=existing["markdown"],
                    gap_report=MatchReport.model_validate(existing["gap_report"]),
                ).model_dump(mode="json")
                | {"cached": True}  # callers skip rewriting files when this is set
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
        report = MatchReport(jd=jd, matches=[RequirementMatch.model_validate(m) for m in data.get("matches", [])])
        outputs.append(CVOutput(company=jd.company, role=jd.role, markdown=data.get("markdown", ""), gap_report=report).model_dump(mode="json"))
    return {"outputs": outputs}


def build_graph():
    """Compile the three-node graph. Callers use: await build_graph().ainvoke(payload)."""
    graph = StateGraph(State)
    for name, fn in [("scrape", scrape), ("parse", parse), ("tailor", tailor)]:
        graph.add_node(name, fn)
    graph.set_entry_point("scrape")
    graph.add_edge("scrape", "parse")
    graph.add_edge("parse", "tailor")
    graph.add_edge("tailor", END)
    return graph.compile()
