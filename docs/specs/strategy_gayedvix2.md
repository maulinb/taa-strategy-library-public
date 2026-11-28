# Implementation Spec — Gayed VIX Sector Rotation (2026 Revised Paper)

**File:** `strategy_gayedvix2.py` (class `GayedVix2`)
**Source:** Michael A. Gayed, CFA, "Actively Using Passive Sectors to Generate
Alpha Using the VIX: An Explicit Walk-Forward Reconstruction and Extended
Sector Evidence" (Research revision P5, September 2026; SSRN 3718824).
Empirical cutoff: August 31, 2026. Original work: 2020 NAAIM Founders Award
winner (Gayed, Dierking & Bowler).
**Paper PDF:** `docs/literature/gayed_vix_sectors_2026_revised.pdf`
**Replication status:** RULE REPLICATION of the paper's explicitly specified
versions (72-month rolling, 60-month rolling, published fixed 33/12,
dollar-neutral). The paper's unpublished original optimizer cannot be
reconstructed; only the explicitly specified versions are built.
**Spec scope:** the `GayedVix2` implementation and its 4 registry modes.
**Panel contract:** the strategy returns the runner's price panel UNTRIMMED
(`prepare_panel` override). It needs full history — VIX from 1990 and the
sector ETFs from 1998-12-22 — for the 1999-01-01 training start; the runner's
default pre-trim to the common valid period (BIL starts 2007-05-30) would
destroy the warmup. The strategy windows its own test period internally
(first position 2005-01-04) and handles BIL's late start via fillna(0).

## 1. Modes

| Mode | Threshold rule | Construction |
|---|---|---|
| `gayedvix2_rolling72` | **(low, high) refit monthly** on the 72 completed calendar months before each test month; 3-start Nelder-Mead (headline spec) | long-only rotation |
| `gayedvix2_rolling60` | same optimizer on the **60** completed months (sensitivity) | long-only rotation |
| `gayedvix2_fixed3312` | **published fixed thresholds: low = 12.0, high = 33.0** (recovered from original Table 4) | long-only rotation |
| `gayedvix2_dollarneutral` | rolling-72 thresholds (shared fit) | $1 long favored / $1 short unfavored + $1 cash collateral |

All modes share the universe, signal, hysteresis, and execution timing; they
differ only in threshold source and in long-only vs dollar-neutral
construction.

## 2. Universe (exact tickers and roles)

Per-algorithm ticker roles (each `MODE_REGISTRY` entry carries its own
`"tickers"` dict; the Algo reads roles from config, never literals):

| Role | Ticker(s) | Purpose |
|---|---|---|
| `cyclical` | `XLB, XLE, XLF, XLI, XLK, XLY` | cyclical basket (6 ETFs, equal-weighted when selected) |
| `defensive` | `XLU, XLP, XLV` | defensive basket (3 ETFs, equal-weighted when selected) |
| `vix` | `^VIX` | signal only (never held) |
| `cash` | `BIL` | dollar-neutral mode only: cash-collateral leg |

B/X columns in the result: the 9 sector ETFs for the long-only modes;
9 ETFs + `BIL` for `gayedvix2_dollarneutral`. `DATA_SOURCES` declares
`yahoo: [BIL, XLB, XLE, XLF, XLI, XLK, XLP, XLU, XLV, XLY, ^VIX]`,
`csv: [taa_prices.csv]`. Prices come from `data/taa_prices.csv`
(`_load_panel`; falls back to self-load when the runner passes no panel).

## 3. Data inputs and point-in-time timing

- **VIX14(t)** = mean of the last 14 observed `^VIX` daily closes through
  day t (`rolling(14, min_periods=14).mean()` on the ffill'd VIX series).
  The paper: "mean of the last fourteen observed VIX closes".
- **Basket returns:** `cyc_ret(t)` = equal-weighted mean of the 6 cyclical
  ETFs' daily simple returns; `def_ret(t)` = same for the 3 defensives.
  Returns from ffill'd closes, `pct_change(fill_method=None)`.
- **Cash proxy:** BIL daily simple returns where available (BIL starts
  2007-05-30; earlier = 0.0). Paper uses French daily RF spliced to BIL;
  immaterial at ~19% strategy vol.
- **Point-in-time:** every input uses closes through day t only. The
  archived closes proxy the pre-close signal (paper's stated assumption).

## 4. Signal computation

Hysteresis state `S(t) ∈ {0, 1}` (1 = cyclical, 0 = defensive):

```
if VIX14(t) >= high: S(t) = 1
elif VIX14(t) <= low: S(t) = 0
else:                 S(t) = S(t-1)      # hysteresis: hold prior state
```

- **First state is defensive** (`init=0.0`; leading NaNs fill to 0).
- State is carried across monthly recalibrations (the refit changes the
  thresholds, never the state directly).
- **Rolling fits** (`monthly_thresholds`): at each test-month start
  (months from 2005-01 through the panel end), fit `(low, high)` on the
  prior `window_months` completed calendar months
  (`train_start = (month_start - window_months).replace(day=1)`,
  `train_end = month_start - 1 day`; months with < 500 training sessions
  are skipped). Optimizer: `scipy.optimize.minimize`, Nelder-Mead,
  `maxiter=100`, `xatol=1e-4`, `fatol=1e-6`, from 3 starts
  `(12,25)/(18,28)/(20,35)`; keep the best of the 3 local solutions.
  Constraints enforced inside the objective (return 1e9 on violation):
  `low ∈ [8,35]`, `high ∈ [12,60]`, `high − low ≥ 2`.
  Objective = **negative annualized Sharpe** of the training-path returns
  (mean/std × √252, before costs, no cash subtraction), where the
  training path applies the candidate `(low, high)` hysteresis with a
  one-row shift and picks the cyclical/defensive basket return per day.
  Training paths with < 50 observations or zero std are rejected.
- **Fixed mode:** `(low, high) = (12.0, 33.0)` for the whole sample.

## 5. Portfolio construction

Weights are the **close-t decision** (Convention A: `B[t]` decided at close
t is held during (t, t+1]; the runner/algo framework applies the one-row
shift via `B.shift(1)`).

- **Long-only modes:** if `S(t) = 1`, `w = 1/6` on each cyclical ETF;
  else `w = 1/3` on each defensive ETF. Rows before 2005-01-04 are 0.0
  (no positions before the test start).
- **Dollar-neutral mode:** `+$1` on the favored basket (1/6 or 1/3 per ETF),
  `−$1` on the unfavored basket, `+$1` on BIL (cash collateral).
  Weight sums: long-only rows sum to 1.0; dollar-neutral rows sum to
  1.0 (+1 −1 +1).
- **Costs:** 5 bps per one-way unit of traded notional, measured on
  holdings after return-induced drift (includes daily rebalance drift, not
  just regime flips); initial entry charged. Implemented as
  `AlgoResult.fee = 0.0005` (per-unit turnover fee on `|target − drifted
  holdings|`), which matches the paper's accounting to within drift-noise.
  Fee twins (2026-11-20): the 5bp cost is charged on the `<mode>_net`
  twins only; the plain modes declare `res.fee = 0` and are GROSS of
  cost. The shared runner nets `res.fee`, so the plain mode's runner
  numbers are gross and the `_net` twin's are net of cost, matching
  `run_validation()` / `res.equity`.
- **Dollar-neutral borrow:** 1%/yr on the $1 short notional, implemented as
  a fixed daily drag netted into the cash leg's relatives
  (`X[BIL] = 1 + BIL_ret − 0.01/252`), so the runner path reproduces the
  financing cost. Documented here and in code; gross BIL relatives are not
  recoverable from the runner path, hence the adjustment lives in X.

## 6. Tie-breaking and comparison-edge summary

- Threshold ties: `>= high` takes precedence over `<= low` (a VIX14 exactly
  equal to both, impossible since high − low ≥ 2, would select cyclical).
- Nelder-Mead ties between the 3 starts: strictly best (`<`) wins; first
  start wins exact ties.
- No other tie-breaking: all comparisons are on exact float values.

## 7. Warmup, validity, and start of track record

- VIX14 needs 14 sessions; the rolling fits need 72 (or 60) completed
  months from 1999-01-01. First fitted month: 2005-01.
- First position: 2005-01-04 (all earlier B rows are 0.0).
- Day 0 of the test window is flat in the library path (Convention A: no
  prior position) and flat-minus-entry-cost in `run_validation()`;
  neither assigns day 0's market return (no zero-row lookahead).

## 8. Rebalance schedule and execution timing

- **Signal:** daily (VIX14 vs thresholds, hysteresis).
- **Thresholds:** refit monthly for the rolling modes (walk-forward; each
  test month uses only preceding calendar months).
- **Positions:** rebalanced daily to the target basket (equal-weighted
  within the selected group); turnover between flips is only the daily
  rebalance drift.
- **Execution (paper's explicit spec):** same-day-close — a position
  selected for Friday's close first earns the Friday-close-to-Monday-close
  return (one-row exposure shift). The archived close-t signal proxies the
  pre-close signal. (Corrected 2026-10-18 during promotion: the sandbox
  build's loop had applied a two-session lag; fixed to the paper's
  one-row shift — see strategy file docstring §1.)

## 9. Per-mode parameter table

| Parameter | rolling72 | rolling60 | fixed3312 | dollarneutral |
|---|---|---|---|---|
| Threshold source | monthly refit, 72 completed months | monthly refit, 60 completed months | fixed (12.0, 33.0) | monthly refit, 72 completed months (shared with rolling72) |
| NM starts | (12,25)/(18,28)/(20,35) | same | n/a | same as rolling72 |
| NM maxiter / xatol / fatol | 100 / 1e-4 / 1e-6 | same | n/a | same |
| low bounds / high bounds / min gap | [8,35] / [12,60] / 2.0 | same | n/a | same |
| Training objective | −annualized Sharpe (no costs) | same | n/a | same |
| Construction | long-only rotation | long-only rotation | long-only rotation | $1/−$1 + $1 BIL collateral |
| Borrow charge | n/a | n/a | n/a | 1%/yr on short notional |
| One-way cost | 5 bps | 5 bps | 5 bps | 5 bps |

## 10. Worked example

2020-03-16 (COVID crash): VIX14 is far above that month's fitted `high`
(≈ 25–35 depending on the fit) → `S = 1` → wait, high VIX selects
**cyclical** (the inversion: panic is priced, rotate into cyclicals for
the rebound). In fact during the March 2020 spike the rule had already
been defensive (low VIX14 through January–February selected defensives),
then flipped to cyclicals as VIX14 crossed above `high`, catching the
late-March/April snapback. Contrast 2008-09-19 (short-ban rally): the
rule was cyclical into the GFC decline (VIX persistently high) and rode
cyclicals down — the −59.79% paper drawdown.

## 11. Reference results (for validation, not for fitting)

Paper window 2005-01-04 → 2026-08-31, 5,448 sessions, 5 bps one-way costs
(measured 2026-10-18 via `run_validation()`; corrected one-row shift).
These are the NET figures — the `<mode>_net` variant; the plain modes
are gross of cost (see §5):

| Mode | Measured (CAGR / Sharpe / MaxDD) | Paper |
|---|---|---|
| `gayedvix2_rolling72` | 11.27% / 0.59 / −52.35% | 10.36% / 0.51 / −59.79% |
| `gayedvix2_rolling60` | 10.98% / 0.57 / −55.44% | 11.86% / 0.58 / −54.82% |
| `gayedvix2_fixed3312` | 12.72% / 0.64 / −54.22% | 12.71% / 0.61 / −54.22% |
| `gayedvix2_dollarneutral` | 1.32% / 0.08 / −34.59% | 0.30% / −0.04 / −39.31% |
| equal-sector benchmark | 10.70% / 0.58 / −52.62% | 10.65% / 0.55 / −52.62% |

Verdict: VALIDATED. Benchmark MaxDD exact, CAGR within 5bp; fixed 33/12
near-exact (CAGR within 1bp, MaxDD exact). Rolling versions close; residual
gaps are consistent with the paper's disclosure that the unpublished
optimizer cannot be uniquely reconstructed. Sharpe uses BIL as the cash
proxy (paper: French daily RF spliced to BIL).

## 12. Known deviations and assumptions

1. Sharpe's cash leg is BIL daily returns (paper: French RF → BIL).
2. Only the explicitly specified optimizer versions are built; the
   paper's unpublished original optimizer is unreconstructable.
3. Library path runs the full available window (test start 2005-01-04, end
   = latest data), not the paper's 2026-08-31 cutoff.
4. Fee twins (2026-11-20): the plain modes are GROSS of the 5bp cost;
   the `<mode>_net` twins charge it (shared-runner summary stats net
   `res.fee`); net-of-cost figures come from `run_validation()`/`res.equity`.
5. Dollar-neutral borrow is netted into the cash leg's X relatives.
6. Archived closes proxy the pre-close signal (paper's stated assumption);
   intraday signal stability is not verified.

## 13. Pseudocode

```
load daily closes: ^VIX, 9 sector ETFs, BIL   # trading days only
VIX14(t) = mean(^VIX closes t-13..t)
cyc_ret(t) = mean(6 cyclical ETF daily returns)
def_ret(t) = mean(3 defensive ETF daily returns)

for each mode:
    if rolling: for each test month M (2005-01 ..):
                    (low, high) = argmax_3start-NelderMead(
                        Sharpe(train_path(low, high)) )
                        on the 72 (or 60) completed months before M
                else: (low, high) = (12.0, 33.0)
    S(t) = hysteresis(VIX14(t); low, high), S first = 0
    long-only:  B[t] = 1/6 each cyclical  if S(t)==1
                       1/3 each defensive  otherwise      # t >= 2005-01-04
    dollar-neutral: B[t] = +favored basket / -unfavored basket / +1 BIL
    X = daily price relatives (BIL leg net of 1%/yr borrow in DN mode)
    res = AlgoResult(X, B); res.fee = 0.0005 on _net modes, 0 on plain modes
    # runner/algo earns B[t] over (t, t+1]  (one-row shift)
```
