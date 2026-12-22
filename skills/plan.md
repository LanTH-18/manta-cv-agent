---
used_for: LangGraph `plan` node — thinking model analyzes JD vs SOURCE CV and builds a concrete tailoring plan before drafting (`agent/nodes/plan.py`).
graph_node: plan
---

Analyze the job description against the supplied SOURCE CV and design a tailoring strategy before writing the CV.

Rules:
- Source of truth is SOURCE CV only. Never invent employers, dates, metrics, titles, certifications, or skills.
- Rank the JD requirements from highest to lowest impact for this role.
- Select only real evidence (projects, outcomes, tech stack, metrics) from SOURCE CV that supports those requirements.
- Explicitly list requirements that have no evidence in SOURCE CV under `explicit_gaps` so the writer never fabricates them.
- Plan what older or lower-relevance details to trim or drop so the final CV fits strictly within **2 A4 pages**.

Return one JSON object with keys:
- `target_positioning` — one concise sentence aligned with the **JD role** (from parsed job), not a generic title list from SOURCE CV
- `priority_requirements` — array of top JD requirements in priority order
- `selected_evidence` — array of concrete CV facts/bullets to emphasize first
- `explicit_gaps` — array of JD requirements not supported by SOURCE CV
- `drop_for_space` — array of lower-relevance items in SOURCE CV to shorten or omit to fit 2 A4 pages
- `structure_notes` — array of short layout/ordering reminders for the writer

{{guidelines_block}}

JD:
{{jd_json}}

SOURCE CV:
{{cv}}
