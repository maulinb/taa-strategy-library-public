# Implementation Spec — Generalized Protective Momentum Variant (GPMv)

**File:** `strategy_gpmv.py` (class `GeneralizedProtectiveMomentumVariant`)
**Source:** Dual Momentum Systems (2022), "GPMv"
(`dualmomentumsystems.com`); PDF snapshot saved at
`docs/literature/web/gpmv-dualmomentum/paper-page.pdf` (2026-10-17).
**Replication status:** labeled reconstruction — GPM engine on
long-history mutual-fund proxies with the site's GPMv tweaks; the site's
exact tweak mechanics are proprietary.
**Spec scope:** the single-registry-mode implementation in
`strategy_gpmv.py`. Base GPM (ETF universe) is `strategy_gpm.py`
(separate spec).

## 1. Modes

| Mode | Description |
|---|---|
| `gpmv` | GPM engine on 11 long-history mutual-fund proxies; `n_eff = n+1` risk-on lean; CP via intermediate/short Treasury proxies |

`min_history_months = 12`.

## 2. Universe (exact tickers and roles)

**Risk universe (11 mutual-fund proxies)** — conceptual mappings per the
code comments:

| Ticker | Proxy for |
|---|---|
| VFINX | US large cap (SPY) |
| OTCFX | US growth/tech (QQQ) |
| VIMSX | US mid cap |
| VEURX | Europe (VGK) |
| VPACX | Pacific |
| VGSIX | REITs (VNQ) |
| PRNEX | Commodities / natural resources (DBC) |
| VGPMX | Precious metals (GLD) |
| VWEHX | High-yield bonds (HYG) |
| VBMFX | Total bond market (LQD) |
| VUSTX | Long-term Treasuries (TLT) |

**Crash-protection assets:** `cp_core = [VFITX, VFISX]`
(intermediate/short Treasuries); `cp_extra = VFISX` (BIL-like safety).
`cp_assets = cp_core + [cp_extra]` = **`[VFITX, VFISX, VFISX]`** —
VFISX appears **twice** (flagged for reviewer; `idxmax` over duplicated
columns returns the first occurrence, so the duplicate is inert but
sloppy).

**Registry note (ambiguity, flagged for reviewer):** as in GPM, the
mode's `"tickers"` dict declares `{"cash": "BIL"}`, but the class never
reads `config["tickers"]` — BIL is never held. The declaration is inert.

`DATA_SOURCES` yahoo names: BIL, OTCFX, PRNEX, SPY, VBMFX, VEURX, VFINX,
VFISX, VFITX, VGPMX, VGSIX, VIMSX, VPACX, VUSTX, VWEHX.

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes (mutual-fund NAVs, adjusted).
- **Signal calendar:** monthly prices via `trading_calendar.month_end(..., "last")` — the
  last trading day of each month. (Before the 2026-11-14 fix (#14) this was
  `resample("ME").last()` — calendar month-end labels, which silently skipped 56 of 343
  monthly rebalances.)
- Monthly returns = `prices_m.pct_change()`; 1/3/6/12-month returns via
  `pct_change(1/3/6/12)`. No macro or fundamental inputs.

## 4. Signal computation (per signal month-end T)

**Steps 1–3** — identical to GPM (§4 of the GPM spec): ensemble momentum
`r_avg` (mean of 1/3/6/12-month returns), 12-month rolling correlation
`ci` to the equal-weighted risk-universe mean return, score
`zi = r_avg × (1 − ci)`. Months with any NaN `zi` are skipped.

**Step 4 — GPMv tweaks:**

- `U = len(risk_assets) = 11` (EM removed vs GPM's 12).
- `n` = number of risk assets with `zi > 0` (strict).
- **Risk-on lean:** `n_eff = n + 1`.
- **CP selection with `cp_extra` behavior:** let `cp_mom` = ensemble
  momentum `r_avg` of the two core CP assets. If **both** are `≤ 0`,
  `best_cp = VFISX` (the extra safety leg); otherwise
  `best_cp = argmax zi` over `cp_assets` (ties → first max).
- If `n_eff ≤ 6` (i.e. `n ≤ 5`): **100%** to `best_cp`.
- Else: `cp_pct = (U − n_eff) / 6 = (11 − n_eff)/6`, **clamped to
  [0, 1]**; `best_cp` gets `cp_pct`; the top-3 risk assets by `zi` split
  `(1 − cp_pct)/3` each (only if `cp_pct < 1.0`).

Resulting schedule (n → CP%): n≤5 → 100% (n_eff ≤ 6 rule); n=6 → 66.67%;
n=7 → 50%; n=8 → 33.33%; n=9 → 16.67%; n=10 → 0%; n=11 → 0% (clamped; raw
(11−12)/6 would be negative).

## 5. Portfolio construction

- Same **drift engine** as GPM: between month-ends weights drift with
  daily returns (renormalized); rebalanced to the monthly target on the
  month-end date.
- Initial state before the first signal: 100% in `cp_core[0]` = VFITX.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Breadth count | Strict `zi > 0`; `n_eff = n + 1` |
| Defensive trigger | `n_eff ≤ 6` ⟺ `n ≤ 5` |
| CP selection | Both core `r_avg ≤ 0` → VFISX; else `idxmax zi` (ties → first; note the duplicated VFISX column) |
| CP share | `(11 − n_eff)/6`, clamped [0,1] |
| Top-3 risk | `nlargest(3)` on `zi` |
| Missing `zi` | Whole month skipped |

## 7. Warmup, validity, and start of track record

- As GPM: ~13–14 month-ends of history before the first valid signal
  (months with any NaN `zi` skipped).
- `run()` strips the panel to the first all-tickers-valid date first.
  Mutual-fund proxies start 1969–1998, so the binding constraint is the
  lookback, not inception.

## 8. Panel contract (Oct 18, 2026)

**DEFAULT panel contract** — the class does not override
`Algo.prepare_panel`. The runner pre-trims to the common valid period;
warmup is computed on the trimmed panel (same caveat as GPM).

## 9. Rebalance schedule and execution timing

- Monthly rebalance to §4 targets on the month-end date; drift engine
  between; the runner's `B.shift(1)` applies the one-trading-day
  execution lag. **Costs:** none modeled.

## 10. Worked example

At month-end T: n = 6 risk assets with `zi > 0` → `n_eff = 7` > 6, not
fully defensive. `cp_pct = (11 − 7)/6 = 66.67%`. Core CP momenta:
`r_avg[VFITX] = +1.2%`, `r_avg[VFISX] = −0.3%` → not both ≤ 0, so
`best_cp = argmax zi` over {VFITX, VFISX, VFISX} → say VFITX 66.67%.
Top-3 risk assets by `zi` each get 11.11%.

## 11. Reference results (for validation, not for fitting)

From the module docstring (2026-10-08 validation):

- `gpmv`: **5.85% CAGR / 0.6525 Sharpe / −16.84% MaxDD**
  (2010-11-01 → 2026-10-08),
  vs SPY B&H 11.85% / 0.60 / −50.7% and SPY-200D 9.79% / 0.78 / −24.4%
  (same window).
- No paper figure on file for direct comparison.

**FIX 2026-11-14 (#14, MONTHEND):** month-ends moved from calendar month-ends to last
trading days (see §3). Runner trial on the frozen Nov 10, 2026 snapshot: `gpmv` 6.35% →
8.01% CAGR / 0.66 → 0.87 Sharpe / −16.84% → −13.58% MaxDD (2007-05-30 → 2026-11-10).
Signals verified bit-identical; the move is 56 restored rebalances (16% of months), not a
join bug — see the PR body for the attribution. The Oct-08 standalone figures above are
pre-fix; re-measure at the next validation run.

## 12. Known deviations from the source

1. **Labeled reconstruction:** the site's exact GPMv tweak mechanics are
   proprietary; `n_eff = n + 1`, the U=11 rescaling, and the `cp_extra`
   rule are our reading of the published variant.
2. **Mutual-fund proxies** stand in for the site's asset classes; the
   proxy↔class mapping is conceptual (code comments), not from the site.
3. **Inert `tickers` declaration** (`cash: BIL`) and the **duplicated
   VFISX** in `cp_assets` (see §2) — code hygiene items, not behavior.

## 13. Pseudocode

```
INPUT: daily NAV panel P (runner pre-trimmed — §8)
S = P stripped to first all-tickers-valid date
prices_m = trading_calendar.month_end(S, "last")
r_avg, ci, zi as in GPM
U = 11
for each month-end T:
    if any zi column NaN at T:  continue
    n = count(risk zi > 0);  n_eff = n + 1
    if r_avg[VFITX](T) <= 0 and r_avg[VFISX](T) <= 0:  best_cp = VFISX
    else: best_cp = argmax zi over [VFITX, VFISX, VFISX]
    if n_eff <= 6:                 w = {best_cp: 1.0}
    else: cp = clamp((11 - n_eff)/6, 0, 1)
          w = {best_cp: cp}
          if cp < 1.0: w += {each of top-3 risk zi: (1-cp)/3}
    emit w for T
daily drift engine as in GPM (initial 100% VFITX);
runner applies B.shift(1) for the execution lag
```

**MAINTENANCE NOTE FOR AI AGENTS:** modifying logic/thresholds/universe/
rebalance/data MUST update the matching sections above; stale docs are
worse than no docs; mark "needs review" over wrong.
