# Manta CV Agent

Tailors your CV to a job description. Facts come from your local files; the model must not invent experience.

## How the code fits together

```
Discord /cvforge  or  python cli.py
        │
        ▼
   pipeline.py  →  cache hit? reuse outputs/<profile>/<job>/
        │ miss
        ▼
   agent.py  (LangGraph)
        scrape  →  tools/scraper.py  or  tools/jd_loader.py
        parse   →  tools/llm.chat_json  +  skills/parse.md
        tailor  →  tools/llm.chat_json  +  skills/tailor.md  +  profiles/<id>/master_cv.md
        │
        ▼
   outputs/<profile-id>/<company-role>/   cv.md   gaps.json   cv.pdf (after Approve)
```

| Path | Role |
|------|------|
| `pipeline.py` | Shared run used by CLI and Discord: cache, graph, write drafts. |
| `agent.py` | LangGraph: scrape → parse → tailor. |
| `discord_bot.py` | Slash commands, Approve/Reject PDF. |
| `cli.py` | Same pipeline from the terminal. |
| `schemas.py` | Pydantic shapes for parsed JD, matches, and CV output. |
| `tools/llm.py` | OpenAI-compatible chat client for parse/tailor JSON steps. |
| `tools/` | Prompts, scrape/load JD, profiles, output folders, PDF. |
| `skills/` | Prompt text. YAML frontmatter is notes only; the body is sent to the model. |

Read the comments at the top of each `.py` file for the step-by-step flow.

## Security

Personal data stays on **your host**. It is gitignored and never copied into the Docker image.

| Host path | Purpose |
|-----------|---------|
| `.env` | API key, Discord token |
| `profiles/` | One folder per person |
| `outputs/` | Generated CVs |
| `mycv/` | Optional raw resumes |
| `master_cv.md` / `cv_guidelines.md` | Legacy files; copied into the first profile if needed |

Guarantees:

- The image contains code and `skills/` only.
- Compose mounts `profiles/` and `outputs/` from the host (`MANTA_DATA_DIR`, default `.`).
- The container root is **read-only**, so the bot cannot save CVs inside the container.
- If those mounts are missing, the bot **refuses to start**.
- Check anytime: `python cli.py privacy-check` or  
  `docker compose run --rm --entrypoint python bot cli.py privacy-check`

What still leaves the machine while a job runs (not stored by this app):

- The LLM provider you set in `.env` receives the JD and that profile’s CV text.
- Discord shows the draft in the channel you configured.

Copy `.env.example` → `.env` and put secrets only in `.env`.

## Local files

```bash
cp .env.example .env
python cli.py create-profile --name "Your Name"
# or keep a legacy master_cv.md; the bot copies it into profiles/ on first start
```

Edit `profiles/<id>/master_cv.md` with that person's facts. Add more people with `create-profile` again.

## Profiles

Each profile is one person. Tailoring always uses **that person's** CV + the JD.

```bash
python cli.py profiles
python cli.py create-profile --name "Jane Doe" --cv path/to/jane.md
python cli.py --profile jane-doe --urls "https://example.com/job"
```

In Discord: `/profiles`, `/profile-create`, then `/cvforge` and choose **profile**.

In this Cursor chat you can say: *customize profile `jane-doe` for this JD: …*

## Agent skills (prompt engineering)

All LLM prompts live under `skills/`. Each file starts with YAML frontmatter (`used_for`, `graph_node`) describing what it does; that header is **not** sent to the model.

See `skills/README.md` for the full index. Main files:

| File | Role |
|------|------|
| `scrape.md` | JD intake rules (scraper/loader; not LLM) |
| `parse.md` | LLM: extract company, role, requirements |
| `tailor.md` | LLM: match CV and write draft |
| `guidelines.md` | Wraps your local `cv_guidelines.md` inside `tailor` |
| `json_reply.md` | JSON output format suffix for all LLM steps |

Edit skill bodies to change behavior. After edits: `docker compose up -d --build`.

## Run with Docker Desktop

```bash
docker compose up --build -d
docker compose logs -f
```

Stop: `docker compose down`

After you edit `.env` or a file under `profiles/`:

```bash
docker compose up -d --force-recreate
```

## Discord

1. Create a bot in the [Developer Portal](https://discord.com/developers/applications).
2. Invite it with scopes `bot` and `applications.commands`.
3. Put `DISCORD_BOT_TOKEN` and optional `DISCORD_CHANNEL_ID` in `.env`.
4. `/profile-create` for each person, or `/profiles` to list them.
5. `/cvforge` with **profile**, a JD **URL**, and/or a JD **file**.
6. Review the draft, then **Approve** (PDF) or **Reject**.

## Environment

| Variable | Purpose |
|----------|---------|
| `LLM_API_KEY` | OpenAI-compatible key (e.g. Huawei Cloud MaaS) |
| `LLM_BASE_URL` | Provider endpoint, if not OpenAI |
| `LLM_MODEL` | Model name |
| `DISCORD_BOT_TOKEN` | Discord bot |
| `DISCORD_CHANNEL_ID` | Optional: lock the bot to one channel |
| `OUTPUT_DIR` | Default `outputs` |
| `DEFAULT_PROFILE` | Optional profile id when several exist and none is chosen |

## Owner auto-merge

If **you** (`LanTH-18`) push a branch other than `main`, GitHub Actions opens a pull request and squash-merges it into `main`. Pushes by anyone else are ignored.

The workflow file must already be on the branch you push (commit `.github/workflows/owner-merge-to-main.yml` once).

## License

MIT