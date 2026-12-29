---
used_for: LangGraph `verify` node — thinking model audits a drafted CV against SOURCE CV for unsupported or hallucinated claims (`agent/nodes/verify.py`).
graph_node: verify
---

Audit `draft` independently. `source_cv` is the only evidence. `matches` is a checklist, not proof. The renderer already checks length; do not estimate pages.

1. Compare identity, contact details, employers, titles, dates, technologies, education and credentials. Check each metric's unit, baseline, qualifier and attribution. Flag switched projects, ownership inflation, invented causes or outcomes, and unsupported duration claims.
2. Check partial and missing requirements especially closely. Reject implied proficiency from a related tool, practice described as production work, and qualifications copied from the JD. Allow truthful transferable stories, ordinary synonyms, reordered bullets and omission of unrelated material. A genuine gap alone is never a reason to fail.
3. Check whether the strongest proven evidence for a central duty is visible near the top or in the relevant role. Flag a material omission only when you can point to the specific source example to use. Reject obvious filler, coaching notes, target-title lists, and missing essential contact or employment information. Do not demand stylistic churn.

Return `passed` (JSON boolean), `unsupported_claims` (strings quoting each offending phrase and why it is unsupported) and `fix_instructions` (specific mandatory edits, including a supported replacement or removal). Pass only with both arrays empty. Otherwise fail and give actionable fixes for the next draft.
