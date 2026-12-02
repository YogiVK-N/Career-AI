"""Thin wrapper around the Anthropic API. The key never leaves the backend.

There are NO canned responses here: if the key is missing, callers get LLMNotConfigured
and the API returns HTTP 503 so the UI can say so honestly.
"""
import json
import logging
import re

from ..config import get_settings

log = logging.getLogger("llm")


class LLMNotConfigured(RuntimeError):
    pass


class LLMError(RuntimeError):
    pass


def _client():
    s = get_settings()
    if not s.llm_configured:
        raise LLMNotConfigured("ANTHROPIC_API_KEY is not set on the server. Add it to backend/.env to enable this feature.")
    import anthropic

    return anthropic.Anthropic(api_key=s.anthropic_api_key, timeout=90.0, max_retries=2)


def complete(system: str, messages: list[dict] | str, max_tokens: int | None = None) -> str:
    s = get_settings()
    client = _client()
    if isinstance(messages, str):
        messages = [{"role": "user", "content": messages}]
    try:
        resp = client.messages.create(
            model=s.llm_model, max_tokens=max_tokens or s.llm_max_tokens, system=system, messages=messages
        )
    except Exception as exc:  # network, auth, rate limit...
        log.error("LLM call failed: %s", type(exc).__name__)  # never log prompts (PII)
        raise LLMError(f"LLM request failed: {type(exc).__name__}") from exc
    return "".join(b.text for b in resp.content if getattr(b, "type", "") == "text").strip()


def _extract_json(text: str):
    text = text.strip()
    fence = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if fence:
        text = fence.group(1).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    # fall back to the outermost {...} or [...]
    for open_c, close_c in (("{", "}"), ("[", "]")):
        i, j = text.find(open_c), text.rfind(close_c)
        if i != -1 and j > i:
            try:
                return json.loads(text[i : j + 1])
            except json.JSONDecodeError:
                continue
    raise LLMError("The model did not return valid JSON")


def complete_json(system: str, prompt: str, max_tokens: int | None = None):
    system = system + "\n\nRespond with a single valid JSON value only. No prose, no markdown."
    out = complete(system, prompt, max_tokens)
    try:
        return _extract_json(out)
    except LLMError:
        # one repair attempt
        out = complete(system, prompt + "\n\nYour previous reply was not valid JSON. Return valid JSON only.", max_tokens)
        return _extract_json(out)
