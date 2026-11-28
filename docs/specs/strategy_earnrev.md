# Implementation Spec — Earnings-Revision Momentum (CJL 1996 proxy)

**File:** `strategy_earnrev.py` (class `EarnRevAlgo`)
**Source:** Louis K. C. Chan, Narasimhan Jegadeesh & Josef Lakonishok
(1996), "Momentum Strategies", Journal of Finance 51(5), pp. 1681–1713.
Summary consulted at blankcapitalresearch.com; paper text via
wharton.upenn.edu (links in the file header).
**Replication status:** labeled reconstruction with a documented data proxy.
CJL sort on 6-month changes in consensus EPS forecasts (I/B/E/S); this build
sorts on FMP analyst *recommendation grade* revisions (see §12). The paper's
6-month formation / 6-month holding with overlapping monthly cohorts is
replicated.
**Spec scope:** the `EarnRevAlgo` class and its three registry modes. The
`data/build_earnrev_revision.py` panel builder is referenced for the input
panel only.

## 1. Modes

| Mode | Long/short | Formation window | Holding (cohorts) | Construction |
|---|---|---|---|---|
| `earnrev_long_6m` | Long-only | 6 months | 6 overlapping monthly cohorts | Top quintile by REV6, equal-weight |
| `earnrev_ls_6m` | Long-short, dollar-neutral | 6 months | 6 overlapping monthly cohorts | Long top quintile (+0.5/gross) / short bottom quintile (−0.5/gross) |
| `earnrev_long_3m` | Long-only | 3 months | 3 overlapping monthly cohorts | Top quintile by REV3, equal-weight |

Per-mode parameter table:

| Mode | `long_only` | `formation` | `hold_months` | `index` |
|---|---|---|---|---|
| `earnrev_long_6m` | True | 6 | 6 | sp500 |
| `earnrev_ls_6m` | False | 6 | 6 | sp500 |
| `earnrev_long_3m` | True | 3 | 3 | sp500 |

`PIT_MANAGED_UNIVERSE = True`; `PRICE_TYPE = "absolute"`.

## 2. Universe (exact tickers and roles)

No fixed ticker list. Roles (per `TICKER_ROLES`, required by the
ticker-role convention):

- **Ranked universe:** point-in-time S&P 500 members
  (`data/investable_universe.members_on("sp500", date)`), evaluated at each
  formation month-end.
- **Prices:** `data/sp500_prices.parquet` (via `ensure_cache`), the PIT
  S&P 500 price panel.
- **Revision data:** `data/analyst_grades_cache.csv` (FMP analyst grades),
  consumed pre-built as `data/earnrev_revision.parquet`.
- **Cash:** none — long-only modes are fully invested; the LS mode is
  dollar-neutral by construction.

## 3. Data inputs and point-in-time timing

- **Revision panels** (`load_revision_panels`): month-end × symbol panels
  `rev_3m` / `rev_6m`. Each analyst action contributes
  `delta = score(new grade) − score(prev grade)` on its action date, using
  the 1–5 `GRADE_SCORE` map (Strong Buy/Conviction Buy/Action List Buy/Top
  Pick = 5; Buy/Outperform/…/Overweight = 4; Neutral/Hold/Equal Weight… =
  3; Underweight/Underperform/Reduce… = 2; Sell/Strong Sell = 1). Unmapped
  grade labels and actions with no previous grade are skipped (delta NaN).
  Panels are trailing-W-month sums at month-ends — no lookahead by
  construction. Cached to `data/earnrev_revision.parquet`.
- **Eligibility at formation month-end M:** stock must be a PIT S&P 500
  member on M **and** have a non-null REV value. Zero-revision names are
  kept (zeros are informative).
- **`run(S)` ignores its argument entirely** and self-loads
  `data/sp500_prices.parquet` (see §8).

## 4. Signal computation (per formation month-end M)

**Step 1 — eligible set:** `elig = REV_W(M).dropna()` ∩ PIT members on M.
If `len(elig) < MIN_ELIGIBLE = 50`, no cohort is formed at M.

**Step 2 — quintile sort:** `pd.qcut(elig, 5, labels=False, duplicates="drop")`.
If the sort is degenerate (all-NaN groups, e.g. all-zero revisions), no
cohort is formed.

**Step 3 — cohort weights:**

- Long-only: top quintile (`groups == groups.max()`), each `1/len(top)`.
- Long-short: top quintile `+0.5/len(top)`, bottom quintile
  (`groups == groups.min()`) `−0.5/len(bottom)`; if either leg is empty, no
  cohort is formed. The LS cohort is exactly dollar-neutral (±0.5 gross per
  leg, net 0).

**Step 4 — overlapping cohorts (CJL construction):** the portfolio held at
month-end M is the **equal-weight average of all formed cohorts d with
`0 ≤ (M − d) in calendar months < hold_months`**. With monthly formation
and 6-month holding, up to 6 cohorts overlap; each cohort contributes
1/(number of active cohorts) of the book.

**Step 5 — signal-date remapping:** formation month-ends (calendar) are
remapped to the **last tradable day** of the same calendar month (signal
dates must be real trading days). Leading all-zero rows are trimmed — no
zero-filling before the first formed cohort.

## 5. Portfolio construction

- Monthly cohort-average weights, forward-filled to daily
  (`B_m.reindex(px.index).ffill().fillna(0)`).
- `X_d` = daily gross-return factors of the price panel;
  `AlgoResult(X_d, B_d)`. No transaction costs; the paper short carries no
  borrow costs (documented).
- Long-only books sum to 1.0 when at least one cohort is active; the LS
  book is 1.0 gross (0.5/0.5), net 0.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Quintile ties | `qcut(..., duplicates="drop")` — tied values share a bin; degenerate sorts form no cohort |
| Top/bottom selection | `groups == groups.max()` / `groups.min()` (all tied names included) |
| Minimum breadth | < 50 eligible names → no cohort that month |
| Empty leg (LS) | Either leg empty → no cohort that month |
| Cohort averaging | Equal-weight mean of active cohorts (no decay weighting) |

## 7. Overlapping cohorts and the LS construction

The CJL overlapping-cohort design means turnover is smoothed: each month
only ~1/6 of the book (6m modes) rolls. The LS mode's ±0.5 legs make it
exactly dollar-neutral per cohort and therefore per portfolio — the book
has no net market exposure by construction. Measured verdict (see §11):
the LS spread is ~zero on 2012–2026 large caps (rank IC of REV6 vs 1-month
forward returns ≈ 0.009, t ≈ 1.6, insignificant); the long-only modes are
momentum-tilted large-cap equity sleeves, not a clean revision premium.

## 8. Warmup, validity, and start of track record

- **Warmup:** the revision panels start 2011-12; formation needs a full
  trailing window. The track record is trimmed to the first formed cohort
  (no zero-filling before it). `compute_valid_start_date` returns the
  first month-end with ≥ 50 eligible names.
- **Track record:** starts at the first formed cohort (2012-05-31 for the
  6m modes, 2012-02-29 for the 3m mode).
- **Panel contract (Oct 18, 2026):** NON-DEFAULT — **self-managed PIT
  panel.** `PIT_MANAGED_UNIVERSE = True`; `run(S)` ignores the runner's
  panel entirely and self-loads `data/sp500_prices.parquet`. The runner
  must not assume its pre-trim bounds this strategy's sample: cohort
  eligibility is computed from the strategy's own panel, and the trim the
  runner applies to its panel is irrelevant to the results.
  **Code follow-up pending:** no `prepare_panel` override is defined yet
  (none of the batch defines one). The intended override returns the panel
  untouched and documents that it is unused — the `PIT_MANAGED_UNIVERSE`
  attribute already exempts the strategy from the runner pre-trim, so this
  is housekeeping, not a behavior change.

## 9. Rebalance schedule and execution timing

- **Formation:** monthly, at month-end close (remapped to the last trading
  day). Each cohort is held for `hold_months` calendar months.
- **Execution:** the code comment states the runner's `B.shift(1)` applies
  the one-trading-day execution lag — B_d[t] is the decision at close t,
  effective from t+1. No lookahead.
- **Turnover:** 1/6 (or 1/3) of the book rolls each month by construction.

## 10. Worked example

At formation month-end M (6m mode), 420 PIT members have non-null REV6.
Quintiles of 84. Top quintile = the 84 highest REV6 names, each 1/84
(long-only). Suppose 4 earlier cohorts are still active: the portfolio at M
is the mean of the 5 cohort weight vectors — each name's weight is its
average weight across the cohorts holding it. At month-end M+1 the oldest
cohort drops out and the new cohort enters. LS mode: the same 84 names long
at +0.5/84 each, the 84 lowest-REV6 names short at −0.5/84 each.

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`):

- `earnrev_long_6m`: **17.56% CAGR / 1.00 Sharpe / −39.34% MaxDD**
  (2012-05-31 → 2026-10-09).
- `earnrev_ls_6m`: **0.60% CAGR / 0.25 Sharpe / −4.49% MaxDD**
  (2012-05-31 → 2026-10-09).
- `earnrev_long_3m`: **17.35% CAGR / 0.97 Sharpe / −40.50% MaxDD**
  (2012-02-29 → 2026-10-09).

## 12. Known deviations from the paper / write-up

1. **Recommendation-grade revisions, not consensus EPS forecast
   revisions** — the key documented proxy (FMP has no historical I/B/E/S
   series). The file's honest verdict: the LS revision premium does not
   replicate on 2012–2026 large caps with this proxy.
2. **Window 2011-12 → 2026-10**, not CJL's 1977–1993.
3. **PIT S&P 500 large caps only**, not all NYSE/AMEX.
4. **Long-only top-quintile modes are the file's investable variant**; CJL
   report long-short spreads.
5. **No transaction costs; paper short with no borrow costs.**

## 13. Pseudocode

```
INPUT: rev panels (month-end × symbol trailing-W grade-revision sums),
       PIT membership function, S&P 500 price panel P
months = rev month-ends ∩ price month-ends
cohorts = {}
for each M in months (chronological):
    pit = PIT S&P 500 members on M
    elig = rev_W(M).dropna() ∩ pit
    if len(elig) < 50: continue
    groups = qcut(elig, 5, duplicates="drop"); if degenerate: continue
    if long_only:  w = 1/len(top) on top quintile
    else:          w = +0.5/len(top) on top, −0.5/len(bot) on bottom
                   (skip if either leg empty)
    cohorts[M] = w
    active = cohorts d with 0 ≤ months(M − d) < hold_months
    portfolio(M) = mean(active cohort vectors)     # equal-weight overlap
remap signal dates to last tradable day of each month
trim leading all-zero rows (no zero-filling before first cohort)
B_d = monthly weights forward-filled to daily
X_d = P.pct_change()+1;  return AlgoResult(X_d, B_d)  # runner shifts B by 1
```
