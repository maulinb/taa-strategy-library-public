# Source capture — karthikcyadav98, "Cross-asset trend following — backtest" (xassetmultiscale)

- **Source:** karthikcyadav98, "Cross-asset trend following — backtest"
  (GitHub repo: cross-asset time-series momentum with inverse-vol
  sizing and a portfolio vol target; live Rs 1,00,000 paper book,
  long-only, no leverage — per the repo description, though the
  backtest itself is long/short by signal sign).
- **URL:** https://github.com/karthikcyadav98/trend-following-paper
- **Captured:** 2026-10-26 (repo cloned read-only; commit
  fdb491e36d3372d15314134530663e2db75b712b, "research: cycle
  2026-10-26"). No PDF version exists — the source is the README
  plus code. Key files copied into this folder: `README.md`,
  `run.py`, `strategy.py`, `backtest.py`, `data.py`,
  `robustness.py`, `output/returns.csv`, `output/weights.csv`.
- **Surfaced via:** Community lane (GitHub quant-finance repos),
  Oct 26, 2026; repo last updated Oct 26, 2026.

## Rule (complete, from `trend/strategy.py` + `trend/backtest.py` +
`trend/data.py` + `run.py`)

- Universe: 15 ETFs in five sleeves — equity SPY, QQQ, EFA, EEM;
  rates TLT, IEF; commodity GLD, SLV, DBC, USO; FX UUP, FXE, FXY;
  crypto BTC-USD, ETH-USD. Daily adjusted closes (yfinance
  `auto_adjust=True`), start 2005-01-01. Assets enter as their
  history begins (BTC 2014, ETH 2017) rather than being backfilled.
- Signal (default `multiscale`): mean of sign(63/126/252-day returns),
  values in {-1, -1/3, +1/3, +1}. Other signals in the same file:
  `tsmom` (sign of 252-day return), `ma` (+1 when price above its
  200-day MA), `breakout` (Donchian 100-day: +1 at new highs, -1 at
  new lows, hold between).
- Sizing: position = signal x (20% / trailing 60-day EWMA vol),
  divided by the live-asset count (equal risk budget), clipped to
  +/-25% per asset, gross exposure capped at 3x.
- Portfolio vol target: book rescaled so trailing realised vol
  tracks 12% (scale from the previous day's weights, 60-day EWMA,
  clipped at 2x).
- Execution: signals computed at close t earn the return of t+1
  (single `shift(1)`). Monthly rebalance (last trading day of the
  month); hold in between. Costs: 5bp per unit of turnover, charged
  the day after the turnover.
- Crypto trades weekends: the source snaps everything to the
  exchange calendar (rows where any non-crypto ticker has data) so
  sqrt(252) annualisation stays valid; a Monday crypto return then
  includes the weekend move.

## Published numbers

README.md, 2005-05 → 2026-07, 5bp, monthly rebalance, multiscale:

- Trend 10.8% CAGR / 12.5% vol / 0.86 Sharpe / -18.9% MaxDD /
  0.57 Calmar / 59.6% monthly win rate.
- SPY 11.2% / 19.0% / 0.59 / -55.2% / 0.20 / 67.1%.
- 60/40 8.5% / 11.0% / 0.78 / -31.4% / 0.27 / 68.6%.
- Robustness: Sharpe 0.47–0.89 across all 24 signal/rebalance/cost
  combinations; positive in all 8 three-year subperiods; beats 100%
  of 200 random sign-flipped books with identical sizing and costs
  (real 0.86 vs random mean -0.18).
- Recomputing stats from the shipped `output/returns.csv` gives
  10.76% / 12.54% / 0.858 / -18.85% / 59.6% — the published table
  to rounding.

## Author's caveats (README, "Read this before believing any of it")

- In-sample: universe, date range and parameters chosen with
  hindsight. Expect live results meaningfully worse than backtest.
- Longest drawdown 784 days. 2023 lost 8.6%, 2012 lost 9.4%.
- 40% of months lose money. Lower return than SPY — the case is the
  drawdown (-19% vs -55%), a diversifier, not a replacement for
  equity beta.
- ETFs are a proxy: real managed futures run futures — cheaper,
  deeper, different financing. Costs are a rough 5bp assumption,
  not modelled slippage.
- 2008 and 2022 carry the record: strip those two years and the edge
  over 60/40 largely disappears.

## Scout correction

The scout brief described a 12-asset universe (no FX sleeve). The
source's `trend/data.py` UNIVERSE, `run.py` (which loads
`all_tickers()`), and the shipped `output/weights.csv` (15 columns)
all confirm 15 tickers including UUP, FXE, FXY. The build uses the
15-asset universe. Everything else in the brief verified against the
source.

## Build

Sandbox build:
`research/sandbox/sandbox_strategy_xassetmultiscale.py` (modes
`xasset_multiscale`, `xasset_tsmom`, `xasset_ma`,
`xasset_breakout`). Spec: `docs/specs/xassetmultiscale.md`. Data:
repo `data/taa_prices.csv` (no vendored price file — the source
ships none).

Our numbers (run 2026-10-26): `xasset_multiscale` reproduces the
published table exactly on every figure (10.76% / 12.54% / 0.859 /
-18.85% / 0.57 Calmar / 784 days / 59.6%) and matches the author's
shipped daily returns to correlation 0.999998 (mean abs daily
difference 3.8e-07). Other modes on the same window: `xasset_tsmom`
9.55% / 0.738 / -23.51%; `xasset_ma` 11.02% / 0.849 / -22.21%;
`xasset_breakout` 8.52% / 0.686 / -22.79%.

Verdict: GENUINELY WORKS (verified replication). Ready for
promotion review.
