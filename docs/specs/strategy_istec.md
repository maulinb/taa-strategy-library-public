# Implementation Spec — CFM IS Trends Equity Capped (ISTEC, labeled reconstruction)

**File:** `strategy_istec.py` (class `ISTEC`)
**Source:** CFM (Capital Fund Management), "IS Trends Equity Capped" (ISTEC);
fund launched March 2019 (IASG program listing). Public descriptions: The
Hedge Fund Journal ("ISTEC combines 3 strategies: long term trend following
(7-11 months) using a mix of moving average signals; short term trends of
around 2 months focused on the most liquid bonds and equity indices, and a
long futures position in the VIX index of implied volatility... the blend of
the three models in the ISTEC fund is subject to an overarching cap of zero
on forecast equity market correlation") and the CFM UCITS ICAV supplement
(2022-01-25): the manager "seeks to cap the equity beta ... at zero, meaning
that the Program does not allow positive beta exposures but does permit
negative exposures."
**Replication status:** LABELED RECONSTRUCTION (do-not-attribute). CFM's exact
signals, instrument list, volatility targets, and weighting are proprietary
and undisclosed; sleeve horizons, the zero-correlation cap, and the VIX+SPY
hedge structure are from the public descriptions. All sizing/threshold choices
below are **our spec** unless noted.
**Spec scope:** the `ISTEC` class and its 2 modes in `MODE_PARAMS`
(`MODE_REGISTRY = {k: ISTEC for k in MODE_PARAMS}`).

## 1. Modes

| Mode | tail | lt_vol | st_vol | vix_vol | Description |
|---|---|---|---|---|---|
| `istec_full` | True | 0.05 | 0.05 | 0.025 | Full three-sleeve reconstruction |
| `istec_notail` | False | 0.05 | 0.05 | 0.025 | Ablation: trend sleeves only (isolates the VIX sleeve's contribution) |

Both modes require the full input set (VIXM 36m history) so the ablation
compares identical windows; `istec_notail` just zeroes sleeve C.

## 2. Universe (exact tickers and roles)

Ticker roles (`_TICKERS`; logic reads from here, never literals):
- `us_equity`: SPY — trend universe + equity benchmark + hedge/overlay leg
- `intl_equity`: EFA — trend universe
- `long_bond`: TLT — trend universe
- `mid_bond`: IEF — trend universe
- `vol`: VIXM — VIX-futures proxy (mid-term strip, closest listed proxy to
  the public "front 3-4 months" description)
- `equity_hedge`: SPY — long-SPX hedge for the VIX sleeve
- `equity_benchmark`: SPY — forecast-beta reference

`TREND_UNIVERSE = [us_equity, intl_equity, long_bond, mid_bond]`.
`required_tickers()` = `["SPY", "EFA", "TLT", "IEF", "VIXM"]`.

## 3. Data inputs and point-in-time timing

- `data/taa_prices.csv` (daily closes for the 4 trend ETFs) +
  `data/vixterm_cache.csv` (VIXM), both via `ensure_cache` — TAA_DATA_DIR /
  offline sync honored. Month-end closes via `resample("ME").last()`.
- **PIT discipline:** every signal/vol/beta at month-end T uses only data
  with timestamps ≤ T (trailing windows on month-end closes).
- **No weights before all inputs exist:** VIXM starts 2011-01-04, so the full
  portfolio starts **2014-01-31** (36m vol/beta history); no zero-filling
  through warmup.

## 4. The three sleeves (per decision month-end T)

**Sleeve A — long-term trend** (public "7–11 months" → **9m MA, midpoint**):
`sig_lt = sign(close − 9-month MA)` per trend asset, long/short.
**Sleeve B — short-term trend** (public "~2 months"): `sign(daily close −
44-trading-day MA)` sampled at month-end (PIT). The header notes a 2-point
monthly MA was tested and rejected (−1.36% CAGR vs +0.4% daily) — the daily
44d MA is the validated choice. Monthly rebalance cadence unchanged.
**Sleeve C — structural long VIX** (`tail=True` only): VIXM sized to a
constant 2.5% annualized trailing-36m vol; **hedged with long SPY** sized at
`−w_vixm × β_36m(VIXM, SPY)` (β_36m < 0, so the hedge is long SPY — matching
the public "hedged with long S&P 500" description), making the sleeve's
forecast equity beta ~0 by construction.

**Equal-risk scaling** (`_sleeve_weights`): unit-risk weights
`u_i = signal_i / vol_i` (vol = trailing-36m annualized monthly vol), then the
unit portfolio's own trailing-36m realized monthly returns are measured
(weights decided at T−1 earn month T — proper lag) and scaled so forecast vol
= the sleeve target (A: 5%, B: 5%, C: 2.5% annualized — our choice).

## 5. The zero-forecast-equity-beta cap (the overarching rule)

- Forecast beta per asset: trailing-36m monthly covariance vs SPY ÷
  trailing-36m SPY variance. The hedge column gets beta 1.0.
- For each live month: `β_total = Σ_i w_i β_i`. If `β_total > 0`, a beta
  **overlay** on SPY is set: `overlay_w = −β_total` (short SPY against positive
  forecast beta). **Negative beta is never forced** — the overlay only removes
  positive beta, matching the CFM supplement ("does not allow positive beta
  exposures but does permit negative exposures").
- `cap_bind_frac = _cap_binds / _cap_checks` is reported (the validation run
  notes the cap bound in ~75% of months).

## 6. Portfolio construction and costs

- Monthly weights assembled: trend assets get `w_lt + w_st`; VIXM and
  `SPY_hedge` columns; `SPY_overlay` column for the cap.
- **Internal execution (honest 1-month lag):** `W = B_m.shift(1)` — weights
  decided at close T earn the month T→T+1. Return columns: hedge/overlay
  columns map to SPY returns. `port = Σ(W·R)`.
- **Costs:** `gamma = 0.0002` (**2 bps half-turnover**) at each monthly
  rebalance: `cost = |dB_m|/2 × gamma`, charged only from the second live
  month.
- **Remainder is cash earning 0%** — the real fund posts futures collateral /
  holds T-bills (documented difference).
- **Convention A storage (fixed 2026-10-13):** `res.B = B_m` — the
  **decision-aligned** weights (storing the shifted `W` was the double-shift
  bug that applied every decision two months late in library runs). `res.X`
  holds **price relatives** `(1+R)` — passing net returns there silently broke
  the runner's equity (same fix). Internal `equity_net` uses `W` for the same
  honest lag the runner reproduces. `res.daily_turnover = |dB|/2` monthly
  series (annual turnover = sum/years).

## 7. Comparison-edge summary (normative)

| Decision | Rule (as coded) |
|---|---|
| LT signal | `sign(close − MA9)`; NaN → 0 |
| ST signal | `sign(daily close − MA44)` sampled at month-end; NaN → 0 |
| Unit-risk scale | `signal/vol_36m`; inf/NaN → 0 |
| Sleeve scale | `target / realized-36m-vol(unit portfolio)`; inf/NaN → 0 |
| Overlay | `−β_total` iff `β_total > 0` (per-month loop) |
| Readiness | all inputs need 36m history (VIXM too, both modes) |
| Cash | earns 0% |

## 8. Warmup, validity, and start of track record

- 36 months of trailing vol/beta history required everywhere; full
  three-sleeve portfolio starts 2014-01-31 (VIXM 2011-01-04 + 36m).
- **Panel contract (Oct 18, 2026):** the class sets
  `PIT_MANAGED_UNIVERSE = True`, so the runner's `prepare_panel` returns the
  panel **untrimmed**. In practice the class loads its own CSVs in
  `load_inputs()` (the runner's panel is ignored). The strategy does NOT
  override `prepare_panel`.

## 9. Rebalance schedule and execution timing

- **Monthly.** Signals at month-end close T; weights earn month T→T+1
  (one-month execution lag; `taa_prices.csv` carries closes only, so no
  intra-month open leg). No intra-month trading.

## 10. Reference results (for validation, not for fitting)

Validation run Oct 13 2026 (window 2014-02-28 → 2026-10-31):
- `istec_full`: **1.63% CAGR / 0.30 Sharpe / −16.09% MaxDD**
- `istec_notail`: **0.69% / 0.16 / −15.51%**

Drawdown anatomy (Oct-13 run; depth/timing/recovery OBSERVED, sleeve-level
attribution INFERRED — flagged needs-review in the header):
- Worst: peak 2015-01-31 → trough 2019-02-28, −16.31%, recovered 2020-03-31
  (four-year grind: trend whipsaw + VIX contango decay through the low-vol
  grind; the zero-beta cap bound ~75% of months so the equity melt-up was
  never captured).
- Second: peak 2022-10-31 → trough 2024-05-31, −15.81%, NOT recovered as of
  2026-10-31 (2022 bond bear hit both trend sleeves' bond legs + VIX decay
  through 2023–24).

Published anchor (IASG program snapshot, crawled Oct 2026): ISTEC **+68.24%
since 3/2019** (~7.3% CAGR over ~7.4y) vs S&P 500 +164.86% — a sanity anchor,
not a target (instruments/windows differ).

- Paper-map row: `data/paper_algorithm_map.csv` (search `istec`).
- `main()` prints per-mode CAGR/Sharpe/MaxDD, cap binding frequency,
  `mean|overlay|`, annual turnover, and the top-3 drawdown episodes.

## 11. Known deviations from the public description

1. **Instruments:** CFM trades global futures (equity index, fixed income,
   rates, FX, vol, CDS indices); we use 4 ETFs + VIXM.
2. **LT signal:** a single 9m MA crossover stands in for CFM's undisclosed
   7–11 month "mix of moving average signals".
3. **Vol targets** (5/5/2.5%) are our choice; CFM's are undisclosed.
4. **Monthly rebalance**, close-to-close, one-month execution lag; no
   intra-month trading.
5. **Cash earns 0%** here vs T-bill/collateral yield in the fund.
6. **Costs** (2 bps half-turnover) are our addition; CFM's cost structure is
   undisclosed.

## 12. Pseudocode

```
INPUT: daily closes for SPY, EFA, TLT, IEF; daily VIXM
M = month-end closes
rets = M.pct_change();  vol_36m = rolling(36).std * sqrt(12)
# Sleeve A
sig_lt = sign(M[assets] - MA9);  w_lt = equal_risk_scale(sig_lt, 5%)
# Sleeve B
sig_st = sign(daily - MA44) sampled at month-ends;  w_st = equal_risk_scale(sig_st, 5%)
# Sleeve C (tail only)
w_vx = 2.5% / vol_36m(VIXM);  w_hg = -w_vx * beta_36m(VIXM, SPY)
# assemble, gate on full 36m readiness (no zero-fill)
B = w_lt + w_st on trend assets; VIXM; SPY_hedge
beta_i = cov_36m(r_i, r_SPY)/var_36m(r_SPY)   (hedge col = 1.0)
if Σ w_i*beta_i > 0:  B[SPY_overlay] = -Σ w_i*beta_i   # cap at zero, never forced negative
# execution: W = B.shift(1); port = Σ W*R - 0.0002*|dB|/2 (from 2nd live month)
# store B = decision-month weights (Convention A); X = 1+R price relatives
```
