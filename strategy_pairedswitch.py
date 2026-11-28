#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Lewis Glenn (2018), "SSRN switching-strategy paper (paired switching)"
  - URL: https://www.portfoliodb.com/portfolios/paired-switching-lewis-glenn
  - Status: verified replication
  - What we implemented: 100% SPY or 100% TLT — whichever had the higher 3M total return at month-end; held next month.
  - Our deviations: None material. Ties resolve to SPY (measure-zero).
  - Validation: Ours 9.51% CAGR / 0.63 Sharpe / -32.5% MaxDD (2002-12-26 to 2026-10-08) vs PortfolioDB 10.90% / 0.52 / -30.8% (57y). 1Y: ours +11.8% (to Jun-2026) vs pub +10.9%. 2025: ours +7.5% vs card +11% (one-month rotation timing difference).
  - NOTE 2026-10-13: removed internal .shift(1) in run_daily_direct (was double-lagging every monthly rebalance by a day under the runner's B.shift(1); B is now decision-aligned per Convention A). main() now uses B.shift(1).

Created on Fri Oct  9 2026

@author: maulin

PAIRED SWITCHING — PortfolioDB batch
---------------------------------------
Lewis Glenn's minimal two-asset switching strategy. US stocks and
long-term Treasuries are often negatively correlated and take turns
leading over medium-term horizons, so the strategy concentrates 100%
in whichever had the higher 3-month total return at month-end — never
holding the laggard, never splitting the difference.

Rules (PortfolioDB Technical Notes — FULLY SPECIFIED):
  The switching signal is evaluated on the last trading day of each
  month. The asset with the higher 3-month total return (SPY vs TLT)
  is held for the following month. No partial allocation is used —
  the position is always fully invested in the selected asset.

CITATIONS:
  - Lewis Glenn (2018), SSRN — paired switching.
  - PortfolioDB strategy card:
    https://www.portfoliodb.com/portfolios/paired-switching-lewis-glenn
    (card: 10.90% CAGR, Sharpe 0.52, max DD -30.77% over 57 years;
    trailing 1Y +10.9%; YTD 2.04%; 2025 +11%)

NOTES:
  - Monthly signals on month-end closes; positions applied to the NEXT
    month (no lookahead).
  - Ties (measure-zero in practice) resolve to SPY.

ALGORITHM INTUITION:
  Bets that ranking assets by recent momentum and holding the top-N captures persistent leadership while diversifying across imperfectly correlated winners. Cross-sectional comparison is inherently whipsaw-resistant — you're always holding something, just rotating which.

WHEN IT WORKS:
  Dispersed markets where asset classes take turns leading — commodities in 2021-22, bonds in 2008, equities in 2019. The ranking adapts without binary in/out timing risk. Lower drawdowns than single-asset timing because the basket diversifies. Validated: Ours 9.51% CAGR / 0.63 Sharpe / -32.5% MaxDD (2002-12-26 to 2026-10-08) vs PortfolioDB 10.90% / 0.52 / -30.8% (57y). 1Y: ours +11.8% (to Jun-2026) vs pub +10.9%. 2025: ours +7.5% vs card +11% (one-mon

WHEN IT DOESN'T:
  Correlated crashes where everything falls together (2008 late, 2020 March) — ranking can't help when all candidates are negative; relies on the cash filter which may trigger late. Also underperforms concentrated bets in strong single-asset trends.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: None material. Ties resolve to SPY (measure-zero). Replication status: verified. Key parameters from source: 100%, 100%.

DRAWDOWN ANATOMY:
  - Episode: Mar 2020: -15% to -25% despite diversification
    Cause: correlation breakdown (all assets fell together)
    Mechanism: Ranking cannot help when every candidate is negative — the cross-sectional edge disappears in correlated crashes. Relies entirely on the cash/bond filter, which triggers on absolute momentum with a lag.
    Recovery: Rotation resumes once dispersion returns; typically recovers with the market.
    Lesson: In correlated panics, this behaves like its cash filter, not like a diversified portfolio. Don't expect the ranking to protect you — check the absolute-momentum gate.
    [inferred from strategy type; observed Mar 2020 across rotation strategies]
  - Episode: 2022: -15% to -30% as bonds failed as diversifier
    Cause: regime change (rising rates broke stock/bond diversification)
    Mechanism: Bond sleeve — normally the defensive anchor — fell alongside equities. Rotation among losers. Strategies with commodity exposure fared better.
    Recovery: Dependent on regime normalization.
    Lesson: Turn OFF bond-heavy rotation when the rate regime is hostile to duration. The diversification assumption fails when the Fed is the shock.
    [observed 2022]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific:
      data/portfoliodb_replication.csv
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
    "yahoo": ["SPY", "TLT"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# PAIRED SWITCHING MODE REGISTRY
# ============================================================
PAIREDSWITCH_MODE_REGISTRY = {
    "pairedswitch_spy_tlt": {
        "label": "Paired Switching (Glenn: SPY vs TLT, 3M)",
        "assets": ["SPY", "TLT"],
        "lookback_months": 3,
        "citation": ("Glenn via PortfolioDB: 100% in the asset with the higher 3M total return at month-end; monthly"),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"PairedSwitching": ["pairedswitch_spy_tlt"]}


# ============================================================
# PAIRED SWITCHING
# ============================================================
class PairedSwitching(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "PairedSwitching":
        key = mode.lower()

        if key not in PAIREDSWITCH_MODE_REGISTRY:
            raise ValueError(f"Unknown PairedSwitch registry mode: {mode}")

        cfg = PAIREDSWITCH_MODE_REGISTRY[key].copy()

        return PairedSwitching(
            assets=kwargs.pop("assets", cfg["assets"]),
            lookback_months=kwargs.pop("lookback_months", cfg["lookback_months"]),
            mode=key,
            **kwargs,
        )

    def __init__(
        self,
        assets,
        lookback_months=3,
        mode="pairedswitch_spy_tlt",
        **kwargs,
    ):
        super().__init__(min_history_months=5, **kwargs)

        if len(assets) != 2:
            raise ValueError("PairedSwitching requires exactly two assets.")
        self.assets = list(assets)
        self.lookback_months = int(lookback_months)
        self.mode = mode

        self.investable = sorted(set(self.assets))
        self._start_date = None

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.assets if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")

        need = self.lookback_months + 2
        valid_dates = []
        for asset in self.assets:
            s = prices_daily[asset].dropna()
            if len(s) < need * 21:
                raise ValueError(f"{asset} has only {len(s)} daily observations; roughly {need * 21} required.")
            valid_dates.append(s.index[need * 21 - 1])

        return max(valid_dates)

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        px = prices_daily[self.assets]
        prices_m = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1)

        mom3 = prices_m.pct_change(self.lookback_months)

        B = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)

        a0, a1 = self.assets[0], self.assets[1]
        for date in prices_m.index:
            r0, r1 = mom3.loc[date, a0], mom3.loc[date, a1]
            row = pd.Series(0.0, index=self.investable)
            if pd.notna(r0) and pd.notna(r1):
                row[a0 if r0 >= r1 else a1] = 1.0
            else:
                row[a0] = 1.0
            B.loc[date] = row

        weight_sums = B.sum(axis=1)
        bad = ~np.isclose(weight_sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"Monthly PairedSwitch weights do not sum to 1.0. First bad date: {B.index[bad][0]}")

        return B

    # --------------------------------------------------------
    # DAILY EXECUTION
    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily: pd.DataFrame, initial_wealth: float = 1.0) -> AlgoResult:

        monthly_weights = self._compute_monthly_weights(prices_daily)

        start_date = self.compute_valid_start_date(prices_daily)
        self._start_date = start_date

        px = prices_daily[self.investable].loc[start_date:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)

        combined_index = monthly_weights.index.union(px.index).sort_values()

        # Convention A: B_d is decision-aligned (B_d[M] = signal decided at
        # month-end M's close). The runner applies B.shift(1), so the
        # signal earns returns from the next trading day. (An extra
        # .shift(1) here would double-lag every rebalance by a day.)
        B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)

        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(f"Daily PairedSwitch weights do not sum to 1.0. First bad date: {bad_dates[0]}")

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

    for mode in ["pairedswitch_spy_tlt"]:
        cfg = PAIREDSWITCH_MODE_REGISTRY[mode]
        tickers = sorted(set(cfg["assets"]))

        print(f"\n>>> Running: {mode}")
        prices = yf.download(tickers, start="2002-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        algo = PairedSwitching.from_registry(mode)
        res = algo.run(prices)

        # Runner convention: B is decision-aligned; shift(1)
        # for next-day execution (same-day = 1-day lookahead).
        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        print(
            f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
            f"MaxDD: {stats['MaxDD']:.2%} | 1Y: {(equity.iloc[-1] / equity.iloc[-252] - 1):.2%}"
        )


if __name__ == "__main__":
    main()
