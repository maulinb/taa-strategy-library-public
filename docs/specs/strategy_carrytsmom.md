# Implementation Spec — Carry + Time-Series Momentum (basis-filtered)

**File:** `strategy_carrytsmom.py` (class `CarryTsMom`)
**Source:** Molyboga et al., Journal of Alternative Investments (2020),
"Carry + time-series momentum conditioned on the basis sign."
**Replication status:** LABELED RECONSTRUCTION — exact signal definitions
(basis formula, momentum lookback, weighting) could not be verified from an
open source (no open copy of the paper found, web search 2026-10-13);
parameters below are the implementer's spec, with assumptions flagged in
the file's docstring (A1–A4).
**Spec scope:** the `CarryTsMom` class and its 2 registry modes
(`carrytsmom`, `tsmom_plain`).

## 1. Modes

| Mode | Style | Rule |
|---|---|---|
| `carrytsmom` | `basis_filtered` | Take the 12m time-series-momentum sign **only when** sign(mom) == sign(basis) (both non-zero); vetoed names are left flat |
| `tsmom_plain` | `unfiltered` | Take the 12m momentum sign for every name, no basis filter (the +0.17 Sharpe comparison baseline) |

Both modes share universe, signal math, and execution; they differ only in
the basis-agreement veto. Per-mode parameter table:

| Parameter | `carrytsmom` | `tsmom_plain` |
|---|---|---|
| `style` | `basis_filtered` | `unfiltered` |
| `tickers.cash` | `BIL` | `BIL` |
| `tickers.basket` | `DBC, GSG, USO, DBA, DBB` | `DBC, GSG, USO, DBA, DBB` |
| `gamma` (turnover cost) | 0.0002 (2 bps half-turnover) | 0.0002 |
| `min_history_months` | 14 (base-class attr; not load-bearing — the real gate is 257 daily closes, §8) | 14 |

## 2. Universe (exact tickers and roles)

**Basket (5 rolling-futures commodity ETFs):** `DBC, GSG, USO, DBA, DBB`
(GLD/SLV deliberately excluded — physical, near-zero roll).
**Cash leg:** `BIL` (1–3 month T-Bill ETF) — receives 100% only when no
position is taken.

If a basket ticker is missing from the price panel it is skipped for that
signal (`if t not in hist.columns: continue`); tickers with fewer than 257
valid closes are skipped per-signal. Missing data never raises — the name is
simply absent from that month's `mom`/`basis` Series.

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes from `data/taa_prices.csv`, read
  **directly by `run()`** — the runner-supplied panel `S` is ignored
  (SELF_LOADING, §8). `px = px.astype(float).sort_index().ffill()`
  (forward-fill only; leading NaNs stay NaN).
- **Signal calendar:** month-ends from
  `month_end(px[px.notna().any(axis=1)], "last").index` — the last trading
  day of each calendar month present in the panel.
- **Lookback constants:** `NEAR = 63` trading days (~3m, basis leg),
  `FAR = 252` trading days (~12m, momentum leg and trend leg of the basis).

## 4. Signal computation (per signal date T)

Let d = the last panel date ≤ T, `hist = px.loc[:d]`. If `len(hist) < 257`
(`FAR + 5`), the month is skipped (all-zero weights). Otherwise, per basket
ticker t with valid-close series `s = hist[t].dropna()`:

- Skip t unless `len(s) >= 257`.
- `r_near(t) = s.iloc[-1] / s.iloc[-1-63] − 1` (63-step return on valid closes)
- `r_far(t)  = s.iloc[-1] / s.iloc[-1-252] − 1` (252-step return on valid closes)
- `mom(t) = sign(r_far(t))` — the 12m time-series-momentum sign. **No
  1-month skip** (flagged assumption A3 in the file).
- `basis(t) = r_near(t) − r_far(t)/4` — the ETF-price basis proxy (same
  convention as `strategy_comcarry.py`; assumption A1: stands in for futures
  roll yield, which the repo has no curve data for).

Position selection:

- `carrytsmom`: `take = {t : mom(t) | mom(t) ≠ 0, basis(t) ≠ 0,
  sign(mom(t)) == sign(basis(t))}`. A name is vetoed (flat) unless momentum
  and basis agree in sign.
- `tsmom_plain`: `take = {t : mom(t) | mom(t) ≠ 0}`.

`np.sign` is used throughout, so an exactly-zero return yields 0 and is
excluded from `take` in both modes; an exactly-zero basis vetoes the name in
the filtered mode.

## 5. Portfolio construction (per signal date T)

- If `take` is non-empty: each taken name gets `w = sign(mom(t)) / len(take)`
  — a **signed** book (longs and shorts), gross exposure exactly 1.0
  (Σ|w| = 1), net exposure whatever the signs sum to. BIL gets 0.
- If `take` is empty (or no ticker qualified): `w_BIL = 1.0`.
- There is no volatility scaling and no short rebate: in the strategy's own
  execution engine, "cash earns zero" on the short side (assumption A4).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Momentum sign | `np.sign`; exactly 0.0 → excluded from `take` |
| Basis veto | `basis == 0.0` → vetoed (flat) in `carrytsmom` |
| Sign agreement | `np.sign(mom) == np.sign(basis)`; disagreement → flat |
| Weighting | Equal 1/N_active across taken names; no ranking, so no rank ties |

## 7. Gates/filters

The basis-agreement veto (§4) is the only filter. Diagnostics recorded per
run: `n_signals` (signal months evaluated) and `frac_vetoed`
(vetoed name-months ÷ (signal months × 5)).

## 8. Warmup, validity, and start of track record

- **Warmup rule:** 257 valid daily closes per ticker (`FAR + 5`). The first
  basket ticker to qualify is DBC (first valid close 2006-02-06 in the repo
  panel), so the first live signal is the **February-2007 month-end**; months
  before that emit all-zero weights. The 257-close count is per-ticker on its
  own valid closes (leading NaNs don't count).
- **Track-record start:** the strategy's own execution path
  (`sp.execute_next_open`) trims the leading pre-signal period; the
  published track record starts at the first traded signal (2007-02-01 in the
  Oct 17, 2026 library run).
- **Panel contract:** SELF_LOADING. `run()` reads `data/taa_prices.csv`
  itself and ignores the runner-supplied panel, so the runner's trim has no
  effect on signals — the full CSV history is always used (compute-first by
  construction). No `prepare_panel` override is needed and none exists.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly, on the §3 signal calendar.
- **Execution — two paths exist and they DISAGREE (flagged, §11/§12):**
  - The strategy's **own** `run()` path: `sp.execute_next_open(px, px, B_m,
    gamma=0.0002)` with opens := closes (the ETF panel has no opens) →
    **next-close execution**, 2 bps half-turnover cost on traded value.
    Results are stored in `res.equity_net` / `res.daily_turnover`.
  - The **library runner** path: the runner ignores `res.equity_net` and
    recomputes returns from `res.B` / `res.X` with its canonical
    `(B.shift(1) * (X − 1)).sum(axis=1)` — **t+1 execution, no turnover
    cost**. (`res.B` here is the ffilled monthly-weight frame, Convention-A
    signal-date weights.)
- Between signals, weights are held constant (ffill) on each trading day.

## 10. Worked example

Suppose at month-end T the five names' 63d/252d returns are:

| Ticker | r_near (63d) | r_far (252d) | mom = sign(r_far) | basis = r_near − r_far/4 | sign(basis) | Taken? |
|---|---|---|---|---|---|---|
| DBC | +6.0% | +20.0% | +1 | +1.0% | + | yes (+1) |
| GSG | +2.0% | −12.0% | −1 | +5.0% | + | **no** (signs disagree → vetoed) |
| USO | −8.0% | −30.0% | −1 | −0.5% | − | yes (−1) |
| DBA | +1.0% | +4.0% | +1 | 0.0% | 0 | **no** (basis == 0 → vetoed) |
| DBB | −1.0% | +8.0% | +1 | −3.0% | − | **no** (signs disagree → vetoed) |

`carrytsmom`: take = {DBC: +1, USO: −1} → w_DBC = +0.50, w_USO = −0.50,
BIL = 0. `tsmom_plain`: take = all five non-zero moms →
w = ±0.20 each (DBC +0.20, GSG −0.20, USO −0.20, DBA +0.20, DBB +0.20).

## 11. Reference results (for validation, not for fitting)

**Oct 17, 2026 full-library run** (`data/final_summary_report.csv`,
runner-canonical math: `(B.shift(1)·(X−1))`, t+1 execution, no turnover
cost; window 2007-02-01 → 2026-10-17):

| Mode | CAGR | Sharpe | MaxDD |
|---|---|---|---|
| `carrytsmom` | **+8.35%** | 0.49 | **−44.35%** |
| `tsmom_plain` | +3.46% | 0.22 | −59.30% |

The filtered-minus-plain Sharpe gap on this path is ≈ +0.27, directionally
consistent with the paper's +0.17 claim (different universe/construction —
a directional check, not a replication).

**Staleness flag (evidence-backed, verified 2026-10-18):** the file's own
docstring validation (standalone `__main__`, 2007-03-01 → 2026-10-13,
next-close execution, 2 bps costs) reports `carrytsmom` **−3.26% CAGR /
−0.05 Sharpe / −90.33% MaxDD** — the opposite sign to the runner's +8.35%.
A single-strategy smoke run on current repo data reproduced **both**
numbers from the same `run()` call: `res.equity_net` (the strategy's own
`execute_next_open` path) gives −3.83% / −0.07 / −91.29%, while recomputing
`(res.B.shift(1)·(res.X−1))` from the same result object gives +8.35% /
+0.45 / −44.35% — matching the CSV's CAGR and MaxDD exactly. **Cause:** the
runner ignores `res.equity_net` (which carries the 2 bps turnover cost and
next-close execution) and recomputes from `res.B`/`res.X` with t+1 execution
and no costs. The two paths differ in execution lag (t+1 vs next-close)
and cost (0 vs 2 bps on ~7× annual turnover). The CSV figures are the
canonical library-published numbers; the docstring's figures describe the
strategy's own `__main__` path. Do not quote one path's numbers as the
other's. (The file's DRAWDOWN ANATOMY episodes describe the
`execute_next_open` path.)

## 12. Known deviations from the paper

1. **Basis proxy:** the paper uses futures-curve roll yield; we use the
   ETF-price proxy `ret_63d − ret_252d/4` (no curve data in the repo).
   A 3-month spot spike can fake a positive basis (assumption A1).
2. **Universe:** five rolling-futures commodity ETFs stand in for the
   paper's commodity-futures universe; GLD/SLV excluded (assumption A2).
3. **Momentum lookback:** 12m with no 1-month skip; the paper's exact
   lookback is unverified (assumption A3).
4. **Short rebate:** short commodity-ETF positions earn no rebate
   (engine behavior, assumption A4).
5. **Execution/cost divergence:** the runner-published numbers use t+1
   execution with no turnover cost, while the strategy's own path uses
   next-close execution with 2 bps half-turnover cost (§11) — a
   material, verified inconsistency to resolve before quoting either set
   as "the" result.

## 13. Pseudocode

```
INPUT: daily adjusted-close panel P (data/taa_prices.csv), columns DBC,GSG,USO,DBA,DBB,BIL; ffill
M = last trading day of each calendar month in P          # full CSV — runner panel is ignored
for each signal date T in M (chronological):
    d = last panel date ≤ T; hist = P.loc[:d]
    if len(hist) < 257:  emit zero weights; continue
    take = {}
    for t in basket:
        s = hist[t].dropna()
        if len(s) < 257:  continue
        r_near = s[-1]/s[-64] - 1        # 63-step return on valid closes
        r_far  = s[-1]/s[-253] - 1       # 252-step return on valid closes
        mom, basis = sign(r_far), r_near - r_far/4
        if mode == carrytsmom:
            if mom != 0 and basis != 0 and sign(mom) == sign(basis): take[t] = mom
        else:  # tsmom_plain
            if mom != 0: take[t] = mom
    if take:  w[t] = take[t]/len(take) for t in take        # signed, gross 1.0
    else:     w[BIL] = 1.0
    emit w
# --- execution diverges by caller (§9) ---
# own run():      eq,to = execute_next_open(P, P, B_m, gamma=0.0002)  # next-close, 2bps; -> res.equity_net
# library runner: rets = (B_d.shift(1) * (X_d - 1)).sum(axis=1)        # t+1, no costs; res.equity_net ignored
```
