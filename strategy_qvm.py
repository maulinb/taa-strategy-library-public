#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Quality-Value-Momentum (QVM) stock screen.

SOURCE:
  - Paper/site: practitioner factor literature. The quality-value-momentum
    combination follows Asness, Frazzini & Pedersen ("Quality Minus Junk",
    2013, working paper) for quality, classic value (EBIT/EV a la
    Greenblatt's Magic Formula, "The Little Book That Beats the Market",
    2005/2010), and Jegadeesh-Titman (1993) momentum. This file implements
    the community-standard QVM screen, not a single paper's exact spec.
  - Replication status: ORIGINAL RESEARCH / community spec — no single
    published composite backtest is replicated; our measured numbers stand
    alone.
  - What we implemented: S&P 500 point-in-time membership
    (data.investable_universe.members_on). Annual May rebalance using the
    fiscal year ending in the prior calendar year (same conservative PIT
    convention as strategy_stockpick.py A2 — 10-Ks due ~Mar, no lookahead).
    Quality filters (each keeps the top 70% of candidates):
      1. OCF/Debt — operating cash flow / total debt (FCF/Debt proxy; the
         cached panel has no capex field, so FCF is approximated by
         operating cash flow — LABELED PROXY)
      2. Gross margin = grossProfit / revenue
      3. Accruals = (netIncome - operatingCashFlow) / totalAssets (Sloan
         1996); keep the LOWEST 70% (low accruals = high earnings quality)
    Then value: top 20% by OCF/totalAssets (cash ROA as an EBIT/EV proxy;
    the cached panel has neither EBIT nor market-cap/EV fields — LABELED
    PROXY). Equal-weight survivors, held for 12 months.
    Momentum leg: rank the value survivors by 12-1 price momentum and keep
    the top half (the "M" in QVM; without it this would be QV).
  - Data: data/fundamentals_pit_annual.csv (330 FMP-covered symbols — a
    subset of the ~500 members; documented coverage limit), price panel
    shared with strategy_stockmom.py.
  - Validation: ours 5.63%/0.30/-20.89%, avg 4.0 names (2022-05-31->
    2026-10-09). Short window and concentrated portfolio reflect the
    sparse fundamental coverage (59-101 candidates/year); treat as a
    proof-of-concept, not a full-history backtest. See
    data/qvm_validation.csv.
  - Our deviations: proxies labeled above; annual (not monthly) rebalance
    because fundamentals are annual.

ALGORITHM INTUITION:
  Quality first (don't buy junk), then cheap (don't overpay), then
  momentum (don't catch falling knives). Each leg is weak alone — quality
  without value overpays for safety, value without quality buys value
  traps, either without momentum fights the trend. The sequential filter
  bets the intersection (profitable, cheap, rising) beats the market with
  less drawdown than raw value or raw momentum.

WHEN IT WORKS:
  Value recoveries where the cheap names are also profitable (not value
  traps): the quality filter is the differentiator vs plain EBIT/EV
  screens. Works when fundamentals and price agree — earnings quality
  confirming the price trend.
  [inferred from strategy type]

WHEN IT DOESN'T:
  Growth-led bubbles (1999, 2020-21): quality-value screens structurally
  underweight the market's leadership and lag badly. Factor crowding:
  post-2013 the QVM intersection is well-known; expect decay vs the
  academic backtests. Single-year rebalance means slow reaction to
  fundamental deterioration.
  [inferred from strategy type]

PAPER-UNIQUE ITEMS:
  - Sequential 70%/70%/70% quality gates THEN top-20% value THEN momentum
    top-half — the funnel order matters (value computed only on quality
    survivors, not the full universe).
  - PIT membership + PIT-labeled fundamentals + May rebalance (no
    lookahead) — the three choices that separate an honest backtest from
    a biased one.
  - Labeled proxies: OCF for FCF, cash-ROA for EBIT/EV (panel lacks capex,
    EBIT, market cap). Do NOT present as pure Greenblatt replication.
  - Coverage limit: 330 FMP symbols vs ~500 members — candidates are the
    intersection of PIT members and fundamental coverage.

DRAWDOWN ANATOMY:
  - Episode: growth-bubble lags (1999-2000, 2020-21 expected): QVM
    structurally underweights unprofitable growers; expect multi-year
    underperformance vs the index, not absolute drawdown.
    Cause: factor regime, not stock-specific.
    Mechanism: the screen cannot own what it screens out.
    Lesson: QVM is a style bet; judge it on full cycles.
    [inferred — update with observed after validation]
  - Episode: value-trap clusters (2008 financials): quality filter should
    cut the worst, but leveraged cyclicals can pass OCF screens right
    before collapsing.
    [inferred — update with observed after validation]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "qvm")
  - Full library run: data/final_summary_report.csv
  - Strategy-specific: data/qvm_validation.csv (written by __main__)
  - Plots: plots/ (dashboard PNGs)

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
from taa_common.loaders import main_plus_pit_panel
from trading_calendar import month_end

# Explicit data sources: only yahoo/fmp names reach the price loader.
# Screen candidates come from the PIT price panels; the only common-panel
# ticker needed is the BIL cash leg (read from taa_prices.csv in run()).
DATA_SOURCES = {
    "yahoo": ["BIL"],
    "fmp": [],
    "fred": [],
    "parquet": ["sp500_prices.parquet", "sp500_pit_prices.parquet"],
    "csv": ["fundamentals_pit_annual.csv", "taa_prices.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
MAIN_PANEL = os.path.join(DATA, "sp500_prices.parquet")
PIT_PANEL = os.path.join(DATA, "sp500_pit_prices.parquet")
TAA_PRICES = os.path.join(DATA, "taa_prices.csv")
logger = logging.getLogger(__name__)
PIT_FUND = os.path.join(DATA, "fundamentals_pit_annual.csv")

# ============================================================
# QVM MODE REGISTRY
# ============================================================
QVM_MODE_REGISTRY = {
    "qvm_base": {
        "label": "QVM screen (SP500 PIT, annual May, EW)",
        "tickers": {"cash": "BIL"},
        "index": "sp500",
        "quality_pct": 0.70,
        "value_pct": 0.20,
        "mom_lookback": 12,
        "citation": (
            "Community QVM: quality gates (OCF/Debt top 70%, gross margin "
            "top 70%, accruals bottom 70%) -> value top 20% by OCF/Assets "
            "(EBIT/EV proxy) -> momentum top half (12-1). PIT, May rebalance."
        ),
    },
}

MODE_REGISTRY = QVM_MODE_REGISTRY


def load_stock_panel():
    return main_plus_pit_panel(ensure_cache("sp500_prices.parquet"), ensure_cache("sp500_pit_prices.parquet"))


def load_fundamentals():
    """Pivot the annual PIT panel to one row per symbol+fiscalYear."""
    df = pd.read_csv(ensure_cache(os.path.basename(PIT_FUND)))
    if df.empty:
        raise RuntimeError(f"[qvm] {PIT_FUND} is empty; rebuild with data/build_fundamentals_pit_annual.py")
    df["date"] = pd.to_datetime(df["date"])
    # keep one value per (symbol, date, field): first non-null across stmts
    fields = ["grossProfit", "revenue", "operatingCashFlow", "netIncome", "totalDebt", "totalAssets"]
    recs = {}
    for (sym, dt), g in df.groupby(["symbol", "date"]):
        rec = {"symbol": sym, "date": dt, "fyear": int(g["fiscalYear"].iloc[0])}
        for f in fields:
            vals = g[f].dropna()
            rec[f] = float(vals.iloc[0]) if len(vals) else np.nan
        recs[(sym, dt)] = rec
    out = pd.DataFrame(list(recs.values())).sort_values(["symbol", "date"])
    # quality/value metrics
    out["gross_margin"] = out["grossProfit"] / out["revenue"]
    out["ocf_debt"] = out["operatingCashFlow"] / out["totalDebt"]
    out["accruals"] = (out["netIncome"] - out["operatingCashFlow"]) / out["totalAssets"]
    out["cash_roa"] = out["operatingCashFlow"] / out["totalAssets"]
    return out


class QVMScreen(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "QVMScreen":
        key = mode.lower()
        if key not in QVM_MODE_REGISTRY:
            raise ValueError(f"Unknown QVM mode: {mode}")
        cfg = QVM_MODE_REGISTRY[key].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return QVMScreen(
            tickers=tickers,
            mode=key,
            index=kwargs.pop("index", cfg.get("index", "sp500")),
            quality_pct=kwargs.pop("quality_pct", cfg.get("quality_pct", 0.70)),
            value_pct=kwargs.pop("value_pct", cfg.get("value_pct", 0.20)),
            mom_lookback=kwargs.pop("mom_lookback", cfg.get("mom_lookback", 12)),
            **kwargs,
        )

    def __init__(
        self, tickers, mode="qvm_base", index="sp500", quality_pct=0.70, value_pct=0.20, mom_lookback=12, **kwargs
    ):
        super().__init__(min_history_months=15, **kwargs)
        self.tickers = dict(tickers)
        self.mode = mode
        self.index = index
        self.quality_pct = quality_pct
        self.value_pct = value_pct
        self.mom_lookback = mom_lookback
        self.cash = self.tickers["cash"]
        self.investable = []
        self._picks = {}

    def _screen(self, fund, members, fyear):
        """Return ranked picks for fiscal year fyear (used at May fyear+1)."""
        f = fund[(fund["fyear"] == fyear) & (fund["symbol"].isin(members))]
        f = f.dropna(subset=["gross_margin", "ocf_debt", "accruals", "cash_roa"])
        if len(f) < 10:
            return []
        # quality gates: top 70% each (accruals: bottom 70% = low accruals)
        for col, asc in [("ocf_debt", False), ("gross_margin", False), ("accruals", True)]:
            cut = f[col].quantile(1.0 - self.quality_pct if not asc else self.quality_pct)
            f = f[f[col] >= cut] if not asc else f[f[col] <= cut]
            if len(f) < 10:
                return []
        # value: top 20% by cash ROA (EBIT/EV proxy)
        cut = f["cash_roa"].quantile(1.0 - self.value_pct)
        f = f[f["cash_roa"] >= cut]
        return list(f["symbol"].unique())

    def _compute_monthly_weights(self, px_daily, fund):
        months = (
            px_daily[px_daily.notna().any(axis=1)]
            .groupby(px_daily[px_daily.notna().any(axis=1)].index.to_period("M"))
            .tail(1)
            .index
        )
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
        months = px_m.index
        mom = px_m.shift(1) / px_m.shift(self.mom_lookback + 1) - 1.0

        all_tickers = sorted(set(px_daily.columns))
        cols = all_tickers + [self.cash]
        # NaN (not 0.0): ffill carries holdings forward between annual
        # rebalances; 0.0 would block ffill. fillna(0.0) at the end for
        # the pre-first-rebalance period.
        B = pd.DataFrame(np.nan, index=months, columns=cols)
        self.investable = cols

        # annual May rebalances
        rdates = [d for d in months if d.month == 5]
        first_valid_mom = mom.dropna(how="all").index.min()
        for rdate in rdates:
            if rdate < first_valid_mom:
                continue
            fyear = rdate.year - 1  # FY ending prior calendar year (A2)
            try:
                members = set(members_on(self.index, rdate.date().isoformat()))
            except FileNotFoundError as e:
                raise RuntimeError(str(e)) from e
            qv = self._screen(fund, members, fyear)
            if not qv:
                continue
            # momentum leg: top half by 12-1 momentum among QV survivors
            # Full fundamentals pull covers delisted names (e.g. KMG) that
            # have no price column; drop them with a warning, don't KeyError.
            no_px = [t for t in qv if t not in mom.columns]
            if no_px:
                logger.warning("qvm %s: %d QV names without prices dropped: %s", rdate.date(), len(no_px), no_px[:10])
                qv = [t for t in qv if t in mom.columns]
            mrow = mom.loc[rdate][qv].dropna() if rdate in mom.index else pd.Series(dtype=float)
            if len(mrow) < 4:
                continue
            n_keep = max(4, len(mrow) // 2)
            picks = list(mrow.sort_values(ascending=False).index[:n_keep])
            self._picks[rdate] = picks
            # Zero the row first (ffill must not merge old + new holdings)
            B.loc[rdate] = 0.0
            w = 1.0 / len(picks)
            for t in picks:
                if t in cols:
                    B.loc[rdate, t] = w

        first_r = next((d for d in rdates if d in self._picks), None)
        if first_r is None:
            # QF-11: no silent all-zero "pass" when nothing could be picked.
            raise RuntimeError(
                f"[qvm] no rebalance produced holdings ({len(rdates)} "
                "rebalances); check fundamentals_pit_annual.csv and that the "
                "S&P 500 price panel was passed in"
            )
        rvalid = [d for d in months if d >= first_r]
        B = B.loc[rvalid].reindex(months).ffill().fillna(0.0)
        sums = B.sum(axis=1)
        active = sums > 1e-12
        bad = active & ~np.isclose(sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"QVM weights do not sum to 1.0. First bad: {B.index[bad][0]}")
        return B

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0) -> AlgoResult:
        if prices_daily is not None:
            panel = prices_daily.astype(float).sort_index()
        else:
            panel = load_stock_panel()
        fund = load_fundamentals()
        B_m = self._compute_monthly_weights(panel, fund)
        if prices_daily is not None and self.cash in prices_daily.columns:
            bil_d = prices_daily[self.cash].astype(float)
        else:
            bil_d = pd.read_csv(TAA_PRICES, index_col=0, parse_dates=True)[self.cash].astype(float)
        px = panel.copy()
        px[self.cash] = bil_d
        act = B_m[B_m.sum(axis=1) > 1e-12]
        if len(act) == 0:
            raise ValueError("No valid QVM rebalances")
        start = act.index.min()
        px = px.loc[start:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        keep = [c for c in self.investable if c in px.columns]
        X_d, B_m = X_d[keep], B_m[keep]
        B_d = B_m.reindex(px.index).ffill().fillna(0.0)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_daily_direct(None)


def main():
    import warnings

    warnings.filterwarnings("ignore")
    from utils_plotting import compute_stats

    rows = []
    for mode in QVM_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        try:
            algo = QVMScreen.from_registry(mode)
            res = algo.run(None)
            s = compute_stats(res.equity)
            n_picks = np.mean([len(v) for v in algo._picks.values()]) if algo._picks else 0
            print(
                f"  CAGR {s['CAGR']:.2%}  Sharpe {s['Sharpe']:.2f}  "
                f"MaxDD {s['MaxDD']:.2%}  avg names {n_picks:.1f}  "
                f"({s['Start']} -> {s['End']})"
            )
            rows.append(
                {
                    "mode": mode,
                    "CAGR": s["CAGR"],
                    "Sharpe": s["Sharpe"],
                    "MaxDD": s["MaxDD"],
                    "avg_names": n_picks,
                    "start": str(s["Start"]),
                    "end": str(s["End"]),
                }
            )
        except Exception as e:
            print(f"  FAIL: {type(e).__name__}: {e}")
            rows.append({"mode": mode, "CAGR": None, "error": str(e)})
    out_path = os.path.join(DATA, "qvm_validation.csv")
    pd.DataFrame(rows).to_csv(out_path, index=False)
    print(f"\nWrote {out_path}")


if __name__ == "__main__":
    main()
