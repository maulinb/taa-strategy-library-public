# Algorithm Strat: Liu (2026) FX momentum with skewness/kurtosis double sorts

- **Root file:** `strategy_liumaxfxmom.py` (promoted Nov 11, 2026, branch
  `promote/nov11-five`; sandbox source
  `research/sandbox/sandbox_strategy_liumaxfxmom.py`)
- **Source:** Yi Liu, "How to Maximize Momentum Returns in Foreign Exchange Markets?",
  *Journal of International Money and Finance* 164(C), 2026, art. 103566.
  DOI: 10.1016/j.jimonfin.2026.103566. **Validated against SSRN 5321067**
  (26 Jun 2025 preprint, 45 pp.; verified complete PDF saved at
  `docs/literature/liu_maximize_fx_momentum_2026/ssrn-5321067.pdf`).
  The published JIMF abstract and the SSRN abstract/text CONTRADICT each other
  on recessions (see "Recession claim" below) — this spec follows the SSRN text.
- **Status:** Root, LABELED RECONSTRUCTION, verdict PARTIAL (2026-10-24,
  re-verified 2026-11-11 from the sandbox and from the root file's
  AlgoResult B/X series — paper-style numbers identical, overlapping-book
  numbers recomputed on the price-relative series, see §7). The `mom_vol`
  control is kept in the registry as the paper's control even though it
  fails to fail cleanly on this subset (it nearly ties skew); it is labeled
  as failing, not dropped.

## 1. Universe and data (paper)

- 42 countries vs USD, Jan 2000–Dec 2024, Bloomberg spot + 1-month forward +
  interest rates, end-of-month figures. The 42: Australia, Austria, Belgium,
  Bulgaria, Canada, Croatia, Cyprus, Czech Republic, Denmark, Euro area,
  Finland, France, Germany, Greece, Hong Kong, Hungary, Ireland, Israel, Italy,
  Iceland, Japan, Kuwait, Malaysia, Mexico, Netherlands, New Zealand, Norway,
  Philippines, Poland, Portugal, Russia, Saudi Arabia, Singapore, Slovakia,
  Slovenia, South Africa, South Korea, Spain, Sweden, Switzerland, Thailand,
  United Kingdom.
- Currency excess return (paper Eqs. 2–3): `rx = f_{t-1} - s_t`
  (forward discount minus realised spot move; ≈ interest differential minus
  spot depreciation). All returns are log-approximation excess returns vs USD.
- Costs: NONE stated anywhere in the paper. All paper numbers are gross.

## 2. Construction (paper, implementable as specified)

1. **Formation.** At each month-end `t`, compute each currency's average
   (equivalently cumulative — ranking-identical) excess return over the past
   `p = 6` months. `p = 1` and `p = 12` give no significant returns;
   `p = 3` resembles `p = 6` with lower profitability (Internet App. A1–A3).
   `p = 6` is the primary specification.
2. **Tertile sort.** Sort on the formation return; T1 = bottom third (Losers),
   T3 = top third (Winners); equal-weighted legs; MOM = Winners − Losers.
   Portfolios are re-balanced monthly. Sorts use "all available currencies
   in a given month" (missing currencies are dropped that month, not filled).
3. **Holding windows.** Headline windows: months 1–6 after formation
   (`mom1_6`) and months 7–12 (`mom7_12`, the reversal window). Table 2 also
   reports average monthly returns for holding lengths h = 1, 3, 6, 12, 18, 24.
4. **Double sort (the paper's contribution).** Within the winner group and
   within the loser group separately, sort on a characteristic and split at
   the MEDIAN into Low (bottom half) / High (top half). The traded portfolio
   is **Winner_High − Loser_Low** (long high-characteristic winners, short
   low-characteristic losers; Winner_Low and Loser_High are discarded).
   Characteristics, all from DAILY excess returns:
   - realized volatility: sqrt of the sum of squared daily excess returns
     over the past month (paper Eq. 4; the printed equation omits the sqrt,
     but the two rank identically);
   - skewness, kurtosis: window NOT printed in the text (see §5, deviation D6);
   - idiosyncratic volatility: std of residuals from a Fama–French
     three-factor model on daily excess returns.
5. **Realized-momentum / contrarian decomposition (Conrad & Yavuz 2016).**
   Pairs that stay in extreme tertiles over months 1–6 = "realized momentum";
   pairs that flip = "contrarian". Table 3: 52% of past winners stay winners
   and 52% of past losers stay losers in months 7–12; only 46% of
   realized-momentum pairs reverse in months 7–12 vs 53% of contrarian pairs.
   Conclusion: momentum and reversal come from DISTINCT subsets.
6. **Recession claim — SSRN version (this build's validation target).**
   NBER recessions Mar 2001–Nov 2001, Dec 2007–Jun 2009, Feb 2020–Apr 2020.
   SSRN §4 / Tables 8–9: 2001 strong (standard MOM months 1–6 +0.764***),
   2007–09 ≈ zero for every variant, 2020 negative for every variant
   (standard −0.241***; kurtosis sort −0.684**; skew sort "pronounced
   drawdowns" in 2020). Double sorts do NOT rescue recessions.
   **Published-abstract contradiction:** the JIMF/RePEc abstract claims the
   opposite — double sorts show "consistent performance during recessions,
   with robust improvement no matter when investors form their portfolios."
   Do NOT cite this build for the published claim; it was validated only
   against the SSRN text.

## 3. Paper headline numbers (SSRN; means in %/month; t-stats Newey–West)

| Portfolio | months 1–6 (t) | months 7–12 |
|---|---|---|
| Baseline MOM, 6m formation (Table 2, h=6) | +0.134*** (2.985) | negative per Fig. 2 (no single Table 2 cell) |
| Double sort: skewness (Table 5B) | +0.188*** (3.148) | +0.012 |
| Double sort: kurtosis (Table 5C) | +0.195*** (2.999) | +0.034 |
| Double sort: realized vol (Table 5D) | +0.147** (2.264) | +0.063 |
| Double sort: ivol (Table 5A) | +0.147** (2.601) | −0.038 |

Table 2 also: h=1: +0.115 (1.060); h=3: +0.094 (1.540); h=12: +0.062**
(2.037); h=18: +0.020 (1.489); h=24: −0.015 (−1.301).

**Sharpe warning (verified arithmetically):** the paper's printed "Sharp
Ratio" = 12 × mean / std, NOT √12 × mean / std (Table 2 h=6:
12 × 0.134 / 0.759 = 2.118 ≈ printed 2.111). Conventional annualized Sharpe =
printed / √12: baseline 0.61, skew 0.65, kurt 0.62. The build reports both
(`paper_sharpe` and `sharpe`).

## 4. Modes (one row per mode; never collapsed)

Shared parameters for every mode: formation `p = 6` months on past excess
returns; tertile sort (3 losers / 4 middle / 3 winners of the 10 G10
currencies); equal-weighted legs; monthly re-balance; headline holding
window months 1–6 (`mom1_6`) with months 7–12 (`mom7_12`) as the reversal
window; overlapping book = mean across the 6 cohorts formed in the prior
6 months; gross of costs; sample Jan 2000–Dec 2024 for validation (the
runner book runs to the latest cached month).

| Mode | Double-sort characteristic | Char. window (daily rx) | Traded portfolio | Paper? |
|---|---|---|---|---|
| `mom` | — (baseline) | — | Winners − Losers (tertiles) | Table 2 |
| `mom_skew` | skewness | past calendar month | Winner_High(skew) − Loser_Low(skew) | Table 5B |
| `mom_kurt` | kurtosis | past calendar month | Winner_High(kurt) − Loser_Low(kurt) | Table 5C |
| `mom_vol` | realized vol (sqrt Σ rx²) | past calendar month | Winner_High(vol) − Loser_Low(vol) | Table 5D — the FAILING control (kept, labeled) |
| `mom_ivol` | idiosyncratic vol (dollar-factor residual proxy, D7) | past calendar month | Winner_High(ivol) − Loser_Low(ivol) | Table 5A |
| `mom_skew6m` | skewness | trailing 126 trading days | Winner_High(skew) − Loser_Low(skew) | Sensitivity, NOT paper |
| `mom_kurt6m` | kurtosis | trailing 126 trading days | Winner_High(kurt) − Loser_Low(kurt) | Sensitivity, NOT paper |

Per-mode registry entries (each carries its own `tickers` dict —
`{"spot": "fx_g10_spot_daily", "rates": "fx_g10_rates3m", "base": "USD"}` —
and a `citation`): `mom` baseline Table 2; `mom_skew`/`mom_kurt`/
`mom_vol`/`mom_ivol` the four Table 5 double sorts; `mom_skew6m`/
`mom_kurt6m` the 126-day-window sensitivities. Median-inclusive halves
(D5): with 3-name groups, Winner_High = winners with char ≥ winners'
median (2 of 3), Loser_Low = losers with char ≤ losers' median (2 of 3).

## 5. Deviations from the paper (all labeled in the file docstring)

- **D1 SUBSET:** 10 G10 currencies (AUD, CAD, CHF, DKK, EUR, GBP, JPY, NOK,
  NZD, SEK vs USD) instead of 42. Tertiles of 10 = 3/4/3; double-sort legs
  hold 2 names each.
- **D2 FORWARDS → CIP PROXY:** forward discount proxied by the FRED 3-month
  interbank rate differential (foreign − US), monthly carry =
  (i_f − i_US)/100/12 using PRIOR month-end rates (paper timing rx_t =
  f_{t−1} − s_t). Same proxy as root `strategy_fxcondmom.py` and sandbox
  `fxmvfactors`.
- **D3 SPOT:** FRED DEX daily (USD per foreign unit); monthly spot = last
  daily observation of the month.
- **D4 COSTS:** gross, as in the paper — but the overlapping book turns over
  more than a single 6-month hold, so gross flatters any net implementation.
- **D5 MEDIAN-INCLUSIVE HALVES:** with 3-name groups, Winner_High = winners
  with char ≥ winners' median (2 of 3); Loser_Low = losers with char ≤
  losers' median (2 of 3). Exact halves for even-sized groups.
- **D6 CHARACTERISTIC WINDOW (paper gap):** the text prints a window only
  for realized vol ("past month"). Primary modes use the past-calendar-month
  daily window for ALL four characteristics; `mom_skew6m`/`mom_kurt6m`
  sensitivity modes use 126 trading days.
- **D7 IVOL PROXY:** FF3 daily factors are not in the repo cache; ivol =
  std of residuals from OLS of daily rx on the cross-sectional mean daily rx.
- **D8 SAMPLE WINDOW:** panel restricted to Jan 2000–Dec 2024 (paper sample).
  JPY rates start Apr 2002 → first formation Jun 2000 on 9 currencies, JPY
  joins Oct 2002. Paper-style validation uses formations whose full holding
  window lies inside Dec 2024 (mom1_6 formations to Jun 2024, mom7_12 to
  Dec 2023). USA 2020-04 rate gap forward-filled (limit 2 months).

## 6. Return-series conventions (builder: get these right)

- **Paper-style series** (validation target, matches Tables 2/5 reporting):
  for each formation month `t`, legs are FIXED at formation; `mom1_6[t]` =
  mean of the 6 monthly LS returns over holding months t+1..t+6;
  `mom7_12[t]` = same over t+7..t+12. Mean/std/NW-t/paper-Sharpe are taken
  across formation months. Evidence for this reading: Table 2 h=6 std 0.759
  matches a 6-month-averaged series (≈ monthly LS std / √6), not raw monthly
  LS returns. NW t-stats use a Bartlett kernel, 6 lags (paper lag length
  unstated; plain means are the primary comparison).
- **Overlapping book** (the `Algo.run` equity): each month's return = mean
  LS return across the 6 cohorts formed in the prior 6 months (fixed legs per
  cohort). This is the implementable monthly-rebalanced version. In the root
  file it is delivered as an `AlgoResult`: X = exp(monthly log rx) price
  relatives per currency, B = overlapping-book weights decided at each
  month-end (longs +1/n, shorts −1/n, dollar-neutral); the runner rebuilds
  returns as (B.shift(1) · (X − 1)).sum — verified per mode 2026-11-11
  (max abs diff vs the mode's own returns 1.1e-16, floating-point epsilon).
  The price-relative convention shifts the book slightly vs the sandbox's
  direct log-return book (see §7 note); paper-style numbers are unaffected.
- Monthly LS return = mean leg rx (long) − mean leg rx (short), equal weight
  within legs, in log-return units (no expm1 conversion; the paper reports
  excess returns in percent units).

## 7. Validation results (2026-10-24 run, re-verified 2026-11-11; gross of costs)

Paper-style, %/month (NW t in parentheses); overlapping book Jul 2000–Dec 2024
from the root file's AlgoResult B/X series:

| Mode | Ours m1–6 | Ours m7–12 | Overlap CAGR / Sharpe / MaxDD |
|---|---|---|---|
| `mom` | +0.055 (0.75) | −0.093 | +0.67% / +0.15 / −18.66% |
| `mom_skew` | +0.081 (1.04) | −0.073 | +1.01% / +0.20 / −16.16% |
| `mom_kurt` | +0.049 (0.64) | −0.115 | +0.55% / +0.12 / −18.63% |
| `mom_vol` | +0.075 (0.97) | −0.089 | +1.07% / +0.20 / −18.01% |
| `mom_ivol` | +0.036 (0.51) | −0.108 | +0.63% / +0.14 / −23.13% |
| `mom_skew6m` | +0.100 (1.08) | −0.041 | +1.20% / +0.22 / −17.46% |
| `mom_kurt6m` | +0.036 (0.56) | −0.107 | +0.48% / +0.11 / −16.74% |

NOTE on the two book conventions: the sandbox's overlapping book used log
returns directly (mom +0.60%/+0.13/−18.52%, skew +0.92%/+0.19/−16.55%,
kurt +0.50%/+0.11/−18.32%, vol +0.91%/+0.18/−17.78%, ivol
+0.46%/+0.11/−22.97%, skew6m +1.10%/+0.21/−17.85%, kurt6m
+0.40%/+0.10/−16.45%). The root file's book uses price relatives
exp(rx)−1 as the runner requires; the shift is second-order (Jensen,
≤0.17pp CAGR, ≤0.4pp MaxDD) and changes no claim check or the verdict.
Paper-style m1–6/m7–12 numbers are identical between sandbox and root.

Claim checks 4/6: baseline m1–6 > 0 ✓; skew beats baseline m1–6 ✓;
skew m7–12 nearer zero than baseline ✓; vol gain below skew gain ✓ (by only
0.006pp — effectively tied). Kurtosis checks ✗ both windows.
**Verdict: PARTIAL.** Structure replicates in sign; skew helps directionally;
kurtosis (the paper's best) fails on this subset at either window; nothing
is significant (all |t| < 1.1 vs paper 2.3–3.1). Gap mechanism: breadth
(14-name paper legs → 3-name tertiles / 2-name double-sort legs), absence
of EM/high-carry currencies, CIP-proxy noise, and kurtosis on ~21 daily
observations being mostly sampling noise. Revisit only with a 30+ currency
spot/forward panel; re-check the recession claim against the published JIMF
text before quoting it.
