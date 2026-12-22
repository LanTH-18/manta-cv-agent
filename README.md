# Manta CV Agent

> **Current Architecture:** `v4.0` — Agentic Plan → Tailor → Verify loop with thinking-model routing.

Tailors a CV to a job description using a factual **LangGraph** workflow. Facts come strictly from the supplied CV; the agent never invents employers, dates, titles, or metrics.

## Architecture (`v4.0`)

```mermaid
flowchart LR
    U["Discord /cvforge<br/>or cli.py"] --> P["pipeline.py"]
    P --> I["intake<br/>scrape / load JD"]
    I --> PA["parse<br/>fast LLM"]
    PA --> S{"select_jd<br/>cached?"}
    S -- "hit" --> O["outputs/&lt;job&gt;/<br/>cv.md · gaps.json · trace.json"]
    S -- "miss" --> PL["plan<br/>thinking LLM"]
    PL --> T["tailor<br/>thinking LLM + CV"]
    T --> V["verify<br/>PDF &le; 2p + thinking critic"]
    V -- "retry &le; max_revisions" --> T
    V -- "pass" --> O
    O --> H{"Review"}
    H -- "Approve" --> PDF["cv.pdf<br/>WeasyPrint"]
    H -- "Request changes" --> T
```

| Path | Role |
|------|------|
| `pipeline.py` | Shared facade for Discord & CLI: cache, graph execution, revisions, draft output. |
| `agent/` | LangGraph state, graph wiring, and nodes (`intake`, `parse`, `plan`, `tailor`, `verify`). |
| `discord_bot.py` / `cli.py` | Interfaces: `/cvforge` + Approve / Request changes / Reject, or terminal + `privacy-check`. |
| `tools/` | Thinking-aware OpenAI-compatible client (`llm.py`), scraper, WeasyPrint PDF/page check, privacy guard. |
| `skills/*.md` | Prompt bodies (`parse`, `plan`, `tailor`, `verify`, `guidelines`, `json_reply`). Frontmatter is notes only. |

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
Fill in `.env` (minimum: `LLM_API_KEY`, `LLM_MODEL`, `DISCORD_BOT_TOKEN`) and put your real career facts in `master_cv.md`.

<details>
<summary>Environment variables</summary>

| Variable | Purpose |
|----------|---------|
| `LLM_API_KEY` / `LLM_BASE_URL` | Provider API key and optional custom endpoint |
| `LLM_MODEL` | Fast model (`parse`, fallback for thinking nodes) |
| `LLM_THINKING_MODEL` | Optional reasoning model for `plan`, `tailor`, `verify` |
| `LLM_REASONING_EFFORT` | Optional effort level (`low`, `medium`, `high`) |
| `AGENT_MAX_REVISIONS` | Max automatic `verify → tailor` retries (default `2`) |
| `DISCORD_BOT_TOKEN` / `DISCORD_CHANNEL_ID` | Discord bot token and optional channel lock |
| `MANTA_DATA_DIR` / `OUTPUT_DIR` / `MASTER_CV_PATH` | Host mount root (`.`), output dir (`outputs`), CV path (`master_cv.md`) |

</details>

### 3. Run
```bash
docker compose up --build -d   # start bot
docker compose logs -f         # view logs
docker compose down            # stop
```
After editing `.env`, `master_cv.md`, or `cv_guidelines.md`: `docker compose up -d --force-recreate`.  
After editing code or `skills/*.md`: `docker compose up -d --build`.

### 4. Use
- **Discord:** run `/cvforge` with a JD URL and/or file, then **Approve** (exports `cv.pdf`), **Request changes** (revise loop), or **Reject**.
- **CLI:** `python cli.py --urls "https://example.com/job"`
- **Another person's CV:** supply both their CV and the JD (`cv_file` in Discord or `--cv path/to/cv.md` in CLI). Never reuse `master_cv.md`. Drafts save under `outputs/<cv-filename>/`.

## Architecture Versions

> **Policy:** Bump the version and update the diagram + changelog below on every architecture change.

| Version | Highlights |
|---------|------------|
| **v4.0** | Modular `agent/` LangGraph (`intake → parse → plan → tailor ↔ verify`), thinking-model routing (`LLM_THINKING_MODEL`), WeasyPrint ≤ 2-page verification, critic self-correction loop, `trace.json`, and human revision flow (**Request changes** modal / CLI). Removed multi-profile store; single host `master_cv.md` + explicit per-run CV override. |
| **v3.0** | Privacy-hardened host mounts (`MANTA_DATA_DIR`), read-only container root, `privacy-check`, slimmed Docker image (dropped LangChain). |
| **v2.0** | Docker deployment, pluggable OpenAI-compatible LLM, centralized `skills/*.md` prompts with frontmatter, per-job output caching. |
| **v1.0** | Initial Manta CV Agent: LangGraph scrape → parse → tailor pipeline, WeasyPrint PDF export, Discord `/cvforge` approval flow. |

## Owner Auto-Merge

Pushes by `LanTH-18` to non-`main` branches trigger `.github/workflows/owner-merge-to-main.yml` to open and squash-merge a PR into `main`.

## License

MIT
