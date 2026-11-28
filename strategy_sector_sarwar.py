#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper/site: Sarwar, Mateus & Todorovic, "US sector rotation with
    five-factor Fama-French alphas", Journal of Asset Management 19(2),
    116-132 (2018; online 2017).
  - URL: https://openaccess.city.ac.uk/id/eprint/18733/
    (full text recovered 2026-10-10 via paperswithbacktest mirror of
    SSRN 2987819; DOI 10.1057/s41260-017-0067-2)
  - Status: labeled reconstruction
  - What we implemented: monthly FF5 alpha per sector from OLS of sector
    excess returns on the 5 Fama-French factors over trailing 36 months,
    skipping the 2 most recent month-ends (FF data-delay rationale,
    borrowed from AllocateSmartly's documented implementation of the same
    paper). Modes:
      sarwar_longonly   - buy ALL positive-alpha sectors equal-weighted
      sarwar_recession  - same, but T-bills in "recession" months
      sarwar_longshort  - long +alpha / short -alpha, dollar-neutral
    Paper used 10 FF US industry portfolios, 1964-2014; we map to the 11
    SPDR sector ETFs traded directly (XLRE has no 10-industry counterpart;
    included, documented). Monthly rebalance, 2bps on turnover,
    next-trading-day execution.
  - Our deviations:
    * 11 SPDR ETFs instead of 10 FF industry portfolios.
    * Alpha window: the paper SPECIFIES 36m rolling FF5 OLS alpha with NO
      skip ("first 36 months of the sample period to estimate the first
      set of alphas"; signal at t traded in t+1). Our skip-2 is
      AllocateSmartly's documented modification (FF publication-lag
      rationale), NOT the paper's spec. Forensic 2026-10-10: skip-2 vs
      no-skip immaterial on paper window (1.29x vs 1.21x Sharpe ratio) -
      kept skip-2 to match AS.
    * NBER recession series absent from shared fred_cache.csv, so
      "recession" = S&P-proxy daily close < 200-day SMA at month-end
      (a bear-market proxy, NOT true NBER dating). S&P-proxy = equal-
      weight mean of the 9 original sector ETFs (no long SPY daily in
      shared data; no downloads).
    * Cash ("BIL" role) = daily T-bill proxy built from the FF5 RF column
      (BIL ETF starts 2007 only) - see build_cash_daily.
    * L/S sized 100% long / 100% short, dollar-neutral.
  - Validation (2026-10-10, monthly signals, 2bps, next-trading-day):
      sarwar_longonly   2002-02->2026-10  10.41%/0.56 = 1.03x market Sharpe
                        (paper claims 4x S&P 500 Sharpe, 1964-2014 FF10)
      sarwar_recession  2002-02->2026-10   9.42%/0.76 = 1.40x market Sharpe
                        (paper claims ~10x; ours uses 200d-SMA bear proxy,
                        not NBER - NBER version tested at 11.68%/0.92)
      sarwar_longshort  2002-02->2026-10   0.31%/0.03 - worse than long-only,
                        as the paper itself finds.
  - Forensic replication of paper's ETF window (6 SPDRs, exact paper spec:
    36m no-skip, NBER, Dec 2001->Dec 2014): long-only 9.17%/0.68 = 1.21x
    (paper Table 9: 3.31x); recession 11.21%/0.92 = 1.63x (paper: 6.41x).
    Direction replicates (beats market, recession switch helps, L/S
    worse); magnitude doesn't. Subperiods: 2002-2007 bull 0.80x
    (UNDERPERFORMS); edge entirely from GFC loss-avoidance. Post-2014:
    0.95x/1.07x - edge gone.
  - Forensic verdict: WINDOW-MISMATCH. The 4x/10x headlines rest on
    1999-2014 (two historic crashes crushing the S&P benchmark to 2.05%
    mean / 0.025 Sharpe) plus an infeasible ETF start (Jan 1999 claimed;
    36m alphas impossible before Dec 2001). No spec error found.

ALGORITHM INTUITION:
  FF5 alpha is the part of a sector's return the five factors can't
  explain. The bet: unexplained outperformance persists short-term
  (alpha is sticky - 50% of sectors show significant FF5 alpha at some
  point per the paper), so buying positive-alpha sectors harvests it.
  The recession variant bets crashes are undiversifiable at sector
  level, so step aside to T-bills. The long-short variant bets the
  alpha signal is symmetric; the paper found it isn't (worse).

WHEN IT WORKS / WHEN IT DOESN'T:
  Works: trending sector leadership with factor-adjusted persistence
  (e.g. energy 2021-22, tech 2023-24); the recession proxy helps when
  bear markets are long and grinding (2008, 2022). Doesn't work: fast
  V-shaped crashes where the 200d-SMA proxy exits late and re-enters
  late (2020); factor rotations where "alpha" is mismeasured beta
  (2022 duration shock); crowded trades where every sector's alpha
  flips sign together. Forensic 2026-10-10: on the 2002-2007 bull
  market the long-only ran at 0.80x market Sharpe - the historical
  edge is entirely crash-avoidance (GFC: -1.2% vs -9.7% market),
  not winning in rallies.

PAPER-UNIQUE ITEMS:
  - Rolling FF5 alpha (not raw momentum) as the ranking signal; ALL
    positive-alpha sectors held (not top-N); equal weights.
  - Recession variant uses NBER dating -> T-bills (we substitute a
    200d-SMA bear proxy).
  - Paper also replicated with S&P Select Sector SPDR ETFs (per survey).
  - Distinguishing choices vs our spec: paper = 36m NO-skip (ours skip-2,
    AS modification, immaterial); 11 ETFs vs paper's 10 industries
    (6 in the paper's ETF replication); L/S sizing 100/100 is our spec;
    recession dating: paper NBER (ours 200d-SMA bear proxy, documented).

DRAWDOWN ANATOMY:
  [observed 2026-10-10 validation - to be filled by run]
  - Episode: <see validation CSV / plots>
    Cause/mechanism/recovery/lesson recorded after first full run.

WHERE TO FIND RESULTS:
  - Paper map: ~/workspace/sector_build/map_rows_B.csv (search sarwar)
  - Strategy-specific validation: data/sectorsarwar_validation_YYYYMMDD.csv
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
        "XLC",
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
    "csv": [],
}

REPO_DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
PANEL_11 = os.path.join(REPO_DATA, "sector_etf_prices_11.parquet")
FF5_PATH = os.path.join(REPO_DATA, "french_ff5_monthly.parquet")

SECTOR_ETFS_11 = ["XLB", "XLC", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY", "XLRE"]
# 9 original SPDR sectors (all start 1998-12-22) - market proxy members
ORIG9 = ["XLB", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY"]

ALPHA_WINDOW = 36  # trailing months for FF5 alpha OLS (paper: 36m, NO skip)
ALPHA_SKIP = 2  # skip most recent 2 month-ends: AS modification, NOT paper spec
SMA_DAYS = 200  # recession-proxy SMA length (documented proxy)
COST_BPS = 0.0002  # 2bps on turnover


# ============================================================
# DATA LOADERS
# ============================================================
def load_sector_panel():
    if not os.path.exists(PANEL_11):
        # Clean builds have no parquet panel; use the shared price cache.
        from data_loader import load_prices_with_fallback

        px = load_prices_with_fallback(SECTOR_ETFS_11)[SECTOR_ETFS_11]
        return px[px.index.dayofweek < 5].sort_index()
    px = pd.read_parquet(PANEL_11)
    return px[SECTOR_ETFS_11].sort_index()


def _with_sector_panel(prices_daily):
    """Runner panels hold only registry tickers (no sector ETFs).

    Keep the supplied panel when it has the full sector universe;
    otherwise use the sector panel plus the supplied non-sector columns.
    """
    if prices_daily is None:
        return load_sector_panel()
    if set(SECTOR_ETFS_11).issubset(prices_daily.columns):
        return prices_daily
    sec = load_sector_panel()
    extra = prices_daily.drop(columns=[c for c in prices_daily.columns if c in sec.columns])
    return sec.join(extra, how="left")


def load_ff5():
    ff = pd.read_parquet(FF5_PATH)
    ff.index = ff.index.to_period("M").to_timestamp("M")  # month-start -> month-end
    return ff.sort_index()


def build_cash_daily(daily_index: pd.DatetimeIndex, ff5: pd.DataFrame) -> pd.Series:
    """Daily T-bill return series from the FF5 monthly RF column.

    RF for month M is spread evenly across that month's trading days:
    r_d = (1 + RF_M)^(1/n_M) - 1. Missing tail months use last observed RF.
    Returns a daily *return* series (not prices).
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
        r = (1.0 + float(rf_by_p.loc[p])) ** (1.0 / n) - 1.0
        out.loc[mask] = r
    return out.fillna(0.0)


def ff5_alpha_panel(
    ret_m: pd.DataFrame, ff5: pd.DataFrame, window: int = ALPHA_WINDOW, skip: int = ALPHA_SKIP
) -> pd.DataFrame:
    """Month-end FF5 alphas (monthly units).

    At signal month-end t: OLS of sector excess returns on the 5 factors
    over the `window` months ending `skip` months before t, i.e. months
    [t-window-skip+1, t-skip]. Alpha = intercept. NaN unless all `window`
    months are valid for that sector. PIT-safe: uses only data available
    (with publication lag) at month-end t.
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


def recession_flag_monthly(px: pd.DataFrame) -> pd.Series:
    """Bear-market proxy for the NBER recession switch.

    True at month-end t if the S&P-proxy (equal-weight mean of the 9
    original sector ETFs) closed below its 200-day SMA. Documented proxy:
    fred_cache.csv has no USREC series and no long SPY daily exists in
    shared data.
    """
    mkt = px[ORIG9].mean(axis=1)
    sma = mkt.rolling(SMA_DAYS, min_periods=SMA_DAYS).mean()
    flag = mkt < sma
    return month_end(flag.dropna(how="all"), "last").astype(bool)


# ============================================================
# SIGNAL BUILDERS (month-end weights)
# ============================================================
def build_longonly_weights(cols, months, alpha, cash):
    Bm = pd.DataFrame(0.0, index=months, columns=cols)
    for t in months:
        a = alpha.loc[t].dropna()
        pos = a[a > 0].index.intersection(cols)
        if len(pos) == 0:
            Bm.loc[t, cash] = 1.0  # no positive alpha -> T-bills
        else:
            Bm.loc[t, pos] = 1.0 / len(pos)
    return Bm


def build_recession_weights(cols, months, alpha, rec_flag, cash):
    Bm = pd.DataFrame(0.0, index=months, columns=cols)
    for t in months:
        if bool(rec_flag.get(t, False)):
            Bm.loc[t, cash] = 1.0  # "recession" -> T-bills
            continue
        a = alpha.loc[t].dropna()
        pos = a[a > 0].index.intersection(cols)
        if len(pos) == 0:
            Bm.loc[t, cash] = 1.0
        else:
            Bm.loc[t, pos] = 1.0 / len(pos)
    return Bm


def build_longshort_weights(cols, months, alpha, cash):
    Bm = pd.DataFrame(0.0, index=months, columns=cols)
    for t in months:
        a = alpha.loc[t].dropna()
        longs = a[a > 0].index.intersection(cols)
        shorts = a[a < 0].index.intersection(cols)
        if len(longs) == 0 or len(shorts) == 0:
            Bm.loc[t, cash] = 1.0  # degenerate month -> flat/cash
        else:
            Bm.loc[t, longs] = 1.0 / len(longs)
            Bm.loc[t, shorts] = -1.0 / len(shorts)
    return Bm


# Per-algorithm ticker roles - the single place to update tickers.
# "cash" role is filled from the FF5 RF daily proxy (BIL starts 2007 only).
_TICKERS = {"cash": "BIL"}


# ============================================================
# MODE REGISTRY
# ============================================================
MODE_REGISTRY = {
    "sarwar_longonly": {
        "tickers": _TICKERS,
        "label": "FF5-alpha long-only: all positive-alpha sectors equal-weighted",
    },
    "sarwar_recession": {
        "tickers": _TICKERS,
        "label": "FF5-alpha long-only; T-bills when 200d-SMA bear proxy fires",
    },
    "sarwar_longshort": {
        "tickers": _TICKERS,
        "label": "FF5-alpha long/short: long +alpha / short -alpha, 100/100",
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"SectorSarwarAlgo": ["sarwar_longonly", "sarwar_recession", "sarwar_longshort"]}


# ============================================================
# STRATEGY
# ============================================================
class SectorSarwarAlgo(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "SectorSarwarAlgo":
        key = mode.lower()
        if key not in MODE_REGISTRY:
            raise ValueError(f"Unknown sarwar mode: {mode}")
        cfg = MODE_REGISTRY[key].copy()
        return SectorSarwarAlgo(mode=key, config=cfg, **kwargs)

    def __init__(self, mode="sarwar_longonly", config=None, **kwargs):
        super().__init__(min_history_months=ALPHA_WINDOW + ALPHA_SKIP + 1, **kwargs)
        self.config = config if config is not None else {}
        self.mode = mode
        self._px = None
        self._Bm = None

    def _prepare(self, prices_daily=None):
        if self._px is not None:
            return
        px = _with_sector_panel(prices_daily)
        ff5 = load_ff5()
        cash = self.config["tickers"]["cash"]
        cash_ret = build_cash_daily(px.index, ff5)
        px = px.copy()
        px[cash] = (1.0 + cash_ret).cumprod()
        self._px = px

        pxm = month_end(px[SECTOR_ETFS_11], "last")
        ret_m = pxm.pct_change()
        alpha = ff5_alpha_panel(ret_m, ff5)
        # first month with at least one valid alpha
        months = alpha.index[alpha.notna().any(axis=1)]
        cols = SECTOR_ETFS_11 + [cash]
        if self.mode == "sarwar_longonly":
            Bm = build_longonly_weights(cols, months, alpha, cash)
        elif self.mode == "sarwar_recession":
            rec = recession_flag_monthly(px[SECTOR_ETFS_11])
            Bm = build_recession_weights(cols, months, alpha, rec, cash)
        else:
            Bm = build_longshort_weights(cols, months, alpha, cash)
        Bm = Bm.loc[months]
        Bm = Bm[(Bm.abs().sum(axis=1) > 1e-12)]  # no pre-history weights
        self._Bm = Bm
        self._alpha = alpha

    def compute_valid_start_date(self, prices_daily=None) -> pd.Timestamp:
        self._prepare(prices_daily=prices_daily)
        return self._Bm.index[0]

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0) -> AlgoResult:
        self._prepare(prices_daily=prices_daily)
        px = self._px
        Bm = self._Bm
        start = Bm.index[0]
        cols = list(Bm.columns)
        px = px.loc[start:].sort_index()
        Bm = Bm.loc[start:]
        X_d = px[cols].pct_change().add(1.0).fillna(1.0)
        B_d = Bm.reindex(Bm.index.union(px.index)).ffill().reindex(px.index).fillna(0.0)
        B_d = B_d.reindex(columns=cols).fillna(0.0)
        # Convention A: B_d[t] = decision at t; execution via the single
        # B_d.shift(1) (runner convention). (Fixed Oct 13 2026: was
        # pre-shifted, which the runner then shifted a second day.)
        B_exec = B_d.shift(1).fillna(0.0)
        turnover = B_exec.diff().abs().sum(axis=1).fillna(0.0) / 2.0
        port = (B_exec * (X_d - 1)).sum(axis=1) - turnover * COST_BPS
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        res.turnover_ = turnover
        res.port_rets_ = port
        return res

    def run(self, S=None, n_jobs=1, log_progress=True):
        # NOTE: do NOT strip_until_all_tickers_valid - XLC/XLRE start late
        # and per-sector eligibility is handled inside the alpha panel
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

    # Market benchmark: equal-weight 9 original sectors, daily closes
    # (real daily volatility; the FF5-implied series would need
    # monthly->daily spreading which artificially smooths vol).
    bench_eq = px[ORIG9].mean(axis=1)
    bench_eq = bench_eq / bench_eq.iloc[0]

    rows = []
    for mode in MODE_REGISTRY:
        algo = SectorSarwarAlgo.from_registry(mode)
        print(f"\n>>> {mode}: {MODE_REGISTRY[mode]['label']}")
        res = algo.run_daily_direct()
        port = res.port_rets_.dropna()
        eq = (1 + port).cumprod()
        s = compute_stats(eq)
        to = res.turnover_
        to_yr = to.sum() / (len(to) / 252.0)
        # same-window market benchmark (FF5-implied), same stats method
        beq = bench_eq.loc[eq.index]
        beq = beq / beq.iloc[0]
        bs = compute_stats(beq)
        print(f"  window {eq.index[0].date()} -> {eq.index[-1].date()}")
        print(f"  ours    CAGR {s['CAGR']:.2%}  Sharpe {s['Sharpe']:.2f}  MaxDD {s['MaxDD']:.2%}  TO/yr {to_yr:.1f}x")
        print(f"  market  CAGR {bs['CAGR']:.2%}  Sharpe {bs['Sharpe']:.2f}  MaxDD {bs['MaxDD']:.2%}")
        print(f"  Sharpe ratio (ours/market): {s['Sharpe'] / bs['Sharpe'] if bs['Sharpe'] else float('nan'):.2f}x")
        rows.append(
            dict(
                mode=mode,
                start=str(eq.index[0].date()),
                end=str(eq.index[-1].date()),
                CAGR=s["CAGR"],
                Sharpe=s["Sharpe"],
                MaxDD=s["MaxDD"],
                turnover_yr=to_yr,
                mkt_CAGR=bs["CAGR"],
                mkt_Sharpe=bs["Sharpe"],
                mkt_MaxDD=bs["MaxDD"],
            )
        )
        out_png = os.path.join(os.path.dirname(REPO_DATA), "plots", f"strategy_sector_sarwar_{mode}.png")
        os.makedirs(os.path.dirname(out_png), exist_ok=True)
        try:
            plot_standard_dashboard(eq, beq, port_rets=port, weights=res._B, title=f"Sarwar {mode}")
            import matplotlib.pyplot as plt

            plt.savefig(out_png, dpi=110, bbox_inches="tight")
            plt.close()
            print(f"  plot -> {out_png}")
        except Exception as e:
            print(f"  plot skipped: {e}")

    out = os.path.join(REPO_DATA, f"sectorsarwar_validation_{pd.Timestamp.now():%Y%m%d}.csv")
    pd.DataFrame(rows).to_csv(out, index=False)
    print(f"\nWrote {out}")


if __name__ == "__main__":
    main()
