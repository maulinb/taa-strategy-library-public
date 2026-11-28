# Implementation Spec — Defensive Adaptive Asset Allocation (KDA, Kipnis)

**File:** `strategy_kda.py` (class `DefensiveAdaptiveAssetAllocation`)
**Source:** Ilya Kipnis (2019), "Defensive Adaptive Asset Allocation"
(https://allocatesmartly.com/ilya-kipnis-defensive-adaptive-asset-allocation/).
**Replication status:** verified.
**Spec scope:** the single configuration of the old-style class.
**There is no `MODE_REGISTRY` / `from_registry` in this file** — the
class is instantiated directly (`DefensiveAdaptiveAssetAllocation()`),
unlike the rest of the batch. The runner addresses it by file/class
label. Documented deviation from the library's registry convention.

## 1. Modes

| Mode | Rule |
|---|---|
| *(single configuration)* | 13612W momentum; EEM+AGG canary gates set the risky budget (100/50/0%); top-5 positive-momentum assets sized by min-variance; IEF-or-cash crash protection; monthly rebalance |

## 2. Universe (exact tickers and roles)

**Risk universe (10 assets)** — `DEFAULT_UNIVERSE`:
`SPY, VGK, EWJ, EEM, VNQ, RWX, IEF, TLT, DBC, GLD`.

**Canary assets:** `EEM, AGG` (`CANARY_ASSETS`). Note AGG is not in
the risk universe — it is canary-only.

**Cash asset:** `SHY` (`CASH_ASSET`).

`ALL_ASSETS` = the 12 distinct tickers above
(SPY, VGK, EWJ, EEM, VNQ, RWX, IEF, TLT, DBC, GLD, AGG, SHY).
`^GSPC` appears in `DATA_SOURCES["yahoo"]` and `main()` only as a
benchmark — it is NOT in `ALL_ASSETS` and never enters the strategy.

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes (adjusted).
- **Signal calendar:** `trading_calendar.month_end(prices, "last")`,
  forward-filled — the last trading close of each calendar month.
- **Momentum (13612W):** on month-end closes,
  `mom = 12·m1 + 4·m3 + 2·m6 + 1·m12` where m_k = `pct_change(k)`.
- **Covariance inputs:** daily returns of the selected assets;
  per-window correlations over 21/63/126/252 trading days blended
  `(12·c21 + 4·c63 + 2·c126 + 1·c252)/19`; volatilities = 21-day daily
  std annualized (×√252); cov = outer(vols, vols) × avg-corr
  (annualization is weight-invariant).
- **Costs:** none modeled.

## 4. Signal computation (per month-end T)

**Step 1 — canary gate (risky budget):**

can_mom = mom(T) for EEM and AGG.
`risky_exposure = (can_mom > 0).sum() × 0.5` → 1.0 if both canaries
positive, 0.5 if one, 0.0 if neither.

**Step 2 — risky candidates:**

Among the 10 risk-universe assets with `mom(T) > 0` (strict), take the
top 5 by momentum (`nlargest(5)`).

**Step 3 — min-variance sizing:**

If candidates exist AND `risky_exposure > 0`: solve the long-only
minimum-variance portfolio on the blended cov matrix (SLSQP, start
1/n, tol 1e-9, per-asset bounds **[0, 0.40]** — the 40% cap is
ENFORCED in the optimizer bounds; ridge 1e-7 on the diagonal). If the
optimizer fails, fall back to inverse-volatility weights (also
capped at 40% by the same bounds path — the fallback itself is
uncapped; see §12). Then apply the **2% micro-position rule**:
weights < 0.02 are zeroed and the remainder renormalized. Multiply by
`risky_exposure`.

**Step 4 — crash protection (defensive sleeve):**

`defensive_w = 1.0 − actual_risky_w`.
`crash_ticker = IEF if mom(T)[IEF] > 0 else SHY` — the defensive
sleeve goes to IEF only when IEF's own 13612W momentum is positive;
otherwise to SHY cash.

Note: the defensive sleeve is `1 − actual_risky_w` (post-micro-rule),
so weights always sum to 1.0 including the micro-position
renormalization.

## 5. Portfolio construction

- Monthly target weights across the 12 tickers (canary AGG never gets
  a positive weight — it is signal-only).
- **Drift accounting:** `run_daily_direct` walks the daily index with
  a share ledger: on rebalance days the target weights trade first,
  then the day's POST-TRADE weights are recorded in B_d; on other
  days B_d holds the drifted (buy-and-hold) weights. This keeps
  Convention A (B[t] = weights decided at end of t; the runner's
  `B.shift(1)` earns the next day's return on them) while reflecting
  intra-month drift — unlike the ffill-constant frames elsewhere in
  the batch.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Canary count | Strict `mom > 0` per canary; exactly 0 → not counted |
| Risky candidates | Strict `mom > 0`, top-5 by momentum |
| 40% cap | Hard bound in the SLSQP optimizer |
| Micro positions | < 2% zeroed, remainder renormalized |
| Optimizer failure | Inverse-volatility fallback |
| Crash ticker | Strict `mom[IEF] > 0` → IEF, else SHY |
| Rebalance-day mapping | Month-end label → last trading day ON OR BEFORE it (Oct-10 fix; the old code matched calendar labels that never occur on weekends and silently skipped ~1/3 of rebalances) |

## 7. Warmup, validity, and start of track record

- `start_idx = 12`: the first 12 month-ends emit no weights; the
  track record starts at the mapped trading day of the 13th month-end
  (`sorted(rebal_map)[12]`), matching the 13-close requirement of the
  m12 momentum leg.
- On the shared panel the common-valid trim binds on **RWX**
  (2006-12-19 in `taa_prices.csv`; inception 2007-12-27) → first live
  signal ≈ 13th month-end ≈ early 2008. The file docstring records
  **2008-06-02** as the validation start — about 5 months later than
  the warmup arithmetic on the current shared panel implies.
  **Reviewer: reconcile (the Oct-10 validation may have run on a panel
  with a later RWX start, e.g. a fresh Yahoo pull). Do not treat
  2008-06-02 as derivable from the current panel without checking.**

## 8. Panel contract

**DEFAULT trim.** No `prepare_panel` override. The runner trims the
per-run panel to the common valid period, and the class's own `run()`
additionally calls `strip_until_all_tickers_valid(S[self.all_assets])`
(note: `S[self.all_assets]` raises `KeyError` — fail loudly — if a
ticker is absent). The 13612W momentum and the 252-day correlation
window are computed on the trimmed panel; the binding warmup is the
13-month momentum leg on the common-valid frame.

## 9. Rebalance schedule and execution timing

- **Frequency:** monthly, on the mapped last-trading-day of each
  month. Fully rebalanced every month (the Oct-10 fix also corrected
  return attribution: weights are now recorded AFTER the end-of-day
  rebalance, so the rebalance day's return accrues to the
  pre-rebalance weights — correct under the runner's shift).
- **Signal → execution:** Convention A via the share-ledger walk
  (§5); runner's `B.shift(1)` applies the one-day lag. No lookahead.
- **Between signals:** buy-and-hold drift (no intra-month trading).

## 10. Worked example

Month-end T. Canary moms: EEM +6.2%, AGG −1.1% → risky budget 50%.
Risk-universe moms > 0: SPY, VGK, GLD, DBC, TLT, VNQ (6 assets) →
top-5: SPY, VGK, GLD, DBC, TLT. Min-variance (40% cap, 2% rule) →
e.g. SPY 30%, VGK 25%, GLD 20%, DBC 15%, TLT 10% (sums 100%), × 50% →
risky sleeve 50%. IEF mom −2.3% → defensive 50% → SHY. Final: SPY
15%, VGK 12.5%, GLD 10%, DBC 7.5%, TLT 5%, SHY 50%.

## 11. Reference results (for validation, not for fitting)

From the file docstring — **POST-FIX (Oct 10, 2026)**:

- **7.20% CAGR / 0.7591 Sharpe / −21.03% MaxDD**
  (2008-06-02 → 2026-10-09).
- Turnover 7.6x/yr vs AllocateSmartly's ~7x/yr (window-driven gap vs
  AS's ~1.1 Sharpe / ~9% maxDD on 1989→present, image-only, net
  0.1%/trade).

**STALE — do not quote:** the pre-fix figures 6.70% / 0.74 / −14.63%
were flattered by silently skipped rebalances (~1/3 of months) and
misattributed rebalance-day returns. Fixed Oct 10, 2026
(rebalance-skip + attribution bugs).

## 12. Known deviations from the paper / write-up

1. **Cash = SHY** (the file previously said BIL — corrected Oct 12,
   2026; code uses `CASH_ASSET = "SHY"`).
2. **40% per-asset cap ENFORCED** in the optimizer bounds (the file
   previously said no cap — corrected; matches code
   `max_weight_per_asset=0.40`).
3. **2% micro-position rule** (sub-2% weights zeroed, renormalized).
4. Covariance annualized for the optimizer (weight-invariant).
5. Old-style class: no `MODE_REGISTRY`/`from_registry` (instantiated
   directly). **Reviewer: consider whether to registry-ify for
   consistency; do not change behavior.**

## 13. Pseudocode

```
INPUT: daily adjusted closes for the 12 ALL_ASSETS tickers, trimmed to common valid
M = last trading close of each calendar month                 # trading_calendar.month_end "last", ffilled
mom = 12*pct_change(1) + 4*pct_change(3) + 2*pct_change(6) + pct_change(12) on M
for each month-end T = M[12], M[13], ...:
    budget = (count of {EEM, AGG} with mom > 0) * 0.5          # 0 / 0.5 / 1.0
    cands = top-5 of risk universe with mom(T) > 0
    risky = zeros
    if cands non-empty and budget > 0:
        cov = blended 21/63/126/252d corr (12/4/2/1 weights) * outer(ann vols)
        w = min-variance(cov) s.t. 0 <= w <= 0.40, sum = 1     # SLSQP; inv-vol fallback
        w[w < 0.02] = 0; w = w / sum(w)                        # micro-position rule
        risky = w * budget
    defensive = 1 - sum(risky)
    dest = IEF if mom(T)[IEF] > 0 else SHY
    target = risky; target[dest] += defensive
    map T -> last trading day <= T; emit target as decision weights   # Convention A
# daily: share-ledger walk; B_d[t] = post-trade (or drifted) weights at close t
```
