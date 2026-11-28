# Implementation Spec — SACEMS with Inverse-VIX Variable Lookback (sacems_varlb)

**File:** `research/sandbox/sandbox_strategy_sacems_varlb.py` (class `SACEMSVarLB`)
**Source:** CXO Advisory, "SACEMS with Inverse VIX-based Lookback Intervals Update"
(Steve LeCompte, Sep 11, 2026) —
https://www.cxoadvisory.com/volatility-effects/sacems-with-inverse-vix-based-lookback-intervals/
(free text states the full mapping; only the results table is paywalled).
Companion note: "Making SACEMS with Variable Lookback Interval the Tracked Baseline"
(Sep 14, 2026) — CXO adopted this variable lookback as the tracked baseline.
**Replication status:** LABELED RECONSTRUCTION. The mapping is CXO's stated rule;
the segment endpoints below are COMPUTED from VIX data (not published by CXO);
no published results exist in the free text to validate against. Sandbox only.
**Spec scope:** the `SACEMSVarLB` class and its 3 registry modes
(`sacems_varlb_top1`, `sacems_varlb_top2`, `sacems_varlb_top3`;
`MODE_REGISTRY` is an alias of `SACEMS_VARLB_MODE_REGISTRY`).
**Parent:** `strategy_sacems.py` (fixed-4m baseline) — same universe, signal logic
(rank by total return, hold top-N equal-weighted), execution, and data
construction; ONLY the lookback differs (variable 1–12m instead of fixed 4m).
The working-frame builder is copied verbatim from the parent file.

## 1. Modes

| Mode | `n_pick` | Rule |
|---|---|---|
| `sacems_varlb_top1` | 1 | Hold the single top-ranked asset by variable-lookback total return |
| `sacems_varlb_top2` | 2 | Equal-weight the top 2 |
| `sacems_varlb_top3` | 3 | Equal-weight the top 3 |

All three share universe, signal, and timing; they differ only in the
number of winners held (equal-weighted: 1/n_pick each).

## 2. Universe (exact tickers and roles)

9 assets, ranked every month-end by variable-lookback total return. The
registry declares **no ticker-role dict** (the universe is module-level;
flagged in §12, mirroring the parent file). Working-frame assets (`ASSETS`):

| Slot | Construction |
|---|---|
| DBC | Commodities (Yahoo) |
| EM_SLOT | **Synthetic:** EEM through Dec 2007, EMB from Jan 2008, chained (A1) |
| EFA | Developed international equities (Yahoo) |
| GLD | Gold (Yahoo) |
| IWM | US small caps (Yahoo) |
| SPY | US large caps (Yahoo) |
| TLT | Long Treasuries (Yahoo) |
| VNQ | REITs (Yahoo) |
| CASH | **Synthetic:** 3-month T-bill total-return index built from FRED DTB3 (daily rate / 252, chained; A2) |

Real price tickers required from the panel (`required_tickers`):
DBC, EFA, GLD, IWM, SPY, TLT, VNQ, EEM, EMB. Missing any of DBC/EFA/GLD/
IWM/SPY/TLT/VNQ, or EEM/EMB, → `ValueError`.

**EM splice (A1):** daily-return series uses EEM returns before
2008-01-01 and EMB returns from 2008-01-01 onward, cumulated into one
continuous total-return index.

**Cash index (A2):** DTB3 (%, annualized) from `data/fred_cache.csv`
(self-loaded at runtime); daily return = DTB3/100/252. The index starts
at the first day with a real (non-zero) rate — no fake backfill.

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes of the 9 real tickers from the
  runner's panel (Yahoo). `DATA_SOURCES` declares `"yahoo": [DBC, EEM,
  EFA, EMB, GLD, IWM, SPY, TLT, VNQ]`, `"fred": ["DTB3"]`,
  `"csv": ["fred_cache.csv", "vix_cache.csv"]`.
- **FRED DTB3** is self-loaded from `data/fred_cache.csv` inside
  `build_working_frame` (partially self-loading: the CASH leg).
- **VIX** is self-loaded from `data/vix_cache.csv` — Yahoo Finance ^VIX
  daily closes (registered builder `data/pull_vix_cache.py`), resampled
  to month-end closes. FRED VIXCLS is NOT in `data/fred_cache.csv` or
  `data/fred_daily_cache.csv`, so the yfinance path is the operative one
  (B1). Cross-checked identical to the ^VIX column of
  `data/taa_prices.csv` over Jan 1990–Dec 2006 (max abs diff 0.0).
  Missing/empty `vix_cache.csv` → loud `RuntimeError` naming the manual
  rebuild step (never a silent fallback).
- **Genuine month-end guard (B2):** a calendar month counts only if its
  last daily VIX close falls within 4 days of month-end. This drops only
  the incomplete Oct 2026 month in 1990–2026 (cache ends 2026-10-09);
  the last signal month is therefore Sep 2026. Calibration-window max
  gap is 3 days, so endpoints are unaffected.
- **Signal calendar:** month-ends via `trading_calendar.month_end(...,
  "last")`, then **re-labeled to the last trading day** of each month
  (values unchanged; signal dates must be trading days) — same as the
  parent file. The signal value at T is the variable-lookback total
  return ending at T, where the lookback is selected by T's month-end
  VIX close (known at T — no lookahead).
- **Calibration window (CXO):** monthly VIX closes Jan 1990–Dec 2006
  (204 months), deliberately before the SACEMS sample (assets from Feb
  2006).

## 4. The inverse-VIX lookback mapping (CXO's stated rule + computed endpoints)

CXO's free text (verified by direct read of the CXO page, 2026-10-27):
monthly VIX closes Jan 1990–Dec 2006 set the range; buffer factors 0.9
(bottom) and 1.1 (top) extend the actual inverse-VIX range; the
buffer-extended range is split into 12 equal increments, mapped "by
rounding" into lookbacks of 1 month (lowest segment) to 12 months
(highest segment); each future end-of-month inverse VIX translates into
that month's lookback.

**Computed endpoints** (from `data/vix_cache.csv`; recomputed at runtime
and asserted against the docstring values in `main()` — these are
COMPUTED values, not published ones):
- Raw monthly VIX closes, Jan 1990–Dec 2006: min 10.63 (1994-01-31),
  max 44.28 (1998-08-31). Inverse-VIX range: [0.022584, 0.094073].
- Buffered: lo = 0.9 × 0.022584 = 0.020325, hi = 1.1 × 0.094073 =
  0.103481, width = (hi − lo)/12 = 0.006930.
- Inverse-VIX segment edges (lo → hi):
  0.02033, 0.02725, 0.03418, 0.04111, 0.04804, 0.05497, 0.06190,
  0.06883, 0.07576, 0.08269, 0.08962, 0.09655, 0.10348
- Equivalent VIX cutoffs (hi → lo):
  49.20, 36.69, 29.25, 24.32, 20.81, 18.19, 16.15, 14.53, 13.20,
  12.09, 11.16, 10.36, 9.66

**Lookback by month-end VIX** (segment membership, B3 — primary reading):

| Month-end VIX | Lookback |
|---|---|
| > 49.20 | 1m |
| 36.69 – 49.20 | 2m |
| 29.25 – 36.69 | 3m |
| 24.32 – 29.25 | 4m |
| 20.81 – 24.32 | 5m |
| 18.19 – 20.81 | 6m |
| 16.15 – 18.19 | 7m |
| 14.53 – 16.15 | 8m |
| 13.20 – 14.53 | 9m |
| 12.09 – 13.20 | 10m |
| 11.16 – 12.09 | 11m |
| ≤ 11.16 | 12m |

**Direction (read carefully):** the segments are of the INVERSE-VIX
range, and "lowest segment" means lowest INVERSE VIX, i.e. HIGHEST VIX.
So LOW VIX → HIGH inverse VIX → top segment → LONG lookback (12m);
HIGH VIX → LOW inverse VIX → bottom segment → SHORT lookback (1m).
This is the direction CXO's own argument requires (complacency → long
memory; panic → short memory) and matches the parent file's diagnostic
(variable lookback "runs LONG in low-VIX markets ... and SHORT in
high-VIX markets"; calm-2024 12m Top 1 +26.7% vs CXO +20.2%). Any summary
reading "1 month (lowest VIX) to 12 months (highest VIX)" has the
direction backwards; this build follows the source text.

**Out-of-range (B4):** inverse VIX outside the buffered range clips to
the nearest endpoint segment (VIX > 49.20 → 1m; VIX < 9.66 → 12m).
Observed Jan 2007–Sep 2026: 3 months clipped low (VIX > 49.20), 1 month
clipped high (VIX < 9.66).

## 5. Signal computation (per signal date T)

- L(T) = lookback from T's month-end VIX via §4 (segment membership).
- MOM_a(T) = L(T)-month total return of working-frame asset a at T
  (`pxm.iloc[i] / pxm.iloc[i − L(T)] − 1`).
- A month-end is signal-valid only if it has a genuine month-end VIX
  (B2), at least L(T) months of month-end history, and MOM_a(T) is
  non-NaN for **all 9 assets**; invalid month-ends emit no weights and
  are dropped from the monthly weight frame ("no pre-history weight
  emission").
- Picks = the `n_pick` assets with the largest MOM_a(T) (`nlargest`;
  deterministic tie-break by pandas order).
- w = 1/n_pick for each pick; 0 otherwise.

No absolute-momentum filter in the baseline (A5).

## 6. Portfolio construction (per signal date T)

- Equal-weight the top-n winners; monthly, fully rebalanced.
- Weights sum to 1.0 on active rows (hard `RuntimeError` otherwise).

## 7. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Ranking | Descending variable-lookback total return; ties by pandas `nlargest` order (deterministic) |
| Lookback mapping | Segment membership (floor), B3 primary; rounding variant is a reported sensitivity, not the signal |
| Incomplete momentum / missing VIX | Month-end dropped (no partial signals) |
| Out-of-range inverse VIX | Clip to endpoint segment (B4) |

## 8. Warmup and start of track record

- Declared class-level warmup: `min_history_months = MAX_LOOKBACK_M + 1 = 13`.
- Effective start: the first month-end with a genuine VIX close and
  complete L(T)-month momentum for all 9 assets — 2006-12-29 signal
  (equity from 2007-01-01), limited by DBC inception (Feb 2006) and the
  Dec 2006 lookback (11m).
  `compute_valid_start_date` returns the first valid signal month-end.
- `run()` does **not** strip the panel; the signal-validity gate is the
  warmup mechanism.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly.
- **Execution:** `run_daily_direct` returns B with **Convention A** —
  monthly weights ffill'd onto the daily index with **no internal
  shift**; the runner's `_portfolio_returns` applies `B.shift(1)`, so
  weights from signal month-end T apply from T+1 (no lookahead), as the
  docstring states. (No double-shift in this class.) Same as parent.

## 10. Panel contract

Does **not** override `Algo.prepare_panel`. Relies on the runner's
default contract (trim to the common valid period before `run()`). It
**partially self-loads its data**: the CASH leg (FRED DTB3 → synthetic
T-bill total-return index) and the VIX month-end series
(`data/vix_cache.csv` → calibration + monthly lookbacks) are read at
signal time; the EM_SLOT splice is built from the panel's EEM/EMB. The
panel contract applies to the 9 real price tickers; the synthetic legs
and the VIX mapping are built inside the file.

## 11. Reference results (internal comparison only — NO published table)

Run 2026-10-27 (`python3 research/sandbox/sandbox_strategy_sacems_varlb.py`;
prices through 2026-10-26; library Sharpe = CAGR/vol). Variable vs
fixed-4m, ALIGNED window Feb 2007 → Sep 2026:

| Mode | Varlb (CAGR / Sharpe / MaxDD) | Fixed-4m (CAGR / Sharpe / MaxDD) | ΔCAGR |
|---|---|---|---|
| `sacems_varlb_top1` | 10.40% / 0.55 / −37.71% | 10.74% / 0.60 / −30.13% | −0.34pp |
| `sacems_varlb_top2` | 10.80% / 0.75 / −23.05% | 12.30% / 0.91 / −22.86% | −1.50pp |
| `sacems_varlb_top3` | 11.22% / 0.92 / −21.67% | 10.46% / 0.90 / −23.40% | +0.76pp |

Full windows (own starts): varlb 2007-01-01→2026-10-26: Top 1 10.60% /
0.57 / −37.71%, Top 2 10.86% / 0.76 / −23.05%, Top 3 11.25% / 0.92 /
−21.67%. Fixed 2006-07-03→2026-10-26: Top 1 11.01% / 0.61 / −30.13%,
Top 2 12.64% / 0.93 / −22.86%, Top 3 10.80% / 0.93 / −23.40%.

Lookback distribution (249 signal months, Jan 2006–Sep 2026): mean
5.91m, median 6m. L=1: 11 (4.4%), L=2: 12, L=3: 29, L=4: 22, L=5: 33,
L=6: 42 (16.9%), L=7: 30, L=8: 30, L=9: 19, L=10: 11, L=11: 7,
L=12: 3 (1.2%).

B3 sensitivity (rounding mapping, aligned window): Top 1 10.03% / 0.54 /
−29.77%, Top 2 11.42% / 0.78 / −34.86%, Top 3 11.47% / 0.94 / −26.87%.
CAGRs within ±0.62pp of segment mapping, but MaxDDs differ by up to
~12pp — the "by rounding" reading is MATERIAL for drawdown. The two
mappings differ in 87 of 441 months (19.7%).

Turnover (allocation changes/yr, aligned window): varlb 5.7 / 7.3 / 7.7
vs fixed 6.1 / 7.6 / 8.6 — slightly LOWER turnover, so the shortfall is
not a turnover story.

**Verdict: MIXED** (cannot be VERIFIED — no published table). No
consistent edge over fixed-4m: Top 3 modestly better, Top 1 worse on
all three metrics, Top 2 materially worse on CAGR/Sharpe.

**Premise check:** the root file's own `main()` re-run 2026-10-27 prints
fixed-4m aligned 10.74% / 12.30% / 10.46% (vs its docstring's stale
8.78% / 10.84% / 9.23%) — fixed-4m now trails CXO's published 10.9% /
12.6% / 13.1% by only 0.16pp / 0.30pp / 2.64pp, so the variable
lookback is NOT needed to explain the Top 1/Top 2 gap, and varlb Top 1
(10.40%) sits FARTHER from CXO's 10.9% than fixed (10.74%) does.

## 12. Known deviations from source / assumptions (all labeled OUR SPEC)

- **A1–A5:** inherited from the parent file (EM splice; synthetic T-bill
  cash; no absolute-momentum filter). A3 (fixed 4m) is superseded here
  by the variable lookback and kept only as the comparison baseline.
- **B1:** VIX = Yahoo ^VIX daily closes (`data/vix_cache.csv`), not FRED
  VIXCLS (not present in the repo's FRED caches). Pre-2003 values are
  the CBOE's old-VXO backcast under the modern methodology.
- **B2:** genuine-month-end guard (last daily VIX close within 4 days of
  month-end); drops only Oct 2026 in 1990–2026.
- **B3:** "mapping these increments by rounding" read as SEGMENT
  MEMBERSHIP (primary); the rounding variant is a reported sensitivity.
  The two readings differ in 19.7% of months and up to ~12pp of MaxDD.
- **B4:** out-of-range inverse VIX clips to the endpoint segment.
- **B5:** the Sep 14, 2026 "legacy data workaround" change is paywalled
  and unknown; this build changes ONLY the lookback.
- **No per-mode ticker roles:** the registry carries no `"tickers"`
  dict — the universe is a module-level constant and EM_SLOT/CASH are
  synthetic slots, not tickers. This mirrors the parent file's flagged
  deviation (parent spec §12); documented as-is (follow the code).

## 13. Pseudocode

```
INPUT: daily price panel P (9 real tickers) + FRED DTB3 + daily ^VIX
# build working frame (as parent):
for t in [DBC, EFA, GLD, IWM, SPY, TLT, VNQ]: W[t] = P[t] (ffill)
r = EEM daily returns; r[2008-01-01 onward] = EMB daily returns
W[EM_SLOT] = cumprod(1 + r)                      # chained EM index
cash_r = (DTB3/100/252), from first non-zero rate
W[CASH] = cumprod(1 + cash_r)                    # synthetic T-bill TR index
# VIX calibration (once):
vix_m = month-end ^VIX closes, genuine month-ends only (gap <= 4d)
cal = vix_m[1990-01 .. 2006-12]                  # 204 months
lo = 0.9 * min(1/cal); hi = 1.1 * max(1/cal); width = (hi-lo)/12
# per signal month T:
L(T) = clip(floor((1/VIX(T) - lo)/width), 0, 11) + 1   # 1..12, B3
M = last-trading-day labels of each calendar month
pxm = W sampled at M
for each signal date T in M with genuine VIX(T) and i >= L(T):
    MOM = pxm[i]/pxm[i-L(T)] - 1                   # per asset
    if MOM all non-NaN:
        picks = nlargest(n_pick) of MOM(T)
        w[pick] = 1/n_pick
        emit w for T
# drop invalid month-ends; daily: ffill (no internal shift; runner shifts +1)
portfolio daily return: r(d) = Σ_i w_i(d-1) × (P_i(d)/P_i(d-1) − 1)
```

## 14. Promotion notes (for Maulin's call — do NOT act without it)

- Verdict is MIXED with no consistent edge over fixed-4m; the natural
  recommendation is HOLD in sandbox (do not promote on these numbers).
- If promoted anyway, the root `strategy_sacems.py` docstring needs two
  fixes that ride with promotion: (a) its validation numbers are stale
  (re-run prints fixed-4m aligned 10.74% / 12.30% / 10.46%, not the
  docstring's 8.78% / 10.84% / 9.23%); (b) its "mapping paywalled / not
  implemented" lines are now stale — the mapping is in the free text
  and is implemented here. Do NOT edit the root file before his call.
- Open question for promotion: which B3 reading CXO uses (segment vs
  rounding) — unresolvable without the paywalled results table.
