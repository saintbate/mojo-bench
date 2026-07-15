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
# Models to benchmark. Each gets a full raw + repaired run.
MODELS = [
    "claude-sonnet-5",
    "claude-opus-4-8",
    # "claude-haiku-4-5",   # cheaper contrast point
    # TODO(handoff): add OpenAI/Gemini via their SDKs for the cross-vendor story
]
MAX_TOKENS = 2000
# pass@1 benchmark: thinking off so the whole token budget is the program
# itself. Sonnet 5 runs adaptive thinking when the field is omitted, and
# rejects non-default temperature/top_p with a 400 — so no sampling params.
THINKING = {"type": "disabled"}

# $/MTok (input, output) for cost reporting. Sonnet 5 has intro pricing
# ($2/$10) through 2026-08-31; standard rates used here.
PRICING = {
    "claude-sonnet-5": (3.00, 15.00),
    "claude-haiku-4-5": (1.00, 5.00),
    "claude-opus-4-8": (5.00, 25.00),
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
