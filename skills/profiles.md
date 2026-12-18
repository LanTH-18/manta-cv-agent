---
used_for: How to create person profiles and tailor a CV from a profile + JD. Documentation for humans and the Cursor agent; not sent to the tailor LLM.
graph_node: —
---

Each profile is one person. Facts stay in `profiles/<id>/master_cv.md`. Never mix two people's experience.

Create:
- CLI: `python cli.py create-profile --name "Person Name"`
- Discord: `/profile-create`

Tailor:
- CLI: `python cli.py --profile <id> --urls "<jd url>"`
- Discord: `/cvforge` with **profile** + JD URL or file
- Cursor chat: "customize profile `<id>` for this JD: …"

Outputs: `outputs/<profile-id>/<company-role>/`
