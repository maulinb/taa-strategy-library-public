# Implementation Spec — Adaptive Asset Allocation with Cash Filter (AAA Cash Filter)

**File:** `strategy_aaacashfilter.py` (class `AAACashFilter`)
**Source:** PortfoliosLab, "Adaptive Asset Allocation with Cash Filter"
(standing tool page, NOT a dated publication — no paper, no author, no
publication year to cite; page last updated Oct 30, 2026, read in full
2026-10-30).
https://portfolioslab.com/portfolio/adaptive-asset-allocation-cash-filter
**Replication status:** LABELED RECONSTRUCTION of a fully specified
practitioner rule as stated on the page. The ranking, selection,
cash-filter and rebalancing rules are stated exactly on the page; the
min-volatility implementation details it leaves open are inferences,
labeled D1–D3 in the file docstring — they are not PortfoliosLab's
words.
**Spec scope:** the two `_ext` modes built Nov 25, 2026 (batch D1).
The original modes (`aaacashfilter`, `aaacashfilter_survivors`) have
no spec file of their own; this spec covers the `_ext` modes only and
references the originals' rule where the `_ext` modes inherit it.

## 1. Modes

| Mode | Rule | Cash |
|---|---|---|
| `aaacashfilter_ext` | Same as `aaacashfilter`: rank 9 ETFs by 6m total return, hold top 5, drop non-positive picks to cash, min-volatility weights over trailing 3m | TBILL (DTB3-accrued) |
| `aaacashfilter_survivors_ext` | Same as `aaacashfilter_survivors`: survivors-only sensitivity variant of the above | TBILL (DTB3-accrued) |

## 2. Universe (exact tickers and roles)

Funds (both modes): SPY, QQQ, IWM, IYR, EFA, EEM, GLD, DBC, TLT.
Cash: TBILL in the `_ext` modes (BIL in the originals). No other
assets. The traded tickers list is exactly the 9 funds + the cash leg.

## 3. Signal computation (per month-end)

- **Momentum:** 6-month total return (126 trading days) per fund.
- **Selection:** top 5 by momentum; any top-5 pick whose 6-month
  return is not positive is dropped and its share moves to cash.
- **Weights:** the remaining picks are weighted to minimize volatility
  over the trailing 3 months (63 trading days of daily returns).
- **Cash filter:** the cash leg receives the dropped picks' share
  (up to 100% in stress months).
- Monthly rebalancing; positions applied to the next month
  (Convention A, no lookahead).

## 4. Cash leg (the `_ext` difference)

The cash leg is TBILL, the synthetic DTB3-accrued T-bill series
(FRED DTB3, monthly rate accrued at the prior month-end rate, spread
geometrically over the month's trading days — the `strategy_ivy.py`
pattern; DTB3 in `data/fred_cache.csv` covers 1954-01-04→2026-11-06).
TBILL earns 1.52%/yr vs BIL 1.41%/yr over 2007-05-30→2026-11-23
(gross). The runner's panel never contains TBILL; `run_daily_direct`
injects it at the top (covering `_compute_monthly_weights` and
`compute_valid_start_date`). `run()` strips on the mode's own
investable set only — the runner may hand extra columns (e.g. BIL,
kept by row-scoped panel prep), and stripping on those would re-bind
the `_ext` to BIL inception. This is what the D1 trial caught: the
first trial run graded both `_ext` modes from 2007-11-30 (the
original's start) because `run()` stripped on the handed BIL column;
after the fix both grade from 2006-08-31.

## 5. Warmup, validity, and start of track record

`compute_valid_start_date` requires 131 trading days of history
(max(126, 63) + 5) for every investable asset. DBC binds: first valid
2006-02-06 + 131 trading days → first weights 2006-08-31.

**Honest start (corrected from the build list):** 2006-08-31, not
2005-05-31. The build-list date assumed a DBC→PCRIX swap, which is
NOT in D1 scope (cash-only); DBC stays DBC and binds via
`compute_valid_start_date`.

## 6. Reference results (FILE_FILTER trial, Nov 25, 2026)

Total-return legs, CAGR / Sharpe / MaxDD-daily / MaxDD-monthly, from
the trial grading output (55 ran, 0 omitted):

| Mode | Full window | Overlap window 2007-11-30→2026-11-23 |
|---|---|---|
| `aaacashfilter_ext` | 11.36% / 1.05 / −21.71% / −13.94%, 2006-08-31→2026-11-23 | 10.84% / −21.71% / −13.94% vs original 10.81% / −21.71% / −13.89% (+0.03pp) |
| `aaacashfilter_survivors_ext` | 12.40% / 1.00 / −22.46% / −18.31%, 2006-08-31→2026-11-23 | 11.94% / −22.46% / −18.31% vs original 11.92% / −22.46% / −18.31% (+0.01pp) |

The overlap reproduces the originals to the digit — the cash swap is
a pure yield residual. The `_ext` note in the file docstring
supersedes D3 for the `_ext` modes only.

## 7. Maintenance

Modifying this strategy's logic, thresholds, universe, rebalance
cadence, cost handling or data sources MUST update, in the same
change: this spec, the file's 7-section docstring, the CI test if any
asserted number moves, and the paper-map rows' `results_comparison`
if the validation story changes. Stale docs are worse than no docs —
mark "needs review" rather than leaving wrong numbers.
