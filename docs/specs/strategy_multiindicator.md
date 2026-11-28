# Implementation Spec — Multi-Indicator TAA Overlay (Schnetzer 2020, labeled reconstruction)

**File:** `strategy_multiindicator.py` (class `MultiIndicator`)
**Source:** Schnetzer (2020), "How Good Is TAA Using Standard Indicators?", Journal of
Portfolio Management. Concept-level spec only: score standard indicators by percentile rank,
aggregate into a composite, tilt the strategic allocation. Exact indicator set, lookbacks,
and tilt mapping could not be verified from an open source (web search 2026-10-13 surfaced
no open copy).
**Replication status:** LABELED RECONSTRUCTION — indicator menu, 10y percentile windows,
and tilt mapping are our spec (flagged assumptions A1–A5).
**Spec scope:** the single registry mode `multiindicator`.

## 1. Modes

| Mode | Rule |
|---|---|
| `multiindicator` | Percentile-scored 7-indicator composite; linear tilt on a 60/40 SPY/AGG base |

Per-mode parameter table (from `MODE_PARAMS`):

| Parameter | Value |
|---|---|
| `style` | `percentile_overlay` |
| `tickers.equity` | `SPY` |
| `tickers.bonds` | `AGG` |

## 2. Universe (exact tickers and roles)

| Role | Ticker |
|---|---|
| `tickers.equity` | `SPY` |
| `tickers.bonds` | `AGG` |

Only two tickers ever receive weight. Indicator inputs (not held): `^VIX` from the price
panel; FRED `UNRATE, GS10, TB3MS, AAA, BAA`; Shiller CAPE from `data/cape_monthly.csv`.
`gamma = GAMMA` (from `stock_pit`; 2 bps half-turnover cost) applies only in the
`sp.execute_next_open` validation engine, not in the runner weight path.

## 3. Data inputs and point-in-time timing

- **Prices:** self-loaded `data/taa_prices.csv` (daily, SPY/AGG/^VIX; ffilled) — see §7.
- **FRED:** `data/fred_cache.csv`, resampled to month-end and **lagged 1 full month**
  (publication lag; at month-end T only data through T−1 is used) — assumption A4.
- **CAPE:** `data/cape_monthly.csv`, mapped to calendar month-ends, **lagged 1 month** (A4).
- **Execution engine:** `stock_pit.execute_next_open` with opens := closes (the ETF panel
  has no opens), i.e. **next-close (T+1 close)** execution, 2 bps half-turnover cost.

## 4. Signal computation (per month-end T)

Seven indicators, each scored as its **percentile rank over a trailing 10-year window of
its own history** — `pctile(x, window) = mean(trailing window ≤ current value)`, NaN if
fewer than `window` observations:

| # | Indicator | Definition | Window | Equity-friendly direction |
|---|---|---|---|---|
| 1 | valuation | percentile of 1/CAPE (earnings yield) | 120 months | high = cheap |
| 2 | momentum | percentile of SPY trailing-12m total return | 2520 trading days | high |
| 3 | trend | percentile of (SPY / 200d SMA − 1) | 2520 trading days | high |
| 4 | sentiment | percentile of ^VIX level | 2520 trading days | **contrarian** (high fear = friendly) |
| 5 | macro labor | percentile of −1 × YoY change in UNRATE | 120 months | high (falling unemployment) |
| 6 | macro curve | percentile of GS10 − TB3MS (term spread) | 120 months | high |
| 7 | credit | percentile of −1 × (BAA − AAA) spread | 120 months | high (tight spreads) |

Gating details (all PIT): momentum/trend need ≥ 2520+252 daily SPY observations;
macro_labor needs ≥ 132 monthly UNRATE observations (120 window + 12 for the YoY shift);
VIX needs ≥ 2520 daily observations; valuation needs ≥ 120 monthly CAPE observations.

**Composite** = mean of the seven percentiles. **A month emits weights only if all seven
indicators are available** (`len(ind) < 7` → skip, warmup).

**Tilt mapping** (our spec, A2):

```
equity_w = 0.60 + 0.60 × (composite − 0.5), clamped to [0.30, 0.90]
bond_w   = 1 − equity_w   (AGG)
```

Base 60/40 when the composite sits at its median. Extremes capped at 30/90.

## 5. Portfolio construction

`B` is month-end × [SPY, AGG]; emitted rows always sum to 1.0 by construction.
First signal 2004-01-31 (all indicators need a full 10y window; the binding constraint
is the 12m-momentum percentile, which needs ~11y of SPY history). Months before
2003-01-31 are not even evaluated (`START = "2003-01-31"` filter).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Percentile | fraction of trailing window `≤` current value (inclusive) |
| Tilt | linear, symmetric, hard-clamped to [0.30, 0.90] |
| Missing indicator | whole month skipped (no partial-indicator emission) |

## 7. Warmup, validity, and start of track record

- Class-level `min_history_months = 130`.
- Effective warmup: the all-seven-indicators gate; measured first signal **2004-01-31**,
  first returns 2004-02-02 (next-close execution).
- **Panel contract (Oct 18, 2026):** does NOT override `Algo.prepare_panel`. The strategy
  **self-loads its entire input stack** in `run(S)` — `data/taa_prices.csv`,
  `data/fred_cache.csv`, `data/cape_monthly.csv` — and **ignores the runner's price frame
  entirely** (`run(self, S=None, ...)` takes no panel). The runner's
  trim-to-common-valid-period default is therefore **moot**. Diagnostics
  (`n_signals`, `mean_composite`, `mean_equity_w`) are stored in `self._diag`.

## 8. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly. The tilt is recomputed every month-end.
- **Signal → execution:** month-end T signal executes at the **next close (T+1 close)**
  via `stock_pit.execute_next_open` (opens := closes), **2 bps half-turnover cost**
  (`self.gamma`). This is the strategy's own engine — not the runner's `B.shift(1)`.
- **Runner accounting (fill-aware X, fixed 2026-11-14, #177 pattern):** the
  returned `X_d` encodes the EXACT honest daily return uniformly on every day
  (not close-to-close), so the runner's `(B.shift(1)*(X-1))` reproduces
  `res.equity_net` to machine precision (verified: max |daily-return diff|
  4.3e-19, terminal-wealth ratio 1.0000). `res.n_cash_mismatch_days = 0`.
- **Between signals:** month-end weights forward-filled onto the daily index.

## 9. Reference results (for validation, not for fitting)

Measured (docstring, validation run 2026-10-13, 2004-02-02 → 2026-10-13, next-close, 2 bps):

- `multiindicator`: **7.82% CAGR / 0.67 Sharpe / −31.38% MaxDD / 0.2× turnover-yr**
  (274 monthly signals; mean composite 0.475; mean equity weight 58.5%).
- No published figures exist to validate against — these stand alone as a labeled
  reconstruction. Per-mode validation CSV: `data/multiindicator_validation.csv`
  (written by `__main__`).
- Re-measured 2026-11-14 (data through 2026-11-10, honest engine): **7.90% CAGR /
  0.67 Sharpe / −31.44% MaxDD**; the runner path now reproduces these exactly
  (fill-aware X fix, §8).

## 10. Known deviations from the source

All of: indicator menu, 10y percentile windows, and the linear 30/90-capped tilt are
OUR spec (the paper's exact construction is unverified — assumptions A1–A5):
- A1: menu + 10y window are ours.
- A2: linear symmetric tilt with 30/90 caps is ours.
- A3: AAII sentiment not used (repo file covers 2023–2025 only); ^VIX is the fear proxy.
- A4: macro series and CAPE lagged one full month.
- A5: ^VIX is the CBOE index from the price panel (1990+).

## 11. Ambiguity flags (code is normative; say so)

1. **`MODE_REGISTRY` is built twice:** the module first sets
   `MODE_REGISTRY = {k: None for k in MODE_PARAMS}` and reassigns it to
   `{k: MultiIndicator for k in MODE_PARAMS}` after the class definition. A runner that
   reads `MODE_REGISTRY` before class definition would see `None` values — follow the
   final assignment.
2. **Two execution paths — reconciled 2026-11-14:** `run()` → the
   `execute_next_open` engine with costs; there is no separate `run_daily_direct`.
   The returned `X_d` is fill-aware (#177 pattern): it encodes the honest daily
   return, so the runner's `(B.shift(1)*(X-1))` reproduces `res.equity_net`
   (verified max |daily-return diff| 4.3e-19). The authoritative track record is
   `res.equity_net` (net of 2 bps half-turnover); the runner path now agrees with
   it (both 7.90%/0.67/−31.44% over 2003-10-01 → 2026-11-10).
3. **Docstring vs code on sentiment orientation:** both agree the VIX percentile is
   contrarian (high fear = equity-friendly); the code implements this by ranking the
   raw VIX level and letting a high percentile push the composite up — follow the CODE.

## 12. Pseudocode

```
INPUT: self-loaded taa_prices.csv (SPY/AGG/^VIX daily), fred_cache.csv (monthly, lagged 1m),
       cape_monthly.csv (monthly, lagged 1m)
for each month-end T ≥ 2003-01-31:
    p_val = pctile(1/CAPE, 120m);  p_mom = pctile(SPY 12m ret, 2520d)
    p_trd = pctile(SPY/200dSMA − 1, 2520d);  p_sen = pctile(VIX, 2520d)
    p_lab = pctile(−Δ12 UNRATE, 120m); p_cur = pctile(GS10−TB3MS, 120m)
    p_crd = pctile(−(BAA−AAA), 120m)
    if any of the 7 missing: skip (warmup)
    comp = mean of the 7 percentiles
    w_eq = clamp(0.60 + 0.60×(comp − 0.5), 0.30, 0.90); w_bd = 1 − w_eq
    emit [w_eq → SPY, w_bd → AGG] for T
execute at next close (T+1), 2 bps half-turnover; ffill between signals
```
