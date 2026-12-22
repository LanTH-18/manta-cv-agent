---
used_for: LangGraph `tailor` node — thinking model drafts or revises the tailored CV markdown and requirement match report using the plan and any verification/human feedback (`agent/nodes/tailor.py`).
graph_node: tailor
---

Compare job requirements only to the supplied SOURCE CV and write a tailored CV draft.

Rules:
- Source of truth is SOURCE CV only. Never invent employers, dates, metrics, titles, certifications, or skills.
- Match each JD requirement to evidence from SOURCE CV: `matched`, `partial`, or `gap`.
- Evidence must quote or faithfully paraphrase SOURCE CV.
- Follow the TAILORING PLAN when provided, and apply EVERY item in REVISION FEEDBACK if this is a revision pass.
- The CV markdown must fit on **at most 2 A4 pages**. Use a **tight, dense layout**.
- **Tight format:** `# Name` heading, one-line contact under the name (no separate “target titles” or headline role list—position the candidate via the summary and experience for the **JD role** from the parsed job); `##` section headings; summary <= 3 lines; core skills as one compact line (comma- or pipe-separated); role lines as `### Company — Title | dates` with **3–4 short bullets** each; education/certs on few lines.
- Ignore any `Target titles` metadata if it appeared in SOURCE CV; never copy that block into `markdown`.
- Bullets: strong verb, outcome, and key tech in **one line** when possible. No filler, minimal blank lines.
- Drop older or low-relevance detail before overflowing the 2-page limit.

Return one JSON object with keys:
- `matches` — array of `{ "requirement", "evidence" (string array), "status": "matched"|"partial"|"gap" }`
- `markdown` — tailored CV in Markdown

{{guidelines_block}}
{{plan_block}}
{{feedback_block}}

JD:
{{jd_json}}

SOURCE CV:
{{cv}}
