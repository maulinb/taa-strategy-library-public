# Implementation Spec — Optimal TS/CS Momentum Blend (Schmid & Wirth 2021)

**File:** `strategy_tscsblend.py` (class `TSCSBlend`)
**Source:** Olivier Schmid & Patrick Wirth (2021), "Optimal Allocation
to Time-Series and Cross-Sectional Momentum", The Journal of Portfolio
Management, Multi-Asset Special Issue 2021, Vol. 47 No. 4, pp. 160–179,
DOI: 10.3905/jpm.2021.1.213 (paywalled; paper page verified via PM
Research, Oct 2026).
**Replication status:** LABELED RECONSTRUCTION. The exact
optimal-combination derivation (trend strengths + cross-instrument
correlations) was not recoverable from open sources; the blend is a
trailing 36-month Sharpe-maximizing grid over the TS/CS mix — a
reconstruction of the paper's *economic* rule (allocate toward
whichever sleeve the recent data favors), not its analytical formula.
Do not attribute specific numbers to the paper.
**Spec scope:** the `TSCSBlend` class and its 2 registry modes
(`tscsblend_opt`, `tscsblend_50`).

## 1. Modes

| Mode | `blend` | Rule |
|---|---|---|
| `tscsblend_opt` | `"optimal"` | TS weight = trailing-36m Sharpe-maximizing grid over [0, 1] step 0.05; CS weight = 1 − w |
| `tscsblend_50` | `"fixed50"` | Fixed 50/50 TS/CS baseline |

Both modes share identical universe, sleeve construction, and
formation; they differ only in how the TS/CS mix weight is chosen.
Both sleeves are gross-1.0 invested on decided months (no cash leg);
pre-formation months with all-NaN formation emit zero rows (see
§4 Step 2's skip rule).

## 2. Universe (exact tickers and roles)

- **Universe (8 ETFs, fixed order):** `SPY, EFA, EEM, AGG, IEF, TLT,
  GLD, VNQ` (registry `"tickers"` maps role→ticker with identical
  names; `UNIVERSE` module constant).
- `N_CS_LEG = 3` — CS sleeve: long top-3 / short bottom-3.
- No cash ticker. The strategy is always fully invested across the
  two sleeves (each gross 1.0; the blend is a convex combination).
- `run()` reindexes the input panel to exactly these 8 columns and
  raises `ValueError` if there is no overlapping all-valid history.

## 3. Data inputs and point-in-time timing

- **Prices:** daily closes from the runner panel (yahoo: the 8
  tickers; `DATA_SOURCES` declares exactly these).
- **Signal calendar:** **true last trading day of each calendar
  month** via `trading_calendar.month_end(S.index.to_series(), "max")`
  — every month gets a signal (explicitly NOT the calendar-month-end ∩
  trading-day intersection, which the code comments note "silently
  skips ~30% of months when month-end falls on a weekend/holiday").
- **Formation (12-1):** on monthly closes M,
  `formation(t) = M(t−1)/M(t−12) − 1` — the 11-month return ending one
  month ago (skip-month built in). NaN until 13 monthly closes exist.
- **Sleeve returns (for the optimizer):** monthly — `mrets =
  M.pct_change()`; sleeve return over the month ending t uses the
  weights decided at t−1: `ts_rets = (ts_w.shift(1) × mrets).sum()`.
  All causal.

## 4. Signal computation (per month-end T)

Let `form(T)` be the 12-1 formation vector over the 8 ETFs.

**Step 1 — sleeve weights from one formation vector**
(`_sleeve_weights`):

- Valid = non-NaN formation values; `n = len(valid)`. If `n == 0` →
  both sleeves zero.
- **TS sleeve** (Moskowitz-Ooi-Pedersen style): `ts_i = sign(form_i) /
  n` over valid assets — sign of own trend, equal-weighted,
  **gross 1.0** (net sums to `(n_pos − n_neg)/n` — ±1 only when all
  valid signs agree; e.g. 6 positive / 2 negative → net +0.5;
  gross Σ|·| = 1.0).
  `sign(0) = 0` → zero weight for exactly-flat formation.
- **CS sleeve** (Jegadeesh-Titman style): `k = min(3, n//2)`; rank
  valid by formation ascending; long the top-k at `+1/(2k)`, short the
  bottom-k at `−1/(2k)` — dollar-neutral, **gross 1.0**. If `k == 0`
  (fewer than 2 valid) → CS sleeve zero.

**Step 2 — blend weight:**

- `tscsblend_50`: `w = 0.5` always.
- `tscsblend_opt`: trailing-`opt_window_months = 36` Sharpe-maximizing
  grid: over `grid_w ∈ {0.00, 0.05, …, 1.00}`, `port = grid_w·t +
  (1−grid_w)·c` on the trailing 36 monthly sleeve returns,
  `sharpe = mean/sd` (sd ≤ 1e-12 → −inf); pick the maximizing
  `grid_w`. **Tie-break: strict `>` keeps the FIRST (lowest) grid
  point achieving the max.** If fewer than 36 active sleeve-return
  months exist at T → the month is skipped (zero row).
- **Active-month filter:** the optimizer's trailing window uses only
  months where the lagged TS weights were non-zero
  (`active_m = ts_w.shift(1).abs().sum() > 1e-12`) — the pre-formation
  zero-weight tail is excluded so it doesn't dilute the window.
- If `form(T)` is all-NaN → skip the month (zero row).

**Step 3 — blended row:**
`B_monthly[T] = w·ts_w[T] + (1−w)·cs_w[T]`.

## 5. Portfolio construction (per month-end T)

- The blended row is a convex combination of two gross-1.0 sleeves:
  total gross = 1.0 (TS leg gross 1.0 scaled by w, CS leg gross 1.0
  scaled by 1−w). Net exposure varies with the sign mix.
- No cash leg, no renormalization, no sum-to-1 assertion (signed
  weights; the blend is exact by construction).
- The class overrides `run()` entirely and does NOT use the Algo
  base-class machinery: `init_weights()` returns None (required by the
  base class, unused).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Formation ranking ties | `valid.sort_values()` default (pandas quicksort, not stable) — no deterministic tie-break specified |
| Exactly-flat formation | `sign(0) = 0` → zero TS weight for that asset |
| Optimizer grid ties | Strict `>` → first (lowest) TS weight achieving the max Sharpe |
| All-Sharpe-−inf window | `best_w` stays at its init 0.5 (grid never improves on −inf) |
| `k = min(3, n//2)` | Fewer than 6 valid assets → smaller CS legs; fewer than 2 → no CS sleeve |

## 7. Trailing-Sharpe optimizer (`tscsblend_opt` only)

The optimizer operationalizes the paper's economic intuition
(data-driven tilt toward the better sleeve) with different machinery:
a 36-month trailing Sharpe grid search over the TS weight instead of
the paper's trend-strength/correlation derivation. It is
backward-looking by construction: it chases whichever sleeve won the
last 36 months. Validation (see §11): it does NOT beat the fixed 50/50
mix on the 2005–2026 window (lower CAGR and Sharpe; slightly better
MaxDD).

## 8. Warmup, validity, and start of track record

- **Warmup:** 12m formation + 36m optimization window for the opt
  mode: `min_history_months = 48` if `blend == "optimal"` else `13`
  (base-class attribute). In code, the opt mode additionally requires
  36 active sleeve-return months before emitting its first blended
  row.
- **Panel contract:** runner default (no `prepare_panel` override).
  `run(S)`: `S.reindex(columns=universe).sort_index().ffill()`,
  then trims to the first date where ALL 8 tickers are valid
  (`S.dropna(how="any").index.min()`); raises `ValueError` if none.
  No `strip_until_all_tickers_valid` call — the trim is hand-rolled
  (ffill-then-dropna).
- **Track-record start:** the daily panel starts at the first
  all-valid date; the smoke test additionally trims the pre-signal
  uninvested tail (first active allocation) before computing stats.
  Validation windows: opt from 2008-11-28, 50/50 from 2005-11-30.

## 9. Rebalance schedule and execution timing

- **Rebalance:** monthly. Sleeve weights are recomputed from each
  month-end's formation; the opt-mode blend weight is recomputed from
  the trailing 36m window each month.
- **Signal → execution:** weights are **recorded at the signal date**
  (decision-date B); the runner applies them t+1 (Convention A — no
  pre-shift inside the code). The docstring states this explicitly.
  Between month-ends the portfolio is buy-and-hold: `B_daily =
  B_monthly.reindex(daily).ffill().fillna(0)`.
- **Daily returns accounting:** `X_daily =
  S.pct_change().add(1).fillna(1)`; the smoke test computes
  `(B.shift(1)·(X−1))` and trims to the first active allocation.

## 10. Worked example

At month-end T, 12-1 formations: SPY +18%, EFA +12%, EEM +9%, VNQ
+6%, GLD +4%, AGG +2%, IEF −1%, TLT −3% (all valid, n=8). TS sleeve:
+1/8 each on the six positives, −1/8 on IEF and TLT. CS sleeve (k=3):
long SPY/EFA/EEM at +1/6 each; short TLT/IEF/AGG at −1/6 each.
`tscsblend_50`: each asset gets 0.5·TS + 0.5·CS — e.g. SPY:
0.5×(1/8)+0.5×(1/6) = 14.58%; TLT: 0.5×(−1/8)+0.5×(−1/6) = −14.58%.
`tscsblend_opt`: suppose the trailing-36m Sharpe grid picks w=0.65 →
SPY: 0.65/8 + 0.35/6 = 13.96%, etc. The blended row takes effect the
next trading day and is held all month.

## 11. Reference results (for validation, not for fitting)

Smoke test 2026-10-13, yfinance daily, Convention A t+1, true
last-trading-day monthly signals (from the docstring):

- `tscsblend_opt`: **0.56% CAGR / 0.06 Sharpe / −28.33% MaxDD**
  (2008-11-28 → 2026-10-13)
- `tscsblend_50`: **2.80% / 0.26 / −30.19%**
  (2005-11-30 → 2026-10-13)

The trailing-Sharpe optimizer does NOT beat fixed 50/50 on this
window. No paper figure is available for comparison (paywalled) —
treat all numbers as reconstruction output, not replication. Paper
map: `data/paper_algorithm_map.csv` (NOT updated by this build — the
docstring notes the row is to be added when the map is next edited).

## 12. Known deviations from the paper / write-up

1. **Universe:** liquid-ETF proxies (8 ETFs) instead of the paper's
   futures/asset-class universe.
2. **Signals:** monthly, not daily.
3. **Blend machinery:** trailing-36m Sharpe grid search instead of the
   paper's correlation/trend-strength derivation — same economic
   intuition, different math. Do not cite the paper for our specific
   weights or thresholds.
4. **Shorts** with no borrow costs; both sleeves gross-1.0 invested
   on decided months (no cash leg; pre-formation months emit zero rows).

## 13. Pseudocode

```
INPUT: daily close panel S for {SPY,EFA,EEM,AGG,IEF,TLT,GLD,VNQ}
S = S[universe].sort_index().ffill(); trim to first all-8-valid date
monthly_dates = true last trading day of each calendar month in S
M = S.loc[monthly_dates];  mrets = M.pct_change()
form = M.shift(1)/M.shift(12) − 1                        # 12-1 formation
for each month-end t:
    valid = form[t].dropna(); n = len(valid)
    ts = sign(valid)/n                                    # gross 1.0
    k = min(3, n//2)
    cs = 0; if k>0: cs[top-k] = +1/(2k); cs[bottom-k] = −1/(2k)  # gross 1.0
    store ts_w[t], cs_w[t]
ts_rets[t] = ts_w[t−1]·mrets[t];  cs_rets[t] = cs_w[t−1]·mrets[t]
active = months with ts_w[t−1] ≠ 0
for each month-end t with form[t] not all-NaN:
    opt:  hist = last 36 active sleeve returns ≤ t; skip if < 36
          w = argmax over {0,.05,…,1} of Sharpe(w·hist_ts + (1−w)·hist_cs)
    50:   w = 0.5
    B_monthly[t] = w·ts_w[t] + (1−w)·cs_w[t]              # Convention A: decision-date
B_daily = B_monthly ffilled onto daily index
returns: r(d) = Σ_i B_i(d−1) × (S_i(d)/S_i(d−1) − 1)     # runner t+1
```

## 14. Known code quirks / bugs (as-is behavior)

1. **`from_registry` is case-SENSITIVE** (`if mode not in
   TSCSBLEND_MODE_REGISTRY` — no `.lower()`), unlike every sibling
   strategy file. `TSCSBlend.from_registry("TSCSBLEND_OPT")` raises
   `ValueError`. CODE-SMELL.
2. **`run()` bypasses the Algo base class entirely** (`init_weights`
   returns None; no `run_daily_direct`). Any base-class behavior
   (e.g. future `prepare_panel` handling in `Algo.run`) does not
   apply to this strategy.
3. **Optimizer window pairing:** `hist_ts` and `hist_cs` are
   `.dropna()`'d independently before `_optimal_ts_weight`, which
   then slices both with `iloc[-w:]`. If their lengths ever differed,
   the trailing windows would misalign. In practice both derive from
   the same `mrets` over the same active mask, so they match — but a
   builder must preserve the shared-mask construction.
4. **`init_weights` docstring says "unused — run() is overridden"** —
   accurate, but it means base-class contract changes to `run()` flow
   silently skip this strategy.
