# Implementation Spec — Stress Ensemble (Original Research)

**File:** `strategy_stress_ensemble.py` (class `StressEnsemble`)
**Source:** Original research (Oct 2026) — ensemble market-stress regime
detector with allocation overlays. Design discussion in the file docstring:
spot VIX LEVEL is deliberately NOT a sell signal (most of the equity premium
is earned on the ~20% of days following the highest VIX readings); VIX TERM
STRUCTURE (backwardation) is used instead; regime detection is positioned as
risk management, not alpha.
**Replication status:** original research (unmapped in the paper map).
**Spec scope:** all 3 modes in `ENSEMBLE_MODE_REGISTRY`. The strategy exposes
`stress_score(prices)` publicly so other strategies can read the regime.

## 1. Modes (3)

| Mode | `kind` | Allocation rule (on stress score s in 0-100) |
|---|---|---|
| `stress_voltarget` | voltarget | SPY weight = (0.15 / realized_vol_21d) x (1 - 0.7 x s/100), clipped [0,1]; remainder BIL |
| `stress_defensive` | defensive | s < 30 -> 100% SPY; 30 <= s < 60 -> 50/50 SPY/BIL; 60 <= s <= 80 -> 100% BIL; s > 80 -> 50% GLD / 50% BIL |
| `stress_overlay` | overlay | SPY weight = (1 - s/100) clipped [0,1]; remainder BIL (derivative of a 100% SPY base) |

All modes share the `_TICKERS` roles: `equity = SPY`, `cash = BIL`,
`gold = GLD`. The class is instantiated via `from_registry(mode)`; `__init__`
takes `min_history_days = MIN_HISTORY_DAYS = 300`.

## 2. Universe (exact tickers and roles)

| Role (per-algorithm) | Ticker |
|---|---|
| `equity` | SPY (risk asset; vol-target / defensive base) |
| `cash` | BIL (T-bill cash; de-risked remainder) |
| `gold` | GLD (tail hedge; deep-stress sleeve) |

`weights()` builds columns [SPY, BIL, GLD]; any role whose ticker is missing
from X gets zero weight ("keep only available columns nonzero").

## 3. Stress score (0-100, daily)

`stress_score(prices, smooth=True)`: equal-weighted average of the available
0-100 components, then **lagged 1 day** (`score.shift(1)`), then smoothed with
a causal 5-day moving average (`_hysteresis_smooth`; default on). Components
are skipped gracefully when data is unavailable — the score averages the
rest; rows with zero available components are NaN. All inputs use data through
t-1 only.

Components (each mapped 0-100, piecewise linear, clipped):

1. **VIX term structure:** ratio = ^VIX / ^VIX3M (> 1 = backwardation = stress).
   Map: 0.85 -> 0, 1.0 -> 50, 1.2 -> 100 (piecewise linear; ratio clipped to
   [0.5, 1.5] first). Needs > 100 valid points to be included.
2. **HY credit spread:** FRED BAMLH0A0HYM2 (daily), z-scored vs 252-day
   rolling mean/std. Map: z = -1 -> 0, z = 0 -> 50, z = +2 -> 100. Needs
   > 300 valid points (so the z-score exists); the docstring notes BAMLH0A0HYM2
   only serves ~3y of daily history via this path, so this component is
   skipped until ~252d of history exist (~Oct 2024) (A3).
3. **Dollar strength:** DX-Y.NYB 60-day percent change, z-scored vs 252-day
   rolling. Map: linear, z = -1 -> 0, z = +2 -> 100 (`100*(z+1)/3`). Needs
   > 400 valid DXY points. Covers 2006+.
4. **Yield curve:** FRED GS10 - TB3MS (10Y-3M, %). Map: +2.0% -> 0, 0% -> 70,
   -1.0% -> 100 (piecewise linear). Needs > 12 valid points each.

**Point-in-time handling:** GS10/TB3MS are monthly and get a 1-month
publication lag — `month_end(s.dropna(), "last").shift(1)` then forward-filled
to daily (A4; same treatment as strategy_sentinel.py). BAMLH0A0HYM2 goes
through `_fred_daily`, which reads/writes the persistent cache
`./data/fred_daily_cache.csv` (`DATA_SOURCES["csv"]`).

## 4. Data inputs

- VIX/VIX3M: Yahoo `^VIX`, `^VIX3M` (downloaded live in `_load_inputs` via
  yfinance — network at run time).
- Dollar: Yahoo `DX-Y.NYB`.
- Prices for allocation: the runner's panel (SPY, BIL, GLD).
- FRED: BAMLH0A0HYM2 (daily, cached), GS10, TB3MS (monthly, lagged).
  `DATA_SOURCES`: yahoo = [BIL, GLD, SPY]; fred = [BAMLH0A0HYM2, GS10, TB3MS];
  csv = [fred_daily_cache.csv].
- **Input caching:** `_load_inputs(start, end)` caches per (start, end) tuple
  in `_INPUT_CACHE`; the FRED daily cache persists on disk.

## 5. Allocation details (in `weights(X)`)

- Score s is masked off before `MIN_HISTORY_DAYS` (300) trading days
  (`ok.iloc[:300] = False`); B is zero before that.
- `stress_voltarget`: `w_spy = (0.15 / rvol_21d) * (1 - 0.7*s/100)`,
  clipped [0,1], NaN -> 0. rvol = SPY daily pct-change rolling-21 std x sqrt(252).
  `B[SPY] = w_spy`, `B[BIL] = 1 - w_spy`. (Vol target 15%, scaled down up to
  70% as stress -> 100.)
- `stress_defensive`: piecewise per the table in Section 1; score NaN or
  < 30 -> 100% SPY (default). Note boundary semantics from the CODE: the
  [60,80] bucket is `w_bil[(s >= 60) & (s <= 80)] = 1.0` and the tail is
  `s > 80` — so exactly s = 80 is 100% BIL, above 80 is 50/50 GLD/BIL.
- `stress_overlay`: `scale = (1 - s/100).clip(0,1).fillna(1.0)`; SPY = scale,
  BIL = 1 - scale. (A5: derivative of a 100% SPY base.)

## 6. Rebalance schedule and execution timing

Daily: `weights(X)` returns a full daily weight frame; the runner executes
with its standard timing (the library's T+1 convention applies — the weight
at t earns from t+1). No explicit monthly schedule; positions update daily as
the smoothed score moves.

## 7. Warmup and panel contract

- `MIN_HISTORY_DAYS = 300` (module constant; comment: "need 252d z-score +
  60d dollar change windows"). Weights are zero for the first 300 trading
  days of X.
- **Panel contract:** the strategy does NOT override `Algo.prepare_panel`; it
  uses the runner's default panel for the ALLOCATION (X = SPY/BIL/GLD prices
  from the runner frame). BUT the stress-score INPUTS are self-loaded over the
  network (yfinance for VIX/VIX3M/DXY; FRED via pandas_datareader with a disk
  cache) inside `_load_inputs`, keyed on the panel's (start, end) — so the
  stress computation is independent of the runner's trim. The runner's
  pre-trim only determines the allocation track record's start; the 300-day
  warmup zeros handle indicator history.

## 8. Reference results (for validation, not for fitting)

Not recorded per mode in the docstring — re-run before quoting. The docstring
carries only a research-level validation: "Full-library test: 93/257 improved
at 0.5 throttle (+0.05 Sharpe avg, -5.4pp MaxDD avg, ~1% CAGR cost)". No
per-mode CAGR/Sharpe/MaxDD or date range is stated.

## 9. Known deviations / ambiguities

1. A1: equal component weights (no fitted weighting; avoids overfit).
2. A2: piecewise-linear maps and thresholds (0.85/1.0/1.2, z=-1/+2, curve
   +2/0/-1) are round-number heuristics, not fitted.
3. A3: HY component needs 252d of history; skipped until ~Oct 2024 via this
   API path — so pre-2024 the score is a 3-component average.
4. A4: GS10/TB3MS monthly, forward-filled to daily, with 1-month publication
   lag.
5. A5: `stress_overlay` is a derivative of 100% SPY.
6. **FLAG — score lag + smoothing (code follows):** the documented "data
   through t-1" is implemented as an explicit `.shift(1)` AFTER averaging the
   components, and the default 5-day moving average is applied on top of the
   lagged score. Both are causal (use data <= t only), but a builder should
   note the ordering: lag first, then smooth.
7. **FLAG — 80-boundary:** exactly s = 80 maps to 100% BIL (not the GLD
   sleeve); `s > 80` is the GLD/BIL 50-50 trigger. Round-number edge —
   follow the code.

## 10. Pseudocode

```
INPUT: daily closes X for [SPY, BIL, GLD]; network: ^VIX, ^VIX3M, DX-Y.NYB, FRED
ratio = ^VIX / ^VIX3M;  c1 = piecewise(ratio: 0.85->0, 1.0->50, 1.2->100)
z_hy  = zscore(BAMLH0A0HYM2, 252);  c2 = piecewise(z: -1->0, 0->50, 2->100)
chg   = DXY.pct_change(60); z = zscore(chg, 252); c3 = 100*(z+1)/3 clipped
curve = GS10_lagged1m - TB3MS_lagged1m; c4 = piecewise(+2%->0, 0%->70, -1%->100)
s = mean(available c_i) over comps; shift(1); 5d causal MA (smooth=True)
B = zeros; B[:300] = 0
voltarget:  w = clip(0.15/rvol21 * (1 - 0.7*s/100), 0, 1); SPY=w, BIL=1-w
defensive:  s<30: SPY=1; 30<=s<60: SPY=BIL=0.5; 60<=s<=80: BIL=1; s>80: GLD=BIL=0.5
overlay:    scale = clip(1 - s/100, 0, 1); SPY=scale, BIL=1-scale
```
