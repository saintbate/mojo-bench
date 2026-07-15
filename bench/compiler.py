"""Compile-and-run harness. The ground-truth oracle for the whole benchmark.

Verdict pipeline per attempt:
  1. compile+run via `mojo <file>` (JIT path; single step)
  2. exit code 0?
  3. stdout exact match?

Returns a structured Verdict so the repair loop can feed errors back and the
scorer can attribute failures to a stage (compile / runtime / wrong_output).
"""
from __future__ import annotations

import os
import subprocess
import time
import uuid
from dataclasses import dataclass, field, asdict

from config import WORK_DIR, MOJO_BIN, COMPILE_TIMEOUT_S, RUN_TIMEOUT_S

# Crashpad init noise on macOS pollutes the diagnostics fed back to the model.
_MOJO_ENV = {**os.environ, "MODULAR_CRASH_REPORTING_ENABLED": "false"}


@dataclass
class Verdict:
    passed: bool
    stage: str            # "pass" | "compile_error" | "runtime_error" | "wrong_output" | "timeout"
    stdout: str = ""
    errors: str = ""      # compiler or runtime stderr/stdout diagnostics
    duration_s: float = 0.0

    def to_dict(self) -> dict:
        return asdict(self)


def check(source: str, expected_stdout: str) -> Verdict:
    """Write source to a scratch file, run it with the Mojo toolchain, score it."""
    WORK_DIR.mkdir(exist_ok=True)
    path = WORK_DIR / f"attempt_{uuid.uuid4().hex[:10]}.mojo"
    path.write_text(source)

    start = time.time()
    try:
        proc = subprocess.run(
            [MOJO_BIN, str(path)],
            capture_output=True,
            text=True,
            timeout=COMPILE_TIMEOUT_S + RUN_TIMEOUT_S,
            env=_MOJO_ENV,
        )
    except subprocess.TimeoutExpired:
        return Verdict(False, "timeout", errors="timed out", duration_s=time.time() - start)
    finally:
        path.unlink(missing_ok=True)

    dur = time.time() - start
    combined = (proc.stdout or "") + (proc.stderr or "")

    # `mojo file.mojo` can return 0 even when parsing fails (observed in
    # 0.26.2), so detect compile failure by diagnostic markers, not exit code.
    compile_failed = (
        "error:" in combined
        and ("failed to parse" in combined or f"{path.name}:" in combined)
        and expected_stdout.strip() not in (proc.stdout or "")
    )
    if compile_failed:
        return Verdict(False, "compile_error", stdout=proc.stdout, errors=_trim(combined), duration_s=dur)

    if proc.returncode != 0:
        return Verdict(False, "runtime_error", stdout=proc.stdout, errors=_trim(combined), duration_s=dur)

    if proc.stdout != expected_stdout:
        diff = f"expected stdout:\n{expected_stdout!r}\nactual stdout:\n{proc.stdout!r}"
        return Verdict(False, "wrong_output", stdout=proc.stdout, errors=diff, duration_s=dur)

    return Verdict(True, "pass", stdout=proc.stdout, duration_s=dur)


def toolchain_version() -> str:
    """Best-effort `mojo --version` for self-labeling a run — reproducibility
    depends on knowing which toolchain produced the numbers. Returns e.g.
    'Mojo 0.26.2.0 (d627decc)'."""
    try:
        proc = subprocess.run(
            [MOJO_BIN, "--version"],
            capture_output=True, text=True, timeout=30, env=_MOJO_ENV,
        )
        line = ((proc.stdout or "") + (proc.stderr or "")).strip().splitlines()
        return line[0].strip() if line else "mojo (unknown)"
    except Exception:
        return "mojo (unknown)"


def _trim(text: str, limit: int = 4000) -> str:
    return text if len(text) <= limit else text[:limit] + "\n... [truncated]"


if __name__ == "__main__":
    # self-test: one known-good and one known-bad program
    good = 'def main():\n    print("answer:", 40 + 2)\n'
    bad = "class P:\n    x: Int\n\ndef main():\n    print(P(1).x)\n"
    print("good ->", check(good, "answer: 42\n").stage)
    print("bad  ->", check(bad, "1\n").stage)
