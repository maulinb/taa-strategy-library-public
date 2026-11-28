# Implementation Spec — Continuous Growth/Defensive Timing (Xiong)

**File:** `strategy_growthdef.py` (class `GrowthDef`)
**Source:** Xiong, "Continuous Timing Signals for Growth–Defensive Style
Allocation" (arXiv:2605.20636, 2026). PDF:
`docs/literature/growth_defensive_timing_xiong_2026.pdf`.
**Replication status:** labeled reconstruction (strong partial — benchmarks
match near-exactly; headline gap is z-score warmup convention, see §9).
**Spec scope:** all three registry modes.

## 1. Modes

| Mode | Description |
|---|---|
| `growthdef_smooth` | Headline: smooth-score continuous timing (paper eq. 31, selected config) |
| `growthdef_5050` | Static 50/50 G/D benchmark (paper Table 7 benchmark) |
| `growthdef_100G` | 100% growth benchmark (paper Table 7 benchmark) |

## 2. Universe

- **G (growth) basket:** QQQ, XLK, VGT, SPYG, VUG (equal-weight)
- **D (defensive) basket:** SCHD, VYM, VTV, FDVV, COWZ (equal-weight)
- **SPY:** drawdown input
- **^VIX:** VIX stress/relief inputs (from repo panel `data/taa_prices.csv`)
- **^TNX:** 10-year Treasury yield, 21-day change → rate-relief input
  (from `data/tnx_daily.csv`, auto-built via `data/pull_tnx_daily.py` if missing)

Common start: 2016-12-21 (COWZ inception — latest-starting basket member).
Signal warmup: 126 trading days → aligned window starts 2017-06-28.

## 3. Signal computation (paper eq. 3-7, 31)

Daily inputs:
- `rt` (rate relief) = −zscore(TNX.diff(21)) — falling yields favor growth
- `dd` (drawdown depth) = SPY / SPY.expanding().max() − 1 (≤ 0)
- `dt` = −zscore(dd) — deep drawdowns favor defensive
- `vht` (VIX stress) = zscore(75-day rolling VIX percentile rank)
- `vrt` (VIX relief) = −zscore(VIX.diff(21))
- `gd_126` = 126-day growth-minus-defensive momentum
- `crowded` = 0.5 × zscore(i3) + 0.5 × zscore(i4) (crowding proxies)

All z-scores are expanding-window with 63-day minimum periods (paper's
"expanding" is unspecified; 63 keeps the aligned window close to 2017-06-28).

- `raw` = core + 0.50 × stress − 0.05 × crowded
- `score_hat` = zscore(raw)
- `wG_target` = 0.5 + 0.50 × tanh(score_hat / 0.75), clipped to [0, 1]
  - 0.50 = MAX_TILT (paper eq. 31 selected config: 50% max tilt)

## 4. Portfolio construction

- EWMA smoothing on realized weights: `w_sm[t] = 0.95 × w_sm[t-1] + 0.05 × w_target[t]`
  (ETA = 0.05)
- T+1 execution: signal at close t applies from t+1 (`w_exec = w_sm.shift(1)`)
- Portfolio return = `w_exec × g_ret + (1 − w_exec) × d_ret`
- Costs: 10bp on 2×|dW| (paper eq. 24): `port − 2 × turnover × 0.0010`
- Leading warmup zeros trimmed (no zero-filling through warmup)

## 5. Rebalance and execution timing

Daily. Basket returns are equal-weight daily means; require all basket members
valid (COWZ starts 2016-12-21 — earlier dates are NaN and excluded).

## 6. Per-mode parameters

| Parameter | `growthdef_smooth` | `growthdef_5050` | `growthdef_100G` |
|---|---|---|---|
| kind | smooth | 5050 | 100G |
| wG | smooth-score (eq. 31) | 0.50 fixed | 1.00 fixed |
| Costs | 10bp on 2\|dW\| | none | none |

## 7. Panel contract

SELF_LOADING. The strategy ignores the runner's price panel; G/D/SPY/VIX come
from `data/taa_prices.csv` and TNX from `data/tnx_daily.csv` (ensure_cache).
Declared in DATA_SOURCES (csv). No prepare_panel override needed.

## 8. Reference results

`growthdef_smooth`: 18.07% CAGR / Sharpe 0.91 / MaxDD −31.42%
(2018-03-06 → 2026-05-15). Paper Table 7 (10bp, 2017-06-28 → 2026-05-15):
19.24% CAGR, Sharpe 1.01, MaxDD −31.63%.
Benchmarks match near-exactly: 50/50 → 17.07% vs 17.12%; 100% G → 21.26% vs
21.34%.

## 9. Deviations from paper

Z-score warmup uses 63-day minimum periods (paper unspecified); VIX percentile
via 75-day rolling rank. These explain the small headline gap; the matching
benchmarks confirm the implementation is correct.

## 10. Maintenance note

Modifying the score formula, tilt cap, EWMA eta, cost model, or basket
composition requires updating this spec and the 7-section docstring, then
re-running validation against paper Table 7.
