---
used_for: LangGraph `intake` node — load job text from URLs (`tools/scraper.py`) or uploads (`tools/jd_loader.py`). This file documents intake rules; it is not sent to the LLM.
graph_node: intake
---

Intake preserves the URL or `file:<name>` and readable text. It does not infer qualifications.

- URLs: try crawl4ai first, then an HTTP text fallback. If the result is a login wall or a partial posting, supply the full JD as a file.
- Files: PDF with selectable text, DOCX, Markdown or UTF-8 text, at most 8 MiB each. Scanned images need text extraction before upload.
- Keep separate jobs separate. The parser discards site navigation, ads and unrelated jobs; it must not invent missing requirements.