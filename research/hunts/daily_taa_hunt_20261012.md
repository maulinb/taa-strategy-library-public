# Daily TAA hunt — 2026-10-12

Task: find daily-trading TAA algorithms missed by the library (332 strategy files; monthly well covered).

## Existing daily coverage (verified by code survey)

| File | What |
|---|---|
| strategy_portfolioinsurance.py | CPPI/TIPP/EPPI, daily rebalance |
| strategy_nightmom.py | Overnight momentum, S&P 500 cross-section |
| strategy_overnight.py | Overnight/intraday leg decomposition (Haghani, YZ vol, sectors) |
| strategy_aca_daily.py | Stoken ACA daily channel breakouts |
| strategy_donchian.py | Turtle S1/S2 on SPY (single-asset), L/S variants |
| strategy_volmanaged.py | Moreira-Muir daily, vol targets, VIX-gated UPRO |
| strategy_turnmonth.py | Turn-of-month (Ariel/Lakonishok-Smidt) |
| strategy_200dmadefense.py | Daily 200DMA defensive rotations |
| strategy_goldencross.py | 50/200 cross on S&P 500 members (monthly check) |
| strategy_rsi2.py | Connors RSI(2) daily on ETFs |
| strategy_52wkhigh.py | 52-week-high cross-section (daily engine) |
| strategy_breadth.py / vixshield / dualgate / condvol / gzkelly ... | daily breadth / VIX-gated / vol regimes |

## Built (5 new files; a 6th — day-of-week — was removed as a duplicate of strategy_weekend.py)

1. **strategy_bll1992.py** — Brock, Lakonishok & LeBaron (1992) daily MA rules
   VMA grid (1,50),(1,150),(5,150),(1,200),(2,200) x 0/1% bands + FMA(1,50),(1,200)
   10-day hold + TRB(50/150/200). Rule replication on SPY 1993-2026.
   VALIDATED: no attenuation — VMA(1,50) buy +16.8bps/d vs sell −22.1bps/d,
   t=11.3 (paper DJIA 1897-1986: buy ~+12%/yr, sell ~−7%/yr, highly sig.).
   Traded long/flat: vma_2_200_b1 9.66%/0.80/−20.75% vs SPY 10.87%/0.59/−55.19%.
2. **strategy_prefomc.py** — Lucca & Moench (2015) pre-FOMC drift, close-to-close
   adaptation (no intraday data). data/fomc_dates.csv: 263 scheduled announcements
   1994-2026 (returnandrisk scrape 1994-2015 + MIT fomc-diff dataset 2016-2026,
   exact agreement on 2016-2018 overlap).
   VALIDATED: 1994-2011: +34.2bp/event (t=3.31) vs paper's 49bp (t>4.5) on 2pm→2pm —
   same direction, smaller (proxy adds post-announcement noise). 2012-2026: +8.0bp
   (t=0.81) — statistically dead. Attenuation confirmed, reported straight.
   Traded long/flat: prefomc 4.14%/1.24/−4.19% (invested 3.09% of days);
   prefomc_wide 5.23%/1.06/−10.41%.
3. **strategy_preholiday.py** — Ariel (1990) pre-holiday effect.
   data/nyse_scheduled_holidays.csv: 364 scheduled holidays 1990-2030
   (one-off closures excluded).
   VALIDATED: SPY 1993-2026 pre-holiday +10.3bps/d vs normal +4.6bps/d, ratio
   2.3:1, t=1.04 — NOT significant. Effect attenuated vs Ariel's 14:1 (1963-82).
   Traded: prehol_spy 3.29%/1.18/−5.08%; prehol_spy_zero 0.88%/0.32/−7.86%.
   Documented attenuation.
4. ~~strategy_dayofweek.py — French (1980) weekend effect~~ REMOVED as duplicate:
   strategy_weekend.py already covers French (1980) with daily mechanics
   (weekend_avoid/weekend_hold modes, per-weekday diagnostics) and the same
   decayed/reversed conclusion (Monday +0.058% 1993-2026 vs paper −0.168%).
   Missed in the initial survey; caught on the paper-map cross-check.
5. **strategy_turtle_multi.py** — Faith/Covel Turtle on 6-ETF basket
   (SPY/EFA/TLT/GLD/USO/VNQ), ATR sizing, 2N stops, pyramiding, no leverage.
   Labeled adaptation (books, no published backtest).
   VALIDATED: s2 long-only 5.43%/0.58/−17.10% (1993-2026); S2-LS
   4.46%/0.40/−24.98%; S1-LS 1.38%/0.13/−42.74% (documented laggard —
   S1 shorts bleed in bull markets).
6. **strategy_turtlesoup.py** — Connors & Raschke (1995) Turtle Soup false-breakout
   fade on SPY. DOCUMENTED NEGATIVE: long 274 trades/44.5% win/+0.01% mean trade/
   −0.21% CAGR; short −3.41% CAGR/−70.31% MaxDD; both −3.62% CAGR. Pattern has no
   expectancy as a daily-close systematic rule on SPY 1993-2026. Kept per
   library convention (failed replications labeled, next to keepers).

## Data files added
- data/fomc_dates.csv (263 scheduled FOMC announcements 1994-2026)
- data/nyse_holidays.csv (375, incl. one-off closures) + data/nyse_scheduled_holidays.csv (364)
- data/turtle_etf_ohlc.parquet (SPY/EFA/TLT/GLD/USO/VNQ OHLC 1993-2026; builder data/pull_turtle_etf_ohlc.py, registered in data/ensure_cache.py)

## Rejects (with reasons)
- Jegadeesh/Lehmann weekly reversal on ETFs: natural rebalance is weekly → not daily; resampling.
- Heston-Korajczyk-Sadka (2010) / Gao-Han-Li-Zhou (2018) intraday patterns: need intraday data we don't have.
- Zweig Breadth Thrust: needs NYSE advance/decline data, not in caches.
- MACD / Bollinger / %R / KAMA daily systems: no canonical published paper with verifiable numbers → below the published bar.
- Dual-momentum-daily / Faber-on-daily-closes: resampling a monthly rule → adds nothing (per task).
- Daily cross-sectional momentum rotation / daily inverse-vol risk parity: resampling monthly rules → adds nothing.
- VIX Fix (Larry Williams): trading-book indicator, no verifiable performance numbers → below bar.
- Overnight/intraday tug-of-war fade: already tested and OMITTED after evidence screen in strategy_overnight.py.
- Santa Claus rally / January barometer: Almanac lore, no rigorous paper → below bar (seasonal covered by sellinmay/piardseasonality).
- Savor & Wilson (2013) CPI/payrolls announcement drift: published, but needs BLS announcement calendar; FOMC (Lucca-Moench) is the cleaner trade — built that instead.
- Williams %R / Stochastic / Elder triple screen / DeMark / Hindenburg: weak/no verifiable publication → below bar.
- VIX-gated daily allocation: already heavily covered (vixshield, dualgate, vixadaptive, rvolshifter, condvol, volofvol).
- Daily vol targeting: covered (volmanaged: Moreira-Muir daily, vol targets, VIX-gated UPRO).
- Daily mean-reversion on ETFs: covered (rsi2, bearfade); turtlesoup added as the published-pattern entry (failed).
- Day-of-week: already covered by strategy_weekend.py (French 1980, weekend_avoid/
  weekend_hold, daily; anomaly decayed/reversed) — my draft build removed as duplicate.
- Turn-of-month: already covered (strategy_turnmonth.py).
- Pre-holiday: was missing → built (attenuated, documented).
- FOMC drift: was missing → built (attenuated post-2011, documented).
- BLL 1992 grid: was missing → built (replicates, no attenuation on SPY).
- Multi-ETF Turtle: was missing (donchian.py is SPY-only) → built.
- Turtle Soup: was missing → built (documented negative).
