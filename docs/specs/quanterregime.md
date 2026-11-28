# Algorithm Strat Spec — quanterregime (Regime-Aware Factor Portfolio)

Source: Serhat Girgin (Quanter Lab), "Hidden Markov Model Against
the VIX on a Regime-Aware Factor Portfolio" (2026), via
Quantocracy 2026-10-18.
Sandbox file: `research/sandbox/sandbox_strategy_quanterregime.py`
Literature: `docs/literature/web/hmmvix-quanterlab/`

## 1. Universe and data

- PIT S&P 500 members (`data/membership/sp500.csv`) ∩ annual
  fundamentals coverage ∩ `data/taa_prices.csv` panel (~400+
  eligible names per rebalance).
- DEVIATION D2 (data-driven): the paper uses quarterly
  fundamentals; the repo quarterly file cannot support the
  design (330 symbols, ~73 with 2015 income rows, most coverage
  starting ~2016, AAPL absent entirely — Apr 2016 eligibility
  funnel leaves 1 usable name). Factors therefore come from
  `data/fundamentals_pit_annual.csv`: latest fiscal year with
  period-end + 90 days ≤ signal day. Rebalance cadence,
  ranks, and regime machinery remain quarterly as published.
- Validation window: Jan 2015 → Oct 2026 (paper: 2006–2025).

## 2. Signal construction (per quarterly rebalance)

Rebalances: first trading day of Jan/Apr/Jul/Oct; signals use
the prior trading day's close.

Factors (cross-sectional percentile ranks, 0–100):
- momentum = price return from 252 to 21 trading days before
  the signal day (12-1).
- value = fiscal-year net income / market cap (FY shares ×
  signal-day price).
- quality = fiscal-year gross profit / fiscal-year total assets.

Regime (two arms):
- VIX arm: ^VIX close at signal day — <16 calm, ≥25 stressed,
  else choppy.
- HMM arm: 3-state Gaussian HMM (`regime_models.fit_gaussian_hmm`,
  n_restarts=3) on SPY features [1d, 5d, 20d returns] over the
  trailing 1,500 calendar days, refit each quarter on data up
  to the signal day; `forward_filter` last-day state; labels by
  state moments (calm = max mean-1d/vol, stressed = min mean-1d,
  choppy = remainder).

Regime factor weights (M/Q/V): calm 54/23/23, choppy 20/47/33,
stressed 7/53/40. Composite = weighted sum of percentile ranks.

## 3. Portfolio formation

- Top 30 by composite, equal weight (1/30), fully invested.
- Weights set at the rebalance close, held to the next quarter
  (full reset each rebalance), membership-masked between
  rebalances, `shift(1)` before earning returns.
- Cost: 0.1% × Σ|Δw| at each rebalance (paper's 0.1% per trade),
  deducted from the first return day after the rebalance.

## 4. Mode configs

| Mode | Regime arm | Notes |
|---|---|---|
| qreg_hmm | 3-state Gaussian HMM | paper's lead arm |
| qreg_vix | VIX 16/25 rules | paper's comparison arm |
| qreg_ewctrl | — | daily-rebalanced equal-weight PIT S&P 500 (RSP proxy, D5 — RSP is not in the panel) |

Modes are reported separately, never averaged (the author's own
verdict is that the arms' difference is within luck).

## 5. Validation (2026-10-23)

Ours (Jan 2015 → Oct 2026, net of costs): qreg_hmm 12.06% /
0.67 / −36.97%; qreg_vix 13.58% / 0.72 / −36.97%; control
11.01% / 0.72 / −36.24%. Paper (2006–2025): HMM 11.1% / 0.57 /
~−50%; VIX 10.4% / 0.55 / ~−54%; RSP 9.9% / 0.54 / ~−60%. Both
arms beat the control on CAGR as published; Sharpe edge and arm
ordering do not replicate. Verdict: PARTIAL. Full detail in the
strategy file docstring.
