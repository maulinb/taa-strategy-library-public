# Implementation Spec — TQQQ/QQQ 200MA Band (+4%/−3%)

**File:** `strategy_tqqqband.py` (class `TQQQBand`)
**Registry constant:** `TQQQBAND_MODE_REGISTRY` (2 modes; not named `MODE_REGISTRY` —
discovered via the runner's `registry_for_class`).
**Source:** XXXMrHOLLYWOOD (r/TQQQ) via BestFolio card
(https://bestfolio.app/blog/taa-scoreboard-2026-09); vol-scaled variant from
BestFolio "A wider trend band can create a deeper drawdown".
**Replication status:** community spec.
**Spec scope:** both modes. Daily trend-band system with hysteresis on a signal
ticker; all-in/all-out between an aggressive and a defensive leg.

## 1. Modes

| Mode | aggressive | defensive | signal | sma_days | Band rule |
|---|---|---|---|---|---|
| `tqqqband_standard` | TQQQ | QQQ | SPY | 200 | Enter (→TQQQ) if `SPY > 1.04 × SMA200`; exit (→QQQ) if `SPY < 0.97 × SMA200`; hold between |
| `tqqqband_volscaled` | TQQQ | BIL | QQQ | 200 | Symmetric buffer `buf = clip(0.09 − 0.075 × vol_pctile, 0.005, 0.20)`; enter if `QQQ > SMA200×(1+buf)`; exit if `QQQ < SMA200×(1−buf)`; hold between |

`vol_pctile` = percentile rank of the current 20-trading-day realized vol of log
returns against the prior 756 trading days (PIT: `(window ≤ v).mean()` on the
trailing window ending at t). `vol_scaled` mode has `enter_pct`/`exit_pct = None`.

## 2. Tickers and roles

| Mode | aggressive | defensive | signal |
|---|---|---|---|
| `tqqqband_standard` | TQQQ | QQQ | SPY |
| `tqqqband_volscaled` | TQQQ | BIL | QQQ |

`investable = [aggressive, defensive]`; `required = investable + [signal]`.
`DATA_SOURCES["yahoo"] = ["BIL", "QQQ", "SPY", "TQQQ"]`.

## 3. Signal computation (daily, close t, using data through t)

1. `sma = signal.rolling(200).mean()`.
2. Standard mode: `enter = sig > sma×1.04`; `exit_ = sig < sma×0.97`; valid where sma non-NaN.
   Vol-scaled mode: `enter = sig > sma×(1+buf)`; `exit_ = sig < sma×(1−buf)`; valid
   where sma and buf non-NaN.
3. Hysteresis state machine (1 = aggressive, 0 = defensive): initial state at the
   first valid date = aggressive iff already above the entry band, else defensive
   (**documented assumption**). Each day: `enter` → 1; `exit_` → 0; else hold prior.
4. `B[aggressive] = 1` where state = 1; `B[defensive] = 1` where state = 0.

## 4. Execution timing

`run_daily_direct`: drops to the first date where **all required tickers** have
data; `B` holds **decision-date** weights — "Signal on close t applies to t+1 (no
lookahead)" via the runner's `B.shift(1)`. `X` = daily gross returns of the
investable legs. `run(S)` strips via `strip_until_all_tickers_valid(S)` first.
Real fund history only: TQQQ launched 2010-02-11, so the honest window starts
late 2010 (200d warmup). No simulated pre-inception proxies.

## 5. Warmup, validity, panel contract

- `min_history_days = sma_days + 1 = 201`. Effective: 200d SMA; vol-scaled mode
  additionally needs 756d of 20d-vol history for the percentile (≈ 3y + 200d).
- No weights before the first valid date; raises `ValueError` if required tickers
  are missing or no valid signal date exists.
- **Panel contract:** no `prepare_panel` override → runner default panel, plus the
  class's own strip-to-all-valid (both in `run()` and inside `run_daily_direct`).

## 6. Rebalance schedule

Daily: the state machine is evaluated on every close; trades only on band
crossings (hysteresis suppresses whipsaw); positions applied the next trading day.

## 7. Reference results (for validation, not for fitting)

- **Ours (`tqqqband_standard`): 39.46% CAGR / 0.83 Sharpe / −59.85% MaxDD**
  (2010-11-24 → 2026-10-12; re-run 2026-10-12, `main()` now uses the runner's
  t+1 formula).
- Scoreboard (Sep 2026): Sep ours 8.71% vs 8.70% (exact); YTD2026 ours 24.19% vs
  20.10%. The card's long simulated series shows a −95.8% drawdown (a consequence
  of the wide band + leverage on simulated pre-inception data, not our window).
- Strategy-specific: `data/bestfolio_october_replication_long.csv`,
  `data/letf_validation.csv`. Paper map: `data/paper_algorithm_map.csv`.

## 8. Known deviations / ambiguity flags

1. **Superseded figures:** the "WHEN IT WORKS" section quotes 39.56%/0.8278
   (→ 2026-10-09) — superseded by the 2026-10-12 re-run in §7 (39.46%/0.83).
2. **Initial-state rule** (aggressive iff above +4% band at inception) is a
   documented assumption, not from the source.
3. Vol-scaled buffer parameters (0.09, 0.075, clip [0.005, 0.20], 756d ranking
   window) are from the BestFolio volatility-scaled-band article as implemented —
   no separate published backtest figures to validate against in the docstring.

## 9. Pseudocode

```
INPUT: daily panel P (required tickers present)
px = P[required].dropna()              # first date all tickers valid
sma = signal.rolling(200).mean()
buf = standard ? (enter=1.04, exit=0.97)
     : clip(0.09 - 0.075*pctile(vol20 vs prior 756), 0.005, 0.20)
state(first_valid) = 1 if sig > sma*(1+enter_buf) else 0
for t > first_valid:
    if sig(t) > sma(t)*(1+enter_buf): state = 1
    elif sig(t) < sma(t)*(1-exit_buf): state = 0
    B[t] = 1 in state? aggressive : defensive
# runner: returns = (B.shift(1) * (X-1)).sum(axis=1)
```

**Maintenance:** logic/threshold/universe/rebalance/data changes → update the
docstring sections per the file's maintenance note.
