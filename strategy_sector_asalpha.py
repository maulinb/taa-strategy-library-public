#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper/site: AllocateSmartly, "Sector Rotation with Fama-French
    Alphas" (~2018; test of Sarwar, Mateus & Todorovic 2017, paper name
    withheld by AS).
  - URL: https://allocatesmartly.com/sector-rotation-fama-french-alphas/
    (read live 2026-10-10; rule text verified)
  - Status: verified (rule); verdict negative (documented below)
  - What we implemented: EXACT AS rule - the 10 S&P Sector SPDR ETFs;
    at month-end close compute each sector's FF5 alpha on the trailing
    36 month-ends, SKIPPING the 2 most recent (FF data-delay realism);
    buy ALL positive-alpha sectors equal-weighted; hold one month;
    monthly rebalance; 2bps on turnover; next-trading-day execution.
  - Our deviations:
    * "10 SPDR ETFs" - AS page does not name them. We use the 10 =
      11 minus XLC (XLC launched Jun 2018, cannot have 36m history for
      most of the test; XLRE kept). Documented assumption.
    * AS tested from 1993 (impossible for ETFs; presumably FF industry
      portfolios pre-1999) - we start at ETF inception (1998-12-22).
    * Edge case unspecified by AS: months with ZERO positive-alpha
      sectors -> hold T-bills (BIL role) rather than an empty portfolio.
    * Cash ("BIL" role) = daily T-bill proxy built from the FF5 RF column
      (BIL ETF starts 2007 only) - see build_cash_daily.
  - Validation (2026-10-10 and 2026-10-11, monthly signals, 2bps, next-trading-day):
      asalpha  2002-02-28->2026-10-09  10.74% CAGR / 0.58 Sharpe / -49.84% MaxDD
      vs EW-10 benchmark 9.92% / 0.55 / -52.53% (+0.82pp CAGR, +0.03 Sharpe).
      Active-return t-stat 0.87 (297 months) - edge indistinguishable from noise.
      Matches claimed "marginally perhaps" / "do not appear to have
      significant predictive ability" - DOCUMENTED NEGATIVE, faithfully replicated.

ALGORITHM INTUITION:
  Identical bet to Sarwar long-only (same paper, ETF implementation):
  factor-adjusted alpha persists, so holding every positive-alpha
  sector equal-weighted harvests it. AllocateSmartly's verdict after
  testing: the persistence is too weak to trade - "marginally perhaps"
  better than the benchmark, not enough to justify the strategy. This
  file exists to keep the negative result next to the keepers.

WHEN IT WORKS / WHEN IT DOESN'T:
  Per AS: barely better than benchmark overall; they explicitly note a
  simple trend-following overlay would fix the drawdowns but "that would
  really be a test of trend-following, not this factor model approach."
  Works: sustained sector leadership regimes. Doesn't work: factor
  rotations, fast crashes (no defensive rule - fully invested unless
  zero positive alphas).

PAPER-UNIQUE ITEMS:
  - Trailing 36 month-ends, SKIP 2 most recent (their documented
    FF-publication-lag fix; "improved results and is more applicable to
    the real-world").
  - ALL positive-alpha sectors (not top-N), equal-weighted, held exactly
    one month.
  - Distinguishing choices vs our spec: 10-ETF membership (we exclude
    XLC); zero-positive-alpha fallback to T-bills is our spec.

DRAWDOWN ANATOMY:
  [observed 2026-10-11 validation run]
  - Episode 1: GFC, peak 2008-05-19 -> trough 2009-03-09 (-49.8%) ->
    recovered 2011-02-16 (~33 months peak-to-recovery). Cause: 2008
    financial crisis. Mechanism: strategy holds all positive-alpha sectors
    with no defensive rule (cash fallback never triggered in the full
    2002-2026 sample - there was never a month with zero positive-alpha
    sectors); 36m trailing alphas adapt slowly, so the portfolio rode
    sector beta into the crash. Lesson: AS's own conclusion - a
    trend-following overlay would fix the drawdowns but "that would really
    be a test of trend-following, not this factor model approach."
  - Episodes 2-3: not separately tabulated; see validation CSV / plots -
    the -49.84% MaxDD dominates (COVID drawdown shallower, faster recovery).

WHERE TO FIND RESULTS:
  - Paper map: ~/workspace/sector_build/map_rows_B.csv (search asalpha)
  - Strategy-specific validation: data/sectorasalpha_validation_YYYYMMDD.csv
    (written by main())
  - Inputs: data/sector_etf_prices_11.parquet (11 XL* daily closes),
    data/french_ff5_monthly.parquet (FF5 factors + RF)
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

import os

import numpy as np
import pandas as pd

from algo import Algo
from result import AlgoResult
from trading_calendar import month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": [
        "BIL",
        "XLB",
        "XLE",
        "XLF",
        "XLI",
        "XLK",
        "XLP",
        "XLRE",
        "XLU",
        "XLV",
        "XLY",
    ],
    "fmp": [],
    "fred": [],
    "parquet": ["french_ff5_monthly.parquet", "sector_etf_prices_11.parquet"],
    "csv": [".csv"],
}

REPO_DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
PANEL_11 = os.path.join(REPO_DATA, "sector_etf_prices_11.parquet")
FF5_PATH = os.path.join(REPO_DATA, "french_ff5_monthly.parquet")

# 10 SPDR ETFs per AS rule (11 minus XLC - see SOURCE deviations).
SECTOR_ETFS_10 = ["XLB", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY", "XLRE"]

ALPHA_WINDOW = 36  # trailing month-ends for FF5 alpha OLS (AS-specified)
ALPHA_SKIP = 2  # skip most recent 2 month-ends (AS-specified)
COST_BPS = 0.0002  # 2bps on turnover


# ============================================================
# DATA LOADERS
# ============================================================
def load_sector_panel():
    if not os.path.exists(PANEL_11):
        # Clean builds have no parquet panel; use the shared price cache.
        from data_loader import load_prices_with_fallback

        px = load_prices_with_fallback(SECTOR_ETFS_10)[SECTOR_ETFS_10]
        return px[px.index.dayofweek < 5].sort_index()
    px = pd.read_parquet(PANEL_11)
    return px[SECTOR_ETFS_10].sort_index()


def _with_sector_panel(prices_daily):
    """Runner panels hold only registry tickers (no sector ETFs).

    Keep the supplied panel when it has the full sector universe;
    otherwise use the sector panel plus the supplied non-sector columns.
    """
    if prices_daily is None:
        return load_sector_panel()
    if set(SECTOR_ETFS_10).issubset(prices_daily.columns):
        return prices_daily
    sec = load_sector_panel()
    extra = prices_daily.drop(columns=[c for c in prices_daily.columns if c in sec.columns])
    return sec.join(extra, how="left")


def load_ff5():
    ff = pd.read_parquet(FF5_PATH)
    ff.index = ff.index.to_period("M").to_timestamp("M")
    return ff.sort_index()


def build_cash_daily(daily_index: pd.DatetimeIndex, ff5: pd.DataFrame) -> pd.Series:
    """Daily T-bill return series from the FF5 monthly RF column.

    RF for month M spread evenly: r_d = (1+RF_M)^(1/n_M) - 1.
    Missing tail months use last observed RF.
    """
    rf = ff5["RF"] / 100.0
    end_me = daily_index.max().to_period("M").to_timestamp("M")
    full = pd.date_range(rf.index.min(), end_me, freq="ME")
    rf = rf.reindex(full).ffill()
    rf_by_p = rf.copy()
    rf_by_p.index = rf_by_p.index.to_period("M")
    periods = daily_index.to_period("M")
    out = pd.Series(np.nan, index=daily_index, dtype=float)
    for p in periods.unique():
        mask = periods == p
        n = int(mask.sum())
        out.loc[mask] = (1.0 + float(rf_by_p.loc[p])) ** (1.0 / n) - 1.0
    return out.fillna(0.0)


def ff5_alpha_panel(
    ret_m: pd.DataFrame, ff5: pd.DataFrame, window: int = ALPHA_WINDOW, skip: int = ALPHA_SKIP
) -> pd.DataFrame:
    """Month-end FF5 alphas (monthly units), AS rule.

    At signal month-end t: OLS of sector excess returns on the 5 factors
    over the `window` months ending `skip` months before t. NaN unless
    all `window` months are valid for that sector.
    """
    common = ret_m.index.intersection(ff5.index)
    ret = ret_m.loc[common]
    rf = ff5.loc[common, "RF"] / 100.0
    fac = ff5.loc[common, ["Mkt-RF", "SMB", "HML", "RMW", "CMA"]] / 100.0
    exc = ret.sub(rf, axis=0)
    alphas = pd.DataFrame(np.nan, index=common, columns=list(ret.columns))
    n = len(common)
    for i in range(window + skip - 1, n):
        sl = slice(i - window - skip + 1, i - skip + 1)
        X = fac.iloc[sl]
        if X.isna().any().any():
            continue
        y = exc.iloc[sl]
        valid = (~y.isna().any(axis=0)).values
        if not valid.any():
            continue
        Xv = np.column_stack([np.ones(len(X)), X.values])
        coef, *_ = np.linalg.lstsq(Xv, y.values[:, valid], rcond=None)
        alphas.iloc[i, valid] = coef[0]
    return alphas


# ============================================================
# SIGNAL BUILDER (month-end weights)
# ============================================================
def build_weights(cols, months, alpha, cash):
    """Buy ALL positive-alpha sectors equal-weighted; T-bills if none."""
    Bm = pd.DataFrame(0.0, index=months, columns=cols)
    for t in months:
        a = alpha.loc[t].dropna()
        pos = a[a > 0].index.intersection(cols)
        if len(pos) == 0:
            Bm.loc[t, cash] = 1.0
        else:
            Bm.loc[t, pos] = 1.0 / len(pos)
    return Bm


# Per-algorithm ticker roles - the single place to update tickers.
# "cash" role filled from the FF5 RF daily proxy (BIL starts 2007 only).
_TICKERS = {"cash": "BIL"}


# ============================================================
# MODE REGISTRY
# ============================================================
MODE_REGISTRY = {
    "asalpha": {
        "tickers": _TICKERS,
        "label": "AS FF-alpha: trailing-36m (skip 2) FF5 alpha; all positive-alpha sectors EW",
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"SectorAsAlphaAlgo": ["asalpha"]}


# ============================================================
# STRATEGY
# ============================================================
class SectorAsAlphaAlgo(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "SectorAsAlphaAlgo":
        key = mode.lower()
        if key not in MODE_REGISTRY:
            raise ValueError(f"Unknown asalpha mode: {mode}")
        cfg = MODE_REGISTRY[key].copy()
        return SectorAsAlphaAlgo(mode=key, config=cfg, **kwargs)

    def __init__(self, mode="asalpha", config=None, **kwargs):
        super().__init__(min_history_months=ALPHA_WINDOW + ALPHA_SKIP + 1, **kwargs)
        self.config = config if config is not None else {}
        self.mode = mode
        self._px = None
        self._Bm = None

    def _prepare(self, prices_daily=None):
        if prices_daily is None and self._px is not None:
            return self._px, self._Bm
        px = _with_sector_panel(prices_daily).copy()
        ff5 = load_ff5()
        cash = self.config["tickers"]["cash"]
        cash_ret = build_cash_daily(px.index, ff5)
        px = px.copy()
        px[cash] = (1.0 + cash_ret).cumprod()

        pxm = month_end(px[SECTOR_ETFS_10], "last")
        ret_m = pxm.pct_change()
        alpha = ff5_alpha_panel(ret_m, ff5)
        months = alpha.index[alpha.notna().any(axis=1)]
        cols = SECTOR_ETFS_10 + [cash]
        Bm = build_weights(cols, months, alpha, cash)
        Bm = Bm[(Bm.abs().sum(axis=1) > 1e-12)]  # no pre-history weights
        if prices_daily is None:
            self._px = px
            self._Bm = Bm
        return px, Bm

    def compute_valid_start_date(self, prices_daily=None) -> pd.Timestamp:
        _, Bm = self._prepare(prices_daily)
        return Bm.index[0]

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0) -> AlgoResult:
        px, Bm = self._prepare(prices_daily)
        start = Bm.index[0]
        cols = list(Bm.columns)
        px = px.loc[start:].sort_index()
        Bm = Bm.loc[start:]
        X_d = px[cols].pct_change().add(1.0).fillna(1.0)
        # Convention A (2026-10-15 #144 fix): B[t] = weights DECIDED at
        # close t. The runner's B.shift(1) applies the one trading-day
        # execution lag. (The inner .shift(1) used to bake the lag into
        # the returned B, so the runner double-lagged by two days.)
        B_d = Bm.reindex(Bm.index.union(px.index)).ffill().reindex(px.index).fillna(0.0)
        B_d = B_d.reindex(columns=cols).fillna(0.0)
        # execution-lagged weights for this file's own equity computation
        exec_w = B_d.shift(1).fillna(0.0)
        turnover = exec_w.diff().abs().sum(axis=1).fillna(0.0) / 2.0
        port = (exec_w * (X_d - 1)).sum(axis=1) - turnover * COST_BPS
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        res.turnover_ = turnover
        res.port_rets_ = port
        return res

    def run(self, S=None, n_jobs=1, log_progress=True):
        # NOTE: do NOT strip_until_all_tickers_valid - XLRE starts 2015 and
        # per-sector eligibility is handled inside the alpha panel
        # (NaN alpha -> not selectable; no pre-history weights).
        return self.run_daily_direct(S)


# ============================================================
# MAIN - validation
# ============================================================
def main():
    from utils_plotting import compute_stats, plot_standard_dashboard

    px = load_sector_panel()
    load_ff5()
    print(f"Sector panel: {px.shape} {px.index[0].date()} -> {px.index[-1].date()}")

    # Benchmark: equal-weight 10 sectors, monthly rebalance, eligible-only
    cols = list(px.columns)
    pxm = month_end(px[px.notna().any(axis=1)], "last")
    Bm = pd.DataFrame(0.0, index=pxm.index, columns=cols)
    for dt in pxm.index:
        ok = [t for t in cols if pd.notna(pxm.loc[dt, t])]
        if ok:
            Bm.loc[dt, ok] = 1.0 / len(ok)
    Bm = Bm[(Bm.abs().sum(axis=1) > 1e-12)]
    B = (Bm.reindex(Bm.index.union(px.index)).ffill().reindex(px.index).fillna(0.0)).reindex(columns=cols).fillna(0.0)
    B_d = B.shift(1).fillna(0.0)
    X_d = px.pct_change().add(1.0).fillna(1.0)
    to_b = B_d.diff().abs().sum(axis=1).fillna(0.0) / 2.0
    bench_port = (B_d * (X_d - 1)).sum(axis=1) - to_b * COST_BPS
    bench_eq = (1 + bench_port.dropna()).cumprod()

    rows = []
    for mode in MODE_REGISTRY:
        algo = SectorAsAlphaAlgo.from_registry(mode)
        print(f"\n>>> {mode}: {MODE_REGISTRY[mode]['label']}")
        res = algo.run_daily_direct()
        port = res.port_rets_.dropna()
        eq = (1 + port).cumprod()
        s = compute_stats(eq)
        to = res.turnover_
        to_yr = to.sum() / (len(to) / 252.0)
        beq = bench_eq.loc[eq.index]
        beq = beq / beq.iloc[0]
        bs = compute_stats(beq)
        print(f"  window {eq.index[0].date()} -> {eq.index[-1].date()}")
        print(f"  ours    CAGR {s['CAGR']:.2%}  Sharpe {s['Sharpe']:.2f}  MaxDD {s['MaxDD']:.2%}  TO/yr {to_yr:.1f}x")
        print(f"  EW-10   CAGR {bs['CAGR']:.2%}  Sharpe {bs['Sharpe']:.2f}  MaxDD {bs['MaxDD']:.2%}")
        rows.append(
            dict(
                mode=mode,
                start=str(eq.index[0].date()),
                end=str(eq.index[-1].date()),
                CAGR=s["CAGR"],
                Sharpe=s["Sharpe"],
                MaxDD=s["MaxDD"],
                turnover_yr=to_yr,
                bench_CAGR=bs["CAGR"],
                bench_Sharpe=bs["Sharpe"],
                bench_MaxDD=bs["MaxDD"],
            )
        )
        out_png = os.path.join(os.path.dirname(REPO_DATA), "plots", f"strategy_sector_asalpha_{mode}.png")
        os.makedirs(os.path.dirname(out_png), exist_ok=True)
        try:
            plot_standard_dashboard(eq, beq, port_rets=port, weights=res._B, title=f"AS FF-alpha {mode}")
            import matplotlib.pyplot as plt

            plt.savefig(out_png, dpi=110, bbox_inches="tight")
            plt.close()
            print(f"  plot -> {out_png}")
        except Exception as e:
            print(f"  plot skipped: {e}")

    out = os.path.join(REPO_DATA, f"sectorasalpha_validation_{pd.Timestamp.now():%Y%m%d}.csv")
    pd.DataFrame(rows).to_csv(out, index=False)
    print(f"\nWrote {out}")


if __name__ == "__main__":
    main()
