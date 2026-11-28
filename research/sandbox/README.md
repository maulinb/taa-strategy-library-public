# Research Sandbox

Staging area for new strategy candidates discovered by the daily research sweep.
New ideas get built and tested here FIRST, before promotion to the main library.

## Workflow

1. **Discovery** (daily research sweep): finds a new candidate strategy
2. **Build** (sandbox): implement as `sandbox_strategy_<name>.py` in this directory,
   following the repo's strategy file standards (MODE_REGISTRY + Algo subclass,
   month-end signals, full 7-section docstring)
3. **Test** (sandbox): import it, run a smoke backtest, validate against source
   numbers where published. Must pass before promotion.
4. **Promote** (main library): once validated, move to repo root as
   `strategy_<name>.py`, add paper-map row, add literature PDF to
   `docs/literature/`. Promotion happens on review — not automatically.

## Why a sandbox?

- The main library (`strategy_*.py` in repo root) is picked up by the runner,
  CI, and the dashboard. Half-built candidates don't belong there.
- The sandbox lets new ideas accumulate and be tested without polluting
  the production library or triggering full-library runs.
- Promotion is a deliberate step with human review (Maulin).

## Directory contents

- `sandbox_strategy_*.py` — candidate strategies under evaluation
- `PROMOTED.md` — log of what was promoted to the main library and when
- `REJECTED.md` — log of candidates tested and rejected, with reasons
  (negative results are valuable — don't re-test the same dead ends)

## Rules

- Nothing in this directory is imported by `run_all_strategies.py`, CI, or
  the dashboard. It's invisible to production until promoted.
- File naming: prefix with `sandbox_` to make the staging status obvious.
- Each candidate must have the full 7-section docstring before promotion.
- When promoting: rename (drop `sandbox_` prefix), verify the runner
  discovers it, run the import gate, then commit.
