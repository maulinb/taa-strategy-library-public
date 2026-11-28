#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Daniel & Moskowitz (2016), "Momentum Crashes (JFE)"
  - URL: https://doi.org/10.1016/j.jfineco.2015.12.002
  - Status: labeled adaptation (SPY timing adaptation of the paper's
    cross-sectional WML rule — NOT a replication; status corrected Oct 12
    2026)
  - What we implemented: Bear=24m SPY<0; bear+lowvol: 50% SPY; bear+highvol: 50% short
  - Our deviations: Cross-sectional adapt to SPY timing
  - Validation: Ours: 8.70% / 0.54 / -42.23% (2002-01-31 -> 2026-10-09,
    after the 2026-10-12 calendar-label fix below)
  - 2026-10-12 fix: scalar signal lookups used trading-day month-end
    labels on calendar-labeled series -> KeyError -> continue -> 36.4% of
    months spuriously at 0% invested. Labels now rolled to calendar
    month-end; 7.8% of months at zero, all warmup/NaN. Also added the
    standard run() (was run_daily_direct-only, skipped by the runner).
    NOTE: the concurrent C2/C3 workstream removed the inner .shift(1)
    from the daily weight expansion (single 1-day lag via the runner's
    shift instead of a double lag); validation numbers above reflect the
    combined code.
  - 2026-10-12 fix (audit): main() computed validation returns from
    unshifted B (1-day lookahead vs the runner); now applies shift(1).
    Before -> after on 2009-06-30->2026-10-12, yfinance: 14.11%/0.86/
    -33.72% -> 14.13%/0.86/-33.72% (negligible — monthly rebalance).
    Also fixed doc typo: bear+high-vol is 50% SH / 50% BIL, not "150% BIL".

Daniel-Moskowitz Bear-Indicator Dynamic (2016, SPY adaptation)
===============================================================
Daniel & Moskowitz (2016). "Momentum Crashes and the Behavior of
Momentum." Journal of Financial Economics 122(2):221-247.

Paper (cross-sectional WML):
  - Bear-market indicator = 1 if cumulative market return over past
    24 months is negative
  - Ex-ante variance = variance of daily returns over preceding 126 days
  - Dynamic weight scales with bear-indicator × variance interaction
  - "Approximately doubles the alpha and Sharpe ratio" of static momentum

SPY adaptation (labeled):
  - Bear state: 24m SPY cumulative return < 0
  - High vol: 126d realized vol > median
  - Position:
      Normal (not bear): 100% SPY
      Bear + low vol: 50% SPY / 50% BIL (reduce)
      Bear + high vol: 50% SH (inverse equity) / 50% BIL (invert)
  - Monthly rebalance

Modes:
  dm_bear_dynamic  - as above

Note: Paper is cross-sectional momentum; this adapts the bear-state
logic to single-asset SPY timing. Labeled adaptation.

ALGORITHM INTUITION:
  Adapts Daniel & Moskowitz (2016) momentum-crash logic to single-asset SPY timing: bull state -> 100% SPY; bear + low vol -> 50/50 SPY/BIL; bear + high vol -> short SPY. Bets momentum crashes are telegraphed by the bear state plus volatility, and that shorting into them pays.

WHEN IT WORKS:
  Volatile regime-switching markets where static allocation would suffer — the adaptation moves to defense before deep drawdowns and re-risks for recoveries. Validated: Ours: 8.70% / 0.54 / -42.23% (2002-2026)

WHEN IT DOESN'T:
  Whipsaw regimes where the adaptation triggers too often, generating turnover without benefit. Adaptation rules add parameters that can overfit to historical regime patterns that don't repeat.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: Cross-sectional adapt to SPY timing Replication status: labeled adaptation. Key parameters from source: 50%, 50%.

DRAWDOWN ANATOMY:
  - Episode: Whipsaw regimes: repeated -3% to -8% adaptation losses
    Cause: whipsaw
    Mechanism: The adaptation rule triggers defensive shifts on noise, then re-risks into continued chop. Each adaptation cycle costs turnover and timing slippage without capturing a real regime change.
    Recovery: Quick per-episode, but cumulative drag compounds in trendless markets.
    Lesson: Adaptive allocation needs a real regime to adapt to. In trendless chop, the adaptation IS the cost — consider whether the adaptation rule has a deadband or confirmation requirement.
    [inferred from strategy type]
  - Episode: 2020: adaptation lag in V-recovery
    Cause: V-shaped recovery
    Mechanism: Defensive adaptation triggered correctly into the crash, but the re-risking rule (requiring sustained calm or momentum recovery) lagged the violent rebound by weeks to months.
    Recovery: Re-risked late; missed the fastest gains.
    Lesson: Adaptive strategies are asymmetric: fast to defend, slow to re-risk. This is by design, but in V-recoveries it's expensive. Don't override mid-episode, but size knowing this failure mode.
    [observed 2020 across adaptive strategies]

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

import numpy as np
import pandas as pd
import yfinance as yf

from algo import Algo
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "SH", "SPY"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

CITATIONS = {
    "DanielMosk": ("Daniel & Moskowitz (2016). Momentum Crashes. JFE 122(2):221-247. SPY adaptation."),
}

ASSUMPTIONS = [
    "A1: Cross-sectional WML adapted to single-asset SPY timing.",
    "A2: Bear = 24m cumulative SPY < 0; high vol = 126d vol > median.",
    "A3: Bear+highvol => -50% SPY (short); bear+lowvol => 50% SPY.",
]

# Per-algorithm ticker roles — each MODE_PARAMS entry carries its own
# "tickers" dict. Algo logic reads tickers from self.config["tickers"],
# never from literals. Role names are strategy-specific.
MODE_PARAMS = {
    "dm_bear_dynamic": {
        "tickers": {
            "long": "SPY",  # long leg (bear-indicator signal asset)
            "short": "SH",  # inverse equity (bear + high-vol leg)
            "cash": "BIL",  # T-bill cash (de-risked remainder)
        },
    },
}


class DanielMoskowitzBear(Algo):
    """Daniel-Moskowitz bear-indicator dynamic (SPY adapt)."""

    PRICE_TYPE = "absolute"

    def __init__(self, mode="dm_bear_dynamic", config=None, **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.long = tickers["long"]
        self.short = tickers["short"]
        self.cash = tickers["cash"]
        self.tickers = [self.long, self.short, self.cash]
        self.investable = list(self.tickers)
        self.all_assets = list(self.tickers)

    @classmethod
    def from_registry(cls, mode="dm_bear_dynamic", **kwargs):
        if mode not in MODE_PARAMS:
            raise ValueError(f"Unknown DanielMoskowitzBear mode: {mode}")
        cfg = MODE_PARAMS[mode].copy()
        return cls(mode=mode, config=cfg, **kwargs)

    def run_daily_direct(self, prices_daily, initial_wealth=1.0):
        px = prices_daily[[self.long, self.cash]].dropna(how="all")
        px_m = px.dropna(how="all").resample("ME").last()

        # 24m cumulative return
        r24 = px_m[self.long].pct_change(24)
        # 126d vol (monthly sampling)
        vol126 = px[self.long].pct_change().rolling(126).std() * np.sqrt(252)
        vol126_m = vol126.dropna(how="all").resample("ME").last()
        vol_median = vol126_m.rolling(60).median()  # 5yr median

        month_ends = px.dropna(how="all").groupby(px.dropna(how="all").index.to_period("M")).tail(1).index
        month_ends = month_ends[month_ends >= px_m.index[24]]

        Bm = pd.DataFrame(0.0, index=month_ends, columns=self.tickers)
        for me in month_ends:
            me_ts = pd.Timestamp(me)
            # month_ends are trading-day labels; r24/vol126_m/vol_median are
            # calendar-month labeled. Roll to the calendar month-end so the
            # scalar .loc lookups hit (trading-day labels raise KeyError and
            # silently leave the row at 0% invested).
            me_cal = me_ts + pd.offsets.MonthEnd(0)
            try:
                bear = r24.loc[me_cal] < 0
                vol = vol126_m.loc[me_cal]
                med = vol_median.loc[me_cal]
                high_vol = vol > med if not pd.isna(vol) and not pd.isna(med) else False
            except KeyError:
                continue
            if pd.isna(bear):
                continue

            row = pd.Series(0.0, index=self.tickers)
            if not bear:
                row[self.long] = 1.0
            elif bear and not high_vol:
                row[self.long] = 0.5
                row[self.cash] = 0.5
            else:  # bear + high vol: invert
                row[self.short] = 0.5
                row[self.cash] = 0.5
                # Note: 50% short + 50% cash = net -50% exposure
            Bm.loc[me] = row

        combined = Bm.index.union(px.index).sort_values()
        B_d = Bm.reindex(combined).ffill().reindex(px.index).fillna(0.0)

        X_d = prices_daily[self.tickers].pct_change(fill_method=None).add(1.0).fillna(1.0)
        X_d = X_d.reindex(px.index).fillna(1.0)
        B_d = B_d.reindex(px.index).fillna(0.0)

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        """Standard runner interface: Algo.run(prices) -> AlgoResult.

        Strips leading rows until SPY/SH/BIL all have valid data, then
        runs the daily-direct backtest.
        """
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)


MODE_REGISTRY = {k: DanielMoskowitzBear for k in MODE_PARAMS}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"DanielMoskowitzBear": ["dm_bear_dynamic"]}


def main():
    from utils_plotting import compute_stats

    print("Downloading tickers...")
    tickers = list(MODE_PARAMS["dm_bear_dynamic"]["tickers"].values())
    px = yf.download(tickers, start="2000-01-01", auto_adjust=True)["Close"]
    if isinstance(px.columns, pd.MultiIndex):
        px.columns = px.columns.get_level_values(-1)
    px = px.ffill()
    for mode in MODE_PARAMS:
        algo = DanielMoskowitzBear.from_registry(mode)
        res = algo.run_daily_direct(px)
        port = (res.B.shift(1) * (res.X - 1)).sum(axis=1)  # runner conv.
        equity = (1 + port).cumprod()
        first = (res.B.abs().sum(axis=1) > 1e-12).idxmax()
        equity = equity.loc[first:]
        stats = compute_stats(equity)
        print(
            f"{mode:16s} {first.date()} -> {equity.index[-1].date()}  "
            f"{stats['CAGR']:6.2%} / {stats['Sharpe']:.2f} / {stats['MaxDD']:7.2%}"
        )


if __name__ == "__main__":
    main()
