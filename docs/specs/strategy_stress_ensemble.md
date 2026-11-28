# Implementation Spec — Stress Ensemble (Original Research)

**File:** `strategy_stress_ensemble.py` (class `StressEnsemble`)
**Source:** Original research (Oct 2026) — ensemble market-stress regime
detector with allocation overlays. Design discussion in the file docstring:
spot VIX LEVEL is deliberately NOT a sell signal (most of the equity premium
is earned on the ~20% of days following the highest VIX readings); VIX TERM
STRUCTURE (backwardation) is used instead; regime detection is positioned as
risk management, not alpha.
**Replication status:** original research (unmapped in the paper map).
**Spec scope:** all 4 modes in `ENSEMBLE_MODE_REGISTRY` (3 originals +
`stress_defensive_ext`, Nov 24, 2026). The strategy exposes
`stress_score(prices)` publicly so other strategies can read the regime.

## 1. Modes (4)

| Mode | `kind` | Allocation rule (on stress score s in 0-100) |
|---|---|---|
| `stress_voltarget` | voltarget | SPY weight = (0.15 / realized_vol_21d) x (1 - 0.7 x s/100), clipped [0,1]; remainder BIL |
| `stress_defensive` | defensive | s < 30 -> 100% SPY; 30 <= s < 60 -> 50/50 SPY/BIL; 60 <= s <= 80 -> 100% BIL; s > 80 -> 50% GLD / 50% BIL |
| `stress_overlay` | overlay | SPY weight = (1 - s/100) clipped [0,1]; remainder BIL (derivative of a 100% SPY base) |
| `stress_defensive_ext` | defensive | Same rule as `stress_defensive`, with the cash leg VFISX instead of BIL: s < 30 -> 100% SPY; 30 <= s < 60 -> 50/50 SPY/VFISX; 60 <= s <= 80 -> 100% VFISX; s > 80 -> 50% GLD / 50% VFISX |

All modes share the `_TICKERS` roles: `equity = SPY`, `cash = BIL`,
`gold = GLD` — except `stress_defensive_ext`, whose `cash = VFISX` (see
§2). The class is instantiated via `from_registry(mode)`; `__init__`
takes `min_history_days = MIN_HISTORY_DAYS = 300`.

**Extended mode `stress_defensive_ext` (Nov 24, 2026, defensive-extension
program):** BIL → VFISX cash leg; window starts 2006-01-12 (GLD binds
next — the honest limit; see §8 for the pre-2004 gold-proxy check, which
came back negative for this mode). **Fidelity is MATERIAL:** VFISX is
~2y duration vs BIL 1–3mo bills — the "cash" leg itself can fall ~7% in
a rate shock (worst MaxDD −6.87% vs BIL −0.78%; 2022: VFISX −4.7% vs BIL
+1.4%), changing what "defensive" means in 2022-type regimes. Plus the
first ~6 months (2006-01-12 → 2006-07-17) run a 3-component score (^VIX3M
starts 2006-07-17). Returns to the GFC set. The original mode is
unchanged.

## 2. Universe (exact tickers and roles)

| Role (per-algorithm) | Ticker |
|---|---|
| `equity` | SPY (risk asset; vol-target / defensive base) |
| `cash` | BIL (T-bill cash; de-risked remainder) |
| `gold` | GLD (tail hedge; deep-stress sleeve) |

`weights()` builds columns [SPY, BIL, GLD]; any role whose ticker is missing
from X gets zero weight ("keep only available columns nonzero").
`stress_defensive_ext` builds [SPY, VFISX, GLD] instead (`cash = VFISX`
in its registry entry). `__init__` sets `PANEL_UNIVERSE` to the mode's
own three tickers (Nov 24, 2026): without it, the runner's module panel
(BIL included) would bind the ext mode's window to BIL's 2007 inception
even though the mode never holds BIL. Behavior-identical for the original
modes (their tickers are the module panel minus VFISX).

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

**Fail-loud contract (Nov 2026, attempt-34 fix):** a component whose fetch
fails, or whose cache is rejected as stale, RAISES (naming the component)
instead of degrading the score. In attempt 34 the HY leg vanished silently
(stale `fred_daily_cache.csv` tail + failed live FRED download swallowed
into all-NaN) and 58 modes ran on a 3-component score for their whole
history. The coverage thresholds above still drop a component for
legitimate early-history reasons only (e.g. VIX3M starts 2009), and such a
drop is logged as a WARNING naming the component. Under TAA_OFFLINE=1 the
HY leg never attempts a live download: a stale/missing HY cache raises
immediately. The ^VIX/^VIX3M/DX-Y.NYB legs have no local cache read here
(the repo's `vix_cache.csv`/`vix3m_cache.csv` end Oct 30 / Oct 9, 2026 —
stale vs a Nov-20 panel), so under TAA_OFFLINE=1 those downloads are still
attempted (yfinance bypasses the socket block `taa_testdata` installs) and
any failure raises.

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
- **Per-mode panel scope (Nov 24, 2026):** `__init__` sets
  `PANEL_UNIVERSE` to the mode's own `{equity, cash, gold}` tickers, so
  the runner restricts the panel before `prepare_panel` trims it. For
  `stress_defensive_ext` this is what lets the window start 2006-01-12
  (GLD binds) instead of 2008-07-23 (BIL would bind).
- **Baseline-start quirk (Nov 24, 2026):** the original mode's 2008-07-23
  start depends on ffilled holiday rows surviving `prepare_panel` — BIL
  2007-05-30 + 300 rows lands 2008-07-23 on the runner's ffilled weekday
  panel (on a raw-CSV panel it would be 2008-08-06). A panel-construction
  quirk, not a code bug; a future panel rebuild that drops holiday rows
  would shift the baseline start to 2008-08-06. (Also corrected Nov 24:
  ^VIX3M starts 2006-07-17 in the panel, not 2009 as the docstring used
  to say.)
- **Pre-2004 gold-proxy check (Nov 24, 2026, Maulin amendment):** the
  only bullion proxy pre-Nov-2004 in-panel is `GC=F` gold futures (from
  2000-08-30; IAU starts 2005-01-28, SGOL 2009; SGGDX, from 1993, is
  gold MINERS — monthly-return corr 0.86 with GLD — not a bullion
  proxy). A GC=F-spliced test (GC=F pre-2004-11-18, GLD after, scaled
  at switch — the Sadek labeled-inference method) runs 2001-10-24 →
  2026-11-23 at 8.96% / 0.79 / −31.69%. HELD at Jan 2006: the splice is
  real data, but the extension would run the strategy for five years
  with a 3-component score (^VIX3M absent until Jul 2006 — the term
  structure is the VIX leg), and the −31.69% MaxDD shows the degraded
  detector failing to protect in the dot-com bear. Jan 2006 is the
  honest limit for the mode as designed; the spliced variant is
  documented here for a future decision, not implemented.

## 8. Reference results (for validation, not for fitting)

Not recorded per mode in the docstring — re-run before quoting. The docstring
carries only a research-level validation: "Full-library test: 93/257 improved
at 0.5 throttle (+0.05 Sharpe avg, -5.4pp MaxDD avg, ~1% CAGR cost)". No
per-mode CAGR/Sharpe/MaxDD or date range is stated.

Extended mode `stress_defensive_ext` (runner path, re-verified Nov 24,
2026): **10.11% CAGR / 0.94 Sharpe / −16.69% MaxDD**
(2006-01-12 → 2026-11-23). Original mode re-run on the same panel:
11.01% / 1.00 / −14.80% (2008-07-23 → 2026-11-23; MaxDD exact vs
attempt-37's 11.01%/−14.80%).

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
