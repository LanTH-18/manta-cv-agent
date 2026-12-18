# Manta CV Agent

LangGraph-powered agent that scrapes job description URLs, tailors your master CV to each role with explicit requirement matching, and optionally exports approved drafts to PDF. A Discord bot provides the same workflow with human-in-the-loop approval.

## Quick start

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Set OPENAI_API_KEY in .env
```

Edit `master_cv.md` with your factual career history, then run:

```bash
python cli.py --urls "https://example.com/job-posting"
```

Outputs land in `outputs/` as Markdown drafts, gap reports (JSON), and PDFs after approval.

## Discord bot

```bash
export DISCORD_BOT_TOKEN=...
python discord_bot.py
```

## Environment

| Variable | Purpose |
|----------|---------|
| `OPENAI_API_KEY` | Required for parsing and tailoring |
| `OPENAI_MODEL` | Default `gpt-4o-mini` |
| `DISCORD_BOT_TOKEN` | Discord bot |
| `DISCORD_CHANNEL_ID` | Optional channel restriction |
| `MASTER_CV_PATH` | Path to master CV (default `master_cv.md`) |

## License

MIT