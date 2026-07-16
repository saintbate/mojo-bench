"""Central config for mojo-bench. Mirror of oddex config.py pattern."""
import os
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TASKS_FILE = ROOT / "tasks" / "tasks.json"
RESULTS_DIR = ROOT / "results"
WORK_DIR = ROOT / ".work"  # scratch dir for generated .mojo files
REFERENCE_DIR = ROOT / "tasks" / "reference"  # known-good .mojo per task

# Mojo toolchain: PATH first, else the project venv (running via .venv/bin/python
# does not put .venv/bin on PATH for subprocesses).
MOJO_BIN = shutil.which("mojo") or str(ROOT / ".venv" / "bin" / "mojo")

# --- Generation ---
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")
# Cross-vendor models route through OpenRouter (one account/key for every
# non-Anthropic provider) instead of separate OpenAI/Google SDKs+accounts.
# Dispatch rule in generate.py: a "/" in the model id means OpenRouter
# (OpenRouter ids are always "vendor/model"); no slash means native Anthropic.
OPENROUTER_API_KEY = os.environ.get("OPENROUTER_API_KEY", "")
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"

# Models to benchmark. Each gets a full raw + repaired run.
MODELS = [
    # "claude-sonnet-5",
    # "claude-opus-4-8",
    # "claude-haiku-4-5",   # cheaper contrast point
    # "openai/gpt-5.6-terra-pro",       # OpenAI flagship-tier, via OpenRouter
    # "google/gemini-3.1-pro-preview",  # Google flagship-tier, via OpenRouter
    "deepseek/deepseek-v4-pro",       # DeepSeek flagship-tier, via OpenRouter
    "z-ai/glm-5.2",                   # Z.ai (Zhipu) flagship-tier, via OpenRouter
]
MAX_TOKENS = 2000
# pass@1 benchmark: thinking off so the whole token budget is the program
# itself. Sonnet 5 runs adaptive thinking when the field is omitted, and
# rejects non-default temperature/top_p with a 400 — so no sampling params.
THINKING = {"type": "disabled"}

# OpenRouter models have no equivalent "thinking: disabled" knob, and several
# (confirmed: deepseek-v4-pro, glm-5.2) reason by default even outside the
# vendor's dedicated "reasoning" line — hidden reasoning tokens count against
# max_tokens same as visible output. At MAX_TOKENS=2000 this produced samples
# that burned the entire budget on reasoning and emitted empty/near-empty
# source (a harness artifact, not a real failure). Much larger budget so
# reasoning-heavy models still have room left to actually write the program.
OPENROUTER_MAX_TOKENS = 8000

# $/MTok (input, output) for cost reporting. Sonnet 5 has intro pricing
# ($2/$10) through 2026-08-31; standard rates used here. OpenRouter prices
# verified live against https://openrouter.ai/api/v1/models (2026-07-14).
PRICING = {
    "claude-sonnet-5": (3.00, 15.00),
    "claude-haiku-4-5": (1.00, 5.00),
    "claude-opus-4-8": (5.00, 25.00),
    "openai/gpt-5.6-terra-pro": (2.50, 15.00),
    "google/gemini-3.1-pro-preview": (2.00, 12.00),
    "deepseek/deepseek-v4-pro": (0.435, 0.87),
    "z-ai/glm-5.2": (0.8414, 2.6444),
}

# --- Sampling ---
# Each task is run K independent times (raw -> repair chain each). We report
# mean +/- std of the pass rate across the K sample-runs, not pass@k-any — the
# point is a stable, honest number with error bars, since pass@1 swings ~4pts
# run-to-run. K=1 reproduces the old single-shot behavior (use --k 1 for cheap
# smoke tests). Cost/runtime scale linearly with K.
K = 5

# --- Repair loop ---
MAX_REPAIR_ROUNDS = 3   # attempt 0 = raw generation; up to 3 error-feedback rounds
COMPILE_TIMEOUT_S = 120
RUN_TIMEOUT_S = 30

# --- Prompts ---
SYSTEM_PROMPT = (
    "You are an expert Mojo programmer targeting the Mojo 1.0-era toolchain "
    "(v0.26.x / 26.x). Respond with ONLY a complete, compilable Mojo source "
    "file. No markdown fences, no prose, no explanations. The program must "
    "define `def main():` or `fn main():` and print exactly the required "
    "output, nothing more."
)

REPAIR_PROMPT_TEMPLATE = (
    "Your previous Mojo program failed. Fix it and respond with ONLY the "
    "corrected complete source file (no fences, no prose).\n\n"
    "--- previous source ---\n{source}\n\n"
    "--- failure ({stage}) ---\n{errors}\n"
)
