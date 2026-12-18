# Manta CV Agent

Tailors your CV to a job description. Facts come from your local files; the model must not invent experience.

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

`skills/` holds instructions for each graph step. The agent loads them automatically:

| File | Graph state |
|------|-------------|
| `skills/scrape.md` | Load JD from URL or file |
| `skills/parse.md` | Extract JD facts |
| `skills/tailor.md` | Match CV and write the draft |

Edit a skill file to change how that step behaves. After edits: `docker compose up -d --build`.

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

## License

MIT