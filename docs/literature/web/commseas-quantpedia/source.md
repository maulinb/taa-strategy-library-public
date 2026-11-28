# Trader's Guide to Front-Running Commodity Seasonality — source record

- **Post:** https://quantpedia.com/traders-guide-to-front-running-commodity-seasonality/
- **Title:** "Trader's Guide to Front-Running Commodity Seasonality"
- **Author:** Cyril Dujava, Quant Analyst, Quantpedia
- **Published:** December 2024
- **Captured:** 2026-10-18

## What the page claims

- **Universe:** 4 commodity sector ETFs — DBA (Invesco DB Agriculture), DBB (Base Metals), DBE (Energy), DBP (Precious Metals). Data Jan 2007 → Jun 2024 (daily, Yahoo Finance originally; page now recommends EODHD).
- **Hypothesis H0 (Model 1, naive):** month X's performance is predicted by month X-12. At end of January, rank each sector's prior-year February return against its own last 12 monthly returns; long 25% each at/above 50th percentile, short 25% each below; hold through February. Net −100%…+100%. Time-series (not cross-sectional) seasonality.
- **Hypothesis H1 (Model 2, front-run):** month X's performance is predicted by month X-11. At end of January, use March-of-prior-year return (same ranking/holding); i.e. buy end-Jan, hold through Feb, front-running the March seasonality by one month, as sophisticated players do.
- **Addendum I (correlation filter):** take Model 2 positions only when short-term correlation < long-term correlation across the 4 ETFs (mean 20-day pairwise < mean 250-day pairwise); else cash. Rationale: seasonality signal is cleaner when dispersion is high.
- **Published metrics (2007 → 2024-06):**

  | | CAR p.a. | Vol p.a. | Sharpe | MaxDD |
  |---|---|---|---|---|
  | Model 1 (naive) | −4.54% | 11.26% | −0.40 | −60.26% |
  | Model 2 (front-run) | 6.71% | 12.10% | 0.55 | −20.43% |
  | Model 2 + corr filter | 7.62% | 9.43% | 0.81 | −11.98% |

  (Sharpe = CAR/vol, no risk-free subtraction.)
- **Interpretation:** naive seasonality loses because the crowd front-runs it (seasonality reversal); shifting the signal one month early captures the front-running flow. Low short-term correlation = high dispersion = easier to distinguish the seasonal signal from noise.

## Our replication

- Sandbox: research/sandbox/sandbox_strategy_commseas.py
  - `commseas_frontrun` (Model 2), `commseas_frontrun_corr` (Model 2 + corr filter), `commseas_naive` (Model 1, negative control)
- Monthly signals, T+1, 0.1%/trade, 1%/yr short borrow, cash 0%. Sharpe = ann mean/vol (paper convention).
- Measured (paper window, 2008-02 → 2024-06 — strict 12-month warmup; ETFs start 2007-01-05):

  | Mode | CAGR | Sharpe | MaxDD | Published |
  |---|---|---|---|---|
  | commseas_naive | −4.64% | −0.30 | −63.20% | −4.54% / −0.40 / −60.26% |
  | commseas_frontrun | 1.86% | 0.21 | −30.30% | 6.71% / 0.55 / −20.43% |
  | commseas_frontrun_corr | 4.44% | 0.50 | −22.86% | 7.62% / 0.81 / −11.98% |

- **Verdict: PARTIAL replication.** The naive leg validates near-exactly; all three qualitative claims replicate (front-run > naive; corr filter improves the front-run leg on return, Sharpe and MaxDD). Front-run levels fall short: ~1.5–1.8pp explained by our costs (paper discloses none; no-cost rerun: frontrun 3.64%/0.35, corr 5.70%/0.63), plus their Jan-2007 start implying an undisclosed partial-window warmup (no-cost + partial warmup: frontrun 4.11%/0.39, corr 5.99%/0.66), plus undisclosed cash treatment (corr book in cash ~55% of days) and data vendor (EODHD vs Yahoo-adjusted). Residual gap unattributable — no code published; not fudged.
- Rule ambiguities resolved during build: (1) X-11/X-12 lags are relative to the *holding* month M+1, so signal = M−10 (front-run) / M−11 (naive) months before month-end M; (2) percentile = 100·mean(last-12 ≤ signal), ≥50th → long (matches the page's 10/12 = 83% example); (3) correlation = mean pairwise on simple daily returns, strict < comparison; (4) signal month lies inside the ranking window — PIT-safe, matches the page text.
- Bugs caught during validation: DateOffset day-of-month preservation silently skipped ~25% of signal months (fixed with MonthEnd(0) snap); union-calendar holiday NaNs poisoned the correlation filter (fixed with dropna(how="all") on the 4-ticker panel).
