# Algorithm Strat: Correlation Neglect — Guo & Wachter (2026), NBER WP 35753 (corrneglect)

Source: Guo & Wachter (2026), NBER Working Paper 35753, September 2026.
Literature: `docs/literature/guo_wachter_corrneglect_2026/` (NBER PDF + source.md).
Build: `research/sandbox/sandbox_strategy_corrneglect.py`.
Status: sandbox only. LABELED ADAPTATION (SPY 1993–2026), verdict PARTIAL — mechanism replicates in sign, attenuated; both-arms OOS R2 does not replicate.

## Data

- `data/substack_ohlc.parquet` via `ensure_cache` (SPY daily adjusted closes 1993-01-04–2026-10-23). Monthly returns = month-end close pct changes (price returns; no risk-free subtraction — labeled deviation D2).
- Sample: 405 months, Feb 1993–Oct 2026 (paper: CRSP market 1926+, extended to 1872 via GFD).

## Signals (formation at month-end t−1, held through month t)

- Month kinds: newsy = Jan/Apr/Jul/Oct; repetitive = Feb/May/Aug/Nov; third = Mar/Jun/Sep/Dec (flat).
- nr(t) = most recent newsy-or-repetitive month before t (t−1 for repetitive targets, t−2 for newsy targets).
- Predictor: z = mkt_{nr(t)} − expanding mean of past market returns; s = +z for repetitive t, −z for newsy t, 0 for third months.
- Weight: w = clip(scale × s, −3, +3), scale = 0.05 / expanding std of the strategy's own past unscaled returns (min 24 obs; flat before that). Paper Table 8 rule.

## Modes (one row per mode; modes are never collapsed)

| Mode | Arms | Scaling |
|---|---|---|
| `both_arms` | Both (paper Table 8) | 5% vol, ±3 |
| `reversal_only` | Newsy months only | 5% vol, ±3 |
| `continuation_only` | Repetitive months only | 5% vol, ±3 |
| `sign_both` | Both, sign-only | ±1, no vol scaling |

## Portfolio construction

- Single-market timing overlay: position w_t × SPY for month t; cash otherwise (third months and pre-vol-history months are flat).
- No transaction costs (paper is also gross).

## Costs

- None modelled (gross, as in the paper's Table 8 portfolio).

## Validation (2026-10-24, SPY 1993–2026)

| Check | Ours | Paper (CRSP 1926+) |
|---|---|---|
| Reversal beta (newsy targets) | −0.192 (n=135) | −0.277 |
| Continuation beta (repetitive) | +0.122 (n=134) | +0.271 |
| OOS R2 reversal-only | +1.50% | 2.75% |
| OOS R2 continuation-only | +0.52% | 3.20% |
| OOS R2 both arms | −0.14% | 5.95% |
| both_arms Sharpe | 0.310 | ~0.4 (in-sample, beta-neutral) |

Verdict PARTIAL: both arm betas replicate in sign but attenuated (~45–70% of paper magnitude); each arm alone has positive OOS R2, but the combined both-arms OOS R2 is slightly negative on the short SPY sample (the paper's 5.95% is on 1926+ CRSP). MaxDD is severe (−54.77%, 1995–1998 grind) given the ±3 leverage.

## Correction to the task brief

The brief quoted "0.668%/mo (8.02%/yr) at 5% vol" for this paper. Full-text search of NBER WP 35753 finds NO such figure: the paper reports the Table 8 weight rule, the ~0.4 in-sample beta-neutral Sharpe, and the OOS R2s — but no 0.668%/mo mean return. Do not quote it as a paper headline.

## Distinction from fagnostic

Same authors, different paper. `sandbox_strategy_fagnostic.py` implements Guo & Wachter's forecast-agnostic meta-analysis of 46 rules built on Guo (2025) "parameter compression" (predictor = sum of the past FOUR newsy-month returns; HONEST NEGATIVE). This build uses only the single most recent newsy/repetitive month and the correlation-neglect mechanism. The two mechanisms operate side by side (paper Table 3).

## Results

| Mode | CAGR | Sharpe | MaxDD |
|---|---|---|---|
| both_arms | 4.11% | 0.310 | −54.77% |
| reversal_only | 0.86% | 0.128 | −59.38% |
| continuation_only | 3.53% | 0.294 | −41.59% |
| sign_both | 0.89% | 0.133 | −45.36% |

## Drawdown anatomy (observed)

- 1995-02 → 1998-07, −54.77%: grinding drawdown; worst months Jul 1997 −21.64%, Jan 1997 −18.54%, Aug 1997 −15.54% — levered positions on large predictor months that misfired.
- Jan 2009 −17.46% in one month: reversal arm short into the post-GFC rebound.
