"""OpenAI-compatible LLM client with thinking-model support.

Config comes from .env:
- LLM_API_KEY, LLM_BASE_URL, LLM_MODEL (fast default, e.g. parse)
- LLM_THINKING_MODEL (optional reasoning model for plan/tailor/verify; falls back to LLM_MODEL)
- LLM_REASONING_EFFORT (optional: low | medium | high)

Older OPENAI_* names still work as fallbacks.
"""
from __future__ import annotations

import json
import os
import re
import time
from dataclasses import dataclass
from functools import lru_cache

from openai import OpenAI


@dataclass(frozen=True)
class LLMResult:
    """Structured JSON response plus optional reasoning trace from a thinking model."""

    data: dict
    reasoning: str
    model: str
    role: str
    duration_ms: int


def llm_api_key() -> str | None:
    return (os.getenv("LLM_API_KEY") or os.getenv("OPENAI_API_KEY") or "").strip() or None


def llm_base_url() -> str | None:
    url = (
        os.getenv("LLM_BASE_URL")
        or os.getenv("OPENAI_BASE_URL")
        or os.getenv("OPENAI_API_URL")
        or ""
    ).strip()
    return url.rstrip("/") if url else None


def llm_model(role: str = "fast") -> str:
    """Return the configured model for a role ('fast' or 'thinking')."""
    if role == "thinking":
        thinking = (os.getenv("LLM_THINKING_MODEL") or "").strip()
        if thinking:
            return thinking
    return (os.getenv("LLM_MODEL") or os.getenv("OPENAI_MODEL") or "gpt-4o-mini").strip()


def llm_reasoning_effort() -> str | None:
    effort = (os.getenv("LLM_REASONING_EFFORT") or "").strip().lower()
    return effort if effort in {"low", "medium", "high"} else None


def require_llm_config() -> None:
    if not llm_api_key():
        raise RuntimeError(
            "Set LLM_API_KEY in .env (any OpenAI-compatible provider, e.g. Huawei Cloud MaaS)."
        )


@lru_cache(maxsize=1)
def openai_compat_client() -> OpenAI:
    require_llm_config()
    kwargs: dict = {"api_key": llm_api_key()}
    base = llm_base_url()
    if base:
        kwargs["base_url"] = base
    return OpenAI(**kwargs)


_JSON_FENCE = re.compile(r"```(?:json)?\s*([\s\S]*?)\s*```", re.IGNORECASE)
_THINK_BLOCK = re.compile(r"<think>([\s\S]*?)</think>", re.IGNORECASE)
_UNCLOSED_THINK = re.compile(r"<think>[\s\S]*$", re.IGNORECASE)


def split_thinking(text: str) -> tuple[str, str]:
    """Separate <think>...</think> reasoning blocks from final visible content."""
    raw = text or ""
    thoughts = [m.group(1).strip() for m in _THINK_BLOCK.finditer(raw) if m.group(1).strip()]
    cleaned = _THINK_BLOCK.sub("", raw)
    # Handle truncated/unclosed <think> tags if no JSON follows inside them.
    if "<think>" in cleaned.lower():
        cleaned = _UNCLOSED_THINK.sub("", cleaned)
    return cleaned.strip(), "\n\n".join(thoughts).strip()


def extract_json_object(text: str) -> dict:
    """Parse a JSON object from raw LLM text (handles <think>, ```json fences, prose)."""
    cleaned, _ = split_thinking(text)
    raw = cleaned.strip()
    if not raw:
        raise ValueError("LLM returned empty content")
    m = _JSON_FENCE.search(raw)
    if m:
        raw = m.group(1).strip()
    start, end = raw.find("{"), raw.rfind("}")
    if start == -1 or end == -1 or end <= start:
        raise ValueError(f"no JSON object found in response snippet: {raw[:240]!r}")
    return json.loads(raw[start : end + 1])


def _extract_reasoning(message, inline_thoughts: str) -> str:
    parts: list[str] = []
    for attr in ("reasoning_content", "reasoning"):
        val = getattr(message, attr, None)
        if isinstance(val, str) and val.strip():
            parts.append(val.strip())
    if inline_thoughts:
        parts.append(inline_thoughts)
    return "\n\n".join(parts).strip()


def _build_messages(system_prompt: str, user_prompt: str | None, suffix: str) -> list[dict]:
    if user_prompt is not None:
        sys_text = system_prompt.rstrip() + "\n\n" + suffix
        return [
            {"role": "system", "content": sys_text},
            {"role": "user", "content": user_prompt.strip()},
        ]
    # Single rendered skill prompt: keep JSON contract in system, payload in user
    # so reasoning/thinking models follow both reliably.
    return [
        {"role": "system", "content": suffix},
        {"role": "user", "content": system_prompt.strip()},
    ]


def chat_json_traced(
    system_prompt: str,
    user_prompt: str | None = None,
    *,
    role: str = "fast",
) -> LLMResult:
    """Chat completion that returns one parsed JSON object plus reasoning trace.

    Tries JSON mode (and reasoning_effort for thinking role) first, then falls back
    to a plain completion and extracts JSON after stripping <think> blocks.
    """
    from tools.prompts import json_reply_suffix

    client = openai_compat_client()
    model = llm_model(role=role)
    suffix = json_reply_suffix().strip()
    messages = _build_messages(system_prompt, user_prompt, suffix)
    effort = llm_reasoning_effort() if role == "thinking" else None

    started = time.monotonic()
    last_text = ""
    for attempt, strict_mode in enumerate((True, False)):
        kwargs: dict = {"model": model, "messages": messages}
        if strict_mode:
            kwargs["response_format"] = {"type": "json_object"}
            if effort:
                kwargs["reasoning_effort"] = effort
        try:
            response = client.chat.completions.create(**kwargs)
        except Exception as exc:
            if attempt == 0:
                continue
            raise RuntimeError(f"LLM request failed: {type(exc).__name__}: {exc}") from exc

        message = response.choices[0].message
        last_text = message.content or ""
        cleaned, inline_thoughts = split_thinking(last_text)
        reasoning = _extract_reasoning(message, inline_thoughts)
        try:
            data = extract_json_object(cleaned)
            elapsed_ms = int((time.monotonic() - started) * 1000)
            return LLMResult(
                data=data,
                reasoning=reasoning,
                model=model,
                role=role,
                duration_ms=elapsed_ms,
            )
        except (json.JSONDecodeError, ValueError):
            if attempt == 0:
                continue

    preview = last_text[:500].replace("\n", "\\n")
    raise RuntimeError(f"LLM did not return parseable JSON. Preview: {preview!r}")


def chat_json(
    system_prompt: str,
    user_prompt: str | None = None,
    *,
    role: str = "fast",
) -> dict:
    """Convenience wrapper returning only the parsed JSON dict."""
    return chat_json_traced(system_prompt, user_prompt, role=role).data
