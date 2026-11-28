# Rob Carver — Systematic Trading / This Blog is Systematic

Source index for `research/sandbox/sandbox_strategy_carvertrend.py`.
Captured 2026-11-24. All material is Carver's own public material
(blog, open-source code, book companion resources). No pirated book
copies were sought or used.

## Who / what

Rob Carver: former Man AHL systematic portfolio manager; author of
*Systematic Trading* (2015), *Smart Portfolios* (2017),
*Leveraged Trading* (2019), *Advanced Futures Trading Strategies*
(2023). Blog: "This Blog is Systematic" (qoppac.blogspot.com).
Open-source implementation of his framework: pysystemtrade
(GPL-3.0), https://github.com/pst-group/pysystemtrade — "the open
source version of Rob Carver's own backtesting and trading engine
that implements systems according to the framework outlined in his
book *Systematic Trading*".

## Captures in this folder

| File | Source | What it pins |
|---|---|---|
| `blog_2020-12_starter-system.md` | Blog, Dec 2020 archive, https://qoppac.blogspot.com/2020/12/ | The Starter System (from *Leveraged Trading* ch. 6) specified in prose + published pysystemtrade code: single 16/64 moving-average crossover, binary forecast, trailing stop 0.5 × annual SD (Xfactor 8 on daily vol), no dynamic vol control / no dynamic stop in the simple version, anti-whipsaw rule (no re-entry in the same direction as the previous trade). |
| `blog_2022-06_vol-targeting.md` | Blog, June 2022 archive, https://qoppac.blogspot.com/2022/06/ | The four system archetypes (1E1S = starter system, 1E1E, BV, FV); confirms all systems run at a 20% standard-deviation (vol) target; EWMAC rule naming EWMAC*N* = (N, 4N); equal weighting of EWMAC forecasts for the joint EWMACX system. |
| `futures_chapter15_config.yaml` | pysystemtrade, `systems/provided/futures_chapter15/futuresconfig.yaml` (develop branch), https://github.com/pst-group/pysystemtrade/blob/develop/systems/provided/futures_chapter15/futuresconfig.yaml | The book's ch. 15 "staunch systems trader" fixed system: EWMAC scalars 10.6 / 7.5 / 5.3 / 3.75 / 2.65 / 1.87 for 2/8…64/256, carry scalar 30 (smooth 90d), forecast cap 20, forecast weights ewmac16_64 0.21 / ewmac32_128 0.08 / ewmac64_256 0.21 / carry 0.50, FDM 1.31, vol target 20%, instrument weights SOFR 0.117 / US10 0.117 / EUROSTX 0.20 / V2X 0.098 / MXP 0.233 / CORN 0.233, IDM 1.89. |
| `forecast_scalars_table49.md` | pysystemtrade examples repo (`common.py`, Carver's own code): "Function to return the forecast scalar (table 49 of the book)" — `l2_8=10.6, l4_16=7.5, l8_32=5.3, l16_64=3.75, l32_128=2.65, l64_256=1.87` | Independent confirmation of the EWMAC scalar table. |

## Rules pinned from these sources

- **EWMAC rule**: raw forecast = (EWMA_fast(price) − EWMA_slow(price))
  / daily-return volatility (price units); scaled forecast = raw ×
  forecast scalar; capped at ±20. Scalars follow a 1/√2 ladder
  (Carver, blog June 2025: scalars for (N, 4N) halve in √2 steps).
- **Forecast combination**: weighted average of capped rule
  forecasts × forecast diversification multiplier (FDM), capped
  again at ±20. Combined forecasts are built to average |F| ≈ 10.
- **Volatility**: robust/mixed estimate — exponentially weighted
  vol (∼35-day) blended with a long-run (10-year) vol; Carver's
  Dec 2021 system description (via OrderBlock rulebook summary of
  "My trading system", Dec 2021): 70% recent vol, 30% 10-year
  average; momentum forecasts reduced when vol is above historic
  levels (not implemented here — see strategy docstring).
- **Position sizing**: subsystem position ∝ (F/10) × instrument
  weight × IDM × vol target / instrument annualised vol.
  Vol target 20%, IDM 1.89 in the ch. 15 system.
- **Starter System**: see `blog_2020-12_starter-system.md`. Entry on
  16/64 MA crossover (binary), exit only on a trailing stop of
  0.5 × annual SD from the high/low-water mark; stop gap and
  position size fixed at entry (vol at entry); after a stop-out, no
  re-entry in the same direction as the previous trade.

## Not used

- Carver's current (Dec 2021) production system — 146 futures,
  EWMAC + breakout + relative momentum + carry + skew + mean
  reversion, trend styles 0.6 of forecast weight. Out of scope: the
  build covers the two published minimal/framework systems
  (starter + EWMAC framework), per the build order.
- Carry rule: published (scalar 30, 90-day smoothing of futures
  roll yield) but **not implementable from ETF adjusted closes** —
  no roll-yield series exists in our panel. Excluded, labeled as a
  deviation in the strategy docstring.
