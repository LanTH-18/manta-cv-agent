---
used_for: LangGraph `tailor` node — LLM prompt to match JD requirements to the master CV and produce `matches` + CV `markdown` (`agent.tailor` → `tools/llm.chat_json` + this file).
graph_node: tailor
---

Compare job requirements only to the supplied CV source.

Rules:
- Source of truth is SOURCE CV only. Never invent employers, dates, metrics, titles, or skills.
- Match each JD requirement to evidence from the source CV: `matched`, `partial`, or `gap`.
- Evidence must quote or faithfully paraphrase the source CV.
- Tailor emphasis and order to the JD. Do not add experience the candidate does not have.
- The CV markdown must fit on **at most 2 A4 pages**. Use a **tight, dense layout**.
- **Tight format:** one-line contact under the name; summary ≤ 3 lines; core skills as one compact line (comma- or pipe-separated); role lines as `### Company — Title | dates` with **3–4 short bullets** each; education/certs on few lines.
- Bullets: strong verb, outcome, and key tech in **one line** when possible. No filler, minimal blank lines.
- Drop older or low-relevance detail before overflowing the page limit.

Return one JSON object with keys:
- `matches` — array of `{ "requirement", "evidence" (string array), "status": "matched"|"partial"|"gap" }`
- `markdown` — tailored CV in Markdown

{{guidelines_block}}

JD:
{{jd_json}}

SOURCE CV:
{{cv}}