# Implementation Spec — Trinity Portfolio (Faber via BestFolio)

**File:** `strategy_trinity.py` (class `TrinityPortfolio`)
**Source:** Mebane Faber, "Trinity Portfolio", via BestFolio (published
Aug 25, 2026): https://bestfolio.app/strategies/trinity; BestFolio batch
post https://bestfolio.app/blog/five-new-strategies-september-2026.
**Replication status:** verified replication (card fully specifies
VTI/VEU/AGG + 200d SMA + BIL).
**Spec scope:** the `TrinityPortfolio` class and its single registry
mode `trinity_standard`.

## 1. Modes

| Mode | Rule |
|---|---|
| `trinity_standard` | 1/3 each VTI/VEU/AGG; per asset, at each month-end: close above its 200-day SMA → hold that third; below → that third shifts to BIL; monthly |

## 2. Universe (exact tickers and roles)

- **Risk universe (3 funds):** `VTI` (US equity), `VEU`
  (international equity), `AGG` (bonds) — in this fixed order.
- **Cash:** `BIL` (role `"cash"` in the registry tickers). Receives
  each 1/3 sleeve whose asset closes below its 200-day SMA.
- `investable` = the 3 funds + `BIL`. Missing any of them raises
  `ValueError` in `compute_valid_start_date` (fail loudly).
- Real ETF data only (no synthetics): VEU starts Mar 2007, so the
  window begins there; the card's pre-2007 history uses stand-ins
  (VEU→EFA, AGG→VBMFX, VTI→VTSMX/VFINX) which are NOT used here.

## 3. Data inputs and point-in-time timing

- **Prices:** daily closes from the runner panel (yahoo: VTI, VEU, AGG,
  BIL; `DATA_SOURCES` declares exactly these 4).
- **Signal calendar:** month-end closes = last row of each calendar
  month (`groupby(index.to_period("M")).tail(1)` on the full panel).
- **200-day SMA:** `prices_daily[funds].rolling(200).mean()` on daily
  closes, then sampled at month-end
  (`sma[sma.notna().any(axis=1)].groupby(...).tail(1)`) and reindexed
  onto the month-end close index. Trailing and causal (~10 months of
  history required per asset).

## 4. Signal computation (per month-end T)

For each fund i: `above_i(T) = (close_i(T) > sma200_i(T))` — strict
`>`. The comparison frame is reindexed to the month-end close index;
a comparison against a missing SMA evaluates to **False** (pandas NaN
comparisons are False), so pre-history months yield False, never NaN.

Per-sleeve rule: if `above_i(T)` is True → hold the sleeve; if False
(a missing SMA compares False) → that third goes to BIL.

## 5. Portfolio construction (per month-end T)

- `third = 1/3`. For each fund: `above` → `w_i = third`;
  otherwise `w_BIL += third`.
- **Warmup months: every fund evaluates False** (missing SMA compares False),
  so each third goes to BIL via the per-fund else branch — all-cash rows.
  (The `if srow.empty` branch is dead code: `above` is a pure boolean frame,
  `dropna()` never drops anything, so `srow` is never empty.)
- Weight invariant: every monthly row sums to exactly 1.0 (checked to
  1e-10; violation raises `RuntimeError`).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Trend test | Strict `close > SMA200` → hold; close exactly ON the SMA → BIL |
| Missing SMA (warmup) | Comparison yields False → sleeve goes to BIL |
| All three SMAs missing | 100% BIL that month |

## 7. Mode-specific gates / overlays

None — the per-sleeve 200-day SMA filter is the whole timing
mechanism.

## 8. Warmup, validity, and start of track record

- **Valid start:** `compute_valid_start_date` requires `sma_days + 5 =
  205` daily observations per fund and returns the max over funds of
  the 201st daily observation date (≈ 2008-03-14 on the reference
  panel, gated by VEU's Mar-2007 inception). Raises `ValueError` if
  any ticker is missing or short.
- **Panel contract:** runner default (no `prepare_panel` override).
  `run(S)` strips leading rows until all tickers are valid
  (`strip_until_all_tickers_valid`), then `run_daily_direct` trims the
  daily track record to `start_date`.
- **Warmup months are decided rows** (all-cash when SMA comparisons
  yield False), not zero rows; the ffill onto the daily calendar never
  carries a stale position into the pre-signal period.
- `min_history_months = 11` (base-class attribute).

## 9. Rebalance schedule and execution timing

- **Rebalance:** monthly, full rebalance every month-end.
- **Signal → execution:** month-end close signals; positions applied
  to the NEXT month (no lookahead). Monthly weights are reindexed onto
  the daily calendar and forward-filled; the daily return uses the
  previous day's weights (the smoke test applies `B.shift(1)` —
  Convention A, the runner applies the t+1 lag).
- **Between signals:** weights held constant (forward-filled) each
  trading day until the next month-end.

## 10. Worked example

At month-end T: VTI closes above its 200d SMA → hold 1/3 VTI; VEU
closes below its 200d SMA → its third (1/3) goes to BIL; AGG closes
above its 200d SMA → hold 1/3 AGG. Result: VTI 33.3%, AGG 33.3%, BIL
33.3%, VEU 0%. If all three are below their SMAs → 100% BIL. Weights
take effect the next trading day and are held all month.

## 11. Reference results (for validation, not for fitting)

From the docstring SOURCE block (re-run 2026-10-12 after the
Convention-A timing fix):

- Ours: **6.15% CAGR / 0.76 Sharpe / −12.58% MaxDD**
  (2008-03-14 → 2026-10-12).
- BestFolio card (with stand-ins back to 1986): 7.71% CAGR, −14.57%
  max drawdown, 1986-02-28 → 2026-10-07; trailing 12m 8.10%.

⚠️ SUPERSEDED FIGURE (do not quote as current): the WHEN IT WORKS
section still carries the older validation print — "Ours 5.52% /
0.6789 / −12.59% (2008-03-14 → 2026-10-08)" — which predates the
2026-10-12 Convention-A re-run. The SOURCE block's 6.15%/0.76/−12.58%
(→2026-10-12) is the current baseline.

## 12. Known deviations from the paper / write-up

None on the rule — the card fully specifies VTI/VEU/AGG + 200-day SMA
+ BIL. Window difference only: real ETF data (from VEU's Mar-2007
inception) vs the card's stand-in-extended history back to 1986.

## 13. Pseudocode

```
INPUT: daily close panel P for {VTI,VEU,AGG,BIL}
M = last trading day of each calendar month in P   (groupby tail(1))
sma200 = P[funds].rolling(200).mean() sampled at month-ends
above = M[funds] > sma200 reindexed to M            # strict >;
    # pure boolean frame — missing SMA compares False, never NaN
for each month-end T in M:
    srow = above[T].dropna()                         # no-op on booleans
    # (the code's `if srow empty: w[BIL] = 1.0` warmup branch is dead
    #  code — `srow` is never empty)
    for each fund a:
        if a in srow and srow[a]: w[a] = 1/3
        else: w[BIL] += 1/3                           # incl. warmup months
    assert sum(w) == 1.0 (tol 1e-10)
ffill monthly rows onto daily index from valid start date
returns: r(d) = Σ_i w_i(d-1) × (P_i(d)/P_i(d-1) − 1)   # t+1 execution
```

## 14. Known code quirks / bugs (as-is behavior)

1. **Stale figures in the docstring's WHEN IT WORKS section** (see
   §11): 5.52%/0.6789/−12.59% to 2026-10-08 is superseded by the
   SOURCE block's 6.15%/0.76/−12.58% to 2026-10-12.
2. **SMA sampling drops all-NaN months before the groupby** —
   `sma[sma.notna().any(axis=1)]` — so `sma_m` and `prices_m` can cover
   different month ranges; the `reindex(close_m.index)` aligns them
   and pre-history months compare False → BIL (a boolean comparison
   against NaN is False, never NaN — the code's `if srow.empty` comment
   is misleading; that branch is dead code). Correct but fragile:
   a builder must replicate the drop-then-reindex order.
3. **Partial-signal months are handled per-sleeve, not all-or-nothing:**
   a fund with a valid SMA is traded at its third even while siblings
   are still in warmup (missing SMA → False → that sleeve's third to
   BIL); months where no fund has history are 100% BIL via the
   per-fund else branch — not via the dead `srow.empty` branch.
