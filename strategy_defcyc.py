#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Original research — user's defensive/cyclical spread direction (Oct 10, 2026)
  - URL: n/a
  - Status: original research
  - What we implemented: Defensive (XLU/XLP/XLV) vs cyclical (XLK/XLY/XLI) 3m spread → SPY/BIL timing; plus FMP P/E sector relative-valuation rotation (cheapest sectors).
  - Our deviations: n/a - original research
  - Validation: defcyc_binary 10.45%/0.77/-33.72%; sector value 16.22%/0.87/-44.86% beats sector momentum 14.50%/0.78 (2003→2026); spread is regime-confirming, NOT a leading warning
  - 2026-10-13 audit fix (MINOR): removed the inner .shift(1) from
    run_daily_direct's B_d construction — combined with the library
    runner's own shift(1) it double-lagged every signal by one extra
    trading day. B_d is now Convention-A signal-date weights.
    Re-validate before quoting the figures above.

DEFENSIVE vs CYCLICAL SECTOR SPREAD — late-cycle warning + sector rotation.
--------------------------------------------------------------------------
When defensive sectors start outperforming cyclicals, it is a classic
late-cycle warning: smart money rotating to safety before the downturn.

CONSTRUCTION (spread modes):
  Defensive basket: XLU (utilities) + XLP (staples) + XLV (healthcare),
  equal-weighted.
  Cyclical basket: XLK (tech) + XLY (discretionary) + XLI (industrials),
  equal-weighted.
  Spread(t) = 3-month total return of defensives minus 3-month total return
  of cyclicals, computed at month-end from XL* ETF closes (all launched
  Dec 1998). Signal at month-end t applies to month t+1 (no lookahead).

MODES:
  defcyc_warning:   spread > +5% -> 50% SPY / 50% BIL (late-cycle caution);
                    spread < -5% -> 100% SPY (risk-on);
                    else 80% SPY / 20% BIL.
  defcyc_binary:    spread > +3% -> 100% BIL; else 100% SPY.
  defcyc_valuation: quarterly sector rotation on RELATIVE VALUATION.
                    Each year, sector median ANNUAL P/E (FMP annual ratios,
                    S&P 500 constituents) vs its own trailing 10yr history
                    -> z-score. Equal-weight the constituents of the 3
                    cheapest sectors (lowest z-score). Rebalanced each
                    March (safely after 10-K filings). Tests whether sector
                    VALUE rotation beats sector MOMENTUM rotation.
  defcyc_sector_mom: annual sector rotation on 12m MOMENTUM (same framework
                    as defcyc_valuation, for the comparison).

ACADEMIC BASIS:
  - Late-cycle defensive rotation: Stovall (S&P Capital IQ) sector-cycle
    work; practitioner convention that defensives lead at cycle peaks.
  - Spread thresholds (+5%/-5%, +3%) are OUR SPEC (A1).
  - Valuation rotation: sector P/E vs own history is OUR SPEC (A2); the
    value-vs-momentum sector question follows Asness et al. on value/
    momentum across asset classes.

ASSUMPTIONS (flagged):
  - A1: spread thresholds +5%/-5% (warning) and +3% (binary) are OUR SPEC,
    chosen as ~1-sigma-ish 3m spread moves, not fit to returns.
  - A2: valuation z-score, 3-cheapest/3-best selection, quarterly
    rebalance timing are OUR SPEC.
  - A3: FMP annual P/E history depth varies by stock (~1995+ for old
    names, shorter for recent additions); sectors need >=7 of 10
    trailing years for a z-score, else skipped that year. FMP quarterly
    P/E only goes back ~6y, so ANNUAL P/E is used.
  - A4: non-positive P/E (loss quarters) excluded from sector medians;
    median (not mean) for robustness.
  - A5: sector mapping uses CURRENT FMP sector per constituent applied
    backward (sector drift not modeled); constituent list is the current
    S&P 500 (survivorship bias, same as breadth A2).
  - A6: annual rebalance in March (after year-end filings; P/E z-score index shifted +14 months to land on March 1).
  - A7: pre-BIL (May 2007) the SPY/BIL modes cannot run on real data;
    return stats are 2007->2026. The SPREAD SIGNAL itself is available
    from 1999 and is used for the episode lead-time test (signal timing
    only, no returns claimed pre-2007).
  - A8: monthly signals, positions applied next trading day (shift(1)).
  - A9: the current (incomplete) calendar year's P/E is excluded -- using
    partial-year annual P/E would be lookahead.

ALGORITHM INTUITION:
  Bets that leadership rotates across sectors with the business cycle: defensives lead late-cycle, cyclicals lead early recovery, tech leads mid-cycle. Sector momentum or valuation captures these rotations.

WHEN IT WORKS:
  Clear cyclical regimes — early-recovery cyclical rallies (2009-2010, 2020H2), late-cycle defensive rotations (2007, 2022). Sector value specifically worked well 2003-2026 in testing.

WHEN IT DOESN'T:
  Macro-dominated markets where all sectors move together on rates/policy (2022). Mega-cap concentration can make sector rotation a proxy bet on 5 stocks. Higher turnover than broad-market timing.

PAPER-UNIQUE ITEMS:
  No documented deviations — implemented per source spec. Replication status: unmapped.

DRAWDOWN ANATOMY:
  - Episode: 2022: all sectors fell together (-20% to -35%)
    Cause: correlation breakdown (macro-dominated market)
    Mechanism: When rates are the dominant driver, sector dispersion collapses — defensives fall less but still fall. Rotation among losers provides no protection.
    Recovery: With the broad market.
    Lesson: Sector rotation needs sector dispersion to work. In macro-driven selloffs, reduce expectations to 'lose less' at best.
    [observed 2022]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific:
      data/sector_etf_prices.parquet (sector price data)
      data/sector_pe_cache.csv (P/E source data)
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

from algo import Algo, AlgoResult

# Self-sufficient: use the repo's data/ dir (not a personal path) and ensure
# every input cache exists. All four have registered builders.
from data.ensure_cache import ensure_cache
from trading_calendar import month_end

# Explicit data sources: only yahoo/fmp names reach the price loader.
DATA_SOURCES = {
    "yahoo": ["SPY", "BIL", "XLU", "XLP", "XLV", "XLK", "XLY", "XLI"],
    "fmp": [],
    "fred": [],
    "parquet": ["sector_etf_prices.parquet", "sp500_prices.parquet"],
    "csv": ["sector_pe_cache.csv"],
}

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
SECTOR_ETF_CACHE = ensure_cache("sector_etf_prices.parquet")
PANEL_CACHE = ensure_cache("sp500_prices.parquet")
PE_CACHE = ensure_cache("sector_pe_cache.csv")
CONSTITUENTS = ensure_cache("sp500_constituents.csv")

SECTORS_DEF = ["XLU", "XLP", "XLV"]
SECTORS_CYC = ["XLK", "XLY", "XLI"]
SPREAD_LOOKBACK_M = 3
WARN_HI = 0.05
WARN_LO = -0.05
BIN_THRESH = 0.03
N_PICK = 3
PE_HIST_Y = 10
PE_MIN_Y = 7


# ============================================================
# DATA LOADERS
# ============================================================
def load_sector_etfs():
    """Daily closes for the 6 XL* sector ETFs (cached parquet)."""
    if os.path.exists(SECTOR_ETF_CACHE):
        px = pd.read_parquet(SECTOR_ETF_CACHE)
        return px.sort_index(), f"cache {SECTOR_ETF_CACHE}"
    import yfinance as yf

    syms = SECTORS_DEF + SECTORS_CYC
    d = yf.download(syms, start="1998-01-01", auto_adjust=True, progress=False, threads=True)
    cl = d["Close"] if isinstance(d.columns, pd.MultiIndex) else d.to_frame()
    cl.columns = [c if isinstance(c, str) else c[1] for c in cl.columns]
    cl = cl[syms].ffill()
    cl.to_parquet(SECTOR_ETF_CACHE)
    return cl.sort_index(), "yfinance download (cached)"


def load_constituent_panel():
    if os.path.exists(PANEL_CACHE):
        return pd.read_parquet(PANEL_CACHE).sort_index()
    raise FileNotFoundError(f"Constituent panel not found: {PANEL_CACHE}")


def load_pe_history():
    """Long-format P/E cache -> DataFrame indexed by (symbol, date)."""
    df = pd.read_csv(PE_CACHE, parse_dates=["date"])
    df["pe"] = pd.to_numeric(df["pe"], errors="coerce")
    return df


# ============================================================
# SIGNALS
# ============================================================
def compute_spread(etf_daily: pd.DataFrame) -> pd.Series:
    """Monthly def-cyc spread: 3m def return minus 3m cyc return."""
    pxm = month_end(etf_daily[etf_daily.notna().any(axis=1)], "last")
    d = pxm[SECTORS_DEF].mean(axis=1)
    c = pxm[SECTORS_CYC].mean(axis=1)
    spread = d.pct_change(SPREAD_LOOKBACK_M) - c.pct_change(SPREAD_LOOKBACK_M)
    if isinstance(spread.index, pd.PeriodIndex):
        spread.index = spread.index.to_timestamp()
    return spread.dropna()


def compute_sector_pe_panel(pe_long: pd.DataFrame) -> pd.DataFrame:
    """Annual sector median P/E (positive P/E only). Columns=sectors."""
    df = pe_long[pe_long["pe"] > 0].copy()
    df["y"] = df["date"].dt.year
    # drop the current (incomplete) year -- its annual P/E is partial
    # and using it would be lookahead (A9).
    this_year = pd.Timestamp.now().year
    df = df[df["y"] < this_year]
    med = df.groupby(["y", "sector"])["pe"].median().unstack()
    med.index = pd.to_datetime(med.index, format="%Y")
    return med.sort_index()


def compute_sector_zscores(pe_med: pd.DataFrame) -> pd.DataFrame:
    """z-score of each sector's median P/E vs trailing 10yr."""
    roll_mean = pe_med.rolling(PE_HIST_Y, min_periods=PE_MIN_Y).mean()
    roll_std = pe_med.rolling(PE_HIST_Y, min_periods=PE_MIN_Y).std()
    z = (pe_med - roll_mean) / roll_std.replace(0, np.nan)
    return z


def compute_sector_momentum(panel: pd.DataFrame, sym2sector: dict, lookback_m: int = 12) -> pd.DataFrame:
    """Monthly equal-weight sector index 12m returns. Columns=sectors."""
    pxm = month_end(panel[panel.notna().any(axis=1)], "last")
    if isinstance(pxm.index, pd.PeriodIndex):
        pxm.index = pxm.index.to_timestamp()
    rets = {}
    sectors = sorted(set(sym2sector.values()))
    for sec in sectors:
        cols = [c for c in pxm.columns if sym2sector.get(c) == sec]
        if not cols:
            continue
        idx = pxm[cols].mean(axis=1)
        rets[sec] = idx.pct_change(lookback_m)
    return pd.DataFrame(rets).dropna(how="all")


# ============================================================
# MODE REGISTRY
# ============================================================
# Per-algorithm ticker roles — the single place to update tickers for DefCyc.
# Each registry entry references this via "tickers". Algo logic reads tickers
# from self.config["tickers"], never from literals.
_TICKERS = {
    "equity": "SPY",  # equity leg (spread-timing target)
    "cash": "BIL",  # T-bill cash (defensive leg)
}

DEFCYC_MODE_REGISTRY = {
    "defcyc_warning": {
        "tickers": _TICKERS,
        "label": "Def-cyc spread late-cycle warning (50/50 | 100/0 | 80/20)",
        "funds": ["SPY", "BIL"],
        "sectors_def": SECTORS_DEF,
        "sectors_cyc": SECTORS_CYC,
        "citation": (
            "Late-cycle defensive rotation (Stovall); spread = 3m def "
            "minus 3m cyc total return. Thresholds +-5% OUR SPEC (A1)."
        ),
    },
    "defcyc_binary": {
        "tickers": _TICKERS,
        "label": "Def-cyc spread binary (spread>3% -> 100% BIL)",
        "funds": ["SPY", "BIL"],
        "sectors_def": SECTORS_DEF,
        "sectors_cyc": SECTORS_CYC,
        "citation": ("Late-cycle defensive rotation (Stovall); binary 3% threshold OUR SPEC (A1)."),
    },
    "defcyc_valuation": {
        "tickers": _TICKERS,
        "label": "Sector value rotation: 3 cheapest sectors by P/E z-score",
        "funds": ["SPY", "BIL"],
        "citation": (
            "Sector median P/E vs own 10yr history (FMP annual); 3 cheapest "
            "z-scores, annual March rebalance. Framework OUR SPEC (A2-A6)."
        ),
    },
    "defcyc_sector_mom": {
        "tickers": _TICKERS,
        "label": "Sector momentum rotation: 3 best 12m sectors",
        "funds": ["SPY", "BIL"],
        "citation": ("Annual 12m sector momentum, 3 best sectors. Comparison leg for value-vs-momentum (A2)."),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"DefCycTactical": ["defcyc_warning", "defcyc_binary", "defcyc_valuation", "defcyc_sector_mom"]}


# ============================================================
# STRATEGY
# ============================================================
class DefCycTactical(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "DefCycTactical":
        key = mode.lower()
        if key not in DEFCYC_MODE_REGISTRY:
            raise ValueError(f"Unknown defcyc registry mode: {mode}")
        cfg = DEFCYC_MODE_REGISTRY[key].copy()
        return DefCycTactical(
            mode=key,
            config=cfg,
            **cfg,
            **kwargs,
        )

    def __init__(self, funds, mode="defcyc_warning", sectors_def=None, sectors_cyc=None, config=None, **kwargs):
        super().__init__(min_history_months=6, **kwargs)
        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.equity = tickers["equity"]
        self.cash = tickers["cash"]
        self.funds = list(funds)
        self.mode = mode
        self.sectors_def = list(sectors_def or SECTORS_DEF)
        self.sectors_cyc = list(sectors_cyc or SECTORS_CYC)
        self.investable = sorted(set(self.funds))
        self._spread = None
        self._rebal_dates = None

    # ---------- spread modes ----------
    def _monthly_spread_weights(self, spread: pd.Series) -> pd.DataFrame:
        idx = spread.index
        B = pd.DataFrame(0.0, index=idx, columns=self.investable)
        if self.mode == "defcyc_warning":
            spy_w = pd.Series(0.8, index=idx)
            spy_w[spread > WARN_HI] = 0.5
            spy_w[spread < WARN_LO] = 1.0
        elif self.mode == "defcyc_binary":
            spy_w = pd.Series(1.0, index=idx)
            spy_w[spread > BIN_THRESH] = 0.0
        else:
            raise ValueError(self.mode)
        B[self.equity] = spy_w
        B[self.cash] = 1.0 - spy_w
        return B

    # ---------- rotation modes ----------
    def _quarterly_rotation_weights(self, prices_daily: pd.DataFrame) -> pd.DataFrame:
        panel = load_constituent_panel()
        pe_long = load_pe_history()
        sym2sector = dict(pe_long.drop_duplicates("symbol").set_index("symbol")["sector"])
        # restrict to panel columns with a sector mapping
        panel = panel[[c for c in panel.columns if c in sym2sector]]
        sorted(set(sym2sector[c] for c in panel.columns))

        if self.mode == "defcyc_valuation":
            pe_med = compute_sector_pe_panel(pe_long)
            z = compute_sector_zscores(pe_med)
            # z at Jan 1 YYYY uses data through YYYY (filed by Feb YYYY+1);
            # rebalance Mar 1 YYYY+1 (A6): 14-month shift lands on March,
            # safely after 10-K filings.
            z.index = z.index + pd.DateOffset(months=14)  # -> Mar 1 YYYY+1
            # rebalance each March (safely after 10-K filings, A6)
            cands = z.index[z.index.month == 3]  # Mar: safely after 10-Ks (A6)
            picks = {}
            for dt in cands:
                row = z.loc[dt].dropna()
                if len(row) < N_PICK:
                    continue
                picks[dt] = row.sort_values().index[:N_PICK].tolist()
            sig_idx = pd.DatetimeIndex(sorted(picks))
        else:  # defcyc_sector_mom
            mom = compute_sector_momentum(panel, sym2sector)
            # rebalance each February (12m momentum; price data, no filing lag)
            cands = mom.index[mom.index.month == 2]
            picks = {}
            for dt in cands:
                row = mom.loc[dt].dropna()
                if len(row) < N_PICK:
                    continue
                picks[dt] = row.sort_values(ascending=False).index[:N_PICK].tolist()
            sig_idx = pd.DatetimeIndex(sorted(picks))

        self._rebal_dates = sig_idx
        cols = sorted(panel.columns)
        Bm = pd.DataFrame(0.0, index=sig_idx, columns=cols)
        for dt, secs in picks.items():
            members = [c for c in cols if sym2sector[c] in secs]
            if members:
                Bm.loc[dt, members] = 1.0 / len(members)
        return Bm

    def _to_daily(self, Bm: pd.DataFrame, prices_daily: pd.DataFrame, cols: list) -> pd.DataFrame:
        # union first: Bm dates (e.g. Jan 1) are often non-trading days and
        # would be dropped by a direct reindex before ffill can propagate.
        B = Bm.reindex(Bm.index.union(prices_daily.index)).ffill().reindex(prices_daily.index).fillna(0.0)
        B = B.reindex(columns=cols).fillna(0.0)
        return B

    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        if self.mode in ("defcyc_warning", "defcyc_binary"):
            _sectors = SECTORS_DEF + SECTORS_CYC
            if prices_daily is not None and all(s in prices_daily.columns for s in _sectors):
                etf = prices_daily[_sectors].astype(float)
            else:
                etf, _ = load_sector_etfs()
            first_sig = compute_spread(etf).index[0]
            px = prices_daily[self.funds].dropna()
            start = max(first_sig, px.index[0]) if len(px) else first_sig
            return start
        # rotation modes: need panel + rebalance dates
        Bm = self._quarterly_rotation_weights(prices_daily)
        return Bm.index[0] if len(Bm) else prices_daily.index[0]

    def run_daily_direct(self, prices_daily, initial_wealth=1.0) -> AlgoResult:
        if self.mode in ("defcyc_warning", "defcyc_binary"):
            _sectors = SECTORS_DEF + SECTORS_CYC
            if prices_daily is not None and all(s in prices_daily.columns for s in _sectors):
                etf = prices_daily[_sectors].astype(float)
            else:
                etf, _ = load_sector_etfs()
            self._spread = compute_spread(etf)
            Bm = self._monthly_spread_weights(self._spread)
            B = self._to_daily(Bm, prices_daily, self.investable)
            if prices_daily is None:
                start = self.compute_valid_start_date(prices_daily)
            else:
                start = self.compute_valid_start_date(prices_daily)
            px = prices_daily[self.investable].loc[start:].sort_index()
            X_d = px.pct_change().add(1.0).fillna(1.0)
            # Convention A: B_d[t] = weights decided at close t; the
            # runner's B.shift(1) applies the one-day execution lag.
            # (The pre-2026-10-13 inner .shift(1) double-lagged signals
            # to t+2 in the runner.)
            B_d = B.reindex(px.index).fillna(0.0)
            zero = B_d.sum(axis=1) < 1e-12
            B_d.loc[zero, self.cash] = 1.0
            B_d = B_d.reindex(columns=self.investable)
            res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        else:
            if prices_daily is None:
                Bm = self._quarterly_rotation_weights(prices_daily)
                panel = load_constituent_panel()
            else:
                Bm = self._quarterly_rotation_weights(prices_daily)
                panel = load_constituent_panel()
            cols = sorted(Bm.columns)
            start = Bm.index[0]
            px = panel[cols].loc[start:].sort_index()
            X_d = px.pct_change().add(1.0).fillna(1.0)
            # Convention A: B_d[t] = weights decided at close t; the
            # runner's B.shift(1) applies the one-day execution lag.
            # (The pre-2026-10-13 inner .shift(1) double-lagged signals
            # to t+2 in the runner.)
            B_d = self._to_daily(Bm, px, cols).fillna(0.0)
            res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)


# ============================================================
# MAIN — validation + episode lead-time test
# ============================================================
def _drawdown_episodes(spy_daily: pd.Series, thresh: float = 0.15):
    """Peak-to-trough episodes with MaxDD > thresh. Returns list of
    (trough_date, peak_date, maxdd)."""
    px = spy_daily.dropna()
    roll_max = px.cummax()
    dd = px / roll_max - 1.0
    episodes = []
    in_dd = False
    peak = None
    for dt in dd.index:
        v = dd[dt]
        if not in_dd and v < -0.02:
            in_dd = True
            # peak = date of the running max at drawdown start
            peak = roll_max.loc[:dt][roll_max.loc[:dt] == px.loc[:dt].max()].index[-1]
            px.loc[peak]
        elif in_dd:
            if v >= -0.001:
                in_dd = False
                seg = dd.loc[peak:dt]
                mdd = seg.min()
                if mdd <= -thresh:
                    trough = seg.idxmin()
                    episodes.append((trough, peak, mdd))
    # handle still-in-drawdown at series end
    if in_dd:
        seg = dd.loc[peak:]
        mdd = seg.min()
        if mdd <= -thresh:
            episodes.append((seg.idxmin(), peak, mdd))
    return episodes


def main():
    import yfinance as yf

    from data_loader import load_prices_with_fallback
    from utils_plotting import compute_stats

    print("=== defcyc spread modes (SPY/BIL timing) ===")
    etf, src = load_sector_etfs()
    print(f"Sector ETF source: {src} ({etf.index[0].date()} -> {etf.index[-1].date()})")
    spread = compute_spread(etf)
    print(
        f"Spread available: {spread.index[0].date()} -> {spread.index[-1].date()}, "
        f"mean={spread.mean():.2%}, std={spread.std():.2%}"
    )

    prices = load_prices_with_fallback(list(DEFCYC_MODE_REGISTRY["defcyc_warning"]["tickers"].values()))
    prices = prices[prices.index.dayofweek < 5]
    for mode in ["defcyc_warning", "defcyc_binary"]:
        algo = DefCycTactical.from_registry(mode)
        print(f"\n>>> Running: {mode}")
        res = algo.run(prices)
        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        eq = (1 + rets).cumprod()
        s = compute_stats(eq)
        eq_t = DEFCYC_MODE_REGISTRY[mode]["tickers"]["equity"]
        n_chg = int((res.B[eq_t].diff().abs() > 1e-9).sum())
        yrs = len(res.B) / 252.0
        print(f"  window {eq.index[0].date()} -> {eq.index[-1].date()}")
        print(f"  CAGR {s['CAGR']:.2%}  Sharpe {s['Sharpe']:.2f}  MaxDD {s['MaxDD']:.2%}")
        print(f"  weight changes: {n_chg} ({n_chg / max(yrs, 1e-9):.1f}/yr)")

    # ---- episode lead-time test (signal timing from 1999, no returns) ----
    print("\n=== episode lead-time test (spread signal from 1999) ===")
    spy = yf.download(
        DEFCYC_MODE_REGISTRY["defcyc_warning"]["tickers"]["equity"],
        start="1999-01-01",
        auto_adjust=True,
        progress=False,
    )["Close"]
    if isinstance(spy, pd.DataFrame):
        spy = spy.iloc[:, 0]
    spy = spy[spy.index.dayofweek < 5]
    episodes = _drawdown_episodes(spy, 0.15)
    for trough, peak, mdd in episodes:
        # last month-end before drawdown start where spread crossed threshold
        pre = spread[spread.index < peak]
        warn_cross = pre[pre > WARN_HI]
        bin_cross = pre[pre > BIN_THRESH]
        # most recent cross before the peak
        w_dt = warn_cross.index[-1] if len(warn_cross) else None
        b_dt = bin_cross.index[-1] if len(bin_cross) else None

        def lead(d, peak=peak):
            if d is None:
                return "MISSED"
            m = (peak.year - d.year) * 12 + (peak.month - d.month)
            return f"{m}m lead" if m >= 0 else "late"

        print(
            f"  trough {trough.date()} (from peak {peak.date()}, "
            f"DD {mdd:.1%}): warning {lead(w_dt)} | binary {lead(b_dt)}"
        )

    # ---- rotation modes ----
    print("\n=== rotation modes (annual sector picks) ===")
    for mode in ["defcyc_valuation", "defcyc_sector_mom"]:
        algo = DefCycTactical.from_registry(mode)
        print(f"\n>>> Running: {mode}")
        try:
            res = algo.run_daily_direct(prices)
            rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
            eq = (1 + rets).cumprod()
            s = compute_stats(eq)
            n_rb = len(algo._rebal_dates) if algo._rebal_dates is not None else 0
            print(f"  window {eq.index[0].date()} -> {eq.index[-1].date()}")
            print(f"  CAGR {s['CAGR']:.2%}  Sharpe {s['Sharpe']:.2f}  MaxDD {s['MaxDD']:.2%}")
            print(f"  rebalances: {n_rb}")
        except Exception as e:
            print(f"  FAILED: {type(e).__name__}: {str(e)[:200]}")


if __name__ == "__main__":
    main()
