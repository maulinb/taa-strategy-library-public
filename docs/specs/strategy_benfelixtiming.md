# Implementation Spec — Ben Felix Model Portfolio Timing (PortfolioDB)

**File:** `strategy_benfelixtiming.py` (class `BenFelixTiming`)
**Source:** Ben Felix (PWL Capital) (2025), "Ben Felix Model Portfolio
(factor framework); timing overlay via PortfolioDB".
https://www.portfoliodb.com/portfolios/ben-felix-model-portfolio-timing
**Replication status:** VERIFIED replication.
**Spec scope:** the single registry mode.

## 1. Modes

| Mode | Sleeves (target weights) | SMA | Cash |
|---|---|---|---|
| `benfelix_timing` | SPY 30%, VTI 30%, EFA 16%, IWN 10%, EEM 8%, AVDV 6% | 10-month | BIL |

`sma_months=10`. Label: "Ben Felix Model Portfolio — Timing (10M SMA
overlay)". The sleeve targets are keyed by role
(us_large/us_total/eafe/us_small/em/intl_scv) and resolved to tickers via
the registry `tickers` dict.

## 2. Universe (exact tickers and roles)

| Role | Ticker |
|---|---|
| us_large (30%) | SPY |
| us_total (30%) | VTI |
| eafe (16%) | EFA |
| us_small (10%) | IWN |
| em (8%) | EEM |
| intl_scv (6%) | AVDV |
| cash | BIL |

## 3. Data inputs & point-in-time timing

- Daily adjusted closes of the 7 tickers.
- Monthly closes = last trading day of each calendar month (groupby
  Period("M").tail(1) — trading-day labels).
- 10-month SMA = `rolling(10).mean()` on monthly closes (Faber convention;
  default min_periods=10, so 10 valid month-ends required). PIT by
  construction.

## 4. Signal computation (per month-end date)

For each sleeve asset a with target weight w:
- if SMA_10(a) is not NaN **and** `price_m[a] > SMA_10(a)` (strict) → hold
  sleeve at target weight w.
- else → that sleeve's weight w is moved to BIL (added to the cash row).

Weights sum to exactly 1.0 every month (asserted to 1e-10; violation is a
hard `RuntimeError`).

## 5. Portfolio construction

- Each sleeve independently timed: 0% or 100% of its target weight, with
  the remainder in BIL. Portfolio holds 0–6 sleeves at any time; the rest
  is BIL.
- Monthly rebalance. Long-only, no leverage.

## 6. Tie-breaking/edge cases

| Decision | Rule |
|---|---|
| Price exactly equals the 10M SMA | Strict `>` → goes to cash |
| SMA NaN (fewer than 10 month-ends) | Sleeve → cash |
| Price NaN | Comparison false → sleeve → cash |

## 7. Gates/filters

The 10M SMA per sleeve IS the filter (absolute trend gate per sleeve,
not a portfolio-level gate).

## 8. Warmup/validity/start of track record + PANEL CONTRACT declaration

- `compute_valid_start_date`: requires `sma_months + 2 = 12` months × 21 ≈
  252 daily observations per asset; start = the max over assets of the
  252nd valid daily observation. **AVDV binds** (inception Sep 2019).
- Monthly weights need 10 valid month-ends per asset for the SMA.
- Reference track record starts **2020-09-11**.
- `run(S)`: strips the panel to the first date with all 7 tickers valid
  (`strip_until_all_tickers_valid`), then `run_daily_direct`.
- **Panel contract:** DEFAULT (runner trims to common valid period). The
  class re-strips internally to the same date, so the runner pre-trim is
  benign: the track-record start is bound by AVDV's inception + the 10M
  SMA warmup either way — no usable warmup history is destroyed.

## 9. Rebalance schedule & execution timing

- Monthly. `run_daily_direct`: monthly weights are reindexed onto the
  daily index from `start_date` with forward-fill and NO pre-shift
  (Convention A — `B_d[t]` = weights decided at close t; the 2026-10-13
  audit fix removed the old `.ffill().shift(1)`, which had stacked with
  the runner's shift into a two-day stale signal). The shared runner's
  `B.shift(1)` applies the one-day execution lag.
- Daily weights asserted to sum to 1.0 on active rows.

## 10. Worked example

At month-end T: SPY close 450, SMA10(SPY) = 430 → 450 > 430: hold SPY 30%.
VTI close 280, SMA10 = 285 → below: VTI's 30% → BIL. EFA above → 16%; IWN
below → 10% → BIL; EEM above → 8%; AVDV above → 6%.
Weights: SPY 30%, EFA 16%, EEM 8%, AVDV 6%, BIL 40% (30+10). Sum = 100%.
Effective the next trading day, held all month.

## 11. Reference results

Oct 17, 2026 full-library run (`data/final_summary_report.csv`), daily,
2020-09-11 → 2026-10-16:

| Mode | CAGR | Sharpe | MaxDD |
|---|---|---|---|
| `benfelix_timing` | 11.67% | 1.03 | −17.86% |

The file's docstring cites the pre-fix validation 11.93% / 1.04 / −19.8%
(2020-09-24 → 2026-10-08) — that predates the 2026-10-13 double-shift fix;
the table above (single-shift, Convention A) is canonical. PortfolioDB
reference: 9.42% / 0.50 / −16.8% over 31y; trailing 1Y +21.0% vs ours
+20.0% (within 1pp).

## 12. Known deviations

None material. 10M SMA on month-end closes (Faber convention); verified
daily-SMA210 gives identical signals. 2026-10-13 audit fix: removed the
in-code `.ffill().shift(1)`; `B_d[t]` now carries the signal decided at
close t and the runner's `B.shift(1)` applies the one-day execution lag
(previously double-shifted).

## 13. Pseudocode

```
INPUT: daily closes for SPY, VTI, EFA, IWN, EEM, AVDV, BIL
S = strip_until_all_tickers_valid(S)          # AVDV inception binds
prices_m = last trading day of each calendar month
sma10 = prices_m[funds].rolling(10).mean()
for each month-end date:
    row = zeros
    for (a, w) in sleeves:                     # w = target weight
        if notna(sma10[a]) and prices_m[a] > sma10[a]: row[a] = w
        else: row[BIL] += w
    assert sum(row) == 1.0
start = max over assets of (252nd valid daily obs)
B_d = monthly weights reindexed/ffill onto daily index from start  # Convention A
RETURN AlgoResult(X_d, B_d)   # runner applies B.shift(1)
```
