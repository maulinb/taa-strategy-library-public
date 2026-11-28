# Positivity / long-lasting momentum — builder-grade spec

Status: sandbox only, HONEST NEGATIVE on the proxy universe (validation
run 2026-10-26). Chen, Jingjing & Jiang, George J. & Liu, Chenye &
Zhu, Dongming, "Positivity and long-lasting momentum", Journal of
Empirical Finance 87 (2026), art. 101694, DOI
10.1016/j.jempfin.2026.101694. Sandbox build:
`research/sandbox/sandbox_strategy_positivitymom.py` (modes `pos12_h3`,
`pos12_h6`, `pos12_h12`, `pos12_h36`, `pos12_h60`, `pos6_h12`,
`pos3_h12`). Literature capture:
`docs/literature/web/positivity-long-lasting-momentum/`.
Promotion recommendation: HOLD — do not promote; see verdict below.

## Universe and data

- Paper's universe (VERIFIED): CRSP common stocks on NYSE/AMEX/NASDAQ,
  delisting-adjusted (Shumway 1997), factors from Kenneth French's data
  library. Sample period NOT stated in the readable excerpts.
- Build's universe (LABELED PROXY): the repo's point-in-time S&P 500
  panel — `data/sp500_prices.parquet` (current members, 1995→) overlaid
  with `data/sp500_pit_prices.parquet` (removed members, 2021→) via
  `taa_common.loaders.main_plus_pit_panel`, restricted at each signal
  month to index members as of that month (`data/membership/sp500.csv`,
  `date_added` / `date_removed`). Large-cap only: the paper's high-POS
  stocks are "young small-medium firms", which this proxy excludes.
- Backtest window 2022-01 → 2026-09 (57 holding months). First signal
  month 2021-12: the PIT panel is complete only from 2021, so earlier
  signal months would be survivor-only. ~506 members / ~501 eligible
  per signal month.
- Prices are split-adjusted closes, NOT dividend-adjusted (FMP EOD):
  a dividend ex-date counts as a negative-return day in POS (one day
  per quarter per payer; small, disclosed bias).
- A stock enters a month's sort only with daily returns on >= 80% of
  the formation window's trading days (no zero-filling).

## Signal and rules

- POS: percentage of trading days with non-negative returns over the
  formation window. Formation windows (paper's notation, sort at end
  of month t-1, holding from month t): months t-k to t-2 for k = 3, 6,
  12 — i.e. for signal month m, calendar months [m-k+1, m-1] (k-1
  months; the standard Jegadeesh-Titman 12-1 convention).
- Sort: each month, stocks sorted into quintiles on POS. Breakpoints
  at the 20/40/60/80 percentiles of the available cross-section; a
  stock is assigned by its POS value vs the breakpoints (ties at a
  breakpoint fall in the lower group). The paper's breakpoint
  convention is not verifiable from the readable excerpts; a
  rank-based equal-count quintile diagnostic gives the same verdict
  (see Validation).
- Portfolios: long the top-POS quintile, short the bottom-POS
  quintile, equal-weight within each quintile. Overlapping cohorts
  (Jegadeesh-Titman): each month one new cohort is formed and held
  for h months (h = 3, 6, 12, 36, 60); the strategy return in a month
  is the equal average of the live cohorts' returns that month.
  Cohorts are buy-and-hold (weights drift with returns; only the
  expiring cohort is replaced each month), per the paper's own words.
- Execution: weights decided at month-end m earn the return of month
  m+1 (repo Convention A). No weights are emitted for months without
  sufficient data (no zero-filling through the warmup). First holding
  month 2022-01.
- Costs: none in the paper, none in the build. Delisting: the paper
  uses Shumway-adjusted returns; the repo panel has none, so a stock
  that disappears mid-holding is dropped from its cohort with weights
  renormalised over survivors (mild survivorship tilt, disclosed).

## Per-mode parameter tables

| Mode | Formation k (months) | Holding h (months) | Published FF5 alpha (%/mo) | Measured FF5 alpha (%/mo) | Gap (pp) |
|---|---|---|---|---|---|
| pos12_h3 | 12 | 3 | 0.90 | +0.02 (t +0.05) | -0.88 |
| pos12_h6 | 12 | 6 | 0.86 | -0.05 (t -0.12) | -0.91 |
| pos12_h12 | 12 | 12 | 0.75 | -0.13 (t -0.34) | -0.88 |
| pos12_h36 | 12 | 36 | 0.52 | -0.36 (t_nw -2.97) | -0.88 |
| pos12_h60 | 12 | 60 | 0.36 | -0.31 (t_nw -2.91) | -0.67 |
| pos6_h12 | 6 | 12 | n/a (not in verified excerpts) | -0.10 (t -0.27) | — |
| pos3_h12 | 3 | 12 | n/a (not in verified excerpts) | -0.18 (t -0.64) | — |

- All modes share: quintile sort, equal-weight legs, overlapping
  buy-and-hold cohorts, 80% formation-coverage rule, PIT S&P 500
  proxy universe, 2022-01 → 2026-09 window.
- pos12_h60 caveat: the 58-month window is shorter than the 60-month
  hold, so no cohort ever completes 60 months; its alpha is the
  average of partially-aged cohorts only (D7 in the strategy file).

## Validation

- FF5 alpha: OLS of (spread − RF) on Mkt-RF/SMB/HML/RMW/CMA from
  `data/french_ff5_monthly.parquet`, n=56 months; Newey-West t with
  Bartlett lag = holding months.
- Long-only top-quintile leg: CAGR 9.72% (h3) / 9.64% (h6) / 8.73%
  (h12) / 6.31% (h36) / 6.41% (h60) / 9.18% (pos6_h12) / 9.66%
  (pos3_h12); Sharpe 0.48–0.68; MaxDD −13.90% to −17.01% (worst
  episode peak 2022-03-31 → trough 2022-09-30, the 2022 rate-shock
  bear).
- Worst spread months (pos12_h12): Jan 2023 −8.87%, Jan 2022 −8.47%,
  Dec 2023 −5.20%. January spread mean −2.73%/mo over 5 Januarys —
  REVERSED vs the paper's positive-January claim.
- Rank-based equal-count quintile diagnostic: alphas +0.10 (h3),
  −0.07 (h12), −0.33 (h36) %/mo — same conclusion; verdict is robust
  to the breakpoint convention.
- Manual check: AAPL POS over Jan–Nov 2021 = 0.5391 on 230 valid
  trading days, verified by hand.
- Corrigendum: JEF 88 (2026), DOI 10.1016/j.jempfin.2026.101744 —
  content unverified (no abstract, paywalled). If it changes the POS
  definition, this spec and the build must be updated and re-validated.

## Verdict

HONEST NEGATIVE on the proxy universe. Published FF5 alphas do not
replicate in the PIT S&P 500 over 2022–2026: measured alphas are
~0.9pp below published at every holding and significantly negative at
36/60-month holds. The raw top-minus-bottom return is positive at
short holds but is fully explained by FF5 factor loadings (R²
0.17–0.34) — in large caps POS behaves as a value proxy, not an
independent alpha. This falsifies the large-cap proxy implementation,
not the paper itself: the effect, if real, lives in the young
small-medium firms the proxy excludes, and the 57-month window is a
single regime. Promotion: HOLD. Revisit only if a broader
(small-cap-inclusive) universe becomes available.
