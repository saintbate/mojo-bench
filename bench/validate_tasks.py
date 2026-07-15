"""Validate every task against its hand-written reference solution.

A task is trustworthy only if tasks/reference/<task_id>.mojo compiles, runs,
and produces exactly expected_stdout through the same oracle the benchmark
uses (compiler.check). Exits non-zero if any task fails — run this before
publishing numbers from a new task set or toolchain.

Usage: python bench/validate_tasks.py [task_id ...]
"""
from __future__ import annotations

import json
import sys

from config import TASKS_FILE, REFERENCE_DIR
import compiler


def main() -> None:
    tasks = json.loads(TASKS_FILE.read_text())["tasks"]
    only = set(sys.argv[1:])
    if only:
        tasks = [t for t in tasks if t["id"] in only]

    failures = 0
    for t in tasks:
        ref = REFERENCE_DIR / f"{t['id']}.mojo"
        if not ref.exists():
            print(f"      MISSING  {t['id']}")
            failures += 1
            continue
        v = compiler.check(ref.read_text(), t["expected_stdout"])
        status = "ok" if v.passed else v.stage.upper()
        print(f"{status:>13}  {t['id']}  ({v.duration_s:.1f}s)")
        if not v.passed:
            failures += 1
            print("    " + (v.errors or "").strip()[:2000].replace("\n", "\n    "))

    print(f"\n{len(tasks) - failures}/{len(tasks)} tasks validated")
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
