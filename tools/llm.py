"""OpenAI-compatible LLM client (OpenAI, Huawei Cloud MaaS, etc.).

Config comes from .env: LLM_API_KEY, LLM_BASE_URL, LLM_MODEL.
Older OPENAI_* names still work as fallbacks.
"""
from __future__ import annotations

import json
import os
import re

from openai import OpenAI


def llm_api_key() -> str | None:
    return (os.getenv("LLM_API_KEY") or os.getenv("OPENAI_API_KEY") or "").strip() or None


def llm_base_url() -> str | None:
    url = (os.getenv("LLM_BASE_URL") or os.getenv("OPENAI_BASE_URL") or os.getenv("OPENAI_API_URL") or "").strip()
    return url.rstrip("/") if url else None


def llm_model() -> str:
    return (os.getenv("LLM_MODEL") or os.getenv("OPENAI_MODEL") or "gpt-4o-mini").strip()


def require_llm_config() -> None:
    if not llm_api_key():
        raise RuntimeError(
            "Set LLM_API_KEY in .env (any OpenAI-compatible provider, e.g. Huawei Cloud MaaS)."
        )


def openai_compat_client() -> OpenAI:
    require_llm_config()
    kwargs: dict = {"api_key": llm_api_key()}
    base = llm_base_url()
    if base:
        kwargs["base_url"] = base  # required for Huawei MaaS and other non-OpenAI hosts
    return OpenAI(**kwargs)


_JSON_FENCE = re.compile(r"```(?:json)?\s*([\s\S]*?)\s*```", re.IGNORECASE)


def extract_json_object(text: str) -> dict:
    """Parse a JSON object from raw LLM text (handles ```json fences and trailing prose)."""
    raw = (text or "").strip()
    if not raw:
        raise ValueError("LLM returned empty content")
    m = _JSON_FENCE.search(raw)
    if m:
        raw = m.group(1).strip()
    start, end = raw.find("{"), raw.rfind("}")
    if start == -1 or end == -1 or end <= start:
        raise ValueError(f"no JSON object found in response snippet: {raw[:240]!r}")
    return json.loads(raw[start : end + 1])


def chat_json(system_prompt: str) -> dict:
    """Chat completion that must yield one JSON object.

    Some providers (MaaS / reasoning models) ignore JSON mode or wrap the
    answer in markdown. We try JSON mode first, then a plain completion,
    and extract the object from whatever text comes back.
    """
    from tools.prompts import json_reply_suffix

    client = openai_compat_client()
    model = llm_model()
    prompt = system_prompt.rstrip() + "\n\n" + json_reply_suffix().strip()
    messages = [{"role": "system", "content": prompt}]
    last_text = ""
    for attempt, use_json_mode in enumerate((True, False)):
        kwargs: dict = {"model": model, "messages": messages}
        if use_json_mode:
            kwargs["response_format"] = {"type": "json_object"}
        try:
            response = client.chat.completions.create(**kwargs)
        except Exception as exc:
            if attempt == 0:
                continue  # JSON mode unsupported → retry without it
            raise RuntimeError(f"LLM request failed: {type(exc).__name__}: {exc}") from exc
        last_text = response.choices[0].message.content or ""
        try:
            return extract_json_object(last_text)
        except (json.JSONDecodeError, ValueError):
            if attempt == 0:
                continue
    preview = last_text[:500].replace("\n", "\\n")
    raise RuntimeError(f"LLM did not return parseable JSON. Preview: {preview!r}")
