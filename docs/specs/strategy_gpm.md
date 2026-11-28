# Implementation Spec — Generalized Protective Momentum (GPM)

**File:** `strategy_gpm.py` (class `GeneralizedProtectiveMomentum`)
**Source:** J.W. Keuning & Wouter Keller (2016), "Generalized Protective
Momentum" (builds on SSRN 2759734); AllocateSmartly write-up.
**Replication status:** verified.
**Spec scope:** the single-registry-mode implementation in
`strategy_gpm.py`. Companion variant with long-history mutual-fund
proxies is `strategy_gpmv.py` (separate spec).

## 1. Modes

| Mode | Description |
|---|---|
| `gpm` | Generalized Protective Momentum: `zi = ri(1−ci)` scores, breadth crash filter, top-3 risk sleeve |

`min_history_months = 12` (12 months needed for 12-month momentum and the
12-month rolling correlation).

## 2. Universe (exact tickers and roles)

**Risk universe (12 assets):**
`SPY, QQQ, IWM, VGK, EWJ, EEM, VNQ, DBC, GLD, HYG, LQD, TLT`

**Crash-protection assets:** `IEF, SHY` — each month the one with the
higher GPM score is selected.

**Registry note (ambiguity, flagged for reviewer):** the mode's
`"tickers"` dict declares `{"cash": "BIL"}`, but the class **never reads
`config["tickers"]`** — `__init__` takes `risk_assets`/`cp_assets`
literals and defaults. BIL is never held; crash protection goes to
IEF/SHY. The `tickers` declaration is inert (it only affects which names
the runner's declare-then-use machinery and `DATA_SOURCES` cover).

`DATA_SOURCES` yahoo names: BIL, DBC, EEM, EWJ, GLD, HYG, IEF, IWM, LQD,
QQQ, SHY, SPY, TLT, VGK, VNQ.

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes.
- **Signal calendar:** monthly prices via `trading_calendar.month_end(
  ..., "last")` on the cleaned daily panel — the last trading day of
  each month. (Before the 2026-11-14 fix (#13) this was
  `resample("ME").last()` — calendar month-end labels, which silently
  skipped 26 of 236 monthly rebalances.)
- Monthly returns = `prices_m.pct_change()`; the 1/3/6/12-month returns
  are `pct_change(1/3/6/12)` on those month-ends.
- No macro or fundamental inputs.

## 4. Signal computation (per signal month-end T)

Let `prices_m` be the monthly close panel.

**Step 1 — ensemble momentum (ri):**
`r_avg = mean(pct_change(1), pct_change(3), pct_change(6), pct_change(12))`
per ticker — the simple average of the 1-, 3-, 6-, and 12-month total
returns.

**Step 2 — correlation (ci):** `ci` = 12-month rolling correlation of each
ticker's monthly returns to the equal-weighted mean monthly return of
the 12 risk assets (`returns_m[risk_assets].mean(axis=1)`).

**Step 3 — GPM score:** `zi = r_avg × (1 − ci)` per ticker.

**Step 4 — month validity:** if `zi` is NaN for **any** ticker on date T
(any column), the month is skipped entirely (no signal emitted).

**Step 5 — breadth and crash-protection selection:**

- `n(T)` = number of risk assets with `zi > 0` (strict).
- `best_cp(T)` = the CP asset with the higher `zi` (`idxmax` over
  {IEF, SHY}; ties → the first max in column order).
- If `n(T) ≤ 6`: **100%** to `best_cp`.
- Else: `cp_pct = (12 − n(T)) / 6` to `best_cp`; the top-3 risk assets by
  `zi` (`nlargest(3)`) each receive `(1 − cp_pct) / 3`.

Resulting schedule: n=7 → 83.33% CP, n=8 → 66.67%, n=9 → 50%,
n=10 → 33.33%, n=11 → 16.67%, n=12 → 0% CP (100% top-3 risk).

## 5. Portfolio construction

- Monthly target weights `B_m` as computed in §4; the three risk-sleeve
  names each get an equal share of the non-CP sleeve.
- **Drift engine (daily):** between month-ends, weights are NOT held
  constant — they drift with daily returns (`curr_w × X_daily`,
  renormalized to sum 1). At each month-end with a valid monthly target,
  the portfolio is rebalanced to the target **on that date**.
- Initial state before the first signal: 100% in `cp_assets[0]` = IEF.
- Weight invariant: monthly targets sum to 1.0 by construction
  (CP% + 3 × (1−CP%)/3).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Breadth count | Strict `zi > 0`; exactly 0.0 does not count |
| Defensive trigger | `n ≤ 6` (6 counts as fully defensive) |
| Best CP asset | `idxmax` of `zi` over {IEF, SHY}; ties → first in column order |
| Top-3 risk | `nlargest(3)` on `zi` (pandas; ties broken by sort order) |
| Missing `zi` | Whole month skipped (no partial signal) |

## 7. Warmup, validity, and start of track record

- The 12-month rolling correlation needs 12 months of monthly returns;
  the 12-month return leg needs 13 month-ends. Months with any NaN `zi`
  are skipped, so the first signal lands ~13–14 month-ends into the
  panel.
- `run()` calls `strip_until_all_tickers_valid(S)` first: the panel
  starts at the first date where all tickers have data.

## 8. Panel contract (Oct 18, 2026)

**DEFAULT panel contract** — the class does not override
`Algo.prepare_panel`. The runner pre-trims the panel to the common valid
period (drop rows where any ticker is NaN) before `run()` is invoked.
Warmup (12-month correlation, 12-month returns) is therefore computed on
the **trimmed** panel: trimming before indicator computation delays the
first valid signal by the full lookback. (This class predates the panel
contract; only PAA currently overrides it.)

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly, to the §4 targets, applied **on the
  month-end date** in the drift engine. The runner's `B.shift(1)` then
  applies the one-trading-day execution lag (the class's own `main()`
  uses the same `B.shift(1)` convention).
- Between month-ends: weights drift with market returns (fixed-shares
  style), renormalized daily — not constant-weight holding.
- **Costs:** none modeled.

## 10. Worked example

At month-end T: risk-asset `zi` values give n = 8 positives; `zi_IEF` >
`zi_SHY` → `best_cp = IEF`; `cp_pct = (12−8)/6 = 66.67%` → IEF 66.67%.
Top-3 risk assets by `zi` (say QQQ, GLD, SPY) each get
(1 − 0.6667)/3 = 11.11%. The drift engine holds these (drifting with
returns) until the next month-end target.

## 11. Reference results (for validation, not for fitting)

From the module docstring (2026-10-08 validation):

- `gpm`: **5.99% CAGR / 0.6968 Sharpe / −14.19% MaxDD**
  (2008-06-02 → 2026-10-08),
  vs SPY B&H 11.85% / 0.60 / −50.7% and SPY-200D 9.79% / 0.78 / −24.4%
  (same window).
- No paper figure on file for direct comparison.

**FIX 2026-11-14 (#13, MONTHEND):** month-ends moved from calendar month-ends to last
trading days (see §3). Runner trial on the frozen Nov 10, 2026 snapshot: `gpm` 6.44% →
7.45% CAGR / 0.78 → 0.89 Sharpe / −16.03% → −12.81% MaxDD (2007-05-30 → 2026-11-10).
Signals verified bit-identical; the move is 26 restored rebalances (11% of months), not a
join bug — see the PR body for the attribution. The Oct-08 standalone figures above are
pre-fix; re-measure at the next validation run.

## 12. Known deviations from the source

1. **No paper figure** is on file; validation is against buy-hold and
   trend benchmarks in the same window.
2. **Drift engine:** between monthly rebalances the implementation lets
   weights drift with returns (fixed-shares style) rather than holding
   constant target weights.

## 13. Pseudocode

```
INPUT: daily adjusted-close panel P (runner pre-trimmed — §8)
S = P stripped to first all-tickers-valid date
prices_m = trading_calendar.month_end(S, "last")   # last trading day per month
r_avg = mean(pct_change(1), pct_change(3), pct_change(6), pct_change(12))
ci[ticker] = rolling(12)-corr(monthly returns[ticker],
                              mean monthly return of 12 risk assets)
zi = r_avg * (1 - ci)
for each month-end T:
    if any zi column NaN at T:  continue                  # no signal
    n = count(risk zi > 0);  best_cp = argmax zi over {IEF, SHY}
    if n <= 6:                 w = {best_cp: 1.0}
    else: cp = (12-n)/6
          w = {best_cp: cp} + {each of top-3 risk zi: (1-cp)/3}
    emit w for T
# daily drift engine:
curr = {IEF: 1.0}
for each trading day t in S:
    if t > first:  curr = curr * X(t);  curr /= sum(curr)
    if t is a signal month-end with target w:  curr = w
    B_d[t] = curr
runner applies B.shift(1) for the execution lag
```

**MAINTENANCE NOTE FOR AI AGENTS:** modifying logic/thresholds/universe/
rebalance/data MUST update the matching sections above; stale docs are
worse than no docs; mark "needs review" over wrong.
