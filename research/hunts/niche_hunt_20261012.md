# Niche Practitioner TAA Hunt — Oct 12, 2026

Scope: smaller/niche sources the prior sweeps MISSED (AllocateSmartly,
BestFolio, PortfolioDB, Mutiny, Newfound, AQR, OSAM, WisdomTree, Simplify,
Robeco were already covered). Substack quants, X/Twitter quants, smaller
newsletters, indie blogs with published rules. Daily-trading algorithms
explicitly in scope this round.

## BUILT (3 new strategy files, all validated, committed, pushed)

### 1. strategy_sts.py — Sy Harding's Seasonal Timing Strategy (STS)
- Source: Sy Harding's *Street Smart Report* newsletter (rules from his 1999
  book *Riding the Bear*); newsletter offline, rules recovered from Harding's
  own quoted descriptions in archived issues (kirklindstrom.com,
  justsignals.blogspot.com, traders-talk.com). Status: labeled reconstruction.
- Rules: earliest entry Oct 16 / earliest exit Apr 20, gated by daily MACD —
  enter at Oct 16 only if MACD on buy, else wait for next MACD buy; exit at
  Apr 20 only if MACD on sell, else wait for next MACD sell; all other MACD
  signals ignored. His "short-term MACD" lengths were never published → we
  use standard 12/26/9 (flagged as assumption). DJIA fund → SPY.
- Ours: 6.01% / 0.48 / −34.10% (1999-10-25→2026-10-09) vs SPY B&H
  6.90% / 0.44 / −56.47% same window. Published claim (per CXO Advisory's
  summary of Street Smart Report Online): 213% cumulative 1999–2012 vs 93%
  DJIA. (Different window/instrument — comparison is directional, not exact.)
- data/sts_validation.csv

### 2. strategy_nr7.py — Toby Crabel NR7 Breakout (daily-bar adaptation)
- Source: Crabel, *Day Trading with Short Term Price Patterns* (1990) + S&C
  Opening Range Breakout series. Status: labeled reconstruction / adaptation.
- Rules: NR7 = narrowest high-low range of last 7 days; next session OCO
  bracket (buy stop NR7 high / sell stop NR7 low), stop at opposite extreme.
  Original is an intraday futures day-trade; ours simulates the bracket on
  daily SPY OHLC (fill at extreme, or open on gap-through), long-only.
- Ours: nr7_daytrade 1.76% / 0.47 / −11.43% (715 trades, 53.8% win);
  nr7_swing 1.00% / 0.16 / −44.93% (485 trades). No published return series
  to replicate (Crabel published pattern stats, not a CAGR).
- Bug caught in testing: swing equity replay double-counted holding-period
  returns (−81% phantom MaxDD); fixed to mark-to-market, re-validated.
- data/nr7_validation.csv

### 3. strategy_tdseq.py — DeMark TD Sequential (daily timing, long-only)
- Source: Tom DeMark, *The New Science of Technical Analysis* (Wiley, 1994);
  rules cross-checked vs oxfordstrat/ueex/mql5 references. Status: labeled
  reconstruction (core 9/13 counts; perfection/TDST/qualifier overlays omitted).
- Rules: Setup = 9 consecutive closes each </> close 4 bars earlier;
  Countdown = 13 closes ≤ low / ≥ high 2 bars earlier (non-consecutive);
  opposite setup cancels. Buy setup → 100% SPY, sell setup → 100% BIL
  (tdseq_9); or require full countdown (tdseq_13). Next-open execution.
- Ours: tdseq_9 2.23% / 0.22 / −52.39% (193 setups); tdseq_13 1.27% / 0.17 /
  −52.39% (96 countdowns), 1999→2026. Honest weak result — exhaustion
  signals fade into persistent trends. No published return series to match.
- data/tdseq_validation.csv

## REJECTED (with reasons)

- **MarketFighter (Substack, guest post on macronotes.substack.com)** — 15
  ETFs in two baskets (factor + sector), monthly momentum, 50/50, plus a
  3-check drawdown rule; claims beating S&P 500 in 22 of 26 years. REJECT:
  the guest post does NOT publish the 15 ETF tickers, the momentum lookback,
  or the 3 drawdown checks — full rules live behind the author's own
  newsletter. Not implementable from public material.
- **Logical Invest Minimum Correlation Algorithm / Meta Strategy** — MCA
  core already in library (varadi_mca mode in strategy_correlation.py);
  Logical Invest's UIS (SPY-TLT 3-month switch) already covered (strategy_uis.py).
  Their SPDR sector-rotation variant (198-day lookback, normalized Sharpe
  rank) is a marginal twist on covered sector-momentum — not built.
- **TuringTrader portfolios** — rules proprietary/paywalled; only marketing
  descriptions public. REJECT (paywall rule).
- **Robot Wealth (Kris Longmore)** — excellent educational posts (Hurst,
  cointegration, AR models) but no complete standalone TAA system with
  published trade rules; several posts conclude the edge is unprofitable
  after costs. REJECT (no implementable system).
- **QuantStart** — tutorials (MA crossover, dual momentum intro) duplicate
  covered material; no novel standalone system. REJECT (duplicates).
- **QuantConnect strategy library** — mostly mirrors of covered classics
  (GEM, Faber GTAA, RSI(2)); nothing novel found. REJECT (duplicates).
- **Systematic Investor blog (Michael Kapler)** — deep archive, but the
  standalone systems overlap covered ground (AAA primer, Faber, dual
  momentum, percentile channels — all in library). REJECT (duplicates).
- **CSS Analytics / David Varadi** — MCA and percentile-channel concepts
  already in library (strategy_correlation.py, strategy_percentilechannels.py).
  REJECT (duplicates).
- **10kdiver (X quant)** — no public repo of systematic TAA rules found;
  posts are commentary/charts. REJECT (no published rules).
- **Sundial Capital / SentimenTrader / Decision Moose / iMarketSignals** —
  proprietary signals, rules not public. REJECT (standing rule).
- **Larry Williams OOPS, Raschke Holy Grail, Taylor 3-day cycle** — published
  rules exist and are NOT in the library; noted as follow-up candidates for a
  future hunt (time-boxed this round to 3 builds).

## Notes
- All three builds use data/spy_ohlc_daily.parquet (1999→2026-10-09) and
  FRED TB3MS for the cash leg — no dependence on data/taa_prices.csv, so the
  concurrent full-library re-run can't corrupt them.
- Paper map: 3 rows appended to data/paper_algorithm_map.csv (666→669 lines);
  covered_algorithms.txt extended with the 3 entries.
