# Implementation Spec — Alpha Architect HIDE (High Inflation and Deflation ETF) Reconstruction

**File:** `strategy_aahide.py` (class `AAHide`)
**Source:** Alpha Architect (Empirical Finance LLC), "Alpha Architect High
Inflation and Deflation ETF (HIDE)" — fund launched Nov 15/17, 2022;
expense ratio 0.29%. Methodology summary:
https://www.mutualfunds.com/etfs/hide-alpha-architect-high-inflation-and-deflation-etf/
(fund page: https://alphaarchitect.com/hide/).
**Replication status:** LABELED RECONSTRUCTION — the fund's exact trend
signals, lookback lengths, and formations are NOT disclosed. The
prospectus states only that the model "generally relies on past prices
and past return data", that "a moving average signal and a time-series
momentum signal" are representative (not exclusive) examples, that "a
variety of lookbacks and formations" may be used and are "subject to
change", and that the model is "updated at least monthly".
**Spec scope:** the single registry mode `aahide`.
`SELF_LOADING = True` — declared in code (see §8).

## 1. Modes

| Mode | Sleeves (target weights) | Trend filter | Negative-sleeve destination | `ma_months` |
|---|---|---|---|---|
| `aahide` | treasuries 50% / REITs 25% / commodities 25% | per-sleeve: month-end close ≥ own 10-month SMA | T-bills (BIL) | 10 |

## 2. Universe (exact tickers and roles)

| Role | Ticker | Target sleeve weight |
|---|---|---|
| `treasuries` | IEF | 50% |
| `reits` | VNQ | 25% |
| `commodities` | DBC | 25% |
| `cash` | BIL | parking for negative-trend sleeves (0–100%) |

`_load_prices()` raises `ValueError` if any of the four is missing from
`taa_prices.csv`. DATA_SOURCES yahoo: IEF, VNQ, DBC, BIL (+ SPY, which is
loaded for discovery only and unused by the logic — a live download of
the HIDE fund ticker is deliberately excluded so the panel is not
truncated to the fund's 2022 inception).

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes from the strategy's OWN read of
  `data/taa_prices.csv` (`_load_prices()`); the runner panel is
  **ignored** (`run_daily_direct(prices_daily=None)` is always called
  with None via `run()`). After subsetting to the four tickers, rows
  that are all-NaN (calendar weekend/holiday rows in the CSV) are
  dropped so month-end signal dates are trading days.
- **Signal calendar:** monthly — the last trading day of each calendar
  month (`groupby(to_period("M")).tail(1)` on the cleaned panel).
- **No lookahead:** the 10-month SMA at month m uses month-end closes
  m−9…m, all known at the signal date. The position is recorded at the
  signal date and takes effect the next trading day (§9).

## 4. Signal computation (per signal date T = month-end)

Let C_i(T) = month-end close of sleeve ticker i at T.

SMA10_i(T) = (1/10) × Σ_{k=0}^{9} C_i(T−k)

(`rolling(10).mean()` on month-end closes; default `min_periods=10`, so
fewer than 10 month-ends → NaN.)

Sleeve state: **in-trend ("buy")** iff C_i(T) ≥ SMA10_i(T); otherwise
negative trend. Comparison is `>=`: exactly on the MA counts as buy.

A month-end emits weights only if, for all three sleeves, the trend flag
is non-NaN, the month-end close is non-NaN, AND the BIL close at T is
finite — otherwise the month is skipped with no weights (no zero-fill,
no "risk-on" default).

## 5. Portfolio construction (per signal date T)

For each sleeve role with target weight w (0.50 / 0.25 / 0.25):
- sleeve in-trend → w allocated to the sleeve ticker;
- sleeve negative trend → w allocated to **BIL** (cash parking).

Possible allocations range from 50/25/25 (all sleeves in-trend) to 100%
BIL (all three negative). Weights always sum to exactly 1.0 (asserted to
1e-10 on active months, else `RuntimeError`).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Price exactly on its 10m SMA | `>=` → in-trend (buy) |
| Missing SMA/close/cash at T | whole month skipped (no weights emitted) |
| All sleeves negative | 100% BIL |

## 7. Gates/filters

The per-sleeve 10-month trend gate IS the filter (§4). No portfolio-level
gate, no regime overlay, no momentum confirmation beyond the MA.

## 8. Warmup, validity, and start of track record

- **Warmup:** 10 month-end closes per sleeve (plus BIL finite at the
  signal date). Monthly weights before the first fully-valid month-end
  are zero; the track record starts at the first active month-end and is
  forward-filled from there.
- Reference start: **2007-05-31** (BIL's first month-end; the binding
  constraint — sleeve ETFs all start earlier).
- **Panel contract:** SELF_LOADING — declared in code
  (`SELF_LOADING = True`, Oct 2026). The strategy reads its own full
  `taa_prices.csv` history so the 10-month sleeve MA is warm *before*
  BIL's common-start date; it ignores whatever panel the runner hands
  it. Per the code comment, running on the runner's common-start panel
  forced ~10 months of 100% cash at the start (FX-AAHIDE-01). The runner
  must NOT pre-trim for this strategy — the contract is already declared
  in code; no follow-up needed.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly, on the last trading day of each
  month. Fully rebalanced every month.
- **Signal → execution:** Convention A — weights decided at the close
  of month-end T recorded at T; the runner's `B.shift(1)` applies the
  one-trading-day execution lag (effective T+1, no lookahead).
- **Between signals:** weights held constant (forward-filled daily).

## 10. Worked example

At month-end T: IEF close ≥ its 10m SMA (in-trend), VNQ close < its 10m
SMA (negative), DBC close ≥ its 10m SMA (in-trend) →
IEF 50%, VNQ's 25% → BIL, DBC 25% → final: IEF 50%, DBC 25%, BIL 25%.
If all three are below their SMAs → 100% BIL.

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`):

| Mode | CAGR | Sharpe | MaxDD | Window |
|---|---|---|---|---|
| `aahide` | 4.06% | 0.66 | −18.45% | 2007-05-31 → 2026-10-16 |

(File docstring validation: 4.05% / 0.66 / −18.45%, 2007-05-31 →
2026-10-13 — consistent. Fund-inception window 2022-11-17 → 2026-10-13:
ours 3.34% CAGR vs actual HIDE total return 3.80% — close, but NOT
claimed as a tracking replication since the fund's exact signals are
undisclosed.)

## 12. Known deviations from the source

1. **10-month MA assumed** — the fund does not disclose its lookback or
   signal formation.
2. **Proxy ETFs** (IEF/VNQ/DBC/BIL) stand in for the fund's underlying
   holdings.
3. **Negative sleeve → always T-bills:** the prospectus permits
   reallocating a negative-trend sleeve into the OTHER target asset
   classes; our rule always parks it in T-bills (per build spec).
4. **No expense ratio deducted** (fund charges 0.29%).

## 13. Pseudocode

```
INPUT: none from runner — px = own read of data/taa_prices.csv,
       subset to {IEF, VNQ, DBC, BIL}, drop all-NaN calendar rows
M = last trading day of each calendar month in px
mclose = px.loc[M];  SMA10 = mclose.rolling(10).mean()   # per sleeve ticker; warmup NaN
for each month-end T in M:
    if any sleeve's trend flag / close is NaN at T, or BIL close not finite:  emit zero; continue
    for each (role, target w) in {treasuries: 0.50, reits: 0.25, commodities: 0.25}:
        t = ticker(role)
        if mclose[t,T] >= SMA10[t,T]:  w[t] += w_target     # in-trend
        else:                          w[BIL] += w_target  # parked in T-bills
    assert sum(w) == 1.0 (tol 1e-10)
    emit w at T
trim leading zero-weight months; forward-fill daily; effective next trading day (runner B.shift(1))
portfolio daily return: r(d) = Σ_i w_i(d−1) × (P_i(d)/P_i(d−1) − 1)
```
