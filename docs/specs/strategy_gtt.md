# Implementation Spec — Growth-Trend Timing (GTT)

**File:** `strategy_gtt.py` (class `GTT_Strategy`)
**Source:** Philosophical Economics (Jesse Livermore), "Growth-Trend Timing"
(blog). Two variants exist; the file documents an AllocateSmartly card for
the redux variant ("GTT – UE Rate"):
https://allocatesmartly.com/list-of-strategies/
**Replication status:** verified (on revised, not real-time, econ data —
see §12).
**Spec scope:** both registry modes (`original`, `redux`) of the single
class. Paper-map row 23 describes the original rule as "retail sales AND
industrial production both falling" — that prose is stale; the code uses
**OR** (per the AllocateSmartly spec; the file's own docstring records the
correction).

## 1. Modes

| Mode | Recession signal | Trend filter |
|---|---|---|
| `original` | RRSFS YoY < 0 **OR** INDPRO YoY < 0 | SPY below 200-day SMA → BIL |
| `redux` | UNRATE > 12-month (252-day) SMA | SPY below 200-day SMA → BIL |
| `original_ext` | RRSFS YoY < 0 **OR** INDPRO YoY < 0 | SPY below 200-day SMA → TBILL (DTB3-accrued) |
| `redux_ext` | UNRATE > 12-month (252-day) SMA | SPY below 200-day SMA → TBILL (DTB3-accrued) |

Both modes share the same final rule: **stay in SPY unless (recession AND
SPY below trend) — only then move to BIL.** Binary 100%/0% positions; no
partial allocation.

## 2. Universe (exact tickers and roles)

Both registry entries carry `tickers = {"risky": "SPY", "safe": "BIL"}`:
- `risky` → SPY
- `safe` → BIL

**Econ inputs (not held):** FRED series `RRSFS` (real retail & food
services sales), `INDPRO` (industrial production), `UNRATE`
(unemployment rate) — loaded via `data_loader.load_fred_with_fallback`
inside `run()` when no `econ_dict` is passed (2026-10-15 fix: the
registry path calls `run(prices)` with no econ data).

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes for SPY and BIL.
- **Econ series:** monthly FRED data, `reindex`ed to the daily price index
  and forward-filled (constant within a month, jumps on release).
- ⚠️ **No publication lag:** the revised FRED series are used *as dated* —
  RRSFS/INDPRO are released ~2–4 weeks after the reference month, UNRATE
  ~1 week after — so the recession signal is effectively that much *early*
  vs what was knowable in real time. This is a deliberate, documented
  choice (matches the source blog's own revised-data backtest); the code
  must NOT be "fixed" with a lag without re-validating the verified status.
- The signal at day t uses data ≤ t (daily loop, causal).

## 4. Signal computation (per day t)

**Trend filter:** `sma200 = SPY.rolling(200).mean()` on daily closes;
`price_above_trend = SPY > sma200` (strict `>`).

**Recession signal:**
- `original`: `rrsfs_yoy = RRSFS / RRSFS.shift(252) − 1`; `indpro_yoy`
  likewise (252 trading days ≈ 1 year). `recession = (rrsfs_yoy < 0) |
  (indpro_yoy < 0)` — strict `< 0`, **OR**.
- `redux`: `unrate_sma = UNRATE.rolling(252).mean()`;
  `recession = UNRATE > unrate_sma` — strict `>`.

**Allocation rule** (per day t, t ≥ 252):

if not recession[t] or price_above_trend[t]:  → 100% SPY
else:                                          → 100% BIL

i.e. exit to cash only on the conjunction (recession AND below trend).
The first 252 days default to 100% BIL (warmup).

## 5. Portfolio construction

Binary: the whole portfolio is in SPY or BIL each day. No position sizing
beyond the 0/1 split; weights always sum to 1.0.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Trend | strict `SPY > SMA200` stays risky; at equality → BIL |
| Original recession | strict `< 0` YoY, **OR** of the two series |
| Redux recession | strict `UNRATE > SMA252` |
| Early history (t < 252) | 100% BIL |
| NaN SMA (t < 200) | inside the 252-day warmup → 100% BIL |

## 7. Warmup, validity, and start of track record

- `min_history_days=252` is passed to `Algo` (documentation-only; the class
  implements its own warmup). The daily loop starts at t=252; rows 0–251
  are 100% BIL.
- `run()` self-trims: `prices = prices[[SPY, BIL]].ffill().dropna(how="any")`
  — the track record starts at the first date where **both** SPY and BIL
  have data (BIL inception, 2007-05-30). The 2026-10-13 audit fix: the old
  code ran from SPY inception with BIL NaN, giving the cash leg a
  fabricated 0% for 1993–2007. Library figures before 2026-10-13 are
  invalid for the pre-2007 window — re-run before quoting.
- YoY shifts need 252 trading days of econ history as well.

## 8. Rebalance schedule and execution timing

- **Daily** signals and daily (binary) rebalance.
- `B[t]` = position decided at close t (causal; no internal shift in
  `run()`). The runner applies the library-standard single execution lag
  (T+1); the standalone `main()` applies `B.shift(1)` explicitly. Signals
  are computed from close-t data and take effect the next trading day.

## 9. Costs

No transaction costs, slippage, or fees modeled. Daily binary switching
could generate turnover costs in live trading — not modeled.

## 10. Panel contract

`GTT_Strategy` does **not** override `Algo.prepare_panel` — **default
contract** (runner trims to the common valid period). Additionally,
`run()` hard-selects the two traded columns and applies
`.ffill().dropna(how="any")` itself, so the strategy's effective panel is
always SPY+BIL on their common valid period regardless of what the runner
hands it. No strategy needs pre-trim warmup history (all windows are
trailing), so pre-trim is harmless.

## 11. Reference results (for validation, not for fitting)

- `redux` (UNRATE): **11.57% CAGR / −33.72% MaxDD**
  (1993-01-29 → 2026-10-09). **STALE — do not quote as current:** these
  figures predate the 2026-10-13 audit fix. The code's `run()` does
  `prices[[SPY, BIL]].ffill().dropna(how="any")`, so the track record starts
  at BIL inception (2007-05-30); a 1993-01-29 start is impossible under the
  current code (the pre-fix cash leg earned a fabricated 0% for 1993–2007).
  Re-run on the honest window before quoting.
- `original` (RRSFS+INDPRO): **11.15% CAGR / −36.41% MaxDD** (same window).
  **STALE — same caveat as above.**
- No hard published numbers from the source to validate against ("compare
  vs SPY B&H / SPY-200D on a common window").
- Paper-map row 23 still describes the original recession rule with the
  stale AND prose — superseded by the OR documented here.

## 12. Known deviations from the source

1. **Trend filter is a 200-DAY SMA of daily closes**, not AllocateSmartly's
   10-month SMA of monthly closes (200d ≈ 9.5 months — close but not
   identical).
2. **Revised, not real-time, econ data** with no publication lag (§3) —
   deliberate, matches the source blog's own backtest.
3. **Econ series are forward-filled to daily** (constant within month).
4. Recession original = RRSFS YoY<0 **OR** INDPRO YoY<0 (paper-map row 23's
   AND prose is wrong).

## 13. Pseudocode

```
INPUT: daily closes for SPY, BIL (self-trimmed to common valid, §10);
       monthly FRED RRSFS, INDPRO, UNRATE (ffilled to daily, as-dated)
P = SPY closes
sma200 = rolling 200d mean of P
above = P > sma200                                            # strict
if mode == original:
    recession = (RRSFS/RRSFS.shift(252) - 1 < 0) | (INDPRO/INDPRO.shift(252) - 1 < 0)
else:  # redux
    recession = UNRATE > rolling 252d mean of UNRATE
w = 0
for t in 0..T-1:
    if t < 252:                       w[t] = BIL
    elif not recession[t] or above[t]: w[t] = SPY
    else:                             w[t] = BIL
# B[t] = decision at close t; runner/main applies the T+1 execution lag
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
| `original_ext` | 1993-01-29->2026-11-23 | 11.14% / 0.7793 / -36.49% | -0.55pp (0.00pp post-warmup) | KNOWN DISCREPANCY: original forced 100% cash first 252 trading days (early-GFC warmup); _ext is the honest series. |
| `redux_ext` | 1993-01-29->2026-11-23 | 11.99% / 0.8562 / -24.96% | -1.06pp (-0.01pp post-warmup) | KNOWN DISCREPANCY: original forced 100% cash first 252 trading days; _ext is the honest series. |
| `GTT_Strategy_ext` | 1993-01-29->2026-11-23 | 11.14% / 0.7793 / -36.49% | -0.55pp (0.00pp post-warmup) | Identical to original_ext by construction; same warmup KNOWN DISCREPANCY. |
