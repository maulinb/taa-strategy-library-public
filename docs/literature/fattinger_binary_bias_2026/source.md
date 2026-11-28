# Source — Binary Bias and Stock Returns

## Citation

Fattinger, Felix, Tobin Hanspal, Borys Koval & Alina Steshkova,
"Binary Bias and Stock Returns", SSRN 7460480, 68 pp.
(Working paper; PDF created 2026-09-14 per pdfTeX metadata.)
Uploaded PDF: `~/workspace/user/files/ssrn-7460480.pdf`
— verified complete: 68 pages, 5,018,340 bytes, text extracts cleanly
(`pdfinfo`/`pdftotext`), md5 `1cc84c6ee67693721d375dcbb87310e8`.
This folder's copy is byte-identical (same md5).

## What the paper claims

- **Signal (Binary Bias Measure, BBM):** prior-month sign imbalance —
  the recency-weighted frequency of positive vs negative daily returns.
- **Headline result:** a strategy buying the lowest-BBM decile and
  selling the highest-BBM decile earns **12.31% p.a. excess return**
  (1.03% per month, t = 7.63), **Sharpe 0.98**, SD 12.57% p.a.,
  Jun 1963 – Dec 2023, value-weighted, NYSE breakpoints
  (Tables 1 & 3). Decile mean excess returns rise monotonically
  0.03% → 1.06% per month from P1 (highest BBM) to P10 (lowest BBM).
- **Risk-adjusted:** alphas 0.83–1.13% per month across CAPM / FF3 /
  FFC / FFCPS / FFCPS+STR / +PEAD+FIN / +SENT / +QMJ / +MISP
  (Table 3); controlling for short-term reversal alone leaves
  0.85% per month — BBM is not just short-term reversal.
- **Mechanism:** investors coarsely categorize daily returns by sign
  and extrapolate the imbalance (binary extrapolation), overpricing
  up-day-dominated stocks and underpricing down-day-dominated ones;
  supported by a lab experiment and German retail-brokerage trades
  (10th→90th percentile BBM raises purchase probability 16%).
- **Robustness:** persists ex-micro-caps (1.02%/mo), NYSE-only
  (1.00%/mo), early sample Jun 1963–Jan 1993 (1.12%/mo) and late
  sample Feb 1993–Dec 2023 (0.93%/mo); weakens without recency
  weighting; peaks at classification cutoff exactly zero; CAR
  accrues over the first 12 trading days (not a bid-ask-bounce
  artifact); tapers after COVID-19.
- **Costs (S&P 500 subsample only, Dec 1992–Dec 2023):** gross
  1.10%/mo (13.20%/yr); turnover ~90–92% per leg per month;
  bid-ask ~0.28–0.30%; net-of-cost alpha 0.46%/mo, **5.52%/yr**
  (t = 3.28). S&P 500 gross decile spread: 1.10%/mo, t = 8.54
  (Table A7) — this is the closest published benchmark for a
  repo-panel (S&P 500-ish) replication.
- **Fama–MacBeth:** one cross-sectional SD decrease in BBM
  (SD = 0.14) predicts +0.28% next-month return; BBM slope
  significant at 1% in all 11 specifications.

## Full construction extracted (paper §2.3, §3.1)

- **Universe:** U.S. common stocks, NYSE/AMEX/Nasdaq, CRSP daily +
  monthly data, Jul 1963 – Dec 2023 (results from Jun 1963).
- **Filters:** end-of-month price ≥ $1; ≥ 15 daily return
  observations in the formation month.
- **BBM formula (eq. 1–2):** BBM(i,t) = Σ_j w̃(i,j) · I(r(i,j)),
  I = −1 if r < 0, 0 if r = 0, +1 if r > 0, over the M(i,t) trading
  days of formation month t; w̃(i,j) = w(i,j) / Σ_j w(i,j) with
  w(·,j) = exp[δ(j−1)], **δ ≈ 0.13** (Da, Huang & Jin 2021 estimate),
  most recent day largest weight. BBM ∈ [−1, +1].
- **Sorting:** monthly, NYSE breakpoints, deciles; P1 = highest BBM,
  P10 = lowest BBM. Strategy = long P10 / short P1.
- **Weighting:** value-weighted by market capitalization.
- **Holding:** one month, monthly rebalance. Winsorized 0.5%/99.5%;
  delisting-adjusted (Shumway 1997; Beaver, McNichols & Price 2007);
  t-stats Newey–West, 6 lags.
- **What was NOT disclosed / not needed:** no separate turnover
  model beyond Table A7; no explicit T+0/T+1 execution statement
  (monthly portfolio returns are month-end to month-end).

## What was built from it (sandbox, not promoted)

`research/sandbox/sandbox_strategy_binarybias.py` — BBM exactly as
above (δ = 0.13, sign indicator, 1-month formation, monthly
rebalance, 1-month hold, decile long-short + long-only + a
no-recency-weighting diagnostic mode), adapted to the repo's
S&P 500 daily OHLCV panel (see the file docstring for the three
labeled deviations: equal-weighting instead of value-weighting —
no share counts in the panel; full-panel instead of NYSE
breakpoints; 2015–2026 window instead of 1963–2023).
Spec: `docs/specs/binarybias.md`.

## Promotion note (Oct 24, 2026 standing rule)

On promotion to main, this PDF must be checked into this exact
folder on main — not left only in the sandbox working tree or the
upload folder. Parent to verify this path is committed at
promotion time:
`docs/literature/fattinger_binary_bias_2026/fattinger_hanspal_koval_steshkova_binary_bias_ssrn7460480.pdf`
