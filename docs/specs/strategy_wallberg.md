# Implementation Spec — Wallberg & Karolin Simple Portfolios

**File:** `strategy_wallberg.py` (class `Wallberg`)
**Source:** Wallberg & Karolin, "Simple Portfolios that Deliver Consistent
Decent Returns", arXiv:2610.36491 (q-fin.PM, posted Oct 27, 2026; paper
dated Feb 5, 2026). Authors: Oskar Edén Wallberg, Alexander Karolin
(KTH / Stanford VSR under Stephen P. Boyd). Full text read 2026-11-24
(arXiv HTML). Public framework:
https://github.com/AlexEmrik/consistent-decent-returns (code + web
explorer); factor-model package `pip install covforge`. Local PDF:
`docs/literature/wallberg_karolin_2026_simple_portfolios.pdf`.
**Replication status:** ACADEMIC PAPER REPLICATION (arXiv preprint, peer
review pending). Three of the four proposed portfolios are fully pinned
(tickers + method + every parameter + headline numbers) and VALIDATED on
total return; residual gaps are annotated as KNOWN DISCREPANCIES K1–K4
below (Oct 29 paper-results rule — paper number, our number, cause).
**Spec scope:** the `Wallberg` class and its four registry modes.

## 1. Modes

| Mode | Description |
|---|---|
| `wallberg_eq` | SPY/AGG/GLD equal weights (⅓ each), monthly rebalance (paper proposed #2, primary) |
| `wallberg_maxdiv` | SPY/TLT/GLD/IBIT maximum diversification, 8% vol-target scaling (paper proposed #3, primary) |
| `wallberg_maxdiv_novol` | Same max-div weights, fully invested, NO vol-target scaling (sensitivity — not in the paper) |
| `wallberg_spyvol` | SPY buy-and-hold under 8% volatility control (paper proposed #1, primary) |

The paper's fourth proposed portfolio (Momentum Universe, Markowitz +
1-month momentum on 26 ETFs) is NOT built: its 26-ticker set is
derivable only by category arithmetic (59 − Sector 11 − Country 15 −
Futures 7) and needs confirmation against the paper's repo before
building. The ridge-regression Markowitz variant is a documented
NEGATIVE (out-of-sample R-squared negative at every lambda) and is NOT
built.

## 2. Universe (exact tickers and roles)

Per-mode `tickers` dicts (roles are per-algorithm, §2.5):

| Mode | equity | bonds | gold | crypto | cash |
|---|---|---|---|---|---|
| `wallberg_eq` | SPY | AGG | GLD | — | BIL |
| `wallberg_maxdiv` | SPY | TLT | GLD | BTC-USD | BIL |
| `wallberg_maxdiv_novol` | SPY | TLT | GLD | BTC-USD | BIL |
| `wallberg_spyvol` | SPY | — | — | — | BIL |

- **Crypto leg:** the paper's fourth asset is IBIT (listed Jan 2024);
  the paper itself uses BTC spot extended back to 2017 as the pre-2024
  synthetic leg. We use repo-panel **BTC-USD** as the crypto leg for the
  whole window (D2). If IBIT enters the repo panel, switch the leg to
  IBIT from Jan 2024 and re-validate.
- **Cash leg:** the paper's cash earns the federal funds rate (FFR).
  We use a spliced daily risk-free series (D5): repo-panel BIL daily
  returns where available (May 2007 onward), and the FRED DGS1 1-year
  yield (monthly, in percent, /100/252 per trading day) before that.
  The cash leg AND the excess-return computation both use this series.
- **Long-only, no leverage, no shorting** (paper §6.1 common rules).
- **Panel contract:** `prepare_panel` returns the panel UNTRIMMED.
  The universe EXPANDS as assets pass the 126-day rule (D7): SPY/TLT/
  GLD from 2005, BTC-USD only once it has 126 trading days of history.
  The default trim-to-common-valid-period would start max-div at BTC
  inception and silently delete the 2005–2014 three-asset history (and
  the 126-day warmup the EWMA covariance needs). Missing early values
  are handled by the availability checks in `_monthly_decisions` — an
  asset is never traded before it is investable. All-NaN holiday rows
  are dropped downstream by the SPY-trading-day restriction in
  `run_daily_direct`. `PANEL_UNIVERSE` is set per mode from its tickers
  so another mode's later inception (BTC-USD, 2014) cannot truncate
  this mode's history.

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes from `data/taa_prices.csv`
  (`_load_panel`: columns SPY, AGG, GLD, TLT, BTC-USD, BIL; zeros
  replaced with NaN). SPY from 1993, TLT 2002, AGG 2003, GLD Nov
  2004, BTC-USD Sep 2014, BIL May 2007.
- **Risk-free series:** `data/fred_cache.csv`, column DGS1 (see §2).
- **Backtest window (paper):** 2005-01-01 → 2025-01-01, 5,032 trading
  days. Monthly trading, cost κ = 5×10⁻⁴ per dollar traded (paper
  Table 3: half of a 5 bp bid-ask spread).
- **Volatility target:** σ_tgt = **8%** everywhere (paper Table 3).
- **Minimum history:** 126 trading days before an asset is investable
  (paper H_min).
- **Execution (paper):** trades "at start of day at prior close". With
  close-only data we use the repo's month-end convention: weights
  decided at month-end t apply from the first trading day of month
  t+1 (D6). Metrics are computed on the DAILY equity curve (weights
  held constant within the month in the paper-validation path — they
  DRIFT; see §5), matching the paper's daily metric definitions
  (eq. 27–28: T = 5,032 trading days).
- **Trading-day calendar:** SPY trading days only (weekday AND SPY
  notna). The panel index carries weekend rows from crypto and US
  holidays with no equity price; those rows are excluded from both
  paths.

## 4. Signal computation (exact formulas)

Shared by both paths (`Wallberg._monthly_decisions`): the monthly
DECISIONS are identical in the paper-validation path and the runner
path — only the labels and the within-month accounting differ.

At each month-end t ≥ 2005-01-01:

1. **Available set.**
   - `wallberg_eq`: every listed asset with a non-NaN month-end close
     (fixed weights need no covariance estimate; GLD listed Nov 2004,
     so it is in from Jan 2005).
   - `wallberg_maxdiv` / `wallberg_maxdiv_novol` / `wallberg_spyvol`:
     assets with ≥ 126 trading days of (non-NaN) history up to t (D7).
2. **Weights.**
   - `wallberg_eq`: w = 1/len(avail) for each available asset.
   - `wallberg_spyvol`: w = 1.0 on SPY.
   - Max-div modes: EWMA covariance of daily returns (D3 — see §6)
     at t, then the closed-form maximum-diversification solution (D4):
     w ∝ Σ⁻¹σ, where σ = sqrt(diag(Σ)); normalize to sum 1. If any
     weight goes negative it is clipped to zero and the rest
     renormalized (labeled; the smoke test reports how often this
     binds — 0 months in 2005–2025).
3. **Volatility control** (`wallberg_maxdiv`, `wallberg_spyvol` only):
   θ = σ_tgt / √(w′Σw) on an annualized basis
   (√(w′Σw daily × 252)), capped at 1; w ← w·θ, remainder in cash
   (paper Table 3 "8% everywhere"). For max-div the covariance from
   step 2 is reused; for spyvol a fresh EWMA covariance is computed.
4. **Cash:** BIL weight = 1 − sum(w).
5. **NaN covariance (D10):** when the EWMA covariance is not yet
   estimable for an available asset (min_periods=126 on the pairwise
   overlapping history), `_maxdiv_weights` returns NaN weights and
   the decision row holds 100% cash. Observed once in 2005–2025:
   Jan–Apr 2015 (BTC-USD had passed the 126-day availability count
   but its pairwise covariance was still short of 126 overlapping
   observations; first BTC weight May 2015, 0.07).

## 5. Portfolio construction and execution timing

**Paper-validation path** (`run_paper_validation`, standalone smoke
test, Table-25 figures):
- Monthly decisions Be = B_dec.shift(1) (decision at month-end t
  earns month t+1's return); first month 100% cash.
- Within a month the weights DRIFT (no daily rebalancing): the daily
  curve is S(d) = Σᵢ wᵢ(m)·Pᵢ(d)/Pᵢ(base), base = previous month-end
  close; r_p(d) = S(d)/S(d−1) − 1, with the rebalance to w(m) on the
  first trading day of the month. Holding the month's weights constant
  on the daily frame would silently daily-rebalance — that error cost
  3.7pp of total return over 2005–2025 in testing. DO NOT "fix" it.
- Trading cost charged on rebalance days: κ·‖Δw‖₁ = κ·2·one-way
  turnover (paper eq. 10). One-way turnover (D8) = Σ|Δw|/2 per
  calendar year, averaged.
- Statistics are the PAPER's (eq. 27–28): total CAGR on calendar
  years; excess CAGR = geometric excess over the spliced risk-free
  series; σ = √252 × stdev of daily returns; Sharpe = excess/σ;
  MaxDD on the daily curve.

**Runner path** (`run_daily_direct`, via `Algo.run()`):
- Monthly decisions relabeled to the LAST TRADING DAY of each month
  (§2.2; values unchanged — resample("ME").last() already takes the
  last available observation), forward-filled to the SPY-trading-day
  index, decision-date aligned (Convention A — the runner applies the
  single T+1 execution lag; no inner shift).
- NaN decision cells are filled with 0.0 BEFORE forward-filling (D10:
  ffill() fills NaN cells too — filling after would propagate the
  previous month's asset weights into a cash row while BIL stays 1.0,
  weights summing to 2.0).
- Track record starts at the first real decision (Feb 2005).
- X = daily price relatives computed AFTER restricting to the
  SPY-trading-day index (computing pct_change on the full panel index
  and dropping weekend rows afterwards would zero every Monday ETF
  return and drop Friday→Sunday BTC moves — caught pre-promotion).
  X[BIL] = 1 + spliced risk-free return.
- Differences vs the paper-validation path (D9, all labeled): the
  runner rebalances DAILY to the monthly target weights (no drift);
  NO trading cost is charged (AlgoResult has no monthly-cost hook that
  would not mischarge on daily drift — the cost is ~0.02–0.05pp/yr at
  these turnovers); the window is the full panel (2005 → latest close);
  stats are the runner's canonical ones (Sharpe = CAGR/Vol,
  risk-free 0%).

## 6. Per-mode parameter tables

Common parameters (all modes): `START = 2005-01-01`,
`PUB_END = 2025-01-01` (paper window), `SIGMA_TGT = 0.08`,
`MIN_HISTORY = 126` trading days, `COST = 0.0005` ($/traded).

| Mode | kind | vol_control | Universe | Weighting | Vol target |
|---|---|---|---|---|---|
| `wallberg_eq` | eq | False | SPY/AGG/GLD | equal 1/3 each | none |
| `wallberg_maxdiv` | maxdiv | True | SPY/TLT/GLD/BTC-USD | max-div, closed form Σ⁻¹σ | 8%, θ capped at 1 |
| `wallberg_maxdiv_novol` | maxdiv | False | SPY/TLT/GLD/BTC-USD | max-div, closed form Σ⁻¹σ | none |
| `wallberg_spyvol` | spyvol | True | SPY | 100% SPY | 8%, θ capped at 1 |

Covariance (max-div modes and spyvol vol control): EWMA covariance of
daily returns, half-life 126 trading days (the paper's H_cov, §4),
min_periods=126 — in place of the paper's EM factor model (k=10). The
paper states simple estimators are a fully reasonable substitute for
3–4 assets; the EWMA half-life is the paper's own smoothing parameter.
A 126-day rolling sample covariance was tried first and produced ~2×
the paper's turnover (TO 0.87 vs 0.42 on max-div), because the hard
window drops 21 days at each monthly rebalance (D3).

## 7. Deviations from the paper (D1–D10)

- **D1 METRIC AMBIGUITY (paper-side quirk):** the paper defines r as
  the annualized geometric EXCESS return (eq. 27) and SR = r_e/σ
  (eq. 28) — but Table 25 does NOT satisfy SR = r/σ for any row
  (e.g. equal-weight 0.08/0.09 = 0.89 vs SR 0.68). The table IS
  consistent with r = TOTAL geometric return and SR = (r −
  r_f_avg)/σ with average FFR ~1.8% over 2005–2025 (4 of 5 rows
  within 0.01; SPY vc8% is the outlier, 0.47 predicted vs 0.53
  actual). The build therefore reports BOTH total CAGR and
  excess-over-BIL CAGR and Sharpe on both bases. Do not "fix" the
  paper's table.
- **D2 IBIT PROXY:** IBIT not in the repo panel; repo-panel BTC-USD
  used as the crypto leg (the paper's own synthetic leg), first weight
  May 2015.
- **D3 COVARIANCE:** EWMA covariance (half-life 126) in place of the
  paper's EM factor model (k=10). See §6.
- **D4 MAX-DIV SOLUTION:** closed form w ∝ Σ⁻¹σ, numpy (CVXPY not
  installed); negatives clipped to zero and renormalized (binds 0
  months in 2005–2025).
- **D5 CASH:** spliced daily risk-free series (BIL from May 2007,
  FRED DGS1 before that). Filling pre-2007 with 0% would overstate
  excess returns by ~0.5pp/yr.
- **D6 EXECUTION:** month-end decisions apply from the first trading
  day of the next month (close-only data).
- **D7 WINDOW:** universe expands per the 126-day rule (GLD first
  weight ~May 2005; BTC first weight May 2015). The sandbox
  docstring's "BTC Jul 2017" entry date was wrong and is corrected
  here.
- **D8 TURNOVER:** one-way turnover (Σ|Δw|/2) per calendar year,
  averaged; the paper's TO is the average annual sum of turnover.
- **D9 RUNNER PATH:** see §5 — daily rebalance, no cost, full-panel
  window, canonical stats. Monthly decisions identical in both paths.
  Plus the panel-calendar difference: the runner's shared panel is
  forward-filled and weekday-only, the standalone panel is raw (NaN
  on holidays/weekends), so the EWMA covariance inputs differ
  (holiday rows 0.0 vs NaN-skipped; BTC weekend returns in the
  standalone covariance only). eq reproduces exactly; the
  vol-controlled modes differ by 0.1–0.5pp CAGR. Labeled, not a bug,
  not tuning.
- **D10 NaN-COVARIANCE CASH INTERVALS:** Jan–Apr 2015 hold 100% cash
  (see §4 step 5). Runner path fills NaN cells before forward-fill.

## 8. Validation (ours vs paper, Table 25, 2005-01-01 → 2025-01-01)

Paper statistics are TOTAL return r, σ, MDD, TO, Sharpe (see D1 for
the units). Ours are the paper-validation path (drift, cost, excess
Sharpe on the paper's basis).

| Mode | Ours total CAGR | Ours excess CAGR | Ours σ | Ours SR (excess) | Ours MaxDD | Ours TO | Paper r/σ/MDD/SR/TO |
|---|---|---|---|---|---|---|---|
| `wallberg_eq` | 7.96% | 6.15% | 9.16% | 0.67 | −23.79% | 0.18 | 0.08/0.09/0.24/0.68/0.17 |
| `wallberg_maxdiv` | 10.17% | 8.33% | 7.87% | 1.06 | −22.15% | 0.51 | 0.10/0.09/0.28/0.90/0.42 |
| `wallberg_maxdiv_novol` | 11.49% | 9.63% | 9.29% | 1.04 | −28.84% | 0.45 | (sensitivity, not in paper) |
| `wallberg_spyvol` | 5.95% | 4.18% | 8.56% | 0.49 | −21.04% | 0.30 | 0.06/0.09/0.20/0.53/0.29 |

**KNOWN DISCREPANCIES (Oct 29 rule — paper number, our number, cause):**
- **K1** max-div Sharpe: paper 0.90 vs ours 1.06 (+0.16). Under the
  D1 reading the paper's own figures imply (0.10−0.018)/0.09 = 0.91 ≈
  0.90. Total return matches (10.17% vs 0.10) and our excess return
  matches the paper's implied excess (~8.2%), so the gap is a VOL
  gap — our σ 7.87% vs paper 0.09 (the 8% vol target binds harder
  under our EWMA estimate, D3, than under the paper's factor model).
- **K2** max-div turnover: paper 0.42 vs ours 0.51 (+0.09). EWMA
  covariance reweights monthly as the estimate rolls; the paper's EM
  factor model is smoother. NOT tuned (the rolling-sample alternative
  was far worse at 0.87).
- **K3** max-div MaxDD: paper 0.28 vs ours −22.15% (5.9pp shallower).
  Same cause family as K1 (lower realized vol) plus data vintage; the
  worst episode is the same regime (2021-11 → 2024-02). NOT tuned.
- **K4** eq turnover 0.17 vs 0.18 (+0.01, rounding-level); spyvol
  Sharpe 0.53 vs 0.49 (−0.04; total return 5.95% vs 0.06, σ 8.56%
  vs 0.09, MaxDD −21.04% vs 0.20 — all within 0.5pp/0.05).

**Runner trial** (FILE_FILTER, 2026-11-24, tip 2f68741c; canonical
stats, full panel 2005-02-01 → 2026-11-23; 4 planned, 4 OK, 0
omitted): eq 8.60%/0.92/−23.15%; maxdiv 9.61%/1.22/−21.52%; novol
10.77%/1.15/−28.10%; spyvol 6.10%/0.70/−20.88%. Same runner path
restricted to the paper window: eq 8.23%/0.90/−23.15%; maxdiv
9.88%/1.26/−21.52%; novol 11.05%/1.21/−28.10%; spyvol
5.99%/0.69/−20.88%. Deltas vs the paper-window figures above are by
construction (D9): daily rebalance, no cost, canonical Sharpe, and the
runner's panel calendar (forward-filled, weekday-only) feeding the
EWMA covariance — on the paper window all four modes sit within
0.5pp CAGR and 0.8pp MaxDD of the paper-validation figures. The trial
curves were reproduced EXACTLY (max ratio deviation 0.0) by rebuilding
locally on the runner's panel.

**Drawdown episodes (observed, paper-window run):**
- eq worst: 2008-03-04..2009-10-06, −23.8% (GFC); second
  2021-11-22..2023-11-30, −16.6% (2022 joint stock/bond fall);
  third 2020-02-25..2020-05-28, −15.2% (COVID).
- maxdiv worst: 2021-11-15..2024-02-29, −22.2%; second
  2020-03-09..2020-07-29, −16.9%; third 2008-04-14..2009-11-24,
  −15.0%.
- maxdiv_novol worst: 2021-11-15..2024-02-27, −28.8% (same episode,
  6.7pp deeper without the vol target).
- spyvol worst: 2007-10-19..2013-01-16, −21.0% (GFC, slow re-entry);
  second 2020-02-24..2021-06-30, −20.3% (COVID).

## 9. Panel contract (reviewer check)

- `prepare_panel` returns the panel untrimmed (see §2). The reviewer
  verifies: `_monthly_decisions` computes its EWMA covariance and
  126-day availability counts on FULL history (pre-2005 data is the
  warmup — trimming it would delay the first signal and change every
  early weight), and `run_daily_direct` restricts to SPY trading days
  itself. The compute-then-trim ordering is: indicators computed on
  the full panel; the track record is trimmed to the first decision
  (Feb 2005) inside `run_daily_direct`.
- `run()` is NOT overridden: `Algo.run()` delegates to
  `run_daily_direct`. The paper-window validation lives in
  `run_paper_validation` and is never called by the runner.
- No zero-filling: rows before the first decision are dropped (not
  held in cash) in the runner path; the paper-validation path holds
  cash only for its explicit first month.

## 10. Reviewer verdict

- [ ] A competent quant could implement from this spec alone (no code
  reading required).
- [ ] Every gap, ambiguity, or inconsistency with the code is listed
  above with severity.

## 11. `_ext_gcf` mode (low-drawdown extension, Nov 25, 2026)

`wallberg_eq_ext_gcf`: same equal-weight rule (SPY/AGG/gold, 1/3 each,
monthly); the gold leg is a CHAIN-LINKED series — GC=F (COMEX gold
futures) returns before GLD's first valid date (seam 2004-11-18), GLD
returns after it; post-seam levels equal GLD exactly. Built by
`_splice_gold_prices()` in `_monthly_decisions` (and in
`run_daily_direct` / `run_paper_validation` for their own frames). The
paper START floor (2005-01-01) is lifted for this mode only
(`start_floor = "2000-01-01"`); AGG (first valid 2003-09-29) then
binds — new start 2003-09-30, the audit's predicted start. Eq-branch
gate: when `_gold_spliced` and fewer than all tickers are available,
the month is skipped (lifting the floor otherwise holds 100% SPY
Jan 2000–Sep 2003, not the 1/3-each portfolio); originals are
floor-protected so the gate never fires for them. PANEL_UNIVERSE for
the `_ext_gcf` mode is `{"SPY","AGG","GOLD","BIL","GLD","GC=F"}` (the
runner restricts the handed panel to PANEL_UNIVERSE before
prepare_panel, so the splice legs must be declared there).

| Mode | New start | CAGR / Sharpe / MaxDD-d / MaxDD-m | Overlap vs original |
|---|---|---|---|
| `wallberg_eq_ext_gcf` | 2003-09-30 | 8.62% / 0.934 / -23.15% / -17.50% | digit-exact (dCAGR +0.00pp, max\|dret\| 3.3e-16, 0 diff days) — PASS |

Window end 2026-11-23. Figures standalone, runner-equivalent panel,
canonical `compute_stats`; runner-trial verified (coordinator-run FILE_FILTER trial, Nov 25, 2026: 45 ran, 0 omitted).
Paper-validation note: on the paper window the `_ext` reads 7.89% vs
the original's 7.96% (-0.07pp) — a validation-path-only first-month
cash-vs-invested edge effect; the runner path is digit-exact.
