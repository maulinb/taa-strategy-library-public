# Algorithm Strat Spec — qconn (Quantile Connectedness Portfolios)

Source: Konoka Hamada, Yuichiro Hamada & Shigeyuki Hamori, "Quantile
Connectedness and Downside Risk in Portfolio Construction", Journal of
Risk and Financial Management 19(7), 2026, article 490.
DOI 10.3390/jrfm19070490 (open access).
Sandbox file: `research/sandbox/sandbox_strategy_qconn.py`
Literature: `docs/literature/hamada_hamada_hamori_quantile_connectedness_2026.pdf`

## 1. Universe and data

- 8 Select Sector SPDR ETFs: XLE, XLI, XLY, XLP, XLV, XLF, XLK, XLU.
- Daily adjusted closes (total-return basis); repo uses
  `data/sector_etf_prices_11.parquet` (Yahoo auto_adjust=True), subset
  to the 8 tickers.
- Estimation uses daily LOG returns; portfolio performance uses daily
  SIMPLE returns compounded from the same closes.
- Sample: 2000-01-01 onward (paper window holding months 2001-01..2025-12).

## 2. Signal construction (per month-end t)

1. Take the trailing W = 250 daily log returns ending at month-end t.
2. Estimate QVAR(1) at quantile tau: for each sector i, quantile
   regression of r_{i,s} on (1, r_{1,s-1}, ..., r_{8,s-1}) at tau.
   Use statsmodels QuantReg; coefficient matrix A (8x8) = slope block.
3. Residuals e_{i,s}; Sigma = sample covariance of demeaned residuals
   over the window (D2 deviation: paper does not state its covariance
   choice; this is the standard feasible one).
4. MA matrices: Psi_0 = I, Psi_h = A^h, h = 1..9 (HORIZON H = 10).
5. Generalized FEVD (Pesaran-Shin / Diebold-Yilmaz at quantile tau):
   theta_{ij} = sigma_{jj}^{-1} * sum_{h=0}^{H-1} (e_i' Psi_h Sigma e_j)^2
                / sum_{h=0}^{H-1} (e_i' Psi_h Sigma Psi_h' e_i)
6. Row-normalize: theta_tilde_{ij} = theta_{ij} / sum_j theta_{ij}.
7. TO_i = sum_{j != i} theta_tilde_{ji}; FROM_i = sum_{j != i} theta_tilde_{ij};
   NET_i = TO_i - FROM_i (net shock transmitter if positive).
8. Cutoff = 75th cross-sectional percentile of NET (linear
   interpolation; with 8 sectors selects exactly the top-2 NET
   sectors absent ties).
9. Raw weights: w_i = omega_L if NET_i > cutoff else omega_H = 1.0.
   Normalize: w_i = w_i / sum_j w_j.

## 3. Portfolio formation

- Weights set at month-end t are applied to the daily returns of
  month t+1 (strictly out-of-sample; one-month holding).
- Long-only, fully invested by construction.
- No costs in the headline table; turnover reported per rebalance as
  0.5 * sum |w_new - w_old| (one-way).

## 4. Mode configs

| mode | tau | omega_L | role |
|---|---|---|---|
| qconn_q05 | 0.05 | 0.2 | headline: lower-tail crisis hedge |
| qconn_q50 | 0.50 | 0.2 | median: stability / lowest turnover |
| qconn_q95 | 0.95 | 0.2 | upper-tail: documented weak |
| qconn_q10 | 0.10 | 0.2 | control |
| qconn_q90 | 0.90 | 0.2 | control |
| qconn_q05_wl03 | 0.05 | 0.3 | robustness (paper App. B) |
| qconn_q05_wl04 | 0.05 | 0.4 | robustness (paper App. B) |
| qconn_ew | — | — | benchmark: equal weight, CONSTANT weights (buy-and-hold, never rebalanced), per the paper |

## 5. Published validation targets (paper Table 1)

| mode | ann ret | ann vol | Sharpe (RF=0) | MaxDD | turnover |
|---|---|---|---|---|---|
| qconn_q05 | 4.44% | 17.99% | 0.2468 | 57.62% | 4.52% |
| qconn_q10 | 4.27% | 17.81% | 0.2400 | 58.46% | 3.13% |
| qconn_q50 | 4.55% | 17.78% | 0.2561 | 59.16% | 1.23% |
| qconn_q90 | 4.45% | 17.85% | 0.2492 | 58.64% | 2.71% |
| qconn_q95 | 4.17% | 17.89% | 0.2330 | 60.13% | 3.83% |
| qconn_ew | 4.51% | 18.06% | 0.2499 | 59.36% | N/A |

Relative claims: Q05 smallest MaxDD; Q50 highest Sharpe + lowest
turnover; Q95 weakest. Sharpe = annRet/annVol (no RF subtraction);
Calmar = annRet/MaxDD; ES(5%) = mean daily return below the 5% VaR;
paper's Sortino = daily mean / daily downside deviation (unannualized).

## 6. Known deviations (labeled in the sandbox file)

- D1: repo cache extends past Dec 2025; validation compares the
  2001-01..2025-12 paper window, extension reported separately.
- D2: residual covariance = sample covariance of QR residuals.
- D3: 8-sector upper-quartile cutoff = top-2 transmitters.
- D4: turnover = one-way 0.5*sum|dW| averaged over rebalances.
- D5: Yahoo current-vintage adjusted closes (vintage drift vs paper).
- D6: no transaction costs, as in the paper's headline table.

## 7. Complexity notes

- Per month-end: 8 QuantReg fits per tau (~0.02 s each) + 8x8 GFEVD.
  Full 5-tau grid over 2001-2025 ≈ 12k fits ≈ 4-5 min single-threaded.
- Deterministic given data (QuantReg interior-point is deterministic
  up to solver tolerance).
- Numerical caveat (D7): statsmodels QuantReg hits its 1000-iteration
  limit on a minority of window x quantile fits at extreme quantiles.
  Coefficients are still returned and structural results replicate;
  raise max_iter or warm-start for production use.

## 8. Validation outcome (2026-10-23) — PARTIAL

Paper window 2001-01-02..2025-12-31, monthly OOS, gross, RF=0 Sharpe:

| mode | ours ret/vol/Sharpe/MaxDD/turn | paper ret/vol/Sharpe/MaxDD/turn |
|---|---|---|
| q05 | 10.57 / 18.09 / 0.5842 / -51.04 / 8.02% | 4.44 / 17.99 / 0.2468 / -57.62 / 4.52% |
| q10 | 10.35 / 18.03 / 0.5740 / -51.98 / 4.68% | 4.27 / 17.81 / 0.2400 / -58.46 / 3.13% |
| q50 | 10.50 / 17.90 / 0.5867 / -51.37 / 2.42% | 4.55 / 17.78 / 0.2561 / -59.16 / 1.23% |
| q90 | 10.35 / 18.00 / 0.5752 / -52.45 / 4.56% | 4.45 / 17.85 / 0.2492 / -58.64 / 2.71% |
| q95 | 10.51 / 17.88 / 0.5876 / -52.05 / 6.09% | 4.17 / 17.89 / 0.2330 / -60.13 / 3.83% |
| ew  | 10.38 / 18.11 / 0.5730 / -52.20 / 0.00% | 4.51 / 18.06 / 0.2499 / -59.36 / N/A |

Replicates: vol (~0.2pp), ES(5%) (-2.7 vs -2.8%/d), turnover ranking
and magnitude, headline relative claims (Q05 smallest MaxDD;
Q50 lowest turnover). Does NOT replicate: absolute return level
(~10.5% vs ~4.4% — a ~6pp/yr gap not explained by arithmetic/CAGR/
log accounting on total-return data; most likely a data/accounting
error on the paper's side — unadjusted closes + log compounding
gets EW to 5.79%, still 1.3pp above their 4.51%). Sharpe ranking is
noise-level in both samples (ours 0.574-0.588; paper 0.233-0.256).
Grade: PARTIAL (structural). Promotion: Maulin's call, as a labeled
structural build.
