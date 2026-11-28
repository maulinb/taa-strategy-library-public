# Algorithm Strat Spec — profitgrowth (Profit Growth Sorts)

Source: Byung Hyun Ahn, Stanley Black, Mia Huang, Tom Lord, Savina
Rizova & Namiko Saito (Dimensional), "Profit Growth and Expected
Stock Returns", SSRN 7549838, October 2026, 44 pp.
Sandbox file: `research/sandbox/sandbox_strategy_profitgrowth.py`
Literature: `docs/literature/ahn_profit_growth_2026/`
(ssrn-7549838.pdf + source.md)
CI test: `tests/test_profitgrowth.py` (synthetic-panel smoke test;
no real-data load)

## 1. Universe and data

- PIT S&P 500 members (`data/membership/sp500.csv`) ∩ price-panel
  availability (`data/taa_prices.csv`) ∩ quarterly-fundamentals
  coverage (`data/fundamentals_pit_q.csv`, via `ensure_cache`).
  ~407 eligible names on average per rebalance in our window.
- DEVIATION D3 (labeled adaptation): the paper's universe is
  all-cap CRSP (Jul 1974–Dec 2024), where the premium is
  strongest in small caps. Ours is large-cap PIT S&P 500 only.
  Compare our run ONLY against the paper's large-cap column.
- Validation window: first rebalance 31 Oct 2012 (earlier
  month-ends fail the 50-name eligibility floor as FMP
  quarterly coverage builds) through 26 Oct 2026; 168
  rebalances for the univariate modes (161 for the momentum
  arms, which skip month-ends whose momentum lookback row is
  blank in the price panel; 160 for the matched arm, whose
  first rebalance is 30 Nov 2012).

## 2. Signal construction (per month-end rebalance)

Signal day = last trading day of the month. A quarterly row is
usable only if its `acceptedDate` <= signal day (PIT, analogue
of the paper's announcement-month rule). Positions are set at
the signal close and earn returns from the next trading day.

Per eligible name:
- Profit proxy (DEVIATION D1): quarterly `operatingIncome`
  from the latest PIT income-statement row. The paper's profit
  is operating profit before depreciation/amortization less
  interest expense; the repo file has neither interest expense
  nor an EBITDA-minus-interest field, so operating income
  (after depreciation, before interest) is the disclosed proxy.
  Direction of bias: depreciation moves slowly, so the YoY
  CHANGE in operating income tracks the change in (EBITDA less
  interest) except for drift in depreciation and interest;
  interest-expense drift (e.g. rising rates raising interest
  for levered names) is NOT captured, so the proxy overstates
  profit growth for names whose interest burden grew. The
  proxy is conservative in construction but not the paper's
  series — never present proxy results as the paper's variable.
- YoY counterpart: same `period`, `fiscalYear` minus one.
  If absent, the name is ineligible that month.
- Book equity (DEVIATION D2): `totalStockholdersEquity` from
  the balance row for the same fiscal quarter if present, else
  the latest PIT balance row. Must be > 0. (Paper: book equity
  including minority interest; minority interest is not in
  the repo file.)
- PG = (operatingIncome_t − operatingIncome_{t−4 quarters})
  / book equity. Cross-section trimmed at the 1st/99th
  percentiles each month (paper Appendix A).
- Market cap = diluted weighted-average shares (latest income
  row) × signal-day close (walked back at most 5 trading days
  if the signal-day close is missing).
- Momentum: 12-1 return = price 21 trading days before the
  signal position / price 252 trading days before − 1.

## 3. Portfolio construction (per mode)

Groups from the eligible PG cross-section (DEVIATION D4: the
paper states 30/40/30 shares but not whether cut points are
equal-count percentiles or cumulative market-cap shares; we
use equal-count 30th/70th percentiles, cap-weighted groups):
- `pg_top30`: top 30% by PG, cap-weighted.
- `pg_bottom30`: bottom 30% by PG, cap-weighted (reference leg).
- `pg_longshort`: top 30% minus bottom 30%, each leg
  cap-weighted to 1.0 (dollar-neutral daily return series).
- `pg_combo`: top 30% by PG AND top-half 12-1 momentum
  (median split within the eligible cross-section),
  cap-weighted; requires ≥ 10 names or the prior weights
  persist (never force a thin arm).

Momentum-controlled arms (added 2026-10-28, Exhibits 9–10):
- `pgmom_diag` (DEVIATIONS D6/D7): independent 2x2 sorts —
  momentum median × PG median (equal-count medians, D6: the
  paper's momentum halves are each half of MARKET CAP, PG
  halves' breakpoint rule unstated) — within each size half
  (D7: above-/below-MEDIAN market cap of the eligible
  cross-section each month; both halves are large-cap names
  by the paper's taxonomy, so the "small" half is NOT the
  paper's small-cap group). Each half's diagonal is
  cap-weighted Hi/Hi minus cap-weighted Lo/Lo (≥ 5 names per
  cell, else that half is skipped); the mode is the
  equal-weight average of the halves that form.
- `pgmom_matched` (DEVIATION D8 — paper-faithful): equal-count
  momentum deciles; within each decile, PG groups bottom 30%
  / mid 40% / top 30% (30th/70th percentiles), cap-weighted
  cells; the mode is the equal-weight average across deciles
  of (top minus bottom). Deciles with < 15 names or a thin
  (< 3-name) tail are skipped; a month with no usable decile
  keeps prior weights.

General rules:
- Minimum 50 eligible names per rebalance, else prior weights
  persist.
- After forward-filling, weights are zeroed where the name is
  not a PIT index member that day; proceeds sit in cash until
  the next month-end rebalance (no reinvestment assumption).
- Costs: none (paper reports gross; its disclaimer states
  results do not reflect costs/fees). No cost is invented here.

## 4. Modes (never collapsed — one row per mode)

| Mode | Construction |
|---|---|
| `pg_top30` | Top-30% PG, cap-weighted |
| `pg_bottom30` | Bottom-30% PG, cap-weighted |
| `pg_longshort` | Top minus bottom, dollar-neutral |
| `pg_combo` | Top-30% PG ∩ top-half momentum, cap-weighted |
| `pgmom_diag` | Avg of per-half diagonals: Hi/Hi − Lo/Lo, 2x2 PG × momentum within median-mcap halves |
| `pgmom_matched` | Avg across momentum deciles of (top-30% PG − bottom-30% PG), cap-weighted cells |

## 5. Validation results (standalone run 2026-10-28)

Ours (PIT S&P 500, Oct 2012–Oct 2026, gross; two consecutive
runs byte-identical):
- `pg_top30`: CAGR 15.76% / Sharpe 0.85 / vol 18.62% / MaxDD −32.47%
- `pg_bottom30`: CAGR 15.87% / Sharpe 0.90 / vol 17.58% / MaxDD −36.12%
- `pg_longshort`: CAGR −0.54% / Sharpe 0.01 / vol 11.05% / MaxDD −34.98%
- `pg_combo`: CAGR 14.09% / Sharpe 0.75 / vol 19.64% / MaxDD −32.11%
- `pgmom_diag`: CAGR +0.25% / Sharpe 0.08 / vol 11.63% / MaxDD −28.73%
  (worst episode peak 2016-01-12 → trough 2021-03-08)
- `pgmom_matched`: CAGR +1.60% / Sharpe 0.26 / vol 6.83% / MaxDD −18.02%
  (worst episode peak 2018-10-03 → trough 2021-03-12)
- Spread top−bottom: −0.11pp compound; mean monthly −0.01%
  (t = −0.05, n = 169); spread annual vol 10.12%.
- Diagonal per half: large +0.18%/mo (t = 0.67, n = 169, hit 53%),
  spread vol 12.25%, CAGR +1.46%, MaxDD −26.88%; small
  (median-split S&P names) −0.06%/mo (t = −0.23, n = 169,
  hit 51%), spread vol 11.43%, CAGR −1.36%, MaxDD −42.41%.
- Matched top−bottom: +0.15%/mo (t = 0.99, n = 168, hit 56%),
  spread vol 6.89%, CAGR +1.60%, MaxDD −18.02%.

Paper large-cap (Jul 1974–Dec 2024, all-cap CRSP):
Exhibit 4 top 14.93% / bottom 10.00% / spread 4.93pp compound,
0.39%/mo, t = 3.53, spread vol 9.31%, market 12.00% / 15.60%.
Exhibit 9 diagonal large +0.39%/mo (t = 2.69); small +0.99%/mo
(t = 7.33). Exhibit 10 matched large 2.88pp compound / 0.23%/mo /
t = 3.04 / spread vol 6.32%; small 10.98pp / 0.84%/mo /
t = 11.71 / spread vol 6.09%.
Paper small-cap spread for contrast (NOT our comparator):
13.96pp, 1.04%/mo, t = 11.57.

VERDICT: honest NEGATIVE at the implementation level for the
univariate sort; PARTIAL (attenuated, not significant) for the
two momentum-controlled arms — SOFTENED on reevaluation
2026-10-28 (see below). The diagonal's large half
(+0.18%/mo, t = 0.67) and the matched spread (+0.15%/mo,
t = 0.99) point the paper's way with paper-like spread vols
(12.25% / 6.89% vs paper's diagonal/matched vols), but neither
clears noise and the median-split "small" diagonal is negative.
This does not refute the paper (small-cap-concentrated premium,
50-year window, exact Compustat series vs our D1 proxy); it
rules out a large-cap PIT implementation earning its keep.
Do not promote on large-cap evidence.

Reevaluation 2026-10-28 (genuine second look; auditor variants
from /tmp, not committed): the momentum-controlled arms' positive
means are proxy-fragile. Under the nearer-to-paper EBITDA proxy
((ebitda_t − ebitda_{t−4q}) / BE; panel carries ebitda at ~100%
coverage, still no interest expense): univariate spread +0.06%/mo
(t = 0.26; top 17.13% / bottom 16.36% CAGR) vs opinc −0.01%
(t = −0.05); pgmom_diag −0.01%/mo (t = −0.03, CAGR −0.63%) vs
opinc +0.25%; large-half diagonal +0.11%/mo (t = 0.37) vs +0.18%
(t = 0.67); pgmom_matched −0.01%/mo (t = −0.06, CAGR −0.37%) vs
opinc +0.15% (t = 0.99, CAGR +1.60%). Paper-faithful construction
variants (opinc): momentum halves by cumulative market cap
(Ex. 9 text) diag +0.05%/mo (t = 0.21), large half +0.17%
(t = 0.60); matched with pooled cap-weighted aggregation across
deciles (Ex. 10) +0.12%/mo (t = 0.60), CAGR +1.07%; paper-like
size split (large = top 80% cum mcap) diag +0.11%/mo (t = 0.48),
small half +0.05% (t = 0.22) vs median-split −0.06% (t = −0.23);
cap-half momentum + p80 size split +0.11%/mo (t = 0.49). The
large-half diagonal is +0.14–0.18%/mo (t 0.45–0.67) under every
construction — same sign as the paper, always insignificant;
nothing else is robust to construction choice. No code bug found;
D1 proxy and D3/D7 universe limits remain the binding explanations
(spec difference), not a build error. Verdict after reevaluation:
univariate NEGATIVE stands; momentum-controlled arms SOFTEN from
PARTIAL to no robust edge (consistent with zero under both proxies).

## 6. Reproduction

```
python3 research/sandbox/sandbox_strategy_profitgrowth.py
python3 tests/test_profitgrowth.py
```

Requires the three `ensure_cache` caches above (all
registered with builders; a missing cache with no builder
fails loudly per the data-cache convention). Full run ~2–5
minutes. No full-library run is needed or permitted for a
sandbox file; import-gate only. Ruff is not installed in the
build environment — lint status not claimed.
