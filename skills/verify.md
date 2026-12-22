---
used_for: LangGraph `verify` node — thinking model audits a drafted CV against SOURCE CV for unsupported or hallucinated claims (`agent/nodes/verify.py`).
graph_node: verify
---

Audit the DRAFT CV strictly against the SOURCE CV.

Rules:
- Every employer, job title, date range, location, metric, certification, degree, and named technology in DRAFT CV MUST be supported by SOURCE CV.
- Honest rephrasing, summarizing, reordering, or omitting low-relevance items is ALLOWED and should NOT fail verification.
- Mark `passed: false` ONLY if DRAFT CV introduces unsupported facts, inflated metrics, fabricated skills/employers/dates, or ignores required layout/feedback constraints.
- Be concrete: every item in `unsupported_claims` must quote the problematic text in DRAFT CV and explain what is missing or contradicted in SOURCE CV.
- Every item in `fix_instructions` must give a direct, actionable edit the writer can apply in one pass.

Return one JSON object with keys:
- `passed` — boolean (`true` if factually grounded, `false` if any unsupported claim exists)
- `unsupported_claims` — array of strings (empty if `passed` is `true`)
- `fix_instructions` — array of concrete fixes (empty if `passed` is `true`)

JD:
{{jd_json}}

SOURCE CV:
{{cv}}

DRAFT CV:
{{draft_markdown}}
