"""Model interface: raw generation + repair-round generation.

Two backends, dispatched on the model id:
  - no "/" in the id  -> native Anthropic SDK (e.g. "claude-sonnet-5")
  - "/" in the id     -> OpenRouter's OpenAI-compatible API (e.g.
                         "openai/gpt-5.6-terra-pro", "google/gemini-3.1-pro-preview")
OpenRouter ids are always "vendor/model", so the slash is a reliable router —
one account/key covers every non-Anthropic provider instead of separate
OpenAI/Google SDKs and billing relationships.
"""
from __future__ import annotations

import re

import anthropic
import openai

from config import (
    ANTHROPIC_API_KEY,
    OPENROUTER_API_KEY,
    OPENROUTER_BASE_URL,
    MAX_TOKENS,
    OPENROUTER_MAX_TOKENS,
    THINKING,
    SYSTEM_PROMPT,
    REPAIR_PROMPT_TEMPLATE,
)

_anthropic_client: anthropic.Anthropic | None = None
_openrouter_client: openai.OpenAI | None = None


def _get_anthropic_client() -> anthropic.Anthropic:
    global _anthropic_client
    if _anthropic_client is None:
        if not ANTHROPIC_API_KEY:
            raise RuntimeError("ANTHROPIC_API_KEY not set — export it before running.")
        _anthropic_client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
    return _anthropic_client


def _get_openrouter_client() -> openai.OpenAI:
    global _openrouter_client
    if _openrouter_client is None:
        if not OPENROUTER_API_KEY:
            raise RuntimeError("OPENROUTER_API_KEY not set — export it before running.")
        _openrouter_client = openai.OpenAI(api_key=OPENROUTER_API_KEY, base_url=OPENROUTER_BASE_URL)
    return _openrouter_client


def _call_anthropic(model: str, messages: list[dict]) -> tuple[str, dict]:
    resp = _get_anthropic_client().messages.create(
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


def _call_openrouter(model: str, messages: list[dict]) -> tuple[str, dict]:
    # No reasoning-effort/thinking param here: unlike Anthropic there's no
    # single knob that means "off" across every OpenRouter-hosted vendor, so
    # every model runs its own provider default. Noted as a methodology
    # caveat rather than solved — see README. Because hidden reasoning tokens
    # count against max_tokens, this budget is deliberately much larger than
    # the Anthropic path's — a reasoning-heavy model that exhausts a small
    # budget on reasoning alone emits empty/truncated code, which is a
    # harness artifact, not a real failure (confirmed on deepseek-v4-pro and
    # glm-5.2 at MAX_TOKENS=2000).
    resp = _get_openrouter_client().chat.completions.create(
        model=model,
        max_tokens=OPENROUTER_MAX_TOKENS,
        messages=[{"role": "system", "content": SYSTEM_PROMPT}, *messages],
    )
    text = resp.choices[0].message.content or ""
    usage = {
        "tokens_in": resp.usage.prompt_tokens,
        "tokens_out": resp.usage.completion_tokens,
    }
    # OpenRouter reports the real billed cost per call directly — more
    # reliable than deriving cost from a static PRICING table, since hidden
    # reasoning tokens and per-provider rates aren't always reflected there
    # (confirmed: PRICING-derived cost underestimated real spend by ~70% on
    # this exact pair of models).
    cost = getattr(resp.usage, "cost", None)
    if cost is not None:
        usage["cost_usd"] = cost
    return text, usage


def _call(model: str, messages: list[dict]) -> tuple[str, dict]:
    if "/" in model:
        return _call_openrouter(model, messages)
    return _call_anthropic(model, messages)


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
