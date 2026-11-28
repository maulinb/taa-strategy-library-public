# Implementation Spec — Bold Asset Allocation (Keller 2022)

**File:** `strategy_baa4.py` (class `BoldAssetAllocation`)
**Source:** Wouter J. Keller (2022), "Relative and Absolute Momentum in Times of
Rising/Low Yields" (SSRN 4166845).
**Replication status:** verified replication (Oct 15, 2026): SMA(12) for
offensive/defensive ranking AND defensive absolute momentum (BIL hurdle); 13612W
for canary absolute momentum only; all-4-canary offensive gate; defensive Top3
with bad picks REPLACED by BIL (not filtered). Prior version incorrectly used
13612W for ranking and filtered bad defensive picks — fixed.
**Spec scope:** all 8 modes in `BAA_MODE_REGISTRY` (4 base + 4 Sahm-gated twins).
Note: the file defines **no** `MODE_REGISTRY` alias — the runner's
`registry_for_class` matches `BAA_MODE_REGISTRY` via the `from_registry`
source/probe.

## 1. Modes

| Mode | Offensive universe | `top_offensive` | Trend filter | Sahm gate |
|---|---|---|---|---|
| `baa_g12` | 12 assets (below) | 6 | No | No |
| `baa_g12_t` | 12 assets | 6 | Yes (`_t`) | No |
| `baa_g4` | 4 assets (below) | 1 | No | No |
| `baa_g4_t` | 4 assets | 1 | Yes (`_t`) | No |
| `baa_g12_sahm` | 12 assets | 6 | No | Yes |
| `baa_g12_t_sahm` | 12 assets | 6 | Yes | Yes |
| `baa_g4_sahm` | 4 assets | 1 | No | Yes |
| `baa_g4_t_sahm` | 4 assets | 1 | Yes | Yes |

The `_sahm` twins (ticket #78, Oct 15, 2026) are generated programmatically:
each base config copied with `sahm_gate=True` and `" (Sahm-gated)"` appended to
the label. They are IDENTICAL to their base except the defensive trigger is
gated by the Sahm Rule (§7). All modes share `top_defensive = 3`.

Plus 4 labeled low-drawdown extension modes (Nov 25, 2026; audit §3) —
NEW modes only, originals untouched (the `baa_g4` family is not extended
in this batch):

| Mode | Proxy chain | Seam | Label |
|---|---|---|---|
| `baa_g12_ext` | VGK ← VGTSX, EWJ ← PRJPX | 2005-03-10 / 1996-03-18 | PROXY (different index) |
| `baa_g12_t_ext` | VGK ← VGTSX, EWJ ← PRJPX | 2005-03-10 / 1996-03-18 | PROXY (different index) |
| `baa_g12_sahm_ext` | VGK ← VGTSX, EWJ ← PRJPX | 2005-03-10 / 1996-03-18 | PROXY (different index) |
| `baa_g12_t_sahm_ext` | VGK ← VGTSX, EWJ ← PRJPX | 2005-03-10 / 1996-03-18 | PROXY (different index) |

Same parameters as their base modes. The `_ext` modes are NOT
auto-twinned with `_sahm` — they are added after the Sahm loop in the
file. Measured overlap costs (panel, total-return legs): VGTSX vs VGK
−0.21pp/yr (2005-03-10→2026-11-23), PRJPX vs EWJ +0.93pp/yr
(1996-03-18→2026-11-23). Earliest track start 2005-11-30
(runner-verified §11a).

## 2. Universe (exact tickers and roles)

| Role | Tickers |
|---|---|
| Offensive (G12) | `VFINX, QQQ, NAESX, VGK, EWJ, VEIEX, VGSIX, PCRIX, GLD, VUSTX, VWEHX, VWESX` |
| Offensive (G4) | `QQQ, VEIEX, VGTSX, VBMFX` |
| Defensive | `VIPSX, PCRIX, VFISX, VFITX, VUSTX, VWESX, VBMFX` |
| Canary | `VFINX, VEIEX, VGTSX, VBMFX` |
| `canary_trend` | `^GSPC` — 200-day trend-filter reference; NOT investable (excluded from the portfolio columns) |
| `cash_like_preferred` | `VFISX` — defensive replacement asset AND the defensive absolute-momentum hurdle |

DATA_SOURCES: yahoo `[EWJ, GLD, NAESX, PCRIX, QQQ, VBMFX, VEIEX, VFINX, VFISX,
VFITX, VGK, VGSIX, VGTSX, VIPSX, VUSTX, VWEHX, VWESX, ^GSPC]`.
Per-mode `PANEL_UNIVERSE` = offensive + defensive + canary + VFISX + ^GSPC
(so G12's VGK, incepted 2005, cannot truncate G4's earlier common history).
If any required ticker is missing from the panel → `ValueError` (fail loudly).
Declared `min_history_months=12`.

## 3. Data inputs and point-in-time timing

- **Prices:** the runner panel, `run(S)` → `strip_until_all_tickers_valid(S)` →
  `run_daily_direct(S_clean)`; daily closes forward-filled (`ffill`) so the last
  available observation can stand in when an asset has no quote on the final
  market day of a month.
- **Signal calendar:** the **last actual trading day of each calendar month**
  (`groupby(to_period("M")).tail(1)` on the ffilled panel).
- **Sahm gate input** (sahm modes): monthly US unemployment rate via
  `data/sahm_gate.py` (`sahm_trigger_at`), one-month release lag (§7).
- **No lookahead:** all momentum uses month-ends ≤ T; the signal at T is applied
  from the next trading day.

## 4. Signal computation (per month-end T)

**Momentum definitions** (on the monthly close panel `prices_m`):

- `mom_13612w = 12·r1 + 4·r3 + 2·r6 + 1·r12` where `rN = pct_change(N)` on
  monthly closes. Used for **canary absolute momentum ONLY**.
- `mom_sma12 = P / rolling(13).mean() − 1` — the 13-month SMA **including the
  signal month** (paper §6 step 1: average of the last 13 month-end prices
  pt..pt−12). Used for offensive ranking, defensive ranking, AND the defensive
  absolute-momentum hurdle.

**Per month-end T** (T from the 13th month-end onward; fewer than 13 month-ends
→ `ValueError`):

1. **Canary:** `canary_mom = mom_13612w[T, canaries]`; if any NaN → skip month
   (no signal). `canary_positive = (canary_mom > 0).all()` — strict, ALL four.
2. **Trend filter** (`_t` modes): `^GSPC` close[T] vs its **daily** 200-day SMA
   reindexed to the month-end; `trend_passed = (close ≥ sma200)` (non-strict);
   if the SMA is NaN → pass (don't reject on unavailable filter).
3. `is_defensive = not (trend_passed and canary_positive)`.
4. **Sahm gate** (sahm modes): if defensive → `is_defensive = sahm_trigger_at(T)`
   (Sahm ≥ 0.5 on monthly UNRATE with one-month release lag; a failed
   canary/trend alone keeps the strategy risk-on unless Sahm confirms recession).
5. **Offensive** (`not is_defensive`): rank offensive assets by `mom_sma12`
   (drop NaN); select top `top_offensive` via `nlargest`; each gets
   `1/len(selected)`; empty → skip month.
6. **Defensive:** rank defensive assets by `mom_sma12` (drop NaN); take top 3;
   `bil_mom = mom_sma12[T, VFISX]` — if NaN → skip month. For each of the 3
   slots: keep the pick iff `mom_sma12[pick] ≥ bil_mom` (non-strict), else
   replace with VFISX. Each slot keeps 1/3 weight, so VFISX can end at
   1/3, 2/3, or 3/3 (duplicates counted via `Counter`).

`_start_date` = the 13th month-end (`prices_m.index[12]`).

## 5. Portfolio construction (per month-end T)

- **Offensive:** equal-weighted top-6 (G12) or 100% top-1 (G4) by SMA(12)
  relative momentum.
- **Defensive:** 3 slots × 1/3 among the top-3 defensive picks with
  below-hurdle picks replaced by VFISX (absolute-momentum filter against BIL).
- Monthly weights sum to exactly 1.0 on active months (hard error,
  `atol=1e-10`); inactive months (skipped signals) carry 0.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Canary gate | strict `> 0` on ALL four canaries; equality → not positive |
| Trend filter | non-strict `close ≥ SMA200`; NaN SMA → pass |
| Offensive/defensive ranking | `nlargest` (pandas rank order; exact ties broken by pandas' deterministic order) |
| Defensive replacement | non-strict `pick_mom ≥ bil_mom` → keep; else VFISX |
| Skipped months | zero weights (no fill, no carry) |

## 7. Gates/filters

- **Canary gate:** all 4 canary assets' 13612W momentum > 0 → risk-on; any
  non-positive → defensive.
- **200-day trend filter** (`_t` modes): `^GSPC ≥ 200d SMA` required for risk-on.
- **Sahm gate** (`_sahm` modes): defensive only when the strategy's own
  defensive trigger fires AND the Sahm Rule signals recession (Sahm ≥ 0.5,
  one-month release lag via `data/sahm_gate.py`). Research (Oct 2026):
  +0.7pp to +3.7pp CAGR across the 10 defensive algos, ~80% fewer false
  defensive months, at the cost of halved crisis hit rate.
- **VFISX absolute-momentum hurdle** in defensive selection (per paper).

## 8. Warmup, validity, and start of track record

- **Warmup:** 13 monthly closes for `mom_sma12` (12 for 13612W); signals start
  at the 13th month-end. Declared `min_history_months=12`.
- **Validity:** a month with NaN canary momentum, NaN VFISX hurdle, or an empty
  ranked set emits zero weights (skipped).
- **Track record start:** `_start_date` (13th month-end of the trimmed panel);
  reference starts **2006-03-31** (G12 modes) / **2003-07-31** (G4 modes).
- **Panel contract (Oct 18, 2026):** DEFAULT — the runner trims to the common
  valid period, and the strategy additionally self-trims via
  `strip_until_all_tickers_valid` with a per-mode `PANEL_UNIVERSE`. Benign:
  the 12/13-month momentum warmups restart at the trim date, but the trim date
  is the first-all-valid date of the mode's OWN universe — the binding ticker's
  history starts there, so (unlike PAA's HYG case) no consumable pre-trim
  history is destroyed. No code follow-up needed.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly — the full book is re-set every month-end
  (offensive or defensive sleeve, per the gates).
- **Signal → execution:** Convention A (standardized Oct 12, 2026 — this file
  was missed by the earlier batches and carried `.ffill().shift(1)`).
  `run_daily_direct` builds the daily timeline BEFORE shifting: monthly weights
  reindexed onto the union of monthly+daily indexes, forward-filled, then
  restricted to daily dates — `B_d[t]` = weights decided at close t, unshifted;
  the runner's `B.shift(1)` (and `compute_daily_returns`) applies the one-day
  lag. Daily weights on active days must sum to 1.0 (hard error); the first day
  may legitimately be zero (no prior month-end signal).

## 10. Worked example

`baa_g12`, month-end T: canary 13612W = {VFINX +4.1%, VEIEX +2.2%, VGTSX +1.0%,
VBMFX +0.6%} → all > 0 → risk-on (no trend filter). SMA(12) ranks the 12
offensive assets; top-6 (say QQQ, VUG-proxy…, GLD…) each get 1/6 ≈ 16.67%.
Next month: VEIEX 13612W turns −0.3% → defensive. Defensive SMA(12) top-3 =
{VUSTX +1.2%, VFITX +0.8%, PCRIX −0.5%}; VFISX hurdle = +0.2% → VUSTX and VFITX
kept (≥ hurdle), PCRIX replaced by VFISX → VUSTX 1/3, VFITX 1/3, VFISX 1/3.
(`baa_g12_sahm`: the defensive month above only takes effect if Sahm ≥ 0.5;
otherwise the book stays in the offensive top-6.)

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`, matched by File):

| Mode | Window | CAGR | Sharpe | MaxDD |
|---|---|---|---|---|
| `baa_g12` | 2006-03-31 → 2026-10-16 | 8.44% | 0.87 | −17.36% |
| `baa_g12_t` | 2006-03-31 → 2026-10-16 | 8.23% | 0.85 | −17.36% |
| `baa_g4` | 2003-07-31 → 2026-10-16 | 13.68% | 1.10 | −19.42% |
| `baa_g4_t` | 2003-07-31 → 2026-10-16 | 13.58% | 1.09 | −19.42% |
| `baa_g12_sahm` | 2006-03-31 → 2026-10-16 | 10.34% | 0.89 | −22.79% |
| `baa_g12_t_sahm` | 2006-03-31 → 2026-10-16 | 10.09% | 0.87 | −22.79% |
| `baa_g4_sahm` | 2003-07-31 → 2026-10-16 | 13.69% | 0.81 | −33.72% |
| `baa_g4_t_sahm` | 2003-07-31 → 2026-10-16 | 13.53% | 0.80 | −33.72% |

Note: the file docstring's Oct-12 standalone post-fix line (baa_g12
9.42%/0.81/−26.53%, baa_g4 14.74%/1.06/−26.80%) comes from the standalone
`main()` path and differs from the runner CSV above — the CSV is the
authoritative reference (flagged for the docstring maintainer).

### 11a. Extension modes (runner-trial verified Nov 25, 2026)

MaxDD is daily-basis unless stated; the monthly-basis figure follows in
parentheses. All figures total-return legs, window ends 2026-11-23.
Overlap window reproduces the original to the digit for all four modes
(max|equity-ratio − 1| ≈ 1e-15).

| Mode | Window | CAGR | Sharpe | MaxDD-d (MaxDD-m) |
|---|---|---|---|---|
| `baa_g12_sahm_ext` | 2005-11-30 → 2026-11-23 | 10.42% | 0.89 | −22.79% (−21.49%) |
| `baa_g12_t_sahm_ext` | 2005-11-30 → 2026-11-23 | 10.18% | 0.87 | −22.79% (−21.49%) |
| `baa_g12_ext` | 2005-11-30 → 2026-11-23 | 8.72% | 0.89 | −17.36% (−13.19%) |
| `baa_g12_t_ext` | 2005-11-30 → 2026-11-23 | 8.52% | 0.87 | −17.36% (−13.19%) |

Proxy chain VGK←VGTSX, EWJ←PRJPX (PROXY, seams 2005-03-10 / 1996-03-18).

## 12. Known deviations from the paper

Per the Oct-15 verification: none remaining in the signal logic — SMA(12) for
offensive/defensive ranking and the defensive absolute-momentum hurdle, 13612W
for canary absolute momentum only, all-4-canary gate, replace-don't-filter
defensive selection. (The `_sahm` twins and `_t` trend-filter variants are
library extensions, not in Keller 2022.)

## 13. Pseudocode

```
INPUT: daily panel P (runner-trimmed, then self-trimmed to all-valid of the mode universe)
prices = P[universe].sort_index().ffill()
prices_m = last trading day of each calendar month
mom_w = 12*r1 + 4*r3 + 2*r6 + 1*r12 on prices_m        # canary only
mom_s = prices_m / rolling(13).mean() - 1               # ranking + hurdle
if use_trend_filter: sma200 = ^GSPC daily rolling(200).mean() at month-ends
if sahm_gate: sahm_trig = sahm_trigger_at(prices_m.index)
for each month-end T from index 12 onward:
    if any(isna(mom_w[T, canaries])): emit zeros; continue
    canary_positive = all(mom_w[T, canaries] > 0)
    trend_passed = True; if _t: trend_passed = (close >= sma200) if sma200 notna else True
    is_defensive = not (trend_passed and canary_positive)
    if sahm_gate and is_defensive: is_defensive = sahm_trig.get(T, False)
    if not is_defensive:
        sel = nlargest(top_offensive) of mom_s[T, offensive].dropna()
        if empty: emit zeros; continue
        w[sel] = 1/len(sel)
    else:
        bil_mom = mom_s[T, VFISX]; if isna: emit zeros; continue
        top3 = nlargest(3) of mom_s[T, defensive].dropna()
        slots = [a if mom_s[T,a] >= bil_mom else VFISX for a in top3]
        w[a] = count(a)/3 for each distinct a in slots
    assert sum(w) == 1.0 (tol 1e-10) on active months
    emit w
# Daily: B_d = monthly weights ffill'd onto daily index (Convention A, unshifted);
#        runner applies B.shift(1); ^GSPC excluded from portfolio columns
```
