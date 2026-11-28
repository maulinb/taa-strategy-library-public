# Implementation Spec — Calluzzo Long-Hold Momentum (11-1 formation)

**File:** `strategy_calluzzo_mom.py` (class `CalluzzoMomentumAlgo`)
**Source:** Paul Calluzzo, Fabio Moneta & Selim Topaloglu (2026), "Momentum
at Long Holding Periods" (local: `docs/literature/ssrn-5199701.pdf`).
**Replication status:** LABELED RECONSTRUCTION — the paper studies US single
stocks (1965+, decile sorts, long-short); this implementation applies the
formation/holding logic to liquid multi-asset ETFs (tercile sorts,
long-only). Turnover/cost claims are directional, not level.
**Spec scope:** the `CalluzzoMomentumAlgo` class and all 4 registry modes.

## 1. Modes

| Mode | Formation | Hold period | Sleeve rotation |
|---|---|---|---|
| `calluzzo_11_1_6m` | 11-1 (months t−11…t−1) | 6 months | 1/6 of book re-formed each month |
| `calluzzo_11_1_3m` | 11-1 (months t−11…t−1) | 3 months | 1/3 of book re-formed each month |
| `calluzzo_12_2_1m` | 12-2 (months t−12…t−2, classic) | 1 month | full book re-formed each month (benchmark) |
| `calluzzo_12_2_6m` | 12-2 (months t−12…t−2, classic) | 6 months | 1/6 of book re-formed each month — the paper's exact comparator (Table 1, horizon 6: 10.72% gross, 9.15% net, 313% turnover, net Sharpe 0.399); added 2026-11-20 |

`from_registry` lowercases the key, takes `params` from the registry entry,
and raises `ValueError` on unknown modes. The paper's "refined 11-1 ex t−1
reversal" filter is NOT implemented (documented as too noisy at ETF level).

## 2. Universe (exact tickers and roles)

`CALLUZZO_UNIVERSE` (fixed 9-ETF multi-asset universe):

| Role | Ticker |
|---|---|
| us_lc | SPY |
| us_sc | IJR |
| intl_dev | VEA |
| intl_em | VWO |
| reit | VNQ |
| commod | DBC |
| gold | GLD |
| ust | IEF |
| tips | TIP |
| cash | BIL (declared role; never actually held — see §5) |

`investable` = the 9 ETF tickers (excludes cash). There is no per-mode
ticker variation.

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes for the 9 investable ETFs.
- **Month-end closes:** last TRADING day of each calendar month
  (`groupby(index.to_period("M")).tail(1)`), not calendar month-end.
- **Monthly returns:** `rets = prices_m.pct_change()` on month-end closes.
- **Formation return** at month-end t (compounded product of 11 monthly
  returns):
  - 11-1: `(1 + rets.shift(1).rolling(11).apply(prod)) − 1` — months t−11
    through t−1 (deliberately INCLUDES t−1, the month classic momentum
    skips).
  - 12-2: `(1 + rets.shift(2).rolling(11).apply(prod)) − 1` — months t−12
    through t−2 (classic definition).
  `rolling(11)` uses the default `min_periods=11`: the first valid
  formation needs 11 valid shifted monthly returns (12 valid month-ends for
  11-1, 13 for 12-2, counting from panel start).
- All quantities use prices ≤ T (no lookahead).

## 4. Signal computation (per signal date T = month-end)

1. Compute the formation return for each of the 9 ETFs (§3).
2. Rank ETFs by formation return, descending; `ranks = rank(pct=True)`.
3. **Top tercile, long-only:** `picks = (ranks <= 1/3)` — with 9 ETFs this
   selects the top 3 (pct ranks 1/9, 2/9, 3/9).
4. Form a new sleeve: each picked ETF gets `w = 1 / len(chosen)` within the
   sleeve. If no ETF is picked (all-NaN formation), the sleeve is skipped.
5. **Overlapping portfolios:** the sleeve formed at month i is held for
   `hold_months` months — its weight is added to active rows
   `i … i+hold_months−1`. Each calendar month holds the sum of all active
   sleeves.
6. Normalize: each month-end row is divided by its row sum (equal weight
   across overlapping sleeves). Rows with no active sleeve stay NaN
   (→ 0.0 after fillna).

## 5. Portfolio construction (per signal date T)

- Fully invested across the active sleeves (row-normalized to sum 1.0);
  within a sleeve, equal weight across the top-tercile picks.
- **No cash position exists in the code:** BIL is a declared ticker role
  but no logic ever assigns it weight; months with no active sleeve have
  zero weights (not BIL). The runner trims leading zero rows.
- The 6-month (3-month) hold is a commitment device: sleeves are held to
  expiry with no early exit, so the portfolio turns over 1/6 (1/3) per
  month by construction.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Formation-rank ties | `pandas rank` default (average); `pct=True`, descending; cutoff `≤ 1/3` is inclusive |
| Empty pick set (all-NaN formation) | Sleeve skipped; row normalizes over remaining active sleeves |
| No active sleeves | Row stays NaN → 0.0 (zero weights, not cash) |
| Sleeve weight | `1 / len(chosen)` — equal within sleeve |

## 7. Gates/filters

None. There is no absolute-momentum gate, volatility filter, or market
regime switch — the strategy is always invested once sleeves are active.

## 8. Warmup, validity, and start of track record

- **Warmup:** 12 valid month-ends for the 11-1 formation (11 monthly
  returns shifted by 1), 13 for 12-2. `run()` first applies
  `strip_until_all_tickers_valid(S)` (first date all 9 ETFs valid), then
  `run_daily_direct` starts the track record at the first month-end with
  non-zero normalized weights; `ValueError` if none exists.
- **Track record:** monthly weights forward-filled to daily from the first
  signal; the runner's `B.shift(1)` makes each signal effective the next
  trading day (Convention A — the class docstring notes the runner applies
  the 1-day shift; "Fix 2026-10-15" added `run_daily_direct` so the base
  `Algo.run` no longer falls through to `step()`).
- **Panel contract:** DEFAULT (runner's `dropna(how="any")` pre-trim is
  benign). Reasoning: the strategy's own `strip_until_all_tickers_valid`
  trims to the same date (first all-valid of the declared tickers; VEA is
  the binding ticker in the reference run), and the 11/12-month formation
  warmup is measured panel-relative after the strip either way. No code
  follow-up needed.
- **Observation:** the reference starts (2008-08-29 / 2008-09-30) are one
  month later than the formation math implies on the `taa_prices.csv`
  panel (2008-07-31 / 2008-08-29) — the difference is in the runner panel's
  coverage of the binding ticker (VEA), not in the signal logic.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly. A new sleeve is formed every month-end;
  1/6 (or 1/3) of the book rolls each month for the hold modes; the 1-month
  benchmark re-forms 100% monthly.
- **Signal → execution:** Convention A — the monthly weights are
  decision-date weights; the runner's `B.shift(1)` applies the one-day
  execution lag. No lookahead.
- **Between signals:** sleeve weights held constant (forward-filled daily).

## 10. Worked example (illustrative)

Month-end T, mode `calluzzo_11_1_6m`. Formation (11-1) returns: SPY +18%,
IJR +9%, VEA +4%, VWO −6%, VNQ +12%, DBC +22%, GLD +15%, IEF +1%, TIP +0%.
Top tercile (3 of 9): DBC (22%), SPY (18%), GLD (15%) → new sleeve
DBC/SPY/GLD at 1/3 each, held T … T+5. Suppose the five previously formed
sleeves are still active with aggregate weights summing to 1.0; the six
active sleeves are summed and renormalized so the month's total = 1.0
(effectively 1/6 per sleeve, 1/18 per picked ETF if all sleeves held 3
names). The sleeve expires after month T+5.

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`, matched by
File column `strategy_calluzzo_mom.py`):

| Mode | Start | End | CAGR | Sharpe | MaxDD |
|---|---|---|---|---|---|
| `calluzzo_11_1_6m` | 2008-08-29 | 2026-10-16 | 7.31% | 0.35 | −43.50% |
| `calluzzo_11_1_3m` | 2008-08-29 | 2026-10-16 | 5.46% | 0.25 | −45.40% |
| `calluzzo_12_2_1m` | 2008-09-30 | 2026-10-16 | 4.71% | 0.21 | −52.41% |

The paper's testable claim: `calluzzo_11_1_6m ≥ calluzzo_12_2_1m` on a
net-of-turnover basis (paper gross: 12.63% vs 10.72% at 6-month hold).

Nov 19, 2026, post-#217-fix (runner, data through 2026-11-10; full
window from 2008-08-29, and fixed window 2010-01-01..2024-12-31 with
equity computed on the full panel and stats windowed, so formation
warmup is preserved):

| Mode | Window | CAGR | Sharpe | MaxDD |
|---|---|---|---|---|
| `calluzzo_11_1_6m` | full 2008-08-29→2026-11-10 | 7.96% | 0.58 | −26.24% |
| `calluzzo_11_1_3m` | full 2008-08-29→2026-11-10 | 8.21% | 0.58 | −30.90% |
| `calluzzo_12_2_1m` | full 2008-09-30→2026-11-10 | 8.48% | 0.58 | −30.37% |
| `calluzzo_11_1_6m` | fixed 2010-01-01→2024-12-31 | 7.95% | 0.60 | −26.24% |
| `calluzzo_11_1_3m` | fixed 2010-01-01→2024-12-31 | 7.79% | 0.56 | −30.90% |
| `calluzzo_12_2_1m` | fixed 2010-01-01→2024-12-31 | 8.09% | 0.57 | −30.37% |

KNOWN DISCREPANCY (Nov 19, 2026): the paper's headline figures
(11-1 at 6m = 12.63%, 12-2 at 6m = 10.72%, monthly 12-2 = 15.52%)
are FULL-SAMPLE (US stocks Jan 1927–Dec 2021) — the paper publishes
no 2010–2024 subperiod, so the fixed window is not a paper window and
the level comparison is window-mismatched by construction, on top of
the labeled universe/construction gap (ETFs, tercile, long-only vs
CRSP stocks, decile, long-short). The ordering claim does NOT
reproduce on ETFs in either window: `11_1_6m` trails `12_2_1m` by
0.52pp full-window and 0.14pp in 2010–2024. Caveat: the paper's
+1.91pp edge is 11-1 vs 12-2 at the SAME 6-month hold, net of
turnover; library figures are gross (runner ignores `res.fee`) and
there is no 12-2-at-6m mode, so the net claim is untestable as built
(see §12 item 5).

Nov 20, 2026, same-hold comparator added (runner, data through
2026-11-20, full window from 2008-08-29; existing modes bit-identical
to the pre-add run):

| Mode | Window | CAGR | Sharpe | MaxDD |
|---|---|---|---|---|
| `calluzzo_11_1_6m` | full 2008-08-29→2026-11-20 | 7.58% | 0.55 | −26.24% |
| `calluzzo_11_1_3m` | full 2008-08-29→2026-11-20 | 7.88% | 0.55 | −30.90% |
| `calluzzo_12_2_1m` | full 2008-08-29→2026-11-20 | 8.16% | 0.56 | −30.37% |
| `calluzzo_12_2_6m` | full 2008-08-29→2026-11-20 | 7.48% | 0.54 | −25.46% |

Same-hold comparison (the paper's headline test): 11-1 at 6m beats
12-2 at 6m by only +0.10pp gross on ETFs (7.58% vs 7.48%), vs +1.91pp
net in the paper (12.63% vs 10.72%, filter 11-1 vs 12-2). The ordering
holds directionally but the magnitude does NOT reproduce. KNOWN
DISCREPANCY: paper figures are full-sample 1927–2021, CRSP stocks,
decile, long-short, filter 11-1 (with the t−1 reversal filter); library
is ETFs, tercile, long-only, plain 11-1, gross of costs. At the 6-month
hold both legs turn over at nearly the same rate in the paper (323%
vs 313%), so netting would barely move the +0.10pp gap.

## 12. Known deviations from the paper

1. **ETF universe** instead of CRSP US single stocks; tercile sorts instead
   of deciles; long-only instead of long-short.
2. **No t−1 reversal filter** (the paper's "refined 11-1"); omitted as too
   noisy at ETF level.
3. **No cash leg** despite the declared BIL role — pre-signal months are
   zero-weight, not BIL.
4. **Execution:** runner's T+1 shift (library convention); the paper is
   silent on execution lag.
5. **No 12-2-at-6m mode — RESOLVED 2026-11-20:** the paper's headline
   edge (+1.91pp) compares 11-1 vs 12-2 at the SAME 6-month hold; the
   library's benchmark was 12-2 at a 1-month hold, so the exact paper
   comparator was missing. `calluzzo_12_2_6m` now exists (formation
   12_2, hold 6). Same-hold result on ETFs, Nov 20, 2026 (data through
   2026-11-20): 11-1 at 6m 7.58% vs 12-2 at 6m 7.48% — the ordering
   holds directionally but the magnitude does NOT reproduce (+0.10pp
   gross vs +1.91pp net in the paper). See §11.

## 13. Pseudocode

```
INPUT: daily close panel P for the 9 ETFs; formation F in {11_1, 12_2}; hold H
Pm = last trading day close of each calendar month in P
rets = Pm.pct_change()                                   # monthly returns
form = (1 + rets.shift(1).rolling(11).prod()) - 1   if F == 11_1
     = (1 + rets.shift(2).rolling(11).prod()) - 1   if F == 12_2
ranks = form.rank(axis=1, ascending=False, pct=True)
picks = ranks <= 1/3                                     # top tercile
active = zeros(index=Pm.index, columns=ETFs)
for i in 0 .. n_months-1:
    chosen = ETFs where picks.iloc[i] is True
    if chosen empty: continue
    w = 1 / len(chosen)
    for j in 0 .. H-1, if i+j < n: active.iloc[i+j, chosen] += w
B = active / active.sum(axis=1)   # NaN where row-sum is 0 → 0.0
first = first month-end with row-sum > 1e-12
B_d = B ffill'd to daily from first onward; X_d = P.pct_change()+1
portfolio daily return: r(d) = Σ_i B_d[i](d-1) × (X_d[i](d) − 1)  # runner shift(1)
```
