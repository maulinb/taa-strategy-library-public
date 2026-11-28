#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Fri Oct  9 2026

@author: maulin

TRENDYCMACRO — Durian & Vojtko (Quantpedia) / AllocateSmartly replication
-------------------------------------------------------------------------
Monthly market-timing strategy combining an economic-strength maintenance
rule with a trend + yield-curve entry rule.

Rules (AllocateSmartly's public specification — FULLY SPECIFIED):
  At the close on the last trading day of month M:
  1. ECONOMIC-STRENGTH RULE (maintains, never initiates): compute the
     year-over-year change — as of the prior month-end (1-month reporting
     lag) — in Real Retail & Food Services Sales (RRSFS), Industrial
     Production (INDPRO) and Housing Starts (HOUST). If all three are
     positive AND the strategy is currently long, stay long SPY.
  2. Otherwise, go/stay long SPY only if ALL THREE hold:
       a. SPY price > its 200-day average;
       b. 200-day Rachev ratio of SPY (on returns in excess of BIL) > 1;
       c. 10Y Treasury yield > 3M Treasury yield (non-inverted curve).
     Else hold cash (BIL).
  3. Hold until the final trading day of M+1. Rebalance monthly.

CITATIONS:
  - AllocateSmartly, "Testing TrendYCMacro from Durian & Vojtko of
    Quantpedia":
    https://allocatesmartly.com/testing-trendycmacro-from-durian-and-vojtko-of-quantpedia/
  - Quantpedia, "Avoid Equity Bear Markets with a Market Timing Strategy
    — Revisiting our research":
    https://quantpedia.com/avoid-equity-bear-markets-with-a-market-timing-strategy-revisiting-our-research/
  - Durian & Vojtko, original paper (SSRN).

NOTES:
  - Month-end signals apply to the following month (no lookahead).
  - No weights are emitted before 200 trading days of SPY plus 13 months
    of macro history exist.
  - FRED macro series are REVISED (latest vintage), not real-time
    vintages — the authors' unbiased test and AllocateSmartly's vintaged
    replication both use point-in-time data. This is a labeled deviation.

ASSUMPTIONS (flagged):
  - A1: FRED series used: RRSFS, INDPRO, HOUST (monthly), DGS10 and DTB3
    (daily, month-end value). Latest-vintage data, not ALFRED vintages.
  - A2: Rachev ratio uses AllocateSmartly's explicit definition: mean of
    daily excess returns above the 200-day median divided by the mean
    below the median, times -1 (NOT the tail-based academic Rachev).
    Excess = SPY daily % return minus BIL daily % return.
  - A3: "200-day average" = 200-trading-day simple moving average of
    SPY daily closes.
  - A4: YoY macro change uses the 1-month-lagged values: at price
    month-end T, YoY = v(mkey)/v(mkey-12m) - 1 where mkey is the
    calendar month-end and v is the lagged series. Macro lookups align
    on calendar month-end (FRED), prices on last trading day.
  - A5: initial state = cash (not long); economic strength can only
    maintain, never initiate.
SOURCE:
  - Paper/site: AllocateSmartly, "Testing TrendYCMacro from Durian
      & Vojtko of Quantpedia"
    - URL: https://allocatesmartly.com/testing-trendycmacro-from-durian-and-vojtko-of-quantpedia/
    - Status: verified replication (rules fully specified)
    - What we implemented: economic-strength maintenance rule
      (RRSFS/INDPRO/HOUST YoY all positive, 1m reporting lag — maintains,
      never initiates) + entry rule (SPY>200d, 200d Rachev ratio of
      SPY-over-BIL > 1, 10Y > 3M); long SPY else BIL; monthly.
    - Our deviations: none material; FRED series are latest-vintage
      (revised) — standard caveat for macro series in this library.
    - Validation: see WHERE TO FIND RESULTS.

ALGORITHM INTUITION:
  Macro-confirmed trend following: the economy gets a vote on
    staying long (all three macro series positive YoY maintains), while
    trend + Rachev + curve decide entries. Bets the economy confirms
    the trend.

WHEN IT WORKS:
  Mid-cycle trends with solid macro data.

WHEN IT DOESN'T:
  Late-cycle tops: macro stays positive as the market rolls over,
    so the maintenance rule overstays; FRED revisions add noise.

PAPER-UNIQUE ITEMS:
  - Maintenance rule never initiates — entry requires all three
      of trend/Rachev/curve.
    - 200-day Rachev ratio (upper/lower partial moment ratio) > 1 on
      SPY-over-BIL excess returns.
    - 1-month reporting lag on all macro inputs.

DRAWDOWN ANATOMY:
  needs review — populate from a validation run.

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
    "yahoo": ["BIL", "SPY"],
    "fmp": [],
    "fred": ["DGS10", "DTB3", "HOUST", "INDPRO", "RRSFS"],
    "parquet": [],
    "csv": [],
}

# ============================================================
# TRENDYCMACRO MODE REGISTRY
# ============================================================
TRENDYCMACRO_MODE_REGISTRY = {
    "trendycmacro_standard": {
        "tickers": {"equity": "SPY", "cash": "BIL"},
        "label": "TrendYCMacro (Durian & Vojtko, standard)",
        "citation": (
            "Durian & Vojtko (Quantpedia) via AllocateSmartly: monthly "
            "econ-strength maintenance (YoY RRSFS/INDPRO/HOUST, 1m lag) + "
            "entry requires SPY>200d, 200d Rachev>1, 10Y>3M; else BIL"
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"TrendYCMacro": ["trendycmacro_standard"]}


# ============================================================
# TRENDYCMACRO
# ============================================================
class TrendYCMacro(Algo):
    PRICE_TYPE = "absolute"

    MACRO_SERIES = ["RRSFS", "INDPRO", "HOUST", "DGS10", "DTB3"]

    @staticmethod
    def from_registry(mode: str, econ=None, **kwargs) -> "TrendYCMacro":
        key = mode.lower()

        if key not in TRENDYCMACRO_MODE_REGISTRY:
            raise ValueError(f"Unknown TrendYCMacro registry mode: {mode}")

        cfg = TRENDYCMACRO_MODE_REGISTRY[key].copy()

        if econ is None:
            try:
                from data_loader import load_fred_with_fallback

                econ = {}
                for sid in TrendYCMacro.MACRO_SERIES:
                    s = load_fred_with_fallback(sid)
                    if s is None or s.dropna().empty:
                        raise ValueError(f"FRED {sid} unavailable")
                    econ[sid] = s
            except Exception as e:
                raise ValueError(f"TrendYCMacro needs FRED data: {e}") from e

        return TrendYCMacro(
            config=cfg,
            equity=kwargs.pop("equity", cfg["tickers"]["equity"]),
            cash=kwargs.pop("cash", cfg["tickers"]["cash"]),
            mode=key,
            econ=econ,
            **kwargs,
        )

    def __init__(self, equity="SPY", cash="BIL", mode="trendycmacro_standard", econ=None, config=None, **kwargs):
        super().__init__(min_history_months=14, **kwargs)

        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.equity = tickers["equity"]
        self.cash = tickers["cash"]
        self.mode = mode
        self.econ = econ or {}

        self.all_assets = [self.equity, self.cash]
        self.investable = list(self.all_assets)
        self._start_date = None

    # --------------------------------------------------------
    # HELPERS
    # --------------------------------------------------------
    def _macro_monthly(self):
        """Monthly macro frame with 1-month reporting lag applied."""
        out = {}
        for sid in ("RRSFS", "INDPRO", "HOUST"):
            s = self.econ[sid].sort_index().resample("ME").last().ffill()
            out[sid] = s.shift(1)  # 1-month reporting lag
        dgs10 = self.econ["DGS10"].sort_index().resample("ME").last().ffill()
        dtb3 = self.econ["DTB3"].sort_index().resample("ME").last().ffill()
        out["DGS10"] = dgs10
        out["DTB3"] = dtb3
        return pd.DataFrame(out)

    @staticmethod
    def _rachev_ratio(excess: pd.Series) -> float:
        """AS's Rachev definition: mean(excess[excess > median]) /
        mean(excess[excess < median]) * -1, over 200 trading days."""
        x = excess.dropna().values
        if len(x) < 190:  # ~200 trading days -> 199 returns; allow small gaps
            return np.nan
        med = np.median(x)
        above = x[x > med]
        below = x[x < med]
        if len(above) == 0 or len(below) == 0:
            return np.nan
        denom = below.mean()
        if abs(denom) < 1e-12:
            return np.inf if above.mean() > 0 else 0.0
        return (above.mean() / denom) * -1.0

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.all_assets if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")
        for k in self.MACRO_SERIES:
            if k not in self.econ or self.econ[k] is None:
                raise ValueError(f"TrendYCMacro missing FRED: {k}")

        spy = prices_daily[self.equity].dropna()
        if len(spy) < 210:
            raise ValueError(f"{self.equity} has only {len(spy)} daily obs; 210 required.")

        macro = self._macro_monthly().dropna()
        if len(macro) < 14:
            raise ValueError("Insufficient macro history; 14 months required.")

        first_daily_ok = spy.index[209]
        first_macro_ok = macro.index[13]
        return max(first_daily_ok, first_macro_ok)

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        px = prices_daily[self.all_assets]
        prices_m = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1)

        spy_d = prices_daily[self.equity].dropna()
        bil_d = prices_daily[self.cash].dropna()
        sma200 = spy_d.rolling(200).mean()

        macro = self._macro_monthly()

        B = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)

        is_long = False  # A5: start in cash
        for date in prices_m.index:
            ts = pd.Timestamp(date)
            # Calendar month-end key for macro alignment (FRED monthly is
            # calendar month-end; prices are last trading day).
            mkey = ts + pd.offsets.MonthEnd(0)

            # --- economic-strength inputs (YoY, 1-month lag baked in) ---
            econ_ok = True
            if mkey not in macro.index:
                econ_ok = False
            else:
                mkey_12 = mkey - pd.DateOffset(months=12)
                if mkey_12 not in macro.index:
                    econ_ok = False
                else:
                    for sid in ("RRSFS", "INDPRO", "HOUST"):
                        v_now = macro.loc[mkey, sid]
                        v_past = macro.loc[mkey_12, sid]
                        if pd.isna(v_now) or pd.isna(v_past) or v_past == 0:
                            econ_ok = False
                            break
                        if not (v_now / v_past - 1.0 > 0):
                            econ_ok = False
                            break

            # --- trend / yield-curve inputs ---
            inputs_ok = False
            above_200d, rachev, curve_ok = False, np.nan, False
            if mkey in macro.index:
                try:
                    p = spy_d.loc[:ts].iloc[-1]
                    s200 = sma200.loc[:ts].iloc[-1]
                    above_200d = bool(p > s200)

                    win = spy_d.loc[:ts].iloc[-200:]
                    bil_win = bil_d.reindex(win.index).ffill()
                    ex_spy = win.pct_change(fill_method=None).dropna()
                    ex_bil = bil_win.pct_change(fill_method=None).dropna()
                    excess = ex_spy.sub(ex_bil, fill_value=0.0)
                    rachev = self._rachev_ratio(excess)

                    y10 = macro.loc[mkey, "DGS10"]
                    y3m = macro.loc[mkey, "DTB3"]
                    curve_ok = bool(y10 > y3m)
                    inputs_ok = (
                        not pd.isna(s200)
                        and not pd.isna(rachev)
                        and not pd.isna(y10)
                        and not pd.isna(y3m)
                        and len(win) >= 200
                    )
                except (KeyError, IndexError):
                    inputs_ok = False

            row = pd.Series(0.0, index=self.investable)
            if is_long and econ_ok:
                is_long = True  # strength maintains
            elif inputs_ok and above_200d and rachev > 1.0 and curve_ok:
                is_long = True
            else:
                is_long = False

            row[self.equity if is_long else self.cash] = 1.0
            B.loc[date] = row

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

        B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)

        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-6)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(f"Daily TrendYCMacro weights do not sum to 1.0. First bad date: {bad_dates[0]}")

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

    cfg = TRENDYCMACRO_MODE_REGISTRY["trendycmacro_standard"]
    universe = [cfg["tickers"]["equity"], cfg["tickers"]["cash"]]

    print("\n>>> Running: trendycmacro_standard")
    prices = yf.download(universe, start="1990-01-01", auto_adjust=True)["Close"]
    if isinstance(prices.columns, pd.MultiIndex):
        prices.columns = prices.columns.get_level_values(-1)
    prices = prices.ffill()

    algo = TrendYCMacro.from_registry("trendycmacro_standard")
    res = algo.run(prices)

    active = res.B.sum(axis=1) > 1e-12
    first_active = active[active].index[0]
    rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).loc[first_active:]
    equity = (1 + rets).cumprod()
    stats = compute_stats(equity)
    print(
        f"Window: {equity.index[0].date()} -> {equity.index[-1].date()} | "
        f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
        f"MaxDD: {stats['MaxDD']:.2%} | Vol: {stats['Vol']:.2%}"
    )
    # diagnostics: fraction of time long, Rachev distribution
    w = res.B.loc[first_active:]
    print(f"Time long SPY: {(w[cfg['tickers']['equity']] > 0.5).mean():.1%}")


if __name__ == "__main__":
    main()
