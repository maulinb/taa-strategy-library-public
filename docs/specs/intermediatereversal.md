# Algorithm Strat Spec — intermediatereversal (Intermediate-Term Reversal, Huang–Vincent–Yeh)

Source: Guan-Ying Huang, Kendro Vincent & Zong-Wei Yeh,
"Intermediate-Term Reversal", SSRN 7442431, 52 pp., preprint (not peer
reviewed). https://ssrn.com/abstract=7442431
Sandbox file: `research/sandbox/sandbox_strategy_intermediatereversal.py`
Literature: `docs/literature/huang_vincent_yeh_intermediate_reversal_2026/huang_vincent_yeh_intermediate_reversal_2026.pdf`
+ `source.md` (full claims ledger).

## 1. Universe and data

- LABELED PIT-panel adaptation of the paper's CRSP universe (all
  NYSE/AMEX/NASDAQ US common stocks, Jul 1963–Dec 2024). The repo has
  no CRSP panel, so the build runs on the S&P 500 PIT panel:
  `data/sp500_ohlcv.parquet` daily closes (2015-01-02 → present,
  price-only, no dividends) + `data/membership/sp500.csv` (PIT
  membership via `ensure_cache`; both fail loudly naming the manual
  builder — `data/pull_ohlcv.py`, `data/pull_membership.py` — if
  absent, never silently degrade).
- By construction the PIT panel approximates the paper's LARGE-CAP
  universe (above NYSE median market cap). Closest published
  comparator: large-cap EW spread 1.07%/mo (t = 5.15), alpha
  0.87%/mo — NOT the 1.16%/mo ex-micro headline.
- Portfolio start: first formation Jan 2017 (24-month window +
  panel start Jan 2015); first holding month Feb 2017; series runs
  to Oct 2026 (n = 117 months, 117 formations, median 481
  names/formation). Post-2000-only window — the subperiod where the
  paper says the premium is strongest (1.63%/mo ex-micro).

## 2. Signal construction (per stock, formation month-end t)

1. Window: daily closes from month-end me[t−24] through me[t−12]
   (12 months measured, most recent 12 months skipped).
2. MaxDD (paper eq. 1): running high-water mark restarts at the
   window start; MaxDD = max over τ in window of
   (HWM_τ − P_τ)/HWM_τ. NaNs ignored in the running max.
3. Cumulative-return control (same window): last-valid price /
   first-valid price − 1.
4. Eligibility (LABELED choice — the paper states no minimum-data
   rule): ≥70% valid daily closes in the window AND ≥150 valid
   days; names failing it are excluded from that formation only.
   Minimum 10 names per leg, else the formation is skipped.

## 3. Portfolio formation

- At each month-end t, PIT members are sorted ascending on
  MaxDD[−24,−12] into deciles (quintiles for the `*_qnt_*` control).
  High leg = top decile (deepest drawdown, the paper's "losers");
  low leg = bottom decile (shallowest drawdown).
- Legs are equal-weighted, buy-and-hold (no monthly rebalancing
  inside a cohort — explicit paper deviation from Jegadeesh–Titman).
- Holding month h return for a cohort = mean of available member
  simple returns from me[t+h−1] to me[t+h]; names missing a price
  are dropped from that month's leg average (D7: no delisting-
  proceeds reallocation, unlike the paper).
- Monthly mode return = mean over active cohorts: K = 1 uses only
  horizon-1 cohorts; K = 3/6/12 average cohorts formed in the last
  K months at their matching horizons (overlapping portfolios).
- Modes are long-short (long high, short low) except
  `itr_long_h_ew_k1` (long-only top decile). No costs (gross,
  matching the paper's gross spreads); no value weighting (panel
  has no market-cap series — VW omitted, not proxied).

## 4. Mode configs

| Mode | Signal | Sort | Holding | Notes |
|---|---|---|---|---|
| itr_hl_ew_k1 | MaxDD[−24,−12] | decile H−L | K=1 | paper baseline |
| itr_hl_ew_k3 | MaxDD[−24,−12] | decile H−L | K=3 overlapping | paper Table 4 |
| itr_hl_ew_k6 | MaxDD[−24,−12] | decile H−L | K=6 overlapping | paper Table 4 |
| itr_hl_ew_k12 | MaxDD[−24,−12] | decile H−L | K=12 overlapping | paper Table 4 |
| itr_long_h_ew_k1 | MaxDD[−24,−12] | top decile long-only | K=1 | investable leg |
| itr_hl_qnt_ew_k1 | MaxDD[−24,−12] | quintile H−L | K=1 | control |
| itr_cumret_hl_ew_k1 | cumret[−24,−12] | decile loser−winner | K=1 | paper MOM24 control |

## 5. Deviations from the paper (labeled)

- D1 universe: S&P 500 PIT large caps vs all CRSP common stocks.
- D2 weighting: EW only; VW not buildable from repo data.
- D3 prices: price-only closes (no dividends).
- D4 sample: Feb 2017–Oct 2026 (post-2000 only, favorable window).
- D5 eligibility: ≥70% / ≥150 valid days (paper silent).
- D6 costs: gross, 0 bp; short borrow and turnover unmodeled.
- D7 delisting: dropped, not proceeds-reallocated.
- D8 alpha: no eight-factor alpha computed; comparator is the raw
  spread + the MOM24 structural control. t-stats use Newey–West
  standard errors (lag = floor(4·(n/100)^(2/9))), as in the paper.

## 6. Validation (2026-10-24)

Ours (PIT, EW, gross, n = 117) vs paper (CRSP):
k1 H−L +0.70%/mo (tNW 1.33) vs large-cap 1.07%/mo (t = 5.15);
k3 +0.63, k6 +0.62, k12 +0.50%/mo (paper ex-micro 1.03 / 0.95 /
0.82); K-decay k12/k1 = 0.71, exactly the paper's 0.82/1.16;
long-only +1.33%/mo raw (paper long leg 2.36%/mo excess ex-micro);
quintile +0.38%/mo; cumret control +0.12%/mo (paper MOM24 0.83
ex-micro). MaxDD beats cumret by +0.59pp/mo on the identical
window. Subperiods: 2017–19 −0.68%/mo, 2020–22 +1.07%/mo,
2023+ +1.47%/mo. Spread-equity MaxDD −40.54% (peak 2018-06-30 →
trough 2020-03-31; worst month Mar 2020 −15.72%).
Verdict: PARTIAL (structural 3/4 checks). Mechanism replicates;
headline level and significance do not on this short panel.
Full numbers in the strategy file docstring.
