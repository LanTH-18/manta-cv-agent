# Manta CV Agent

LangGraph-powered agent that scrapes job description URLs, tailors your master CV to each role with explicit requirement matching, and optionally exports approved drafts to PDF. A Discord bot provides the same workflow with human-in-the-loop approval.

**What lives on `main` (GitHub):** application code, HTML template, `master_cv.example.md`, and docs.

**What stays local (never commit):** **`.env`** (including `OPENAI_API_KEY` and `DISCORD_BOT_TOKEN`), your real `master_cv.md`, raw files in `mycv/`, and generated `outputs/`. Clone the product, then add your own secrets and data on your machine.

### API keys and secrets

| Secret | Where it lives |
|--------|----------------|
| `OPENAI_API_KEY` | **Only** in `.env` on your machine (gitignored) |
| `DISCORD_BOT_TOKEN` | Same — `.env` only |

- Copy **`cp .env.example .env`** and paste keys into **`.env`**. Never put real keys in `.env.example`, code, or commits.
- The app loads secrets via `python-dotenv` from `.env` when you run the CLI or Discord bot.
- Git is configured to ignore `.env`; only the empty template **`.env.example`** is tracked on GitHub.

## Quick start

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
cp master_cv.example.md master_cv.md
# Set OPENAI_API_KEY in .env; fill in master_cv.md with your facts
```

### Your `master_cv.md` (local only)

The agent reads **`master_cv.md`** as the sole source of candidate facts. That file is **gitignored** so your career data never ships with the product on GitHub.

1. **`cp master_cv.example.md master_cv.md`** — start from the committed template.
2. Optional: create **`mycv/`** and add raw resumes (`.docx`, `.pages`, `.pdf`, etc.). Also gitignored.
3. Consolidate everything into **`master_cv.md`** at the repo root:
   - **By hand (recommended):** One timeline, no duplicate roles; only facts from your sources.
   - **From Word on macOS:**  
     `textutil -convert txt -stdout mycv/YourResume.docx`
   - **With an editor or AI:** Structure and merge, then verify every line against your originals.

Do **not** commit `master_cv.md`, `mycv/`, or `outputs/` — they are your private workspace on top of the core repo.

Then run:

```bash
python cli.py --urls "https://example.com/job-posting"
```

Outputs land under `outputs/<company-role>/` as `cv.md`, `gaps.json`, and `cv.pdf` (after approval). The Discord bot posts your tailored CV in the channel (with `@you`) and attaches the same files.

## Discord bot

### 1. Create the application and bot

1. Open the [Discord Developer Portal](https://discord.com/developers/applications) → **New Application** → name it (e.g. `Manta CV`).
2. Open **Bot** → **Add Bot** → **Reset Token** and copy the token (you will put it only in **`.env`**, never in git).
3. Under **Privileged Gateway Intents**, the defaults are enough for slash commands (you do **not** need Message Content for `/cvforge`).

### 2. Invite the bot to your server

1. **OAuth2** → **URL Generator**.
2. **Scopes:** `bot`, `applications.commands`.
3. **Bot permissions** (minimum): **Send Messages**, **Attach Files**, **Embed Links**, **Read Message History**, **Use External Emojis** (optional).
4. Open the generated URL, pick your server, and authorize.

### 3. Create a channel and restrict the bot (recommended)

1. In your server, create a channel for CV work (e.g. `#cvforge` — text channel; make it **private** if only you should see drafts).
2. Ensure the bot role can **View Channel**, **Send Messages**, and **Attach Files** in that channel (channel overrides or role settings).
3. Turn on **Developer Mode**: Discord **Settings** → **Advanced** → **Developer Mode**.
4. Right-click the channel → **Copy Channel ID**.
5. In **`.env`** set:
   ```env
   DISCORD_BOT_TOKEN=your-bot-token
   DISCORD_CHANNEL_ID=1234567890123456789
   ```
   If `DISCORD_CHANNEL_ID` is empty, the bot accepts `/cvforge` in any channel it can access (less private).

### 4. Run the bot locally

From the project root (so `load_dotenv()` finds **`.env`**):

```bash
source .venv/bin/activate
pip install -r requirements.txt
python discord_bot.py
```

You should see `CVForge connected as …` in the terminal. Slash commands can take up to **an hour** to appear globally; if `/cvforge` is missing, wait a few minutes and restart the client, or re-run the bot once.

Also set **`OPENAI_API_KEY`** in **`.env`** before running — the bot uses the same key as the CLI.

### 5. Use `/cvforge` in your channel

Slash command **`/cvforge`** — provide **at least one** of:

| Input | How |
|--------|-----|
| JD link | `urls`: one or more `https://…` job posting URLs (space-separated) |
| JD file | `jd_file`: attachment (`.pdf`, `.docx`, `.md`, `.txt`) |

You can combine URLs and a file in the same command. The bot returns a Markdown draft and gap report, then **Approve** to export PDF or **Reject** to discard.

## Environment

| Variable | Purpose |
|----------|---------|
| `OPENAI_API_KEY` | Required for parsing and tailoring |
| `OPENAI_MODEL` | Default `gpt-4o-mini` |
| `DISCORD_BOT_TOKEN` | Discord bot |
| `DISCORD_CHANNEL_ID` | Optional channel restriction |
| `MASTER_CV_PATH` | Path to master CV (default `master_cv.md`) |

## Repository workflow

`main` is updated **only by the repository owner** (merge via pull request). Do not push directly to `main` from automation or shared environments.

1. Branch from `main`, commit, and push your branch.  
2. Open a pull request on GitHub.  
3. The owner reviews and merges when ready.

Local owner workflow: after merge, `git pull origin main` on your machine.

## License

MIT