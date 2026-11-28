# Correlation-Aware HQM Selection (corrselect) — builder-grade spec

Status: sandbox only, original research (Maulin's ideas, Oct 24, 2026).
NOT a paper replication. No result here is attributable to any paper.

## Baseline being attacked

`strategy_hqm.py` at root (promoted Oct 24, 2026), mode `hqm_base`:
PIT S&P 500, 2000+ window, 11.01% CAGR / 0.51 Sharpe / −58.83% MaxDD,
0.1% one-way slippage. Weakness: the top 8 by momentum score
concentrate in one factor cohort and fall together.

## Signal (identical to hqm_base for all modes)

- Universe: PIT S&P 500 membership at the signal date, from
  `data/membership/sp500.csv`, intersected with columns of
  `data/taa_prices.csv` (builder `data/pull_taa_prices.py`).
- Signal dates: calendar month-end dates that are themselves trading
  days in the panel (a month whose month-end falls on a weekend/holiday
  gets no signal). This is hqm's actual rule, documented at promotion.
- Score: for each candidate, percentile rank (0–100) within candidates
  on 21/63/126/252 trading-day returns. Price at a lag point = last
  valid close at or before the lag point, looking back at most 5
  trading days (PIT-clean: all data ≤ the lag date). Gate: drop any
  stock below the 25th percentile on ANY horizon. Score = mean
  percentile across the four horizons, descending.
- Execution: daily post-decision weight engine copied from hqm.
  Weights set at the signal date earn returns from the next trading
  day. Slippage 0.1% one-way on traded notional at each signal.
  No regime overlay (hqm_regime is not part of this experiment).

## Correlation input (all modes except corrpen_l0)

- Trailing 252 trading days of daily returns ending AT the signal
  date: window `[loc−251, loc]` in panel coordinates. Pearson
  correlation. Columns with < 126 valid daily returns in the window
  are dropped from the correlation step. Missing pairwise values are
  filled with 0.0 (stated convention, not a data fill).
- No look-ahead: correlations, ranks, membership, and cluster
  assignments all use data with timestamps ≤ the signal date only.
  No full-sample or same-month correlation is used anywhere.

## Mode: corrpen (correlation-penalized greedy selection)

Modes: `corrpen_l0`, `corrpen_l25`, `corrpen_l50`, `corrpen_l100`.

- First pick = highest HQM score.
- Each subsequent pick maximises: adjusted score = HQM percentile
  score (0–100 points) − λ × mean correlation to the names already
  selected. λ units: percentile points per unit correlation.
  λ = 0 → hqm_base picks exactly (replication check).
  λ = 25: a candidate correlated 0.80 with the selected set loses
  20 points. λ = 50: loses 40 points. λ = 100: loses 80 points.
- Top 8, each at 1/8 weight, cash 0 (corrpen always fills all 8
  unless fewer than 8 stocks pass the gate, in which case the
  remainder is cash at 1/8 per unfilled slot).

## Mode: corrclust (correlation-cluster ranking)

Modes: `corrclust_c50`, `corrclust_c70`.

- Greedy grouping, in descending HQM-score order. A candidate joins
  the existing cluster with the highest average correlation to its
  members if that average ≥ threshold, else starts a new cluster.
  - `corrclust_c50`: threshold corr ≥ 0.50 (suffix = distance
    threshold 1 − 0.50 = 0.50).
  - `corrclust_c70`: threshold corr ≥ 0.30 (suffix = distance
    threshold 1 − 0.30 = 0.70; broader clusters).
- Picks = best-scoring name of each cluster, clusters ordered by
  best score, up to 8 names. Each pick occupies one of 8 equal
  slots at 1/8 weight. If fewer than 8 clusters exist, the
  remainder is held in cash — picks are NOT grossed up to 1/n.
  No sector labels are used; clusters are return-behaviour groups
  only.

## Validation

Window and stats convention: equity sliced to ≥ 2000-01-01 and
renormalized (the slice rule used at hqm's promotion to reproduce
hqm_base 11.01% / 0.51 / −58.83% exactly). CAGR by calendar years,
Sharpe = mean/std × √252, MaxDD from the equity curve.
Diagnostics per mode: mean one-way turnover per signal, and mean
pairwise trailing correlation of holdings (averaged over signals).

| Mode | CAGR | Sharpe | MaxDD | Turnover | Holding corr |
|---|---|---|---|---|---|
| corrpen_l0 (baseline) | 11.01% | 0.51 | −58.83% | 0.522 | 0.311 |
| corrpen_l25 | 12.11% | 0.56 | −58.98% | 0.513 | 0.253 |
| corrpen_l50 | 10.65% | 0.52 | −59.91% | 0.508 | 0.219 |
| corrpen_l100 | 10.29% | 0.52 | −57.48% | 0.498 | 0.176 |
| corrclust_c50 | 9.32% | 0.48 | −52.59% | 0.521 | 0.244 |
| corrclust_c70 | 10.48% | 0.59 | −41.99% | 0.469 | 0.157 |

Baseline for comparison: hqm_base 11.01% / 0.51 / −58.83%.
corrpen_l0 reproduces hqm_base exactly on the 2000+ slice, which
validates the engine copy. Full-window (1981–2026) figures are in
the strategy file's `__main__` output; the 2000+ window is the
comparable one.

## Tuning caveat

λ and cluster thresholds are a small a-priori grid, but they were
still selected on the same 2000+ window they are evaluated on.
No mode here is out-of-sample validated. The untuned comparison is
corrpen_l0 (= hqm_base). A mode winning only at one tuned λ or
threshold and losing at its neighbours is a tuning artefact.

## Verdict

- corrpen does NOT solve the drawdown problem: holding correlation
  falls monotonically with λ (0.311 → 0.176) yet MaxDD is flat or
  worse until λ=100 (−57.48% for a 0.72pp CAGR cost). Lower average
  holding correlation is not, by itself, drawdown protection.
- corrclust_c70 DOES cut drawdown: −41.99% vs −58.83% baseline,
  CAGR 10.48% vs 11.01% (−0.53pp), Sharpe 0.59 vs 0.51. Mechanism:
  GFC-window drawdown −38.18% vs −58.83%, at ~12% average cash
  (7.04 of 8 picks on 2000+ signals); COVID drawdown uncut
  (−41.99% vs −44.46%). Read as a GFC drawdown cut, not
  crash-proofing, and not out-of-sample validated.
- corrpen_l25's CAGR edge (+1.10pp, Sharpe +0.05, no drawdown cut)
  is the most likely tuning artefact in the set.
