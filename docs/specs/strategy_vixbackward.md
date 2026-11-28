# Implementation Spec — VIX Futures Backwardation Contrarian (Fassas & Hourvouliades 2019)

**File:** `strategy_vixbackward.py` (class `VIXBackward`)
**Source:** Fassas, A.P. & Hourvouliades, N.L. (2019). "VIX Futures as a
Market Timing Indicator." Journal of Risk and Financial Management
12(3), 113. DOI: 10.3390/jrfm12030113 (open access; full text read).
**Replication status:** verified replication of the paper's finding as a
signal; the trading rules are our construction on top of it.
**Spec scope:** the `VIXBackward` class and its 2 registry modes. The
paper's core finding runs OPPOSITE to `strategy_vixterm.py` (which treats
backwardation as defensive); this file implements the peer-reviewed
direction: backwardation is a CONTRARIAN BUY signal.

## 1. Modes

| Mode | `rule` | Description |
|---|---|---|
| `vixback_contra` | `contra` | Backwardation → 100% SPY; else 100% SHY |
| `vixback_reentry` | `reentry` | State machine: VIX > 80th pct (expanding) → SHY; re-enter SPY on VIX normalization OR backwardation |

Ticker roles (per-algorithm): `{"equity": "SPY", "cash": "SHY",
"spot": "^VIX", "mid": "VIX3M"}`.

## 2. Universe (exact tickers and roles)

- **equity:** `SPY` (risk-on leg).
- **cash:** `SHY` (defensive leg; dashboard convention 3m T-bill proxy).
- **spot:** `^VIX` (VIX spot index — front of the curve).
- **mid:** `VIX3M` (CBOE 3-month VIX — back of the curve; the cleanest
  free proxy for the paper's 7-futures term structure).
- Only SPY/SHY ever carry weight; the monthly book has exactly the two
  columns `[SHY, SPY]` (sorted).

## 3. Data inputs and point-in-time timing

- **Term slope (daily):** slope(t) = VIX3M(t) − VIX(t). Sign matches the
  paper's OLS beta: slope < 0 ⟺ backwardation-like (front inverted).
- **Defensive trigger (reentry mode):** expanding-window 80th percentile
  of daily VIX, `min_periods=252` (`WARMUP_DAYS`); computed on the full
  daily series, evaluated at month-ends (expanding ⇒ PIT: the value at T
  uses data ≤ T only).
- **Month-ends:** per series, `dropna().groupby(to_period("M")).tail(1)`
  (actual last trading day with data), deduped; the percentile series is
  reindexed onto the slope month-ends.
- **Runner-panel fallback (#26 pattern):** the runner strips VIX3M as a
  junk ticker; if `^VIX`/`VIX3M` are absent from the passed panel,
  `_compute_monthly_signals` falls back to `_load_prices()`: reads
  `data/taa_prices.csv` (SPY/SHY), `data/vix_cache.csv` (^VIX),
  `data/vix3m_cache.csv` (VIX3M) via `ensure_cache`, inner-joins them,
  and drops rows missing SPY/^VIX/VIX3M. (Note: the fallback reassigns a
  LOCAL variable; the outer `run_daily_direct` still builds its daily
  price frame from the original panel — harmless because the book only
  needs SPY/SHY columns.)
- VIX3M starts 2006-07-17 ⇒ first contra signal 2006-07-31.
- **Panel contract:** no `prepare_panel` override; self-sufficient via
  the cache fallback when the runner panel lacks the VIX legs.

## 4. Signal computation

### `vixback_contra`

For each slope month-end T: if slope(T) is NaN → skip (row stays 0.0);
else if slope(T) < 0 → 100% SPY; else → 100% SHY. (Strict `<`; exactly 0
→ SHY.)

### `vixback_reentry` (state machine, chronological)

State starts risk-on (`defensive=False`). For each month-end T with
valid slope, VIX, and 80th-pct threshold (NaN rows skipped — warmup):

- If not defensive and VIX(T) > thresh(T) → defensive = True.
- If defensive and (VIX(T) ≤ thresh(T) OR slope(T) < 0) → defensive =
  False (re-enter: backwardation is the contrarian early-reentry
  override — the "buy the panic" trigger).
- Weight: defensive → 100% SHY; else 100% SPY.

The 80th-pct defensive trigger is borrowed from Bansal & Stivers (2023)
as the "conventional" leg being tested; the paper only validates the
backwardation leg.

## 5. Portfolio construction

- Monthly book: 100% SPY or 100% SHY per signal month-end (0.0 rows in
  warmup/skipped months).
- Daily book: month-ends unioned with the daily index, forward-filled,
  restricted to [SHY, SPY] columns.
- No costs charged.

## 6. Tie-breaking and comparison-edge summary

| Decision | Rule |
|---|---|
| Backwardation | strict `slope < 0`; exactly 0 → contango leg |
| Defensive entry | strict `VIX > 80th pct` |
| Re-entry | `VIX ≤ 80th pct` OR `slope < 0` (either suffices) |
| NaN slope/threshold | row skipped (no weights) |

## 7. Warmup, validity, and start of track record

- `min_history_months = 1` (the binding warmups are data-driven).
- `run_daily_direct` starts at the first signal month-end with non-zero
  weights: contra ≈ 2006-07-31 (VIX3M inception); reentry ≈ 2007-07-31
  (252 trading days of VIX for the expanding percentile).
- Leading zero rows are not part of the track record.

## 8. Rebalance schedule and execution timing

- **Rebalance:** monthly — the slope (and state machine) is evaluated
  every month-end; positions flip only on signal changes (contra) or
  state transitions (reentry).
- **Signal → execution:** Convention A — B[T] is the decision at T's
  close; the daily book carries no inner shift (the pre-#102 inner shift
  that caused lookahead/double-lag was removed); the runner's `B.shift(1)`
  (and `AlgoResult._recalculate`) applies the t+1 lag.
- **FLAGGED — validation label vs code:** the SOURCE block describes the
  reference figures as "file main(), same-day execution". `main()`
  computes stats from `res.equity`, and `AlgoResult._recalculate`
  applies Convention A (`B.shift(1)`) — i.e. the figures ARE t+1, not
  same-day. The "same-day execution" label contradicts the code path and
  should be corrected to "Convention-A (t+1) via AlgoResult".

## 9. Worked example

Month-end T: VIX close 28.4, VIX3M close 26.1 → slope = −2.3 < 0 →
backwardation.
- `vixback_contra`: 100% SPY for the next month.
- `vixback_reentry`: suppose the book was defensive (VIX had exceeded
  its expanding 80th pct in a prior month); slope < 0 triggers
  immediate re-entry → 100% SPY, without waiting for VIX to fall back
  below the 80th percentile.
If slope had been +1.5 (contango): contra → 100% SHY; reentry stays in
whichever state it was in (no VIX trigger change).

## 10. Reference results (for validation, not for fitting)

Re-measured 2026-10-15 after the #102 lookahead fix (`main()`,
Convention-A t+1 — see §8 flag on the "same-day" label):

- `vixback_contra`: **1.77% CAGR / 0.13 Sharpe / −38.71% MaxDD**
  (2006-07-31 → 2026-10-09) — FAILED as a standalone: backwardation is
  rare, so the mode sits in SHY ~88% of days and misses bull markets.
  This confirms the paper's edge is conditional (backwardation predicts
  positive returns WHEN it occurs), not a standalone timing system.
- `vixback_reentry`: **10.84% CAGR / 0.73 Sharpe / −35.47% MaxDD**
  (2007-07-31 → 2026-10-09) — the useful implementation: backwardation
  as the early-reentry trigger.
- Validation CSV: `data/vixbackward_validation.csv` (written by
  `__main__`).

## 11. Known deviations from the paper

1. **Slope proxy:** VIX3M − VIX instead of the paper's OLS beta over
   spot + 7 VIX futures (no futures history in the repo; sign-equivalent,
   magnitude differs).
2. **Cadence:** monthly timing vs the paper's daily regressions
   (1d/1w/1m/1q forward returns).
3. **Sample:** 2006–2026 (VIX3M availability) vs the paper's 2010–2017.
4. **Contango → SHY leg is OUR extension:** the paper finds contango
   carries no timing signal; a timing strategy needs a rule for the
   non-backwardation state (labeled).
5. **Reentry state machine** (80th-pct VIX defense + backwardation
   override) is our construction; the paper proposes no trading strategy.

## 12. Pseudocode

```
INPUT: daily SPY, SHY closes; daily ^VIX; daily VIX3M (via cache fallback if absent)
slope = VIX3M - VIX                                    # daily
thresh = VIX.expanding(min_periods=252).quantile(0.80) # daily, PIT
Sm, Vm, Tm = month-end (last valid trading day) of slope, VIX, thresh
for each T in Sm.index (chronological):
    if contra:    B[T] = 100% SPY if Sm(T) < 0 else 100% SHY     # NaN -> skip
    if reentry:
        if any of Sm/Vm/Tm NaN at T: skip
        if not defensive and Vm(T) > Tm(T): defensive = True
        elif defensive and (Vm(T) <= Tm(T) or Sm(T) < 0): defensive = False
        B[T] = 100% SHY if defensive else 100% SPY
# daily: union month-ends with trading days, ffill; runner B.shift(1) => t+1 execution
```

## 13. Panel contract and data dependencies

- **No `prepare_panel` override.** Self-sufficient via `_load_prices()`
  cache fallback when the runner panel lacks ^VIX/VIX3M.
- **yahoo** (declared): SHY, SPY, ^VIX.
- **csv:** `taa_prices.csv` (SPY/SHY), `vix_cache.csv`, `vix3m_cache.csv`
  (all via `ensure_cache`), `vixbackward_validation.csv` (output).
