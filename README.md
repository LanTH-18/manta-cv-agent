# Manta CV Agent

> **Current Architecture:** `v4.1` — Evidence-based tailoring and gap coaching.

Turn a CV and a job description into a focused résumé and a separate plan for closing skill or evidence gaps. Review every claim before applying.

## High-level design

LangGraph parses the posting, ranks requirements and checks quoted evidence against the source CV. The writer highlights relevant work; the reviewer checks claims and relevance. Drafts that fail layout or review get up to `AGENT_MAX_REVISIONS` corrections. Only passing drafts get a PDF (at most two A4 pages).

## Using the gap report

Each job folder contains `cv.md`, `gaps.json`, `gap_closing.md` and `trace.json`. Submit only the reviewed résumé, not the coaching files.

- **Matched:** the planner found supporting evidence. Check that it proves the full requirement.
- **Partial:** use the documented work, without claiming an unproven tool, duration or level of ownership.
- **Gap:** evidence is missing. Start with the first question in `gap_closing.md`. If you have a real example, add it to the source CV and rerun. Otherwise try the suggested exercise or credential check. Practice is not employment history.

The gap skill runs inside planning, without a separate model call. [Customize the prompts](skills/README.md).

## Privacy

Keep `.env`, `master_cv.md`, `cv_guidelines.md`, `outputs/` and `mycv/` on the host and out of Git and the Docker image.

- Docker runs with a **read-only root**, mounting data from `MANTA_DATA_DIR` (default `.`).
- The bot **refuses to start** if mounts are missing. Verify anytime: `python cli.py privacy-check`.
- Configured LLM providers receive the relevant inputs, including CV text, JD, preferences and feedback. Discord replies include drafts and gap reports. Use a restricted channel, especially for the master CV command.

## Preparation & Setup

### 1. Prerequisites
- **Docker Desktop** (or Python 3.11+ locally)
- **OpenAI-compatible LLM API key** (e.g., OpenAI, Huawei Cloud MaaS, DeepSeek)
- **Discord Bot** (optional for CLI-only): create an app in the [Discord Developer Portal](https://discord.com/developers/applications), invite it with `bot` + `applications.commands` scopes, and copy the token.

### 2. Local files
```bash
cp -n .env.example .env
cp -n master_cv.example.md master_cv.md
cp -n cv_guidelines.example.md cv_guidelines.md
mkdir -p outputs
```
Replace template prompts with verified facts in `master_cv.md`. Include dates, personal contributions, tools and outcomes together for each project. Edit `cv_guidelines.md` for style.

### 3. Agentic configuration (`.env`)

**One model:** leave `LLM_THINKING_MODEL` blank. All four stages use the same model. The Discord token is only needed for the bot.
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
Set both endpoint and key when switching providers. The gap skill shares `LLM_PLAN_MODEL`.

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
| `RESUME_PDF_BASENAME` | Filename without `.pdf` for master CV exports |
| `MANTA_DATA_DIR` / `OUTPUT_DIR` / `MASTER_CV_PATH` | Host mount root (`.`), output dir (`outputs`), CV path (`master_cv.md`) |

</details>

### 4. Run
```bash
docker compose build bot
docker compose run --rm cli privacy-check
docker compose up -d bot
docker compose logs -f bot
```
Stop with `docker compose down`. After `.env` or CV file changes, run `docker compose up -d --force-recreate`. Rebuild code with `docker compose up -d --build`. Mounted prompt edits apply on the next run.

### 5. Use
- **Discord — master CV:** `/cvforge` with a JD URL or file. Review the PDF, **Request changes** or **Reject**. Reject closes review without deleting files.
- **Discord — uploaded CV:** `/cvcook` with `cv_file` and JD. Uses only the upload, without owner guidelines. Different CVs with the same name get separate folders under `outputs/<filename>/<content-id>/`.
- **CLI:** `docker compose run --rm cli --urls "https://example.com/job"` or locally `python cli.py --cv path/to/cv.md --urls "https://example.com/job"`.

Verified URL results are reused when the source, guidelines, prompts and model settings match. If the posting changes at the same URL, upload the new JD as a file. File inputs are always reprocessed.

## Architecture Versions

> **Policy:** Bump the version and add a row below on every architecture change.

| Version | Highlights |
|---------|------------|
| **v4.1** | Source-checked quotes, gap-closing guide, input-aware caching, isolated uploads and verified-only PDF export. |
| **v4.0** | Modular `agent/` LangGraph (`intake → parse → plan → tailor ↔ verify`), thinking-model routing (`LLM_THINKING_MODEL`), WeasyPrint ≤ 2-page verification, critic self-correction loop, `trace.json`, and human revision flow (**Request changes** modal / CLI). Removed multi-profile store; single host `master_cv.md` + explicit per-run CV override. |
| **v3.0** | Privacy-hardened host mounts (`MANTA_DATA_DIR`), read-only container root, `privacy-check`, slimmed Docker image (dropped LangChain). |
| **v2.0** | Docker deployment, pluggable OpenAI-compatible LLM, centralized `skills/*.md` prompts with frontmatter, per-job output caching. |
| **v1.0** | Initial Manta CV Agent: LangGraph scrape → parse → tailor pipeline, WeasyPrint PDF export, Discord `/cvforge` approval flow. |

## License

MIT
