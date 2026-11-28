#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Keller & van Putten (2012), "Flexible Asset Allocation (BestFolio 7-ETF variant)"
  - URL: https://bestfolio.app/strategies/faa
  - Local PDF: docs/literature/priority/bestfolio-faa.pdf
  - Status: verified replication
  - What we implemented: L=1·rank(4m R)+0.5·rank(4m V)+0.5·rank(4m C); top-3; negative 4m return → SHY.
  - Our deviations: V and C computed on trailing 84 trading days assumed (card says '4-month window'); GSG = paper's commodity fund.
  - Validation: Ours 8.00%/0.8959/-18.09% (2000-01-03→2026-10-08, MF proxies pre-ETF-inception) vs Blog card 10.00%/1.06/-24.40% (from 1985) — gap is window-driven (2013–26 much weaker than 1998–2012)
  - EXTENDED MODE 2026-11-25 (low-drawdown audit §2, batch E2; NEW mode
    only, original untouched): faa_bestfolio_top3_ext — VEA→EFA labeled
    proxy (MSCI EAFE vs FTSE Developed All Cap ex US) + BND→AGG
    same-index splice (both Bloomberg US Aggregate). Seam: EFA first
    valid 2001-08-27, AGG 2003-09-29; _ext window starts 2006-11-30
    (GSG 2006-07-21 + 4m window). Measured overlap costs (total-return
    legs): EFA trails VEA by 0.45pp/yr CAGR (2007-07-26→2026-11-23,
    monthly-return corr 0.996); AGG vs BND 0.00pp/yr
    (2007-04-10→2026-11-23). Stress throttle: the original is locked in
    at 0.5 (Oct-10 test IMPROVED); the _ext mode carries the same 0.5
    factor (lowdd trial T3 rule; see throttle_additions_E2.csv).
    Runner-verified window/figures (paper map): Runner-verified
    (FILE_FILTER trial run 2, Nov 25, 2026, EXIT=0, 79 runs, 0 omitted):
    faa_bestfolio_top3_ext 2006-11-30→2026-11-23, 6.34%/0.83/MaxDD-d
    −14.68% (MaxDD-m −13.61%), monthly leg. Overlap vs
    faa_bestfolio_top3 (2007-11-30→2026-11-23) +0.06pp CAGR — PASS (bar
    0.30pp). MaxDD caveat (disclose per mode, T1 precedent): the _ext
    MaxDD is 1.22pp deeper daily / 1.53pp deeper monthly — same 2015–16
    episode, ext trough 2016-11-18 vs orig 2016-11-14 (EFA vs VEA in the
    developed selloff).

Created on Thu Oct  8 21:50:00 2026

@author: maulin

FAA (FLEXIBLE ASSET ALLOCATION) — BestFolio October 2026 variant
-----------------------------------------------------------------
Wouter Keller & Hugo van Putten posted FAA on SSRN in December 2012. It
ranks 7 asset-class funds on momentum, but also on volatility and on how
closely each one moves with the others. It holds the top 3 and swaps any
pick with a negative 4-month return for short Treasuries.

Rules (from the BestFolio strategy card, verified Oct 8 2026):
  Universe (the paper's own funds, ETFs extended back with proxies):
    VTI, VEA, BND, GSG (commodities), VWO, VNQ, SHY.
  Score each asset over a 4-month window on:
    R = 4-month total return,
    V = volatility,
    C = average pairwise correlation with the other 6 assets.
  Composite rank: L = 1.0 * rank(R) + 0.5 * rank(V) + 0.5 * rank(C),
    lower is better. rank(R): highest return = 1; rank(V): lowest vol = 1;
    rank(C): lowest average correlation = 1.
  Hold the top 3 at 33.3% each. Any pick with a negative 4-month return is
    replaced with SHY (short Treasuries).

CITATIONS:
  - Keller, W. & van Putten, H. (2012), "Flexible Asset Allocation",
    SSRN, December 2012.
  - BestFolio strategy card: https://bestfolio.app/strategies/faa
  - Batch post: https://bestfolio.app/blog/five-new-strategies-october-2026

NOTE: this file implements the BestFolio 7-asset variant (top 3 + 4-month
filter). Maulin's codebase already contains strategy_faa2.py — a DIFFERENT
FAA parameterization (top 4 by 12-month return/volatility). That file is
untouched; this is a separate implementation.

ASSUMPTIONS / NOTES:
  - V and C are computed on daily total returns over the trailing 84 trading
    days (~4 months); R is the 4-month month-end total return. The card says
    "over a 4-month window" without specifying daily vs monthly sampling.
  - "Negative" for the SHY swap = negative 4-month total return (R < 0).
  - GSG is the paper's commodity fund (the card's stand-in list has
    "GSG: DBC before Jul 21, 2006"); Maulin's existing FAA universe uses DBC.
  - Monthly signals on month-end closes; positions applied to the NEXT month
    (no lookahead).

ALGORITHM INTUITION:
  Bets that ranking assets by recent momentum and holding the top-N captures persistent leadership while diversifying across imperfectly correlated winners. Cross-sectional comparison is inherently whipsaw-resistant — you're always holding something, just rotating which.

WHEN IT WORKS:
  Dispersed markets where asset classes take turns leading — commodities in 2021-22, bonds in 2008, equities in 2019. The ranking adapts without binary in/out timing risk. Lower drawdowns than single-asset timing because the basket diversifies. Validated: Ours 8.00%/0.8959/-18.09% (2000-01-03→2026-10-08, MF proxies pre-ETF-inception) vs Blog card 10.00%/1.06/-24.40% (from 1985) — gap is window-driven (2013–26 much weaker than 1998–2012)

WHEN IT DOESN'T:
  Correlated crashes where everything falls together (2008 late, 2020 March) — ranking can't help when all candidates are negative; relies on the cash filter which may trigger late. Also underperforms concentrated bets in strong single-asset trends.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: V and C computed on trailing 84 trading days assumed (card says '4-month window'); GSG = paper's commodity fund. Replication status: verified.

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
    "yahoo": ["AGG", "BND", "EFA", "GSG", "SHY", "VEA", "VNQ", "VTI", "VWO"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# FAA-BESTFOLIO MODE REGISTRY
# ============================================================
FAABESTFOLIO_MODE_REGISTRY = {
    "faa_bestfolio_top3": {
        "label": "FAA BestFolio 7-asset (top 3, 4-month R/V/C)",
        "tickers": {"cash": "SHY"},  # crash-protection parking asset
        "funds": ["VTI", "VEA", "BND", "GSG", "VWO", "VNQ", "SHY"],
        "top_n": 3,
        "window_months": 4,
        "citation": (
            "Keller & van Putten (2012) via BestFolio Oct 2026; "
            "L = rank(R) + 0.5*rank(V) + 0.5*rank(C), top 3; "
            "negative 4-month picks -> SHY"
        ),
    },
}

# --- Low-drawdown _ext mode (Nov 25, 2026; lowdd_ext audit §2,
# batch E2) --- Two fund swaps: VEA→EFA (developed ex-US; EFA tracks
# the MSCI EAFE index vs VEA's FTSE Developed All Cap ex US — same
# developed-ex-US exposure family, different index, so a labeled PROXY)
# and BND→AGG (both track the Bloomberg US Aggregate index — a
# same-index splice). Seam: EFA first valid 2001-08-27, AGG 2003-09-29;
# the _ext window starts 2006-11-30 (next binder GSG 2006-07-21 + 4m
# window / 84 trading days). Measured overlap costs (total-return legs):
# EFA trails VEA by 0.45pp/yr CAGR on 2007-07-26→2026-11-23
# (monthly-return corr 0.996); AGG vs BND 0.00pp/yr on
# 2007-04-10→2026-11-23. Original mode untouched. Throttle: the original
# is locked in at 0.5 (Oct-10 test IMPROVED); the _ext mode carries the
# same 0.5 factor (lowdd trial T3 rule; see throttle_additions_E2.csv).
FAABESTFOLIO_MODE_REGISTRY["faa_bestfolio_top3_ext"] = {
    "label": "FAA BestFolio 7-asset (top 3, 4-month R/V/C) [extended: VEA→EFA proxy + BND→AGG splice]",
    "tickers": {"cash": "SHY"},
    "funds": ["VTI", "EFA", "AGG", "GSG", "VWO", "VNQ", "SHY"],
    "top_n": 3,
    "window_months": 4,
    "citation": (
        "Keller & van Putten (2012) via BestFolio Oct 2026; "
        "L = rank(R) + 0.5*rank(V) + 0.5*rank(C), top 3; "
        "negative 4-month picks -> SHY"
    ),
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"FAABestFolio": ["faa_bestfolio_top3", "faa_bestfolio_top3_ext"]}

TRADING_DAYS_4M = 84  # ~4 months of daily data for V and C


# ============================================================
# FAA — BESTFOLIO VARIANT
# ============================================================
class FAABestFolio(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "FAABestFolio":
        key = mode.lower()

        if key not in FAABESTFOLIO_MODE_REGISTRY:
            raise ValueError(f"Unknown FAA-BestFolio registry mode: {mode}")

        cfg = FAABESTFOLIO_MODE_REGISTRY[key].copy()

        return FAABestFolio(
            funds=kwargs.pop("funds", cfg["funds"]),
            top_n=kwargs.pop("top_n", cfg["top_n"]),
            window_months=kwargs.pop("window_months", cfg["window_months"]),
            mode=key,
            config=cfg,
            **kwargs,
        )

    def __init__(
        self,
        funds,
        top_n=3,
        window_months=4,
        mode="faa_bestfolio_top3",
        config=None,
        **kwargs,
    ):
        super().__init__(min_history_months=window_months + 2, **kwargs)

        self.config = config if config is not None else {}
        self.funds = list(funds)
        self.top_n = int(top_n)
        self.window_months = int(window_months)
        self.cash_asset = self.config["tickers"]["cash"]
        self.mode = mode

        self.investable = sorted(set(self.funds))
        # PANEL_UNIVERSE (Nov 25, 2026; gem4/haa3 pattern): run() blanket-
        # strips the handed panel, so without this the runner's file-level
        # ticker discovery (which scans the whole file, including the
        # original's VEA/BND) would re-bind the _ext mode to VEA/BND
        # inceptions. For the original this is behavior-neutral: the
        # declared universe equals its own investable set.
        self.PANEL_UNIVERSE = set(self.investable)
        self._start_date = None

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.funds if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")

        prices_m = prices_daily[self.funds].groupby(prices_daily.index.to_period("M")).tail(1)

        need = self.window_months + 1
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

        # R: 4-month total return at month-end
        R = prices_m[self.funds].pct_change(self.window_months)

        # V, C: daily-return vol / avg pairwise correlation, trailing 84 days
        daily_ret = prices_daily[self.funds].pct_change()
        V = daily_ret.rolling(TRADING_DAYS_4M).std() * np.sqrt(252)
        V_m = V.dropna(how="all").groupby(V.dropna(how="all").index.to_period("M")).tail(1)

        B = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)
        slice_w = 1.0 / self.top_n

        for date in prices_m.index:
            row = pd.Series(0.0, index=self.investable)

            rrow = R.loc[date].dropna()
            v_past = V_m.loc[V_m.index <= date]

            # Average pairwise correlation over the trailing 84 trading days
            win = daily_ret.loc[:date].tail(TRADING_DAYS_4M)
            if rrow.empty or len(v_past) == 0 or len(win) < 20:
                # No valid signals yet (pre-start history) — park in SHY.
                # These rows are discarded by the valid-start truncation.
                row[self.cash_asset] = 1.0
                B.loc[date] = row
                continue

            corr = win.corr()
            crow = (corr.sum(axis=1) - 1.0) / max(len(self.funds) - 1, 1)

            v_at = v_past.iloc[-1]

            frame = pd.DataFrame({"R": rrow, "V": v_at.reindex(rrow.index), "C": crow.reindex(rrow.index)}).dropna()
            if frame.empty:
                row[self.cash_asset] = 1.0
                B.loc[date] = row
                continue

            rank_R = frame["R"].rank(ascending=False)  # best return = 1
            rank_V = frame["V"].rank(ascending=True)  # lowest vol = 1
            rank_C = frame["C"].rank(ascending=True)  # lowest corr = 1
            L = rank_R + 0.5 * rank_V + 0.5 * rank_C

            picks = L.sort_values().index[: self.top_n].tolist()

            for asset in picks:
                # Negative 4-month return -> short Treasuries (SHY)
                if frame.loc[asset, "R"] < 0:
                    row[self.cash_asset] += slice_w
                else:
                    row[asset] += slice_w

            B.loc[date] = row

        weight_sums = B.sum(axis=1)
        bad = ~np.isclose(weight_sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"Monthly FAA weights do not sum to 1.0. First bad date: {B.index[bad][0]}")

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

        B_d = (
            monthly_weights.reindex(combined_index).ffill().reindex(px.index)
        )  # Convention A: B_d[t] holds decision-date weights; the runner applies the single execution lag (2026-10-15, #171)

        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(f"Daily FAA weights do not sum to 1.0. First bad date: {bad_dates[0]}")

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

    for mode in ["faa_bestfolio_top3"]:
        cfg = FAABESTFOLIO_MODE_REGISTRY[mode]
        tickers = sorted(set(cfg["funds"]))

        print(f"\n>>> Running: {mode}")
        prices = yf.download(tickers, start="2006-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        algo = FAABestFolio.from_registry(mode)
        res = algo.run(prices)

        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        print(f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | MaxDD: {stats['MaxDD']:.2%}")


if __name__ == "__main__":
    main()
