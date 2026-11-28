#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Lewis Glenn (2018), "SSRN switching-strategy paper (quint switching with unanimity filter)"
  - URL: https://www.portfoliodb.com/portfolios/quint-switching-filtered
  - Status: verified replication
  - What we implemented: Hold best of SPY/QQQ/EFA/EEM/TLT by 3M total return ONLY if all five 3M returns > 0; else 100% IEF. Monthly.
  - Our deviations: None material. Positive = strictly > 0. 63-trading-day momentum variant tested: identical signals.
  - Validation: Ours 8.70% CAGR / 0.76 Sharpe / -23.7% MaxDD (2003-09-11 to 2026-10-08) vs PortfolioDB 12.03% / 0.67 / -26.7% (57y). IEF occupancy 78% vs card ~76%. 1Y knife-edge: ours -0.6% (Sep-26) / +9.9% (Aug-26) vs pub +1.5%; YTD -4.4% vs -6.4%.
  - EXTENDED MODE 2026-11-25 (low-drawdown audit §2, batch E2; NEW mode
    only, original untouched): quintswitch_filtered_ext — same-index fund
    splice EEM→VEIEX (both MSCI Emerging Markets). Seam: VEIEX first
    valid 1994-05-04; _ext window starts 2002-12-23 (TLT/IEF Jul 2002 +
    105 trading days; runner-verified). Measured overlap cost (total-return legs,
    2003-04-14→2026-11-23): VEIEX trails EEM by −0.09pp/yr CAGR,
    monthly-return corr 0.978. Runner-verified window/figures (paper
    map): Runner-verified (FILE_FILTER trial run 2, Nov 25, 2026, EXIT=0,
    79 runs, 0 omitted): quintswitch_filtered_ext 2002-12-23→2026-11-23,
    10.42%/1.02/MaxDD-d −21.89% (MaxDD-m −20.43%), daily leg. Overlap vs
    quintswitch_filtered (2003-09-05→2026-11-23) +0.52pp CAGR — FAIL on
    the literal bar (0.30pp) in the POSITIVE direction (the _ext beats the
    original). Decomposed by the T3 method (standalone reproduction to
    0.0 max|diff|): holdings differ in 40/278 overlap months — 28 pure
    ticker-swap months (EEM↔VEIEX) + 12 true selection flips (e.g. ext
    QQQ vs orig EEM in 2025-09/11/12; ext VEIEX vs orig EFA in 2007-05
    and 2009-11). The conditional VEIEX−EEM gap in the months the mode
    holds EM is −1.62pp/yr (a drag), so the +0.52pp is entirely selection
    luck in the 12 flips, not the fund. KNOWN DISCREPANCY: the _ext mode
    outperforms its original on the overlap by 0.52pp/yr — do not read
    this as VEIEX beating EEM.

Created on Fri Oct  9 2026

@author: maulin

QUINT SWITCHING FILTERED — PortfolioDB batch
------------------------------------------------
Lewis Glenn's filtered switching strategy. Five risk assets compete,
but the single best (highest 3-month total return) is held ONLY if all
five show positive 3-month momentum — a unanimity filter treating any
single negative print as a warning of broader market weakness.
Otherwise the portfolio sits 100% in intermediate-term US Treasuries.

Rules (PortfolioDB Technical Notes — FULLY SPECIFIED):
  Signals evaluated monthly on the last trading day using three-month
  total returns.
  If ALL five risk assets (SPY, QQQ, EFA, EEM, TLT) show positive
  three-month returns, hold 100% of the single best (highest 3-month
  return) for the next month.
  Otherwise hold 100% intermediate-term US Treasuries (IEF).

CITATIONS:
  - Lewis Glenn (2018), SSRN — quint switching with unanimity filter.
  - PortfolioDB strategy card:
    https://www.portfoliodb.com/portfolios/quint-switching-filtered
    (card: 12.03% CAGR, Sharpe 0.67, max DD -26.65% over 57 years;
    trailing 1Y +1.5%; YTD -6.44%; ~75% of time in IEF)

NOTES:
  - Monthly signals on month-end closes; positions applied to the NEXT
    month (no lookahead).
  - "Positive" = strictly greater than zero.

ALGORITHM INTUITION:
  Bets that ranking assets by recent momentum and holding the top-N captures persistent leadership while diversifying across imperfectly correlated winners. Cross-sectional comparison is inherently whipsaw-resistant — you're always holding something, just rotating which.

WHEN IT WORKS:
  Dispersed markets where asset classes take turns leading — commodities in 2021-22, bonds in 2008, equities in 2019. The ranking adapts without binary in/out timing risk. Lower drawdowns than single-asset timing because the basket diversifies. Validated: Ours 8.70% CAGR / 0.76 Sharpe / -23.7% MaxDD (2003-09-11 to 2026-10-08) vs PortfolioDB 12.03% / 0.67 / -26.7% (57y). IEF occupancy 78% vs card ~76%. 1Y knife-edge: ours -0.6% (Sep-26) / +9.9% (Aug-26)

WHEN IT DOESN'T:
  Correlated crashes where everything falls together (2008 late, 2020 March) — ranking can't help when all candidates are negative; relies on the cash filter which may trigger late. Also underperforms concentrated bets in strong single-asset trends.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: None material. Positive = strictly > 0. 63-trading-day momentum variant tested: identical signals. Replication status: verified. Key parameters from source: 100%.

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
    "yahoo": ["EEM", "EFA", "IEF", "QQQ", "SPY", "TLT", "VEIEX"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# QUINT SWITCHING MODE REGISTRY
# ============================================================
QUINTSWITCH_MODE_REGISTRY = {
    "quintswitch_filtered": {
        "tickers": {"defensive": "IEF"},
        "label": "Quint Switching Filtered (Glenn, unanimity filter)",
        "risk_assets": ["SPY", "QQQ", "EFA", "EEM", "TLT"],
        "lookback_months": 3,
        "citation": (
            "Glenn (2018) via PortfolioDB: hold best of 5 by 3M return "
            "iff all five 3M returns > 0, else 100% IEF; monthly"
        ),
    },
}

# --- Low-drawdown _ext mode (Nov 25, 2026; lowdd_ext audit §2,
# batch E2) --- Same-index fund splice: EEM→VEIEX (both track the MSCI
# Emerging Markets index; VEIEX is the Vanguard index fund, EEM the
# iShares ETF). Seam: VEIEX first valid 1994-05-04; the _ext window
# starts 2002-12-23 (next binder TLT/IEF Jul 2002 + 105 trading days
# via compute_valid_start_date; runner-verified). Measured overlap cost (total-return
# legs, 2003-04-14→2026-11-23): VEIEX trails EEM by −0.09pp/yr CAGR,
# monthly-return corr 0.978. Original mode untouched.
QUINTSWITCH_MODE_REGISTRY["quintswitch_filtered_ext"] = {
    "tickers": {"defensive": "IEF"},
    "label": "Quint Switching Filtered (Glenn, unanimity filter) [extended: EEM→VEIEX splice]",
    "risk_assets": ["SPY", "QQQ", "EFA", "VEIEX", "TLT"],
    "lookback_months": 3,
    "citation": (
        "Glenn (2018) via PortfolioDB: hold best of 5 by 3M return iff all five 3M returns > 0, else 100% IEF; monthly"
    ),
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"QuintSwitchingFiltered": ["quintswitch_filtered", "quintswitch_filtered_ext"]}


# ============================================================
# QUINT SWITCHING FILTERED
# ============================================================
class QuintSwitchingFiltered(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "QuintSwitchingFiltered":
        key = mode.lower()

        if key not in QUINTSWITCH_MODE_REGISTRY:
            raise ValueError(f"Unknown QuintSwitch registry mode: {mode}")

        cfg = QUINTSWITCH_MODE_REGISTRY[key].copy()

        return QuintSwitchingFiltered(
            risk_assets=kwargs.pop("risk_assets", cfg["risk_assets"]),
            lookback_months=kwargs.pop("lookback_months", cfg["lookback_months"]),
            mode=key,
            config=cfg,
            **kwargs,
        )

    def __init__(
        self,
        risk_assets,
        lookback_months=3,
        mode="quintswitch_filtered",
        config=None,
        **kwargs,
    ):
        super().__init__(min_history_months=5, **kwargs)

        self.config = config if config is not None else {}
        self.risk_assets = list(risk_assets)
        self.defensive = self.config["tickers"]["defensive"]
        self.lookback_months = int(lookback_months)
        self.mode = mode

        self.all_assets = self.risk_assets + [self.defensive]
        self.investable = sorted(set(self.all_assets))
        # PANEL_UNIVERSE (Nov 25, 2026; gem4/haa3 pattern): run() blanket-
        # strips the handed panel, so without this the runner's file-level
        # ticker discovery (which scans the whole file, including the
        # original's EEM) would re-bind the _ext mode to EEM's 2003
        # inception. For the original this is behavior-neutral: the
        # declared universe equals its own investable set.
        self.PANEL_UNIVERSE = set(self.investable)
        self._start_date = None

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.all_assets if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")

        need = self.lookback_months + 2
        valid_dates = []
        for asset in self.all_assets:
            s = prices_daily[asset].dropna()
            if len(s) < need * 21:
                raise ValueError(f"{asset} has only {len(s)} daily observations; roughly {need * 21} required.")
            valid_dates.append(s.index[need * 21 - 1])

        return max(valid_dates)

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        px = prices_daily[self.all_assets]
        prices_m = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1)

        mom3 = prices_m[self.risk_assets].pct_change(self.lookback_months)

        B = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)

        for date in prices_m.index:
            mrow = mom3.loc[date].dropna()
            row = pd.Series(0.0, index=self.investable)

            if len(mrow) == len(self.risk_assets) and (mrow > 0).all():
                best = mrow.sort_values(ascending=False).index[0]
                row[best] = 1.0
            else:
                row[self.defensive] = 1.0

            B.loc[date] = row

        weight_sums = B.sum(axis=1)
        bad = ~np.isclose(weight_sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"Monthly QuintSwitch weights do not sum to 1.0. First bad date: {B.index[bad][0]}")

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

        B_d = monthly_weights.reindex(combined_index).ffill().shift(1).reindex(px.index)

        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(f"Daily QuintSwitch weights do not sum to 1.0. First bad date: {bad_dates[0]}")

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

    for mode in ["quintswitch_filtered"]:
        cfg = QUINTSWITCH_MODE_REGISTRY[mode]
        tickers = sorted(set(cfg["risk_assets"] + [cfg["tickers"]["defensive"]]))

        print(f"\n>>> Running: {mode}")
        prices = yf.download(tickers, start="1998-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        algo = QuintSwitchingFiltered.from_registry(mode)
        res = algo.run(prices)

        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        print(
            f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
            f"MaxDD: {stats['MaxDD']:.2%} | 1Y: {(equity.iloc[-1] / equity.iloc[-252] - 1):.2%}"
        )


if __name__ == "__main__":
    main()
