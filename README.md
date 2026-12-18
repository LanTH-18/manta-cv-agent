# Manta CV Agent

Tailors your CV to a job description. Facts come from your local files; the model must not invent experience.

## How the code fits together

```
Discord /cvforge  or  python cli.py
        │
        ▼
   agent.py  (LangGraph)
        scrape  →  tools/scraper.py  or  tools/jd_loader.py
        parse   →  skills/parse.md   +  tools/llm.py
        tailor  →  skills/tailor.md  +  master_cv.md  (+ cv_guidelines.md)
        │
        ▼
   outputs/<company-role>/   cv.md   gaps.json   cv.pdf (after Approve)
```

| Path | Role |
|------|------|
| `agent.py` | Graph: scrape → parse → tailor. Reuses a folder if that job already exists. |
| `discord_bot.py` | `/cvforge`, cache by JD URL, Approve/Reject PDF. |
| `cli.py` | Same graph from the terminal. |
| `schemas.py` | Pydantic shapes for parsed JD, matches, and CV output. |
| `tools/` | LLM client, prompts, scrape/load JD, output folders, PDF. |
| `skills/` | Prompt text. YAML frontmatter is notes only; the body is sent to the model. |

Read the comments at the top of each `.py` file for the step-by-step flow.

## Security

Keep these **only on your machine** (gitignored, not copied into the Docker image):

| Local file | Purpose |
|------------|---------|
| `.env` | API key, Discord token |
| `master_cv.md` | Your career facts and skills |
| `cv_guidelines.md` | Tone and structure |
| `mycv/` | Raw resume files |
| `outputs/` | Generated CVs |

- Copy `.env.example` → `.env` and paste secrets into **`.env` only**.
- Never put real keys in `.env.example`, code, or GitHub.
- Docker reads `.env` at runtime; it is not baked into the image.

## Local files

```bash
cp .env.example .env
cp master_cv.example.md master_cv.md
cp cv_guidelines.example.md cv_guidelines.md
```

Edit those files. Put old resumes in `mycv/` if you want; the agent does not upload that folder.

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

After you edit `.env`, `master_cv.md`, or `cv_guidelines.md`:

```bash
docker compose up -d --force-recreate
```

## Discord

1. Create a bot in the [Developer Portal](https://discord.com/developers/applications).
2. Invite it with scopes `bot` and `applications.commands`.
3. Put `DISCORD_BOT_TOKEN` and optional `DISCORD_CHANNEL_ID` in `.env`.
4. In your channel: `/cvforge` with a JD **URL** and/or a JD **file**.
5. Review the draft, then **Approve** (PDF) or **Reject**.

## Environment

| Variable | Purpose |
|----------|---------|
| `LLM_API_KEY` | OpenAI-compatible key (e.g. Huawei Cloud MaaS) |
| `LLM_BASE_URL` | Provider endpoint, if not OpenAI |
| `LLM_MODEL` | Model name |
| `DISCORD_BOT_TOKEN` | Discord bot |
| `DISCORD_CHANNEL_ID` | Optional: lock the bot to one channel |
| `OUTPUT_DIR` | Default `outputs` |

## Owner auto-merge

If **you** (`LanTH-18`) push a branch other than `main`, GitHub Actions opens a pull request and squash-merges it into `main`. Pushes by anyone else are ignored.

The workflow file must already be on the branch you push (commit `.github/workflows/owner-merge-to-main.yml` once).

## License

MIT