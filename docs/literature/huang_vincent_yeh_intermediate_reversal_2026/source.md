# Source: Huang, Vincent & Yeh, "Intermediate-Term Reversal" (SSRN 7442431)

- **Paper:** Guan-Ying Huang (National Chung Cheng University),
  Kendro Vincent (National Chengchi University, corresponding author),
  Zong-Wei Yeh (National Chung Cheng University),
  "Intermediate-Term Reversal", SSRN 7442431, 52 pp.
  Preprint, not peer reviewed. https://ssrn.com/abstract=7442431
- **Uploaded PDF verified 2026-10-24:** 52 pages, 627,639 bytes,
  md5 9a216c488fea0b01f4bd964476baca33, text extracts cleanly
  (pdftotext, 4,230 lines). Saved here as
  `huang_vincent_yeh_intermediate_reversal_2026.pdf` (byte-identical
  copy of `~/workspace/user/files/ssrn-7442431.pdf`).
  **Promotion note (standing rule, Oct 24, 2026):** on promotion to
  main, this PDF must be checked in to this folder on main — not left
  only in the sandbox working tree or the upload folder.

## Claims ledger (from the full text, not just the abstract)

1. **Thesis:** long-term reversal looks fragile because it is measured
   on endpoint cumulative returns. The overreaction is an *episode in
   the price path*, so rank on maximum drawdown (deepest peak-to-trough
   decline) instead of cumulative return.
2. **Signal (paper eq. 1, §2):** MaxDD[t] over window [t−p, t−q] from
   CRSP daily prices (split/dividend-adjusted, reconstructed from
   daily returns):
   MaxDD = max over τ in window of (HWM_τ − P_τ)/HWM_τ,
   HWM_τ = max price from window start through τ. Headline window
   **MaxDD[−24, −12]**: 24 to 12 months before formation, i.e. the
   most recent 12 months are SKIPPED so the measure is not confounded
   by intermediate momentum.
3. **Sorts (§2):** at each month-end, US common stocks (NYSE/AMEX/
   NASDAQ) sorted into deciles ascending on MaxDD; "losers" = top
   decile (deepest drawdown). Equal- and value-weighted legs (VW by
   market cap in the month prior to return measurement). Baseline
   holding K = 1 month (monthly rebalance); Table 4 also K = 3, 6, 12
   with overlapping portfolios (Jegadeesh–Titman style, but cohorts
   are NOT rebalanced monthly to equal weight). Micro-caps excluded
   (below NYSE bottom-20% market cap, Fama–French 2008); "large-cap"
   universe = above NYSE median market cap. Delisted stocks: sold,
   proceeds allocated proportionally to the rest of the leg.
4. **Sample:** CRSP July 1963 – December 2024; return series from
   July 1968 (longest window needs 5 years of prior data).
   Eight-factor alpha = FF5 + momentum + short-term reversal +
   long-term reversal factors (Kenneth French library).
5. **Headline numbers (Tables 1–2, §3.1, monthly-rebalanced H−L):**
   - EW, ex-micro: **1.16%/month (t = 5.51)**, 8-factor alpha
     **0.87%/month**; top-decile (long) leg 2.36%/month excess,
     2nd decile 0.86%/month (monotone except the shallow-drawdown
     bottom decile at 1.20%/month).
   - EW, large-cap: **1.07%/month (t = 5.15)**, alpha **0.87%/month**.
   - VW, ex-micro: 0.72%/month (t = 2.84), alpha 0.61%/month.
   - VW, large-cap: 0.82%/month (t = 3.44), alpha 0.83%/month.
   - BH-adjusted (17-window search) t-stats for [−24,−12]: EW
     ex-micro return t = 4.99, alpha t = 4.26; large-cap 4.59 / 5.02.
6. **Holding periods (Table 4, EW ex-micro H−L):** K = 3: 1.03%/month
   (t = 5.24), alpha 0.72%; K = 6: 0.95% (t = 5.11), alpha 0.80%;
   K = 12: 0.82% (t = 4.87), alpha 0.64%. VW ex-micro: 0.64 / 0.60 /
   0.57%/month. Large-cap annual: 0.69%/month, alpha 0.69%
   (t = 4.45). Premium decays slowly — correction unfolds gradually.
7. **Subperiods (Table 3, EW ex-micro H−L):** pre-2000 0.79%/month
   (t = 3.14), alpha 0.50%; post-2000 **1.63%/month (t = 4.77)**,
   alpha 1.36%. Premium strengthens after 2000, unlike momentum
   (pre-2000 1.10% → post-2000 −0.51%).
8. **Controls on the identical [−24,−12] window:** cumulative-return
   sort (MOM24) loser-minus-winner = 0.83%/month EW ex-micro
   (t = 4.44) but only 0.39%/month VW (n.s.) and ~0 large-cap alpha —
   the path information, not the window, drives the result.
   Classic 5-to-1-year LTR: 1.10%/month EW ex-micro (t = 5.83),
   alpha 0.73%, but VW 0.26% (n.s.) and large-cap alpha 0.06%
   (t = 0.60). Momentum (12-1): 0.39%/month EW ex-micro (t = 1.45),
   alpha −0.45%/month.
9. **Robustness (§3.2–3.3, §4):** EW premium positive at all 17
   horizons; VW premium concentrates in windows ≥ 2 years that skip
   the most recent year; fades at [−48,−12] / [−60,−12] after BH
   correction. Survives within every momentum quintile and every
   quintile of profitability/valuation/leverage/accruals, and with
   20 lagged characteristics in Fama–MacBeth regressions.
   Concentrates in costly-to-arbitrage stocks (holding-cost channel).
10. **Costs:** no explicit transaction-cost haircut is applied to the
    headline numbers. The paper motivates the micro-cap exclusion and
    the no-monthly-rebalancing choice as cost avoidance, and notes
    the premium survives among large caps where trading costs are
    lowest — but headline spreads are gross.

## What was extracted

Full text read via pdftotext (all 52 pages): abstract, §§1–2
(construction), §3.1–3.2 (Tables 1–4 numbers above), §3.3
(Fama–MacBeth), §4 (arbitrage-cost mechanism), tables/appendix
captions. No Sharpe ratio is reported for the H−L spread in the
paper (headline metric is mean monthly spread + t-stat + alpha);
no minimum-data/eligibility rule for the MaxDD window is stated.

## Build notes (sandbox adaptation — see strategy file docstring)

- Sandbox file: `research/sandbox/sandbox_strategy_intermediatereversal.py`
- Spec: `docs/specs/intermediatereversal.md`
- The repo has no CRSP panel. The build runs the paper's exact
  MaxDD[−24,−12] decile construction on the repo's S&P 500 PIT panel
  (`data/sp500_ohlcv.parquet` daily closes + `data/membership/sp500.csv`),
  which by construction approximates the paper's LARGE-CAP universe
  (above NYSE median) — so the closest published comparator is the
  large-cap EW spread (1.07%/month, alpha 0.87%/month), not the
  1.16% ex-micro headline. Value weighting is NOT built (panel has
  no shares-outstanding/market-cap series). Price-only closes (no
  dividends). Post-2000-only window (panel starts 2015).
