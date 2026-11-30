# Algorithm Strat: Carter "The 12% Solution" 2026 update (carter12_2026)

## Source

- David Alan Carter, *The 12% Solution* (CreateSpace, Sep 2017) — the
  original rule, already in the library as `strategy_carter12.py`.
- Carter 2026 revision, as published by BestFolio: "New variant of
  The 12% Solution (Carter) — The 12% Solution (2026 update),
  Published Nov 1, 2026 · Pro" (bestfolio.app/strategies, free index
  snippet). Carter himself announced a revision effective November
  2026 on his Trendline Profits article (October 2026 update), but
  the revised tickers and numbers are NOT public there — the
  Members Page holds them. BestFolio's free snippet is therefore
  the only public statement of the revised rule.
- Replication status: LABELED VARIANT. There are NO published
  numbers to validate against (BestFolio Pro page paywalled).
  Numbers below are the builder's own measurements, not a
  replication claim.

## Universe and data

- Price source: `data/taa_prices.csv`, Yahoo adjusted closes
  (total return), read directly (no `ensure_cache` call — same
  pattern as the original `strategy_carter12.py`).
- Candidates, by role (per-algorithm ticker roles, from the mode
  registry — logic never uses ticker literals):

  | Role | Ticker | Sleeve |
  | --- | --- | --- |
  | equity1 | SPY | Equity |
  | equity2 | QQQ | Equity |
  | equity3 | MDY | Equity |
  | hedge1 | BIL | Hedge |
  | hedge2 | JNK | Hedge |
  | hedge3 | TLT | Hedge |
  | hedge4 | USDU | Hedge |
  | cash | SHY | Cash parking (equity leg only) |

- IWM is REMOVED from the equity sleeve versus the 2017 book rule
  (which had SPY/QQQ/IWM/MDY). The hedge sleeve widens from
  TLT/JNK to BIL/JNK/TLT/USDU.
- First tradeable signal: Mar 31, 2014, forced by USDU's Dec 2013
  inception. No proxy is substituted for pre-2014 months.

## Signal computation

1. Take the daily panel, keep trading days only
   (`dayofweek < 5`), drop all-NaN rows. (Weekend/holiday rows
   must not enter the month-end selection.)
2. Month-ends are the last row of each calendar month in that
   cleaned panel (`groupby(period("M")).tail(1)`).
3. 3-month momentum at month-end M, per candidate:
   `mom = P[M] / P[M-3] - 1`, on month-end closes, point-in-time
   only (calendar months, not 63 trading days — materially
   identical, monthly cadence matches the monthly rebalance).
4. A month with any missing momentum (equity, hedge, or SHY cash
   benchmark) gets NO weights (no zero-filling through warmup).
   A missing SHY momentum is not treated as a false cash trigger.
   An incomplete signal month after the first valid signal remains
   explicitly uninvested; prior-month weights are not carried through
   that gap. Allocations resume when all required momentum inputs
   are valid again.

## Portfolio construction

- Equity leg, 60%: the single equity ETF with the highest 3-month
  momentum — winner-take-all. Exception (cash trigger): if NONE
  of SPY/QQQ/MDY outperform SHY's 3-month momentum ("cash wins"),
  the 60% goes to SHY instead. This is the snippet's phrasing
  plus the book summary's phrasing; it is a RELATIVE condition,
  not "all three negative". The code also computes the absolute
  alternative (all three negative) as a diagnostic only; the two
  phrasings disagree in only 4 of 152 signal months.
- Hedge leg, 40%: the TWO hedge ETFs with the highest 3-month
  momentum, 20% each. No cash trigger on the hedge leg (BIL is
  itself cash-like).
- Weights always sum to 1.0 when active (a RuntimeError is raised
  in code on violation). A month with missing momentum carries
  explicit 0 weights, not prior holdings: before the first active
  month weights are 0, and a gap month after the first signal
  also holds 0 (zero return that month) until the next signal.
  Daily weights are forward-filled from the monthly signal rows
  between month-end decision dates; explicit zero-weight gap months
  remain zero rather than inheriting stale holdings.
- Costs: 2 bps on traded value (one-way turnover / 2 convention
  in code: `turnover = B_s.diff().abs().sum(axis=1) / 2`).
  This cost assumption is the builder's, carried over from the
  original file; BestFolio's cost treatment is unknown.

## Rebalance schedule and execution timing

- Signals on the last tradable day of each month; positions held
  until the next month's signal.
- Convention A: `B` holds the weights DECIDED at each month-end
  close, unshifted. The single execution lag is applied once in
  returns: positions decided at month-end close earn returns
  from the next trading day (`B_d.shift(1)` in
  `run_daily_direct`). No double-shifting anywhere.

## Panel contract

- The strategy is self-loading: when called with
  `prices_daily=None`, `run_daily_direct` reads
  `data/taa_prices.csv` itself via `_load_prices` (a panel passed
  in is used as-is) and computes monthly weights from the full
  daily panel BEFORE trimming the panel to the first active
  signal.
- The runner path is the same as the original
  `strategy_carter12.py` (standard `Algo` subclass,
  `run_daily_direct` returning an `AlgoResult` with `.B` and
  `.X`); the runner must not pre-trim the panel to a common
  valid period before the strategy computes its signals.

## Per-mode parameter table

| Mode | Equity | Hedge | Cash trigger | Costs | First signal |
| --- | --- | --- | --- | --- | --- |
| `carter12_2026` | 60% top-1 of SPY/QQQ/MDY by 3m momentum | 40% top-2 of BIL/JNK/TLT/USDU by 3m momentum, 20% each | SHY if none of the three beats SHY on 3m momentum | 2 bps | 2014-03-31 |

There is exactly one mode. No other mode configs exist.

## Measured results (builder's own, NOT published)

- Variant, 2014-03-31 → 2026-10-30: **9.98% CAGR / 1.03 Sharpe /
  −14.03% MaxDD**.
- SPY, same window: 13.63% / 0.83 / −33.72%.
- Old rule, same window: 9.51% / 0.86 / −20.48% — the variant
  beats the old rule on all three metrics over this window.
- Worst drawdown episode (observed): Nov 2021 – Mar 2023,
  −14.03%, 2022 inflation/rate-shock bear; see the file's
  DRAWDOWN ANATOMY section for the full episode list.

## Differences from the 2017 book rule

- Equity universe 4 → 3 (IWM removed).
- Hedge universe 2 → 4 (BIL and USDU added), top-1 → top-2.
- Cash-trigger phrasing: relative (vs SHY) in this variant;
  the old root file used the absolute phrasing (all negative).
- The 60/40 split is inferred, not restated in the snippet:
  the snippet states the hedge leg as 20% each (two picks =
  40%), so the equity leg is the remaining 60%, matching the
  book's 60/40 structure.

## Maintenance

- Any change to logic, thresholds, universe, rebalance, or data
  MUST update this spec, the file's 7-section docstring, and
  the paper-map row together. Stale docs are worse than no docs.
