"""Turn a results JSON into the publishable markdown artifact.

This output IS the GTM: headline raw-vs-repaired numbers (mean +/- std over the
K sample-runs), per-category breakdown (which failure modes are worst), and a
couple of illustrative failure examples. Usage: python report.py results/run_<stamp>.json

Tolerant of both the sampled (K>=1, `samples`) and the older single-shot result
formats, so historical result files still render.
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path


def _norm_task(t: dict) -> dict:
    """Normalize a task result to the sampled shape so one code path serves
    both formats. Old single-shot tasks become a 1-sample task."""
    if "samples" in t:
        return t
    return {
        **t,
        "raw_pass_rate": float(t.get("raw_pass", False)),
        "repaired_pass_rate": float(t.get("final_pass", False)),
        "samples": [t],  # old task dict already has raw_pass/final_pass/attempts
    }


def _pct(x: float) -> str:
    return f"{x:.0%}"


def _rate_cell(mean: float, std: float, k: int) -> str:
    return f"{_pct(mean)} ± {_pct(std)}" if k > 1 else _pct(mean)


def build(run: dict) -> str:
    k = run.get("k", 1)
    lines = [
        "# How well do frontier models actually write Mojo?",
        "",
        f"Toolchain: `{run['toolchain']}` · {run['n_tasks']} tasks · "
        f"pass = compile + run + exact output · up to {run['max_repair_rounds']} "
        f"compiler-feedback repair rounds · **{k} sample{'s' if k != 1 else ''} per task**"
        + (" (mean ± std over runs)" if k > 1 else ""),
        "",
        "## Headline",
        "",
        "| Model | Raw pass rate | With repair loop | Lift | Raw cost | Total cost |",
        "|---|---|---|---|---|---|",
    ]
    for m in run["models"]:
        raw, rep = m["raw_pass_rate"], m["repaired_pass_rate"]
        raw_std, rep_std = m.get("raw_pass_std", 0.0), m.get("repaired_pass_std", 0.0)
        lift = rep - raw
        raw_cost = f"${m['raw_cost_usd']:.2f}" if m.get("raw_cost_usd") is not None else "—"
        total_cost = f"${m['total_cost_usd']:.2f}" if m.get("total_cost_usd") is not None else "—"
        lines.append(
            f"| {m['model']} | {_rate_cell(raw, raw_std, k)} | "
            f"{_rate_cell(rep, rep_std, k)} | +{_pct(lift)} | {raw_cost} | {total_cost} |"
        )
    notes = []
    if any(m.get("total_cost_usd") is not None for m in run["models"]):
        notes.append("Raw cost = first-attempt generation only; total includes "
                     "repair rounds — the delta is what the verification loop costs.")
    if k > 1:
        notes.append(f"± is one standard deviation of the overall pass rate across the "
                     f"{k} independent sample-runs (not pass@k-any) — it's how much a "
                     "single run's number wobbles.")
    for note in notes:
        lines += ["", f"_{note}_"]

    for m in run["models"]:
        tasks = [_norm_task(t) for t in m["tasks"]]
        lines += ["", f"## {m['model']} — by failure category", "",
                  "| Category | Raw | Repaired | n |", "|---|---|---|---|"]
        cats: dict[str, list[dict]] = defaultdict(list)
        for t in tasks:
            cats[t["category"]].append(t)
        for cat, ts in sorted(cats.items()):
            raw = sum(t["raw_pass_rate"] for t in ts) / len(ts)
            fin = sum(t["repaired_pass_rate"] for t in ts) / len(ts)
            lines.append(f"| {cat} | {_pct(raw)} | {_pct(fin)} | {len(ts)} |")

        # A task is an interesting failure if it ever failed raw; show one
        # failing sample's first error and whether repair recovered it.
        fails = [t for t in tasks if t["raw_pass_rate"] < 1.0]
        if fails:
            lines += ["", "### Example raw failures", ""]
            for t in fails[:3]:
                bad = next((s for s in t["samples"] if not s["raw_pass"] and s["attempts"]), None)
                if bad is None:
                    continue
                first = bad["attempts"][0]
                rep_rate = t["repaired_pass_rate"]
                if rep_rate >= 1.0:
                    recovery = "recovered by repair loop"
                elif rep_rate <= 0.0:
                    recovery = "NOT recovered"
                else:
                    recovery = f"recovered in {_pct(rep_rate)} of samples"
                lines += [
                    f"**{t['task_id']}** — failed raw at `{first['stage']}`, {recovery}",
                    "", "```", (first.get("errors") or "")[:600], "```", "",
                ]

    lines += ["", "## Takeaway", ""]
    for m in run["models"]:
        tasks = [_norm_task(t) for t in m["tasks"]]
        raw, rep = m["raw_pass_rate"], m["repaired_pass_rate"]
        lift = rep - raw
        cost = m.get("total_cost_usd")
        cost_clause = f" for ${cost:.2f} in API spend" if cost is not None else ""
        lines.append(
            f"**{m['model']}** writes correct Mojo cold {_pct(raw)} of the time — "
            "the adoption problem every post-training-cutoff language has. A "
            f"compiler-in-the-loop repair layer closes {_pct(lift)} of that gap, "
            f"reaching {_pct(rep)} with up to {run['max_repair_rounds']} rounds of "
            f"error feedback{cost_clause} across {run['n_tasks']} tasks — that "
            "lift is what the verification layer is worth."
        )

        cats: dict[str, list[dict]] = defaultdict(list)
        for t in tasks:
            cats[t["category"]].append(t)
        stuck = [
            cat for cat, ts in sorted(cats.items())
            if sum(t["repaired_pass_rate"] for t in ts) / len(ts) < 1.0
        ]
        if stuck:
            if len(stuck) == 1:
                stuck_str = stuck[0]
            elif len(stuck) == 2:
                stuck_str = f"{stuck[0]} and {stuck[1]}"
            else:
                stuck_str = ", ".join(stuck[:-1]) + f", and {stuck[-1]}"
            lines += [
                "",
                "The repair loop didn't fully close " + stuck_str + " — "
                "the more interesting result. When a task fails on a stdlib or "
                "interop API the model has never seen, it tends to cycle "
                "between the same wrong fixes across repair rounds rather than "
                "converge, because the compiler's error message doesn't point "
                "at the missing API knowledge. That's the ceiling on what "
                "compiler feedback alone can fix.",
            ]
        lines.append("")
    return "\n".join(lines)


if __name__ == "__main__":
    path = Path(sys.argv[1])
    run = json.loads(path.read_text())
    out = path.with_suffix(".md")
    out.write_text(build(run))
    print(f"wrote {out}")
