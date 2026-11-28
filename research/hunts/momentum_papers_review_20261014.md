# Momentum Papers Review — October 14, 2026

## Overview

Reviewed 4 momentum papers for buildable trading strategies. Built 2 new
strategy files (7 modes total). 2 papers assessed as not buildable.

---

## Paper 1: Li & Liu — "Optimal Dynamic Momentum Strategies"

**File:** `Liu_Paper_MomentumStrategies.pdf` (repo root)
**Authors:** Kai Li (Macquarie) & Jun Liu (UCSD)
**Type:** Theoretical

**Core idea:** Derives the mathematically optimal dynamic portfolio weight for
a momentum asset in continuous time. The optimal weight has two components:
1. Myopic mean-variance component (based on momentum = equally-weighted
   average of historical returns)
2. Intertemporal hedging component (based on a path-dependent weighted
   average where recent returns get higher weights)

Key insight: for a given level of momentum, optimal weights have a wide
distribution depending on the price path — investors may short on rebound
paths but leverage on hump-shaped paths.

**Buildable? NO.**
- Purely theoretical: no empirical implementation, no parameter values,
  no backtest results
- Requires estimating momentum parameters (α, τ, μ, σ) and risk aversion γ
- Formulas require continuous-time stochastic calculus; no discrete-time
  trading rules provided
- This is a mathematical contribution, not an implementable strategy

**Action:** None. Documented here for reference.

---

## Paper 2: Mattei (2018) — "Enhanced Portfolio Performance Using a Momentum Approach to Annual Rebalancing"

**File:** `ijfs-06-00015.pdf` (repo root)
**Author:** Michael D. Mattei (Bellarmine University)
**Journal:** International Journal of Financial Studies, 6, 15
**Type:** Empirical, fully specified

**Core strategy:**
- Universe: 8 asset classes (Commodities, US Bonds, Global Bonds,
  International Stocks, Large Cap Growth, Large Cap Value, REITs,
  Small/Mid Cap)
- At each year-end, rank by prior-calendar-year total return
- Invest equal-weight in selected classes, hold for 1 year, rebalance annually
- Modes:
  - **Top 4** (ranks 1-4): original "100% Momentum" from Mattei & Mattei (2016)
  - **Top 6** (ranks 1-6): the paper's improvement — more diversified
  - **Middle 6** (ranks 2-7): excludes both extremes
  - **Bottom 6** (ranks 3-8): contrarian tilt (comparison leg)

**Published results (1992-2011, no costs):**
| Strategy | Mean ROI | Std Dev | Sharpe |
|----------|----------|---------|--------|
| Buy & Hold | 8.60% | 13.38% | 0.00 |
| Fixed Annual Rebal | 8.92% | 12.03% | 0.03 |
| 100% Momentum (Top 4) | 9.36% | 11.90% | 0.06 |
| 100% Contrarian | 8.48% | 13.78% | -0.01 |

Paper Table 2: Top 6 and Middle 6 beat ALL approaches 1992-2011 on ending
value with better Sharpe than Top 4. Validated on 2012-2016 holdout.

**Buildable? YES.** Fully specified rules, clear universe, published numbers.

**Built:** `strategy_mattei_mom.py` — 4 modes
- `mattei_top4`, `mattei_top6`, `mattei_middle6`, `mattei_bottom6`
- ETF proxies: DBC, AGG, BNDX, VEA, IWF, IWD, VNQ, IJR
- Annual signals, next-open execution, NaN-init (no zero-fill)
- 7-section docstring, MODE_REGISTRY, per-algo ticker roles

**Status:** Imports clean, instantiates correctly. Full backtest pending
runner integration.

---

## Paper 3: Chitsiripanich et al. (2024) — "Smoothing Out Momentum and Reversal"

**File:** `ssrn-4955388.pdf` (repo root)
**Authors:** Soros Chitsiripanich, Marc Paolella (Zurich), Pawel Polak,
Patrick Walker (Stony Brook/OLZ AG)
**Type:** Methodological

**Core idea:** Path-dependent constraints within a sequential portfolio
optimization framework to reduce turnover in daily-rebalanced momentum and
reversal strategies. Classifies assets by "attractiveness" from signal vs
rebalancing perspectives. Reduces turnover 95-99%, cuts max drawdown from
76-99% to 22-49%, improves risk-adjusted net returns 38-149%.

**Buildable? NO (as a standalone strategy).**
- This is an optimization framework for improving EXISTING momentum
  strategies, not a new strategy with specific rules
- Requires complex sequential portfolio optimization (not simple signals)
- No specific thresholds, lookbacks, or sorting rules provided
- The "strategy" is a turnover-management overlay, not a signal generator

**Action:** None. The turnover-reduction insight is valuable but not
implementable as a standalone `strategy_*.py` file. Could inform future
work on reducing turnover in existing momentum strategies.

---

## Paper 4: Calluzzo, Moneta & Topaloglu (2026) — "Momentum at Long Holding Periods"

**File:** `docs/literature/ssrn-5199701.pdf`
**Authors:** Paul Calluzzo (Queen's), Fabio Moneta (Ottawa), Selim Topaloglu (Queen's)
**Type:** Empirical, implementable

**Core insight:** The standard 12-2 momentum definition excludes month t-1
(due to short-term reversal). This means next month's momentum ranks are
predictable TODAY — 11-1 ranks correlate 0.94 with next month's 12-2 ranks.
So: form on 11-1 (months t-11 to t-1) and hold for 6 months instead of
forming on 12-2 and holding 1 month.

**Published results:**
- Monthly 12-2: 15.52% gross at 939% annual turnover
- 12-2 with 6-month hold: 10.72% (return decays)
- 11-1 with 6-month hold: 12.63% (beats 12-2 by 1.91pp, significant)
- Net of costs: +5pp annual improvement over monthly 12-2

**Buildable? YES.** Clear formation rule (11-1 vs 12-2), clear holding
periods, published comparison numbers.

**Built:** `strategy_calluzzo_mom.py` — 3 modes
- `calluzzo_11_1_6m`: 11-1 formation, 6-month hold (paper's headline)
- `calluzzo_11_1_3m`: 11-1 formation, 3-month hold (intermediate)
- `calluzzo_12_2_1m`: 12-2 formation, 1-month hold (benchmark)
- Implementation: overlapping sleeves (1/6 or 1/3 rotated monthly),
  top tercile long-only, 9-ETF universe
- Deviation: paper uses CRSP stocks long-short; we use ETFs long-only

**Status:** Imports clean, instantiates correctly. Full backtest pending
runner integration.

---

## Summary

| Paper | Buildable | Built | Modes |
|-------|-----------|-------|-------|
| Li & Liu (theoretical) | No | — | — |
| Mattei (2018) | Yes | `strategy_mattei_mom.py` | 4 |
| Chitsiripanich et al. (2024) | No | — | — |
| Calluzzo et al. (2026) | Yes | `strategy_calluzzo_mom.py` | 3 |

**Total:** 2 new files, 7 new modes, 7 new paper-map rows.

**Files:**
- `strategy_mattei_mom.py`
- `strategy_calluzzo_mom.py`
- `data/paper_algorithm_map.csv` (933 → 940 rows)
- `research/momentum_papers_review_20261014.md` (this file)

**Note:** The 4 PDF files are at repo root (not in docs/literature/).
Consider moving them to docs/literature/ for consistency.
