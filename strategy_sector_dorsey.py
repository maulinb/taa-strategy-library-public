#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper/site: Dorsey Wright (Dec 2016), "The Ups and Downs of Sector
    Rotation" (white paper).
  - URL: https://docs.pro.dorseywright.us-east-1.aws.nasdaq.com/X/j/f/Xjfmu27UfLzGUoP5.pdf
  - Replication status: labeled reconstruction (formation window was not
    extracted from the paper)
  - What was implemented: rank the French 48 industries by trailing momentum;
    hold the top quintile (top ~10 of 48) equal-weighted vs the bottom quintile;
    monthly rebalance.
  - Deviations: the survey entry did not extract the paper's exact formation
    window — we ASSUME a 6-month formation window and a 1-month holding period
    with monthly rebalance, documented below (flagged as assumption, not paper
    fact). 2 bps transaction costs applied (not in the paper).
  - Validation: Ours (1927-01->2026-08, French 48 VW, assumed 6m formation):
    dorsey_topq 13.96% / 0.75 / -82.34% vs claimed 14.1% ann. — remarkably
    close on the headline number; dorsey_bottomq 7.33% / 0.40 / -87.27% vs
    claimed 7.7%.

ALGORITHM INTUITION:
  Sector (industry) momentum: industries that have led over the past months
  keep leading because business-cycle exposure and slow information diffusion
  hit same-industry firms together. Holding the whole top quintile instead of
  a concentrated top-3 diversifies the momentum bet across leadership themes.

WHEN IT WORKS:
  Dispersed, trending markets where sector leadership is stable for months
  (mid-cycle expansions, commodity supercycles). The top-quintile basket
  captures the momentum premium with less single-theme concentration than
  top-3 selection.

WHEN IT DOESN'T:
  Reversal regimes and correlated selloffs: the top quintile is fully invested
  with market beta ~1, so it rides drawdowns down (2022, 2008). Momentum
  crashes (2009) hit as former laggards snap back.

PAPER-UNIQUE ITEMS:
  - Universe: French 48 industries, value-weighted
    (data/french_48_industry_vw.parquet); sentinel -99.99 treated as missing.
  - Selection: top quintile vs bottom quintile by momentum (10 of 48 each),
    equal-weighted; monthly rebalance, 1-month holding.
  - Formation window: 6 months — OUR ASSUMPTION (the paper's exact window was
    not extracted); flagged in ASSUMPTIONS.
  - Paper headline: top quintile 14.1% annualized vs bottom quintile 7.7% vs
    market 9.5% (top quintile vol 26.2% vs market 20.2%).
  - Replication status: labeled reconstruction (formation window assumed).

DRAWDOWN ANATOMY:
  - Episode: (filled from our run, 1927-2026)
    The top-quintile portfolio is fully invested in equities, so its worst
    drawdowns track the broad market's worst episodes (1930s, 2008, 2022)
    amplified by momentum concentration in whatever led the preceding rally.
    [inferred from strategy type; top-quintile MaxDD measured in validation]

WHERE TO FIND RESULTS:
  - Paper map: ~/workspace/sector_build/map_rows_A.csv (our result vs the
    source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD)
  - Strategy-specific: plots/strategy_sector_dorsey_<mode>.png dashboards

MAINTENANCE NOTE FOR AI AGENTS:
  If you modify this strategy's logic, thresholds, universe, rebalance
  rules, or data sources, you MUST update the documentation sections
  above to match. Specifically:
  - Logic/threshold change -> update ALGORITHM INTUITION and PAPER-UNIQUE ITEMS
  - New validation run -> update WHERE TO FIND RESULTS with new file paths
  - New drawdown episode observed -> append to DRAWDOWN ANATOMY
  - Regime behavior changed -> update WHEN IT WORKS / WHEN IT DOESN'T
  - Source correction -> update SOURCE block and ~/workspace/sector_build/map_rows_A.csv
  Do not leave stale documentation. A file whose docs contradict its code
  is worse than a file with no docs. When in doubt, mark a section
  "needs review" rather than leaving it wrong.
"""

import os
import sys

import numpy as np
import pandas as pd

from algo import Algo
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["SPY"],
    "fmp": [],
    "fred": [],
    "parquet": ["french_48_industry_vw.parquet"],
    "csv": [],
}

HERE = os.path.dirname(os.path.abspath(__file__))
PANEL_PATH = os.path.join(HERE, "data", "french_48_industry_vw.parquet")

FORM_MONTHS = 6  # formation window — OUR ASSUMPTION (paper window not extracted)
QUINTILE_N = 10  # top/bottom 10 of 48 ~ quintile
MIN_VALID_INDUSTRIES = 20
COST_BPS = 0.0002  # 2 bps on traded value

CITATIONS = {
    "Dorsey": ("Dorsey Wright (Dec 2016), 'The Ups and Downs of Sector Rotation' (white paper)."),
}

ASSUMPTIONS = [
    "A1: formation window = 6 months (paper's exact window not extracted; assumption).",
    "A2: quintile = 10 of 48 industries (48/5 = 9.6, rounded to 10).",
    "A3: equal-weight, monthly rebalance, 1-month holding, next-month execution.",
    "A4: 2 bps costs on traded value.",
]

# Per-algorithm ticker roles. The "universe" for these modes is the French 48
# industry panel (not a ticker list); roles are documented here as required.
_TICKERS = {
    "universe": "French-48 VW industry panel (data/french_48_industry_vw.parquet)",
    "cash": "none: fully-invested quintile portfolios (no defensive leg in paper)",
}

MODE_REGISTRY = {
    "dorsey_topq": {"mode": "dorsey_topq", "tickers": dict(_TICKERS)},
    "dorsey_bottomq": {"mode": "dorsey_bottomq", "tickers": dict(_TICKERS)},
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"DorseySectorRotation": ["dorsey_topq", "dorsey_bottomq"]}

MODE_PARAMS = list(MODE_REGISTRY)


def load_french48_vw():
    rets_pct = pd.read_parquet(PANEL_PATH)
    rets = rets_pct.replace(-99.99, np.nan) / 100.0
    return rets.sort_index()


from taa_common.metrics import monthly_stats_v3 as monthly_stats


class DorseySectorRotation(Algo):
    """Dorsey Wright (2016): top vs bottom momentum quintile on French 48.

    Modes:
      - "dorsey_topq": long top quintile (top 10 of 48) equal-weighted.
      - "dorsey_bottomq": long bottom quintile (bottom 10 of 48) equal-weighted.
    """

    PIT_MANAGED_UNIVERSE = True  # #25 follow-up: loads own panel; runner supplies minimal frame

    PRICE_TYPE = "absolute"

    def __init__(self, mode="dorsey_topq", config=None, **kwargs):
        super().__init__(**kwargs)
        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.universe_label = tickers["universe"]
        self.mode = mode
        self._panel = None

    @classmethod
    def from_registry(cls, mode="dorsey_topq", **kwargs):
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown Dorsey mode: {mode}")
        cfg = MODE_REGISTRY[mode].copy()
        cfg.update(kwargs)
        return cls(config=cfg, **cfg)

    def _panel_data(self, prices_daily=None):
        if self._panel is None:
            if prices_daily is not None:
                self._panel = prices_daily
            else:
                self._panel = load_french48_vw()
        return self._panel

    def _monthly_weights(self, rets):
        """Month-m weights from formation at m-1 (next-month execution).

        Library convention: B[t] = decision at close t (formation month);
        the runner/execution applies the t+1 lag (previously the formation
        was stored at the earning month, which the runner's shift then
        double-lagged — fixed Oct 2026).
        """
        cols = list(rets.columns)
        arr = rets.values
        n = len(rets)
        Bm = pd.DataFrame(0.0, index=rets.index, columns=cols)
        for m in range(FORM_MONTHS, n):
            f = m - 1  # formation at end of month m-1, earns month m
            window = arr[f - FORM_MONTHS + 1 : f + 1, :]
            valid = ~np.isnan(window).any(axis=0)
            if valid.sum() < MIN_VALID_INDUSTRIES:
                continue
            cum = np.prod(1.0 + window[:, valid], axis=0) - 1.0
            order = np.argsort(-cum)
            picks = [cols[np.flatnonzero(valid)[i]] for i in order]
            if self.mode == "dorsey_topq":
                sel = picks[:QUINTILE_N]
            else:
                sel = picks[-QUINTILE_N:]
            Bm.iloc[f, [cols.index(s) for s in sel]] = 1.0 / len(sel)
        first = next((m for m in range(n) if Bm.iloc[m].abs().sum() > 1e-12), None)
        if first is None:
            return Bm.iloc[0:0]
        return Bm.iloc[first:]

    def required_tickers(self):
        # Self-contained French-48 panel strategy: ignores the runner's
        # price frame. Return a benign ticker so the runner's non-empty
        # panel gate passes (the frame itself is unused).
        return ["SPY"]

    def run_monthly_direct(self, initial_wealth=1.0, prices_daily=None):
        rets = self._panel_data(prices_daily=prices_daily)
        Bm = self._monthly_weights(rets)
        r = rets.loc[Bm.index]
        # Bm[t] = decision at close t; earns from t+1.
        gross = (Bm.shift(1) * r.fillna(0.0)).sum(axis=1)
        traded = Bm.diff().abs().sum(axis=1).fillna(Bm.abs().sum(axis=1))
        net = gross - COST_BPS * traded
        equity = initial_wealth * (1.0 + net).cumprod()
        X = (1.0 + r).fillna(1.0)
        res = AlgoResult(X, Bm, initial_wealth=initial_wealth)
        res.mode = self.mode
        res._port_net = net
        res._equity = equity
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_monthly_direct()

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0):
        return self.run_monthly_direct(initial_wealth=initial_wealth, prices_daily=prices_daily)


def main():
    from utils_plotting import plot_standard_dashboard

    print("Dorsey Wright (2016) sector rotation — French 48 VW panel")
    rets = load_french48_vw()
    bench = (1.0 + rets.mean(axis=1)).cumprod()
    for mode in MODE_PARAMS:
        algo = DorseySectorRotation.from_registry(mode)
        res = algo.run_monthly_direct()
        equity = res._equity
        stats = monthly_stats(equity)
        print(
            f"{mode:16s} {stats['Start']} -> {stats['End']}  "
            f"CAGR={stats['CAGR']:7.2%} Sharpe={stats['Sharpe']:5.2f} "
            f"MaxDD={stats['MaxDD']:7.2%}"
        )
        out = os.path.join(HERE, "plots", f"strategy_sector_dorsey_{mode}.png")
        os.makedirs(os.path.dirname(out), exist_ok=True)
        try:
            plot_standard_dashboard(
                equity,
                bench.loc[equity.index],
                port_rets=pd.Series(res._port_net).reindex(equity.index),
                weights=res.B,
                title=f"Dorsey {mode}",
            )
            import matplotlib.pyplot as plt

            plt.savefig(out, dpi=110, bbox_inches="tight")
            plt.close()
        except Exception as e:
            print(f"  plot skipped: {e}")
    print("Paper headline: top quintile 14.1% ann. vs bottom 7.7% vs market 9.5%.")
    sys.exit(0)


if __name__ == "__main__":
    main()
