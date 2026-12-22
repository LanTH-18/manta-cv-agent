# Manta CV Agent

> **Current Architecture:** `v4.0` — Agentic Plan → Tailor → Verify loop with thinking-model routing.

Tailors a CV to a job description using a factual **LangGraph** workflow. Facts come strictly from the supplied CV; the agent never invents employers, dates, titles, or metrics.

## High-level design

You send a job description (URL or file) via **Discord** (`/cvforge`) or the **CLI**. The app reuses an existing draft for the same company/role when one is already on disk; otherwise it scrapes or loads the JD, matches it against your CV facts, and runs a **Plan → Tailor → Verify** loop (automatic retries up to `AGENT_MAX_REVISIONS`). Outputs land in `outputs/<company-role>/` as markdown, a gap report, and an optional trace; **Approve** in Discord exports a two-page **PDF**. **Request changes** runs another tailor/verify pass with your feedback. Prompts live in `skills/`; orchestration is **LangGraph** under `agent/`.

## Privacy

Personal data stays on the **host** (gitignored, never baked into Docker): `.env`, `master_cv.md`, `cv_guidelines.md`, `outputs/`, `mycv/`.

- Docker runs with a **read-only root**, mounting data from `MANTA_DATA_DIR` (default `.`).
- The bot **refuses to start** if mounts are missing. Verify anytime: `python cli.py privacy-check`.
- During a run, only the active JD and CV text are sent to your configured LLM provider and Discord channel.

## Preparation & Setup

### 1. Prerequisites
- **Docker Desktop** (or Python 3.11+ locally)
- **OpenAI-compatible LLM API key** (e.g., OpenAI, Huawei Cloud MaaS, DeepSeek)
- **Discord Bot** (optional for CLI-only): create an app in the [Discord Developer Portal](https://discord.com/developers/applications), invite it with `bot` + `applications.commands` scopes, and copy the token.

### 2. Local files
```bash
cp .env.example .env
cp master_cv.example.md master_cv.md
cp cv_guidelines.example.md cv_guidelines.md
```
Fill in `.env` and put your real career facts in `master_cv.md`.

### 3. Agentic configuration (`.env`)

**Easiest (1 model):** set only `LLM_MODEL` and leave `LLM_THINKING_MODEL` blank — all nodes (`parse`, `plan`, `tailor`, `verify`) reuse `LLM_MODEL` with `AGENT_MAX_REVISIONS=2` by default:
```env
LLM_API_KEY=your-key
LLM_BASE_URL=https://your-provider/v1   # omit for OpenAI directly
LLM_MODEL=your-model
DISCORD_BOT_TOKEN=your-bot-token
```

**Fast + Thinking split (recommended):** add a reasoning model for `plan`, `tailor`, and `verify` while keeping `parse` fast:
```env
LLM_MODEL=your-fast-model
LLM_THINKING_MODEL=your-thinking-model
LLM_REASONING_EFFORT=medium             # low | medium | high (optional)
AGENT_MAX_REVISIONS=1                   # 0 = no retries, 1 = fast, 2 = default
```

**Per-agent overrides (optional):** tune each agent (`PARSE`, `PLAN`, `TAILOR`, `VERIFY`) independently — model, reasoning effort (`low | medium | high | off`), and even a different provider endpoint/key:
```env
LLM_PARSE_MODEL=your-fast-model
LLM_PLAN_MODEL=your-reasoning-model
LLM_TAILOR_MODEL=your-best-writer-model
LLM_VERIFY_MODEL=your-strict-critic-model
LLM_TAILOR_REASONING_EFFORT=high
LLM_VERIFY_REASONING_EFFORT=low
# Optional per-agent provider: LLM_<AGENT>_BASE_URL and LLM_<AGENT>_API_KEY
```
Prompt instructions for each agent can also be customized in `skills/parse.md`, `skills/plan.md`, `skills/tailor.md`, and `skills/verify.md`.

<details>
<summary>All environment variables</summary>

| Variable | Purpose |
|----------|---------|
| `LLM_API_KEY` / `LLM_BASE_URL` | Provider API key and optional custom endpoint |
| `LLM_MODEL` | Fast model (`parse`, fallback for thinking nodes) |
| `LLM_THINKING_MODEL` | Optional reasoning model for `plan`, `tailor`, `verify` |
| `LLM_REASONING_EFFORT` | Optional effort level (`low`, `medium`, `high`) |
| `LLM_<AGENT>_MODEL` | Override model for one agent (`PARSE`, `PLAN`, `TAILOR`, `VERIFY`) |
| `LLM_<AGENT>_REASONING_EFFORT` | Override reasoning effort (`low`, `medium`, `high`, `off`) for one agent |
| `LLM_<AGENT>_BASE_URL` / `LLM_<AGENT>_API_KEY` | Optional custom endpoint and API key for one agent |
| `AGENT_MAX_REVISIONS` | Max automatic `verify → tailor` retries (default `2`) |
| `DISCORD_BOT_TOKEN` / `DISCORD_CHANNEL_ID` | Discord bot token and optional channel lock |
| `MANTA_DATA_DIR` / `OUTPUT_DIR` / `MASTER_CV_PATH` | Host mount root (`.`), output dir (`outputs`), CV path (`master_cv.md`) |

</details>

### 4. Run
```bash
docker compose up --build -d   # start bot
docker compose logs -f         # view logs
docker compose down            # stop
```
After editing `.env`, `master_cv.md`, or `cv_guidelines.md`: `docker compose up -d --force-recreate`.  
After editing code or `skills/*.md`: `docker compose up -d --build`.

### 5. Use
- **Discord — your CV:** `/cvforge` with a JD URL and/or JD file → **Approve** (PDF), **Request changes**, or **Reject**.
- **Discord — uploaded CV:** `/cvcook` with **cv_file** + JD (URL and/or file). Does not use `master_cv.md` or your guidelines. Drafts under `outputs/<cv-filename>/`.
- **CLI:** `python cli.py --urls "https://example.com/job"` or `--cv path/to/cv.md` for another source CV.

## Architecture Versions

> **Policy:** Bump the version and add a row below on every architecture change.

| Version | Highlights |
|---------|------------|
| **v4.0** | Modular `agent/` LangGraph (`intake → parse → plan → tailor ↔ verify`), thinking-model routing (`LLM_THINKING_MODEL`), WeasyPrint ≤ 2-page verification, critic self-correction loop, `trace.json`, and human revision flow (**Request changes** modal / CLI). Removed multi-profile store; single host `master_cv.md` + explicit per-run CV override. |
| **v3.0** | Privacy-hardened host mounts (`MANTA_DATA_DIR`), read-only container root, `privacy-check`, slimmed Docker image (dropped LangChain). |
| **v2.0** | Docker deployment, pluggable OpenAI-compatible LLM, centralized `skills/*.md` prompts with frontmatter, per-job output caching. |
| **v1.0** | Initial Manta CV Agent: LangGraph scrape → parse → tailor pipeline, WeasyPrint PDF export, Discord `/cvforge` approval flow. |

## License

MIT
