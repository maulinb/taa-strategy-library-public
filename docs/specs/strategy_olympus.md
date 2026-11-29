# Olympus implementation specification — next-open execution

**Module:** `strategy_olympus.py`  
**Mode:** `olympus_live_etf_next_open`  
**Status:** implemented partial reconstruction; automated CI and local data backtest pending.

**Source:** Manuel Bravo (u/hillionman), “Olympus (GPA OG + R4),” r/LETFs, November 2026; BestFolio: https://bestfolio.app/strategies/olympus. Rules frozen 2026-11-11.

## Source-confirmed rules

- Portfolio sleeves: 70% GPA OG core and 30% R4.
- Core baseline: 20% each of TQQQ, AVUV, AVDV, KMLM and GLD.
- Core TQQQ trim: when TQQQ reaches 40% of core, reduce it to 20% and distribute the excess equally over the other four assets. The implementation adds one quarter of the excess to each asset's actual pre-trim weight.
- QQQ 20-day realized-volatility hysteresis: ON above 35%; OFF below 25%.
- Core full rebalance every other December.
- R4 normal state: one-third each TQQQ, KMLM and GLD.
- R4 high-volatility state: one-third each KMLM, GLD and IEF.
- R4 dip condition: RSI(14) below 30 while QQQ is above its 200-day average; 50% of R4 goes to TQQQ.
- No short positions; signals evaluated daily.

## Execution and drift accounting

The repository uses next-session OPEN execution:

1. Calculate signals using the close of session *t* only.
2. Execute any resulting rebalance at the open of session *t+1*.
3. Measure returns open-to-open. A close-*t* signal cannot earn the return before the next open.
4. Core and R4 are tracked as separate sleeves. Each sleeve's asset weights drift between its own signal flips; the aggregate 70/30 capital split also drifts with the sleeves' relative returns. A flip rebalances that sleeve only.
5. Turnover is calculated at the next open from prior holdings, the open-to-open price move, and the new target. The 10 bps cost is applied once, multiplicatively, to portfolio returns, including initial deployment.

This differs from BestFolio's published same-day-close backtest. Its result must not be used as the expected return of this next-open implementation.

## Live-ETF history mode

The initial mode uses actual histories only for TQQQ, AVUV, AVDV, KMLM, GLD, IEF and QQQ. It does not fabricate pre-inception returns. The common actual-ETF history begins when all seven assets have observations; the first portfolio return is delayed until the 20-day RV, RSI(14), and 200-day SMA signals are fully warmed up.

Build the adjusted OHLC cache and run the reproducible report with:

```bash
python data/pull_olympus_ohlc.py
python tools/run_olympus_backtest.py
```

The report prints CAGR, daily Sharpe (zero risk-free rate), annualized volatility, maximum drawdown, annualized two-sided turnover, compounded cost drag, and the exact live-data sample period. It reads the frozen local parquet cache and does not silently refresh data during a backtest.

Build the adjusted OHLC cache with:

```bash
python data/pull_olympus_ohlc.py
```

The builder writes `data/olympus_ohlc.parquet` with ticker/field columns. Adjusted OHLC is required; a close-only panel is rejected.

BestFolio's separate historical proxy chain is disclosed as:
- KMLM: DBMF before 2020-12-02.
- AVUV: DFSVX before 2019-09-26.
- AVDV: DISVX before 2019-09-26.
- TQQQ: simulated 3x QQQ before 2010-02-11.
- IEF: VFITX before 2002-07-26.

Those proxy histories are not included in the current live-ETF mode. A later historical reconstruction must be a separately labeled mode and independently validate each total-return chain.

## Explicit assumptions (not source-confirmed)

1. Core high-volatility state: replace the baseline 20% core TQQQ allocation with 10% KMLM and 10% GLD.
2. R4 dip state: after allocating 50% to TQQQ, split the remaining 50% equally between KMLM and GLD.
3. R4 priority: high volatility overrides the RSI dip condition.
4. “Every other December” is anchored to even calendar years, using the last trading session of December.
5. QQQ 20-day realized volatility uses daily close returns, sample standard deviation, and `sqrt(252)` annualization; RSI uses Wilder-style exponential smoothing.
6. Core trim is tested on the core sleeve's actual drifted weights at the close and takes effect at the next open. The rule is re-evaluated whenever TQQQ again reaches 40%.

These assumptions are centralized in `Olympus.ASSUMPTIONS`. Do not describe this as a fully faithful BestFolio replication until the source gaps are resolved.

## Costs

The current implementation uses the published 10 bps base transaction cost. BestFolio says costs scale up to 3x under stress but the public page does not define the stress trigger; this implementation does not invent one. Taxes, expense drift, and market impact are not modeled.

## Benchmark context (not a fitting target)

BestFolio reports 17.0% CAGR, 0.85 Sharpe, -35.9% maximum drawdown and 17.9% volatility through 2026-11-27, on 1995-10-16 to 2026-11-27. Its published benchmark uses simulated/stand-in histories and signal-day-close fills. These are source figures, not results from this repository implementation.

## Validation gates

- Unit tests cover RV hysteresis, core weight arithmetic, actual excess redistribution on TQQQ trim, R4 allocations, no shorts, adjusted open-to-open timing, indicator warmup and initial transaction cost.
- GitHub CI is configured to run `tests/test_olympus.py`; do not report pass until the run completes.
- Next-open CAGR/Sharpe/MaxDD are pending generation of the local adjusted-OHLC cache and an actual backtest.
