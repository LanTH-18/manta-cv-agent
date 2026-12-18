# Manta CV Agent

LangGraph-powered agent that scrapes job description URLs, tailors your master CV to each role with explicit requirement matching, and optionally exports approved drafts to PDF. A Discord bot provides the same workflow with human-in-the-loop approval.

**What lives on `main` (GitHub):** application code, HTML template, `master_cv.example.md`, and docs.

**What stays local (never commit):** your real `master_cv.md`, raw files in `mycv/`, and generated `outputs/`. Clone the product, then add your own data on your machine.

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

Outputs land in `outputs/` as Markdown drafts, gap reports (JSON), and PDFs after approval.

## Discord bot

```bash
export DISCORD_BOT_TOKEN=...
python discord_bot.py
```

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