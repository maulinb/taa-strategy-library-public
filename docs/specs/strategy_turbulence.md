# Implementation Spec — Financial Turbulence Timing (Kritzman & Li 2010)

**File:** `strategy_turbulence.py` (class `TurbulenceTiming`)
**Source:** Kritzman, M. & Li, Y. (2010), "Skulls, Financial Turbulence,
and Risk Management," Financial Analysts Journal, 66(5), 30–41
(https://doi.org/10.2469/faj.v66.n5.3).
**Replication status:** FAITHFUL RECONSTRUCTION of the paper's core
timing insight. The paper defines financial turbulence and documents
its return implications but does not publish a complete month-by-month
trading rule — the 90th-percentile trailing trigger below is the
authors' implementation of the documented finding (labeled choice).
**Spec scope:** the `TurbulenceTiming` class and both registry modes.

## 1. Modes

| Mode | Risk-on leg | Risk-off leg | Trigger |
|---|---|---|---|
| `turb_defensive` | 100% SPY | 100% SHY | turbulence > 90th pct of expanding history |
| `turb_balanced` | 60% SPY / 40% TLT | 100% SHY | same trigger |

Both modes share the identical turbulence signal; they differ only in
the risk-on allocation (`risk_w` = `{SPY: 1.0}` vs `{SPY: 0.6, TLT:
0.4}`).

## 2. Universe (exact tickers and roles)

**Turbulence-estimation assets** (`turb_assets`, fixed in both modes):
`SPY, TLT, GLD, EFA` — broad cross-asset coverage (the paper's
illustration uses multi-asset-class returns).

**Ticker roles per mode** (from `MODE_REGISTRY["tickers"]`):

| Role | `turb_defensive` | `turb_balanced` |
|---|---|---|
| `risk` | SPY | SPY |
| `bond` | TLT | TLT |
| `cash` | SHY | SHY |
| `gold` | GLD | GLD |
| `intl` | EFA | EFA |

Full required set = turbulence assets ∪ risk-on legs ∪ cash =
{SPY, TLT, GLD, EFA, SHY}. If any is missing from the input panel,
`run` raises `ValueError` listing the missing tickers (fail loudly).

## 3. Data inputs and point-in-time timing

- **Prices:** daily closes from the input panel `S` (sorted in-run).
  Rows where all tickers are NaN are dropped; month-ends are taken
  with `trading_calendar.month_end(..., "last")` (last trading day of
  each calendar month, relabeled from `resample("ME")`).
- **Turbulence at month t** uses mu/Sigma estimated over the trailing
  `est_window = 120` months **strictly before t** (history slice
  `rets.iloc[i−120:i]` for month i — no lookahead). The first
  turbulence value requires a full 120 months of prior joint returns.
- **Percentile at month t** uses turbulence history strictly before t:
  `turb.expanding(min_periods=24).rank(pct=True).shift(1)` — the rank
  is computed on the expanding window including t, then shifted, so
  `turb_pct[t]` = percentile rank of `turb[t−1]` within `turb[0..t−1]`.
  No lookahead.
- **Decision at month-end t → held over month t+1:** B rows are
  written on the month-end index; forward-filled to daily
  (`B.reindex(daily_index, method="ffill")`); under Convention A the
  internal `B.shift(1)` makes the decision effective from the next
  trading day. No lookahead.

## 4. Signal computation (per month-end t)

Let `r_t` be the 4-vector of monthly total returns (SPY, TLT, GLD,
EFA) for month t, from month-end closes.

**Step 1 — turbulence (squared Mahalanobis distance):**

FT_t = (r_t − μ)' Σ⁻¹ (r_t − μ)

where μ and Σ are the sample mean and sample covariance of the prior
120 months of return vectors (strictly before t). A ridge of
`1e-8 · I₄` is added to Σ before inversion; if inversion fails
(`LinAlgError`) the month is skipped (NaN). Months with fewer than
120 prior months emit NaN.

**Step 2 — expanding percentile:**

p_t = rank_pct(FT_{t−1} within {FT_0 … FT_{t−1}}), requiring ≥ 24
turbulence observations before the first percentile exists.

**Step 3 — risk-off trigger:**

`risk_off_t = (p_t > 0.90)` — strict greater-than. NaN percentiles
evaluate False (risk-on).

**Step 4 — weights at month-end t** (only from the first valid
percentile date `first_ok` onward; earlier month-ends keep 0):

- risk-off → `B[t, SHY] = 1.0`
- risk-on → `B[t, SPY] = 1.0` (`turb_defensive`) or
  `B[t, SPY] = 0.6, B[t, TLT] = 0.4` (`turb_balanced`).

## 5. Portfolio construction

- Monthly target weights (§4 Step 4) are forward-filled to every
  daily trading day until the next month-end; there is no intra-month
  trading.
- The daily backtest frame is trimmed to start at `first_ok` (the
  first valid percentile date) — "no flat pre-history" per the
  no-zero-filling rule. With GLD from 2004: first turbulence ≈ 2014,
  first percentile ≈ 2016 (the docstring's window starts 2016-12-31).
- Weights always sum to exactly 1.0 on active month-ends (single
  1.0 or 0.6+0.4).

## 6. Tie-breaking and comparison-edge summary

| Decision | Rule |
|---|---|
| Defensive trigger | Strict `p_t > 0.90`; exactly 0.90 → risk-on |
| NaN percentile / NaN turbulence | Treated as not-risk-off (risk-on) |
| Singular covariance | Ridge 1e-8·I; persistent failure → month skipped (NaN) |
| Balanced risk-on split | Fixed 0.6/0.4, no estimation |

## 7. Warmup, validity, and start of track record

- `min_history_months = 130` (class parameter).
- Effective warmup is data-driven, not parameter-driven: 120 months
  for the first turbulence value + 24 turbulence observations for the
  first percentile ⇒ the first signal needs ~144 months of joint
  history across all four turbulence assets. The binding asset is GLD
  (from 2004) ⇒ first signals ≈ 2014, first live percentile
  2016-12-31 in the reference panel.
- **Panel contract:** no `prepare_panel` override — the runner's
  default panel contract applies. `run(S)` uses the passed panel
  directly (sorted, NaN-rows dropped).
- **PANEL-DEPENDENCE (documented in the file):** the turbulence
  percentile is expanding-window, so its calibration — and hence the
  signals — depend on the panel's start date. Same code, different
  calibration history: a 2000-start panel gives 14.22%/0.90/−33.72%
  (defensive) and 8.62%/0.86/−18.84% (balanced) vs the figures in
  §8. Treat return *levels* as panel-dependent; the crisis-detection
  behavior is the robust finding.
- Minor quirk: `run(self, S, initial_wealth=10000.0)` has a
  non-standard signature vs the base `run(S, n_jobs=1,
  log_progress=True)` — callers must not pass `n_jobs`/`log_progress`
  keywords to this method. Also, `run` does not call
  `strip_until_all_tickers_valid`; it raises on missing tickers
  instead.

## 8. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly. Weights are rewritten every
  month-end (fully rebalanced each month whether or not the regime
  changed).
- **Signal → execution:** decision at month-end t's close is held
  over month t+1, effective from the next trading day via Convention
  A (`_stats` in `__main__` and `AlgoResult.equity` both use
  `B.shift(1)`). The docstring notes `main()` now uses the runner's
  T+1 formula (Convention A).

## 9. Worked example

Suppose at month-end t = 2020-03-31 the trailing-120m estimates give
μ, Σ for (SPY, TLT, GLD, EFA), and March 2020's joint return vector is
r = (−12.5%, −1.0%, −2.0%, −13.2%) (stocks and bonds both whipsawing
— a correlation breakdown). FT_Mar2020 = (r−μ)'Σ⁻¹(r−μ) is very large;
its percentile rank against the expanding history through Feb 2020 is
p = 0.97 > 0.90 → risk-off. `turb_defensive` writes B[2020-03-31,
SHY] = 1.0; the position is held through April 2020 (effective from
the first trading day of April). If instead p = 0.85 → risk-on:
100% SPY (`turb_defensive`) or 60% SPY / 40% TLT (`turb_balanced`)
for April.

## 10. Reference results (for validation, not for fitting)

From the docstring's DRAWDOWN ANATOMY (2016-12-31 → 2026-10-11, full
1154-ticker panel from 1993, Convention A timing):

- `turb_defensive`: **9.15% CAGR / 0.82 Sharpe / −21.14% MaxDD**.
- `turb_balanced`: **6.90% CAGR / 0.92 Sharpe / −13.25% MaxDD**.

Both trail SPY buy-and-hold (~13% CAGR in this window) with lower
drawdowns. Per the panel caveat (§7), a 2000-start panel gives
14.22%/0.90/−33.72% (defensive) and 8.62%/0.86/−18.84% (balanced) —
same code, different calibration history.

Paper's documented exhibits (for context, not validation of the
trading rule): the 10% most turbulent months → US equities −5.5%
annualized vs +13.7% for the other 90% (State Street replication of
the paper's exhibits, 1976–2015); foreign developed −10.0% vs
+13.1%; EM −43.0% vs +20.4%; commodities −12.5% vs +8.2%.

## 11. Known deviations from the paper

1. The paper documents the turbulence/return relationship but leaves
   the exact timing rule to the reader — the 90th-percentile trailing
   trigger is a labeled implementation choice (the paper's "10% most
   turbulent" cut).
2. Paper's sample is 1976+; ours starts when all four turbulence
   assets have 120 months of history (GLD from 2004 → first signals
   2014).
3. ETF proxies (SPY/TLT/GLD/EFA), not the paper's index series.
4. Trailing 120-month estimation window is our choice; the paper uses
   "prior history" without fixing a length.
5. (Oct 13, 2026 lookahead audit) the dead `MODE_REGISTRY` param
   `pct_window` was removed — the percentile has always been
   expanding-window, min 24m. No logic change.

## 12. Pseudocode

```
INPUT: daily close panel S with SPY, TLT, GLD, EFA, SHY
px_m = last trading day of each month in S
rets = monthly returns of [SPY, TLT, GLD, EFA], dropna
for each month-end t (chronological):
    hist = rets over the 120 months strictly before t
    if len(hist) < 120: FT[t] = NaN; continue
    mu = hist.mean(); Sigma = hist.cov() + 1e-8*I
    FT[t] = (rets[t] - mu)' inv(Sigma) (rets[t] - mu)   # NaN on LinAlgError
p[t] = percentile rank of FT[t-1] within FT[0..t-1]     # expanding, min 24
first_ok = first t with valid p
for each month-end t >= first_ok:
    if p[t] > 0.90:  B[t] = 100% SHY
    else:            B[t] = 100% SPY            # defensive
                     B[t] = 60% SPY + 40% TLT   # balanced
B_d = B forward-filled to daily; backtest trimmed to start at first_ok
# Convention A: decision at month-end t effective from next trading day
daily return: r(d) = B_d.shift(1)(d) . (X(d) - 1)
```
