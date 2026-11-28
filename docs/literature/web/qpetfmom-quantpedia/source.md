# Quantpedia — "Refining ETF Asset Momentum Strategy" — source record

- **Post:** https://quantpedia.com/refining-etf-asset-momentum-strategy/
- **Title:** "Refining ETF Asset Momentum Strategy"
- **Author:** Margaréta Pauchlyová, Quant Analyst, Quantpedia
- **Published:** December 2024
- **Captured:** 2026-10-18

## What the page claims

- Universe: 13 ETFs from Yahoo Finance adjusted closes — SPY, IWM, EFA, EEM,
  IYR, QQQ (stocks); LQD, IEF, TIP (bonds); GLD, USO, DBC (commodities);
  FXE (currency). Dataset 2006-04-10 → 2023-02-28. Benchmark: equally
  weighted portfolio of the 13 ETFs.
- Step 1 (simple momentum): 1- to 12-month momentum ranks, equal weights,
  monthly rebalance, "accounting for shorting costs". Plain long-short
  momentum UNDERPERFORMS the benchmark (lower Sharpe and Calmar).
- Step 2 (correlation filter): ratio of 20-day to 250-day mean pairwise
  correlation among the ETFs. If short-term > long-term, momentum is
  applied; the filter "has a limited impact on the long leg" but
  "reliably separates" good vs bad periods for the SHORT leg.
- Step 3 (number of assets): for the long leg, 3–6 ETFs is most stable;
  they pick 4 ("the top tercile of the investment universe"). For the
  short leg, 1–3 ETFs is best; they pick a single ETF.
- Step 4 (weighting): the momentum score is "the average of the 3, 6, 9,
  and 12-month momentum periods" ("industry standard" four timeframes).
  Final strategy: long the 4 top-ranked ETFs at 100% gross, selectively
  short 1 worst ETF at 30% weight when the correlation filter fires.
  The 30% weight "minimizes risk while effectively hedging during
  unfavorable market conditions" and "aligns with prior findings and
  literature highlighting the benefits of reduced short exposure."
- **Table 10 (final strategy, 30% short leg, 2006-04 → 2023-02):
  CAR 9.36%, vol 14.25%, MaxDD −27.37%, Sharpe 0.66.** It beats both the
  long-only momentum leg and the benchmark on Sharpe and Calmar.
- Prior work it builds on: Du & Vojtko (2023) on country/asset ETF
  momentum robustness; Vojtko & Pauchlyová (2024) on intra-market
  correlation for commodity momentum; Beluská & Vojtko (2024) on ETF
  sector momentum selective shorting (5%–30% short weights applied only
  in negative trends).

## Rule ambiguities we resolved (see sandbox file docstring A1–A5)

1. "Average of 3/6/9/12-month momentum periods" vs "momentum rankings":
   we average the RETURNS, then rank once.
2. Warmup: no pre-2006-04 data in our panel → our live start is ~2007-04
   (paper reports from 2006-04).
3. Correlation inputs: daily simple returns of all 13 ETFs; mean of the
   78 off-diagonal pairwise correlations; fire when 20d > 250d.
4. Execution: T+1 next-close (unstated in the post).
5. Costs: 1%/yr short-borrow on the short leg + 0.1%/trade (our stated
   assumptions; the post only says it accounts for shorting costs).

## Our replication

- Sandbox: research/sandbox/sandbox_strategy_qpetfmom.py
- Smoke run 2026-10-18, paper-window slice (2007-05-01 → 2023-02-28):
  - qpetfmom_hedge: CAGR **8.98%** / vol **15.89%** / Sharpe **0.62** /
    MaxDD **−33.62%** (short on in 102/235 signals, 43%)
  - qpetfmom_longonly: CAGR **7.54%** / vol **14.75%** / Sharpe **0.57** /
    MaxDD **−37.53%**
- Verdict: VALIDATED with documented gaps. CAGR within 0.4pp, Sharpe
  within 0.04 of the published 9.36% / 0.66; vol ~1.6pp hotter,
  MaxDD ~6pp deeper (−33.62% vs −27.37%, trough 2008-11-04). The
  directional claims replicate: the hedge beats long-only by
  ~+1.4pp CAGR, and the filter visibly widens in stress
  (20d 0.33–0.51 vs 250d 0.22–0.35 in late 2008).
