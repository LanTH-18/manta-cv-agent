---
used_for: LangGraph `plan` node — thinking model analyzes JD vs SOURCE CV and builds a concrete tailoring plan before drafting (`agent/nodes/plan.py`).
graph_node: plan
---

Plan a role-specific CV for a recruiter and hiring manager. `jd` sets priorities; `source_cv` is the only factual authority. Do not infer a title, duration, result, client, tool or credential. Do not combine achievements from different projects into a single causal claim.

Return one object with:
- `priority_requirements`: an ordered array of verbatim JD requirements. Put essential qualifications and core responsibilities ahead of preferences.
- `matches`: the evidence map specified below.
- `target_positioning`: one precise sentence about the candidate's strongest demonstrated fit, not a borrowed JD title.
- `structure_notes`: short strings identifying the best two or three examples to lead with, each tied to its actual role. For transferable work, name the shared problem, action and documented result. If there is no measured outcome, use the deliverable. Keep coaching out of these notes.
- `drop_for_space`: short strings naming unrelated projects, repeated skills and off-topic activities to omit. Protect the strongest relevant evidence, even from older roles. Budget at most two A4 pages.

{{gap_closing}}

{{guidelines_block}}
