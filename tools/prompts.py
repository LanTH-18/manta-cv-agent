"""Load skill markdown from skills/ and fill {{placeholders}} for the LLM."""
from __future__ import annotations

import re
from pathlib import Path

_SKILLS_DIR = Path("skills")
# Frontmatter is between --- lines. It is documentation only; never sent to the model.
_FRONTMATTER = re.compile(r"^---\r?\n(.*?)\r?\n---\r?\n", re.DOTALL)


def load_cv_guidelines(path: str | Path | None = None) -> str:
    """Read guidelines from a path, or the root cv_guidelines.md."""
    guide = Path(path) if path else Path("cv_guidelines.md")
    return guide.read_text(encoding="utf-8").strip() if guide.is_file() else ""


def skill_prompt_body(name: str) -> str:
    """Prompt text only (YAML frontmatter stripped)."""
    path = _SKILLS_DIR / f"{name}.md"
    if not path.is_file():
        return ""
    text = path.read_text(encoding="utf-8")
    match = _FRONTMATTER.match(text)
    return text[match.end() :].strip() if match else text.strip()


def render_skill(name: str, **placeholders: str) -> str:
    """Load skills/<name>.md and replace {{key}} tokens with runtime values."""
    body = skill_prompt_body(name)
    if not body:
        raise RuntimeError(f"Missing or empty skill prompt: skills/{name}.md")
    # Substitute once: placeholder-like text inside supplied data stays literal.
    return re.sub(r"{{(\w+)}}", lambda match: placeholders[match[1]], body)


def guideline_prompt(state: dict) -> str:
    # An explicit empty string means an uploaded CV. Never fall back to the owner's style.
    raw = state.get("guidelines")
    if raw is None:
        raw = load_cv_guidelines(state.get("guidelines_path"))
    return render_guidelines_block(raw)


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
