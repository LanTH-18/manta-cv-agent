# Agent skills

The graph runs four model stages. Edit the Markdown bodies, not the YAML metadata. The app passes documents separately as user data; never paste personal CVs or secrets into these files.

| File | Graph node | Used for |
|------|------------|----------|
| `scrape.md` | `intake` | Rules for JD intake (URL/file). Code paths: `tools/scraper.py`, `tools/jd_loader.py` — not sent to the LLM. |
| `parse.md` | `parse` | Fast LLM prompt — structured JD extraction from scraped markdown. |
| `plan.md` | `plan` | Rank requirements, choose the strongest examples and decide what to cut. |
| `gap_closing.md` | `plan` | Map exact source excerpts to requirements and suggest evidence checks or practice for open gaps. Shares the planner's model call. |
| `tailor.md` | `tailor` | Write or revise employer-facing Markdown. The writer receives evidence, not coaching. |
| `verify.md` | `verify` | Check claims, attribution and relevance after the layout checks pass. |
| `guidelines.md` | `plan` / `tailor` | **Prompt fragment** — wraps your local `cv_guidelines.md` when present (file is gitignored). |
| `json_reply.md` | _(LLM helper)_ | Appended by `tools/llm.chat_json_traced()` so every JSON step returns parseable output. |

## How to close a gap

Read `gap_closing.md` in the **job output folder**, not this prompt directory. Start with the first open requirement. If the experience exists, confirm what you did, when, and the result; add that evidence to the source CV and run again. Otherwise use the suggested practice to build demonstrable work. Do not claim production experience for an exercise.

Keep `{{gap_closing}}` in `plan.md`, `{{guidelines_block}}` in plan and tailor, and `{{guidelines}}` in the wrapper. Keep output fields aligned with `schemas.py`. Mounted skill edits take effect on the next run; rebuild for Python changes.
