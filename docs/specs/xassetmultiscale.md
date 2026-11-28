# Cross-asset multiscale time-series momentum — builder-grade spec

Status: PROMOTED to the library Oct 26, 2026 (Maulin's approval;
commit 8272583) — verified replication of karthikcyadav98,
"Cross-asset trend following — backtest" (GitHub repo, updated
Oct 26, 2026; commit fdb491e36d3372d15314134530663e2db75b712b).
Source repo: https://github.com/karthikcyadav98/trend-following-paper
Root build: `strategy_xassetmultiscale.py`
(modes `xasset_multiscale`, `xasset_tsmom`, `xasset_ma`,
`xasset_breakout`). Literature capture:
`docs/literature/web/xassetmultiscale-trend-following/`.

## Universe and data

- 15 ETFs in five sleeves: equity SPY, QQQ, EFA, EEM; rates TLT, IEF;
  commodity GLD, SLV, DBC, USO; FX UUP, FXE, FXY; crypto BTC-USD,
  ETH-USD. (The scout brief's 12-asset list omitted the FX sleeve;
  the source's `trend/data.py` UNIVERSE and the shipped
  `output/weights.csv` both have 15 columns — verified Oct 26, 2026.)
- Daily adjusted closes, start 2005-01-01 (the source `run.py`
  default). Backtest window 2005-05 -> 2026-07 (5346 trading days);
  2005-01 -> 2005-04 is the signal/vol warmup.
- Data file: repo `data/taa_prices.csv` (daily adjusted closes —
  AAPL's 2020 4:1 split confirms split-adjustment, matching the
  source's yfinance `auto_adjust=True`). No vendored price file: the
  source repo ships no price data, only `output/returns.csv` +
  `output/weights.csv`, which are copied into the literature capture
  as the validation target.
- Calendar handling (ported from the source's `data.py`): snap to the
  exchange calendar — rows where any non-crypto ticker has data —
  because crypto trades weekends and weekend rows would corrupt the
  sqrt(252) annualisation. Then ffill, never before inception: BTC
  enters 2014-09-17, ETH 2017-11-09, exactly as the source describes.
  Non-crypto inceptions (first close in `data/taa_prices.csv`):
  FXE 2005-12-12, DBC 2006-02-06, USO 2006-04-10, SLV 2006-04-28,
  FXY 2007-02-13, UUP 2007-03-01; all other non-crypto tickers have
  full history from 2005-01-01. Every asset enters only when its own
  history begins (NaN before inception, never backfilled).
  FXE/FXY in the repo cache end 2026-10-16 (a few days stale vs the
  other tickers' 2026-10-21) — immaterial to the published window,
  which ends 2026-07-31.

## Signal and rules (complete — port of `trend/strategy.py` +
`trend/backtest.py`)

Daily returns are simple returns: r_t = P_t / P_{t−1} − 1 (never log
returns). All lookbacks (63/126/252-day signal returns, 200-day MA,
100-day Donchian, 60-day EWMA) are counted in trading days (rows of
the exchange-calendar panel), not calendar days.

- Signals (row t uses only closes up to and including t):
  - `multiscale` (default): mean of sign(63/126/252-day returns).
    Values in {-1, -2/3, -1/3, 0, +1/3, +2/3, +1} while horizons
    are warming up or a horizon return is exactly zero (sign(0) = 0
    — QQQ 2020-10-30); {-1, -1/3, +1/3, +1} when all three
    horizons are live and non-zero (~2006-01 for full-history
    assets). Values observed on this data are in the set above;
    ±1/2 is possible in principle when exactly two horizons are
    live (e.g. 63-day +1, 126-day 0) — it never occurs in the
    actual signal history. The mean SKIPS NaN (pandas
    `groupby(level=0).mean()`), so before the 252-day window is full
    the signal averages whichever horizons are available — the
    63-day leg first, ~2005-04. This is why the first live date is
    2005-05-02, not ~2006-01.
  - `tsmom`: sign of the 252-day simple return
    (Moskowitz/Ooi/Pedersen), 0 on an exactly-zero return.
  - `ma`: slow = simple (arithmetic) rolling mean of closes over
    200 trading days including today, `min_periods=200` (NaN until
    200 closes exist); fast = price itself (1-day rolling mean).
    Signal = sign(price − slow MA): +1 above, −1 below, 0 when
    exactly equal.
  - `breakout`: Donchian 100 trading days: rolling 100-row
    (trading-day) max/min INCLUDING the current day's close. Signal
    is +1 on days where price >= rolling max, -1 where price <=
    rolling min (inclusive — equality triggers, because the window
    includes today), and holds the last triggered state
    (forward-filled per asset) on all other days. The signal is NaN
    until the 100-day window is full AND a first trigger has
    occurred; a full window with no trigger yet still yields NaN
    (it is NOT valid merely because the window is full). Edge case:
    if price equals both the 100-day max and min (flat window),
    the -1 assignment wins (applied second in code).
- Volatility: trailing 60-day EWMA std of daily returns
  (`min_periods=60`, pandas `ewm` defaults, `adjust=True`),
  annualised with sqrt(252).
- Sizing, in this exact order (load-bearing):
  (1) signal × (20% / trailing vol);
  (2) divide by the live-asset count;
  (3) clip each asset to ±25%;
  (4) if gross exposure > 3×, scale all weights down proportionally
  to exactly 3×;
  (5) THEN apply the portfolio vol-target rescale (scale ≤ 2×) with
  NO re-clipping and NO re-capping afterwards.
  Consequence: final held weights can reach ±0.50 per asset and 6×
  gross (0.25 × 2, 3 × 2). Do not re-apply the ±25% clip or the 3×
  cap after step (5).
  An asset is tradeable on day t iff its signal is non-NaN AND its
  trailing vol is non-NaN AND vol > 0. Non-tradeable assets get
  weight 0.0. `n_active` is the count of tradeable assets that day;
  if `n_active` is 0, all weights are 0.0 that day.
- Portfolio vol target: rescale the book so trailing realised vol
  tracks 12%. Each day, from the daily (pre-rebalance-mask) target
  weights after steps (1)–(4): form the daily portfolio PnL series
  `pnl_t = Σ_assets w_{t−1} × r_t` (previous day's target weights
  times today's simple daily returns, summed across assets); compute
  its trailing EWMA std with halflife 60 days, `min_periods=60`,
  annualised × sqrt(252); scale = 12% / realised vol, clipped
  above at 2× only (no lower clip — the scale can fall toward 0
  when realised vol is high); replace ±inf with NaN, forward-fill,
  fillna(1.0), so the scale is 1.0 during the warmup. Multiply the
  day's target weights by the scale. The scale is computed daily on
  target weights; only the month-end target values are acted on
  (see Rebalance).
- Rebalance: monthly — target weights computed daily but only acted
  on the last trading day of each month; the book is held (ffill)
  in between.
- Execution: held weights shift(1) — the book traded at close t
  earns the return of t+1. Warmup trimmed at the first date with
  non-zero effective weights. The trim applies to net, gross,
  costs, turnover, and held weights at the same first live date,
  and equity is `cumprod(1 + net)` after trimming.
- Costs: turnover on day t = Σ_assets |held_t − held_{t−1}|, where
  `held` is the month-end decision weights AFTER the vol-target
  rescale, forward-filled between rebalances (pre-shift); the first
  held row contributes 0 turnover. Costs_t = turnover_t × 5bp
  (0.0005 per unit); net return_t = gross return_t − costs_{t−1}
  (costs charged the day after the turnover). Compute net on the
  full untrimmed series first (net at the first live date subtracts
  costs from the day before the trim date); trim net, gross, costs,
  turnover, and held afterwards.
- Statistics: Sharpe = CAGR / vol (the source's convention, same as
  the runner's), vol annualised with sqrt(252). No risk-free rate
  subtracted. Definitions: CAGR = equity^(252/n) − 1; vol = sample
  std (ddof=1) × sqrt(252); longest drawdown in calendar days;
  monthly win rate = share of calendar months with return > 0;
  Calmar = CAGR / |MaxDD|.

## Panel contract and runner encoding

Panel contract: SELF_LOADING. The strategy ignores the runner's
panel and loads repo `data/taa_prices.csv` via
`ensure_cache("taa_prices.csv")` (registered builder
`data/pull_taa_prices.py`); `prepare_panel` is the default.
`DATA_SOURCES` declares `csv: ["taa_prices.csv"]` and empty
yahoo/fmp/fred/parquet.

Runner encoding: `run()` returns the exact NET daily return series
encoded as a single synthetic column: B = 1.0 in one column named
`XASSETMULTISCALE`, X = 1 + net daily return, so the runner's
`(B.shift(1) * (X - 1)).sum()` reproduces the standalone NET
returns from day 2 onward. The first day's net return is dropped by
the runner's shift (immaterial, disclosed). The real per-name
decision weights are returned in `.weights` (decision-date aligned,
Convention A). Consequence: the runner's tax stats and dashboard
weights for this strategy are not meaningful (constant synthetic B)
— use `.weights` for turnover/holding-period analysis. Returning
the real per-name B/X would print GROSS numbers in the runner and
hide the modelled 5bp cost.

## Per-mode parameter tables

| Mode | Signal | Lookbacks / params | First live |
| --- | --- | --- | --- |
| `xasset_multiscale` | multiscale | sign(63d), sign(126d), sign(252d), mean | 2005-05-02 |
| `xasset_tsmom` | tsmom | sign(252d) | 2006-02-01 |
| `xasset_ma` | ma | fast=1, slow=200d | 2005-11-01 |
| `xasset_breakout` | breakout | Donchian 100d | 2005-06-01 |

Shared by all modes: asset vol target 20%, portfolio vol target
12%, vol halflife 60 days, max weight +/-25%, max gross leverage
3x, vol-target scale cap 2x, monthly rebalance, 5bp costs,
execution shift(1).

## Validation (run 2026-10-26)

- `xasset_multiscale`, 2005-05 -> 2026-07: 10.76% CAGR / 12.54%
  vol / 0.859 Sharpe / -18.85% MaxDD / 0.57 Calmar / longest DD
  784 days / 59.6% monthly win rate — vs published 10.8% / 12.5% /
  0.86 / -18.9% / 0.57 / 784 days / 59.6%: EXACT to rounding on
  every figure.
- Day-by-day vs the author's shipped `output/returns.csv`:
  correlation 0.999998, mean abs daily-return difference 3.8e-07,
  max abs difference 1.2e-03 (one day — a data-vintage difference).
- Benchmarks on the same window (our data): SPY 11.21% / 19.02% /
  0.589 / -55.19% (published 11.2% / 19.0% / 0.59 / -55.2%);
  60/40 8.53% / 10.95% / 0.779 / -31.39% (published 8.5% / 11.0% /
  0.78 / -31.4%).
- Other modes, same window: `xasset_tsmom` 9.55% / 0.738 / -23.51%
  (longest DD 1072d); `xasset_ma` 11.02% / 0.849 / -22.21%
  (longest DD 1247d); `xasset_breakout` 8.52% / 0.686 / -22.79%
  (longest DD 1402d). The multiscale default wins on drawdown;
  the MA mode matches it on return but is deeper.
- Yearly (multiscale): 2008 +20.1%, 2012 -9.4%, 2013 +26.1%,
  2014 +24.5%, 2017 +33.7%, 2020 +15.2%, 2022 +23.0%, 2023 -8.6%.

## Runner validation (promotion, 2026-10-26)

- FILE_FILTER run with gem4 (30 runs, 0 omitted, exit 0; full window
  to 2026-10-26; runner calendar-year CAGR / CAGR-vol Sharpe):
  multiscale 10.59% / 0.846 / -18.85%; tsmom 9.30% / 0.721 /
  -23.51%; ma 10.87% / 0.838 / -22.21%; breakout 8.44% / 0.680 /
  -22.79%. MaxDD identical to the standalone numbers on all 4
  modes; CAGR within 0.11pp (first-day return dropped by the
  runner's shift + calendar-year vs 252-day annualisation + 5 extra
  days of data to 2026-10-26).
- Runner-facing encoding: see "Panel contract and runner encoding"
  above (synthetic B = 1.0 / X = 1 + net return; real weights in
  `.weights`; runner reproduces standalone NET returns from day 2
  onward at 1.1e-16, asserted in tests/test_xassetmultiscale.py).

## Drawdown anatomy (observed, multiscale, 2005-05 -> 2026-07)

- Worst: peak 2022-10-14 -> trough 2024-01-17, -18.85% (460 days,
  recovered 2024-07-10). A give-back of 2022's +23.0% through the
  2023 chop (-8.6%), not a crash loss.
- Second: peak 2011-09-02 -> trough 2012-10-24, -17.68% (418 days,
  recovered 2013-10-14). The 2011-12 euro-crisis grind; 2012 -9.4%.
- Third: peak 2018-01-26 -> trough 2019-05-13, -16.21% (472 days,
  recovered 2020-03-23).
- 2008 (+20.1%) and 2022 (+23.0%) were winning years, not drawdowns.

## What a builder must not change without updating this spec

- Universe (15 tickers incl. FX + crypto), signal definitions,
  vol halflife, sizing stack (20% asset target / n_active / 25%
  clip / 3x gross / 12% portfolio target / 2x scale cap), monthly
  rebalance, shift(1) execution, 5bp cost timing, sqrt(252)
  annualisation, exchange-calendar snapping.
- The multiscale NaN-skipping mean (D2 in the strategy file) is
  load-bearing: changing it to require all three horizons moves
  the first live date from 2005-05 to ~2006-01 and breaks the
  published-window match.
