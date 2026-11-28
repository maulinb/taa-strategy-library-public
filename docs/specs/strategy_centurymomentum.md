# Implementation Spec — Century Momentum (BestFolio, 2026)

**File:** `strategy_centurymomentum.py` (class `CenturyMomentum`)
**Source:** BestFolio Research (2026), "Century Momentum" strategy card;
research note "Five Momentum Strategies, One Backtested to 1928"
(https://bestfolio.app/blog/five-momentum-strategies-1928); September 2026
TAA Scoreboard batch post. Card verified Oct 9, 2026 — fully specified.
**Replication status:** verified replication (of the rule; window differs —
see §12).
**Spec scope:** the `CenturyMomentum` class and its single registry mode
`centurymomentum_standard`.

## 1. Modes

| Mode | Sleeve | Safe asset | Trend rule |
|---|---|---|---|
| `centurymomentum_standard` | 100% SPMO | 100% IEF | SPMO month-end close > its 10-month SMA → SPMO, else IEF |

Parameters: `trend_months = 10`; ticker roles `{"sleeve": "SPMO",
"safe_asset": "IEF"}`; `min_history_months = trend_months + 1 = 11`.

## 2. Universe (exact tickers and roles)

`sleeve` = **SPMO** (Invesco S&P 500 Momentum ETF — the live momentum
sleeve and the trend-signal asset); `safe_asset` = **IEF** (iShares 7–10
Year Treasury, the 10-year Treasury proxy). `investable =
sorted({SPMO, IEF})`. Missing assets raise `ValueError`.

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes. `run(S)` → `strip_until_all_tickers_valid(S)`
  → `run_daily_direct(S_clean)`.
- **Signal calendar:** month-ends via `groupby(period("M")).tail(1)` on the
  daily panel.
- **Trend input:** SPMO month-end closes only; the 10-month SMA is
  `sleeve_m.rolling(10).mean()` (simple moving average of the 10 most recent
  month-end closes, including the signal month).

## 4. Signal computation (per signal date T = month-end)

1. `px = SPMO close at T`, `trend = SMA10 at T`.
2. If either is NaN → `w_IEF = 1.0` (**pre-start fallback only** — these
   rows are discarded by the valid-start truncation, §8).
3. Else if `px > trend` (strict) → `w_SPMO = 1.0`.
4. Else → `w_IEF = 1.0`.

One risk asset, one safe asset, one trend switch checked once a month.
Monthly weights are asserted to sum to 1.0 (atol 1e-10) on every row —
including pre-start fallback rows; violation raises `RuntimeError`.

## 5. Portfolio construction (per signal date T)

Binary 100% positions: all-in SPMO above its 10m average, all-in IEF below.
No blends, no partial exposure.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Above/below | Strict `>` for SPMO; close exactly == SMA10 → IEF |
| Missing data | 100% IEF fallback row (pre-start only; truncated before the track record) |

## 7. Gates/filters

The 10-month trend switch is the only gate. No other filters.

## 8. Warmup, validity, and start of track record

- **Warmup:** `compute_valid_start_date` requires `trend_months + 1 = 11`
  monthly observations per asset; the track record starts at the max across
  assets. SPMO's inception (Oct 2015) binds → first valid signal
  **2016-08-31** (matches the published Start exactly).
- **Panel contract:** DEFAULT — benign. `run()` strips to
  all-tickers-valid (SPMO Oct 2015 binds); the 10-month SMA for the first
  signal uses 10 post-strip SPMO month-ends, so the strip destroys no
  history the signal needs (bucket (a)). The daily panel is then cut to
  `start_date` and monthly weights are ffilled onto it. No
  `prepare_panel` override needed.
- Class-level `min_history_months = 11`.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly — positions for the NEXT month are set at
  each month-end (no lookahead).
- **Signal → execution:** Convention A — `B_d[t]` holds the weights decided
  at close t; the runner's `B.shift(1)` executes from the next trading day.
  (The pre-2026-10-13 inner `.shift(1)` was removed — it had double-lagged
  signals to t+2 under the runner.)

## 10. Worked example

SPMO month-end closes, 10m SMA = 62.40 at month-end T; SPMO closes at 64.10
→ 64.10 > 62.40 → **100% SPMO** for next month. Next month-end: SPMO
closes 60.20 vs SMA 62.90 → **100% IEF**. A momentum crash (SPMO falls
faster than the market) exits late by construction — the monthly signal is
already a month behind the turn, which is the strategy's documented
whipsaw/crash-lag cost.

## 11. Reference results (for validation, not for fitting)

**Oct 17, 2026 full-library run** (`data/final_summary_report.csv`):

| Mode | Window | CAGR | Sharpe | MaxDD |
|---|---|---|---|---|
| `centurymomentum_standard` | 2016-08-31 → 2026-10-16 | **14.31%** | **0.90** | **−27.33%** |

The file's validation (15.87% / 0.98 / −26.71%, 2016-08-31 → 2026-10-08)
**pre-dates the 2026-10-13 double-shift fix** ("re-validate before quoting
the figures above") — the table above is canonical. Cross-checks from the
file (pre-fix run): Sep 2026 +3.22% vs BestFolio Scoreboard +3.20%;
YTD-2026 +8.87% vs Scoreboard +6.70%.

## 12. Known deviations from the source

1. **Real SPMO only** (Oct-2015 inception): BestFolio's published 1928
   backtest splices the Fama-French top-decile US momentum portfolio
   (1927+) in front of SPMO — no synthetic history here, so the window
   starts 2016. The rule itself has no deviations.
2. **IEF** as the 10-year Treasury proxy.

## 13. Pseudocode

```
INPUT: daily closes for SPMO, IEF
S = strip_until_all_tickers_valid(S)              # SPMO Oct-2015 binds
M = last row of each calendar month                # signal dates
sleeve_m = SPMO closes at M;  sma10 = sleeve_m.rolling(10).mean()
for T in M:
    px, trend = sleeve_m[T], sma10[T]
    if isnan(px) or isnan(trend):  w = {IEF: 1.0}        # pre-start fallback; truncated later
    elif px > trend:               w = {SPMO: 1.0}       # strict >
    else:                          w = {IEF: 1.0}
    assert sum(w) == 1.0
    emit w as signal-date weights for T
start = max over assets of (11th monthly observation)    # 2016-08-31
B_d = monthly weights ffilled onto daily panel from start  # Convention A: runner's shift(1) executes
```
