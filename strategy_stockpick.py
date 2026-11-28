#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PIOTROSKI F-SCORE + MOMENTUM — multi-factor stock-picking sleeve.
---------------------------------------------------------------------------
Academic basis: Piotroski (2000, Journal of Accounting Research) — 9 binary
fundamental signals summed to an F-score (0-9). Within high book-to-market
stocks, F 8-9 outperformed F 0-1 by ~23% annualized (1976-1996); the long side
added ~+7.5pp/yr over plain value. Chan, Jegadeesh & Lakonishok (1996, JF)
show price momentum and earnings/fundamental momentum carry independent
information — the combination beats either alone (Asness, Moskowitz &
Pedersen 2013, JF: value+momentum negatively correlated, combo Sharpe >
either standalone).

This sleeve applies the F-score as a quality filter on the S&P 500 (not
Piotroski's high-B/M universe), then ranks the F>=7 survivors by price
momentum. Three rebalance cadences test whether faster turnover earns its
keep; a 3/6/12-month momentum-lookback grid tests stability.

F-score signals (1 point each):
  Profitability: (1) ROA>0, (2) CFO>0, (3) dROA>0, (4) CFO>net income (accruals)
  Leverage/liquidity: (5) d(leverage)<0, (6) d(current ratio)>0,
                      (7) no new shares issued
  Efficiency: (8) d(gross margin)>0, (9) d(asset turnover)>0

Modes:
  piotroski_momentum   annual May rebalance, 12-1 momentum, F>=7, top 20
  piotroski_momentum_q quarterly rebalance, TTM F>=7, 12-1 momentum, top 20
  piotroski_momentum_m monthly momentum re-rank within quarterly F>=7 universe
  piotroski_only        annual, top 20 by F-score (tie-break: lowest P/B)
  momentum_only        annual, top 20 by 12-1 momentum (no quality filter)
  pm_3m_q / pm_6m_q    quarterly rebalance, 3-1 / 6-1 momentum lookback
  pm_3m_m / pm_6m_m    monthly rebalance, 3-1 / 6-1 momentum lookback

CITATIONS:
  - Piotroski (2000, JAR): F-score value strategy.
  - Chan, Jegadeesh & Lakonishok (1996, JF): price + earnings momentum.
  - Asness, Moskowitz & Pedersen (2013, JF): value+momentum combination.

ASSUMPTIONS (flagged):
  - A1: Index membership is point-in-time via data/investable_universe.py
    (members_on(index, rebalance_date)) — no survivorship bias by
    construction. Price-data coverage is the residual limit: delisted names
    without price history drop out via dropna (see SURVIVORSHIP BIAS WARNING
    in strategy_stockmom3.py for measured impact: -10.5pp momentum-only).
  - A2: Annual rebalance in May uses FY ending prior calendar year (10-Ks due
    ~Mar; conservative, no lookahead). Most S&P 500 are Dec year-end.
  - A3: Quarterly rebalance at Feb/May/Aug/Nov month-ends uses TTM through the
    prior quarter-end (~2-month reporting lag, conservative).
  - A4: TTM = sum of last 4 quarters (income/cashflow); balance sheet = latest
    quarter. dTTM compares vs the prior 4-quarter block (8 quarters history).
  - A5: Momentum = month-end close(t-1) / month-end close(t-n) - 1, n in
    {3,6,12}; most recent month skipped (Jegadeesh-Titman reversal).
  - A6: Equal-weight top 20; held between rebalances; no transaction costs in
    backtest (turnover reported separately).
  - A7: Piotroski's 23% is 1976-1996 high-B/M, equal-weighted. Expect decay on
    large-cap recent data; the *improvement over momentum_only* is the test.
  - A8: FMP fundamentals via data/pull_fundamentals.py; cached CSVs.
SOURCE:
  - Paper/site: Piotroski (2000, JAR) F-score; price momentum
      (Jegadeesh-Titman)
    - Status: verified rules; UNIVERSE HAS LABELED SURVIVORSHIP BIAS (A1)
      — pre-2021 candidate set is current constituents. Use
      strategy_stockpick_pit.py for the point-in-time version.
    - What we implemented: Piotroski F>=7 screen, rank survivors by
      price momentum, rebalance grid (3x2: lookback x frequency).
    - Our deviations: A1 universe bias (labeled, not hidden).
    - Validation: momentum-only 24.26%, Piotroski+momentum 18.03% —
      treat as UPPER BOUNDS (see stockpick_pit for the PIT versions:
      13.74% / 12.72%). FIX Oct 13 2026: main()/_run_mode now uses the
      runner's B.shift(1) (t+1 execution); pre-fix numbers above were
      computed with same-day execution (res.equity) and are further
      inflated — re-run pending.

ALGORITHM INTUITION:
  Cheap + strong: Piotroski's F-score filters for improving
    fundamentals, momentum ranks the survivors. Bets value and momentum
    combine better than either alone.

WHEN IT WORKS:
  Value recoveries with momentum confirmation.

WHEN IT DOESN'T:
  Momentum crashes; pre-2021 results are inflated by the A1
    survivorship bias — the PIT sibling measures the true drag.

PAPER-UNIQUE ITEMS:
  - A1 (labeled): non-PIT universe — current members backfilled.
    - F>=7 screen, then momentum rank; 3x2 rebalance grid.
    - Monthly rebalancing: turnover caveat applies (harder than TAA).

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

import logging
import os

import numpy as np
import pandas as pd

from algo import Algo
from data.ensure_cache import ensure_cache
from data.investable_universe import members_on
from result import AlgoResult
from taa_common.signals import _num
from trading_calendar import month_end

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
PANEL_CACHE = os.path.join(DATA, "sp500_prices.parquet")
FUND_ANNUAL = os.path.join(DATA, "fundamentals_cache.csv")
FUND_QTR = os.path.join(DATA, "fundamentals_quarterly.csv")

TOP_N = 20
F_MIN = 7


# Explicit data sources (§8.10): only yahoo/fmp names reach the price
# loader. The strategy is self-contained: S&P 500 constituent prices
# come from sp500_prices.parquet, fundamentals from the FMP-built CSV
# caches, and membership from data/membership/*.csv via members_on().
# SPY is declared as the benign ticker required_tickers() returns so
# the runner's non-empty panel gate passes. The dynamic PIT universe
# (index constituents) is NOT statically declarable.
DATA_SOURCES = {
    "yahoo": ["SPY"],
    "fmp": [],
    "fred": [],
    "parquet": ["sp500_prices.parquet"],
    "csv": ["fundamentals_cache.csv", "fundamentals_quarterly.csv"],
}


# ============================================================
# MODE REGISTRY
# ============================================================
STOCKPICK_MODE_REGISTRY = {
    "piotroski_momentum": {
        "label": "Piotroski F>=7 + 12-1 momentum, annual May rebalance",
        "citation": "Piotroski (2000); annual May, top-20 equal-weight.",
        "mom_lookback": 12,
        "rebalance": "annual",
        "quality": True,
    },
    "piotroski_momentum_q": {
        "label": "Piotroski F>=7 + 12-1 momentum, quarterly rebalance",
        "citation": "TTM F-score; rebalance Feb/May/Aug/Nov.",
        "mom_lookback": 12,
        "rebalance": "quarterly",
        "quality": True,
    },
    "piotroski_momentum_m": {
        "label": "Piotroski F>=7 + 12-1 momentum, monthly re-rank",
        "citation": "F universe refreshed quarterly; momentum picks monthly.",
        "mom_lookback": 12,
        "rebalance": "monthly",
        "quality": True,
    },
    "piotroski_only": {
        "label": "Piotroski F-score only, annual (tie-break: lowest P/B)",
        "citation": "No momentum filter; comparison mode.",
        "mom_lookback": 12,
        "rebalance": "annual",
        "quality": True,
        "no_momentum": True,
    },
    "momentum_only": {
        "label": "12-1 momentum only, annual, top 20 (no quality filter)",
        "citation": "No F-score filter; comparison mode.",
        "mom_lookback": 12,
        "rebalance": "annual",
        "quality": False,
    },
    "pm_3m_q": {
        "label": "Piotroski + 3-1 momentum, quarterly",
        "citation": "Sensitivity grid cell.",
        "mom_lookback": 3,
        "rebalance": "quarterly",
        "quality": True,
    },
    "pm_6m_q": {
        "label": "Piotroski + 6-1 momentum, quarterly",
        "citation": "Sensitivity grid cell.",
        "mom_lookback": 6,
        "rebalance": "quarterly",
        "quality": True,
    },
    "pm_3m_m": {
        "label": "Piotroski + 3-1 momentum, monthly",
        "citation": "Sensitivity grid cell.",
        "mom_lookback": 3,
        "rebalance": "monthly",
        "quality": True,
    },
    "pm_6m_m": {
        "label": "Piotroski + 6-1 momentum, monthly",
        "citation": "Sensitivity grid cell.",
        "mom_lookback": 6,
        "rebalance": "monthly",
        "quality": True,
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {
    "StockPick": [
        "piotroski_momentum",
        "piotroski_momentum_q",
        "piotroski_momentum_m",
        "piotroski_only",
        "momentum_only",
        "pm_3m_q",
        "pm_6m_q",
        "pm_3m_m",
        "pm_6m_m",
    ],
}


# ============================================================
# DATA LOADING
# ============================================================
_panel_cache = {}
_fund_cache = {}


def load_constituent_panel():
    if "panel" in _panel_cache:
        return _panel_cache["panel"]
    px = pd.read_parquet(ensure_cache("sp500_prices.parquet")).sort_index()
    # normalize ticker format (BRK.B -> BRK-B etc.)
    px.columns = [c.replace(".", "-") for c in px.columns]
    _panel_cache["panel"] = px
    return px


def _load_fund_csv(path):
    """Pivot (symbol, stmt, date) rows -> symbol-indexed annual/quarterly frames."""
    # Self-sufficient: ensure the fundamentals CSV exists via the registered builder.
    from data.ensure_cache import ensure_cache

    ensure_cache(os.path.basename(path))
    df = pd.read_csv(path)
    df["date"] = pd.to_datetime(df["date"])
    return df


def load_fundamentals_annual():
    if "ann" in _fund_cache:
        return _fund_cache["ann"]
    df = _load_fund_csv(FUND_ANNUAL)
    _fund_cache["ann"] = df
    return df


def load_fundamentals_quarterly():
    if "qtr" in _fund_cache:
        return _fund_cache["qtr"]
    df = _load_fund_csv(FUND_QTR)
    _fund_cache["qtr"] = df
    return df


# ============================================================
# F-SCORE COMPUTATION
# ============================================================
_STMT_IDX = {}


def _release_memory():
    """Runner hook (MEM-01): _STMT_IDX pins the full fundamentals table plus
    its groupby index after the F-score build; it is a pure memo."""
    _STMT_IDX.clear()


def _stmt_frame(df, symbol, stmt):
    # Perf (timeout fix): group row positions once per frame instead of
    # scanning the whole fundamentals table with two object-array == per
    # call. groupby(sort=False).indices keeps the original row order, so
    # the selected rows are identical to the boolean-mask version.
    ent = _STMT_IDX.get(id(df))
    if ent is None or ent[0] is not df:
        ent = (df, df.groupby(["symbol", "stmt"], sort=False).indices)
        _STMT_IDX.clear()
        _STMT_IDX[id(df)] = ent
    pos = ent[1].get((symbol, stmt))
    sub = df.iloc[pos if pos is not None else []].copy()
    sub = sub.sort_values("date").drop_duplicates("date", keep="last")
    return sub.set_index("date")


def compute_annual_fscores(symbols=None):
    """F-score per (fiscal year, symbol). Returns (scores, book_per_share).

    Result cached to data/annual_fscores.parquet for reuse across runs.
    """
    key = "ann_fs_" + (",".join(sorted(symbols)) if symbols else "all")
    cache_path = os.path.join(DATA, "annual_fscores.parquet")
    cache_pb_path = os.path.join(DATA, "annual_bookps.parquet")
    if key in _fund_cache:
        return _fund_cache[key]
    if symbols is None and os.path.exists(cache_path):
        out = pd.read_parquet(cache_path)
        pb = pd.read_parquet(cache_pb_path)
        _fund_cache[key] = (out, pb)
        return out, pb
    df = load_fundamentals_annual()
    if symbols is None:
        symbols = sorted(df["symbol"].unique())
    years = sorted(df["fiscalYear"].dropna().unique())
    out = pd.DataFrame(np.nan, index=years, columns=symbols)
    pb = pd.DataFrame(np.nan, index=years, columns=symbols)  # book value for tie-break
    for sym in symbols:
        try:
            inc = _stmt_frame(df, sym, "income-statement")
            bal = _stmt_frame(df, sym, "balance-sheet-statement")
            cf = _stmt_frame(df, sym, "cash-flow-statement")
        except Exception as e:
            print(f"  [stockpick] statement load failed for {sym} ({e}); skipping symbol")
            continue
        if inc.empty or bal.empty or cf.empty:
            continue
        # align on fiscal year
        for stmt_df in (inc, bal, cf):
            stmt_df["fy"] = _num(stmt_df["fiscalYear"])
        merged = (
            inc[["fy", "revenue", "grossProfit", "netIncome", "weightedAverageShsOut"]]
            .merge(
                bal[
                    ["fy"]
                    + [
                        c
                        for c in [
                            "totalAssets",
                            "totalCurrentAssets",
                            "totalCurrentLiabilities",
                            "longTermDebt",
                            "totalDebt",
                            "totalStockholdersEquity",
                        ]
                        if c in bal.columns
                    ]
                ],
                on="fy",
                how="inner",
                suffixes=("", "_b"),
            )
            .merge(cf[["fy", "operatingCashFlow"]], on="fy", how="inner")
        )
        merged = merged.sort_values("fy").drop_duplicates("fy", keep="last")
        if len(merged) < 2:
            continue
        for c in [
            "revenue",
            "grossProfit",
            "netIncome",
            "weightedAverageShsOut",
            "totalAssets",
            "totalCurrentAssets",
            "totalCurrentLiabilities",
            "longTermDebt",
            "totalDebt",
            "totalStockholdersEquity",
            "operatingCashFlow",
        ]:
            merged[c] = _num(merged[c])
        debt = merged["longTermDebt"].fillna(merged["totalDebt"])
        roa = merged["netIncome"] / merged["totalAssets"]
        lev = debt / merged["totalAssets"]
        cr = merged["totalCurrentAssets"] / merged["totalCurrentLiabilities"]
        gm = merged["grossProfit"] / merged["revenue"]
        at = merged["revenue"] / merged["totalAssets"]
        cfo = merged["operatingCashFlow"]

        score = pd.Series(0.0, index=merged.index)
        score += (roa > 0).astype(float)
        score += (cfo > 0).astype(float)
        score += (roa.diff() > 0).astype(float)
        score += (cfo > merged["netIncome"]).astype(float)
        score += (lev.diff() < 0).astype(float)
        score += (cr.diff() > 0).astype(float)
        # no new shares: shares outstanding did not increase
        sh = merged["weightedAverageShsOut"]
        score += ((sh.diff() <= 0) | (sh.diff() / sh.shift(1) < 0.01)).astype(float)
        score += (gm.diff() > 0).astype(float)
        score += (at.diff() > 0).astype(float)

        valid = merged[["netIncome", "totalAssets", "operatingCashFlow", "revenue", "grossProfit"]].notna().all(axis=1)
        for fy, s, v in zip(merged["fy"], score, valid, strict=False):
            if v and fy in out.index:
                out.loc[fy, sym] = s
                eq = merged.loc[merged["fy"] == fy, "totalStockholdersEquity"]
                shv = merged.loc[merged["fy"] == fy, "weightedAverageShsOut"]
                if len(eq) and eq.iloc[0] and shv.iloc[0]:
                    pb.loc[fy, sym] = shv.iloc[0] and (eq.iloc[0] / shv.iloc[0])
    _fund_cache[key] = (out, pb)
    if symbols is None:
        try:
            out.to_parquet(cache_path)
            pb.to_parquet(cache_pb_path)
        except Exception as _e:
            logging.getLogger(__name__).warning("strategy_stockpick.py:332 swallowed %s: %s", type(_e).__name__, _e)
            pass
    return out, pb


def compute_ttm_fscores(symbols=None):
    """F-score per quarter-end from TTM financials. Index: quarter-end dates.

    Vectorized per symbol: TTM = rolling-4 sum (income/cashflow); balance
    sheet = latest quarter; dTTM compares vs the TTM ending 4 quarters prior.
    Result cached to data/ttm_fscores.parquet for reuse across runs.
    """
    cache_path = os.path.join(DATA, "ttm_fscores.parquet")
    _all_symbols = symbols is None  # remember before symbols is filled in below
    if symbols is None:
        if "qtr_fs_all" in _fund_cache:
            return _fund_cache["qtr_fs_all"]
        # FX-FSCORE-CACHE-01: rebuild when the fundamentals source is newer than the cache
        _src = FUND_QTR
        _stale = (
            os.path.exists(cache_path)
            and os.path.exists(_src)
            and os.path.getmtime(_src) > os.path.getmtime(cache_path)
        )
        if _stale:
            print(f"  [stockpick] {os.path.basename(_src)} newer than ttm_fscores.parquet; rebuilding F-score cache")
        if os.path.exists(cache_path) and not _stale:
            out = pd.read_parquet(cache_path)
            _fund_cache["qtr_fs_all"] = out
            return out
    df = load_fundamentals_quarterly()
    if symbols is None:
        symbols = sorted(df["symbol"].unique())

    series = {}
    for sym in symbols:
        try:
            inc = _stmt_frame(df, sym, "income-statement").sort_index()
            bal = _stmt_frame(df, sym, "balance-sheet-statement").sort_index()
            cf = _stmt_frame(df, sym, "cash-flow-statement").sort_index()
        except Exception as e:
            print(f"  [stockpick] quarterly statement load failed for {sym} ({e}); skipping symbol")
            continue
        if inc.empty or bal.empty or cf.empty:
            continue
        for c in ["revenue", "grossProfit", "netIncome", "weightedAverageShsOut"]:
            inc[c] = _num(inc[c])
        for c in ["totalAssets", "totalCurrentAssets", "totalCurrentLiabilities", "longTermDebt", "totalDebt"]:
            bal[c] = _num(bal[c])
        cf["operatingCashFlow"] = _num(cf["operatingCashFlow"])

        # master timeline = income statement quarter-ends
        idx = inc.index
        ttm = inc[["revenue", "grossProfit", "netIncome"]].rolling(4).sum()
        ttm_cfo = cf[["operatingCashFlow"]].reindex(idx).rolling(4).sum()["operatingCashFlow"]
        ttm = ttm.assign(cfo=ttm_cfo.values)
        ttm_p = ttm.shift(4)
        b = bal.reindex(idx, method="ffill")
        b_p = bal.shift(4).reindex(idx, method="ffill")

        ta = b["totalAssets"]
        ta_p = b_p["totalAssets"]
        debt = b["longTermDebt"].fillna(b["totalDebt"])
        debt_p = b_p["longTermDebt"].fillna(b_p["totalDebt"])
        cr = b["totalCurrentAssets"] / b["totalCurrentLiabilities"]
        cr_p = b_p["totalCurrentAssets"] / b_p["totalCurrentLiabilities"]
        roa = ttm["netIncome"] / ta
        roa_p = ttm_p["netIncome"] / ta_p
        gm = ttm["grossProfit"] / ttm["revenue"]
        gm_p = ttm_p["grossProfit"] / ttm_p["revenue"]
        at = ttm["revenue"] / ta
        at_p = ttm_p["revenue"] / ta_p
        sh = inc["weightedAverageShsOut"]
        sh_p = inc["weightedAverageShsOut"].shift(4)

        s = pd.Series(0.0, index=idx)
        s += (roa > 0).astype(float)
        s += (ttm["cfo"] > 0).astype(float)
        s += (roa > roa_p).astype(float)
        s += (ttm["cfo"] > ttm["netIncome"]).astype(float)
        s += ((debt / ta) < (debt_p / ta_p)).astype(float)
        s += (cr > cr_p).astype(float)
        sh_growth = (sh - sh_p) / sh_p
        s += ((sh <= sh_p) | (sh_growth < 0.01)).astype(float)
        s += (gm > gm_p).astype(float)
        s += (at > at_p).astype(float)

        # require core TTM fields valid
        valid = (
            ttm[["revenue", "grossProfit", "netIncome", "cfo"]].notna().all(axis=1)
            & ta.notna()
            & ta_p.notna()
            & (ta > 0)
            & (ta_p > 0)
        )
        s = s.where(valid)
        # NaN comparisons -> False -> 0; keep only rows with enough history
        s = s.fillna(0.0)
        s[~valid] = np.nan
        series[sym] = s

    if not series:
        return pd.DataFrame()
    out = pd.DataFrame(series).sort_index()
    # restrict index to quarter-ends
    out.index = out.index.to_period("Q").to_timestamp("Q")
    out = out.groupby(level=0).last()
    if _all_symbols:
        _fund_cache["qtr_fs_all"] = out
        try:
            out.to_parquet(cache_path)
        except Exception as _e:
            logging.getLogger(__name__).warning("strategy_stockpick.py:430 swallowed %s: %s", type(_e).__name__, _e)
            pass
    return out


# ============================================================
# MOMENTUM
# ============================================================
def momentum_panel(px_monthly, lookback):
    """12-1 style momentum: p(t-1)/p(t-n) - 1 on month-end closes."""
    p = px_monthly
    return p.shift(1) / p.shift(lookback) - 1.0


# ============================================================
# STRATEGY
# ============================================================
class StockPick(Algo):
    PIT_MANAGED_UNIVERSE = True  # #25: loads own panel; runner supplies minimal frame

    def required_tickers(self):
        # Self-loads its own panel; give the runner a non-empty SPY frame
        # (source scan otherwise picks up strings like "CAGR" as tickers
        # and skips the PIT SPY injection -> "insufficient data (0 tickers)").
        return ["SPY"]

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "StockPick":
        key = mode.lower()
        if key not in STOCKPICK_MODE_REGISTRY:
            raise ValueError(f"Unknown StockPick mode: {mode}")
        cfg = STOCKPICK_MODE_REGISTRY[key].copy()
        return StockPick(mode=key, **cfg, **kwargs)

    def __init__(
        self,
        mode="piotroski_momentum",
        mom_lookback=12,
        rebalance="annual",
        quality=True,
        no_momentum=False,
        top_n=TOP_N,
        f_min=F_MIN,
        index="sp500",
        **kwargs,
    ):
        super().__init__(**kwargs)
        self.mode = mode
        self.mom_lookback = int(mom_lookback)
        self.rebalance = rebalance
        self.index = index  # point-in-time membership universe (sp500/nasdaq100/dow30)
        self.quality = quality
        self.no_momentum = no_momentum
        self.top_n = int(top_n)
        self.f_min = f_min
        self.investable = []  # set in run() from panel
        self._picks = {}  # rebalance date -> list of tickers (for turnover)
        self._coverage = {}  # rebalance date -> % of universe with F-score

    # --------------------------------------------------------
    def _rebalance_dates(self, months):
        months = pd.DatetimeIndex(months)
        if self.rebalance == "annual":
            return months[months.month == 5]
        if self.rebalance == "quarterly":
            return months[months.month.isin([2, 5, 8, 11])]
        return months  # monthly

    def _f_universe(self, rdate, months):
        """Tickers with F >= f_min usable at rebalance date rdate."""
        if self.rebalance == "annual":
            fy = rdate.year - 1
            fs, _ = compute_annual_fscores()
            if fy not in fs.index:
                return []
            row = fs.loc[fy].dropna()
            self._coverage[rdate] = len(row) / len(fs.columns)
            return row[row >= self.f_min].index.tolist()
        # quarterly / monthly: TTM F-score through prior quarter-end
        fs = compute_ttm_fscores()
        # latest quarter-end strictly before rdate, with reporting lag:
        # quarterly rebalance months (Feb/May/Aug/Nov) use TTM through the
        # quarter ending 2 months prior; monthly uses latest available.
        if self.rebalance == "quarterly":
            qe = (rdate - pd.DateOffset(months=2)).to_period("Q").to_timestamp("Q")
        else:
            qe = (rdate - pd.DateOffset(months=2)).to_period("Q").to_timestamp("Q")
        avail = fs.index[fs.index <= qe]
        if len(avail) == 0:
            return []
        row = fs.loc[avail[-1]].dropna()
        self._coverage[rdate] = len(row) / len(fs.columns)
        return row[row >= self.f_min].index.tolist()

    def _compute_monthly_weights(self, px_daily):
        px_m = month_end(px_daily[px_daily.notna().any(axis=1)], "last")
        # last-tradable-day labels (values unchanged; signal dates must be trading days)
        _td = (
            px_daily[px_daily.notna().any(axis=1)]
            .groupby(px_daily[px_daily.notna().any(axis=1)].index.to_period("M"))
            .tail(1)
            .index
        )
        px_m = px_m.set_axis(px_m.index.to_period("M")).reindex(_td.to_period("M"))
        px_m.index = _td
        months = px_m.index  # last tradable day of each month
        mom = momentum_panel(px_m, self.mom_lookback)
        tickers = list(px_daily.columns)
        self.investable = tickers

        rdates = self._rebalance_dates(months)
        # for monthly mode, F universe refreshes quarterly
        funiv_cache = {}
        B = pd.DataFrame(0.0, index=months, columns=tickers)
        prev_picks = []
        # P/B tie-break data (annual only)
        _, book_ps = compute_annual_fscores() if self.no_momentum else (None, None)

        for rdate in rdates:
            # Point-in-time index membership: only stocks that were actually
            # in the index on this rebalance date are eligible (no survivorship
            # bias). Tickers without price data drop out via dropna below.
            pit_members = set(members_on(self.index, rdate.date()))
            if self.rebalance == "monthly":
                # refresh F universe quarterly (Feb/May/Aug/Nov), else reuse
                qkey = rdate.to_period("Q")
                if qkey not in funiv_cache:
                    funiv_cache[qkey] = self._f_universe(rdate, months)
                funiv = funiv_cache[qkey]
            else:
                funiv = self._f_universe(rdate, months)

            mom_row = mom.loc[rdate].dropna() if rdate in mom.index else pd.Series(dtype=float)
            # valid momentum requires price at both endpoints (dropna handles)
            if self.no_momentum:
                # rank by F-score desc, tie-break lowest P/B
                fs, pb = compute_annual_fscores()
                fy = rdate.year - 1
                if fy not in fs.index:
                    picks = prev_picks
                else:
                    frow = fs.loc[fy].dropna()
                    frow = frow[frow >= self.f_min]
                    if book_ps is not None and fy in book_ps.index:
                        px_now = px_m.loc[rdate]
                        pb_row = (px_now / book_ps.loc[fy]).replace([np.inf, -np.inf], np.nan)
                        order = pd.DataFrame({"f": frow}).join(pb_row.rename("pb"), how="left")
                        order = order.sort_values(["f", "pb"], ascending=[False, True])
                    else:
                        order = frow.sort_values(ascending=False).to_frame("f")
                    # restrict to tickers with price data AND point-in-time members
                    [t for t in order.index if t in mom_row.index or t in tickers]
                    picks = [t for t in order.index if t in tickers and t in pit_members][: self.top_n]
            elif not self.quality:
                mom_pit = mom_row[mom_row.index.isin(pit_members)]
                picks = mom_pit.sort_values(ascending=False).head(self.top_n).index.tolist()
            else:
                cand = mom_row[mom_row.index.isin(funiv)]
                cand = cand[cand.index.isin(pit_members)]
                picks = cand.sort_values(ascending=False).head(self.top_n).index.tolist()
            if not picks:
                picks = prev_picks  # hold through data gaps
            self._picks[rdate] = picks
            # turnover accounting
            prev_picks = picks

        # forward-fill picks across months
        pick_series = pd.Series({d: p for d, p in self._picks.items()})
        for dt in months:
            past = pick_series.index[pick_series.index <= dt]
            if len(past) == 0:
                continue
            picks = pick_series.loc[past[-1]]
            if picks:
                B.loc[dt, picks] = 1.0 / len(picks)
        return B

    def turnover_annualized(self):
        """One-way annualized turnover from rebalance picks."""
        dates = sorted(self._picks)
        if len(dates) < 2:
            return np.nan
        sold = 0
        for a, b in zip(dates[:-1], dates[1:], strict=True):
            pa, pb_ = set(self._picks[a]), set(self._picks[b])
            sold += len(pa - pb_)
        years = (dates[-1] - dates[0]).days / 365.25
        if years <= 0:
            return np.nan
        return (sold / self.top_n) / years

    def coverage_report(self):
        if not self._coverage:
            return np.nan
        return float(np.mean(list(self._coverage.values())))

    def compute_valid_start_date(self, prices_daily):
        px_m = month_end(prices_daily[prices_daily.notna().any(axis=1)], "last")
        rdates = self._rebalance_dates(px_m.index)
        if len(rdates) == 0:
            return px_m.index[0]
        # need momentum history too
        mom_start = px_m.index[min(self.mom_lookback + 1, len(px_m) - 1)]
        start = max(rdates[0], mom_start)
        if self.rebalance in ("quarterly", "monthly"):
            # TTM F-scores need 8 quarters of history
            try:
                fs = compute_ttm_fscores()
                if len(fs.index):
                    start = max(start, fs.index[0] + pd.DateOffset(months=3))
            except Exception as e:
                print(f"  [stockpick] TTM F-score computation failed ({e}); keeping default start date")
        return start

    def run_daily_direct(self, prices_daily, initial_wealth=1.0) -> AlgoResult:
        B_m = self._compute_monthly_weights(prices_daily)
        start = self.compute_valid_start_date(prices_daily)
        px = prices_daily.loc[start:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        B_d = B_m.reindex(px.index).ffill().fillna(0.0).reindex(columns=self.investable)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        # stock-picking sleeve: load constituent panel internally (S is the
        # shared ETF frame, which lacks these tickers)
        panel = load_constituent_panel()
        return self.run_daily_direct(panel)


def _run_mode(mode):
    from utils_plotting import compute_stats

    algo = StockPick.from_registry(mode)
    res = algo.run(None)
    # Runner-convention equity: res.B holds signal-date weights
    # (Convention A); the single execution shift B.shift(1) gives
    # next-day execution. res.equity read standalone would be
    # same-day (not timing-safe) — fixed 2026-10-13.
    port = (res.B.shift(1).fillna(0.0) * (res.X - 1)).sum(axis=1)
    eq = (1.0 + port).cumprod()
    stats = compute_stats(eq)
    return algo, stats


def main():
    from data_loader import load_prices_with_fallback
    from utils_plotting import compute_stats

    print("=" * 72)
    print("PIOTROSKI F-SCORE + MOMENTUM — validation")
    print("=" * 72)
    rows = []
    algos = {}
    for mode in STOCKPICK_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        try:
            algo, stats = _run_mode(mode)
            algos[mode] = algo
            to = algo.turnover_annualized()
            cov = algo.coverage_report()
            print(
                f"  CAGR {stats['CAGR']:.2%}  Sharpe {stats['Sharpe']:.2f}  "
                f"MaxDD {stats['MaxDD']:.2%}  turnover {to:.2f}/yr  "
                f"F-coverage {cov:.0%}",
                flush=True,
            )
            rows.append(
                {
                    "mode": mode,
                    "CAGR": stats["CAGR"],
                    "Sharpe": stats["Sharpe"],
                    "MaxDD": stats["MaxDD"],
                    "turnover": to,
                    "coverage": cov,
                }
            )
        except Exception as e:
            print(f"  FAILED: {e}", flush=True)
            import traceback

            traceback.print_exc()

    # SPY benchmark
    spy = load_prices_with_fallback(["SPY"])["SPY"].dropna()
    spy_eq = (1 + spy.pct_change().fillna(0)).cumprod()
    s = compute_stats(spy_eq)
    print(f"\nSPY buy-hold: CAGR {s['CAGR']:.2%}  Sharpe {s['Sharpe']:.2f}  MaxDD {s['MaxDD']:.2%}")

    # sensitivity grid summary
    print("\n" + "=" * 72)
    print("SENSITIVITY GRID (piotroski+momentum): lookback x rebalance")
    print("=" * 72)
    grid_modes = ["pm_3m_q", "pm_6m_q", "piotroski_momentum_q", "pm_3m_m", "pm_6m_m", "piotroski_momentum_m"]
    for m in grid_modes:
        r = next((x for x in rows if x["mode"] == m), None)
        if r:
            print(f"  {m:22s} CAGR {r['CAGR']:.2%}  Sharpe {r['Sharpe']:.2f}  turnover {r['turnover']:.2f}/yr")

    # subperiod stability for grid cells
    print("\nSubperiod Sharpe (grid cells):")
    load_constituent_panel()
    for m in grid_modes:
        algo = algos.get(m)
        if algo is None:
            continue
        res = algo.run(None)
        eq = res.equity
        rets = eq.pct_change().dropna()
        cuts = [
            ("2000-2008", "2000-01-01", "2008-12-31"),
            ("2009-2016", "2009-01-01", "2016-12-31"),
            ("2017-2026", "2017-01-01", "2026-12-31"),
        ]
        ss = []
        for name, a, b in cuts:
            r = rets[a:b]
            sh = (r.mean() / r.std() * np.sqrt(252)) if len(r) > 50 and r.std() > 0 else np.nan
            ss.append(f"{name}:{sh:.2f}")
        print(f"  {m:22s} " + "  ".join(ss))

    pd.DataFrame(rows).to_csv(os.path.join(DATA, "stockpick_validation.csv"), index=False)
    print("\nWrote data/stockpick_validation.csv")


if __name__ == "__main__":
    main()
