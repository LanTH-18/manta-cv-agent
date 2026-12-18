from langgraph.graph import END, StateGraph
from typing_extensions import TypedDict
from schemas import CVOutput, MatchReport, ParsedJD, RequirementMatch
from pathlib import Path

from tools.jd_loader import load_jd_file
from tools.llm import chat_json
from tools.output_layout import try_load_existing
from tools.prompts import load_cv_guidelines, render_guidelines_block, render_skill
from tools.scraper import scrape_jd


class State(TypedDict, total=False):
    urls: list[str]
    jd_files: list[dict]  # items: {"name", "bytes"}
    cv: str
    guidelines: str  # optional override; default from cv_guidelines.md
    output_dir: str  # defaults to outputs; used to skip re-tailoring when draft exists
    jds: list[dict]
    outputs: list[dict]


async def scrape(state: State):
    import asyncio

    urls = state.get("urls") or []
    files = state.get("jd_files") or []
    scraped = await asyncio.gather(*(scrape_jd(url) for url in urls))
    loaded = [load_jd_file(f["name"], f["bytes"]) for f in files]
    return {"jds": [*scraped, *loaded]}


def parse(state: State):
    jds = []
    for page in state["jds"]:
        if page["error"]:
            raise RuntimeError(f"Could not scrape {page['url']}: {page['error']}")
        data = chat_json(render_skill("parse", jd_markdown=page["markdown"]))
        jds.append({**data, "url": page["url"]})
    return {"jds": jds}


def tailor(state: State):
    outputs = []
    out_root = Path(state.get("output_dir") or "outputs")
    guidelines_block = render_guidelines_block(state.get("guidelines") or load_cv_guidelines())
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
        report = MatchReport(jd=jd, matches=[RequirementMatch.model_validate(m) for m in data.get("matches", [])])
        outputs.append(CVOutput(company=jd.company, role=jd.role, markdown=data.get("markdown", ""), gap_report=report).model_dump(mode="json"))
    return {"outputs": outputs}


def build_graph():
    graph = StateGraph(State)
    for name, fn in [("scrape", scrape), ("parse", parse), ("tailor", tailor)]: graph.add_node(name, fn)
    graph.set_entry_point("scrape"); graph.add_edge("scrape", "parse"); graph.add_edge("parse", "tailor"); graph.add_edge("tailor", END)
    return graph.compile()
