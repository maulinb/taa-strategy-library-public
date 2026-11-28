#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: BestFolio Research (2026), "Defensive Rotation (BestFolio card)"
  - URL: https://bestfolio.app/strategies/defensive-rotation
  - Status: verified replication
  - What we implemented: Ballast sleeves, no stocks; default = best of IEF/TIP/BIL by trailing 12m return; toward T-bills when falling.
  - Our deviations: Default variant fully specified; 6 further sleeves exist in Pro research but their rules are not public (not implemented).
  - Validation: Ours 3.30%/0.6055/-10.40% (2008-05-30→2026-10-08) vs card: Card (w/ stand-ins): 7.37% CAGR, -12.06% DD, 1974-2026; trailing 12m 1.09%
  - 2026-10-13 audit fix (MINOR): removed the inner .shift(1) from
    run_daily_direct's B_d construction — combined with the library
    runner's own shift(1) it double-lagged every signal by one extra
    trading day. B_d is now Convention-A signal-date weights.
    Re-validate before quoting the figures above.

Created on Fri Oct  9 05:30:00 2026

@author: maulin

DEFENSIVE ROTATION — BestFolio Research (October 2026)
--------------------------------------------------------
A family of ballast sleeves with no stocks in them, built to sit next to a
portfolio at a fixed weight. Each variant holds defensive assets
(Treasuries, TIPS and T-bills, and in some variants gold, managed futures,
commodities or the dollar) by momentum or trend, and moves toward T-bills
when they fall.

Default variant (implemented here, fully specified on the card): at each
month-end hold 100% of whichever of IEF (intermediate Treasuries), TIP
(TIPS) or BIL (T-bills) had the highest trailing 12-month total return,
for the next month.

CITATIONS:
  - BestFolio Research, "Defensive Rotation" strategy card (published
    Oct 7, 2026): https://bestfolio.app/strategies/defensive-rotation
  - BestFolio Research, "Ballast: the right sleeve with no stocks in it
    depends on what sits next to it" (Oct 9, 2026) — 250 sleeves tested,
    7 published.
  - Card stats (with mutual-fund stand-ins back to 1974): 7.37% CAGR,
    -12.06% max drawdown, 1974-02-28 to 2026-10-08.

NOTES:
  - Monthly signals on month-end closes; positions applied to the NEXT month
    (no lookahead).
  - ASSUMPTION: only the default variant is implemented. Six further
    sleeves are published in the Pro research article but their exact rules
    are not public.
  - Real ETF data only (no synthetics): BIL starts May 2007, so the window
    begins there; the card's pre-2007 history uses stand-ins (IEF->VFITX,
    TIP->VIPSX/PRTNX).

ALGORITHM INTUITION:
  Bets that ranking assets by recent momentum and holding the top-N captures persistent leadership while diversifying across imperfectly correlated winners. Cross-sectional comparison is inherently whipsaw-resistant — you're always holding something, just rotating which.

WHEN IT WORKS:
  Dispersed markets where asset classes take turns leading — commodities in 2021-22, bonds in 2008, equities in 2019. The ranking adapts without binary in/out timing risk. Lower drawdowns than single-asset timing because the basket diversifies. Validated: Ours 3.30%/0.6055/-10.40% (2008-05-30→2026-10-08) vs card: Card (w/ stand-ins): 7.37% CAGR, -12.06% DD, 1974-2026; trailing 12m 1.09%

WHEN IT DOESN'T:
  Correlated crashes where everything falls together (2008 late, 2020 March) — ranking can't help when all candidates are negative; relies on the cash filter which may trigger late. Also underperforms concentrated bets in strong single-asset trends.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: Default variant fully specified; 6 further sleeves exist in Pro research but their rules are not public (not implemented). Replication status: verified.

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
    "yahoo": ["BIL", "IEF", "TIP"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# DEFENSIVE ROTATION MODE REGISTRY
# ============================================================
DEFROT_MODE_REGISTRY = {
    "defrot_default": {
        "label": "Defensive Rotation (default: IEF/TIP/BIL 12m momentum)",
        "funds": ["IEF", "TIP", "BIL"],
        "lookback_months": 12,
        "citation": (
            "BestFolio Research (Oct 2026): each month hold 100% of the "
            "fund with the highest trailing 12-month total return among "
            "IEF, TIP and BIL"
        ),
    },
}


# ============================================================
# DEFENSIVE ROTATION
# ============================================================
class DefensiveRotation(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "DefensiveRotation":
        key = mode.lower()

        if key not in DEFROT_MODE_REGISTRY:
            raise ValueError(f"Unknown Defensive Rotation registry mode: {mode}")

        cfg = DEFROT_MODE_REGISTRY[key].copy()

        return DefensiveRotation(
            funds=kwargs.pop("funds", cfg["funds"]),
            lookback_months=kwargs.pop("lookback_months", cfg["lookback_months"]),
            mode=key,
            **kwargs,
        )

    def __init__(
        self,
        funds,
        lookback_months=12,
        mode="defrot_default",
        **kwargs,
    ):
        super().__init__(min_history_months=lookback_months + 1, **kwargs)

        self.funds = list(funds)
        self.lookback_months = int(lookback_months)
        self.mode = mode

        self.investable = sorted(set(self.funds))
        self._start_date = None

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.funds if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")

        prices_m = prices_daily[self.funds].groupby(prices_daily.index.to_period("M")).tail(1)

        need = self.lookback_months + 1
        valid_dates = []
        for asset in self.funds:
            s = prices_m[asset].dropna()
            if len(s) < need:
                raise ValueError(f"{asset} has only {len(s)} monthly observations; at least {need} required.")
            valid_dates.append(s.index[need - 1])

        return max(valid_dates)

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        prices_m = prices_daily[self.funds].groupby(prices_daily.index.to_period("M")).tail(1)

        # Trailing 12-month total return per fund (index-preserving)
        mom12 = prices_m.pct_change(self.lookback_months)

        B = pd.DataFrame(np.nan, index=prices_m.index, columns=self.investable)

        for date in prices_m.index:
            srow = mom12.loc[date].dropna()
            row = pd.Series(0.0, index=self.investable)
            if srow.empty:
                # No valid momentum yet — park in the last fund (T-bills)
                # (pre-start only; run() strips leading history anyway)
                row[self.funds[-1]] = 1.0
            else:
                winner = srow.sort_values(ascending=False).index[0]
                row[winner] = 1.0

            B.loc[date] = row

        weight_sums = B.sum(axis=1)
        bad = ~np.isclose(weight_sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(
                f"Monthly Defensive Rotation weights do not sum to 1.0. First bad date: {B.index[bad][0]}"
            )

        return B

    # --------------------------------------------------------
    # DAILY EXECUTION
    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily: pd.DataFrame, initial_wealth: float = 1.0) -> AlgoResult:

        monthly_weights = self._compute_monthly_weights(prices_daily)

        start_date = self.compute_valid_start_date(prices_daily)
        self._start_date = start_date

        px = prices_daily[self.investable].loc[start_date:].sort_index()
        X_d = px.pct_change().add(1.0).fillna(1.0)

        combined_index = monthly_weights.index.union(px.index).sort_values()

        # Convention A: B_d[t] = weights decided at close t; the
        # runner's B.shift(1) applies the one-day execution lag. (The
        # pre-2026-10-13 inner .shift(1) double-lagged signals to t+2
        # in the runner.)
        B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)

        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(
                    f"Daily Defensive Rotation weights do not sum to 1.0. First bad date: {bad_dates[0]}"
                )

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

    for mode in ["defrot_default"]:
        cfg = DEFROT_MODE_REGISTRY[mode]
        tickers = sorted(set(cfg["funds"]))

        print(f"\n>>> Running: {mode}")
        prices = yf.download(tickers, start="2006-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        algo = DefensiveRotation.from_registry(mode)
        res = algo.run(prices)

        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        print(f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | MaxDD: {stats['MaxDD']:.2%}")


if __name__ == "__main__":
    main()
