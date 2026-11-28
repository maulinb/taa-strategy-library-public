# Implementation Spec — Variance Risk Premium Timing

**File:** `strategy_vrp.py` (class `VRPTiming`)
**Source:** Bollerslev, Tauchen & Zhou (2009), "Expected Stock Returns
and Variance Risk Premia," Review of Financial Studies 22(11);
Drechsler & Yaron (2010) confirm.
**Replication status:** labeled reconstruction. The paper is a
forecasting regression, NOT a packaged timing strategy — the
80th-percentile trading rule is the file's own construction (A1).
**Spec scope:** the single mode `vrp_timing`.

## 1. Modes

| Mode | Rule (daily) |
|---|---|
| `vrp_timing` | VRP = VIX²/10000 − 21d annualized realized variance (decimal). VRP > trailing-252d 80th percentile → 100% SPY, else 100% BIL. |

## 2. Universe (exact tickers and roles)

`VRP_MODE_REGISTRY["vrp_timing"]["tickers"] = {"equity": "SPY", "cash":
"BIL", "vix": "^VIX"}` — roles are per-algorithm; the class reads them
from config.
- `funds = ["SPY", "BIL"]`; `investable = sorted(["SPY","BIL"])`.
- `^VIX` is a SIGNAL-ONLY input (never held); it is fetched separately
  (§3), not from the price panel.

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes for SPY and BIL (runner panel).
- **VIX:** downloaded LIVE from yfinance inside `_load_vix` on every
  run: `yf.download("^VIX", start = index[0] − 700 business days)`,
  first column taken, reindexed to the price index with **ffill**.
  **The strategy cannot run offline** — no VIX cache path exists.
- **VRP (decimal variance units):**
  - `rv = var(daily LOG returns of SPY, 21 trading days, min_periods=21)
    × 252` (annualized).
  - `iv = VIX² / 10000`.
  - `vrp = iv − rv`.
- **Threshold:** `thr_t = 80th percentile of VRP over the trailing 252
  trading days` (`rolling(252, min_periods=252).quantile(0.80)`).
- `enter_q` is a constructor parameter (default 0.80).
- **Warmup arithmetic (A4):** 21d for RV + 252d for the quantile ⇒ ~273
  trading days of VIX/SPY history before the first signal. Note the VIX
  prefetch window (700 business days) comfortably covers this.

## 4. Signal computation (per trading day t)

- `in_mkt_t = (vrp_t > thr_t)` — STRICTLY greater; NaN on either side
  (warmup) → `fillna(False)` → BIL.
- `B[SPY] = 1.0` where in_mkt; `B[BIL] = 1.0` where not.
- Boundary: VRP exactly at the 80th percentile → BIL (strict `>`).

## 5. Portfolio construction

- Binary 100% SPY / 100% BIL; rows sum to 1.0 by construction.
- After reindexing to the trimmed panel, any all-zero row is forced to
  BIL 1.0 (defensive; unreachable in practice since every day is
  classified by the fillna(False) rule).

## 6. Tie-breaking and comparison-edge summary

| Decision | Rule |
|---|---|
| VRP == 80th pct | Strict `>` → BIL |
| Warmup NaN | → BIL (`fillna(False)`) |
| Missing VIX | yfinance failure propagates (no fallback) |

## 7. Warmup, validity, and start of track record

- `min_history_days = 21 + 252 + 5 = 278` (constructor).
- `compute_valid_start_date` = `px.index[RV_WINDOW + Q_LOOKBACK]` =
  the 274th row (0-based index 273) of the dropna'd SPY/BIL panel —
  slightly MORE conservative than the 273 rows strictly needed
  (index 273 has 253 VRP observations for its quantile window).
- `run()` strips leading rows until both tickers are valid, then
  `run_daily_direct` trims to `loc[start:]`.
- `PRICE_TYPE = "absolute"`.

## 8. Rebalance schedule and execution timing

- **Daily** signals; position held until the rule flips.
- **Convention A (2026-10-15 #163 fix):** `B_d[t]` = weights DECIDED at
  close t — NO internal shift; the runner's `B.shift(1)` applies the
  one trading-day execution lag. (The code previously shifted
  internally AND the runner shifted → 2-day lag; fixed.)
- The docstring's A3 ("signals … applied next trading day (shift(1))")
  is stale wording for the pre-fix code; the code comment in
  `run_daily_direct` is authoritative: no inner shift.
- The file's own `main()` computes stats with `res.B.shift(1)` —
  consistent with Convention A.

## 9. Panel contract

- **Runner default** — no `prepare_panel` override. SPY/BIL closes come
  from the runner's panel.
- **Self-loaded:** ^VIX via live yfinance download at every run
  (`_load_vix`). Offline runs fail.
- `DATA_SOURCES` declares yahoo: BIL, SPY, ^VIX.

## 10. Worked example

On day t: VIX = 28 → iv = 0.0784. SPY's trailing-21d log-return
variance = 0.00042/day → rv = 0.1058. vrp = −0.0274. The trailing
252d 80th percentile of VRP is, say, 0.0120. −0.0274 < 0.0120 → 100%
BIL at close t, effective t+1.

## 11. Reference results (for validation, not for fitting)

- The docstring states "not yet validated vs paper figures" — no
  in-file numbers. See `data/paper_algorithm_map.csv` and
  `data/final_summary_report.csv`. (The paper itself publishes no
  tradable backtest; it is a forecasting regression.)

## 12. Known deviations from the source

1. A1: the 80th-percentile binary rule is the file's construction —
   the paper publishes no trading rule.
2. A2: realized variance = 21d variance of daily log returns × 252,
   in decimal units; alternative RV definitions would shift levels.
3. ETF implementation (SPY/BIL) vs the paper's index-level analysis.

## 13. Pseudocode

```
INPUT: daily SPY/BIL closes (panel); ^VIX closes (yfinance, live, ffilled to panel)
for each trading day t:
    rv = var(log rets SPY, 21d) * 252            # min_periods 21
    iv = VIX^2 / 10000
    vrp = iv - rv
    thr = quantile80(vrp, trailing 252d)         # min_periods 252
    w = 100% SPY if vrp > thr else 100% BIL      # strict; NaN -> BIL
DAILY: B[t] decided at close t; runner applies t+1 execution lag
```
