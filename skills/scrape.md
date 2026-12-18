---
used_for: LangGraph `scrape` node — load job text from URLs (`tools/scraper.py`) or uploads (`tools/jd_loader.py`). This file documents intake rules; it is not sent to the LLM.
graph_node: scrape
---

- Keep the original JD wording. Do not summarize, rewrite, or add requirements.
- Prefer the main job posting body. Drop nav, cookie banners, and unrelated ads when possible.
- If the page or file has no readable JD text, fail with a clear error. Do not invent a JD.
- Preserve the source reference (URL or filename) for later steps.