# Correlation Neglect in Asset Prices — Guo & Wachter (2026)

- Authors: Hongye Guo (HKU) & Jessica A. Wachter (Wharton/NBER), NBER Working Paper 35753, September 2026. https://www.nber.org/papers/w35753
- Upload verified 2026-10-24: `guo_wachter_corrneglect_nber_w35753.pdf` (66 pages, 579,760 bytes, sha256 817d4e0995a0af257d1a5ffb7f1941f59e9300586d518c27d08bad730fe050f2), downloaded from nber.org.
- DISTINCTION: same authors' forecast-agnostic paper is a DIFFERENT paper (sandbox_strategy_fagnostic.py, HONEST NEGATIVE). This paper's mechanism is correlation neglect; the other is Guo (2025) parameter compression (predictor = sum of past four newsy-month returns).

## What was implemented

- Paper Table 8 time-series portfolio: predictor s = mkt_{nr(t)} − expanding mean for repetitive months, −(mkt_{nr(t)} − expanding mean) for newsy months, 0 in third months; weight proportional to s, scaled to 5% monthly strategy volatility (expanding, as of t−1), truncated at ±3. Monthly rebalance.
- Newsy = Jan/Apr/Jul/Oct; repetitive = Feb/May/Aug/Nov; third months excluded.

## Deviations (labeled adaptation, not a CRSP replication)

- Market proxy SPY price returns 1993–2026 vs CRSP VW excess returns 1926+ (extended to 1872 via GFD).
- No risk-free subtraction; 5%-vol scaling uses expanding std of the strategy's own past unscaled returns; first 24 months flat; no transaction costs (paper also gross).

## Correction to the task brief

The brief quoted "0.668%/mo (8.02%/yr) at 5% vol" for this paper. That figure does NOT appear in NBER WP 35753 (verified by full-text search 2026-10-24). Verifiable paper targets: reversal beta −0.277, continuation +0.271, difference t = −4.29, in-sample beta-neutral Sharpe ~0.4, OOS R2 reversal 2.75% / continuation 3.20% / both 5.95%. Do not quote 0.668%/mo.

## Validation (2026-10-24, SPY 1993–2026)

PARTIAL — mechanism replicates in sign, attenuated:

| Check | Ours | Paper |
|---|---|---|
| Reversal beta | −0.192 | −0.277 |
| Continuation beta | +0.122 | +0.271 |
| OOS R2 reversal / continuation / both | +1.50% / +0.52% / −0.14% | 2.75% / 3.20% / 5.95% |
| both_arms | 4.11% CAGR / 0.310 Sharpe / −54.77% MaxDD | ~0.4 Sharpe (in-sample) |

Each arm alone has positive OOS R2; the combined both-arms OOS R2 is slightly negative on the short SPY sample. MaxDD severe given ±3 leverage (1995–1998 grind, −54.77%).
