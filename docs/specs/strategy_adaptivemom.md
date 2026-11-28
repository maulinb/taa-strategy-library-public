# Implementation Spec — Adaptive Cross-Sectional Momentum

**File:** `strategy_adaptivemom.py` (class `AdaptiveCrossMomentum`)
**Source:** Original research — cross-sectional adaptive momentum experiment
(Oct 10, 2026). Related: `strategy_adapmom.py` (time-series vol-adaptive
momentum on binary SPY/BIL); Jegadeesh & Titman (1993) cross-sectional
momentum; Kaufman efficiency ratio (1995).
**Replication status:** original research.
**Spec scope:** all 4 registry modes.

## 1. Modes

| Mode | Lookback selection | Ranking measure |
|---|---|---|
| `adaptmom_volregime` | VIX regime: VIX < 15 → 12m; 15–25 → 6m; VIX > 25 → 3m; VIX NaN → 6m | Selected window's momentum |
| `adaptmom_trendstrength` | Per-asset Kaufman efficiency ratio (trailing 252d): ER > 0.30 → 12m, else 3m; ER NaN → 12m if valid | Per-asset window's momentum |
| `adaptmom_ensemble` | All three windows blended | Average cross-sectional rank across mom3/mom6/mom12 (rank 1 = best); gated on mean momentum > 0 |
| `adaptmom_fixed12` | Fixed 12m (control, identical mechanics) | 12m momentum |

All modes: 10-ETF cross-section, hold top-3 equal-weight, monthly
rebalance, absolute-momentum gate to BIL. The file docstring's verdict:
adaptation ≈ wash vs fixed 12-1 at higher turnover; all modes trail SPY on
CAGR, beat it on MaxDD.

## 2. Universe (exact tickers and roles)

| Role | Tickers |
|---|---|
| Cross-section | `SPY, QQQ, IWM, EFA, EEM, TLT, IEF, GLD, DBC, VNQ` (the `UNIVERSE` list, fixed order) |
| Cash fallback | `BIL` (100% when no asset passes the absolute gate) |
| Vol-regime signal | `^VIX` (month-end close, ffill'd; frame-first via `_get_vix`, else `data/vix_cache.csv`, else yfinance) |

`INVESTABLE = UNIVERSE + [BIL]`. Registry `tickers` role dict is
`{"cash": "BIL", "vix": "^VIX"}` for every mode. If any investable ticker
is missing from the panel, `compute_valid_start_date` raises `ValueError`.

## 3. Data inputs and point-in-time timing

- **Prices:** daily closes for the 10 ETFs + BIL (runner panel); VIX daily
  (frame-first, §2).
- **Signal calendar:** month-ends = actual last trading days
  (`groupby(index.to_period("M")).tail(1)`).
- **Momentum legs (1-month skip, 12-1 convention), trailing only:**
  at month-end d, `momK(d) = P(d−1)/P(d−K−1) − 1` for K ∈ {3, 6, 12}
  (returns of months d−K..d−1).
- **Efficiency ratio (trailing 252 trading days):**
  `ER(d) = |P(d) − P(d−252)| / Σ|daily changes over trailing 252d|`
  (NaN where the denominator is 0 or history is short).
- **No weights before the valid start:** `_compute_monthly_weights`
  zeroes all rows before `compute_valid_start_date` ("never emit weights
  before the momentum windows exist; never ffill momentum across assets
  with missing history").

## 4. Signal computation (per month-end d)

**Step 0 — shared validity gate.** If fewer than `TOP_N = 3` assets have
valid `mom12` at d, the month is skipped (no signal). This gives all four
modes one common valid start.

**Step 1 — per-mode ranking measure `sig(d)`** (one value per asset):

- `adaptmom_volregime`: `v = VIX(d)` (month-end close, ffill'd).
  `v < 15` → K=12; `v > 25` → K=3; else (incl. NaN) → K=6.
  `sig = momK(d)`.
- `adaptmom_trendstrength`: per asset a: `e = ER_a(d)`.
  `e > 0.30` → `sig_a = mom12_a(d)`; else → `sig_a = mom3_a(d)`;
  `e` NaN → `sig_a = mom12_a(d)` (falls back to 12m if valid).
- `adaptmom_ensemble`: rank each window's momentum cross-sectionally
  (`rank(ascending=False)`, rank 1 = best, NaN kept unranked); an asset
  missing any window is unrankable. `sig_a = −mean(rank3_a, rank6_a,
  rank12_a)` (higher = better average rank). Absolute gate: mean momentum
  across the three windows must be > 0, else the asset is NaN'd out.
- `adaptmom_fixed12`: `sig = mom12(d)`.

**Step 2 — absolute momentum gate** (all modes except ensemble, which has
its own gate in Step 1): keep only `sig > 0` (NaN stays NaN = unrankable).
Strictly positive — exactly 0.0 is ineligible.

**Step 3 — selection.** `eligible = sig.dropna()`. If empty → 100% BIL
that month. Else picks = top-3 by `eligible.nlargest(3)` (fewer than 3
eligible → hold however many qualify), equal weight `1/len(picks)`.

## 5. Portfolio construction (per month-end d)

Top-3 (or fewer) eligible assets, equal-weight; or 100% BIL when nothing
passes the gate. No leverage, no shorting. Active rows sum to 1.0
(verified to 1e-10; violation raises `RuntimeError`). The BIL column is
part of every row's index (0 when not held).

## 6. Tie-breaking and edge cases (normative)

| Decision | Rule |
|---|---|
| `sig == 0` | Ineligible (strict `> 0`); ensemble gate also strict |
| `VIX == 15` / `== 25` | `v < 15` → 12m; `v > 25` → 3m; exactly 15/25 → 6m |
| `ER == 0.30` | Strict `>` — exactly 0.30 → choppy → 3m window |
| Rank ties | `nlargest` keeps the first occurrence in `UNIVERSE` order |
| < 3 valid `mom12` | Month skipped (no signal at all) |
| 1–2 eligible assets | Hold them equal-weight (no forced third pick) |
| 0 eligible assets | 100% BIL |
| Asset missing a window (ensemble) | Unrankable for that month |

## 7. Gates/filters

- **Absolute-momentum gate:** an asset is only eligible if its ranking
  momentum is > 0 (ensemble: mean momentum across windows > 0). If no
  asset qualifies → 100% BIL.
- **Common validity gate:** ≥ 3 valid `mom12` values required per month
  (Step 0).
- No volatility filter beyond the VIX-regime lookback selector.

## 8. Warmup, validity, and start of track record

- `run()` applies `strip_until_all_tickers_valid` (all passed columns —
  the 10 ETFs + BIL + ^VIX; BIL's 2007-05-30 binds, VIX from 1990 does not).
- `compute_valid_start_date` = the first month-end with ≥ 3 valid `mom12`
  (13 month-ends of history) AND valid BIL → **2008-06-30** for all 4 modes.
  The 252d efficiency ratio is fully warmed by then.
- `run_daily_direct` forward-fills monthly weights to daily from that
  start date.
- **Panel contract (Oct 18, 2026): DEFAULT — runner trims to the common
  valid period (benign).** The strategy self-strips to first-all-valid and
  gates its first signal on the 13-month momentum warmup; the runner's
  pre-trim binds on the same ticker (BIL), so the trim destroys no history
  the mom3/6/12 or ER legs need. Results are identical on the full vs
  trimmed panel for all dates ≥ 2008-06-30. No code follow-up needed.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly. The top-3 cohort is re-selected at
  each month-end.
- **Signal → execution (Convention A; 2026-10-13 audit fix removed the
  in-code `.ffill().shift(1)`):** `B_d[t]` = weights DECIDED at close t.
  The runner's `B.shift(1)` applies the one-trading-day execution lag
  (previously double-shifted — one extra stale day at each month start;
  quoted pre-fix figures need re-validation).
- **Between signals:** target weights held constant (ffill) on each daily
  trading day.
- **Costs:** the library run charges no turnover costs on these modes
  (the file's standalone validation used 2 bps one-way: trendstrength
  4.8x/yr, fixed12 2.7x/yr, volregime 3.7x/yr, ensemble 3.2x/yr turnover).

## 10. Worked example

Month-end d = 2020-03-31, `adaptmom_volregime`: VIX close = 53.5 > 25 →
3m window. `mom3`: GLD +0.04, TLT +0.06, BIL n/a (cash), SPY −0.19, …
Eligible (mom3 > 0): TLT, GLD, IEF (+0.02). Picks = TLT/GLD/IEF at 1/3
each for April 2020. (`fixed12` that month: `mom12` still positive for
SPY/QQQ → stayed long equities into the crash — the documented
showcase/wash contrast.)

`adaptmom_ensemble`, d = 2022-06-30: mean cross-sectional ranks —
DBC 2.0, GLD 3.3, TLT 4.1, …; mean-momentum gate kills nothing (all three
have positive mean momentum) → DBC/GLD/TLT at 1/3 each.

## 11. Reference results (for validation, not for fitting)

From `data/final_summary_report.csv`, **Oct 17, 2026 full-library run**
(all modes 2008-06-30 → 2026-10-16):

| Mode | CAGR | Sharpe | MaxDD |
|---|---|---|---|
| `adaptmom_volregime` | 7.82% | 0.49 | −27.51% |
| `adaptmom_trendstrength` | 8.39% | 0.55 | −25.34% |
| `adaptmom_ensemble` | 7.73% | 0.49 | −26.68% |
| `adaptmom_fixed12` | 8.14% | 0.53 | −26.05% |

**History:** the file docstring's Oct-10 validation (2007-06 → 2026-10,
monthly, 2 bps) reported trendstrength 8.78% / 0.557 / −25.44%,
fixed12 8.70% / 0.540 / −26.39%, volregime 8.57% / 0.523 / −27.54%,
ensemble 8.36% / 0.506 / −26.79% vs SPY 10.75% / 0.546 / −55.19% —
pre-Convention-A-fix ("quoted figures pre-date the fix; re-validate on
the next full run"). The figures above are the current baseline.

## 12. Known deviations from the source

Original research — no paper. Documented spec choices (all OUR SPEC):

1. VIX regime cutoffs (15/25) and the ER cutoff (0.30) are free
   parameters (Kaufman suggests ~0.3 as a trend/chop boundary).
2. 1-month skip on all momentum legs (12-1 convention).
3. Absolute-momentum gate to BIL (not in Jegadeesh–Titman).
4. Ensemble rank-blend ("don't choose" the window) is the implementer's
   design.
5. Execution timing standardized to Convention A 2026-10-13 (t+1).

## 13. Pseudocode

```
INPUT: daily panel P for the 10 ETFs + BIL + ^VIX   # runner-trimmed to common valid period (§8)
STRIP P to first all-valid date (BIL binds: 2007-05-30)
M = actual last trading day of each month in P
for each month-end d in M:
    momK(d) = P(d-1)/P(d-K-1) - 1 for K in {3,6,12}     # 1-month skip
    if fewer than 3 assets have valid mom12(d): continue  # common gate
    if mode == volregime:
        v = VIX(d) (ffill'd); K = 12 if v<15 else 3 if v>25 else 6   # NaN -> 6
        sig = momK(d)
    elif mode == trendstrength:
        for a: sig[a] = mom12[a] if ER_a(d) > 0.30 (or ER NaN) else mom3[a]
    elif mode == ensemble:
        ranks = cross-sectional rank of mom3/mom6/mom12 (rank 1 = best; NaN unranked)
        sig = -mean(ranks) over assets valid in all 3; drop where mean momentum <= 0
    else:  # fixed12
        sig = mom12(d)
    sig = sig where sig > 0 (NaN stays NaN)            # absolute gate (ensemble: own gate)
    eligible = sig.dropna()
    if empty: w = {BIL: 1.0}
    else: picks = eligible.nlargest(min(3, len)); w = 1/len(picks) on picks
    assert sum(w) == 1.0 (tol 1e-10)
    emit w as target weights decided at close d
zero all rows before the first month-end with >=3 valid mom12 + BIL (2008-06-30)
ffill monthly weights to daily from start; each month's weights take effect next trading day
portfolio daily return: r(d) = Σ_i w_i(d-1) × (P_i(d)/P_i(d-1) − 1)
```
