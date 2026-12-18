---
used_for: LangGraph `parse` node — LLM prompt to extract company, role, summary, and requirements from scraped JD markdown (`agent.parse` → `tools/llm.chat_json` + this file).
graph_node: parse
---

Extract company, role, short summary, and explicit job requirements from the job description below.

Rules:
- Extract only what the JD states. Do not infer missing company, seniority, salary, or skills.
- Requirements must be concrete items a CV can be matched against.
- If a field is absent, use a neutral unknown value. Do not guess.
- Return one JSON object with keys: `company`, `role`, `summary`, `requirements` (array of strings).

JOB DESCRIPTION:

{{jd_markdown}}