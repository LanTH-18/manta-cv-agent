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

### Build your `master_cv.md` (local, not in Git)

The agent uses **`master_cv.md` as the only source of candidate facts**. Your raw resumes stay on your machine:

1. Create a **`mycv/`** folder in the project root (it is in `.gitignore` and will not be pushed to GitHub).
2. Drop in every version you have (e.g. `.docx`, `.pages`, `.pdf`, older Markdown exports). Use any filenames.
3. Turn that material into one consolidated **`master_cv.md`** at the repo root:
   - **By hand (recommended):** Merge roles, dates, metrics, and certifications into a single Markdown file. Remove duplicates; keep one definitive timeline. Do not invent facts—only include what appears in your sources.
   - **From Word on macOS:**  
     `textutil -convert txt -stdout mycv/YourResume.docx`  
     Copy the text into `master_cv.md` and clean up headings/lists.
   - **With an editor or AI:** Paste extracted text from all files and ask for a structured master CV; then verify every line against your originals.
4. Commit **`master_cv.md` only if you want a private fork**—the public template ships a placeholder. For a shared GitHub repo, keep your filled-in `master_cv.md` local or use a private remote.

Suggested `master_cv.md` sections: contact, summary, skills/capabilities, experience (company, title, dates, bullets), education, certifications, languages.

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