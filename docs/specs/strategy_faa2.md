# Implementation Spec — Flexible Asset Allocation (Keller & van Putten 2012)

**File:** `strategy_faa2.py` (class `FlexibleAssetAllocation`)
**Source:** Wouter J. Keller & Hugo S. van Putten, "Generalized Momentum
and Flexible Asset Allocation (FAA): An Heuristic Approach", SSRN 2193735,
Dec 2012 (draft v0.98). Paper reports ~14.2%/yr over 1998–2012 on the
paper's own funds (BestFolio rebuild: 14.6%).
**Replication status:** verified replication — fixed Oct 8, 2026 to the
exact paper spec (was: top-4 by 12m ret/vol with a dead crash-protection
branch that could never trigger). Replication: 14.02% CAGR 1998–2012 vs
paper ~14.2%.
**Spec scope:** the `FlexibleAssetAllocation` implementation and both modes
(`faa2` plus its programmatically generated `faa2_sahm` twin).

## 1. Modes

| Mode | `sahm_gate` | Crash protection |
|---|---|---|
| `faa2` | False | Any top-3 pick with negative 4m return momentum is replaced by the safe asset (paper rule) |
| `faa2_sahm` | True | Same replacement, but ONLY when the Sahm Rule signals a recession — otherwise negative-momentum picks are kept (risk-on) |

`FAA2_MODE_REGISTRY` declares only `faa2`; the `<mode>_sahm` twin is
generated programmatically (copies the config, sets `sahm_gate=True`,
appends " (Sahm-gated)" to the label). The Sahm-gated variants were added
2026-10-15 per Maulin's decision (ticket #78); existing modes are
untouched. Research (research/beargate_reentry/, Oct 2026): +0.7pp to
+3.7pp CAGR across the 10 defensive algos, ~80% fewer false defensive
months, at the cost of halved crisis hit rate.

Plus 3 labeled low-drawdown extension modes (Nov 25, 2026; audit §3) —
NEW modes only, originals untouched (the runner key
`flexibleassetallocation_ext` is a copy of `faa2_sahm` under the class
label `FlexibleAssetAllocation`, as the original is):

| Mode | Proxy chain | Seam | Label |
|---|---|---|---|
| `faa2_ext` | VEA ← EFA, BND ← AGG | 2007-07-26 / 2007-04-10 | PROXY (EFA) + SPLICE-equivalent (AGG) |
| `faa2_sahm_ext` | VEA ← EFA, BND ← AGG | 2007-07-26 / 2007-04-10 | PROXY (EFA) + SPLICE-equivalent (AGG) |
| `FlexibleAssetAllocation_ext` | VEA ← EFA, BND ← AGG | 2007-07-26 / 2007-04-10 | PROXY (EFA) + SPLICE-equivalent (AGG) |

Same parameters as their base modes. The `_ext` modes are NOT
auto-twinned with `_sahm` — they are added after the Sahm loop in the
file. Measured overlap costs (panel, total-return legs): EFA vs VEA
−0.45pp/yr (2007-07-26→2026-11-23); AGG vs BND ~0. The ranking panel
keeps SPY as an 8th ranked column exactly as the original; the proxies
EFA/AGG are never ranked. Earliest track start 2006-06-30
(runner-verified §11a).

## 2. Universe (exact tickers and roles)

**Risky universe (7 assets, fixed order):** `VTI, VEA, VWO, BND, SHY, DBC,
VNQ` (order matters only for deterministic tie-breaking, §6).

**Safe asset:** `SHY` (paper: VFISX; here the SHY ETF equivalent). Note
SHY is BOTH in the risky universe AND the safe asset — when crash
protection fires, the bad picks' weight is added onto SHY's column
(whether or not SHY was itself picked).

Per-mode tickers: `{cash: SHY}` in the registry; the risky list is the
class-level `RISKY_ASSETS`.

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes for the 7 risky assets.
- **Signal calendar:** monthly month-ends via
  `trading_calendar.month_end(prices, "last")` (actual last trading day).
- **Vol/corr inputs:** daily returns of the same 7 assets (trailing
  84-trading-day windows, min_periods=63).
- **Sahm gate input (`faa2_sahm` only):** monthly U.S. unemployment rate
  (UNRATE, FRED) via `data/sahm_gate.py::sahm_trigger_at` — Sahm ≥ 0.5
  percentage points with a one-month release lag (no lookahead). See §7.

## 4. Signal computation (per signal date T)

The paper's generalized (RAVC) ranking, computed exactly:

**Step 1 — R (return):** 4-month total-return momentum:
ret_lb(T) = C(T)/C(T−4) − 1 on month-end closes (`monthly.pct_change(4)`).
r_rank = rank across the 7 funds, **descending** (rank 1 = highest return).

**Step 2 — V (volatility):** 4-month vol from daily returns:
vol(T) = std of trailing 84 trading days × √252 (min_periods = 63),
evaluated at month-ends. v_rank = rank **ascending** (rank 1 = lowest vol).

**Step 3 — C (correlation):** each fund's average pairwise correlation
with the other 6 funds over the trailing 84 trading days of daily returns
(min 63 obs), ex-self mean: avg_corr_i = (Σ_j corr_ij − 1)/6.
c_rank = rank **ascending** (rank 1 = lowest correlation).

**Step 4 — composite score (lower is better):**
L_i(T) = 1.0 × r_rank_i + 0.5 × v_rank_i + 0.5 × c_rank_i
(paper weights wR=1.0, wV=0.5, wC=0.5).

**Step 5 — selection:** order = L.rank(axis=1, ascending=True,
method="first"); picked = order ≤ 3. Only months where every fund has a
valid score are kept (warmup filter).

**Step 6 — crash protection:** bad = picked & (ret_lb < 0) — any selected
fund with negative 4-month return momentum. With `sahm_gate`: bad = bad &
sahm_trigger_at(L.index) (recession only). Weights are set BEFORE the
drop, per the authors' clarification: each of the N=3 slots is worth 1/3;
good picks keep their slots, bad picks' slots go to the safe asset.

## 5. Portfolio construction (per signal date T)

- good = picked & ~bad; w_good = 1/3 each.
- cash_w = (number of bad picks)/3 → added to the SHY column (SHY is in
  the universe, so `w[SHY] += cash_w`; a SHY pick that was itself "good"
  keeps its 1/3 slot plus the cash weight).
- Weights sum to exactly 1.0 by construction (3 slots × 1/3).
- Months failing the warmup filter get 0.0 (reindexed to the full
  month-end grid, `fillna(0.0)`).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Composite-score ties | Deterministic: `rank(method="first")` — earlier in the §2 universe order (VTI, VEA, VWO, BND, SHY, DBC, VNQ) wins the tie. The paper does not specify tie handling. Enforced in code Nov 18, 2026: `compute_monthly_weights` reorders L to §2 universe order before ranking (any extra panel ticker, e.g. SPY, falls back to alphabetical order at the end); previously the rank followed the runner panel's per-process column order, so identical L scores picked different funds run to run (faa2 CAGRs 7.22/7.55/8.35/7.27% across four runs). `run_all_strategies.py` now also sorts per-run tickers, so every panel is deterministic |
| Negative-momentum test | Strict `ret_lb < 0`; exactly 0.0 counts as good (kept) |
| Crash-protection trigger | `faa2`: every negative-momentum pick replaced. `faa2_sahm`: replaced only when Sahm ≥ 0.5 (recession); otherwise kept |
| Warmup months | Zero weights (not cash); the runner trims leading all-zero rows |

## 7. Sahm-gated crash protection (`faa2_sahm`)

The crash-protection replacement is gated by the Sahm Rule recession
indicator: negative-momentum picks are only replaced by SHY when the Sahm
Rule signals a recession; otherwise they are kept (risk-on). Implemented
via `data/sahm_gate.py::sahm_trigger_at(L.index)` — monthly UNRATE,
Sahm = 3m avg − trailing-12m min of that avg, trigger at ≥ 0.5pp, with a
one-month release lag. Research basis: research/beargate_reentry/
(Oct 2026).

## 8. Warmup, validity, and start of track record

- **Warmup is the indicator warmup:** the 4-month return needs 4 month-ends
  and the vol/corr need 84 trading days (~4 months); only months where all
  7 funds have valid R/V/C scores are kept. Class-level
  `min_history_months=6`.
- `run()` strips the input panel to first-all-valid
  (`strip_until_all_tickers_valid`) BEFORE `run_daily_direct` computes —
  warmup is computed on the trimmed panel by construction.
- Reference data: first valid month-end 2007-11-30.
- **Panel contract (Oct 18, 2026):** DEFAULT — the runner may trim to the
  common valid period. The strategy itself strips to first-all-valid of
  the 7-asset universe before computing anything, and the 4m/84d
  indicators are post-trim by construction (the binding tickers have no
  pre-trim history to consume). No `prepare_panel` override; no code
  follow-up pending.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly. The top-3 RAVC selection is recomputed
  every month-end and the portfolio fully rebalanced.
- **Signal → execution:** Convention A — `run_daily_direct` returns
  decision-date weights (B reindexed onto trading days with
  `method='ffill'`, NO inner shift); the runner's `B.shift(1)` applies the
  one-day execution lag. The file header is explicit: "B.loc[t] is the
  target decided at close t. Apply B.shift(1) before daily returns (the
  runner does); AlgoResult equity read standalone is not timing-safe."
- **Between signals:** weights held constant (forward-filled) daily; no
  intra-month trading.
- **Daily returns accounting:** r(d) = Σ_i w_i(d−1) × (P_i(d)/P_i(d−1) − 1).

## 10. Worked example

Month-end T. Suppose the ranks give composite scores:
VTI 5.5, VWO 6.5, VEA 7.5, BND 7.5, SHY 8.5, DBC 10.0, VNQ 10.5.
Top-3 by L: VTI (5.5), VWO (6.5), then the 7.5 tie between VEA and BND —
`method="first"` picks VEA (earlier in universe order).
Suppose VWO's 4m return is −3% (negative) while VTI/VEA are positive:
- `faa2`: bad = {VWO} → w_VTI = 33.33%, w_VEA = 33.33%, w_SHY = 33.33%.
- `faa2_sahm` with no Sahm trigger: VWO kept →
  w_VTI = w_VWO = w_VEA = 33.33%, w_SHY = 0%.
Weights take effect the next trading day and are held all month.

## 11. Reference results (for validation, not for fitting)

From `data/final_summary_report.csv` — the Oct 17, 2026 full-library run
(file written 2026-10-18):

| Mode | Window | CAGR | Sharpe | MaxDD |
|---|---|---|---|---|
| `faa2` | 2007-11-30 → 2026-10-16 | 7.81% | 0.901 | −10.59% |
| `faa2_sahm` | 2007-11-30 → 2026-10-16 | 7.93% | 0.865 | −17.31% |

Paper replication (1998–2012, mutual-fund proxies, QRAAX→^SPGSCI):
ours 14.02% CAGR vs paper ~14.2% vs BestFolio rebuild 14.6% — match
(`data/faa2_paper_replication.csv`). Note: the 1998–2012 replication uses
the paper's own fund history; the daily-data ETF variant (2008+) is what
the runner reports above. Note (Nov 18, 2026): the runner-window figures
above are single draws from the pre-fix noisy distribution — identical L
scores picked different funds run to run (faa2 CAGRs 7.22/7.55/8.35/7.27%
across four runs; the Nov 13 run showed 7.22%). The post-fix figure is
set by the next full-library run; do not treat the pre-fix numbers as
exact.

### 11a. Extension modes (runner-trial verified Nov 25, 2026)

MaxDD is daily-basis unless stated; the monthly-basis figure follows in
parentheses. All figures total-return legs, window ends 2026-11-23.
Overlap window reproduces the original to the digit for all three modes
(max|equity-ratio − 1| ≈ 1e-15).

- `faa2_sahm_ext`: **8.69% / 0.91 / −17.31% (−11.27% monthly)**
  (2006-06-30 → 2026-11-23). Proxy chain VEA←EFA, BND←AGG (seams
  2007-07-26 / 2007-04-10).
- `faa2_ext`: **8.53% / 0.93 / −10.59% (−9.05% monthly)**
  (2006-06-30 → 2026-11-23). Same proxy chain.
- `FlexibleAssetAllocation_ext`: **8.69% / 0.91 / −17.31% (−11.27%
  monthly)** (2006-06-30 → 2026-11-23). Same proxy chain — identical to
  `faa2_sahm_ext`, as designed (copy of the `faa2_sahm` config).

## 12. Known deviations from the paper / write-up

1. **Fixed Oct 8, 2026** to the exact paper spec (was: top-4 by 12m
   ret/vol with a dead crash-protection branch that could never trigger).
2. **Safe asset:** SHY (ETF) instead of the paper's VFISX.
3. **Execution timing:** monthly signal held through the following month,
   applied with the library's next-trading-day no-lookahead convention
   (the paper describes trading "at the close" of the signal month).
4. **Tie-breaking:** the paper does not specify tie handling; this
   implementation breaks composite-score ties by fixed universe order
   (`method="first"`).
5. **`faa2_sahm` is a library extension** (ticket #78, Maulin's decision
   2026-10-15), not part of Keller & van Putten (2012).

## 13. Pseudocode

```
INPUT: daily adjusted-close panel P for [VTI, VEA, VWO, BND, SHY, DBC, VNQ]
strip P to first all-valid date                                   # strategy self-trims
M = actual last trading day of each calendar month
R(T) = month-end pct_change(4)            # 4m total-return momentum
V(T) = std of trailing 84 trading days of daily rets × sqrt(252), min 63 obs, at month-ends
C(T) = per-fund mean pairwise correlation (ex-self) over trailing 84 trading days, min 63
r_rank = rank(R, descending);  v_rank = rank(V, ascending);  c_rank = rank(C, ascending)
L = 1.0×r_rank + 0.5×v_rank + 0.5×c_rank  (lower is better)
keep only months where all 7 funds have valid L                  # warmup
order = rank(L, ascending, method="first")   # ties → earlier in universe order
picked = (order ≤ 3)
bad = picked & (R < 0)
if sahm_gate:  bad = bad & sahm_trigger_at(months)               # recession only
good = picked & ~bad
w = good/3;  w[SHY] += bad.sum(axis=1)/3                         # SHY is in the universe
reindex w to the full month-end grid, fillna(0.0)
emit w as decision-date weights                                  # Convention A
# daily: ffill to trading days (no inner shift); runner applies B.shift(1)
portfolio daily return: r(d) = Σ_i w_i(d−1) × (P_i(d)/P_i(d−1) − 1)
```
