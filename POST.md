# Do frontier models actually write correct Mojo?

Every language that ships after a model's training cutoff has the same
problem: the model has never seen it. Mojo — Modular's Python-superset
systems language, still pre-1.0 and changing fast — is about as clean a test
case for this as exists. So we built a benchmark to answer two questions with
actual numbers instead of vibes:

1. **How often does a frontier model write Mojo that just works, cold?**
2. **How much of that gap does a compiler-in-the-loop repair step close?**

The setup: 50 hand-written tasks across 8 Mojo-specific failure modes (basic
control flow, the Python-instinct traps of `class` vs `struct`, ownership and
borrowing, traits and generics, error handling, SIMD, stdlib API drift, and
Python interop). Every task has a hand-verified reference solution that
actually compiles and runs against the real toolchain (Mojo 0.26.2.0) —
without that, "pass rate" is just a number you made up. A pass requires the
generated program to compile, run, exit 0, and match expected stdout exactly.
No partial credit.

Each task ran **5 independent times** per model, and we report the mean pass
rate ± one standard deviation across those 5 runs — not "best of 5," the
literal average, because the point is a number you can trust, with honest
error bars showing how much a single run wobbles. (It wobbles by about 4
points at n=1, which is exactly why we didn't stop there.)

## The headline

| Model | Raw (cold) | With repair loop | Lift | Cost |
|---|---|---|---|---|
| **claude-sonnet-5** | 55% ± 2% | **92% ± 1%** | +38pts | $1.40 |
| **claude-opus-4-8** | 60% ± 1% | 89% ± 3% | +29pts | $2.07 |

Two things jump out immediately.

**First, the size of the gap.** A model with no special Mojo training writes
correct code on the first try barely more than half the time. Feed the
compiler's own error message back to it — up to three rounds, no human in
the loop — and that climbs to ~90%. The repair loop isn't a nice-to-have;
it's most of the value. If you're building a coding tool for any
post-cutoff or fast-moving language, "does it compile" as a verification
signal is worth almost as much as the model itself.

**Second, and less expected: the stronger model doesn't win.** Opus 4.8
writes better Mojo cold than Sonnet 5 (60% vs 55%) — a real, if modest,
raw-capability edge. But after three repair rounds, Sonnet pulls ahead (92%
vs 89%), and the ±1-3% error bars say this isn't noise. Being slightly better
at a language you've barely seen doesn't automatically make you better at
*fixing your own mistakes when told exactly what's wrong*. Those are
different skills, and a benchmark that only measures raw pass@1 would have
reported the opposite ranking.

## The sharpest single finding: Python interop is a wall for one model, not the other

Both models handle Mojo's `python` interop module — `Python.import_module`,
`PythonObject`, calling back into CPython — badly on the first try. That's
expected; it's genuinely obscure API surface. What's not expected is what
happens next:

| Model | Raw | After repair | n |
|---|---|---|---|
| claude-sonnet-5 | 24% | **92%** | 5 tasks × 5 samples = 25 |
| claude-opus-4-8 | **0%** | **16%** | 5 tasks × 5 samples = 25 |

Sonnet starts from roughly the same place and the repair loop rescues almost
all of it. Opus starts at zero and the repair loop rescues almost none of it
— 21 of 25 samples across all 5 python_interop tasks never recover, even with
three full rounds of compiler feedback. That's not "harder for Opus," that's
close to a hard ceiling for one model on one category, while the exact same
mechanism works for the other. If you were choosing a model for a coding
assistant scoped to a Python-interop-heavy Mojo codebase, this one category
would matter more than the headline number.

## Both models sabotage themselves the same way

The most interesting *failure mode*, though, wasn't a knowledge gap — it was
the models inventing work nobody asked for. Two tasks (`own_07_return_owned`,
`trait_05_comparable_sort`) don't require a hand-written `__copyinit__` or
`__moveinit__` at all — the reference solutions don't define either. Both
models wrote one anyway, got Mojo's argument-naming convention for these
dunders wrong, and then burned repair rounds on it instead of just deleting
the method:

```
# Sonnet 5, own_07_return_owned:
error: 'existing' argument must be passed as 'deinit'
    fn __moveinit__(out self, take: Labeled):

# Opus 4.8, same task, different run:
error: take argument of '__moveinit__' must be named 'take'
    fn __moveinit__(out self, deinit other: Labeled):

# Sonnet 5, trait_05_comparable_sort, a different sample:
error: source argument of '__copyinit__' must be named 'copy'
    fn __copyinit__(out self, existing: Self):
```

Three of Sonnet's five failed `trait_05` attempts hit this same family of
error, not a one-off. Notice the first two errors are nearly contradictory on
their face — one wants `deinit`, the other says the argument must be named
`take`. That's exactly the kind of compiler feedback a repair loop can't
resolve: specific enough to look actionable, but pointing at an argument-name
technicality instead of the actual fix (delete the method; you don't need
it). Both models cycled between similarly-wrong guesses instead of stepping
back. This is the real ceiling on "compiler-in-the-loop" as a strategy — it
fixes *legible* errors fast and gets stuck exactly where the error message is
a red herring.

## Why trust these numbers

The methodology decisions, briefly, because a benchmark is only as good as
its receipts:

- **Every task has a compiled reference solution.** Writing these surfaced
  real Mojo 0.26.2 quirks (no positional `List(a, b, c)` constructor, lists
  aren't implicitly copyable, `Stringable` is being replaced by `Writable`,
  custom `Comparable` structs need all six comparison dunders) — the same
  class of trap the benchmark is designed to catch models falling into.
- **5 independent samples per task, mean ± std reported**, not pass@1. Early
  single-shot runs showed category-level swings of several points between
  identical runs; that variance is now quantified instead of hidden.
- **Zero bench-harness errors** in either run — every one of the 500 sampled
  attempts (50 tasks × 5 samples × 2 models) is genuine model output scored
  against the real toolchain, not a retry artifact or a timeout.
- **Total cost: $3.47** for both full runs. Whatever else is true about
  frontier models and Mojo, this kind of evaluation is cheap enough to rerun
  every time a model or toolchain version changes.

## What this means

If you're deciding whether your team can use an AI coding assistant for a
just-released or niche language: don't just ask "can the model write X" — ask
"how much does verification-in-the-loop close the gap," because that gap is
enormous and it's the actual product. And don't assume your strongest general
model is the strongest *paired-with-a-compiler* model; those are measurably
different things, and the only way to know which one you have is to run the
loop and look.

The full harness, all 50 tasks, and both raw result files are in the repo —
fork it, point it at your own models or your own language, and get your own
numbers.
