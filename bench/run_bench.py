"""Benchmark orchestrator.

For each model x task, run K independent samples. Each sample:
  attempt 0: raw generation -> compile/run/score
  attempts 1..MAX_REPAIR_ROUNDS: feed failure back, regenerate, rescore
  (stops early on pass)

The two headline numbers this produces, reported as mean +/- std over the K
sample-runs (not pass@k-any — we want a stable number with honest error bars):
  raw_pass_rate      — how well the model writes Mojo cold (the gap)
  repaired_pass_rate — how much a compiler-in-the-loop closes it (the product)

Usage:
  export ANTHROPIC_API_KEY=...
  python run_bench.py                 # full run (K from config)
  python run_bench.py --k 1           # single sample per task (cheap)
  python run_bench.py --dry           # harness-only run using canned sources, no API
  python run_bench.py --task <id>     # single task (cheap live smoke test)
  python run_bench.py --limit N       # first N tasks
  python run_bench.py --salvage results/run_<stamp>.json   # reuse valid
      samples (non-bench_error) from a prior — possibly interrupted or
      credit-exhausted — run instead of paying to regenerate them; only
      fetches new samples to fill each task up to K
"""
from __future__ import annotations

import argparse
import json
import statistics
import time
from datetime import datetime, timezone
from pathlib import Path

from config import TASKS_FILE, RESULTS_DIR, MODELS, MAX_REPAIR_ROUNDS, PRICING, K
import compiler


def load_tasks() -> list[dict]:
    return json.loads(TASKS_FILE.read_text())["tasks"]


def run_sample(model: str, task: dict) -> dict:
    """One independent raw -> repair chain for a task. Never raises: a bench
    error is recorded as a failed sample so every task keeps exactly K samples
    (needed for the per-sample-run variance)."""
    import generate  # deferred so --dry works without the anthropic package/key

    try:
        attempts = []
        t0 = time.time()
        source, usage = generate.generate_raw(model, task["prompt"])
        api_s = round(time.time() - t0, 2)
        verdict = compiler.check(source, task["expected_stdout"])
        attempts.append({"round": 0, "source": source, "api_s": api_s, **usage, **verdict.to_dict()})

        rounds = 0
        while not verdict.passed and rounds < MAX_REPAIR_ROUNDS:
            rounds += 1
            t0 = time.time()
            source, usage = generate.generate_repair(
                model, task["prompt"], source, verdict.stage, verdict.errors
            )
            api_s = round(time.time() - t0, 2)
            verdict = compiler.check(source, task["expected_stdout"])
            attempts.append({"round": rounds, "source": source, "api_s": api_s, **usage, **verdict.to_dict()})

        # OpenRouter attempts carry a real billed cost_usd; Anthropic attempts
        # don't (no such field in that API) — real_cost stays None in that
        # case so the model-level rollup knows to fall back to PRICING.
        real_costs = [a["cost_usd"] for a in attempts if "cost_usd" in a]
        return {
            "raw_pass": attempts[0]["passed"],
            "final_pass": verdict.passed,
            "rounds_used": rounds,
            "first_failure_stage": attempts[0]["stage"],
            "tokens_in": sum(a["tokens_in"] for a in attempts),
            "tokens_out": sum(a["tokens_out"] for a in attempts),
            "real_cost_usd": sum(real_costs) if real_costs else None,
            "attempts": attempts,
        }
    except Exception as e:  # keep the run alive; record as a failed sample
        return {
            "raw_pass": False, "final_pass": False, "rounds_used": 0,
            "first_failure_stage": "bench_error", "attempts": [],
            "tokens_in": 0, "tokens_out": 0, "real_cost_usd": None, "bench_error": str(e),
        }


def load_salvage(path: str) -> dict[tuple[str, str], list[dict]]:
    """Index valid (non-bench_error) samples from a prior results file by
    (model, task_id), so a rerun can reuse already-paid-for API calls instead
    of regenerating them. Order is preserved — taking the first K of these is
    an unbiased subsample, equivalent to having only run K in the first place."""
    run = json.loads(Path(path).read_text())
    lookup: dict[tuple[str, str], list[dict]] = {}
    for m in run["models"]:
        for t in m["tasks"]:
            valid = [s for s in t["samples"] if not s.get("bench_error")]
            if valid:
                lookup[(m["model"], t["task_id"])] = valid
    return lookup


def run_task(model: str, task: dict, k: int, salvaged: list[dict] | None = None) -> dict:
    reused = list((salvaged or [])[:k])
    fresh_needed = k - len(reused)
    samples = reused + [run_sample(model, task) for _ in range(fresh_needed)]
    if reused:
        print(f"    (reused {len(reused)}/{k} samples from salvage; "
              f"generated {fresh_needed} fresh)", flush=True)
    real_costs = [s["real_cost_usd"] for s in samples if s.get("real_cost_usd") is not None]
    return {
        "task_id": task["id"],
        "category": task["category"],
        "k": k,
        "raw_pass_rate": sum(s["raw_pass"] for s in samples) / k,
        "repaired_pass_rate": sum(s["final_pass"] for s in samples) / k,
        "tokens_in": sum(s["tokens_in"] for s in samples),
        "tokens_out": sum(s["tokens_out"] for s in samples),
        "real_cost_usd": sum(real_costs) if real_costs else None,
        "samples": samples,
    }


def _cost_usd(model: str, tokens_in: int, tokens_out: int) -> float | None:
    if model not in PRICING:
        return None
    in_rate, out_rate = PRICING[model]
    return round((tokens_in * in_rate + tokens_out * out_rate) / 1_000_000, 4)


def run_model(model: str, tasks: list[dict], k: int,
              salvage: dict[tuple[str, str], list[dict]] | None = None) -> dict:
    results = []
    for i, task in enumerate(tasks, 1):
        print(f"[{model}] {i}/{len(tasks)} {task['id']} (k={k}) ...", flush=True)
        salvaged = (salvage or {}).get((model, task["id"]))
        r = run_task(model, task, k, salvaged)
        print(f"    raw={r['raw_pass_rate']:.0%} final={r['repaired_pass_rate']:.0%}", flush=True)
        results.append(r)

    n = len(results)
    # Per-sample-run rates: treat sample index s across all tasks as one full
    # run, so std over the K columns estimates real run-to-run variance.
    raw_runs, rep_runs = [], []
    for s in range(k):
        raw_runs.append(sum(r["samples"][s]["raw_pass"] for r in results) / n)
        rep_runs.append(sum(r["samples"][s]["final_pass"] for r in results) / n)
    std = statistics.pstdev if k > 1 else (lambda xs: 0.0)

    tokens_in = sum(r["tokens_in"] for r in results)
    tokens_out = sum(r["tokens_out"] for r in results)
    # raw = attempt-0 of every sample; the delta vs total is the repair cost
    raw_in = sum(s["attempts"][0]["tokens_in"] for r in results for s in r["samples"] if s["attempts"])
    raw_out = sum(s["attempts"][0]["tokens_out"] for r in results for s in r["samples"] if s["attempts"])

    # Prefer OpenRouter's real billed cost (per-attempt cost_usd) over the
    # PRICING-table estimate — confirmed the latter can be off by ~70% on
    # reasoning-heavy models where hidden reasoning tokens aren't reflected
    # in a static $/MTok table. Anthropic attempts have no cost_usd, so this
    # falls back to _cost_usd for that path automatically (real_costs empty).
    task_real_costs = [r["real_cost_usd"] for r in results if r.get("real_cost_usd") is not None]
    raw_real_costs = [
        a["cost_usd"] for r in results for s in r["samples"] for a in s["attempts"]
        if a["round"] == 0 and "cost_usd" in a
    ]
    total_cost = sum(task_real_costs) if task_real_costs else _cost_usd(model, tokens_in, tokens_out)
    raw_cost = sum(raw_real_costs) if raw_real_costs else _cost_usd(model, raw_in, raw_out)

    return {
        "model": model,
        "k": k,
        "raw_pass_rate": statistics.mean(raw_runs),
        "raw_pass_std": std(raw_runs),
        "repaired_pass_rate": statistics.mean(rep_runs),
        "repaired_pass_std": std(rep_runs),
        "tokens_in": tokens_in,
        "tokens_out": tokens_out,
        "raw_cost_usd": raw_cost,
        "total_cost_usd": total_cost,
        "tasks": results,
    }


def dry_run(tasks: list[dict]) -> None:
    """Exercise the harness without any API calls: a canned-correct FizzBuzz
    and canned-wrong everything else. Validates compiler.py end to end."""
    fizz = (
        "def main():\n"
        "    for i in range(1, 16):\n"
        "        if i % 15 == 0:\n            print(\"FizzBuzz\")\n"
        "        elif i % 3 == 0:\n            print(\"Fizz\")\n"
        "        elif i % 5 == 0:\n            print(\"Buzz\")\n"
        "        else:\n            print(i)\n"
    )
    v = compiler.check(fizz, tasks[0]["expected_stdout"])
    print("dry fizzbuzz ->", v.stage)
    v2 = compiler.check("class X:\n    pass\n\ndef main():\n    pass\n", "x\n")
    print("dry pyclass  ->", v2.stage)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry", action="store_true", help="harness self-test, no API")
    parser.add_argument("--task", help="run only the task with this id")
    parser.add_argument("--limit", type=int, help="run only the first N tasks")
    parser.add_argument("--k", type=int, default=K,
                        help=f"samples per task (default {K} from config; use 1 for cheap smoke tests)")
    parser.add_argument("--salvage", help="prior results JSON to reuse valid samples from "
                        "(skips regenerating anything that already succeeded there)")
    args = parser.parse_args()

    tasks = load_tasks()
    if args.dry:
        dry_run(tasks)
        return
    if args.task:
        tasks = [t for t in tasks if t["id"] == args.task]
        if not tasks:
            raise SystemExit(f"no task with id {args.task!r}")
    if args.limit:
        tasks = tasks[: args.limit]

    salvage = load_salvage(args.salvage) if args.salvage else None
    if salvage:
        n_samples = sum(len(v) for v in salvage.values())
        print(f"salvage: {len(salvage)} (model, task) pairs, {n_samples} reusable samples "
              f"loaded from {args.salvage}", flush=True)

    RESULTS_DIR.mkdir(exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    t0 = time.time()
    run = {
        "run_id": stamp,
        "toolchain": compiler.toolchain_version(),
        "n_tasks": len(tasks),
        "k": args.k,
        "max_repair_rounds": MAX_REPAIR_ROUNDS,
        "models": [run_model(m, tasks, args.k, salvage) for m in MODELS],
        "wall_time_s": None,
    }
    run["wall_time_s"] = round(time.time() - t0, 1)

    out = RESULTS_DIR / f"run_{stamp}.json"
    out.write_text(json.dumps(run, indent=2))
    print(f"\nwrote {out}")
    for m in run["models"]:
        cost = f" · ${m['total_cost_usd']:.2f}" if m["total_cost_usd"] is not None else ""
        print(f"{m['model']}: raw {m['raw_pass_rate']:.0%}±{m['raw_pass_std']:.0%} -> "
              f"repaired {m['repaired_pass_rate']:.0%}±{m['repaired_pass_std']:.0%}"
              f" · {m['tokens_in']}in/{m['tokens_out']}out tok{cost}")


if __name__ == "__main__":
    main()
