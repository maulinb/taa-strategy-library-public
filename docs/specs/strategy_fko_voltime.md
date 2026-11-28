# Implementation Spec — Fleming-Kirby-Ostdiek Volatility Timing

**File:** `strategy_fko_voltime.py` (class `FKOVolTime`)
**Source:** Fleming, J., Kirby, C. & Ostdiek, B. (2001), "The Economic
Value of Volatility Timing," Journal of Finance 56(1), 329–352; and
(2003), "The Economic Value of Volatility Timing Using 'Realized'
Volatility," Journal of Financial Economics 67(3), 473–509.
**Replication status:** RULE ADAPTATION (multi-asset → single-asset) —
implements the papers' economic mechanism (inverse-vol scaling), not
their exact multi-asset mean-variance allocation.

## 1. Modes

| Mode | Vol model | Equity cap | Meaning |
|---|---|---|---|
| `fko_voltime` | 21-day rolling realized vol | [0, 1] | baseline |
| `fko_voltime_lev` | 21-day rolling realized vol | [0, 1.5] | allows modest leverage in calm markets |
| `fko_voltime_ewma` | EWMA(λ=0.94) on r² | [0, 1] | RiskMetrics-style conditional vol |

Each registry entry carries `tickers` (roles), `cap`, `vol_model`,
`label`, `citation`. `PRICE_TYPE = "absolute"`.

## 2. Universe (exact tickers and roles)

- `risky`: **SPY** (single risky asset — the papers used
  stocks/bonds/gold; this is the labeled adaptation).
- `cash`: **RF** — not a traded ticker; the Fama-French daily risk-free
  rate (decimal, e.g. 0.0001/day) loaded from `french_rf_daily.parquet`
  via `taa_common.loaders.spy_with_rf`. The cash leg's gross factor is
  `1.0 + RF`.

`DATA_SOURCES` yahoo = ["SPY"] (+ the parquet/csv files for prices and RF).

## 3. Data inputs and point-in-time timing

- **Prices:** daily SPY closes from `taa_prices.csv` (via
  `ensure_cache`, so `TAA_DATA_DIR` / offline sync is honored).
- **Signals are daily**, computed at each close t:
  - `r` = daily simple returns (`pct_change`).
  - Rolling model: `cond_vol = r.rolling(21).std() * sqrt(252)`.
  - EWMA model: `var = (r²).ewm(alpha=1−0.94=0.06, adjust=False).mean()`;
    `cond_vol = sqrt(var × 252)`.
- **No lookahead:** `cond_vol` at t uses returns through t only.

## 4. Signal computation (per day t)

w_sig(t) = (TARGET_VOL / cond_vol(t)).clip(0, cap)

with **TARGET_VOL = 0.16** (long-run SPY vol), **cap** per mode
(1.0 or 1.5). NaN `cond_vol` (first 21 days / before EWMA warms) →
weight **0.0** — disclosed as "no warmup zero-filling" in the code
(i.e., no position before the vol estimate exists; the code fills NaN
weights with 0 and the track record starts at the first valid day).

## 5. Portfolio construction (per day t)

- SPY weight = w_sig(t); cash (RF) weight = 1 − w_sig(t). Fully invested
  at all times (weights sum to 1 by construction).
- Note for the levered mode: with cap 1.5, `1 − w` can be negative —
  the cash leg is shorted (leveraged exposure funded by the risk-free
  rate). This matches the papers' mean-variance implication.

## 6. Comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Vol target | Fixed 0.16 (long-run SPY vol), not utility-maximized |
| Window | 21 trading days rolling, or EWMA λ=0.94 |
| Clip bounds | `[0, cap]`, inclusive; cap 1.0 or 1.5 |
| Missing vol | weight 0 (cash) |

## 7. Costs

None modeled explicitly. Daily rebalancing at the close is frictionless.

## 8. Warmup, validity, and start of track record

- Warmup = 21 trading days (rolling) / EWMA spin-up; pre-warmup weights
  are 0 (all cash).
- **Panel contract — SPECIAL CASE:** `run()` **ignores the runner's
  panel entirely**: `run(S)` calls `run_daily_direct()` with no panel,
  which self-loads SPY + RF via `ensure_cache`. No `prepare_panel`
  override and no `PIT_MANAGED_UNIVERSE`/`SELF_LOADING` flag is declared,
  but the effective behavior is self-loading — the runner's trim (or any
  trim) is irrelevant because the passed panel is discarded. Because
  `_load_prices()` always reads the full `taa_prices.csv` history, the
  21-day vol warmup is computed on full history; the first valid weight
  is at SPY inception + 21 days.
- `_cache` dict memoizes the loaded panel within the process.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** daily, at the close; executed next open
  (the docstring says "Daily rebalance at the close, executed next open").
- **Signal → execution:** `w_sig` is **decision-date aligned** (Convention
  A) — the code returns B unshifted and the runner applies the single
  one-day lag via `B.shift(1)`. (Oct 15, 2026 #183 fix: an inner
  `.shift(1)` that baked the lag into B — causing a double-lag under the
  runner — was removed.)
- `res.avg_weight` records the mean positive SPY weight (diagnostic).

## 10. Worked example

On day t, SPY's trailing-21-day realized vol annualizes to 20%.
w = 0.16/0.20 = 0.80 → 80% SPY, 20% RF. If vol spikes to 40%, w = 0.40.
In the levered mode with vol at 8%: w = 0.16/0.08 = 2.0 → clipped to
1.5 (150% SPY, −50% cash).

## 11. Reference results (for validation, not for fitting)

From `data/paper_algorithm_map.csv` (1993 → 2026, SPY window):

- `fko_voltime`: **9.72% CAGR / 0.71 Sharpe / −44.38% MaxDD** vs SPY
  buy-and-hold 10.87%/0.59/−55.19% — Sharpe +0.12, MaxDD 11pp shallower.
- `fko_voltime_lev`: **11.31% / 0.71 / −47.57%** — beats buy-and-hold on
  both CAGR and Sharpe.
- `fko_voltime_ewma`: no point estimates recorded; run the file's
  `__main__` (prints per-mode CAGR/Sharpe/MaxDD/avg-weight).
- The papers' own claim is about certainty-equivalent gains vs static
  portfolios (50–200 bps/yr fee), not raw CAGR — the honest test here is
  the head-to-head vs SPY buy-and-hold.

## 12. Known deviations from the papers

1. Single risky asset (SPY) vs the papers' stocks/bonds/gold covariance
   matrix.
2. 21-day rolling realized vol vs the papers' econometric vol models
   (GARCH); the 2003 paper shows realized-vol forecasts work as well or
   better — within the papers' spirit.
3. Fixed 16% target vol vs the papers' utility-maximizing target.
4. Daily rebalance at the close, executed next open.
5. Levered mode is our extension testing the papers' implication that
   mean-variance weights can exceed 1 when conditional vol is very low.

## 13. Pseudocode

```
INPUT: full SPY daily closes C (self-loaded), daily RF series
r = pct_change(C)
cond_vol = rolling(21).std(r) * sqrt(252)            # or EWMA(0.94) on r^2
w_sig = (0.16 / cond_vol).clip(0.0, cap).fillna(0.0)  # decision-date aligned
B = [w_sig -> SPY, 1 - w_sig -> RF]                   # sums to 1.0
X = [pct_change(C).add(1) -> SPY, 1 + RF -> RF]
runner applies one-day lag via B.shift(1); positions held daily
```
