# Skill: parse

Use this when extracting structured facts from a job description.

- Extract only what the JD states: company, role, short summary, explicit requirements.
- Do not infer missing company, seniority, salary, or skills.
- Requirements must be concrete items a CV can be matched against.
- If a field is absent, leave it empty or use a neutral unknown value. Do not guess.
- Return one JSON object with keys: company, role, summary, requirements (array of strings).