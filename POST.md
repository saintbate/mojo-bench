# Do frontier models actually write correct Mojo?

Every language that ships after a model's training cutoff has the same
problem: the model has never seen it. Mojo — Modular's Python-superset
systems language, still pre-1.0 and changing fast — is about as clean a test
case for this as exists. So we built a benchmark to answer two questions with
actual numbers instead of vibes:

1. **How often does a frontier model write Mojo that just works, cold?**
2. **How much of that gap does a compiler-in-the-loop repair step close?**

And once the harness existed, a third question was too easy not to ask: does
this differ by vendor?

The setup: 50 hand-written tasks across 8 Mojo-specific failure modes (basic
control flow, the Python-instinct traps of `class` vs `struct`, ownership and
borrowing, traits and generics, error handling, SIMD, stdlib API drift, and
Python interop). Every task has a hand-verified reference solution that
actually compiles and runs against the real toolchain (Mojo 0.26.2.0) —
without that, "pass rate" is just a number you made up. A pass requires the
generated program to compile, run, exit 0, and match expected stdout exactly.
No partial credit.

We tested four frontier models: Anthropic's Claude Sonnet 5 and Opus 4.8
directly, plus OpenAI's GPT-5.6 (Terra-Pro tier) and Google's Gemini 3.1 Pro
Preview via OpenRouter — one account instead of three separate vendor
relationships. Each task ran multiple independent times per model (5 for the
Claude models, 2 for the other two — cost-driven, see the methodology note
below), and we report the mean pass rate ± one standard deviation, not "best
of N": the point is a number you can trust, with honest error bars on how
much a single run wobbles.

## The headline

| Model | Samples | Raw (cold) | With repair loop | Cost |
|---|---|---|---|---|
| **claude-sonnet-5** | 5 | 55% ± 2% | **92% ± 1%** | $1.40 |
| **claude-opus-4-8** | 5 | 60% ± 1% | 89% ± 3% | $2.07 |
| **gpt-5.6-terra-pro** | 2 | 40% ± 6% | 82% ± 6% | $7.24 |
| **gemini-3.1-pro-preview** | 2 | 37% ± 1% | 84% ± 2% | $4.17 |

(Cost = the fair, fresh-equivalent price of each dataset. We actually paid
less out-of-pocket for Terra-Pro's — see the methodology note on salvaging a
credit-exhausted run — but $7.24 is what it would cost anyone rerunning this
from scratch, which is the number that's comparable across models.)

Three things jump out.

**First, the size of the gap, for every model.** Nobody writes correct Mojo
cold more than 60% of the time. Feed the compiler's own error message back —
up to three rounds, no human in the loop — and every model climbs to
80-90%+. The repair loop isn't a nice-to-have; it's most of the value, for
every vendor we tested. If you're building a coding tool for any post-cutoff
or fast-moving language, "does it compile" as a verification signal is worth
almost as much as the model itself.

**Second: Claude models come out ahead here, and Sonnet's lead is the clean
part.** Sonnet's 92% doesn't overlap with either non-Claude model even at
their wider (K=2) error bars — 82±6% tops out at 88%, still below Sonnet's
91% floor. Opus's lead is directionally the same but closer: 89±3% and
82-84%'s upper bounds brush against each other, so that specific pairwise gap
is suggestive rather than airtight. Read it as: **both Claude models point
the same direction against both non-Claude models, across two different
sampling depths** — a reasonably strong signal, with Sonnet's margin being
the one you can state without hedging.

**Third, and less expected within the Claude family: the stronger raw model
doesn't win after repair.** Opus writes better Mojo cold than Sonnet (60% vs
55%) — a real, if modest, capability edge. But Sonnet pulls ahead after
repair (92% vs 89%). Being better at a language you've barely seen doesn't
automatically make you better at *fixing your own mistakes when told exactly
what's wrong*. A benchmark that only measured pass@1 would have reported the
opposite ranking.

## What the failures actually look like

Two findings are worth more than the topline numbers, because they're
concrete and reproducible rather than just percentages.

**Gemini's mistakes carry a visible timestamp.** Its most common raw failure
was writing `fn __init__(inout self, ...)` — `inout` is Mojo's *old*
parameter-passing keyword, replaced by `mut` in the current toolchain. That's
the whole thesis in one line of code: the model learned Mojo from a snapshot
that's already stale, and it doesn't know that. One task
(`pydiv_01_struct_not_class` — about as basic as this benchmark gets) never
recovered from this across the repair loop.

**Terra-Pro has a specific, sharp weak spot: SIMD.** 0% raw, and only 33%
after repair, on `simd_performance` — every other model we tested scored
100% raw on this category. One category, one model, both a floor and a
ceiling — this isn't "harder for GPT," it's close to a wall for this model
specifically, while the exact same tasks are trivial for everyone else.

**Cost efficiency diverges even more sharply than accuracy.** Normalized to
cost-per-sample, Terra-Pro runs **~9-13x** more expensive than the Claude
models and Gemini **~5-7x** more expensive — despite comparable-or-worse
pass rates. That's almost certainly heavier default reasoning traces burning
tokens per call, since Anthropic's models let us explicitly disable extended
thinking and the other two vendors don't expose an equivalent knob (more on
this below). A model that's both less accurate and an order of magnitude
more expensive per passing task is a real, quantifiable finding, not a vibe —
and it's the reason this section of the benchmark cost real money to run
(see the sampling-depth note below).

And a pattern that shows up in *every* model we tested, worth naming
separately: on two tasks that don't require a hand-written `__copyinit__` or
`__moveinit__` at all, every model we tried wrote one anyway, got Mojo's
argument-naming convention for these dunders wrong, and burned repair rounds
on it instead of just deleting the method:

```
error: 'existing' argument must be passed as 'deinit'
    fn __moveinit__(out self, take: Labeled):

error: take argument of '__moveinit__' must be named 'take'
    fn __moveinit__(out self, deinit other: Labeled):
```

Notice these two errors are nearly contradictory on their face. That's
exactly the kind of compiler feedback a repair loop can't resolve — specific
enough to look actionable, pointing at an argument-name technicality instead
of the actual fix. This is the real ceiling on "compiler-in-the-loop" as a
strategy: it fixes *legible* errors fast and gets stuck exactly where the
error message is a red herring, regardless of vendor.

## Why trust these numbers (and where we cut corners)

- **Every task has a compiled reference solution.** Writing these surfaced
  real Mojo 0.26.2 quirks — no positional `List(a, b, c)` constructor, lists
  aren't implicitly copyable, custom `Comparable` structs need all six
  comparison dunders — the same class of trap this benchmark is designed to
  catch models falling into.
- **Sampling depth isn't uniform, and that's disclosed, not hidden.** Claude
  models ran at 5 samples/task; GPT and Gemini ran at 2, purely because of
  cost discovered mid-project (see below). Fewer samples means wider, less
  trustworthy error bars — which is why the Opus-vs-others gap is stated as
  suggestive above rather than definitive, while Sonnet's cleaner gap is
  stated plainly.
- **No unified "reasoning effort" control across vendors.** Anthropic lets
  us explicitly disable extended thinking; OpenRouter's OpenAI-compatible
  endpoint doesn't expose an equivalent single knob that works identically
  across every hosted provider. Every non-Claude model here ran its own
  default reasoning setting. That's a real methodological gap, not a solved
  problem — and it's plausibly *why* Terra-Pro and Gemini cost so much more
  per call.
- **Real dollars were the actual constraint on sampling depth**, and it's
  worth being honest about why. A first cross-vendor attempt at full K=5
  blew through its budget mid-run — a "flagship" reasoning-tier model
  variant turned out to cost roughly **12x** what a similarly-priced Claude
  model did per sample, and a second model ran out of credits entirely
  before it even started. We rebuilt the harness to salvage already-paid-for
  samples from interrupted runs rather than eat that cost twice, then reran
  both models at a reduced, budget-sane K=2. The numbers above are clean — zero
  harness/credit-exhaustion errors in the final data — but the sampling
  depth is smaller than we'd have liked, and that's why.

## What this means

If you're deciding whether your team can use an AI coding assistant for a
just-released or niche language: don't just ask "can the model write X" —
ask "how much does verification-in-the-loop close the gap," because that gap
is enormous for every vendor, and it's the actual product. Don't assume your
strongest general model is the strongest *paired-with-a-compiler* model —
those are measurably different things even within one vendor's own lineup.
And on this specific task — a genuinely novel systems language, evaluated
against its real toolchain, not a leaderboard — Claude models had a real,
mostly-clean edge over the other flagships we tested, at a fraction of the
cost.

The full harness, all 50 tasks, and every raw result file are in the repo —
fork it, point it at your own models or your own language, and get your own
numbers.
