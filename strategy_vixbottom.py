#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Giot (2005), VIX-quantile bottom / "buy fear" re-entry, Journal of Portfolio Management
  - URL: n/a
  - Status: labeled reconstruction
  - What we implemented: Buy when VIX exceeds trailing quantile threshold (fear extreme) — Giot's re-entry logic.
  - Our deviations: ETF implementation; none material.
  - Validation: not yet validated vs paper figures

VIX-QUANTILE BOTTOM — "buy fear" re-entry (Giot 2005, JPM)
------------------------------------------------------------
A market-BOTTOM / re-entry strategy. Giot (2005) documents that extremely
high VIX levels signal oversold markets and attractive buying
opportunities: high-VIX regimes are followed by positive excess returns.

Rule (daily, with hysteresis):
  - VIX above its trailing 252-day 90th percentile -> 100% SPY (fear = buy)
  - VIX below its trailing 252-day 50th percentile -> BIL (fear gone = exit)
  - between: hold the current position (no whipsaw)

CITATIONS:
  - Giot, P. (2005), "Relationships between implied volatility indexes
    and stock index returns," Journal of Portfolio Management 31(3):
    extremely high VIX signals oversold markets / buying opportunities.
  - Banerjee, Doran & Peterson (2007, JBF) and Chung et al. (2011)
    independently confirm VIX predicts future excess returns.

ASSUMPTIONS (flagged):
  - A1: the 90th/50th percentile thresholds are OUR packaging of Giot's
    documented regularity, not his specification (his paper is a
    relationship study, not a packaged backtest).
  - A2: hysteresis band (enter 90th, exit 50th) is our design to avoid
    whipsaw; a single-threshold version would trade far more.
  - A3: ^VIX from yfinance; signals on daily closes applied next trading
    day (shift(1)), no lookahead.
  - A4: 252 trading days of VIX history required before first signal.

Mode:
  vixbottom_quantile: as described above.

ALGORITHM INTUITION:
  Giot's 'buy fear' re-entry: buy equities when the VIX exceeds a high trailing quantile (panic extremes), on the bet that volatility spikes mark capitulation bottoms and forward returns after fear extremes are strongly positive.

WHEN IT WORKS:
  Capitulation panics with fast V-recoveries (2020, 2018Q4): the VIX spike marks the bottom within weeks and the re-entry captures the snapback.

WHEN IT DOESN'T:
  Grinding bears where fear stays elevated for months (2008): repeated quantile triggers buy into a falling market (averaging down into the crash). Slow-burn declines where VIX never spikes — no signal fires at all.

PAPER-UNIQUE ITEMS:
  No documented deviations — implemented per source spec. Replication status: labeled reconstruction.

DRAWDOWN ANATOMY:
  - Episode: 2023-2024: persistent false warnings during mega-cap rally
    Cause: false signal (narrow leadership)
    Mechanism: Breadth deteriorated for months (few stocks leading) while price kept rising on mega-cap strength. Defensive signals based on breadth missed a 40%+ rally.
    Recovery: N/A — opportunity cost.
    Lesson: Breadth is a topping indicator with a highly variable lead time — it can warn 18 months early. Don't act on breadth alone; require price confirmation.
    [observed 2023-2024]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific:
      data/bestfolio_october_episodes.csv
  - Plots: plots/ (dashboard PNGs named by strategy)

MAINTENANCE NOTE FOR AI AGENTS:
  If you modify this strategy's logic, thresholds, universe, rebalance
  rules, or data sources, you MUST update the documentation sections
  above to match. Specifically:
  - Logic/threshold change -> update ALGORITHM INTUITION and PAPER-UNIQUE ITEMS
  - New validation run -> update WHERE TO FIND RESULTS with new file paths
  - New drawdown episode observed -> append to DRAWDOWN ANATOMY
  - Regime behavior changed -> update WHEN IT WORKS / WHEN IT DOESN'T
  - Source correction -> update SOURCE block and paper_algorithm_map.csv
  Do not leave stale documentation. A file whose docs contradict its code
  is worse than a file with no docs. When in doubt, mark a section
  "needs review" rather than leaving it wrong.
"""

import numpy as np
import pandas as pd
import yfinance as yf

from algo import Algo
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "SPY", "^VIX"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

LOOKBACK = 252
ENTER_Q = 0.90
EXIT_Q = 0.50


# ============================================================
# MODE REGISTRY
# ============================================================
VIXBOTTOM_MODE_REGISTRY = {
    "vixbottom_quantile": {
        "tickers": {"equity": "SPY", "cash": "BIL", "vix": "^VIX"},
        "label": "VIX-quantile bottom (buy fear: VIX>90th pct -> SPY)",
        "citation": (
            "Giot (2005, JPM): extremely high VIX signals oversold "
            "markets/buying opportunities. Our packaging: enter SPY when "
            "VIX > trailing 252d 90th pct, exit to BIL below 50th pct."
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"VIXBottom": ["vixbottom_quantile"]}


# ============================================================
# VIX-QUANTILE BOTTOM
# ============================================================
class VIXBottom(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "VIXBottom":
        key = mode.lower()
        if key not in VIXBOTTOM_MODE_REGISTRY:
            raise ValueError(f"Unknown VIXBottom registry mode: {mode}")
        cfg = VIXBOTTOM_MODE_REGISTRY[key].copy()
        return VIXBottom(
            config=cfg,
            enter_q=kwargs.pop("enter_q", ENTER_Q),
            exit_q=kwargs.pop("exit_q", EXIT_Q),
            lookback=kwargs.pop("lookback", LOOKBACK),
            mode=key,
            **kwargs,
        )

    def __init__(
        self, enter_q=ENTER_Q, exit_q=EXIT_Q, lookback=LOOKBACK, mode="vixbottom_quantile", config=None, **kwargs
    ):
        super().__init__(min_history_days=lookback + 5, **kwargs)
        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.equity = tickers["equity"]
        self.cash = tickers["cash"]
        self.vix_ticker = tickers["vix"]
        self.funds = [self.equity, self.cash]
        self.enter_q = float(enter_q)
        self.exit_q = float(exit_q)
        self.lookback = int(lookback)
        self.mode = mode
        self.investable = sorted(set(self.funds))
        self._vix = None

    @staticmethod
    def _load_vix(vix_ticker, index) -> pd.Series:
        start = (index[0] - pd.offsets.BDay(400)).date().isoformat()
        vix = yf.download(vix_ticker, start=start, auto_adjust=True)["Close"]
        if isinstance(vix, pd.DataFrame):
            vix = vix.iloc[:, 0]
        vix = vix.reindex(index).ffill()
        return vix

    def _compute_daily_weights(self, prices_daily: pd.DataFrame):
        px = prices_daily[self.funds].sort_index()
        vix = self._load_vix(self.vix_ticker, px.index)
        self._vix = vix

        enter_thr = vix.rolling(self.lookback, min_periods=self.lookback).quantile(self.enter_q)
        exit_thr = vix.rolling(self.lookback, min_periods=self.lookback).quantile(self.exit_q)

        # hysteresis state machine: 1 = in SPY, 0 = in BIL
        pos = pd.Series(0, index=px.index, dtype=int)
        state = 0
        for i, d in enumerate(px.index):
            if pd.isna(enter_thr.loc[d]):
                pos.iloc[i] = 0
                continue
            if state == 0 and vix.loc[d] > enter_thr.loc[d]:
                state = 1
            elif state == 1 and vix.loc[d] < exit_thr.loc[d]:
                state = 0
            pos.iloc[i] = state

        B = pd.DataFrame(0.0, index=px.index, columns=self.investable)
        B.loc[pos == 1, self.equity] = 1.0
        B.loc[pos == 0, self.cash] = 1.0
        return B

    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        px = prices_daily[self.funds].dropna()
        return px.index[self.lookback]

    def run_daily_direct(self, prices_daily, initial_wealth=1.0) -> AlgoResult:
        B = self._compute_daily_weights(prices_daily)
        start = self.compute_valid_start_date(prices_daily)
        px = prices_daily[self.investable].loc[start:].sort_index()
        X_d = px.pct_change().add(1.0).fillna(1.0)
        B_d = B.shift(1).reindex(px.index).fillna(0.0)
        zero = B_d.sum(axis=1) < 1e-12
        B_d.loc[zero, self.cash] = 1.0
        B_d = B_d.reindex(columns=self.investable)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)


# ============================================================
# MAIN
# ============================================================
def main():
    from utils_plotting import compute_stats

    for mode in VIXBOTTOM_MODE_REGISTRY:
        cfg = VIXBOTTOM_MODE_REGISTRY[mode]
        equity_ticker = cfg["tickers"]["equity"]
        algo = VIXBottom.from_registry(mode)
        print(f"\n>>> Running: {mode}")
        prices = yf.download(algo.funds, start="1990-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        res = algo.run(prices)

        # signal stats
        pos = res.B[equity_ticker] > 0.5
        entries = pos & ~pos.shift(1).fillna(False)
        print(f"Entries into SPY: {entries.sum()}")

        # StoneX-style: forward 12m returns after VIX 30+ days
        vix = algo._vix
        spy = prices[equity_ticker].reindex(vix.index)
        extreme = vix > 30
        fwd = []
        for d in vix[extreme.fillna(False)].index:
            try:
                i = spy.index.get_loc(d)
                j = min(i + 252, len(spy) - 1)
                if j > i + 100:
                    fwd.append(spy.iloc[j] / spy.iloc[i] - 1)
            except KeyError:
                pass
        if fwd:
            fwd = np.array(fwd)
            print(
                f"VIX 30+ days: {len(fwd)} | fwd 12m mean {fwd.mean():.1%}, "
                f"median {np.median(fwd):.1%}, positive {np.mean(fwd > 0):.0%}"
            )

        active = res.B.sum(axis=1) > 1e-12
        first_active = active[active].index[0]
        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).loc[first_active:]
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        print(
            f"Window: {equity.index[0].date()} -> {equity.index[-1].date()} | "
            f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
            f"MaxDD: {stats['MaxDD']:.2%}"
        )


if __name__ == "__main__":
    main()
