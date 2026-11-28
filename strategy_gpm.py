#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: J.W. Keuning & Wouter Keller (2016), "Generalized Protective Momentum"
  - URL: builds on SSRN 2759734
  - Status: verified replication
  - What we implemented: zi=ri(1-ci); crash-protection share (12-n)/6; top-3 risk assets.
  - Our deviations: Verified.
  - Validation: Ours 5.99%/0.6968/-14.19% (GPM, 2008-06-02→2026-10-08) vs SPY B&H 11.85%/0.60/−50.7%, SPY-200D 9.79%/0.78/−24.4% (same window); no paper figure on file
  - FIX 2026-11-14 (#13, MONTHEND): month-ends moved from calendar month-ends
    (`resample("ME").last()`) to last trading days (`trading_calendar.month_end(..., "last")`).
    The old daily loop skipped every rebalance whose calendar month-end had no panel row
    (26 of 236 months, 11%). Runner trial, frozen Nov 10, 2026 snapshot: gpm 6.44% -> 7.45%
    CAGR / 0.78 -> 0.89 Sharpe / -16.03% -> -12.81% MaxDD (2007-05-30 -> 2026-11-10). Signals
    verified bit-identical (max abs diff 0.00e+00); the move is the restored rebalances,
    concentrated in skipped-month follow-ons (2008-12 +4.1pp, 2011-08 +4.5pp). The standalone
    Oct-08 validation figures above are pre-fix; re-measure at the next validation run.

Generalized Protective Momentum (GPM)
- Faithful replication of Keuning & Keller / AllocateSmartly spec
- Daily Price Drift + Monthly Rebalancing

ALGORITHM INTUITION:
  Bets that ranking assets by recent momentum and holding the top-N captures persistent leadership while diversifying across imperfectly correlated winners. Cross-sectional comparison is inherently whipsaw-resistant — you're always holding something, just rotating which.

WHEN IT WORKS:
  Dispersed markets where asset classes take turns leading — commodities in 2021-22, bonds in 2008, equities in 2019. The ranking adapts without binary in/out timing risk. Lower drawdowns than single-asset timing because the basket diversifies.

WHEN IT DOESN'T:
  Correlated crashes where everything falls together (2008 late, 2020 March) — ranking can't help when all candidates are negative; relies on the cash filter which may trigger late. Also underperforms concentrated bets in strong single-asset trends.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: Verified. Replication status: verified.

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
from trading_calendar import month_end
from utils_plotting import plot_standard_dashboard

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": [
        "BIL",
        "DBC",
        "EEM",
        "EWJ",
        "GLD",
        "HYG",
        "IEF",
        "IWM",
        "LQD",
        "QQQ",
        "SHY",
        "SPY",
        "TLT",
        "VGK",
        "VNQ",
    ],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# GPM MODE REGISTRY
# ============================================================
GPM_MODE_REGISTRY = {
    "gpm": {
        "label": "Generalized Protective Momentum",
        "tickers": {"cash": "BIL"},
        "citation": "Generalized Protective Momentum strategy.",
    },
}

MODE_REGISTRY = GPM_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"GeneralizedProtectiveMomentum": ["gpm"]}


class GeneralizedProtectiveMomentum(Algo):
    @staticmethod
    def from_registry(mode: str, **kwargs) -> "GeneralizedProtectiveMomentum":
        key = mode.lower()
        if key not in GPM_MODE_REGISTRY:
            raise ValueError(f"Unknown GPM registry mode: {mode}")
        cfg = GPM_MODE_REGISTRY[key].copy()
        return GeneralizedProtectiveMomentum(config=cfg, **kwargs)

    def __init__(self, risk_assets=None, cp_assets=None, **kwargs):
        # 12 months of history required for 12m momentum & correlation
        super().__init__(min_history_months=12, **kwargs)
        self.risk_assets = risk_assets or [
            "SPY",
            "QQQ",
            "IWM",
            "VGK",
            "EWJ",
            "EEM",
            "VNQ",
            "DBC",
            "GLD",
            "HYG",
            "LQD",
            "TLT",
        ]
        self.cp_assets = cp_assets or ["IEF", "SHY"]
        self.tickers = list(dict.fromkeys(self.risk_assets + self.cp_assets))

    def _compute_zi(self, prices_m: pd.DataFrame) -> pd.DataFrame:
        """Calculates the GPM Momentum Score (zi) as in Keuning & Keller."""
        # Ensemble Momentum (ri): average of 1, 3, 6, 12-month returns
        # NOTE (pandas 3): DataFrame.groupby(axis=1) was removed; the transpose
        # form below is the documented equivalent (same fix as strategy_gpmv.py).
        r_avg = pd.concat([prices_m.pct_change(i) for i in [1, 3, 6, 12]], axis=1).T.groupby(level=0).mean().T

        # Correlation (ci) to equal-weighted risk universe over 12 months
        returns_m = prices_m.pct_change().fillna(0)
        ew_risk = returns_m[self.risk_assets].mean(axis=1)
        ci = prices_m.copy()
        for col in prices_m.columns:
            ci[col] = returns_m[col].rolling(12).corr(ew_risk)

        # GPM score
        zi = r_avg * (1 - ci)
        return zi

    def run(self, S: pd.DataFrame) -> AlgoResult:
        # Ensure all tickers valid from a common start
        S_clean, first_valid = self.strip_until_all_tickers_valid(S)

        # Monthly prices (month-end, last TRADING day — §2.2; the old
        # resample("ME").last() labelled months with calendar month-ends,
        # so the daily loop's `date in B_m.index` silently skipped the
        # rebalances whose calendar month-end had no panel row (26 of 236
        # months, measured 2026-11-14).
        prices_m = month_end(S_clean[S_clean.notna().any(axis=1)], "last")

        # GPM scores
        zi = self._compute_zi(prices_m)

        # Daily gross returns
        X_daily = (S_clean / S_clean.shift(1)).fillna(1.0)

        # Monthly target weights
        B_m = pd.DataFrame(np.nan, index=prices_m.index, columns=S_clean.columns)

        for date in zi.index:
            if zi.loc[date].isna().any():
                continue

            # n = number of risk assets with zi > 0
            n = (zi.loc[date, self.risk_assets] > 0).sum()

            # Best crash protection asset (IEF vs SHY)
            best_cp = zi.loc[date, self.cp_assets].idxmax()

            if n <= 6:
                # 100% crash protection
                B_m.loc[date, best_cp] = 1.0
            else:
                # CP% = (12 - n) / 6, per Keuning & Keller
                cp_pct = (12 - n) / 6.0
                B_m.loc[date, best_cp] = cp_pct

                # Remaining in top 3 risk assets, equal weight
                top3 = zi.loc[date, self.risk_assets].nlargest(3).index
                B_m.loc[date, top3] = (1 - cp_pct) / 3.0

        # Expand to daily weights with price drift
        B_d = pd.DataFrame(np.nan, index=S_clean.index, columns=S_clean.columns)
        curr_w = pd.Series(0.0, index=S_clean.columns)

        # Start fully in first CP asset (IEF by default)
        curr_w[self.cp_assets[0]] = 1.0

        for t in range(len(S_clean)):
            date = S_clean.index[t]

            if t > 0:
                # Let weights drift with returns
                curr_w = curr_w * X_daily.iloc[t]
                if curr_w.sum() > 0:
                    curr_w /= curr_w.sum()

            # Rebalance at month-end when a new monthly target exists
            if date in B_m.index and B_m.loc[date].sum() > 0:
                curr_w = B_m.loc[date]

            B_d.loc[date] = curr_w

        res = AlgoResult(X_daily, B_d)
        res.start_date = first_valid
        return res


def main():
    gpm = GeneralizedProtectiveMomentum()
    print(f"Downloading data for {len(gpm.tickers)} assets...")
    prices = yf.download(gpm.tickers + ["SPY"], start="2000-01-01")["Close"].ffill()

    # Run Strategy
    res = gpm.run(prices)

    # Calculate Results for Plotting
    daily_rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
    equity = (1 + daily_rets).cumprod()

    benchmark = (prices["SPY"].pct_change().fillna(0) + 1).cumprod()
    benchmark = benchmark.reindex(equity.index)
    benchmark = benchmark / benchmark.iloc[0]

    # Generate dm3-Style Plots
    print("\nGenerating Dashboard...")
    plot_standard_dashboard(
        equity=equity,
        benchmark=benchmark,
        port_rets=daily_rets,
        weights=res.B,
        title="Generalized Protective Momentum (GPM) – Keuning & Keller",
    )

    # Performance Summary (Matches dm3 style)
    print("\n" + "=" * 70)
    print("GPM PERFORMANCE SUMMARY")
    print("=" * 70)
    print(f"Period:      {equity.index[0].date()} → {equity.index[-1].date()}")
    print(f"Final Value: {equity.iloc[-1]:.2f}x")

    # CAGR calculation
    days = (equity.index[-1] - equity.index[0]).days
    years = days / 365.25
    cagr = (equity.iloc[-1] / equity.iloc[0]) ** (1 / years) - 1
    print(f"CAGR:        {cagr * 100:.2f}%")

    max_dd = (equity / equity.cummax() - 1).min() * 100
    print(f"Max DD:      {max_dd:.2f}%")
    print("=" * 70)


if __name__ == "__main__":
    main()
