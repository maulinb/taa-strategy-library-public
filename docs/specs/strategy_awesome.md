# Implementation Spec — Awesome Oscillator (Bill Williams)

**File:** `strategy_awesome.py` (class `AwesomeOscillator`)
**Source:** je-suis-tm/quant-trading, "Awesome Oscillator backtest.py"
(https://github.com/je-suis-tm/quant-trading), 2018 — implementing Bill Williams'
Awesome Oscillator (Williams 1998, "New Trading Dimensions"):
AO = SMA5(median price) − SMA34(median price), median price = (High + Low)/2.
**Replication status:** LABELED RECONSTRUCTION — faithful port of the repo's rule
(long when the AO fast MA ≥ slow MA) with next-day execution and a BIL cash leg.
No published CAGR/Sharpe to validate against.
**Spec scope:** both modes in `AO_MODE_REGISTRY` (= `MODE_REGISTRY`).

## 1. Modes

| Mode | `fast` | `slow` | Rule |
|---|---|---|---|
| `awesome_cross` | 5 | 34 | 100% SPY when SMA5(med) ≥ SMA34(med), else 100% BIL |
| `awesome_zero` | 5 | 34 | 100% SPY when AO > 0, else 100% BIL |
| `awesome_cross_ext` | 5 | 34 | 100% SPY when SMA5(med) ≥ SMA34(med), else 100% TBILL (DTB3-accrued) |
| `awesome_zero_ext` | 5 | 34 | 100% SPY when AO > 0, else 100% TBILL (DTB3-accrued) |

where `AO = SMA5(med) − SMA34(med)`, `med = (High + Low)/2` (daily bars).
**The two modes are mathematically identical except when AO == exactly 0.0:**
`SMA5 ≥ SMA34 ⟺ AO ≥ 0` (cross) vs `AO > 0` (zero). An exact-0.0 print is
measure-zero in floating point, so the reference results are byte-identical
(§11) — expected, not a bug.

## 2. Universe (exact tickers and roles)

| Role | Ticker | Meaning |
|---|---|---|
| `equity` | `SPY` | Risk-on asset |
| `cash` | `BIL` | Cash leg when the oscillator is bearish |

DATA_SOURCES: yahoo `[BIL, SPY]`; parquet `[turtle_etf_ohlc.parquet]` (OHLC);
csv `[taa_prices.csv]` (close returns). Declared `min_history_months=12`.

## 3. Data inputs and point-in-time timing

- **OHLC (self-loaded):** `_load_ohlc()` reads `turtle_etf_ohlc.parquet` via
  `ensure_cache` and extracts SPY's `High`/`Low` via `_ticker_ohlc_v2` — the
  signal is computed on the full cached history regardless of the runner panel.
- **Close returns:** from the passed `prices_daily` if given, else
  `taa_prices.csv`; aligned to the weights on the shared dates
  (`B.index ∩ rets.index`; hard error if empty).
- **Signal calendar:** daily (the AO is a daily-bar system); weights are daily.
- **No lookahead:** rolling means are causal; `w[t]` uses data through close t.

## 4. Signal computation (per day t)

1. `med = (High + Low)/2` on SPY daily bars.
2. `ma_fast = med.rolling(5).mean()`, `ma_slow = med.rolling(34).mean()`
   (default `min_periods` = window → warmup NaN, never zero-filled).
3. `ao = ma_fast − ma_slow`.
4. `awesome_cross`: `w_sig = 1.0` iff `ma_fast ≥ ma_slow` (non-strict) else 0.0.
   `awesome_zero`: `w_sig = 1.0` iff `ao > 0` (strict) else 0.0.
5. `w_sig[ma_slow.isna()] = NaN` — no signal before the 34-bar warmup completes.
6. Convention A (Oct-13 fix): `w = w_sig` unshifted — `B[t]` carries the signal
   decided at close t; the runner's `B.shift(1)` applies the one-day execution
   lag (the old `w_sig.shift(1)` stacked into a two-day stale signal).
7. `B[SPY] = w`, `B[BIL] = 1 − w`; leading-NaN rows trimmed (track record starts
   at the first non-NaN weight).

## 5. Portfolio construction (per day t)

Binary: 100% SPY when the oscillator is bullish, else 100% BIL. Weights sum to
1.0 on every emitted day by construction.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| `awesome_cross` | non-strict `ma_fast ≥ ma_slow` → long on equality |
| `awesome_zero` | strict `ao > 0` → flat on exact zero |
| Warmup | NaN (no signal), never zero-filled or forward-filled into a position |

## 7. Gates/filters

None — pure oscillator cross/zero-line rule.

## 8. Warmup, validity, and start of track record

- **Warmup:** 34 daily bars for `ma_slow` (declared `min_history_months=12`).
- **Validity:** signal exists iff `ma_slow` is non-NaN; leading NaN rows trimmed.
- **Track record start:** first non-NaN weight date, intersected with the price
  panel; reference start **2007-05-30** (runner panel trim on the discovery
  tickers SPY/BIL).
- **Panel contract (Oct 18, 2026):** signals are SELF-LOADED from the OHLC cache
  (full history — the 34-bar warmup always completes on real data); the runner
  panel only supplies SPY/BIL close returns, aligned on shared dates. The
  runner's pre-trim cannot harm the signal. No code follow-up needed.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** daily — the book flips 100% SPY ↔ 100% BIL on signal
  changes; otherwise held.
- **Signal → execution:** Convention A. `run_daily_direct` returns decision-date
  weights; the runner's `B.shift(1)` executes next day. (Standalone `main()`
  applies `.shift(1)` explicitly since no runner is present.)

## 10. Worked example

SPY daily bars (illustrative): the 5-bar median-price average has sat above the
34-bar average for a month (`w = 1`, holding SPY). After a sharp selloff,
`SMA5(med)` drops to exactly the level of `SMA34(med)`:
- `awesome_cross`: `ma_fast ≥ ma_slow` still true → stays long SPY.
- `awesome_zero`: `ao = 0`, not `> 0` → flips to 100% BIL.
The next day, if the fast average ticks one cent below the slow, both modes are
flat. (In practice the two modes' tracks differ only on such knife-edge days.)

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`, matched by File):

| Mode | Window | CAGR | Sharpe | MaxDD |
|---|---|---|---|---|
| `awesome_cross` | 2007-05-30 → 2026-10-16 | 6.28% | 0.56 | −22.91% |
| `awesome_zero` | 2007-05-30 → 2026-10-16 | 6.28% | 0.56 | −22.91% |

Identical figures are expected (§1) — the modes differ only when AO prints
exactly 0.0. (Strategy-specific: `data/awesome_validation_20261012.csv`; the
Oct-13 audit removed a double-shift — re-validate on the next full run per the
file docstring.)

## 12. Known deviations from the paper

1. Next-day execution (the original repo rule trades same-day).
2. BIL cash leg (repo has no cash-leg specification in our port).
3. SPY only (single-market application).

## 13. Pseudocode

```
INPUT: SPY High/Low from turtle_etf_ohlc.parquet (self-loaded, full history);
       SPY/BIL closes from panel or taa_prices.csv
med = (High + Low) / 2
ma_fast = med.rolling(5).mean(); ma_slow = med.rolling(34).mean()   # causal
ao = ma_fast - ma_slow
if mode == awesome_cross: w_sig = (ma_fast >= ma_slow).astype(float)
else:                     w_sig = (ao > 0).astype(float)
w_sig[ma_slow.isna()] = NaN
w = w_sig                                    # Convention A, no internal shift
B = {SPY: w, BIL: 1 - w}; trim leading NaN rows
idx = B.index ∩ close-returns.index          # hard error if empty
X_d = gross daily returns on idx
# runner applies B.shift(1): signal at close t earns from t+1
```

## _ext modes (Nov 25, 2026 — low-drawdown batch D2)

Held BIL cash legs are replaced by the synthetic DTB3-accrued T-bill series
(`TBILL`, built from FRED DTB3 via `load_fred_with_fallback(force_local=True)`,
monthly rate DTB3%/12 spread geometrically across trading days, PIT-fixed;
same construction as `strategy_shu_jump.py`). Signals, thresholds and
allocations are identical to the originals; the only changes are the cash
leg (and, where noted, same-index fund swaps). Originals untouched.
All figures are total-return legs from the trial-2 FILE_FILTER grading run
(end 2026-11-23); overlap is the overlap-window (original's window) CAGR
difference vs the original's throttled runner figure.

| Mode | Window | CAGR / Sharpe / MaxDD-d | Overlap dCAGR | Notes |
|---|---|---|---|---|
| `awesome_cross_ext` | 1993-03-18->2026-11-23 | 5.82% / 0.5229 / -23.28% | +0.02pp | No discrepancy. |
| `awesome_zero_ext` | 1993-03-18->2026-11-23 | 5.82% / 0.5229 / -23.28% | +0.02pp | No discrepancy. |
