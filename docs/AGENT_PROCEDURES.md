# Agent Procedures: Working on the TAA Strategy Library

**READ THIS ENTIRE DOCUMENT BEFORE TOUCHING ANY CODE.**

This document is for AI agents (and humans) who maintain, test, or extend this repository.
It captures the hard-won procedural knowledge from 165+ audit iterations and hundreds of
bug fixes. Every rule here exists because someone broke something. Follow it exactly.

If you are unsure about ANYTHING in this document, ask Maulin. Do not guess.

---

## Table of Contents

1. [Repository Layout](#1-repository-layout)
2. [The Non-Negotiable Conventions](#2-the-non-negotiable-conventions)
3. [Strategy File Standard](#3-strategy-file-standard)
4. [Building a New Strategy](#4-building-a-new-strategy)
5. [Bug Fix Workflow](#5-bug-fix-workflow)
6. [Testing](#6-testing)
7. [Git Conventions](#7-git-conventions)
   - 7.6 Pre-Push Checks
   - 7.7 Month-End Conversions and Equivalence Checks
   - 7.8 Parallel Runs, Memory, and Self-Loading Strategies
   - 7.9 Study-Fix Documentation and Paths
8. [Data Source Rules](#8-data-source-rules)
   - 8.5 Builder Fallbacks (Yahoo → FMP / FRED)
   - 8.6 No Silent Optimizer or Model Fallbacks
   - 8.9 Data Freshness Preflight, --refresh-data, Snapshot Rebuild
   - 8.10 Ticker Discovery and DATA_SOURCES
9. [Tax Calculations](#9-tax-calculations)
10. [Building the Dashboard](#10-building-the-dashboard)
11. [Getting Work and Getting Approval](#11-getting-work-and-getting-approval)
12. [Credentials and Data Access](#12-credentials-and-data-access)
13. [Glossary](#13-glossary)
14. [Quick Reference: File Checklist](#14-quick-reference-file-checklist)

---

## 1. Repository Layout

Understanding where things live is the first step. Here is the complete layout:

```
strategy_*.py              # One file per strategy. THIS IS THE CORE OF THE LIBRARY.
                           # 492 files at root (Oct 16, 2026 — quarantined strategies
                           # live in research/sandbox/; see README for the current
                           # count). Each one is a self-contained backtestable
                           # trading strategy.

lazy_portfolios.py         # 158 static allocation portfolios (the source of truth for lazy).
                           # This was renamed from portfolios.py. Git tracks the rename.
                           # DO NOT create a new portfolios.py — the rename is intentional.

strategy_lazy.py           # The lazy portfolios on the registry path.
                           # Built programmatically from lazy_portfolios.py.
                           # DO NOT hand-edit the 158 portfolio definitions here.
                           # Edit lazy_portfolios.py instead.

algo.py                    # The base Algo class. ALL strategies must subclass this.
                           # Contains: run(), run_daily_direct(), get_tax_stats(),
                           # get_tax_implications(), and the execution framework.
                           # DO NOT modify algo.py without Maulin's explicit approval.
                           # Changes here affect every strategy in the library.

result.py                  # AlgoResult — the standard return type for all strategies.
                           # Contains B (weights), X (fill-aware returns), equity,
                           # and all computed statistics.
                           # DO NOT modify result.py without Maulin's explicit approval.

run_all_strategies.py      # THE RUNNER. Discovers all strategies via registry,
                           # builds all caches, executes every mode, writes results.
                           # This file should contain ZERO strategy-specific logic.
                           # If you find a bespoke runner block for a specific strategy,
                           # that strategy needs to be promoted to the registry path.
                           # See Section 5 for the promotion pattern.
                           # --strategy NAME: run one strategy, building only its caches.
                           #   python3 run_all_strategies.py --strategy strategy_gem4

data/                      # All data files and builders.
  ensure_cache.py          # THE CACHE REGISTRY. Maps cache filename -> builder script.
                           # Every regenerable cache MUST be registered here.
                           # A strategy calls ensure_cache("x.csv") at import.
                           # If the file is missing/empty, the builder runs once.
  pull_*.py                # Builder scripts. Each one generates a specific cache.
  paper_algorithm_map.csv  # THE PAPER MAP. 1000+ rows mapping strategies to papers.
                           # This is the single machine-readable source of truth.
                           # Edit SURGICALLY. NEVER round-trip through the csv module
                           # (it silently drops rows — we lost 30 rows this way once).
  *.csv, *.parquet         # Cached data files. Most are gitignored (regenerable).
                           # Some are committed with .gitignore exceptions (e.g., erp_inputs.csv).

tests/                     # Automated tests. See Section 6.
  test_smoke.py            # Every strategy must import and construct.
  test_docs.py             # Every strategy must have the 7-section docstring.
  test_registry.py          # Every cache must be in the ensure_cache registry.
  test_import_gate.py      # Full requirements.txt must install cleanly.

docs/                      # Documentation.
  PAPER_ALGORITHM_MAP.md   # Auto-generated from paper_algorithm_map.csv. DO NOT hand-edit.
                           # Regenerate via: python data/generate_paper_map_md.py
  literature/              # Paper PDFs. Every strategy should have its source here.
  AGENT_PROCEDURES.md      # THIS FILE. The procedural guide for agents.
  archive/                 # Point-in-time reports (dated run reports, morning summaries,
                           # handoffs). Standing docs stay in docs/; anything with a date
                           # in it goes to archive/.
  problem_reports.db       # RETIRED 2026-10-16. Was the ticket DB; now history only. Use GitHub Issues.
  problem_report.py        # RETIRED 2026-10-16. Was the ticket CLI; now history only. Use `gh issue`.
  LITERATURE.md            # Literature review tracking.
  PAPER_BACKLOG.md         # Papers queued for implementation.

research/                  # Research area. NOT part of the library.
  sandbox/                 # STAGING AREA for new strategies. Invisible to runner/CI/dashboard.
    sandbox_strategy_*.py  # New candidates live here until promoted.
    PROMOTED.md            # Log of what was promoted to the library.
    REJECTED.md            # Log of what was rejected and why.
    QUARANTINE.md          # Strategies pulled from the library pending fixes.
  hunts/                   # Dated research notes (paper hunts, audits). See README.md.

tools/                     # Operator CLIs (check_tickers, count_modes, ci_local.sh, ...).
                           # See tools/README.md. Run by humans/agents, never by the runner.
```

### What Goes Where (Common Mistakes)

- **New strategy code** → `research/sandbox/` FIRST, then repo root after approval. NEVER directly to repo root.
- **New data builder** → `data/pull_<name>.py` + register in `data/ensure_cache.py`. NEVER a standalone script that the runner doesn't know about.
- **Paper documentation** → `data/paper_algorithm_map.csv` (machine-readable) + docstring (human-readable). NEVER just one or the other.
- **Temporary files** → `/tmp/` or your own scratch directory. NEVER commit `.bak` files, `*_test.py` experiments, or personal notes to the repo.
- **Research outputs** → `research/`. These are gitignored by default. NEVER commit large CSVs or parquet files to git.

---

## 2. The Non-Negotiable Conventions

These are the rules that, when violated, produce silently wrong backtests. Every audit
iteration checks for these. They are called "non-negotiable" because there are no
exceptions. If you think you found an exception, you are wrong — ask Maulin.

### 2.1 Convention A (Execution Timing)

**This is the most important convention in the entire repository. Understand it fully.**

The execution model works like this:

1. At the close of trading day T, the strategy computes its desired portfolio weights. These are called the "signal" or "decision" weights.
2. The strategy returns these weights as `B`, indexed by decision date T.
3. The runner applies `B.shift(1)` — this means the weights decided at close of day T take effect on day T+1.
4. On day T+1, the portfolio earns the returns of the positions decided on day T.

**What this means for your code:**
- Your `run_daily_direct()` must return B indexed by **decision date** (the day you made the decision).
- **DO NOT** apply `.shift(1)` to B inside your strategy. The runner does this.
- **DO NOT** try to be "helpful" by pre-shifting. You will cause double execution lag.

**Bug class #135 — Double Execution Lag (THE MOST COMMON BUG):**

```python
# WRONG — DO NOT DO THIS:
B = monthly_weights.reindex(daily_index).ffill().shift(1)  # Inner shift
# The runner then does B.shift(1) again → positions take effect at T+2, not T+1.
# Every rebalance is one day late. Over years, this changes results significantly.

# CORRECT:
B = monthly_weights.reindex(daily_index).ffill()  # Decision-date aligned
# The runner applies the single shift(1) → positions take effect at T+1. Correct.
```

**How to check:** Look at your `run_daily_direct()`. Find where B is constructed. If you see `.shift(1)` applied to the B that gets returned in the AlgoResult, that is bug #135. Remove it.

**Exception:** If your strategy's `main()` function (the standalone validation script at the bottom of the file) applies `.shift(1)` for its own accounting, that is FINE — as long as it doesn't affect the B returned by `run_daily_direct()`. The `main()` is for your own testing. The runner only calls `run_daily_direct()`.

### 2.2 Last-Trading-Day Month-Ends

**Monthly signals must use the last TRADING day of the month, not the calendar month-end.**

Why this matters: Calendar month-ends fall on weekends approximately 30% of the time. If your signal date is "2024-01-31" (a Wednesday), that's fine. But if it's "2016-01-31" (a Sunday), there is no trading on that day. Your signal either:
- Gets applied on the next trading day (Monday), which is one day late, OR
- Causes a lookahead issue if you're not careful about alignment.

**WRONG patterns (all of these have caused real bugs):**

```python
# WRONG #1: Calendar month-end resampling
monthly = prices.resample("ME").last()
# "ME" gives calendar month-end. 30% of these are weekends.

# WRONG #2: Using a helper that returns calendar month-ends
months = sp.monthly_index()  # If this returns calendar month-ends, it's wrong
B_m = B.reindex(months)

# WRONG #3: Assuming month-end labels align with trading days
signal_dates = pd.date_range(start, end, freq="ME")
# These are calendar dates, not trading dates.
```

**CORRECT pattern:**

```python
# PREFERRED: shared helper (same values as resample("ME").last/prod/...,
# but labels moved to the last trading day present in the index)
from trading_calendar import month_end

monthly = month_end(prices, "last")  # or "prod", "sum", "max", "mean"
monthly_index = month_end(prices, "last").index

# ALSO CORRECT: Last trading day of each month (inline)
monthly_index = prices.groupby(prices.index.to_period("M")).tail(1).index
# This gives the last available trading day in each month.

# ALSO CORRECT: Alternative using resample on the actual index
last_trading_days = prices.resample("ME").apply(lambda x: x.index.max())
# x.index.max() gives the last actual trading day, not the calendar date.
```

**Never** use bare `prices.resample("ME").last()` (or `"M"`) for **signal** labels — that is calendar month-end. See §7.7 for the conversion + equivalence-check procedure used in the Oct 15 study fixes.

**Bug classes #98, #182, #196, #200** are all variants of the calendar month-end problem. When auditing a file, always check how month-ends are computed.

### 2.3 No Lookahead

**Your signals must only use data available at the decision time. This is the cardinal rule of backtesting.**

Common lookahead violations:

```python
# WRONG: Using future data
signal = prices.shift(-1) > prices  # shift(-1) looks into the future. NEVER do this.

# WRONG: Training labels that extend into the prediction period
# If you train a model on data through December, you cannot use it for January signals
# unless the model was trained only on data available before January.

# WRONG: Using revised economic data as if it were available in real-time
# FRED data gets revised. The first release is what was available. Revisions are lookahead.
# (This is documented as a known limitation for some strategies — see the SOURCE section.)

# WRONG: Survivorship bias in universe construction
# If you build a stock universe from today's S&P 500 constituents and backtest to 2000,
# you're only testing on survivors. Use point-in-time (PIT) membership.
```

**How to check:** For every data input to your signal computation, ask: "Was this data available at the close of day T?" If the answer is no or uncertain, you have a lookahead problem.

### 2.4 No Zero-Filling

**Never emit portfolio weights for periods where you don't have sufficient data to make a decision.**

```python
# WRONG: Zero-filling through the warmup period
B = pd.DataFrame(0.0, index=prices.index, columns=tickers)
# Then filling in values where you have enough data.
# The zeros imply "hold cash" but you didn't actually decide that — you had no data.

# CORRECT: Only emit weights where you have sufficient data
B = pd.DataFrame(index=prices.index, columns=tickers)
# Leave as NaN where insufficient data. The framework handles NaN correctly.
# Or start B from the first date where your lookback is satisfied.
```

**Why this matters:** Zero-filling creates a false "cash position" during the warmup. This understates the strategy's actual risk and overstates its Sharpe ratio. The strategy must explicitly abstain (NaN) until its minimum lookback is satisfied.

### 2.5 Ticker Roles Are Per-Algorithm

**There is no global definition of "cash" or any other ticker role.**

Each strategy defines its own ticker roles in its MODE_REGISTRY:

```python
# CORRECT: Each strategy defines its own roles
MODE_REGISTRY = {
    "gem_standard": {
        "tickers": {
            "us_equity": "SPY",
            "intl_equity": "EFA",
            "bonds": "AGG",
            "cash": "SHY",  # GEM uses SHY as cash
        },
    },
    "haa_simple": {
        "tickers": {
            "equity": "SPY",
            "bonds": "TIP",
            "cash": "BIL",  # HAA uses BIL as cash — DIFFERENT from GEM
        },
    },
}
```

**DO NOT** create a global `CASH = "BIL"` constant. This was proposed and explicitly rejected because it would mislabel most of the library. What counts as "cash" depends on the strategy's design.

**DO NOT** hardcode ticker symbols in your Algo logic. Always read from the config:
```python
# WRONG:
if defensive:
    B["BIL"] = 1.0  # Hardcoded ticker

# CORRECT:
cash_ticker = self.config["tickers"]["cash"]
if defensive:
    B[cash_ticker] = 1.0  # Read from config
```

### 2.6 Config Dict Copying

**ALWAYS use `.copy()` when reading from MODE_REGISTRY in `from_registry`.**

```python
# WRONG — DO NOT DO THIS:
@classmethod
def from_registry(cls, mode: str, **kwargs):
    cfg = MODE_REGISTRY[mode]  # This is a REFERENCE, not a copy!
    cfg["params"]["lookback"] = kwargs.get("lookback", cfg["params"]["lookback"])
    # You just modified the global MODE_REGISTRY. Every subsequent construction
    # of this mode will see your modified values. This is bug #193.


# CORRECT:
@classmethod
def from_registry(cls, mode: str, **kwargs):
    cfg = MODE_REGISTRY[mode].copy()  # COPY the dict
    cfg["params"] = cfg["params"].copy()  # COPY nested dicts too!
    # Now modifications are local to this instance.
```

**Bug classes #193 and #194** are both caused by mutating the shared registry dict. Always copy. Copy nested dicts too.

### 2.7 Canonical Performance Statistics (Proposal #34, Nov 14, 2026)

One definition of CAGR, Sharpe, and max drawdown library-wide, so numbers are comparable
across the runner, the site data, and standalone validation. **The runner's definitions are
canonical** — the dashboard, paper map, and all docstring "ours" figures are runner figures.

- **CAGR:** geometric, `(E_last / E_first) ** (1 / Y) - 1`, `Y` = calendar days between the
  first and last equity observation / 365.25. Not bar-count years (`n/252`, `n/12`), not
  arithmetic mean × 252.
- **Vol:** std (ddof=1) of simple returns at native frequency, √252 daily / √12 monthly, with
  day-split detection (meta-strategies that split a monthly return geometrically across days
  are annualised monthly; daily annualisation would understate vol ~4.6×).
- **Sharpe:** `CAGR / Vol`, risk-free rate 0%. Not mean/std annualised (differs by ~Vol/2).
- **MaxDD:** `min(E / running_max(E) - 1)` on the native-frequency equity series
  (month-end-sampled MaxDD understates intra-month troughs).

**Where it lives:** `taa_common/metrics.py::perf_stats(equity)` is the single implementation.
`utils_plotting.compute_stats` / `compute_stats2` / `annualized_vol_and_sharpe` are thin
delegates to it; `data/rebuild_site_data.py::curve_stats` calls it on the daily equity series,
so detail/master numbers equal the runner's for the same mode. **New stats code MUST call
`perf_stats` — do not write another local CAGR/Sharpe/MaxDD.** Tests:
`tests/test_canonical_stats.py` (hand-computed series, day-split detection, edge cases,
Nov 11 2026 run reproduction). Full definitions: `docs/STATS_VARIANTS.md`.

**Deliberate exceptions (labelled PAPER-CONVENTION in the function's docstring, never
silently):** helpers that replicate a paper's reported figures with a different convention
(excess-over-cash/T-bill Sharpe, bar-count CAGR, event-day annualisation) — e.g.
`strategy_asymstickynco._stats`, `strategy_prometheustrend._stats`,
`strategy_qlambda._paper_style_stats`, `strategy_holygraildm._stats`,
`strategy_eomtreas._monthly_stats`, `strategy_prerefund._event_stats`,
`taa_common/metrics.qp_sharpe`. A paper-convention helper must never be quoted as the
strategy's headline figure; the runner (canonical) figure is the headline.

---

## 3. Strategy File Standard

Every `strategy_*.py` file MUST follow this standard. No exceptions. The CI checks for compliance.

### 3.1 File Structure

**This is a TARGET SHAPE for new files.** Real files vary — see the notes after the template.
For a complete working example, read `strategy_2ytrend.py`.

```python
"""
[Seven-section docstring goes here — see 3.2]

MAINTENANCE NOTE FOR AI AGENTS: [identical contract wording — see 3.2 section 7]
"""

import pandas as pd
import numpy as np
from algo import Algo
from result import AlgoResult
from data.ensure_cache import ensure_cache

# Ensure required data is available
ensure_cache("my_required_data.csv")

# =============================================================================
# MODE REGISTRY
# =============================================================================
# NOTE: Registry variable names vary. Only ~283/492 files use "MODE_REGISTRY"
# (Oct 16, 2026). Others use prefixed names like "TWOYTREND_MODE_REGISTRY",
# "DGA_MODE_REGISTRY", etc. Use a prefixed name for new strategies to avoid
# collisions. When the doc says MODE_REGISTRY, it means your file's registry
# whatever it is named.

MYSTRATEGY_MODE_REGISTRY = {
    "my_mode": {
        "tickers": {
            "role1": "TICKER1",
            "role2": "TICKER2",
        },
        "params": {
            "lookback": 252,
            "threshold": 0.05,
        },
        "description": "Human-readable description of this mode.",
    },
    # Add more modes here...
}

# =============================================================================
# DECLARED MODES (#31, Nov 14 2026)
# =============================================================================
# Every strategy file ALSO declares its modes explicitly, right after its
# registry (or right before the class, for standalone files with no registry):
#
#     MODES = {"MyStrategy": ["my_mode", "my_mode_b"]}
#
# The runner plans EXACTLY the declared modes — it no longer infers them
# from the registry (name-matching + probing from_registry). If MODES is
# missing, the runner falls back to registry inference WITH a warning; if
# MODES disagrees with the registry, it warns of drift and the declaration
# still wins. Keep MODES in sync whenever you add/rename/remove a mode.
# Standalone classes (no from_registry) declare one mode named after the
# class: MODES = {"MyClass": ["MyClass"]}. Use --mode NAME to run only
# matching modes, and --plan-only to print the plan without running.
# Verify with tools/count_modes.py: its total must equal the runner's
# "Planned runs" figure (a shortfall = silent drops).

# =============================================================================
# STRATEGY CLASS
# =============================================================================


class MyStrategy(Algo):
    """
    Brief class description.
    """

    @classmethod
    def from_registry(cls, mode: str, **kwargs) -> "MyStrategy":
        """Construct from registry."""
        # NOTE: from_registry patterns vary. Some use @classmethod, some @staticmethod.
        # Some take config dicts, others take explicit kwargs. Match the pattern
        # used by similar strategies, or use this simple version for new files.
        if mode not in MYSTRATEGY_MODE_REGISTRY:
            raise ValueError(f"Unknown mode: {mode}")
        cfg = MYSTRATEGY_MODE_REGISTRY[mode].copy()
        cfg["params"] = cfg["params"].copy()
        for k, v in kwargs.items():
            if k in cfg["params"]:
                cfg["params"][k] = v
        return cls(config=cfg)

    def __init__(self, config: dict):
        super().__init__()
        self.config = config
        self.tickers = config["tickers"]
        self.params = config["params"]

    def run_daily_direct(self, prices_daily, initial_wealth=1.0) -> AlgoResult:
        """
        Run the strategy on daily price data.

        Returns AlgoResult with decision-date-aligned B (Convention A).

        NOTE: The signature is (self, prices_daily, initial_wealth=1.0).
        AlgoResult takes (X, B, initial_wealth) where X = price relatives (P_t/P_{t-1}).
        """
        # Your strategy logic here
        # ...
        # B must be decision-date aligned (no inner shift!)
        # B must only have values where sufficient data exists (no zero-fill!)
        #
        # Compute price relatives:
        X = prices_daily / prices_daily.shift(1)
        #
        return AlgoResult(X, B, initial_wealth=initial_wealth)


# =============================================================================
# STANDALONE VALIDATION
# =============================================================================


def main():
    """Standalone validation script. Not used by the runner."""
    # Your validation code here
    # This is for YOUR testing. The runner never calls this.


if __name__ == "__main__":
    main()
```

**Template vs reality — important differences:**
- `AlgoResult.__init__(self, X, B, initial_wealth=1.0)` — X is price relatives, NOT prices. There is no `prices=` argument. Calling `AlgoResult(B=B, prices=prices)` raises `TypeError`.
- `run_daily_direct(self, prices_daily, initial_wealth=1.0)` — the parameter is named `prices_daily`, not `prices`.
- Registry names are prefixed per-strategy (e.g., `DGA_MODE_REGISTRY`), not all `MODE_REGISTRY`.
- `from_registry` patterns vary: some are `@classmethod`, some `@staticmethod`, some take config dicts, others explicit kwargs. Check a similar strategy for the pattern to follow.

### 3.2 Seven-Section Docstring (ALL SEVEN REQUIRED)

Every strategy file MUST have all seven sections in its module docstring. The CI checks for these. If any section is missing, the file fails CI.

**Section 1: SOURCE**
```
SOURCE: [Paper title] by [Author(s)], [Year]. [URL or journal].
Replication status: [verified / labeled reconstruction / original research / community spec].
What was implemented: [Brief description of the algorithm as implemented].
Deviations: [Any deviations from the paper, and why].
Validation: [Our result] vs [source claim]. E.g., "Our 7.48%/0.61/−29.69% vs paper's 7.54%/0.63/−30.07%."
```

**Section 2: ALGORITHM INTUITION**
```
ALGORITHM INTUITION: [Core idea in plain language. What bet is this strategy making?
What market inefficiency or risk premium is it trying to capture? Write this so that
a smart person with no finance background could understand the basic idea.]
```

**Section 3: WHEN IT WORKS / WHEN IT DOESN'T**
```
WHEN IT WORKS: [Market regimes where this strategy performs well, with historical examples.]
WHEN IT DOESN'T: [Market regimes where this strategy struggles, with historical examples.]
```

**Section 4: PAPER-UNIQUE ITEMS**
```
PAPER-UNIQUE ITEMS:
- Lookback: [Paper uses X, we use Y] (or "matches paper")
- Threshold: [Paper uses X, we use Y]
- Universe: [Paper uses X, we use Y]
- Rebalance: [Paper uses X, we use Y]
- [Any other distinguishing parameters]
```

**Section 5: DRAWDOWN ANATOMY**
```
DRAWDOWN ANATOMY:
1. [Dates]: [Depth]. Cause: [flash crash / grinding bear / whipsaw / V-recovery / etc.].
   Mechanism: [Why the strategy's logic produced this loss]. Recovery: [How long to recover].
   Lesson: [What this teaches about the strategy].
2. [Second worst episode...]
3. [Third worst episode...]
Mark each as [observed] (from our backtest) or [inferred] (from paper description).
```

**Section 6: WHERE TO FIND RESULTS**
```
WHERE TO FIND RESULTS:
- Paper map: strategy/mode name as listed in data/paper_algorithm_map.csv
  (key on the name, NOT the row number — row numbers shift on every add/delete)
- Full library run: [path to results CSV]
- Validation script: [path to standalone validation output]
- Plots: [path to plots/ directory]
```

**Section 7: MAINTENANCE NOTE FOR AI AGENTS**
```
MAINTENANCE NOTE FOR AI AGENTS: This file follows the TAA Strategy Library standard.
If you modify the strategy logic, thresholds, universe, rebalancing rules, or data sources,
you MUST update the SOURCE, PAPER-UNIQUE ITEMS, and WHERE TO FIND RESULTS sections above.
Stale documentation is worse than no documentation. When in doubt, mark a section as
"needs review" rather than leaving it incorrect. See docs/AGENT_PROCEDURES.md for the
full procedural guide.
```
This wording must be IDENTICAL in every file. Do not paraphrase it.

### 3.3 Read the Literature

Every strategy is tied to a source paper, article, or specification. The paper lives in
`docs/literature/`. When you work on a strategy file:

**Step 1: Read the actual paper first.**
Don't work from the docstring summary alone. The paper is the ground truth for what the
algorithm should do. The docstring is someone's interpretation — it might be wrong or
outdated. The paper is the authority.

**Step 2: Check our implementation against the paper.**
Go through the paper's methodology section line by line. For each rule, threshold,
lookback, universe definition, and rebalancing frequency, check: does our code do what
the paper says? Document any deviations in the SOURCE section with a clear explanation
of why we deviated.

**Step 3: Update the documentation when you change the code.**
If a fix changes behavior (e.g., correcting a threshold from 0.05 to 0.5, or fixing a
lookback from 12 months to 252 trading days), you MUST update:
- The SOURCE section (what changed and why)
- The PAPER-UNIQUE ITEMS section (if the change affects a paper-specified parameter)
- The WHERE TO FIND RESULTS section (if validation numbers changed)

The docstring must always describe what the code ACTUALLY does, not what it used to do
or what the paper says it should do.

**Step 4: Update the paper map.**
`data/paper_algorithm_map.csv` is the machine-readable source of truth. It has 1000+ rows.
When you add a strategy or change validation numbers:
1. Find the correct row(s) for your strategy.
2. Edit SURGICALLY — open the file, find the specific lines, edit only those lines.
3. NEVER round-trip through Python's csv module (it silently drops rows — we lost 30 rows this way once and didn't notice for days).
4. Regenerate the markdown: `python data/generate_paper_map_md.py`
5. Verify the row count didn't change unexpectedly.

**Step 5: Ensure the paper PDF exists.**
If `docs/literature/` doesn't have the paper PDF, note it in the SOURCE section and try
to obtain it. A strategy without a traceable source is a liability. If the source is a
website (not a paper), archive the URL and note the access date.

### 3.4 Comment Standards

Good comments prevent bugs. Bad comments cause them. Follow these rules:

**Rule 1: Explain WHY, not WHAT.**
The code shows what it does. Comments explain why it does it that way.
```python
# BAD:  # Calculate the 12-month momentum
# GOOD: # Paper §3.2: 12-month formation period, skipping the most recent month
#       # to avoid short-term reversal contamination (Jegadeesh 1990).
```

**Rule 2: Reference the paper for every non-obvious rule.**
When implementing a specific rule from the paper, cite the section:
```python
# Paper Table 2: Use 63-day (3-month) lookback for the fast signal.
# Paper §4.1: Threshold of 0.5% accounts for transaction costs.
```

**Rule 3: Mark every bug fix with its GitHub issue number.**
When you fix a bug, add a comment explaining what was wrong and referencing the issue:
```python
# #41: Removed inner .shift(1). Per Convention A, B must be decision-date aligned.
# The runner applies the single execution lag. Do not re-add the shift.
```

**Rule 4: Flag uncertainty explicitly.**
If you're unsure about a paper rule or implementation choice, mark it:
```python
# TODO: Paper is ambiguous on whether the lookback is 252 trading days or 12 calendar
# months. Using 252 trading days. Verify against [source] if results diverge.
```
Never guess silently. A TODO is honest. A silent guess is a future bug.

**Rule 5: Keep comments current.**
When you change logic, update the comments in the same commit. Stale comments are
actively harmful — they tell the next person (or agent) something that isn't true.
If you see a stale comment, fix it or delete it. Don't leave it.

**Rule 6: Comment the non-obvious data transformations.**
```python
# BAD:  (no comment)
B = B.reindex(full_index).ffill()

# GOOD:
# Forward-fill monthly decisions to daily frequency. Each day inherits the most
# recent month-end decision. NaN at the start (before first decision) is intentional —
# the strategy had insufficient data to decide.
B = B.reindex(full_index).ffill()
```

### 3.5 Data Handling

**Every strategy that needs data must use `ensure_cache()`.**

```python
from data.ensure_cache import ensure_cache

# At module level (top of file, after imports):
ensure_cache("my_data.csv")  # If missing/empty, the registered builder runs once.
```

**How ensure_cache works:**
1. It checks if `data/my_data.csv` exists and is non-empty.
2. If yes, it does nothing. Your strategy proceeds.
3. If no, it looks up `my_data.csv` in the registry in `data/ensure_cache.py`.
4. If found, it runs the builder script (e.g., `data/pull_my_data.py`).
5. If NOT found in the registry, it raises an error telling you exactly what's missing.

**Rules:**
- **Register every cache.** If your strategy needs `my_data.csv`, add an entry to `data/ensure_cache.py` mapping `"my_data.csv"` to the builder script.
- **Fail loudly.** If a cache has no builder and can't be auto-generated, `ensure_cache` will raise an error naming the manual step. This is CORRECT. Do not catch this error and continue with degraded data.
- **Never silently degrade.** If data is missing, the strategy must fail, not produce partial results. A crash is honest. Silent degradation is a lie.
- **Never commit cache files.** Most caches are gitignored because they're regenerable. If you see a `.csv` or `.parquet` file in `data/` that's gitignored, do not `git add` it. The builder will regenerate it.
- **Exception:** A few caches are committed with `.gitignore` exceptions (e.g., `erp_inputs.csv`). These are small, stable, and needed for fresh clones. If you're unsure, check `.gitignore`.

---

## 4. Building a New Strategy

### 4.1 The Sandbox (ALWAYS Start Here)

**Never build a new strategy directly in the repo root.** Always start in the sandbox.

**Step-by-step:**

1. **Create the file:** `research/sandbox/sandbox_strategy_<name>.py`
   - Use the `sandbox_` prefix. This keeps it invisible to the runner.
   - The runner, CI, and dashboard all ignore the `research/` directory.

2. **Follow the full strategy file standard** (Section 3).
   - Yes, even in the sandbox. The 7-section docstring, Convention A, everything.
   - The sandbox is not an excuse for sloppy code. It's a staging area, not a junk drawer.

3. **Write the implementation.**
   - Start from the paper. Read it fully.
   - Implement the algorithm as faithfully as possible.
   - Document deviations in the SOURCE section.

4. **Test locally.**
   ```bash
   cd taa-repo  # local clone name; the GitHub repo is taa-strategy-library
   python3 -c "from research.sandbox.sandbox_strategy_<name> import *; print('Import OK')"
   python3 research/sandbox/sandbox_strategy_<name>.py  # Run the main() validation
   ```
   - The import must succeed with no errors.
   - The `main()` validation must run to completion.
   - Record the validation numbers (CAGR, Sharpe, MaxDD).

5. **Validate against the source.**
   - Compare your numbers to the paper's published results.
   - If they match (within reasonable tolerance): strong candidate for promotion.
   - If they don't match: investigate why. Is it a data difference? A methodology difference? A bug?
   - Document the comparison in the SOURCE section.

6. **Check for duplicates.**
   - Search the existing library: does a strategy already implement this?
   - Check `data/paper_algorithm_map.csv` for the paper title or author.
   - If it's a duplicate, log it in `research/sandbox/REJECTED.md` and stop.
   - **Parameter variants are NOT new strategies.** If the only difference from an existing strategy is parameter values — cash ticker, lookbacks, top-N, thresholds, universe, hold period — add modes to the existing file's `MODE_REGISTRY`. Do not create a new file. (Precedent, Oct 2026: `strategy_stockmom3.py` was deleted and folded into `strategy_stockmom2.py` as `cash="VFISX"` modes — same engine, same answers, one file.)
   - **Cross-file engine imports are a smell.** If you find yourself writing `from strategy_x import SomeEngine` in a new file, stop: the variant almost certainly belongs in `strategy_x.py`'s registry as new modes, not in a new file.

7. **If it fails validation or is a duplicate:**
   - Log it in `research/sandbox/REJECTED.md` with the reason.
   - Include the validation numbers and why they didn't meet the bar.
   - Do NOT delete the sandbox file. Keep it as a record.

### 4.2 Promotion to the Library (Requires Maulin's Approval)

**Do NOT promote without Maulin's explicit approval.** The sandbox is for building and testing. Promotion is a separate decision.

**When Maulin approves promotion, follow these steps exactly:**

1. **Copy the file:**
   ```bash
   cp research/sandbox/sandbox_strategy_<name>.py strategy_<name>.py
   ```
   Remove the `sandbox_` prefix. The file now lives at the repo root.

2. **Verify compliance:**
   - [ ] 7-section docstring complete
   - [ ] Algorithm Strat spec written at `docs/specs/strategy_<name>.md`
         and independently reviewed (§4.4)
   - [ ] Convention A (no inner shift on B)
   - [ ] Last-trading-day month-ends
   - [ ] `from_registry` with `.copy()`
   - [ ] `ensure_cache()` for all required data
   - [ ] All modes construct via `from_registry`

3. **Test the promoted file** (use your file's actual registry name —
   most files use a prefixed name like `DGA_MODE_REGISTRY`, not bare `MODE_REGISTRY`):
   ```bash
   python3 -c "
   import strategy_<name> as m
   reg = m.DGA_MODE_REGISTRY  # whatever the file's registry is actually named
   cls = m.MyStrategy
   for mode in reg:
       s = cls.from_registry(mode)
       print(f'{mode}: OK')
   "
   ```

3a. **Write a CI test** (`tests/test_<name>.py`, modeled on
   `tests/test_volatilityedge.py`). It must:
   - [ ] Construct every mode via `from_registry()`
   - [ ] Assert `DATA_SOURCES` is declared (and `SELF_LOADING` if self-loading)
   - [ ] Run the headline mode end-to-end and sanity-check results
         (CAGR/Sharpe/MaxDD within sane bounds — not exact values, which
         drift as data updates)
   - [ ] Exit 0 on pass, non-zero with a clear message on failure
   - [ ] Run it: `python3 tests/test_<name>.py` must print ALL TESTS PASSED

3b. **Validate in the full runner** (not just standalone). Do this on a
   throwaway clone branch — never on main. The branch gets deleted after.
   Run the new strategy plus a small set of existing ones (not the full
   library) to catch interference as well as integration:
   ```bash
   git checkout -b test/<name>-runner-validation
   TAA_SKIP_TAX_STATS=1 python3 run_all_strategies.py \
       --strategy strategy_<name> --strategy strategy_gem4 \
       --strategy strategy_lazy --no-plots
   # verify, then:
   git checkout main && git branch -D test/<name>-runner-validation
   ```
   - [ ] Every mode shows `OK` (not `SKIP` or `FAIL`) — new and existing
   - [ ] `RUN COMPLETENESS` reports 0 unexpected omissions
   - [ ] Exit code 0
   This catches integration issues the standalone test misses:
   declare-then-use filtering, SELF_LOADING handling, checkpoint writes,
   discovery, and interference with other strategies. Kill it after the
   set completes — do not let it run the full library.

4. **Add to the paper map:**
   - Open `data/paper_algorithm_map.csv`
   - Add a row for each mode (or one row for the strategy, depending on convention)
   - Edit SURGICALLY. Do not use the csv module to read/write the entire file.
   - Verify the row count: `wc -l data/paper_algorithm_map.csv` (should increase by the number of rows you added)

5. **Regenerate the markdown:**
   ```bash
   python3 data/generate_paper_map_md.py
   ```
   - Verify `docs/PAPER_ALGORITHM_MAP.md` was updated.
   - Check that your strategy appears in the markdown.

6. **Add the paper PDF:**
   - If you have the paper PDF, copy it to `docs/literature/`.
   - Use a descriptive filename: `author_year_shorttitle.pdf`
   - If you don't have it, note this in the SOURCE section.

7. **Update the sandbox log:**
   - Add an entry to `research/sandbox/PROMOTED.md` with the date, strategy name, and validation numbers.
   - Do NOT delete the sandbox file. Keep it as a record.

8. **Commit and push** (following the git conventions in Section 7).

---

### 4.3 Golden Regression Review (When CI Reports GOLDEN MISMATCH)

Per-strategy CI tests compare headline-mode outputs against frozen golden
files in `tests/fixtures/expected/` (built from the regime-rich 2018–2022
fixture panel; see `tests/fixtures/README.md`). When a test prints
`GOLDEN MISMATCH — REVIEW REQUIRED`, a human-or-agent review is mandatory
before proceeding:

1. **Determine the cause.** Diff the strategy file against main. Was there
   a deliberate logic change (threshold fix, bug repair, universe update,
   rebalance rule change)? Or did an unrelated edit (shared helper, base
   class, data loader) shift the outputs unintentionally?
2. **If legitimate logic change:** regenerate the golden:
   ```bash
   python3 tools/generate_goldens.py --strategy strategy_<name>
   ```
   Document in the commit message: what changed, why, and the metric delta
   (old CAGR/Sharpe → new). The golden diff IS the result-change disclosure.
3. **If unintended regression:** fix the code. Do not touch the golden.
4. **Never silently update goldens to make tests pass.** A golden update
   without a documented logic change is falsifying the regression suite.

The fixture panel itself (`tests/fixtures/market_panel.parquet`) is frozen.
Do not rebuild it casually — rebuilding from newer `taa_prices.csv` changes
every golden and must be treated as a result-changing event across the library.

---

### 4.4 The Algorithm Strat Spec (Builder-Grade Implementation Spec)

Every strategy ships a builder-grade implementation spec: a section detailed
enough that another quant/builder could implement the strategy from the
website spec alone — no code reading required.

**Process (author → independent review):**

1. **Author** writes `docs/specs/strategy_<name>.md` — one file per strategy
   (sectional, loadable on demand by the dashboard; never one giant blob).
   Contents: universe (exact tickers/selection rules, point-in-time timing),
   data inputs, signal computation (exact formulas, lookbacks, thresholds),
   portfolio construction (weighting, constraints, cash/buffer handling),
   rebalance schedule and execution timing, per-mode parameter tables for
   every `MODE_REGISTRY` config.
2. **Independent review.** A separate reviewer sees ONLY the finished spec +
   the strategy code (never the author's working notes). Verdict: could a
   competent quant implement from the spec alone? Every gap, ambiguity, or
   inconsistency with the code is listed with severity
   (blocks-reimplementation vs nice-to-have). The spec ships only on PASS.
   (Precedent, Oct 2026: the PAA pilot spec failed review on a
   warmup-ordering subtlety — the spec trimmed the panel before computing
   signals, the code computes first and trims after — shifting the track
   record's start by a month. The loop caught exactly the class of defect
   it exists to catch.)
3. **Update trigger.** Write on creation; update for EVERY new config and
   whenever logic/thresholds/universe/rebalance/data change — the same
   trigger as the 7-section docstring maintenance note. A strategy without
   its spec file is incomplete.
4. **Panel contract.** The spec declares the strategy's panel contract —
   what `Algo.prepare_panel` must return (full untrimmed panel vs trimmed
   to the common valid period) and why, given the strategy's indicator
   warmup. The reviewer verifies the contract against the code's actual
   compute-then-trim ordering. (Precedent, Oct 2026: PAA's contract keeps
   the full panel because its 13-month SMA needs pre-trim month-ends; the
   runner's old pre-trim delayed its first signal by a month.)

**Dashboard:** rendered as the "Algorithm Strat" section on the
per-strategy detail page (see `docs/TAA_SITE_DESIGN.md`).

---

## 5. Bug Fix Workflow

### 5.1 The Ticket System: GitHub Issues

**All bugs go in GitHub Issues.** This is the system of record (migrated 2026-10-16 from the old `docs/problem_reports.db` SQLite database and the `docs/proposed_tickets.csv` / `docs/QUALITY_FIX_TICKETS.csv` ticket files, which are now retired — kept for history only, do not add to them).

**File an issue with `gh` — don't hand-edit anything.** First verify auth:
```bash
gh auth status  # must succeed before any issue/PR work
```
Issue templates live in `.github/ISSUE_TEMPLATE/`:
```bash
# List open issues
gh issue list --state open

# File a strategy bug (uses the strategy_bug.yml template fields)
gh issue create --title "[strategy_earnrev] CAGR moved +7.3pp after month-end change" \
    --label strategy-bug \
    --body "Observed: ... Expected: ... Data-vintage check: ... Repro: python3 run_all_strategies.py --strategy strategy_earnrev"

# File a data issue
gh issue create --title "[data] naaim_exposure.csv missing" --label data-blocked --body "..."

# View an issue
gh issue view 42
```

**Labels** (created 2026-10-16; use them, don't invent new ones without asking):
| Label | Meaning |
|---|---|
| `strategy-bug` | Strategy logic bug |
| `data-vintage` | Result drift comes from data, not code (not a bug) |
| `data-blocked` | Can't run — missing data |
| `quarantined` | In `research/sandbox/`, awaiting fix |
| `result-changing` | Fix changes published results — needs review before merge |
| `needs-paper-check` | Paper-vs-code dispute (resolved against the paper) |
| `proposal` | Enhancement / refactor proposal |
| `runner` | Runner or infrastructure issue |
| `code-quality` | Lint / hygiene issue |

**Status workflow:** Open → fixed by a commit referencing `fixes #N` (auto-closes) → verified by running on current main. If a fix is result-changing, add the `result-changing` label and get review before merge — do not auto-close via `fixes #N` until reviewed.

**CRITICAL RULE:** Do NOT close an issue unless you have actually run the code on current main and confirmed the fix works. A commit that says `fixes #N` is a claim; the run is the proof.

### 5.2 Known Bug Classes (Check These First)

When auditing a file, check for these known bug patterns BEFORE looking for novel issues. These account for 90%+ of all bugs found.

**Numbering note:** the ticket numbers below are from the retired Oct 2026 audit tracking
(the old `problem_reports.db` / CSV era). The system of record is now GitHub Issues
(#6–#43). Treat these as bug-class names, not links — do not go looking for issue #135
on GitHub; it doesn't exist there.

| Ticket | Class Name | What to Look For | How to Fix |
|--------|-----------|------------------|------------|
| #135 | Double execution lag | `.shift(1)` applied to B inside `run_daily_direct()` before returning in AlgoResult | Remove the inner `.shift(1)`. B must be decision-date aligned. |
| #182 | Trailing-month drop | Code that drops the last month using exact date equality (e.g., `df[df.index != last_date]`) | Use gap-aware check: drop if gap > 3 days, not exact equality. |
| #98 | DAA skipped rebalances (month-end) | `resample("ME")` for signal dates causes weekend misalignment, skipping ~30% of rebalances | Use last trading day: `groupby(to_period("M")).tail(1)` |
| (commit fdfc718) | Series `.any(axis=1)` | `.any(axis=1)` called on a pandas Series (not DataFrame) | Series don't have axis=1. Use `.any()` without axis, or check if it's actually a DataFrame. |
| #193 | Config aliasing | `from_registry` does `cfg = MODE_REGISTRY[mode]` without `.copy()` | Add `.copy()`. Also copy nested dicts. |
| #194 | Nested config aliasing | `from_registry` copies top-level but not nested `params` dict | Add `cfg["params"] = cfg["params"].copy()` |
| #177 | Execution accounting | Runner's computed returns don't match a manual "honest" simulation | Use fill-aware X in AlgoResult. The X must account for the actual fill prices. |
| #186 | Training lookahead | ML model trained on data that includes the prediction period | Ensure training window ends before prediction window starts. No overlap. |
| #196 | Weekend month-end | Month-end labels on weekends cause 1-day delay | Map to last trading day before using as signal dates. |
| #200 | Shared helper month-end | Using `stock_pit.monthly_index()` which returns calendar month-ends | Fix locally in the strategy file. Don't modify the shared helper. |

**For each bug class, the fix pattern is well-established. Follow the pattern. Don't invent a new approach.**

### 5.3 The Fix Procedure (Step by Step)

**Step 1: Read the file.**
Read the entire strategy file. Don't just look at the reported line. Understand the data flow: where does B come from? How are signals computed? What are the month-end conventions?

**Step 2: Reproduce the bug.**
Before fixing, confirm the bug exists. Write a small test script or use the existing validation. If you can't reproduce it, you don't understand it yet. Don't fix what you can't reproduce.

**Step 3: Apply the minimal fix.**
Change as little as possible. Don't refactor surrounding code. Don't "improve" things that aren't broken. The goal is to fix the specific bug, not rewrite the file.

**Step 4: Test the fix.**
- Construct all modes via `from_registry`. Every mode must construct without errors.
- Run the strategy. It must complete without errors.
- Verify the specific bug is gone. (E.g., for #135: confirm B is decision-date aligned.)
- Check that validation numbers are reasonable. If they changed significantly, understand why.

**Step 5: Update documentation.**
- If the fix changes behavior, update the docstring SOURCE section.
- If validation numbers changed, update the WHERE TO FIND RESULTS section.
- Add a code comment with the ticket number (see Section 3.4, Rule 3).

**Step 6: Commit.**
- Use a feature branch for significant changes (see Section 7.1).
- Commit message: `"<issue>: <brief description>"`. E.g., `"#199: fix double execution lag in fiveasset"`.
- If the fix is verified and NOT result-changing, use `"fixes #199: ..."` so the issue auto-closes. If it is result-changing, reference without `fixes` and get review first.

**Step 7: Update the issue.**
Comment on the issue with the fix description, the commit hash, and the before/after numbers. If the commit message used `fixes #N`, it closed automatically — still add the comment with the numbers.

**Step 8: Push the branch (if authorized).**
Maulin's standing instruction: push critical fixes promptly. Don't batch indefinitely. But for non-critical fixes, it's okay to batch a few together.
**Push the feature branch — never main.** Pushing a branch is not merging. Once the
branch work succeeds (merge gate green, §6.4b), the merge to main must be **coordinated
with Maulin** — confirm timing with him and let him merge or explicitly direct the merge.
Do not self-merge on a bare "yes"; the "yes" approves the change, the coordination
settles when and how it lands (§7.1, §11.4).

**Step 9: Verify (separately).**
Verification happens after the fix is on main. Run the strategy on current main. Confirm the bug is gone. Comment the verification (numbers, date) on the issue; close it if the `fixes #N` auto-close didn't apply.

### 5.4 Promoting a Strategy to the Registry Path

If you find a bespoke runner block in `run_all_strategies.py` (strategy-specific code in the runner), that strategy needs to be promoted to the standard registry path.

**Signs of a bespoke block:**
- An `if` statement checking for a specific strategy name
- Custom construction logic that doesn't use `from_registry`
- Special-case handling for a particular file

**Promotion steps:**
1. Read the bespoke block. Understand what it does.
2. Read the strategy file. Understand its current structure.
3. Convert the strategy to subclass `Algo` (if it doesn't already).
4. Add `MODE_REGISTRY` and `from_registry` (following Section 3.1).
5. Convert the main logic to `run_daily_direct()` returning `AlgoResult`.
6. Remove the bespoke block from `run_all_strategies.py`.
7. Test: the strategy must work through the standard registry path.
8. File a GitHub issue for the promotion (e.g., the strategy's tracking issue).
9. Commit, push, verify.

**Precedents:** VMM (#187 pattern), EAA, merton_rule2 (#187), merton_rule1 (#198), lazy portfolios. Look at these commits for the exact pattern.

### 5.5 Quarantine Procedure

When a strategy fails validation against the fixed-window baselines and can't be fixed promptly — or is blocked on missing data — quarantine it instead of leaving it broken in the library or silently skipping it.

**To quarantine:**
1. `git mv strategy_foo.py research/sandbox/` (**this needs Maulin's approval per §7.2 —
   moving a file OUT of the library root counts as a library deletion**).
2. Add a row to `research/sandbox/QUARANTINE.md`: strategy, file, reason (drift numbers, data-blocked cause, or start-date jump), and the tracking issue number.
3. Quarantined strategies are **invisible to the runner and CI** (both glob `strategy_*.py` in the repo root only). The runner prints an explicit `QUARANTINED` count — never a silent skip.

**To promote back** (only after both conditions hold):
1. It passes on the frozen data snapshot against the fixed-window baseline (CAGR within 0.5pp, start within 35 days, or a documented explanation), **and**
2. The fix is reviewed (paper-vs-code disputes resolved against the source paper).
3. `git mv research/sandbox/strategy_foo.py .` and record the before/after numbers in `research/sandbox/PROMOTED.md`.
4. **Update the mode count** (§6.4a): run `tools/count_modes.py` and update the README number — a quarantine promotion changes the file count, and the cross-check must not go stale.

**Quarantine is the release valve — it never blocks the library.** A full run covers
the strategies at the repo root; quarantined items are excluded by design (explicit
`QUARANTINED` count in the report, never a silent skip). Do not hold a full run,
a dashboard rebuild, or a merge hostage waiting for quarantine to empty — quarantined
strategies stay in `research/sandbox/` until each one individually passes the promotion
rule above. "Don't run all algorithms till fixes are all in" refers to the fix wave
landing in the library, not to quarantine being empty.

**Data-vintage check first:** before quarantining for a result drift, rerun the strategy on the *old code + same data*. If the gap reproduces, it's data vintage, not a code bug — label the issue `data-vintage` and don't quarantine for it.

---

## 6. Testing

### 6.1 Before Committing

**This is non-negotiable. Every commit must pass these checks.**

1. **Import the file.** It must import without errors.
   ```bash
   python3 -c "import strategy_<name>; print('OK')"
   ```

2. **Construct all modes.** Every mode in the file's registry must construct via `from_registry`
   (use the file's actual registry name — most are prefixed, e.g. `DGA_MODE_REGISTRY`).
   ```bash
   python3 -c "
   import strategy_<name> as m
   reg = m.DGA_MODE_REGISTRY  # whatever the file's registry is actually named
   cls = m.MyStrategy
   for mode in reg:
       s = cls.from_registry(mode)
       print(f'{mode}: OK')
   "
   ```

3. **Run a smoke test.** The strategy must execute without crashing.
   ```bash
   python3 strategy_<name>.py  # Runs the main() validation
   ```
   **Prerequisite:** Running a strategy file directly requires `data/taa_prices.csv`.
   If it doesn't exist, build it first:
   ```bash
   python3 -c "from data.ensure_cache import ensure_cache; ensure_cache('taa_prices.csv')"
   ```
   Or use the test fixtures (no build needed):
   ```bash
   python3 -c "
   import pandas as pd
   p = pd.read_csv('data/test_fixtures/multi_asset_daily_2020_2023.csv', index_col=0, parse_dates=True)
   from strategy_<name> import MyStrategy
   r = MyStrategy.from_registry('<mode>').run_daily_direct(p)
   print('OK')
   "
   ```

4. **Check the runner.** Your change must not break `run_all_strategies.py`.
   ```bash
   python3 -c "import run_all_strategies; print('Runner imports OK')"
   ```
   (You don't need to run the full library — just verify the import works and your strategy is discovered.)

**If a premature commit happens** (you committed code that doesn't pass these checks):
- Fix it with `git rebase` before pushing.
- Nothing unpushed is sacred. Rewrite history to fix your mistake.
- If you've already pushed, fix it with a new commit. Don't rewrite pushed history.

### 6.2 Test Fixtures (Fast Testing Without API Calls)

**Do NOT hit external APIs for routine testing.** Use the committed test fixtures instead.

The `data/test_fixtures/` directory contains small, frozen data samples:
- `spy_ief_daily_2020_2023.csv` — SPY, IEF daily closes (for basic dual-asset strategies)
- `multi_asset_daily_2020_2023.csv` — 9 tickers daily closes (for multi-asset rotation)

```python
from pathlib import Path
import pandas as pd

FIXTURES = Path("data/test_fixtures")
prices = pd.read_csv(FIXTURES / "spy_ief_daily_2020_2023.csv", index_col=0, parse_dates=True)

from strategy_example import MyStrategy

strat = MyStrategy.from_registry("my_mode")
result = strat.run_daily_direct(prices)  # No API calls. Fast.
```

**When to use fixtures vs full data:**

| Scenario | Use |
|----------|-----|
| "Does it import and run?" smoke test | Fixtures |
| Strategy logic development and debugging | Fixtures |
| CI smoke tests | Fixtures |
| Validating against paper's published numbers | Full data via `ensure_cache()` |
| Regression fixtures (Section 6.3) | Full data, fixed window |
| Fresh-clone verification | Full data via builders |

**Rules:**
- Fixtures are for testing LOGIC, not for validation NUMBERS. Paper validation needs full real data.
- Fixtures are frozen. Do not update them unless the format changes.
- Keep fixtures under 1MB each. They are committed to git.
- See `data/test_fixtures/README.md` for full documentation.

### 6.3 Regression Fixtures

Regression fixtures lock in known-good outputs so we can detect when a change breaks something.

**The fixed-window rule (Maulin's requirement):**
Fixtures MUST use a fixed date window (e.g., 2008-01-01 to 2024-12-31). NEVER use a rolling "present" end date because the numbers will drift every day as new data arrives. A fixture that changes daily is not a fixture.

**How to create a regression fixture:**
1. Choose a representative set of strategies (start with the top 20 by usage).
2. For each strategy, run it on the fixed window using full real data.
3. Record: CAGR, Sharpe, MaxDD, and the final equity value.
4. Save to `tests/fixtures/regression_<date>.json`.
5. Commit the fixture file.

**How to use:**
```bash
python3 tests/test_regression.py  # Compares current outputs to fixtures
```
If a fixture fails and you didn't intentionally change the strategy, something broke. Investigate.

### 6.4 CI Checks

The CI pipeline (`.github/workflows/`) runs these checks on every push:

- `tests/test_smoke.py` — Every strategy must import and construct all modes.
- `tests/test_docs.py` — Every strategy must have all 7 docstring sections.
- `tests/test_registry.py` — Every cache used by `ensure_cache()` must be in the registry.
- `tests/test_import_gate.py` — Imports all 492 strategy files with `ensure_cache` stubbed. The `pip install` itself is a separate CI step.

**If CI fails:** Fix it before merging. Do not merge with failing CI. If the CI failure is flaky (e.g., transient network issue), re-run. If it fails consistently, it's a real bug.

### 6.4b Local CI Gate (when GitHub Actions billing blocks CI)

GitHub CI is preferred — but billing may not support it. If Actions jobs are failing
on a billing/spending-limit block, do not wait for billing to be resolved: run the
local equivalent and move on.

```bash
bash tools/ci_local.sh   # from the repo root; exit 0 = all blocking jobs passed
```

It mirrors the CI jobs locally: Python version check, diff-check, conflict markers,
syntax compile, smoke (import/docs/registry), tier-2 smoke, import gate, unit tests,
and Ruff on changed files.
**Paste the PASS/FAIL summary into the PR as the merge record.** A green local gate is
necessary but not sufficient — Maulin's explicit "yes" is still required (§7.1b).
When GitHub billing is restored, CI-on-PR becomes the preferred gate again; the local
script remains as the fallback any agent can run from scratch.

### 6.4a Mode-Count Cross-Check

The README records the expected mode count (`python3 tools/count_modes.py`
prints the current number in ~30s, mirroring the runner's own planning
logic). The runner's final report prints "Planned runs: N". These two
numbers must agree within the quarantined-strategy allowance:

1. After any change that adds or removes modes, run `tools/count_modes.py`
   and update the README number (with the date) if it changed.
2. On every full run, compare the runner's "Planned runs" figure against the
   README number. A shortfall means strategies were silently dropped — stop
   and investigate (see the run-failure protocol in MEMORY), do not accept a
   skip-heavy run.

### 6.5 Requirements and Dependencies

Two files, split by purpose:

- **`requirements.txt`** — runtime dependencies needed to *run* the strategies
  (pandas, numpy, yfinance, torch, xgboost, etc.). This is what gets installed
  on a fresh clone or deployment.
- **`requirements-dev.txt`** — development/CI tooling only (ruff, pytest,
  pre-commit). Not needed to run strategies; needed to work on the repo.

**Python version: 3.14.** Migrated Oct 17, 2026 (PR #65): `requirements.txt`
now pins 3.14-compatible versions (numpy 2.5.4, pandas 3.0.6, scipy 1.18.1,
etc. — full pin research at `~/workspace/py314_pin_research.md`; pandas bumped
2.3.3 -> 3.0.6 Nov 2026, with the removed resample aliases "M"/"Y" fixed to
"ME"/"YE" in strategy_adm6/eaa/ivy/vmm). The old
3.11 pins are superseded. Floor is Python >= 3.12 (numpy 2.5 / scipy 1.18
require it); 3.11 and 3.13 are not supported.
CI uses Python 3.14. Check first: `python3 --version` must print 3.14.x —
a wrong version produces cryptic build failures, not a clean error.

```bash
# Correct setup (after the version check above passes):
python3 -m venv .venv
source .venv/bin/activate
# /tmp is a 512MB tmpfs on this box — pip unpacks large wheels (torch,
# xgboost) there and fails with "No space left on device". Point TMPDIR
# under $HOME first:
mkdir -p ~/.tmp-pip && TMPDIR=~/.tmp-pip pip install -r requirements.txt
```

**Rules:**
- **Every import must be listed.** If your code does `import x`, then `x` must be in `requirements.txt` (or `requirements-dev.txt` if it's dev-only tooling).
- **Pin versions.** Use `torch==2.14.1`, not `torch>=2.0`. Reproducibility requires exact versions.
- **Test from clean state.** After changing requirements, verify `pip install -r requirements.txt` works.
- **No try/except fallbacks for missing packages.** If a strategy needs a package, add it to requirements. Don't write `try: import x except: x = None` — this hides dependency problems.
- **Heavy deps are required.** `torch`, `xgboost`, `cvxpy` are now required (not optional). CI installs the full requirements file.
- **pytest ships in requirements-dev.txt** (`pytest==8.3.4`). Do not install it separately.
- **VM restart gotcha** (original VM only): System pip installs do NOT survive VM/runtime restarts. Only `~/` persists. Don't assume a package is available because it was installed yesterday.

**How to add a dependency:**
1. Add the pinned version to `requirements.txt` (runtime) or `requirements-dev.txt` (dev/CI tooling only).
2. Run `pip install -r requirements.txt` (and `-dev.txt` if applicable) to verify it installs.
3. Import it in your code and verify it works.
4. Commit both the requirements change and your code change together.

### 6.6 Speed Run vs Non-Speed Run (FX-SPEEDRUN-01)

`run_all_strategies.py` has **two modalities**, and you must pass the flag that matches the one you want:

| Modality | How to invoke | What it does | Use it for |
|---|---|---|---|
| **Speed run** | `python3 run_all_strategies.py --speed-run` (alias `--no-taxes`; or env `TAA_SKIP_TAX_STATS=1`) | Skips the tax-lot stats step (`get_tax_stats`) entirely. `Tax_LT_Pct`, `Tax_ST_Pct`, `Tax_Turnover`, `Tax_AvgHoldDays` come out blank; every other column and the equity curves are identical. | Quick checks, smoke tests, iteration while fixing code. |
| **Non-speed run** (default) | `python3 run_all_strategies.py` (no flag) | Full run, computes tax-lot stats as before. | Official baselines, regression baselines, reports, dashboard/site rebuilds. |

**Rule for AI agents:** an agent launching `run_all_strategies.py` MUST decide which modality it needs and pass the flag accordingly — pass `--speed-run` for quick or iterative checks; omit it for the full non-speed run with taxes, which official baselines and reports require. Never publish or baseline results from a speed run (the tax columns are missing).

```bash
# Speed run (quick/iterative checks; Tax_* blank)
python3 run_all_strategies.py --speed-run
python3 run_all_strategies.py --strategy strategy_gtt --speed-run
python3 run_all_strategies.py --strategy strategy_gtt --no-taxes   # same thing

# Non-speed run (default; official baselines, reports, dashboard)
python3 run_all_strategies.py
python3 run_all_strategies.py --strategy strategy_gtt
```

Scope: the flag only skips the runner's `algo.get_tax_stats` reporting step. `strategy_tlh.py` (and sandbox `strategy_tlh_stock.py`) model tax-loss harvesting as their actual signal; that logic is NOT skipped, since skipping it would change their results. (gtt on the snapshot: ~3.0 s speed vs ~4.0 s non-speed.)

#### 6.6a `--no-plots` (FX-NOPLOTS-FLAG-01)

`python3 run_all_strategies.py --no-plots` skips the dashboard PNGs. It is the same as setting `SKIP_PLOTS=1` (the env var still works). Plots stay **on** by default. Summary columns (taxes included) and equity curves are identical with or without it; only the PNGs in `plots/` are missing. Since FX-LAZYIMPORT-01 the shared scaffolding (`result.py`, `utils_plotting.py`, `run_all_strategies.py`) no longer imports matplotlib/seaborn unless a plot is drawn.

#### 6.6b Speeding up runs

Agents **may and should** use these flags to speed up runs. Neither changes strategy results: summary numerics and equity curves match to 0.0 (verified Oct 16, 2026 on gtt, haa3, jpmduration, sentiment_canary). The flags can be combined.

| Flag | Skips | When to use | When NOT to use |
|---|---|---|---|
| `--no-plots` (or `SKIP_PLOTS=1`) | Dashboard PNGs | Testing, verification and before/after equivalence runs, smoke tests, iteration while fixing code, full runs where nobody needs fresh dashboards | Runs whose PNGs feed the dashboard/site or a report someone will read |
| `--speed-run` (alias `--no-taxes`) | Tax-lot stats (`Tax_*` columns blank) | Quick or iterative checks where tax columns don't matter | Official baselines, regression baselines, reports, before/after checks that must compare tax columns (§6.6) |

Measured savings (snapshot env, `--strategy`, Oct 16, 2026, busy 8-core box, so treat as rough):

| Strategy (modes) | Default | `--no-plots` | `--no-plots --speed-run` |
|---|---|---|---|
| gtt (4) | 8.0 s | 3.1 s | 2.3 s |
| haa3 (11) | 22.1 s | 10.4 s | 4.7 s |
| jpmduration (2) | 5.1 s | 2.5 s | 2.2 s |
| sentiment_canary (3) | 7.5 s | 4.1 s | 3.5 s |
| total | 42.7 s | 20.1 s | 12.7 s |

Plots cost about **1 s per mode** (one 300-dpi PNG each), so on a full run (~1,500 modes) `--no-plots` saves on the order of 25 minutes. The lazy imports also save ~0.3 s per Python process (e.g. per `--strategy` invocation); in a full run, which imports everything in one process, that saving is negligible.

```bash
# Verification / equivalence run: fast, keeps tax columns for comparison
python3 run_all_strategies.py --strategy strategy_gtt --no-plots
# Quick iteration: fastest
python3 run_all_strategies.py --strategy strategy_gtt --no-plots --speed-run
# Official baseline / report / dashboard rebuild: no speed flags
python3 run_all_strategies.py
```

### 6.7 Checkpoint / Resume (Oct 16, 2026)

Every run checkpoints each completed plan entry to `data/checkpoint{suffix}/` as it finishes:
`records/NNNNN.pkl` (full per-mode state: stats, equity, weights, audit), `state.json`
(vintage + progress), and a human-readable `completed.log`.

- `python3 run_all_strategies.py --resume` resumes an interrupted run: restores
  checkpointed entries and continues from the first incomplete one.
- **Vintage guard:** `--resume` aborts loudly (exit 2) unless the git commit,
  data-as-of date, plan hash, planned count, and speed-run flag all match the
  checkpoint. A fresh complete run is always the fallback — never resume across
  code or data changes.
- `--resume-allow-code-change` (with `--resume`): tolerates a git-commit mismatch
  when the change is known to be result-neutral (e.g. speed-only) or for debugging.
  Prints a loud warning naming old and new commits. Data vintage, plan hash, and
  speed-run checks still apply.
- Verified: a resumed run produces final outputs identical to an uninterrupted run.
- SKIPs are NOT checkpointed (re-run on resume, so transient failures get retried).
- **Gap-tolerant (Oct 17, 2026):** a single unreadable/missing record no longer
  discards every record after it — bad records are skipped loudly and re-run,
  everything else is kept. Stale `.tmp` files from killed runs are cleaned.
- **Memory (Oct 17, 2026):** each mode's equity/weights are released from RAM
  right after its record is written, and each strategy file's module state
  (data panels, speed caches) is purged after its last mode. The final summary
  streams everything back from the records. RAM stays flat across the run.

## 7. Git Conventions

### 7.1 Branch and PR Workflow for Agents

**Never commit directly to `main` for significant changes.** Use feature branches and pull requests.

**When to use a branch + PR:**
- Any change to strategy logic
- Any change to data builders
- Any change to the runner (`run_all_strategies.py`)
- Any change to `algo.py` or `result.py`
- Any new strategy promotion
- Bringing in fixes from another branch (e.g. inspection-team branches)

**When direct-to-main is OK:**
- Typo fixes in comments or docstrings
- Adding a test fixture
- Updating documentation (like this file)

**Branch workflow:**
```bash
# Create a branch named <issue>-<brief-description>
git checkout -b 199-fix-fiveasset-double-lag

# Do your work, commit to the branch (stage intended paths only, never git add -A)
git add strategy_fiveasset.py
git commit -m "#199: fix double execution lag in fiveasset"

# Test thoroughly on the branch (§7.6 pre-push checks)

# Open a PR against main — the PR template will prompt for fix provenance
gh pr create --title "#199: fix double execution lag in fiveasset" --body "..."

# Run the merge gate (§6.4b: tools/ci_local.sh while GitHub billing is unresolved;
# GitHub CI when billing is restored) and paste the summary into the PR.
# Wait for MAULIN's explicit approval. Do not merge on your own. Do not assume approval.
```

**Branch naming:** `<issue>-<brief-description>`. E.g., `199-fix-fiveasset-double-lag`, `43-quarantine-earnrev`.

**Inspection-team branches (e.g. `fix-exit1`):** the branch watch is **report-only**.
Never auto-merge an inspection branch. Findings come in via individual PRs with fix
provenance (§7.1a) and only when legitimate — never blindly.

**Branch naming:** `<issue>-<brief-description>`. E.g., `199-fix-fiveasset-double-lag`, `43-quarantine-earnrev`.

**Note on branch protection:** this repo is private on the free plan, so GitHub does not allow enforced branch protection rules. The substitute is procedural: the merge gate (§6.4b) runs on every PR, and **no PR merges without Maulin's explicit "yes"**. A green gate is necessary but not sufficient.

### 7.1a Fix Provenance (required on every PR)

Every PR — especially bot-authored ones pulling in someone else's fix — must state clearly:

1. **Version:** the exact source commit hash (and branch) the fix comes from. E.g. `fix-exit1 @ 4fa15fd`. Never "the latest" — pin the hash.
2. **Pulled from where:** who wrote the fix, on which branch/PR/commit. If it is original work on this branch, say "original".
3. **Why:** the root cause in one or two sentences, the linked issue number, and — for paper-vs-code disputes — the paper section that decides it. If you are bringing in an inspection-team finding, say whether you agree with it and why (findings are adopted only when legitimate, never blindly).

The PR template (`.github/PULL_REQUEST_TEMPLATE.md`) has fields for all three. Fill them in; an empty provenance section is grounds for the PR to be sent back.

### 7.1b PR Lifecycle and Review

**Opening:**
- Open the PR as a draft if it's not ready for review; mark ready when the merge gate (§6.4b) is green and the template is filled.
- One PR = one issue (or one coherent change). Don't bundle unrelated fixes.
- The PR title starts with the issue number: `#199: fix double execution lag in fiveasset`.

**The merge gate must be green.** If it fails, fix the branch — don't ask for review on a red PR.

**Review checklist** (for whoever reviews — Maulin or a designated bot):
1. Template fully filled, including fix provenance (§7.1a).
2. Linked issue exists and the change matches its scope.
3. Only intended files changed (`git diff --stat` — no `git add -A` accidents).
4. No deletions without Maulin's explicit approval (§7.2).
5. Result-change disclosure present if backtest numbers moved; result-changing PRs need explicit review, never self-merge.
6. Docstrings updated where logic/thresholds/universe/rebalance/data changed.

**Approval and merge:**
- Nothing merges without Maulin's explicit "yes" — a green CI is necessary but not sufficient.
- Maulin (or the person he designates) merges, then deletes the branch.
- After merge: run the verify step on main (§5.3 step 9), comment the numbers on the linked issue, and close it.

### 7.2 Deletion Policy

**ALWAYS check with Maulin before any deletion.** This includes:
- `git rm` (removing files from git)
- Staged deletions (files marked as deleted in git status)
- Deleting files from the working tree

**Exception:** Workers MAY delete their own temporary files that they created and don't need (`.bak` files, scratch outputs, `/tmp/` files). The rule is about not impacting other work or production code.

**If you think a file should be deleted:**
1. Don't delete it.
2. Tell Maulin why you think it should be deleted.
3. Wait for explicit approval.
4. Only then delete it.

### 7.3 Rename Tracking

Use `git mv` for renames so GitHub tracks them as renames (not delete+add):
```bash
git mv old_name.py new_name.py
# NOT: mv old_name.py new_name.py && git add new_name.py && git rm old_name.py
```

### 7.4 Commit Messages

Format: `"<ticket>: <brief description>"` or a clear summary if no ticket.

Examples:
- `"#199: fix double execution lag in fiveasset"`
- `"#187-#198: promote both Merton rules to Algo with registry"`
- `"Add AGENT_PROCEDURES.md: procedural guide for AI agents"`

**Rules:**
- Start with the ticket number if there is one.
- Keep it under 72 characters for the first line.
- If you need more detail, add a blank line then a longer description.

### 7.5 Push Policy

- **Push critical fixes promptly.** Don't batch security fixes or data-corruption fixes.
- **For non-critical fixes,** it's OK to batch a few together.
- **Always push after merging a feature branch** (once Maulin approves).
- **Direct-to-main allowance (§7.1) skips the PR, not the approval.** Doc-only direct commits still need Maulin's go-ahead for the change before you push them to main.
- **Local vs pushed language must be exact.** Never say "pushed" when it's only committed locally. Maulin caught this once — don't repeat it.

### 7.6 Pre-Push Checks

**Run these on every push to a feature branch.** They catch the cheap failures before CI or Maulin sees them. (Spark, Oct 15 2026.)

```bash
# 0. Python version (do this first — wrong version = cryptic failures)
python3 --version  # must be 3.11.x per §6.5

# 1. Trailing whitespace / conflict markers in the diff
git diff --check
git diff --cached --check

# 2. Conflict-marker leftovers in tracked text (not binary)
#    Fail if any of these appear outside a deliberate test fixture.
#    (Bare ^======= also matches RST/Markdown underline runs, so only
#    match the 7-char markers with a trailing space.)
#    rg = ripgrep; if it isn't installed, use: grep -rn '^<<<<<<< \|^>>>>>>> ' --include='*.py' .
rg -n '^<<<<<<< |^>>>>>>> ' --glob '!*.png' --glob '!*.pdf' --glob '!*.parquet' .

# 3. Lint (must be zero on the files YOU touched — not the whole repo, which
#    has pre-existing findings; mirror code-quality.yml's changed-files scope)
BASE=$(git merge-base origin/main HEAD 2>/dev/null || git rev-parse HEAD~1)
python3 -m ruff check $(git diff --name-only --diff-filter=ACMR "$BASE" HEAD -- '*.py')

# 3b. Format (standing, Oct 29 2026 — after the repo-wide reformat merge,
#     every new or modified .py file must be ruff-formatted before commit;
#     CI blocks on format --check for changed files, and the local
#     .git/hooks/pre-commit hook enforces the same on staged files.
#     If it fails, run `python3 -m ruff format <file>` and re-stage.)
python3 -m ruff format --check $(git diff --name-only --diff-filter=ACMR "$BASE" HEAD -- '*.py')

# 4. Syntax — every changed .py must compile
python3 -m compileall -q <changed.py files...>

# 5. Import each changed strategy file (needs caches / fixtures as in §6.1)
python3 -c "import strategy_<name>; print('OK')"

# 6. Ticker symbols — every declared ticker must be a valid Yahoo symbol
#    (flags bare ISO currency codes like CAD/AUD/GBP -> CAD=X / AUDUSD=X,
#    and malformed symbols). Static/offline; add --online to verify via Yahoo.
python3 tools/check_tickers.py

# 7. CSV column counts — every ensure_cache CSV (+ taa_prices/fred_cache)
#    must have field count == header length on every data row (FX-CSV-01).
#    Read-only audit; does not rewrite files. Use --all for prose maps too.
python3 tools/check_csv_columns.py
```

**Rules:**
- Do not push with `git diff --check` failures or conflict markers.
- Do not push with `ruff check` or `ruff format --check` failures on files you touched. Format them (`python3 -m ruff format <file>`) and re-stage; never silence the check.
- Do not push with `tools/check_tickers.py` failures. Fix the ticker in the strategy file itself (strategies keep their own lists), never with a loader alias.
- `pre-commit` may not be installed on every box; run the checks above by hand.
- If a check fails only because of an unrelated file you did not touch, fix it or leave it — do not "fix" it by silencing the check.
- After these pass, still follow §6.1 (construct modes, smoke test) before calling the work done.

### 7.7 Month-End Conversions and Equivalence Checks

This elaborates §2.2 with the procedure from the Oct 15 study fixes. The convention itself is in §2.2 — do not invent a second month-end rule.

**When converting a file off calendar month-ends:**
1. Use `trading_calendar.month_end(obj, how)` for signals. Do **not** leave `resample("ME")` / `resample("M")` labels on signal dates.
2. Rerun the **pre-change commit** and the **new code** on the **same data** (same `data/` tree, same frozen panels).
3. If CAGR moves by more than **1 percentage point**, **revert** the file and file a GitHub issue (`gh issue create --label strategy-bug`) with a suggested patch. A one-day label shift should not move results that much — it usually means the file joins trading-day series to calendar-labelled monthly series (macro, risk-free, fundamentals, or another strategy's monthly frame).
4. Do not force the helper through files that mix calendars; those need a careful per-file fix.

**Separating code effects from data drift:**
1. First compare current results to `docs/baselines` on the `regression-baselines` branch (or the committed baseline set Maulin points you at).
2. Then rerun the **old commit** on the **same data** as the new commit before blaming the code change.
3. Only after both steps may you attribute a move to the patch. Newer Yahoo/FMP/FRED history alone often moves CAGR by a point or more.

### 7.8 Parallel Runs, Memory, and Self-Loading Strategies

**No parallel runner processes in one data folder.** Concurrent `run_all_strategies.py` (or per-strategy runs that rebuild caches) overwrite `data/taa_prices.csv` with partial files and produce fake "missing data" / "0 tickers" failures. Give each worker its own clone or its own data directory.

**Memory-heavy strategies — run one at a time.** On a ~15 GB box, parallel jobs get killed with exit **137** (OOM). Run these alone:
- `olps_*` (relp, meta, pattern, …)
- `mlrank`
- `stockpick`, `stockpick_pit`
- `metatrader_nn`

The runner defaults to single-thread BLAS (`OMP_NUM_THREADS` / friends set from `TAA_BLAS_THREADS`, default `1`). Override with `TAA_BLAS_THREADS=N` only when you know you have headroom.

**Self-loading strategies must declare their tickers.** If a strategy loads its own panel (Yahoo/FMP/PIT) instead of using the runner's sliced prices, it must define `required_tickers()` and/or `REQUIRED_TICKERS`. Otherwise the runner hands it an empty or placeholder panel and it fails with "0 tickers".

- Optional strict mode: `TAA_STRICT_TICKERS=1` fails the strategy when a required ticker is missing.
- Results CSV columns: `Missing_Tickers`, `Warnings_Logged`. Use them when diagnosing data gaps.

### 7.9 Study-Fix Documentation and Paths

**For study / library-wide fix campaigns** (the Oct 15 work and successors), use this trail:

1. **Log every fix** in `docs/STUDY_FAILURES.md`. Include: time from `date` (America/Los_Angeles / PT), error, cause, fix **or** issue number, and test result (pass / fail / CAGR).
2. **Open GitHub issues** for anything needing follow-up, with a suggested patch (file, function, description). Reverted month-end files, timeout options, and copy-paste cleanups belong here — not in a CSV.
3. **Keep `docs/FIX_SUMMARY.md` as the index** — one page linking each fix to its commit, files touched, and before/after results.

**Hardcoded absolute paths: none.** Use repo-relative paths or environment variables:
- `TAA_QUICKRUN_CSV`
- `TAA_PRICES_FROZEN`
- `TAA_SP100_PRICES`

Do not bake `/home/...`, `/workspace/...`, or another agent's clone path into strategy or builder code.

**Logging:** no silent `except:`. Log a warning that names the strategy, the file and line, and the error. This matches the spirit of §8.1 (fail loudly) — swallowed exceptions produce the same class of silent wrongness.

## 8. Data Source Rules

### 8.0 Pre-built Data Archive

**Use the archive, don't rebuild from scratch.** Data archives live at the
repo-relative path `data/archives/` (gitignored — too large for git).
Create, restore, or list them with:

```bash
python3 data/archive_caches.py --create   # after a good full run
python3 data/archive_caches.py --restore  # on a new machine: instant data
python3 data/archive_caches.py --list
```

Full instructions: `docs/DATA_ARCHIVE.md`. The large price files
(sp500_ohlcv, thirteenf_prices, fundamentals_ttm_pit) are NOT in git —
they're gitignored as regenerable. A fresh archive is the only fast path.
Do not hit Yahoo/FMP/FRED to rebuild what the archive already has.

### 8.1 Never Silently Skip

**If data is unavailable, fail loudly. Never produce partial results silently.**

```python
# WRONG:
try:
    data = fetch_from_api()
except:
    data = pd.DataFrame()  # Silent empty fallback. The strategy will produce garbage.

# CORRECT:
try:
    data = fetch_with_retry()
except Exception as e:
    raise RuntimeError(
        f"Failed to fetch required data after retries: {e}. "
        f"Manual step: download from [URL] and save to data/my_data.csv"
    )
```

### 8.2 Retry with Backoff

When hitting external APIs, always retry with exponential backoff:
```python
import time

for attempt in range(5):
    try:
        data = fetch_from_api()
        break
    except (RateLimitError, TimeoutError) as e:
        if attempt == 4:
            raise  # Give up after 5 attempts, fail loudly
        wait = 2**attempt  # 1, 2, 4, 8 seconds
        time.sleep(wait)
```

### 8.3 Never Invent Data

**Do not create synthetic data and present it as real.** If a data source is unavailable:
1. Report it to Maulin immediately.
2. Do not substitute a different series silently.
3. Do not interpolate across long gaps and pretend it's real data.
4. If you must use a proxy (with Maulin's approval), document it explicitly in the SOURCE section.

### 8.4 When a Data Source Changes

If a URL 404s, an API changes format, or a data provider shuts down:
1. Find the new source or format.
2. Rewrite the builder (`data/pull_*.py`) to use the real new source.
3. Document any window changes (e.g., "data now starts 1990 instead of 1985").
4. Update the SOURCE section in affected strategies.
5. Do NOT silently substitute a different series.

### 8.5 Builder Fallbacks (Yahoo → FMP / FRED)

This extends §8.1–§8.2 with the Oct 15 builder practice. Retry first; then fall back; never invent (§8.3).

**FMP key:** set your own `FMP_API_KEY` environment variable (never hardcode or log it). Only builders that need fundamentals, insider, or analyst data use it.

**When Yahoo returns HTTP 429 or otherwise rate-limits:**
1. Retry with backoff (§8.2).
2. Fall back to **FMP** (`FMP_API_KEY` environment variable — never log the key) or **FRED** (public; rate limits apply) as appropriate for that series.
3. Fail loudly if every source fails. Do not write a cache of silently empty columns and continue.
4. Before calling a builder, check that the cached file is actually missing or empty (`ensure_cache` / existence check). Do not rebuild a good cache "just in case" during parallel work (§7.8).
5. `data/pull_sp500_prices.py` supports `--repair` to fill gaps without wiping the panel — prefer that over a full destructive rebuild when only some tickers are missing.

### 8.6 No Silent Optimizer or Model Fallbacks

**Optimizers and model fits raise on failure.** Do not catch a solver / fit error and silently substitute equal weights, a prior solution, synthetic data, or **100% SPY**.

This is the standing rule behind QF-01 through QF-05 and QF-07. A crash with a clear error is honest. A silent fallback produces a backtest that is no longer the strategy you claim to have run.

If a mode cannot be computed for a date, abstain for that date (NaN / skip) or fail the run — do not invent a portfolio.

### 8.7 Frozen Test Data (TAA_DATA_DIR)

For fast, reproducible regression runs use the frozen snapshot instead of
live pulls: `TAA_DATA_DIR=$HOME/testdata_snapshot SKIP_PLOTS=1 python
run_all_strategies.py [--strategy NAME]`. It syncs the snapshot into
`data/`, blocks outbound network and disables cache builders (set
`TAA_OFFLINE=0` to allow network). Use a dedicated clone, since it overwrites
`data/`. Build or refresh it with `tools/build_testdata.py`. The snapshot is
~568 MB and is not committed. See `testdata/README.md`. Default runs (no env
var) are unchanged. Compare results only across runs that use the same
snapshot sha256.

**Saved run reports are not synced (Oct 16 2026).** The snapshot also holds
the baseline run's outputs (`final_summary_report.*`, `equity_curves.*`,
`all_strategies_omitted.*`, `data_report.csv`, `data_freshness_report*`,
`fmp_filled_tickers.csv`, `dashboard.html`). Syncing them used to overwrite
the previous run's fresh report at the start of the next run, so a validation
that read `data/` afterwards compared the baseline with itself (the false
"48/48 match" on 63a70cd). `taa_testdata.sync_snapshot` now skips them;
`TAA_SYNC_REPORTS=1` restores the old behaviour. Validation procedure: run one
strategy at a time, `rm` its `data/final_summary_report.<strategy>.csv` before
the run, copy it out right after, and compare the copy with
`docs/baselines/` (regression-baselines branch).

### 8.8 FMP Fallback for Tickers Yahoo Cannot Supply (Oct 15 2026)
Yahoo is the primary source. `data_loader.recover_missing` retries missing tickers in Yahoo batches of 25 with backoff. Only tickers that are **still** missing after those retries (for example delisted WBA) go to FMP (`fmp_fill`, using the stable dividend-adjusted EOD endpoint and paging past its 5000-row cap).
- **Never silent:** every fill prints `FMP FILLED <ticker>: source=FMP ... rows first..last`. It is also recorded in `data_loader.LAST_FMP_FILLED` (ticker → source note) and appended to `data/fmp_filled_tickers.csv`.
- **Validation:** `_valid_series` applies the same ≥20-row minimum. The 14-day staleness rule is waived for FMP only, because a delisted series ends at delisting. That case is noted as `(stale: likely delisted)`.
- **Still missing:** tickers that neither source can supply are printed as `STILL MISSING ...` and land in `LAST_MISSING`.
- **No aliasing:** the loader never maps one symbol to another.
- **Switch:** `TAA_FMP_FALLBACK=1` is the default. Set `TAA_FMP_FALLBACK=0` for Yahoo only.

### 8.9 Data Freshness Preflight, `--refresh-data` and Snapshot Rebuild (Oct 15 2026)
Code: `tools/data_freshness.py`, wired into `run_all_strategies.py` (cbb9f4f).
- **Preflight (default on every run):** after the missing-ticker preflight, every required ticker's last date is compared with the latest expected NYSE session. Tickers more than `TAA_STALE_DAYS` / `--stale-days` sessions behind (default 1) are topped up from Yahoo (batches of 25, backoff, `_valid_series` validation). Only tickers Yahoo cannot supply go to FMP (§8.8, `TAA_FMP_FALLBACK`; `=0` means Yahoo only). Tickers whose FMP history ends long ago are recorded in `data/delisted_tickers.csv` and never re-pulled. Every refreshed / still-stale / delisted ticker is printed by name and written to `data/data_freshness_report.csv`.
- **Other caches:** `check_caches()` checks the FRED master cache, PIT fundamentals and market-data parquets. Missing FRED columns are filled append-only via `data/pull_fred_cache.py`; stale parquets are only flagged unless `--rebuild-stale-caches` is passed (old file kept and restored if the rebuild is not newer).
- **Refresh intervals match the data's cadence (Oct 17 2026):** price data refreshes on the 1-day rule above (it moves daily). Slow-moving fundamental caches carry their own staleness check in their builder adapter instead of refreshing every run — e.g. `data/pull_sector_pe_adapter.py` rebuilds `sector_pe_cache.csv` only when its newest observation is older than `STALE_AFTER_DAYS = 400` (~1 year + filing lag; annual P/E data, ~500 FMP calls per rebuild). Rationale: a daily refresh of annual data would burn API quota for numbers that move once a year. When adding a new fundamental cache, pick the interval from the data's natural update cadence and document it in the adapter.
- **End-of-run data report:** `data/data_report[_shard].csv`, one row per strategy run: `Sources` (yahoo / fmp / snapshot / own-cache), `Equity_Last`, `Min_Ticker_Last`, `Lag_Sessions`, `Stale_Tickers`, `Delisted_Tickers`, and `STALE` for any run on stale data. The console prints `DATA REPORT: ... N ran on STALE data` and lists each STALE run. Rerun STALE strategies after a refresh before comparing them with baselines.
- **`python run_all_strategies.py --refresh-data [--stale-days N] [--rebuild-stale-caches] [--snapshot DIR]`:** refreshes `data/taa_prices.csv` for every ticker in `data/required_tickers.csv`, checks the caches, then rebuilds the static snapshot. No strategies run.
- **Snapshot rebuild:** `tools/build_testdata.py` writes `<snapshot>.new` (the old snapshot is a source too, so no files are lost). It is validated (required tickers present, no fewer files than before) and then swapped in, with `MANIFEST.json`/TICKERS, `<snapshot>.tar.gz` and `.sha256`. The old snapshot is kept until the new one validates. Record the sha256 with any baseline.
- **Frozen mode:** when `TAA_DATA_DIR` points at the snapshot, nothing is checked against today and nothing is downloaded. The report uses the snapshot's own as-of date, and `--refresh-data` refuses to run.
- **Offline yfinance hard guard:** when `TAA_OFFLINE` is on (or defaults on because `TAA_DATA_DIR` is set; `TAA_OFFLINE=0` allows network), `load_prices_with_fallback` uses the cache-only path and `data_loader._yf_close` raises `RuntimeError` if anything still attempts `yf.download`, so offline snapshot runs never hit the network.

### 8.10 Ticker Discovery and `DATA_SOURCES` (Oct 15 2026)

**Discovery.** The runner no longer treats every quoted uppercase string as a ticker. `tickers_from_source` calls `tools/collect_tickers.source_tickers`: ticker definitions (the same scan that writes `data/required_tickers.csv`) plus ticker-shaped literals in value position. Docstrings, f-strings, print/log/raise text, `label=`/`name=`/`metric=`/`mode=` keywords, defaults and assignments, comparison operands, computed-dict keys (`{"R": R, "V": V}`) and subscripts by them, and mode->metric maps (`FUND_MODES`) are ignored. `find_tickers` skips label attributes (`LABEL_ATTRS`). Runner and `collect_tickers` share `NON_TICKERS`. Audit: `docs/TICKER_DISCOVERY_AUDIT.csv`. To diff discovery after a change: `TAA_DISCOVERY_DUMP=/tmp/d.json python run_all_strategies.py --skip-preflight` writes every run's old (regex) vs new set and exits before downloading.

**`DATA_SOURCES`.** A strategy module may declare where every name comes from:

```python
DATA_SOURCES = {
    "yahoo": ["SPY", "BIL"],
    "fmp": [],
    "fred": ["UNRATE"],
    "parquet": ["sp500_prices.parquet"],
    "csv": ["data/fred_cache.csv"],
}
```

- The runner sends only `yahoo` + `fmp` names to the price loader, and it filters rather than widens: each run keeps its own discovered names that are declared. `fred` series are read by the strategy from the FRED caches; `parquet`/`csv` are files. Since Oct 17 2026 (declare-then-use flip) a module WITHOUT `DATA_SOURCES` fails loudly at plan-build time (`RuntimeError: ... missing DATA_SOURCES declaration`) instead of falling back to discovery — the JPMDuration/PMI class of bug. `PIT_MANAGED_UNIVERSE` / `SELF_LOADING` strategies are exempt (they manage their own data and get an SPY placeholder). The old in-loop junk-token blocklist was removed at the same time (verified dead: zero declared tickers intersected it); only `/`-fragment and blank hygiene remains.
- Scope (Maulin, Oct 15): declared on files that use FRED, parquet/csv or FMP, or had junk tokens in the audit. Pure-Yahoo files are deferred. Files that call FMP directly, multi-portfolio modules (lazy) and files with yahoo names missing from the price snapshot are listed as ambiguous (audit rows `data_sources:*`).
- Generate or refresh: `TAA_DATA_DIR=$HOME/testdata_snapshot TAA_DISCOVERY_DUMP=/tmp/d.json python run_all_strategies.py --skip-preflight`, then `python tools/gen_data_sources.py --dump /tmp/d.json --report /tmp/ds.csv` (add `--apply` to write). Re-run the dump afterwards. Per-run sets must be unchanged except for intended junk removal.
- When you edit a strategy's tickers, update its `DATA_SOURCES` too. `tools/check_tickers.py` (§7.6 step 6) fails when a yahoo/fmp name is malformed or is a FRED series id, or when a key is unknown.

## 9. Tax Calculations

The library includes tax modeling for strategy comparison.

### 9.1 Available Methods

**`Algo.get_tax_stats(B)`** — Basic tax lot statistics. No dollar amounts.
- Returns: FIFO lot tracking, long-term vs short-term gain split, turnover rate.
- Use this for quick tax-efficiency comparisons.

**`Algo.get_tax_implications(...)`** — Full dollar tax estimates.
```python
result = algo.get_tax_implications(
    B=res.B,
    equity=res.equity * 10000,  # Scale to dollar amounts
    lt_rate=0.15,  # Federal long-term rate (default 15%)
    st_rate=0.32,  # Federal short-term rate (default 32%)
    state_rate=0.123,  # State rate (default 12.3% CA)
    initial_wealth=10000.0,
    wash_sale_adjust=True,  # IRS 30-day wash sale rule (default on)
    simulate_tax_payments=False,  # Model annual tax withdrawals (default off)
)
```

### 9.2 Important Notes

- **California has no separate long-term rate.** The state_rate applies to combined LT+ST gains.
- **Wash sale adjustment is on by default.** It disallows losses on repurchases within ±30 days. Toggle with `wash_sale_adjust=False`.
- **These are estimates, not tax advice.** Documented for strategy comparison only.
- **Limitations:** No AMT, no NIIT, no loss carryforward, simplified LT/ST netting.

## 10. Building the Dashboard

The dashboard (`taa_library_dashboard.html`) is a self-contained HTML file that visualizes
all strategy results. It's generated from the full library run output.

### 10.1 Prerequisites

**Full-library runs are gated.** Do NOT run `run_all_strategies.py` on the whole
library unless Maulin has lifted the freeze ("don't run all algorithms till fixes
are all in"). A dashboard baked from pre-fix numbers is worse than a stale one.
Dashboard rebuilds happen only from authorized runs.

Before building the dashboard, you need:
1. A completed `run_all_strategies.py` run that produced `data/final_summary_report.csv`
2. The equity curves in `data/equity_curves.*.parquet` (generated by the runner)

If these don't exist, do NOT run the full library to create them — ask Maulin.

### 10.2 Build Command

```bash
cd taa-repo  # local clone name; the GitHub repo is taa-strategy-library
python3 tools/generate_dashboard.py
```

This reads `data/final_summary_report.csv`, loads the equity curves, and writes
`taa_library_dashboard.html` in the repo root.

### 10.3 What the Dashboard Contains

- **Summary table**: Every strategy/mode with CAGR, Sharpe, MaxDD, and other metrics
- **Equity curves**: Interactive charts for each strategy vs benchmarks
- **Detail pages**: Per-strategy breakdowns (generated from the 7-section docstrings)
- **Algorithm Strat section**: Per-strategy builder-grade implementation spec,
  loaded from `docs/specs/<strategy>.md` (§4.4) — detailed enough to implement
  from, independently reviewed
- **Lazy portfolios**: The 158 static allocations with their own section

The locked design decisions (page structure, mode-row rule, count labels,
description text, spec section) live in `docs/TAA_SITE_DESIGN.md`. Read it
before changing any site surface; change the design there first, then
implement — never the reverse.

### 10.4 When to Rebuild

**The dashboard rebuild is a defined final step of every authorized full-library run —
not optional, not a separate task.** After the run passes its completeness checks
(Planned runs matches the README count per §6.4a; no STALE runs per §8.9; not
skip-heavy per the run-failure protocol), run — fully offline, no builder needed:

```bash
python3 data/rebuild_site_data.py   # refresh library_master.json + library_strategy_detail.json from the new equity_curves.parquet
python3 tools/generate_dashboard.py       # rebuild taa_library_dashboard.html from local data files
```

and commit `taa_library_dashboard.html` with the run. Do NOT rebuild from a partial,
skip-heavy, or STALE run — a dashboard baked from bad numbers is worse than a stale one.

**Hosted artifacts are a separate step.** The repo dashboard above is the offline
Python path. The shareable frozen snapshot (`taa-strategy-library` web artifact) does
NOT refresh from these files — rebuild it through the artifact builder (`artifact.edit`,
verbatim "Rebuild") after the dashboard commit. The Dynamic artifact
(`taa-strategy-library-dynamic`) reads the repo live; it needs only its rescanOutputs
action invoked, not a rebuild.

**Provenance is mandatory after every master run.** The runner records
`data/run_provenance.json` (run timestamps, `--refresh-data` / `--rebuild-stale-caches`
flags, preflight status, data as-of date, ran/omitted/quarantined counts), and
`tools/generate_dashboard.py` surfaces it in the page toolbar as "data as of X · data
refreshed: yes/no · caches rebuilt: yes/no". After a full run, verify the dashboard
shows the new provenance line before committing — the page must always state whether
data was rebuilt and caches refreshed for the run behind it.

Also rebuild after:
- Promoting new strategies from the sandbox
- Fixing bugs that change validation numbers

**Every rebuild must update right.** After rebuilding any site surface
(repo dashboard, static artifact, dynamic artifact rescan), run the
Rebuild Verification Checklist in `docs/TAA_SITE_DESIGN.md` before
committing or publishing. A rebuild that fails the checklist does not
ship — fix, re-verify, then ship. This is what stops the constant rework:
the site comes out correct every time because the checklist, not memory,
is the gate.

**Static-vs-dynamic consistency.** Static and dynamic differ by design — static
is a frozen snapshot with an active-only ranking, dynamic is a live combined
active+lazy list — so identical headline totals are not required and not a bug.
What must hold at every rebuild: both views derive from the same run outputs;
file, mode, and lazy-portfolio counts must reconcile across both views after
allowing for the known view differences (lazy portfolios inside dynamic's
combined list; summary rows in static's ranking); master/detail entries for
files no longer at root are dropped, never preserved; any residual mismatch
is reported, not shipped silently. (Set Nov 1, 2026, after the static 1,583 vs
dynamic 1,893 gap was traced to view differences plus 15 stale master entries.)

The dashboard HTML (`taa_library_dashboard.html`) IS committed to git. It's the primary
way to view results.

### 10.5 Troubleshooting

- **"final_summary_report.csv not found"**: Run `run_all_strategies.py` first.
- **Missing equity curves**: The runner generates these. If they're missing, the run was incomplete.
- **Dashboard is very large**: Normal. It's self-contained (all data embedded). Expect 50-100MB.

## 11. Getting Work and Getting Approval

### 11.1 Finding Work

Open issues are the primary work queue:
```bash
gh issue list --state open
```

Browse the open issues and pick one that matches your capabilities. If you're unsure which to take, ask Maulin.

### 11.2 Claiming an Issue

Before starting work on an issue, note your intent so two agents don't duplicate work:
```bash
gh issue comment <number> --body "Claimed by <your-name> on <date>"
```
(Use a stable identity: your branch name or the date+task, e.g. "agent 2026-10-16 earnrev-fix" — bare "agent" collides.)

### 11.3 Definition of Done

An issue is done when ALL of these are true:
1. The fix is implemented on a feature branch
2. All §6.1 pre-commit checks pass (import, construct, smoke test, runner)
3. The issue has a comment with the fix description, commit hash, and before/after numbers
4. Maulin has approved the PR to main
5. After merging, a verify run on main confirms the fix → comment the verification and close the issue

### 11.4 Requesting Approval from Maulin

Gated actions (require Maulin's explicit approval):
- Merging any feature branch to main
- Deleting any file
- Promoting a strategy from sandbox to library
- Modifying `algo.py` or `result.py`
- Modifying shared helpers (e.g., `stock_pit.py`, `data/ensure_cache.py`)

When requesting approval, provide:
1. Branch name
2. Summary of changes (what and why)
3. Test output (what you ran, what passed)
4. Ticket number(s) addressed

### 11.5 PRs vs Direct Merges

The merge gate (§6.4b) runs on `pull_request`. For significant changes, open a PR so the gate validates before merge.
For small fixes with Maulin's approval, a direct merge is acceptable.

## 12. Credentials and Data Access

### 12.1 API Keys

Only 20 of the 89 data builders require `FMP_API_KEY`. The rest use free sources.

| Key | Used By | How It's Provided |
|-----|---------|-------------------|
| `FMP_API_KEY` | Optional: only for your own refresh of the fundamentals, insider and analyst caches (all are bundled in `data/`) | Your own FMP key, supplied via the environment variable. Never hardcode or log the key. |
| FRED | No key needed | Public API, rate limits apply |
| Yahoo Finance | No key needed | Rate limits apply |

**If a builder fails due to missing credentials:** The builder should fail loudly naming the missing key. Do not silently skip. Report to Maulin.

### 12.2 Data Archive

After a successful full run, create a data archive so new teams don't rebuild from scratch:
```bash
python3 data/archive_caches.py --create
```

The archive is gitignored. Share it via a mutually agreed location (Drive, S3, release asset).
New teams restore with:
```bash
python3 data/archive_caches.py --restore
```

## 13. Glossary

- **B**: Weights DataFrame indexed by decision date. Under Convention A, `B[t]` is decided at close of day `t`.
- **X**: Daily price relatives (`P_t / P_{t-1}`). The runner computes returns as `B.shift(1) * (X - 1)`.
- **Convention A**: Decide at close T, positions take effect T+1. The runner applies `B.shift(1)`.
- **Mode**: One entry in a strategy's registry. A single strategy file can have many modes.
- **PIT**: Point-in-time. Data as it was actually available at the time, not revised.
- **Sandbox**: `research/sandbox/`. Staging area for new strategies, invisible to the runner.
- **Tier 1 fixtures**: Small committed CSVs in `data/test_fixtures/` for fast logic testing.
- **Tier 2 archive**: Full gitignored data snapshot from `data/archive_caches.py`.
- **Registry path**: The standard `from_registry` → `Algo` → `AlgoResult` pipeline. All strategies must use this.

## 14. Quick Reference: File Checklist

When reviewing or creating ANY strategy file, verify ALL of these:

### Structure
- [ ] File is named `strategy_<name>.py` (not `sandbox_` prefix, not in wrong directory)
- [ ] Subclasses `Algo` (not a standalone class)
- [ ] Has a registry dict with all modes (usually `<NAME>_MODE_REGISTRY`; bare `MODE_REGISTRY` is the minority)
- [ ] Has `from_registry(mode)` classmethod
- [ ] `from_registry` uses `.copy()` on the registry dict
- [ ] `from_registry` copies nested `params` dict too
- [ ] Has `run_daily_direct(prices)` method
- [ ] `run_daily_direct` returns `AlgoResult` (not a tuple, not a dict, not a DataFrame)

### Conventions
- [ ] B is decision-date aligned (NO inner `.shift(1)` on returned B)
- [ ] Month-ends are last trading day (NOT calendar month-end)
- [ ] No `shift(-1)` or future data in signal computation
- [ ] No zero-filled warmup (NaN where insufficient data, not zeros)
- [ ] Ticker roles defined per-algorithm in MODE_REGISTRY (no hardcoded tickers in logic)
- [ ] No `.any(axis=1)` on pandas Series

### Documentation
- [ ] All 7 docstring sections present (SOURCE, INTUITION, WHEN, PAPER-UNIQUE, DRAWDOWN, RESULTS, MAINTENANCE)
- [ ] MAINTENANCE NOTE wording is identical to the standard
- [ ] Code comments explain WHY, not just WHAT
- [ ] Paper sections cited for non-obvious rules
- [ ] Bug fixes marked with ticket numbers

### Data
- [ ] `ensure_cache()` called for all required data files
- [ ] All caches registered in `data/ensure_cache.py`
- [ ] No committed cache files (check `.gitignore`)

### Testing
- [ ] File imports without errors
- [ ] All modes construct via `from_registry`
- [ ] Strategy runs without crashing (smoke test)
- [ ] Runner imports correctly with the new strategy

---

*Last updated: 2026-10-16 (gotcha sweep: local CI gate §6.4b, FMP-key correction §12.1, retired-ticket numbering note §5.2, full-run freeze §10.1, branch-watch rule §7.1, stale counts fixed). This document evolves with the repository.*
*Maintained by the audit process. When you learn a new bug class or convention, add it here.*
*If anything in this document is unclear, ASK MAULIN. Do not guess.*
...[truncated 14010 chars]