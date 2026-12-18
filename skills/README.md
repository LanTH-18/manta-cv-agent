# Agent skills

Prompt and behavior notes for each step of the CVForge LangGraph. The agent loads these at runtime from this folder (mounted in Docker).

| File | Graph node | Used for |
|------|------------|----------|
| `scrape.md` | `scrape` | Rules for JD intake (URL/file). Code paths: `tools/scraper.py`, `tools/jd_loader.py` — not sent to the LLM. |
| `parse.md` | `parse` | LLM prompt — structured JD extraction from scraped markdown. |
| `tailor.md` | `tailor` | LLM prompt — requirement matching + tailored CV markdown. |
| `guidelines.md` | `tailor` | **Prompt fragment** — wraps your local `cv_guidelines.md` when present (file is gitignored). |
| `json_reply.md` | _(LLM helper)_ | Appended by `tools/llm.chat_json()` so every JSON step returns parseable output. |
| `profiles.md` | _(docs)_ | How to create person profiles and tailor from profile + JD. Not sent to the LLM. |

Edit the `.md` bodies to change model behavior. Metadata between `---` lines is documentation only and is **not** sent to the model.

After changes: `docker compose up -d --build`.