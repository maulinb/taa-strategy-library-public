# Source: luram94/momentum_trader (HQM Momentum Scanner)

- URL: https://github.com/luram94/momentum_trader
- Captured: 2026-10-23 (README + repo structure fetched via text fetch;
  repo is public, MIT license)
- Type: GitHub practitioner repo (web source), created 2026-01-18, 62 commits
- Inspired by: Qullamaggie's quantitative momentum trading approach
  (https://qullamaggie.com)

## Claims (from README)

- High Quality Momentum: stocks with strong performance across 1-month,
  3-month, 6-month, and 1-year timeframes ("slow and steady" momentum);
  low-quality momentum = short-term news spikes unlikely to sustain.
- Core scan rules:
  - Percentile rank (0-100) each stock per timeframe.
  - Quality filter: minimum 25th percentile in ALL timeframes.
  - HQM Score = average of the four percentiles.
  - Equal-weight allocation across selected stocks.
- Market regime (Qullamaggie-inspired): QQQ vs SMA10/20/50/200 ->
  Uptrend / Caution / Downtrend; exposure guidance: full size in uptrend,
  reduced in caution, no new longs in downtrend; optional regime-based
  exposure scaling in the backtest.
- Default portfolio: 8 positions; config backtest: weekly rebalance,
  0.1% slippage, 0 commission.
- Scanner filter defaults (opt-in): max SMA10 distance 15%, max RSI 70,
  min avg volume 500k, max ATR% 10, max 3 per sector; min market cap
  mid-cap+ (over $2B).

## NOT published

- No headline backtest performance (no CAGR/Sharpe/MaxDD to replicate).
- No exact regime-mapping formula (Uptrend/Caution/Downtrend definition
  from the four SMAs is described, not specified).
- Universe is FinViz scan (not point-in-time; survivorship not addressed).

## Build derived

- research/sandbox/sandbox_strategy_hqm.py (modes: hqm_base, hqm_regime)
- Spec: docs/specs/hqm.md
