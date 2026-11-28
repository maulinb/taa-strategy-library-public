# Implementation Spec — Classical Asset Allocation (CAA)

**File:** `strategy_caa.py` (class `ClassicalAssetAllocation`)
**Source:** Keller, Butler & Kipnis (2015), "Momentum and Markowitz: A Golden
Combination" (SSRN 2606884).
**Replication status:** verified replication.
**Spec scope:** the `ClassicalAssetAllocation` class, `CAA_MODE_REGISTRY`
(6 modes + 6 extended-window `_ext` modes, Nov 24 2026), and the
`_ALIASES` short names. `MODE_REGISTRY` aliases
`CAA_MODE_REGISTRY` (Oct 17, 2026 migration to the standard Algo-subclass
pattern; logic unchanged).

## 1. Modes

All modes share `risky_cap = 0.25`, `uncapped = ["IEF", "BIL"]`,
`cov_freq = "daily"`, `annualize_returns = False`. They differ only in the
risky universe and the volatility target.

| Mode | Risky universe | Target vol |
|---|---|---|
| `n8_core_tv10` | SPY, EFA, EEM, XLK, EWJ, HYG | 10% |
| `n8_core_tv5` | SPY, EFA, EEM, XLK, EWJ, HYG | 5% |
| `n16_broad_tv10` | XLP, XLY, XLI, XLE, XLK, IYZ, XRT, XLV, XLU, XLF, TLT, MUB, LQD, HYG | 10% |
| `n16_broad_tv5` | (same 14) | 5% |
| `n39_extended_tv10` | SPY, IWM, EFA, EEM, EWJ, XLP, XLY, XLI, XLE, XLK, IYZ, XRT, XLV, XLU, XLF, VEU, VEA, VWO, TLT, TIP, MUB, LQD, HYG, BWX, VPU, IYT, DIA, IWB, VTI, GSG, GLD, VNQ, REM, WOOD | 10% |
| `n39_extended_tv5` | (same 34) | 5% |
| `n8_core_tv10_ext` | SPY, EFA, EEM, XLK, EWJ, HYG | 10% |
| `n8_core_tv5_ext` | (same 6) | 5% |
| `n16_broad_tv10_ext` | (same 14) | 10% |
| `n16_broad_tv5_ext` | (same 14) | 5% |
| `n39_extended_tv10_ext` | (same 34 with WOOD → XLB) | 10% |
| `n39_extended_tv5_ext` | (same 34 with WOOD → XLB) | 5% |

The `_ext` modes (Nov 24, 2026) are identical to their named originals
except for the panel scoping in §8 — same risky universe (n39 `_ext`
with the labeled WOOD → XLB proxy), same caps, same target vol. First
rebalances: n8 `_ext` 2008-05-30, n16 `_ext` 2008-09-30, n39 `_ext`
2008-10-31.

The N39 list is the paper's N=39 minus the three assets with no ETF
(Japan 10y gov't bond, FX 1x, FX 2x) = 34 risky + IEF/BIL (36 with the
uncapped pair). Short aliases
(not iterated by the runner, no duplicate runs): `n8`/`n8_core` →
`n8_core_tv10`, `n16`/`n16_broad` → `n16_broad_tv10`, `n39`/`n39_extended`
→ `n39_extended_tv10`. `from_registry` resolves aliases, then builds via
`from_config`.

## 2. Universe (exact tickers and roles)

- **Risky** (per-mode list above): each capped at 25% (`risky_cap`).
- **Uncapped** (`uncapped = ["IEF", "BIL"]`): T-notes and T-bills, weight
  cap 1.0 each — the optimizer's ballast.
- `required_tickers()` = risky + uncapped. A ticker present in both lists
  is deduplicated into risky. Missing price columns produce a printed
  warning (not an error); zero matching columns raises `ValueError`.

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes for the mode's tickers. Preprocessed:
  dedupe index (keep first), `replace(0, NaN)`, forward-fill. **No
  back-fill** (would pull future prices into the past).
- **Month-end prices** (`mpx`): last trading-day close of each calendar
  month. An unfinished trailing calendar month is dropped from the
  rebalance calendar.
- **Return forecast:** average of the raw 1-, 3-, 6- and 12-month total
  returns measured on month-end prices (`MOM_LOOKBACKS = (1, 3, 6, 12)`),
  matching the paper's published R code. `annualize_returns=True` would
  reweight toward short lookbacks and is NOT the paper's version (default
  False).
- **Covariance:** trailing 252 trading days of daily returns, annualized
  ×252 (`COV_LOOKBACK = 252`, `cov_freq="daily"` default). The paper's
  default was 12 monthly returns; the paper reports daily gave no
  significant advantage and avoids singular matrices when N > 12.
  `nan_to_num` + `1e-10 × I` regularization on the diagonal.

## 4. Signal computation (per rebalance date d = month-end)

For `k` from 12 to `len(rebal)−1` (needs 13 month-end prices), `d = rebal[k]`:

1. **Eligibility:** `elig` = assets whose 13 month-end prices
   (`m_win = mpx.iloc[k−12:k+1]`) are all non-NaN; with daily covariance
   additionally require all 252 daily closes (`prices.iloc[pos−252:pos+1]`,
   `pos` = daily index position of `d`) non-NaN. If `pos < 252`, skip.
   If no eligible assets or `sum(caps) < 1 − 1e-9`, skip (cannot be fully
   invested yet).
2. **Forecast:** `mu_i = mean over L ∈ {1,3,6,12} of (P_T / P_{T−L} − 1)`.
3. **Covariance:** as §3 on the eligible set.
4. **Optimize** (`scipy.optimize.minimize`, SLSQP):
   maximize `mu·w` s.t. `Σw = 1`, `0 ≤ w_i ≤ cap_i`, `√(wᵀΣw) ≤ target_vol`.
   Start `x0 = caps / caps.sum()`.
   - Step 1: minimum-variance portfolio `w_mv`. If `vol(w_mv) ≥ target_vol`
     → use `w_mv` (status `"min_variance"`): the target is unreachable, so
     hold the least-risk feasible portfolio (same as the paper's CLA code).
   - Step 2: maximize return with the vol cap. Accept iff the solver
     reports success AND `vol(w) ≤ tv × 1.001` AND `mu·w ≥ mu·w_mv − 1e-9`;
     otherwise fall back to `w_mv` (status `"fallback_min_variance"`).
     Status is `"vol_bound"` if the vol cap binds (`vol > tv × 0.995`),
     else `"max_return"`.
5. Diagnostics per rebalance (date, n_assets, expected return/vol, risky
   weight, status) are stored in `diagnostics`.

## 5. Portfolio construction (per rebalance date d)

- `B.loc[d] = w` over eligible assets; **explicit zeros are written**
  (they close old positions). Ineligible assets get 0.
- Long-only, fully invested (`Σw = 1` by construction), no leverage;
  risky assets ≤ 25% each; IEF/BIL uncapped.
- Daily frame: `B.ffill().fillna(0.0)`.
- Leading warmup trim: all rows before the first date with
  `|B|.sum(axis=1) > 1e-12` are dropped from B, X, and equity — no flat
  pre-history line.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Optimizer start | `x0 = caps / caps.sum()` (deterministic) |
| Unreachable vol target | Minimum-variance portfolio (never levered to reach vol) |
| Failed/infeasible solve | Silent fallback to min-variance (`"fallback_min_variance"` status) |
| Singular covariance | `1e-10` diagonal ridge; NaNs zeroed |
| Missing assets | Excluded from `elig`; warning printed, run continues |

## 7. Gates/filters

None as a separate gate. Downside protection emerges from the optimizer:
when risky forecasts are poor, the mean-variance solution loads the
uncapped IEF/BIL ballast (up to 100%).

## 8. Warmup, validity, and start of track record

- **Warmup:** 13 month-end closes (12-month momentum) AND 252 trading days
  (daily covariance), per asset; eligibility is per-asset, so the
  strategy goes live as soon as the eligible set can support full
  investment.
- **Track record:** starts at the first rebalance with non-zero weights;
  daily weights are forward-filled from there. Weights set at close t earn
  day t+1's return (the runner's `B.shift(1)`).
- **Panel contract:** DEFAULT trim (runner's `dropna(how="any")` pre-trim)
  **plus mode-scoped panel — implemented Nov 24, 2026 for the `_ext`
  modes.** The runner handed CAA the panel of all 36 declared tickers, so
  the pre-trim bound on the latest-incepting declared ticker (WOOD,
  2008-06-25) rather than the mode's own universe — this cost the n8/n16
  modes ~a year of track record (first signal 2009-06-30 vs 2008-06-30 on
  a BIL-trimmed panel). `from_registry` now sets `PANEL_UNIVERSE =
  set(required_tickers())` for every `_ext` mode, so the runner narrows
  the panel to the mode's own tickers. The originals keep the module
  panel (unchanged). The strategy already handles partial eligibility
  itself, so no signal logic changed; post-2009 weights are bit-identical
  for n8/n16 `_ext` (verified: max |Δw| = 0.00 on 4,540 overlap days).
  The n39 `_ext` modes additionally swap WOOD → XLB (labeled proxy);
  their weights differ from the originals by up to 25pp on overlap
  because the swap propagates through the optimizer.
- **MUB proxy for n16 — TESTED AND HELD (Nov 24, 2026, per the
  pre-GFC amendment):** replacing MUB (first valid 2007-09-10) would
  move n16 `_ext` from Sep 2008 to May 2008 (BIL-bound). Tested on the
  runner path (tv10): MUB → AGG (the only structurally clean swap)
  8.35%/0.81/−16.38% on 2008-05-30, overlap cost −0.23pp/yr vs the
  original; MUB → LQD silently drops the asset (LQD already
  in-universe, N = 16 → 15); MUB → IEF restructures the ballast
  (uncapped IEF lost) and is not faithful (+0.26pp on overlap). Held:
  4 months for a definitional change to the paper's N=16 universe, still
  outside the Dec-2007 cutoff. n8's honest limit is May 2008
  (BIL-bound; a BIL → VFISX proxy would change the cash leg's meaning
  and was not taken).

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly, on the last trading day of the month.
  The full portfolio is re-optimized every month, whether or not the
  solution changed.
- **Signal → execution:** weights set at close t earn the return of day
  t+1 (the runner applies `B.shift(1)` downstream). No lookahead.
- **Between signals:** weights held constant (forward-filled daily); no
  intra-month trading. No transaction costs modeled.

## 10. Worked example (illustrative)

At month-end T, mode `n8_core_tv10`, all 8 tickers eligible. Forecast
`mu` (avg 1/3/6/12m): SPY +9%, EFA +6%, EEM +11%, XLK +14%, EWJ +2%,
HYG +4%, IEF +1%, BIL +0.4%. The 252-day covariance is estimated and the
SLSQP optimizer maximizes `mu·w` with each risky ≤ 25%, `Σw = 1`,
portfolio vol ≤ 10%. Suppose the solution loads XLK 25%, EEM 25%,
SPY 25% (caps bind on the three best forecasts), EFA 15%, HYG 10%
(vol cap binds), IEF/BIL 0% — expected vol exactly 10% (status
`"vol_bound"`). These weights are recorded at T, earn from T+1, and are
held until the next month-end.

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`, matched by
File column `strategy_caa.py`):

| Mode | Start | End | CAGR | Sharpe | MaxDD |
|---|---|---|---|---|---|
| `n8_core_tv10` | 2009-06-30 | 2026-10-16 | 7.16% | 0.79 | −13.68% |
| `n8_core_tv5` | 2009-06-30 | 2026-10-16 | 5.71% | 1.06 | −7.97% |
| `n16_broad_tv10` | 2009-06-30 | 2026-10-16 | 9.35% | 0.91 | −16.38% |
| `n16_broad_tv5` | 2009-06-30 | 2026-10-16 | 6.39% | 1.11 | −10.51% |
| `n39_extended_tv10` | 2009-06-30 | 2026-10-16 | 8.56% | 0.79 | −18.23% |
| `n39_extended_tv5` | 2009-06-30 | 2026-10-16 | 6.46% | 1.08 | −11.46% |

Note: the 2009-06-30 start reflects the runner's trim binding on WOOD
(declared-ticker panel, incepted 2008-06-25) plus the 13-month warmup —
see §8. The docstring's older standalone figure (n8_core_tv5 5.54% from
2008-06-02) predates the current runner path.

**Nov 24, 2026 — extended windows** (runner-path proofs on the
2026-11-23 panel; originals on the same panel for comparison):

| Mode | Start | End | CAGR | Sharpe | MaxDD |
|---|---|---|---|---|---|
| `n8_core_tv10_ext` | 2008-05-30 | 2026-11-23 | 6.77% | 0.73 | −13.68% |
| `n8_core_tv5_ext` | 2008-05-30 | 2026-11-23 | 5.43% | 1.00 | −7.97% |
| `n16_broad_tv10_ext` | 2008-09-30 | 2026-11-23 | 8.88% | 0.86 | −16.38% |
| `n16_broad_tv5_ext` | 2008-09-30 | 2026-11-23 | 5.93% | 1.03 | −10.51% |
| `n39_extended_tv10_ext` | 2008-10-31 | 2026-11-23 | 7.89% | 0.72 | −18.23% |
| `n39_extended_tv5_ext` | 2008-10-31 | 2026-11-23 | 6.04% | 1.00 | −11.44% |

Originals on the same panel: n8 tv10 6.85%/0.75/−13.68%, n8 tv5
5.56%/1.03/−7.97%, n16 tv10 8.93%/0.87/−16.38%, n16 tv5 6.17%/1.07/
−10.51%, n39 tv10 8.01%/0.74/−18.23% (real runner), n39 tv5 6.20%/1.03/
−11.44% (all 2009-06-30 → 2026-11-23; MaxDDs match attempt-37 exactly,
CAGRs +0.03–0.14pp from the Nov 20 → Nov 23 rebound). n8/n16 `_ext`
weights are bit-identical to the originals on the overlap; n39 `_ext`
weights differ by up to 25pp (XLB-for-WOOD proxy, labeled).

Caveat (Nov 24, 2026): the 36-asset n39 tv10 optimizer is
BLAS-thread-sensitive — equivalent runs land on near-tied SLSQP
solutions 0.06–0.23pp apart (proof harness default-thread: `_ext`
7.66%, original 7.95%; real runner: `_ext` 7.89%, original 8.01%).
Figures in the table above are the real runner's. MaxDD −18.23% is
identical on every branch; the other five `_ext` modes reproduce
exactly between harness and runner.

## 12. Known deviations from the paper

1. **ETFs instead of century-long index histories** — no history splicing;
   windows start at ETF inception.
2. **Covariance default is daily (252d)**; the paper's default was 12
   monthly returns (reported as no significant difference).
3. **N39 = 36 ETF-mappable assets** (3 paper assets have no ETF).
4. **FF industry → SPDR sector ETF mapping** is approximate (e.g. XLY for
   Durables, XLF as the "Other" catch-all).
5. **Execution:** weights earn from t+1 (library no-lookahead convention).
6. No transaction costs.

## 13. Pseudocode

```
INPUT: daily close panel P; risky[], uncapped[]=[IEF,BIL]; cap=0.25; tv
P = P[wanted ∩ columns]; dedupe; replace(0→NaN); ffill      # no bfill
rebal = last trading day of each month in P (drop trailing partial month)
mpx = P.loc[rebal]
B = NaN frame(index=P.index, columns=P.columns)
for k in 12 .. len(rebal)-1:
    d = rebal[k]; pos = daily position of d
    m_win = mpx.iloc[k-12 : k+1]                            # 13 month-ends
    elig = [c : m_win[c] all valid]
    if daily:
        if pos < 252: continue
        elig = [c in elig : P[c].iloc[pos-252 : pos+1] all valid]
    caps = [0.25 if c in risky else 1.0 for c in elig]
    if not elig or sum(caps) < 1-1e-9: continue
    mu_i = mean over L in {1,3,6,12} of (mpx[c].iloc[k]/mpx[c].iloc[k-L] − 1)
    cov = Cov(daily rets[elig] over 252d) * 252  (+1e-10·I)
    w = argmax mu·w  s.t. Σw=1, 0≤w≤caps, √(w'Σw) ≤ tv      # SLSQP
    if min-var vol ≥ tv: w = min-var portfolio
    B.loc[d, elig] = w                                       # explicit zeros
B = B.ffill().fillna(0)
trim all rows before first |B|.sum(axis=1) > 1e-12
portfolio daily return: r(d) = Σ_i B[i](d-1) × (X[i](d) − 1)  # runner shift(1)
```
