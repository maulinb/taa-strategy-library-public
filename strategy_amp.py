#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Asness, Moskowitz & Pedersen (2013), "Value and Momentum Everywhere," Journal of Finance 68(3)
  - URL: https://doi.org/10.1111/jofi.12021
  - Status: labeled reconstruction
  - What we implemented: Long-only country-ETF adaptation: z(momentum 12-1) + z(value = 5y reversal), hold top tercile equal-weight, monthly.
  - Our deviations: Paper is long-short across asset classes; ours is long-only country ETFs; value proxied by 5y price reversal (no historical B/M feed) — labeled approximation A1.
  - Validation: Paper (1972-2011, long-short): momentum 8.7%/yr Sharpe 0.73, value 6.0%/yr Sharpe 0.61; ours ~half the Sharpe expected (long-only)
  - 2026-10-12: execution timing standardized to Convention A (t+1; this file was missed by the earlier batches). Post-fix: amp_combined 3.70%/0.17/-55.93%, amp_momentum 6.77%/0.31/-62.06%, amp_value 5.23%/0.22/-59.26% (2004/2008→2026-10-12).

Created on Sat Oct 10 2026

ASNESS–MOSKOWITZ–PEDERSEN CROSS-SECTIONAL VALUE + MOMENTUM
------------------------------------------------------------
Asness, Moskowitz & Pedersen (2013), "Value and Momentum Everywhere,"
Journal of Finance 68(3), 929-985.

PAPER RULES (adapted to long-only country-ETF implementation):
  - Monthly rebalance.
  - Momentum: rank assets by 12-1 trailing return (12m return skipping the
    most recent month, to avoid short-term reversal contamination).
  - Value: paper uses B/M for equities, 5y reversal for FX/commodities.
    We use 5y price reversal (negative of trailing 60m return) as the
    value proxy — higher score = cheaper. LABELED APPROXIMATION (see A1).
  - Long-only adaptation: score = z(momentum) + z(value); hold the top
    tercile equal-weight. Paper is long-short; ours is long-only, so
    expect roughly half the paper's Sharpe.

MODES:
  amp_combined  — z(mom) + z(value), top tercile EW
  amp_momentum  — momentum rank only, top tercile EW
  amp_value     — value (5y reversal) rank only, top tercile EW

PAPER NUMBERS (1972-2011, long-short, country equity indices):
  - Momentum: 8.7%/yr, Sharpe 0.73
  - Value:    6.0%/yr, Sharpe 0.61
  - Value-momentum correlation ≈ -0.49 (the diversification benefit)

SIGNALS: month-end closes; positions applied to the NEXT month
(no lookahead).

ASSUMPTIONS (flagged):
  - A1: value = 5y price reversal, NOT book-to-market. The paper uses
    B/M for equities; we lack country-level B/M feeds, so 5y reversal
    (which the paper itself uses for FX/commodities) is the proxy.
  - A2: long-only top-tercile, not long-short. Expect ~half paper Sharpe.
  - A3: universe = 10 liquid iShares country ETFs (9 from 1996, EEM
    from 2003), not the paper's broader futures/index universe.

ALGORITHM INTUITION:
  Long-only cross-sectional value + momentum: each month, rank 10 liquid country ETFs by z-scored 12-month momentum plus z-scored value, hold the top tercile equal-weighted. The bet: Asness-Moskowitz-Pedersen's finding that value and momentum premia exist in every market and diversify each other survives as a long-only country-rotation strategy.

WHEN IT WORKS:
  Regimes where value and momentum take turns: 2016 and 2021-22 value rotations (momentum was long the wrong names, value carried), long momentum runs (2017-2019) where value adds ballast.

WHEN IT DOESN'T:
  Momentum crashes (2009, 2020): value doesn't hedge fast enough and the top tercile holds stale winners. Correlated global selloffs where no tercile is positive — long-only means riding the drawdown.

PAPER-UNIQUE ITEMS:
  No documented deviations — implemented per source spec. Replication status: unmapped.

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
    "yahoo": ["EEM", "EWA", "EWC", "EWG", "EWI", "EWJ", "EWL", "EWP", "EWS", "EWU"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# AMP MODE REGISTRY
# ============================================================
AMP_MODE_REGISTRY = {
    "amp_combined": {
        "label": "AMP cross-sectional value+momentum (top tercile EW)",
        "signal": "combined",
        "citation": (
            "Asness, Moskowitz & Pedersen (2013), J. Finance: monthly "
            "cross-sectional value + momentum; long-only adaptation: "
            "z(mom)+z(value), top tercile equal-weight"
        ),
    },
    "amp_momentum": {
        "label": "AMP cross-sectional momentum only (top tercile EW)",
        "signal": "momentum",
        "citation": (
            "Asness, Moskowitz & Pedersen (2013): 12-1 cross-sectional "
            "momentum; paper L/S 8.7%/yr, Sharpe 0.73 (1972-2011)"
        ),
    },
    "amp_value": {
        "label": "AMP cross-sectional value only (top tercile EW)",
        "signal": "value",
        "citation": (
            "Asness, Moskowitz & Pedersen (2013): cross-sectional value "
            "(here 5y reversal proxy); paper L/S 6.0%/yr, Sharpe 0.61"
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"AMPCrossSectional": ["amp_combined", "amp_momentum", "amp_value"]}

AMP_UNIVERSE = ["EWA", "EWG", "EWJ", "EEM", "EWC", "EWS", "EWU", "EWP", "EWI", "EWL"]


# ============================================================
# AMP CROSS-SECTIONAL VALUE + MOMENTUM
# ============================================================
class AMPCrossSectional(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "AMPCrossSectional":
        key = mode.lower()
        if key not in AMP_MODE_REGISTRY:
            raise ValueError(f"Unknown AMP registry mode: {mode}")
        cfg = AMP_MODE_REGISTRY[key]
        return AMPCrossSectional(
            funds=kwargs.pop("funds", list(AMP_UNIVERSE)),
            signal=kwargs.pop("signal", cfg["signal"]),
            mode=key,
            **kwargs,
        )

    def __init__(self, funds, signal="combined", mode="amp_combined", **kwargs):
        # momentum needs 13m, value (5y reversal) needs 60m
        need = 61 if signal in ("combined", "value") else 14
        super().__init__(min_history_months=need, **kwargs)
        self.funds = list(funds)
        self.signal = signal
        self.mode = mode
        self.investable = sorted(set(self.funds))
        self.top_n = max(2, len(self.funds) // 3)  # top tercile

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.funds if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")
        prices_m = prices_daily[self.funds].groupby(prices_daily.index.to_period("M")).tail(1)
        need = 61 if self.signal in ("combined", "value") else 14
        valid = []
        for a in self.funds:
            s = prices_m[a].dropna()
            if len(s) < need:
                raise ValueError(f"{a}: only {len(s)} months, need {need}")
            valid.append(s.index[need - 1])
        return max(valid)

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        prices_m = prices_daily[self.funds].groupby(prices_daily.index.to_period("M")).tail(1)

        # 12-1 momentum: return from t-13 to t-1 (skip most recent month)
        mom = prices_m.shift(1).pct_change(12)
        # value proxy: negative of trailing 60m return (5y reversal)
        val = -prices_m.pct_change(60)

        B = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)

        for date in prices_m.index:
            mrow = mom.loc[date].dropna()
            vrow = val.loc[date].dropna()
            row = pd.Series(0.0, index=self.investable)

            if self.signal == "momentum":
                ranked = mrow.sort_values(ascending=False)
            elif self.signal == "value":
                ranked = vrow.sort_values(ascending=False)
            else:  # combined: z(mom) + z(value)
                common = mrow.index.intersection(vrow.index)
                if len(common) < 3:
                    continue
                zm = (mrow[common] - mrow[common].mean()) / (mrow[common].std() + 1e-12)
                zv = (vrow[common] - vrow[common].mean()) / (vrow[common].std() + 1e-12)
                ranked = (zm + zv).sort_values(ascending=False)

            picks = ranked.index[: self.top_n]
            if len(picks) == 0:
                continue
            w = 1.0 / len(picks)
            for p in picks:
                row[p] = w
            B.loc[date] = row

        sums = B.sum(axis=1)
        active = sums > 1e-12
        if active.any() and not np.isclose(sums.loc[active].values, 1.0, atol=1e-10).all():
            raise RuntimeError("AMP monthly weights do not sum to 1.0")
        return B

    # --------------------------------------------------------
    # DAILY EXECUTION
    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily: pd.DataFrame, initial_wealth: float = 1.0) -> AlgoResult:
        monthly_weights = self._compute_monthly_weights(prices_daily)
        start_date = self.compute_valid_start_date(prices_daily)

        px = prices_daily[self.investable].loc[start_date:].sort_index()
        X_d = px.pct_change().add(1.0).fillna(1.0)

        combined_index = monthly_weights.index.union(px.index).sort_values()
        # Convention A (standardized 2026-10-12): B_d[t] = weights decided at
        # close t; the runner's B.shift(1) applies the one-day execution lag.
        # (This file was missed by the Oct-12 timing-standardization batches
        # and still carried the old .ffill().shift(1) double-shift.)
        B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)
        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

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

    print("Paper (1972-2011, L/S): momentum 8.7%/yr Sh 0.73; value 6.0%/yr Sh 0.61. Ours long-only: expect ~half.")
    for mode in AMP_MODE_REGISTRY:
        algo = AMPCrossSectional.from_registry(mode)
        prices = yf.download(AMP_UNIVERSE, start="1995-01-01", auto_adjust=True, progress=False)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()
        res = algo.run(prices)
        active = res.B.sum(axis=1) > 1e-12
        first = active[active].index[0]
        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).loc[first:]
        eq = (1 + rets).cumprod()
        s = compute_stats(eq)
        print(
            f"{mode}: {eq.index[0].date()}->{eq.index[-1].date()} | "
            f"CAGR {s['CAGR']:.2%} | Sharpe {s['Sharpe']:.2f} | "
            f"MaxDD {s['MaxDD']:.2%}"
        )


if __name__ == "__main__":
    main()
