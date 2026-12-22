# CV generation guidelines

Edit **`cv_guidelines.md`** (copy from this file) to steer tone, structure, and emphasis.  
At tailor time the agent injects this file via **`skills/guidelines.md`** (see `skills/README.md`).  
The agent still must not invent facts—only reorganize and phrase what appears in **`master_cv.md`**.

## Tone and voice

- Professional, direct, active voice.
- Customer-facing roles: lead with outcomes and collaboration with SRE / product owners.
- Technical depth: name platforms and tools only when supported by the master CV.

## Structure

- Hard limit: **2 A4 pages maximum**. Prefer 1 page when the JD allows.
- Sections: Summary → Core skills → Experience (reverse chronological) → Education → Certifications.
- 3–5 bullets per recent role; older roles can be shorter.

## Tailoring rules

- Use the **JD role** for positioning; optional **Target titles** lines in the master CV are notes only and must not appear in the tailored CV.
- Mirror JD keywords only when your master CV supports them (same skill, employer, or project).
- Put the strongest JD-aligned bullets for the target role first.
- Do not add skills, certs, dates, or metrics that are not in the master CV.

## Gap handling

- In the gap report, mark unsupported JD requirements as `gap`—do not fabricate experience.
- In the CV markdown, omit or minimize gaps; do not pad with generic filler.

## Formatting (tight density)

- Use Markdown headings (`##`, `###`) consistent with the PDF template.
- Minimize whitespace: avoid extra blank lines between bullets or sections.
- Bullets: one line each when possible; strong verb + result + stack.
- **Core skills:** one dense line or two, not long lists.
- Keep metrics exactly as stated in the master CV.