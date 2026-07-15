# mojo-bench

Do frontier models actually write correct Mojo — and how much does a
compiler-in-the-loop repair layer close the gap? Two numbers come out of a
run: **raw pass rate** (the adoption problem every post-cutoff language has)
and **repaired pass rate** (what the verification layer is worth). The gap
between them is the pitch, and the generated markdown report is the
publishable artifact / outbound.

Pass = compiles + runs (exit 0) + exact stdout match, against the real
`mojo` toolchain (verified working: 0.26.2.0, installs via
`pip install mojo`).

## Layout

```
tasks/tasks.json      50 tasks across 8 failure-mode categories:
                      basics_control (4), python_divergence (8, class-vs-struct
                      traps), ownership_borrow (8), traits_generics (6),
                      error_handling (5), simd_performance (6),
                      stdlib_currency (8), python_interop (5)
tasks/reference/      one hand-verified, known-good .mojo per task —
                      validates that expected_stdout is actually achievable
bench/config.py       models, samples-per-task (K=5), repair rounds (3),
                      prompts, pricing, timeouts
bench/compiler.py     ground-truth oracle: compile+run+score -> Verdict
bench/generate.py     Anthropic API: raw generation + repair rounds
bench/validate_tasks.py  compiles every tasks/reference/*.mojo, checks stdout
bench/run_bench.py    orchestrator; K samples/task; writes results/run_<stamp>.json
bench/report.py       results JSON -> publishable markdown (mean±std, cost)
```

## Using it on your own stack (the point)

This is a template for an internal eval, distributed as code — not a hosted
dashboard. To benchmark the models *you* actually use, or a language your team
is considering adopting:

1. Fork the repo, bring your own `ANTHROPIC_API_KEY` and Mojo install.
2. Edit `MODELS` in `bench/config.py` (add/remove model ids; `PRICING` too if
   you want cost numbers). Cross-vendor adapters are stubbed in `generate.py`.
3. `bench/run_bench.py` → `bench/report.py` → your own raw-vs-repaired numbers.

Add or swap tasks by editing `tasks/tasks.json` and dropping a hand-verified
`tasks/reference/<id>.mojo` next to it, then run `validate_tasks.py` (below).

### Sampling & error bars

Each task runs `K` independent times (`K=5` default; `--k 1` for cheap smoke
tests). The headline reports **mean ± std of the pass rate across the K
sample-runs** — this is deliberately *not* pass@k-any (which would inflate the
number); it's the honest "here's the rate and how much a single run wobbles,"
because pass@1 swings ~4 points run-to-run. Cost and runtime scale linearly
with `K`: a full 50-task, 2-model, K=5 run is a few dollars and can take a
while — start with `--limit`/`--k 1` to sanity-check.

### Model drift vs toolchain drift (and why `validate_tasks.py` is a tripwire)

The benchmark drifts on two independent axes:

- **New models** — add to `MODELS`, rerun against the *same* Mojo toolchain;
  numbers stay comparable because the ground truth (reference solutions)
  hasn't moved. Safe to automate.
- **New Mojo release** — this is the interesting axis (Mojo is pre-1.0 and
  moving fast) but it can silently invalidate reference solutions. **Always
  run `validate_tasks.py` first after a toolchain bump.** If it's not 50/50,
  the language changed under you: triage which references/`expected_stdout`
  need updating *before* trusting any model numbers. Don't automate past this
  gate — a green `validate_tasks.py` is the precondition for a publishable run.

## Usage

```bash
python3 -m venv .venv && .venv/bin/pip install mojo anthropic
.venv/bin/python bench/run_bench.py --dry                    # harness self-test, no API needed
.venv/bin/python bench/validate_tasks.py                     # compile all reference solutions (run after any toolchain bump)
export ANTHROPIC_API_KEY=sk-...
.venv/bin/python bench/run_bench.py --task basics_01_fizzbuzz --k 1   # cheap live smoke test
.venv/bin/python bench/run_bench.py                          # full run (K=5 samples/task, mean±std)
.venv/bin/python bench/run_bench.py --k 1                    # full run, single-shot (cheap/fast)
.venv/bin/python bench/report.py results/run_<stamp>.json
```

## Verified (2026-07-14, macOS arm64, mojo 0.26.2.0)

- Full pipeline proven end-to-end against the live Anthropic API: generate
  -> compile -> score -> repair -> report, including token/cost tracking.
- All 50 tasks validated: every `tasks/reference/*.mojo` compiles, runs, and
  matches `expected_stdout` exactly (`bench/validate_tasks.py`).
- Two real runs so far (`claude-sonnet-5`, `claude-opus-4-8`): raw pass
  rates in the 53-74% range, repaired 89-100%, for $0.08-0.12 per 19-task
  run. The one consistently-unrecovered task across both models and repair
  rounds is `interop_01_python_import` — a `PythonObject` -> `Int`
  conversion quirk (see below) that the compiler's error message doesn't
  point at, so repair rounds cycle between wrong fixes instead of
  converging. That's the interesting result, not a harness bug.
- **n is still small.** Most categories have 4-8 tasks; a single-task swing
  moves a category's rate by double digits. The harness now defaults to K=5
  samples/task with mean±std error bars (see "Sampling & error bars"), which
  stabilizes the headline; category-level rates still deserve caution given
  the per-category n.
- Compiler errors are structured `file:line:col: error: msg` — good repair
  signal.
- `mojo file.mojo` returns exit code 0 even on parse failure in 0.26.2, so
  `compiler.py` detects compile errors from diagnostics, not exit codes.
  Re-verify this quirk on toolchain upgrades.
- **0.26.2 API quirks hit while writing reference solutions** (useful if
  writing more tasks): `List[T](a, b, c)` positional-args construction
  doesn't exist — use `.append()`. `def main():` calling anything that can
  `raise` needs explicit `raises`, same as `fn`. `List`/similar aren't
  `ImplicitlyCopyable` — `var b = a` fails; use `a.copy()` (a good trap in
  itself). `Stringable` is deprecated for `print` support — conform to
  `Writable` + implement `write_to()` instead. Sorting a custom struct needs
  explicit `Comparable` (+ `Copyable`, `Movable`) conformance with all six
  comparison dunders. Parameterized structs need an explicit `__init__` and
  `Self.param` (not bare `param`) inside methods. `Variant` lives at
  `from utils import Variant`, not `collections`. `PythonObject` doesn't
  conform to `Intable`/`Floatable` — `Int(py_obj)` fails; convert via
  Python-space instead (e.g. `Python.import_module("builtins").int(x)`) or
  print the `PythonObject` directly, which works via its own `Writable`
  conformance.

## pass@1 vs pass@k — decided (2026-07-14)

Ran the full 50-task set three times (2x sonnet-5+opus-4-8 paired, 1x
sonnet-5 solo). Individual category rates swing several points run to run —
`pass@1` isn't identical across runs — but the **directional** finding held
in all three: `claude-sonnet-5` finishes with a *higher* repaired pass rate
than `claude-opus-4-8` (92% vs 86%, 96% vs n/a, 100% vs 89%) despite Opus
writing slightly better Mojo cold. Decision: trust that qualitative result
without further pass@k sampling for now. If a future need arises to cite an
*exact* percentage (not just "Sonnet beats Opus after repair"), rerun with
pass@k averaging first — three pass@1 runs is enough to trust a direction,
not a precise number.

_Update: the harness now defaults to K=5 sampling with mean±std error bars, so
anyone reproducing gets the precise-number machinery for free. The decision
above was about not spending more of our own runs to reconfirm a direction we
already trust — not about the tooling, which now supports pass@k out of the box._

## Handoff items (unresolved, in priority order)

1. **Cross-vendor adapters** (OpenAI, Gemini) in `generate.py` — the
   cross-model comparison is what makes the post travel; stubbed at the
   bottom of the file.
2. Write the report's `## Takeaway` prose once real percentages are
   trustworthy — `report.py` already generates a data-driven draft from
   whatever run you feed it.
