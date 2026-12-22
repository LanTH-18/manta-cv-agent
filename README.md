# Manta CV Agent

Tailors your CV to a job description using an **agentic Plan → Tailor → Verify loop**. Facts come only from the supplied CV; the model must not invent experience.

## How the code fits together

```
Discord /cvforge  or  python cli.py
        │
        ▼
   pipeline.py  →  cache hit? reuse outputs/<job>/
        │ miss
        ▼
   agent/  (LangGraph)
        intake  →  tools/scraper.py (with HTTP fallback) or tools/jd_loader.py
        parse   →  [fast model]     tools/llm.py + skills/parse.md
        plan    →  [thinking model] tools/llm.py + skills/plan.md
        tailor  →  [thinking model] tools/llm.py + skills/tailor.md + master_cv.md
        verify  →  WeasyPrint page count (<= 2) + [thinking critic] skills/verify.md
          ▲          │
          └──(retry)─┘  (up to AGENT_MAX_REVISIONS, or human "Request changes" modal)
        │
        ▼
   outputs/<company-role>/   cv.md   gaps.json   trace.json   cv.pdf (after Approve)
```

| Path | Role |
|------|------|
| `pipeline.py` | Shared run & revision facade for CLI and Discord: cache, graph, write drafts. |
| `agent/` | LangGraph state, graph wiring, and nodes (`intake`, `parse`, `plan`, `tailor`, `verify`). |
| `discord_bot.py` | `/cvforge`, Approve PDF, Request changes modal (revise loop), Reject. |
| `cli.py` | Same pipeline and revision loop from the terminal. |
| `schemas.py` | Pydantic shapes for `ParsedJD`, `TailorPlan`, `Critique`, `TraceEntry`, and `CVOutput`. |
| `tools/llm.py` | OpenAI-compatible client with fast/thinking model routing and `<think>` stripping. |
| `tools/` | Prompts, scrape/load JD, output folders, WeasyPrint page check & PDF export, privacy. |
| `skills/` | Prompt text. YAML frontmatter is notes only; the body is sent to the model. |

Read the comments at the top of each `.py` file for the step-by-step flow.

## Security

Personal data stays on **your host**. It is gitignored and never copied into the Docker image.

| Host path | Purpose |
|-----------|---------|
| `.env` | API key, Discord token |
| `master_cv.md` | Your career facts |
| `cv_guidelines.md` | Tone and structure for your CV |
| `outputs/` | Generated CVs, gap reports, and local reasoning traces (`trace.json`) |
| `mycv/` | Optional raw resumes |

Guarantees:

- The image contains code and `skills/` only.
- Compose mounts `master_cv.md`, `cv_guidelines.md`, and `outputs/` from the host (`MANTA_DATA_DIR`, default `.`).
- The container root is **read-only**, so the bot cannot save CVs inside the container.
- If those mounts are missing, the bot **refuses to start**.
- Check anytime: `python cli.py privacy-check` or  
  `docker compose run --rm --entrypoint python bot cli.py privacy-check`

What still leaves the machine while a job runs (not stored by this app):

- The LLM provider you set in `.env` receives the JD and the CV text used for that run.
- Discord shows the draft in the channel you configured.

Copy `.env.example` → `.env` and put secrets only in `.env`.

## Local files

```bash
cp .env.example .env
cp master_cv.example.md master_cv.md
cp cv_guidelines.example.md cv_guidelines.md
```

Edit `master_cv.md` with your facts.

## Your CV vs someone else

Default runs use **your** `master_cv.md` and only need a JD.

To tailor **another person**, supply **that person's CV and the JD**. Do not reuse your master CV.

```bash
python cli.py --urls "https://example.com/job"
python cli.py --cv path/to/their-cv.md --urls "https://example.com/job"
```

In Discord: `/cvforge` with a JD URL or file. Attach **cv_file** only when the CV is not yours.

In this Cursor chat: if you mention another person, provide their CV and the JD.

Other-person drafts are saved under `outputs/<cv-filename>/`.

## Agent skills (prompt engineering)

All LLM prompts live under `skills/`. Each file starts with YAML frontmatter (`used_for`, `graph_node`) describing what it does; that header is **not** sent to the model.

See `skills/README.md` for the full index. Main files:

| File | Role |
|------|------|
| `scrape.md` | JD intake rules (scraper/loader; not LLM) |
| `parse.md` | Fast LLM: extract company, role, requirements |
| `plan.md` | Thinking LLM: prioritize requirements, map CV evidence, plan 2-page fit |
| `tailor.md` | Thinking LLM: match CV and write or revise draft |
| `verify.md` | Thinking LLM critic: audit draft against source CV for unsupported claims |
| `guidelines.md` | Wraps your local `cv_guidelines.md` inside `plan` and `tailor` |
| `json_reply.md` | JSON output format suffix for all LLM steps |

Edit skill bodies to change behavior. After edits: `docker compose up -d --build`.

## Run with Docker Desktop

```bash
docker compose up --build -d
docker compose logs -f
```

Stop: `docker compose down`

After you edit `.env`, `master_cv.md`, or `cv_guidelines.md`:

```bash
docker compose up -d --force-recreate
```

## Discord

1. Create a bot in the [Developer Portal](https://discord.com/developers/applications).
2. Invite it with scopes `bot` and `applications.commands`.
3. Put `DISCORD_BOT_TOKEN` and optional `DISCORD_CHANNEL_ID` in `.env`.
4. `/cvforge` with a JD **URL** and/or a JD **file**. Attach **cv_file** only for someone else.
5. Review the verified draft, then **Approve** (PDF), **Request changes** (revise with feedback), or **Reject**.

## Environment

| Variable | Purpose |
|----------|---------|
| `LLM_API_KEY` | OpenAI-compatible key (e.g. Huawei Cloud MaaS) |
| `LLM_BASE_URL` | Provider endpoint, if not OpenAI |
| `LLM_MODEL` | Fast default model (used for `parse`, fallback for thinking steps) |
| `LLM_THINKING_MODEL` | Optional reasoning model for `plan`, `tailor`, `verify` |
| `LLM_REASONING_EFFORT` | Optional reasoning effort (`low`, `medium`, `high`) |
| `AGENT_MAX_REVISIONS` | Max automatic verify → tailor loops per draft (default `2`) |
| `DISCORD_BOT_TOKEN` | Discord bot |
| `DISCORD_CHANNEL_ID` | Optional: lock the bot to one channel |
| `OUTPUT_DIR` | Default `outputs` |
| `MASTER_CV_PATH` | Default `master_cv.md` |

## Owner auto-merge

If **you** (`LanTH-18`) push a branch other than `main`, GitHub Actions opens a pull request and squash-merges it into `main`. Pushes by anyone else are ignored.

The workflow file must already be on the branch you push (commit `.github/workflows/owner-merge-to-main.yml` once).

## License

MIT
