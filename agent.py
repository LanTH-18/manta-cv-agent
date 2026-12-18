import json
import os
from langgraph.graph import END, StateGraph
from openai import OpenAI
from typing_extensions import TypedDict
from schemas import CVOutput, MatchReport, ParsedJD, RequirementMatch
from tools.jd_loader import load_jd_file
from tools.scraper import scrape_jd


class State(TypedDict, total=False):
    urls: list[str]
    jd_files: list[dict]  # items: {"name", "bytes"}
    cv: str
    jds: list[dict]
    outputs: list[dict]


def _json(prompt: str) -> dict:
    client = OpenAI()
    response = client.chat.completions.create(model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
        response_format={"type": "json_object"}, messages=[{"role": "system", "content": prompt}])
    return json.loads(response.choices[0].message.content or "{}")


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
        data = _json("Extract company, role, short summary, and explicit job requirements from this page. Return JSON with company, role, summary, requirements (array). Do not infer missing facts.\n\n" + page["markdown"])
        jds.append({**data, "url": page["url"]})
    return {"jds": jds}


def tailor(state: State):
    outputs = []
    for raw in state["jds"]:
        jd = ParsedJD.model_validate(raw)
        data = _json("Compare job requirements only to the supplied CV source. Return JSON: matches [{requirement,evidence[],status matched|partial|gap}], markdown. Evidence must quote or faithfully paraphrase source facts; never invent facts, dates, metrics, employers, or skills. Include only supported facts in CV.\nJD:\n" + jd.model_dump_json() + "\nSOURCE CV:\n" + state["cv"])
        report = MatchReport(jd=jd, matches=[RequirementMatch.model_validate(m) for m in data.get("matches", [])])
        outputs.append(CVOutput(company=jd.company, role=jd.role, markdown=data.get("markdown", ""), gap_report=report).model_dump(mode="json"))
    return {"outputs": outputs}


def build_graph():
    graph = StateGraph(State)
    for name, fn in [("scrape", scrape), ("parse", parse), ("tailor", tailor)]: graph.add_node(name, fn)
    graph.set_entry_point("scrape"); graph.add_edge("scrape", "parse"); graph.add_edge("parse", "tailor"); graph.add_edge("tailor", END)
    return graph.compile()
