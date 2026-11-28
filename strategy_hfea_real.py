#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Bogleheads (2019), "Hedgefundie's Excellent Adventure (real tickers)"
  - URL: https://www.bogleheads.org/forum/viewtopic.php?t=272007
  - Status: verified replication
  - What we implemented: 55% UPRO / 45% TMF, quarterly rebalance, REAL tickers
  - Our deviations: 2022 broke the stock/bond correlation
  - Validation: Ours: 22.70% / 0.77 / -67.88% (2009-2026, real)

Hedgefundie's Excellent Adventure (Real Tickers)
=================================================
The famous Bogleheads thread strategy, implemented with REAL tickers
(UPRO/TMF) not synthetic leverage.

Rules:
  - 55% UPRO (3x S&P 500) / 45% TMF (3x Long Treasury)
  - Quarterly rebalance
  - Alternative: 40/60 variant

Source: Bogleheads forum thread; Optimized Portfolio live tracking
since Oct 2019 (real money).

Real-ticker validation (Bogleheads 2010-2019, $50k start):
  90/10 UPRO/TMF → $662,144 (best); 100% UPRO → $636,166

Caveat (Summit Ward): Original simulated backtest 16.71% / -49.22%
MaxDD was SHALLower than S&P's -50.97% — "precisely the claim that
stopped holding" in 2022 when stocks AND bonds crashed together.

Modes:
  hfea_55_45  - classic 55/45 quarterly
  hfea_40_60  - conservative 40/60 quarterly
  sso_2x      - SSO 2x S&P buy-and-hold (real ticker)

ALGORITHM INTUITION:
  Hedgefundie's Excellent Adventure (Bogleheads 2019): static 55% UPRO / 45% TMF, rebalanced quarterly, real tickers. Bets the stock/bond negative correlation plus rebalancing harvests the leveraged risk premium — 2022 broke the correlation and the strategy with it.

WHEN IT WORKS:
  Long stretches where stocks and bonds stay negatively correlated — the bond leg cushions equity drawdowns and quarterly rebalancing harvests the leveraged risk premium. 2010-2021 was the golden era.

WHEN IT DOESN'T:
  Regimes where stocks and bonds fall together (2022) — the correlation the strategy depends on inverts and both leveraged legs compound losses. Drawdowns can exceed -60%.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: 2022 broke the stock/bond correlation Replication status: verified. Key parameters from source: 55%, 45%.

DRAWDOWN ANATOMY:
  - Episode: 2022: -60% to -80% for 3x equity strategies
    Cause: volatility decay + grinding bear
    Mechanism: Daily-reset leverage in a choppy downtrend: down 2% one day (-6% at 3x), up 2% the next (+6% on the smaller base) = permanent decay. The grinding bear maximized decay while the trend signal whipsawed.
    Recovery: Requires 300-400% gains from the bottom — effectively permanent impairment for buy-and-hold leveraged.
    Lesson: Leveraged strategies are only viable with a timing signal that avoids the worst days AND the chop. In sideways/high-vol regimes, turn OFF — decay will eat the strategy alive.
    [observed 2022; volatility decay is mathematical]
  - Episode: Mar 2020: -50% to -70% in weeks for mistimed 3x exposure
    Cause: flash crash
    Mechanism: Full leveraged exposure into a 35% drawdown = 70%+ loss before any signal can react. Daily leverage has no circuit breaker.
    Recovery: Mathematically near-impossible from buy-and-hold; requires the timing signal to have exited first.
    Lesson: The timing signal is the entire strategy — leverage without a proven crash-avoidance signal is speculation, not investing.
    [observed Mar 2020]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific: none — see paper map and full library run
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

import pandas as pd
import yfinance as yf

from algo import Algo
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["SSO", "TMF", "UPRO"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

CITATIONS = {
    "HFEA": ("Bogleheads Hedgefundie's Excellent Adventure. Real-ticker UPRO/TMF implementation."),
}

ASSUMPTIONS = [
    "A1: Real UPRO/TMF/SSO tickers (not synthetic).",
    "A2: Quarterly rebalance to target weights.",
    "A3: UPRO inception Jun 2009; TMF Apr 2009; SSO Jun 2006.",
]

# Per-algorithm ticker roles — each MODE_PARAMS entry carries its own
# "tickers" dict. Algo logic reads tickers from self.config["tickers"],
# never from literals. Role names are strategy-specific.
MODE_PARAMS = {
    "hfea_55_45": {"w_upro": 0.55, "w_tmf": 0.45, "tickers": {"equity": "UPRO", "bond": "TMF"}},
    "hfea_40_60": {"w_upro": 0.40, "w_tmf": 0.60, "tickers": {"equity": "UPRO", "bond": "TMF"}},
    "sso_2x": {"w_upro": 0.0, "w_tmf": 0.0, "tickers": {"equity": "SSO"}},
}


class HFEAReal(Algo):
    """HFEA with real tickers."""

    PRICE_TYPE = "absolute"

    def __init__(self, mode="hfea_55_45", config=None, **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        params = MODE_PARAMS[mode]
        self.w_upro = params["w_upro"]
        self.w_tmf = params["w_tmf"]
        # sso_2x holds only the equity leg; HFEA modes hold equity + bond
        self.equity = tickers["equity"]
        self.bond = tickers.get("bond")
        self.tickers = [t for t in (self.equity, self.bond) if t]
        self.investable = list(self.tickers)
        self.all_assets = list(self.tickers)

    def init_weights(self, columns):
        """Initial weights: all zeros (uninvested) until first signal fires.
        Required by Algo.weights() runner path."""
        return pd.Series(0.0, index=columns)

    @classmethod
    def from_registry(cls, mode="hfea_55_45", **kwargs):
        cfg = MODE_PARAMS[mode].copy()
        return cls(mode=mode, config=cfg, **kwargs)

    def run_daily_direct(self, prices_daily, initial_wealth=1.0):
        px = prices_daily[self.tickers].dropna(how="all")
        # Quarterly rebalance dates
        qtr_ends = px.groupby([px.index.year, px.index.quarter]).tail(1).index

        Bm = pd.DataFrame(0.0, index=qtr_ends, columns=self.tickers)
        for qe in qtr_ends:
            row = pd.Series(0.0, index=self.tickers)
            if self.mode == "sso_2x":
                row[self.equity] = 1.0
            else:
                row[self.equity] = self.w_upro
                row[self.bond] = self.w_tmf
            Bm.loc[qe] = row

        combined = Bm.index.union(px.index).sort_values()
        B_d = Bm.reindex(combined).ffill().reindex(px.index).fillna(0.0)

        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        """Standard runner interface: Algo.run(prices) -> AlgoResult.

        Added 2026-10-12 (CRITICAL): the class defined run_daily_direct()
        but no run(), so the base Algo.run() -> weights() -> init_step path
        raised AttributeError in the standard runner.
        """
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        res = self.run_daily_direct(S_clean)
        self._last_result = res
        return res


MODE_REGISTRY = {k: HFEAReal for k in MODE_PARAMS}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"HFEAReal": ["hfea_55_45", "hfea_40_60", "sso_2x"]}


def main():
    from utils_plotting import compute_stats

    for mode in MODE_PARAMS:
        tickers = list(MODE_PARAMS[mode]["tickers"].values())
        print(f"\nDownloading {tickers}...")
        px = yf.download(tickers, start="2009-01-01", auto_adjust=True)["Close"]
        if isinstance(px.columns, pd.MultiIndex):
            px.columns = px.columns.get_level_values(-1)
        px = px.ffill().dropna()
        algo = HFEAReal.from_registry(mode)
        res = algo.run_daily_direct(px)
        port = (res.B * (res.X - 1)).sum(axis=1)
        equity = (1 + port).cumprod()
        first = (res.B.abs().sum(axis=1) > 1e-12).idxmax()
        equity = equity.loc[first:]
        stats = compute_stats(equity)
        print(
            f"{mode:12s} {first.date()} -> {equity.index[-1].date()}  "
            f"{stats['CAGR']:6.2%} / {stats['Sharpe']:.2f} / {stats['MaxDD']:7.2%}"
        )


if __name__ == "__main__":
    main()
