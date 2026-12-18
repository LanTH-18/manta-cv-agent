# Skill: scrape

Use this when loading a job description from a URL or file.

- Keep the original JD wording. Do not summarize, rewrite, or add requirements.
- Prefer the main job posting body. Drop nav, cookie banners, and unrelated ads when possible.
- If the page or file has no readable JD text, fail with a clear error. Do not invent a JD.
- Preserve the source reference (URL or filename) for later steps.