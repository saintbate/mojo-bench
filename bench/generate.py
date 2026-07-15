"""Model interface: raw generation + repair-round generation via Anthropic API.

Cross-vendor (OpenAI/Gemini) adapters are stubbed at the bottom.
"""
from __future__ import annotations

import re

import anthropic

from config import (
    ANTHROPIC_API_KEY,
    MAX_TOKENS,
    THINKING,
    SYSTEM_PROMPT,
    REPAIR_PROMPT_TEMPLATE,
)

_client: anthropic.Anthropic | None = None


def _get_client() -> anthropic.Anthropic:
    global _client
    if _client is None:
        if not ANTHROPIC_API_KEY:
            raise RuntimeError("ANTHROPIC_API_KEY not set — export it before running.")
        _client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
    return _client


def _call(model: str, messages: list[dict]) -> tuple[str, dict]:
    resp = _get_client().messages.create(
        model=model,
        max_tokens=MAX_TOKENS,
        thinking=THINKING,
        system=SYSTEM_PROMPT,
        messages=messages,
    )
    text = "".join(b.text for b in resp.content if b.type == "text")
    usage = {
        "tokens_in": resp.usage.input_tokens,
        "tokens_out": resp.usage.output_tokens,
    }
    return text, usage


def strip_fences(text: str) -> str:
    """Models sometimes fence code despite instructions; strip defensively."""
    m = re.search(r"```(?:mojo|python)?\s*\n(.*?)```", text, re.DOTALL)
    return (m.group(1) if m else text).strip() + "\n"


def generate_raw(model: str, task_prompt: str) -> tuple[str, dict]:
    text, usage = _call(model, [{"role": "user", "content": task_prompt}])
    return strip_fences(text), usage


def generate_repair(model: str, task_prompt: str, prev_source: str, stage: str, errors: str) -> tuple[str, dict]:
    """One repair round: original task + previous source + compiler/runtime feedback."""
    repair_msg = REPAIR_PROMPT_TEMPLATE.format(source=prev_source, stage=stage, errors=errors)
    messages = [
        {"role": "user", "content": task_prompt},
        {"role": "assistant", "content": prev_source},
        {"role": "user", "content": repair_msg},
    ]
    text, usage = _call(model, messages)
    return strip_fences(text), usage


# --- TODO(handoff): cross-vendor adapters -----------------------------------
# def generate_raw_openai(model, task_prompt): ...
# def generate_raw_gemini(model, task_prompt): ...
# Keep the same (task_prompt) -> source signature so run_bench stays vendor-
# agnostic; register vendors in a dict {model_prefix: fn}.
