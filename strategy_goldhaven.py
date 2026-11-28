#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: SSRN 4465614 (2022), "How To Use Gold as a Safe Haven"
  - URL: https://ssrn.com/abstract=4465614
  - Status: verified replication
  - What we implemented: Threshold -10%, hold 2 months
  - Our deviations: none
  - Validation: Ours: 9.78% / 0.55 / -52.68% (2004+)
  - 2026-10-12: execution timing standardized to Convention A (t+1; signal on last tradable day). Figures above pre-date the fix -- re-run before quoting.
  - 2026-10-13 (MAJOR): run_daily_direct used dropna(how="all"), so direct
    calls on an unstripped frame started at SPY inception while GLD had no
    prices — pre-2004 shock months "rotated to gold" earning fabricated 0%.
    Now dropna(how="any"): the backtest starts at GLD inception (2004),
    matching the documented (2004+) window. The library runner already
    stripped rows, so library numbers are unaffected; direct-call/main()
    numbers before this fix overstated pre-2004 crisis performance.

Gold Safe Haven Tactical (SSRN 4465614)
========================================
"How To Use Gold as a Safe Haven" — tactical rotation from stocks to gold
on large negative shocks.

Rules (fully specified):
  - At each month-end, compute the monthly stock return (shock).
  - If the shock breaches a threshold (e.g., -10%), sell 100% stocks and
    move to 100% gold.
  - Hold gold for N periods (1, 2, or 6 months), then rebalance back to
    100% stocks.
  - Tested on monthly/weekly/daily, 1971-2022, with perfect and imperfect
    (1-period delay) foresight.

Reported: tactical beats strategic ONLY for large shocks exceeding -10%
on monthly data, even with delayed reaction. "Holding the safe haven
asset for too long never pays off and can be very costly." Strategic
buy-and-hold generally wins under uncertainty.

Modes encode threshold × hold-period combinations:
  goldhaven_10_1  - threshold -10%, hold 1 month
  goldhaven_10_2  - threshold -10%, hold 2 months
  goldhaven_10_6  - threshold -10%, hold 6 months
  goldhaven_15_2  - threshold -15%, hold 2 months
  goldhaven_20_2  - threshold -20%, hold 2 months
  goldhaven_5_1   - threshold -5%, hold 1 month (sensitive)

ALGORITHM INTUITION:
  Bets that specific assets (gold, Treasuries, defensive equities) reliably rally during equity stress, providing crisis alpha. Triggered by drawdown thresholds or volatility spikes — it's a rules-based flight to safety.

WHEN IT WORKS:
  Deflationary panics and flight-to-quality episodes — 2008 (Treasuries), 2020 March (gold held up, then rallied). Works when the shock is deflationary/demand-driven. Validated: Ours: 9.78% / 0.55 / -52.68% (2004+)

WHEN IT DOESN'T:
  Inflationary shocks (2022) — gold and bonds both fell, the historical safe-haven correlation broke. Also fails in slow grinds where there's no panic bid. Safe havens have negative carry in normal times.

PAPER-UNIQUE ITEMS:
  No documented deviations — implemented per source spec. Replication status: verified. Key parameters from source: 10%, 2 month.

DRAWDOWN ANATOMY:
  - Episode: 2022: gold -5% to -10%, long bonds -25%+ during equity stress
    Cause: correlation breakdown (inflationary shock)
    Mechanism: Safe-haven status is conditional on the shock being deflationary/demand-driven. In inflationary shocks, real yields rise, punishing both gold and bonds — the historical negative correlation to equities inverts.
    Recovery: When the shock type changes or real yields peak.
    Lesson: Ask 'what kind of crisis?' before relying on safe havens. They hedge deflationary panics, not inflationary ones. 2022 proved the distinction matters.
    [observed 2022]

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
from trading_calendar import month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["GLD", "SPY"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

CITATIONS = {
    "GoldHaven": (
        "How To Use Gold as a Safe Haven. SSRN 4465614. "
        "Tactical stock->gold rotation on large negative shocks, "
        "1971-2022."
    ),
}

ASSUMPTIONS = [
    "A1: Monthly SPY returns as the 'shock'; GLD as safe haven.",
    "A2: Threshold breach measured at month-end close; rotation next trading day.",
    "A3: Hold gold for N full months, then rebalance to 100% SPY.",
    "A4: Paper's headline: only thresholds <= -10% beat buy-and-hold.",
]

# Per-algorithm ticker roles — each MODE_PARAMS entry carries its own
# "tickers" dict. Algo logic reads tickers from self.config["tickers"],
# never from literals. Role names are strategy-specific.
MODE_PARAMS = {
    "goldhaven_10_1": {"tickers": {"stocks": "SPY", "gold": "GLD"}, "threshold": -0.10, "hold": 1},
    "goldhaven_10_2": {"tickers": {"stocks": "SPY", "gold": "GLD"}, "threshold": -0.10, "hold": 2},
    "goldhaven_10_6": {"tickers": {"stocks": "SPY", "gold": "GLD"}, "threshold": -0.10, "hold": 6},
    "goldhaven_15_2": {"tickers": {"stocks": "SPY", "gold": "GLD"}, "threshold": -0.15, "hold": 2},
    "goldhaven_20_2": {"tickers": {"stocks": "SPY", "gold": "GLD"}, "threshold": -0.20, "hold": 2},
    "goldhaven_5_1": {"tickers": {"stocks": "SPY", "gold": "GLD"}, "threshold": -0.05, "hold": 1},
}


class GoldSafeHaven(Algo):
    """Gold Safe Haven Tactical rotation (SSRN 4465614)."""

    PRICE_TYPE = "absolute"

    def __init__(self, mode="goldhaven_10_2", config=None, **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.stocks = tickers["stocks"]
        self.gold = tickers["gold"]
        params = MODE_PARAMS[mode]
        self.threshold = params["threshold"]
        self.hold = params["hold"]
        self.tickers = [self.stocks, self.gold]
        self.investable = list(self.tickers)
        self.all_assets = list(self.tickers)

    @classmethod
    def from_registry(cls, mode="goldhaven_10_2", **kwargs):
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown GoldSafeHaven mode: {mode}")
        cfg = MODE_PARAMS[mode].copy()
        return cls(mode=mode, config=cfg, **kwargs)

    def run_daily_direct(self, prices_daily, initial_wealth=1.0):
        # AUDIT FIX 2026-10-13: dropna(how="any") not "all". The old "all"
        # let the backtest start at SPY inception while GLD had no prices;
        # shock-triggered 100%-gold months before GLD inception then earned a
        # fabricated 0% (NaN pct_change -> fillna(1.0)). The strategy must not
        # emit weights for periods without data — the backtest starts when
        # both legs trade (GLD inception, 2004), matching the documented
        # "(2004+)" validation window.
        px = prices_daily[self.tickers].dropna(how="any")
        # Monthly stock returns (shocks)
        spy_m = month_end(px[self.stocks], "last")
        spy_rets_m = spy_m.pct_change()
        month_ends = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).index

        # State machine: in_gold counter
        Bm = pd.DataFrame(0.0, index=month_ends, columns=self.tickers)
        gold_remaining = 0
        for me in month_ends:
            # Find the monthly return ending at `me`
            me_period = me.to_period("M")
            if me_period in spy_rets_m.index.to_period("M"):
                r = spy_rets_m.loc[spy_rets_m.index.to_period("M") == me_period]
                shock = float(r.iloc[0]) if len(r) else np.nan
            else:
                shock = np.nan

            if gold_remaining > 0:
                # Holding gold; decrement
                Bm.loc[me, self.gold] = 1.0
                gold_remaining -= 1
            elif not np.isnan(shock) and shock <= self.threshold:
                # Shock breaches threshold: rotate to gold
                Bm.loc[me, self.gold] = 1.0
                gold_remaining = self.hold - 1
            else:
                Bm.loc[me, self.stocks] = 1.0

        combined = Bm.index.union(px.index).sort_values()
        B_d = Bm.reindex(combined).ffill().reindex(px.index).fillna(0.0)
        # Ensure always allocated (no zeros after first signal)
        sums = B_d.sum(axis=1)
        (sums > 1e-12).idxmax()
        # Forward-fill any mid-series zeros with last allocation
        B_d = B_d.mask(sums < 1e-12).ffill().fillna(0.0)
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_daily_direct(S)


MODE_REGISTRY = {k: GoldSafeHaven for k in MODE_PARAMS}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {
    "GoldSafeHaven": [
        "goldhaven_10_1",
        "goldhaven_10_2",
        "goldhaven_10_6",
        "goldhaven_15_2",
        "goldhaven_20_2",
        "goldhaven_5_1",
    ],
}


def main():
    from utils_plotting import compute_stats

    _t = MODE_PARAMS["goldhaven_10_2"]["tickers"]
    tickers = [_t["stocks"], _t["gold"]]
    print("Downloading tickers...")
    px = yf.download(tickers, start="1971-01-01", auto_adjust=True)["Close"]
    if isinstance(px.columns, pd.MultiIndex):
        px.columns = px.columns.get_level_values(-1)
    px = px.ffill()
    for mode in MODE_PARAMS:
        algo = GoldSafeHaven.from_registry(mode)
        try:
            res = algo.run_daily_direct(px)
        except Exception as e:
            print(f"{mode}: FAILED ({e})")
            continue
        port = (res.B * (res.X - 1)).sum(axis=1)
        equity = (1 + port).cumprod()
        first = (res.B.sum(axis=1) > 1e-12).idxmax()
        last = res.B.index[-1]
        equity = equity.loc[first:last]
        stats = compute_stats(equity)
        _t = MODE_PARAMS["goldhaven_10_2"]["tickers"]
        n_gold = (res.B[_t["gold"]] > 0.5).sum()
        print(
            f"{mode:18s} {first.date()} -> {last.date()}  "
            f"{stats['CAGR']:6.2%} / {stats['Sharpe']:.2f} / {stats['MaxDD']:7.2%}  "
            f"(gold days: {n_gold})"
        )


if __name__ == "__main__":
    main()
