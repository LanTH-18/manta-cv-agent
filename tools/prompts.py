"""Load skill markdown from skills/ and fill {{placeholders}} for the LLM."""
from __future__ import annotations

import re
from pathlib import Path

_SKILLS_DIR = Path("skills")
# Frontmatter is between --- lines. It is documentation only; never sent to the model.
_FRONTMATTER = re.compile(r"^---\r?\n(.*?)\r?\n---\r?\n", re.DOTALL)


def load_cv_guidelines() -> str:
    """Read local cv_guidelines.md (gitignored). Empty string if the file is missing."""
    path = Path("cv_guidelines.md")
    return path.read_text(encoding="utf-8").strip() if path.is_file() else ""


def _load_skill_file(name: str) -> tuple[dict[str, str], str]:
    """Return (frontmatter dict, prompt body) for skills/<name>.md."""
    path = _SKILLS_DIR / f"{name}.md"
    if not path.is_file():
        return {}, ""
    text = path.read_text(encoding="utf-8")
    meta: dict[str, str] = {}
    body = text.strip()
    match = _FRONTMATTER.match(text)
    if match:
        for line in match.group(1).splitlines():
            if ":" in line:
                key, value = line.split(":", 1)
                meta[key.strip()] = value.strip()
        body = text[match.end() :].strip()
    return meta, body


def skill_metadata(name: str) -> dict[str, str]:
    """Human-oriented notes from skill frontmatter (not sent to the LLM)."""
    meta, _ = _load_skill_file(name)
    return meta


def skill_prompt_body(name: str) -> str:
    """Prompt text only (frontmatter stripped)."""
    _, body = _load_skill_file(name)
    return body


def render_skill(name: str, **placeholders: str) -> str:
    """Load skills/<name>.md and replace {{key}} tokens with runtime values."""
    body = skill_prompt_body(name)
    if not body:
        raise RuntimeError(f"Missing or empty skill prompt: skills/{name}.md")
    rendered = body
    for key, value in placeholders.items():
        rendered = rendered.replace("{{" + key + "}}", value)
    return rendered


def render_guidelines_block(guidelines: str) -> str:
    """Wrap local cv_guidelines.md using skills/guidelines.md, or return empty."""
    text = (guidelines or "").strip()
    if not text:
        return ""
    wrapper = skill_prompt_body("guidelines")
    if wrapper:
        return wrapper.replace("{{guidelines}}", text).strip()
    return (
        "CV GENERATION GUIDELINES (follow for style and structure; "
        "never override fact-grounding or add unsupported claims):\n"
        f"{text}\n"
    )


def json_reply_suffix() -> str:
    """Appended by chat_json so the model returns one JSON object."""
    return skill_prompt_body("json_reply") or (
        "Reply with one JSON object only. No markdown fences or text outside the JSON."
    )
