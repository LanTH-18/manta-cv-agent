from langgraph.graph import END, StateGraph
from typing_extensions import TypedDict
from schemas import CVOutput, MatchReport, ParsedJD, RequirementMatch
from pathlib import Path

from tools.jd_loader import load_jd_file
from tools.llm import chat_json
from tools.output_layout import try_load_existing
from tools.prompts import load_cv_guidelines, with_skill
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
        data = chat_json(
            with_skill(
                "parse",
                "Extract company, role, short summary, and explicit job requirements from this page. "
                "JSON keys: company, role, summary, requirements (array of strings). Do not infer missing facts.\n\n"
                + page["markdown"],
            )
        )
        jds.append({**data, "url": page["url"]})
    return {"jds": jds}


def tailor(state: State):
    outputs = []
    out_root = Path(state.get("output_dir") or "outputs")
    guidelines = (state.get("guidelines") or load_cv_guidelines()).strip()
    guidelines_block = ""
    if guidelines:
        guidelines_block = (
            "\n\nCV GENERATION GUIDELINES (follow for style and structure; "
            "never override fact-grounding or add unsupported claims):\n"
            + guidelines
            + "\n"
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
            with_skill(
                "tailor",
                "Compare job requirements only to the supplied CV source. "
                'JSON keys: "matches" (array of {requirement, evidence (string array), status: matched|partial|gap}) '
                'and "markdown" (string: tailored CV in Markdown). '
                "Evidence must quote or faithfully paraphrase source facts; never invent facts, dates, metrics, employers, or skills. "
                "The markdown CV must fit on at most 2 A4 pages using a tight dense format "
                "(compact summary, one-line skills, short single-line bullets); shorten or drop lower-priority detail if needed."
                + guidelines_block
                + "\nJD:\n"
                + jd.model_dump_json()
                + "\nSOURCE CV:\n"
                + state["cv"],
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
