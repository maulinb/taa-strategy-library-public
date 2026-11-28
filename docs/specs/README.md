# Strategy implementation specs (`docs/specs/`)

One file per strategy: `docs/specs/<strategy>.md`, where `<strategy>` is the
strategy file's base name (e.g. `docs/specs/strategy_gem.md` for
`strategy_gem.py`).

## What it is

A builder-grade implementation spec — detailed enough that another
quant/builder could implement the strategy from this file alone, without
reading the code. Rendered on the dashboard as the "Algorithm Strat"
section of the per-strategy detail page.

## Contents (per file)

- Universe: exact tickers / selection rules, point-in-time membership.
- Data inputs and point-in-time timing.
- Signal computation: exact formulas, lookbacks, thresholds.
- Portfolio construction: weighting, constraints, cash/buffer handling.
- Rebalance schedule and execution timing.
- Per-mode parameter tables: one entry per MODE_REGISTRY config.

## Rules

- Sectional: one file per strategy, loadable on demand. Never merge into a
  single blob.
- Written by the builder on creation; updated on EVERY new config and
  whenever logic/thresholds/universe/rebalance/data change (same trigger
  as the 7-section docstring maintenance note).
- A new strategy without its spec file is incomplete.
- Quality gate: each spec passes independent review — a reviewer who sees
  only the finished spec (+ code, for verification) must judge a competent
  quant could implement from the spec alone.
