# Agent skills

Prompt and behavior notes for each step of the CVForge LangGraph. The agent loads these at runtime from this folder (mounted in Docker).

| File | Graph node | Used for |
|------|------------|----------|
| `scrape.md` | `intake` | Rules for JD intake (URL/file). Code paths: `tools/scraper.py`, `tools/jd_loader.py` — not sent to the LLM. |
| `parse.md` | `parse` | Fast LLM prompt — structured JD extraction from scraped markdown. |
| `plan.md` | `plan` | Thinking LLM prompt — ranks JD priorities, maps CV evidence, flags gaps, and plans 2-page space budget. |
| `tailor.md` | `tailor` | Thinking LLM prompt — writes or revises requirement matches + tailored CV markdown from plan and feedback. |
| `verify.md` | `verify` | Thinking LLM critic — audits drafted CV against SOURCE CV for unsupported claims before approval. |
| `guidelines.md` | `plan` / `tailor` | **Prompt fragment** — wraps your local `cv_guidelines.md` when present (file is gitignored). |
| `json_reply.md` | _(LLM helper)_ | Appended by `tools/llm.chat_json_traced()` so every JSON step returns parseable output. |

Edit the `.md` bodies to change model behavior. Metadata between `---` lines is documentation only and is **not** sent to the model.

After changes: `docker compose up -d --build` (or just run if `skills/` is mounted).
