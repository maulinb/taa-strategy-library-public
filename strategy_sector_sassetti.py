#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper/site: Sassetti & Tani, "Dynamic Asset Allocation Using
    Systematic Sector Rotation", SSRN 548162 (Dec 2003); Journal of
    Wealth Management 8(4), 59-70 (2006).
  - URL: https://ssrn.com/abstract=548162 (abstract page read live
    2026-10-10; full 22-page PDF behind SSRN login - NOT recovered)
  - Status: labeled reconstruction
  - What we implemented: 41 Fidelity Select Sector funds -> mapped to
    the 11 SPDR sector ETFs (dead/merged funds, documented). Three
    timing indicators from the paper (30/60/90-day variants tested in
    paper; we implement the 60-day variants):
      sassetti_roc60   - Rate of Change over prior 60 trading days
      sassetti_capm60  - CAPM alpha (Jensen) over prior 60 trading days
      sassetti_macd60  - Relative Strength vs market via MACD over 60d
    "Rotate into strongest funds" -> top-3 ranked sectors
    equal-weighted, monthly rebalance, 2bps on turnover,
    next-trading-day execution.
  - Third indicator recovered: the full text was unrecoverable, but a
    secondary summary (marketremarks.com, 2021-10-25, "Business Cycle
    and Sector Rotation") names it: "Relative Strength of each fund
    with respect to the S&P 500 using MACD calculated over the previous
    30, 60, and 90 days". Implemented as standard MACD(12,26,9) on the
    fund-vs-market price ratio, ranked by (MACD line - signal)/ratio.
  - Our deviations:
    * 41 Fidelity Select funds -> 11 SPDR ETFs (sector-level approx).
    * Top-N unspecified in surveyed sources -> top-3 (27% of universe,
      same concentration as ~top-11 of 41 funds). Our spec.
    * 60-day variant chosen (paper tested 30/60/90); no cherry-pick -
      all three indicators share the same 60d window.
    * MACD params (12/26/9) and cross-sectional normalization are OUR
      assumptions - the paper's MACD construction is unspecified.
    * Market proxy ("market" role = SPY): no long SPY daily in shared
      data and no downloads allowed -> equal-weight mean of the 9
      original sector ETFs (all start 1998-12-22). Documented.
    * Daily risk-free for CAPM excess returns: FF5 RF monthly spread
      evenly across trading days.
  - Validation (2026-10-10/11, monthly signals, 2bps, next-day):
      1999-03-31 -> 2026-10-09 vs EW-11 benchmark (9.07% / 0.50 / -52.53%):
      sassetti_roc60   8.54% / 0.46 / -50.23%   (trails)
      sassetti_capm60  10.82% / 0.56 / -49.70%  (beats - only one)
      sassetti_macd60  7.96% / 0.40 / -64.28%   (trails; worst MaxDD)
      Full series: data/sectorsassetti_validation_20261011.csv
      Claimed: each method consistently beat buy-and-hold over
      Jan 1998-Sep 2003. No exact figures exist in ANY accessible
      source - verified 2026-10-11 across SSRN abstract, marketremarks
      (full article), Sharma et al. PDF, paperswithbacktest, and
      Atlantis Press: all qualitative ("consistently over-perform"),
      none with numbers/tables/equity curves. The 22-page SSRN PDF and
      the JWM article are both gated; no author copy found. There is
      no calibration target - this file is a labeled reconstruction.
  - FORENSIC RESULT (2026-10-11): verdict GENUINELY BROKEN as an
    11-ETF mapping. It is NOT a window mismatch: on the paper's own
    window (1999-03 -> 2003-10) at every paper lookback (30/60/90d),
    only CAPM-60 beats buy-and-hold (4.76% vs 1.24% at lb=60); ROC and
    MACD lag at ALL three lookbacks and at top-N = 1/2/3/5. Wilder's
    RSI (the other reading of "Relative Strength Indicator") is WORSE
    than MACD on the paper window (rsi14 -5.48%, rsi60 -2.85% vs
    macd60 -0.77%), supporting the MACD reconstruction. Root cause:
    the paper's edge lived in 41 granular Fidelity Select funds during
    the dot-com boom/bust; 11 broad SPDR ETFs cannot reproduce it.
    Not correctable: Fidelity fund histories are unavailable in our
    data. CAPM-60 (Jensen's alpha) is the one surviving leg -
    consistent with the secondary note that the alpha method was the
    most stable of the three.

ALGORITHM INTUITION:
  Three different lenses on the same bet - sector leadership persists
  over 1-3 month horizons. ROC(60) is raw price momentum; CAPM alpha
  strips out market beta so you rotate on idiosyncratic strength, not
  just high-beta sectors ripping in a rally; MACD on the fund/market
  ratio is trend-following on RELATIVE strength (is this sector gaining
  on the market, and accelerating?). The paper's claim: all three
  heuristics beat buy-and-hold, and the systematic discipline (not any
  single indicator) drives most of the edge.

WHEN IT WORKS / WHEN IT DOESN'T:
  Works: trending sector leadership with dispersion (1998-2000 tech,
  2003-07 energy/materials, 2021-22 energy); MACD-RS smooths whipsaw
  in choppy-but-trending markets. Doesn't work: correlation->1 crashes
  (all three indicators rotate among losers - 2008, 2020-03); sharp
  V-reversals (2009, 2020-04) where 60d indicators buy the old winners
  into the snapback; low-dispersion grinds where turnover eats the edge.

PAPER-UNIQUE ITEMS:
  - Three-indicator structure (ROC / CAPM alpha / MACD relative
    strength), each tested at 30/60/90 days on 41 Fidelity Select funds.
  - Fidelity Select universe (sector mutual funds, Jan 1998-Sep 2003
    sample).
  - Distinguishing choices vs our spec: 11-ETF mapping, top-3 EW,
    60-day window choice, MACD(12,26,9) params + normalization,
    EW-9 market proxy, monthly rebalance cadence.
  - FORENSIC (2026-10-11): ROC-60 and MACD-60 do NOT beat buy-and-hold
    on the paper's own window at any paper lookback (30/60/90) or
    top-N (1/2/3/5) - only CAPM-60 does, and only at lb=60. The RSI
    reading of the third indicator was tested and rejected (worse than
    MACD). The 41-fund granularity of the dot-com era is the likely
    unrecoverable source of the paper's ROC/MACD edge.

DRAWDOWN ANATOMY:
  [observed 2026-10-10 validation - to be filled by run]
  - Episode: <see validation CSV / plots>
    Cause/mechanism/recovery/lesson recorded after first full run.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (rows sassetti_roc60,
    sassetti_capm60, sassetti_macd60)
  - Strategy-specific validation: data/sectorsassetti_validation_YYYYMMDD.csv
    (written by main())
  - Inputs: data/sector_etf_prices_11.parquet (11 XL* daily closes),
    data/french_ff5_monthly.parquet (RF for daily cash spread)
  - Forensic test scripts (not committed): /tmp/sassetti_window_test.py,
    /tmp/sassetti_lb_test.py, /tmp/sassetti_rsi_topn.py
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
from trading_calendar import last_trading_days, month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": [
        "SPY",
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
    "csv": [".csv"],
}

REPO_DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
PANEL_11 = os.path.join(REPO_DATA, "sector_etf_prices_11.parquet")
FF5_PATH = os.path.join(REPO_DATA, "french_ff5_monthly.parquet")

SECTOR_ETFS_11 = ["XLB", "XLC", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY", "XLRE"]
# 9 original SPDR sectors (all start 1998-12-22) - market proxy members
ORIG9 = ["XLB", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY"]

LB_D = 60  # lookback trading days (paper tested 30/60/90; we use 60)
LB_MIN = 60  # min observations for a valid read
N_TOP = 3  # top-N funds held (paper unspecified; our spec)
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
    ff.index = ff.index.to_period("M").to_timestamp("M")
    return ff.sort_index()


def build_cash_daily(daily_index: pd.DatetimeIndex, ff5: pd.DataFrame) -> pd.Series:
    """Daily T-bill return series from the FF5 monthly RF column."""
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


def month_ends(idx: pd.DatetimeIndex) -> pd.DatetimeIndex:
    """Last TRADING day of each month (not calendar month-end)."""
    return last_trading_days(idx)


def market_proxy(px: pd.DataFrame, mkt_ticker: str) -> pd.Series:
    """S&P 500 proxy for the 'market' role.

    Substitution (documented): no long SPY daily in shared data and no
    downloads allowed, so the market proxy is the equal-weight mean of
    the 9 original sector ETFs. Named after the role ticker so Algo
    logic reads only self.config['tickers'].
    """
    m = px[ORIG9].mean(axis=1)
    m.name = mkt_ticker
    return m


def eligible_mask(px: pd.DataFrame) -> pd.DataFrame:
    """True where an ETF has >=LB_D trading days of history."""
    cnt = px.rolling(LB_D, min_periods=LB_D).count()
    me = month_ends(px.index)
    return cnt.reindex(me, method="ffill").notna()


# ============================================================
# SIGNAL BUILDERS (month-end scores; higher = stronger)
# ============================================================
def score_roc60(px: pd.DataFrame, me: pd.DatetimeIndex) -> pd.DataFrame:
    roc = px.pct_change(LB_D)
    cnt = px.rolling(LB_D, min_periods=LB_MIN).count()
    roc[cnt < LB_MIN] = np.nan
    return roc.reindex(me)


def score_capm60(px: pd.DataFrame, me: pd.DatetimeIndex, mkt: pd.Series, cash_ret: pd.Series) -> pd.DataFrame:
    """Jensen's alpha over 60 trading days: OLS of fund excess returns
    on market excess returns; score = daily intercept (annualized)."""
    rets = px.pct_change()
    mkt_ret = mkt.pct_change()
    exc = rets.sub(cash_ret, axis=0)
    exc_m = mkt_ret.sub(cash_ret)
    cols = list(px.columns)
    out = pd.DataFrame(np.nan, index=me, columns=cols)
    xm = exc_m.values
    for j, t in enumerate(me):
        loc = px.index.get_loc(t)
        if isinstance(loc, slice):
            loc = loc.stop - 1
        i0, i1 = loc - LB_D + 1, loc + 1
        if i0 < 0:
            continue
        y = exc.iloc[i0:i1]
        x = xm[i0:i1]
        if np.isnan(x).any():
            continue
        ok = (~y.isna().any(axis=0)).values
        if not ok.any():
            continue
        Xv = np.column_stack([np.ones(LB_D), x])
        coef, *_ = np.linalg.lstsq(Xv, y.values[:, ok], rcond=None)
        out.iloc[j, ok] = coef[0] * 252.0
    return out


def score_macd60(px: pd.DataFrame, me: pd.DatetimeIndex, mkt: pd.Series) -> pd.DataFrame:
    """MACD(12,26,9) on the fund-vs-market price ratio.

    score = (MACD line - signal line) / ratio, cross-sectionally
    rankable. Paper's MACD params unspecified - standard 12/26/9 used
    (documented assumption).
    """
    ratio = px.div(mkt, axis=0)
    macd_line = ratio.ewm(span=12, adjust=False).mean() - ratio.ewm(span=26, adjust=False).mean()
    sig_line = macd_line.ewm(span=9, adjust=False).mean()
    score = (macd_line - sig_line).div(ratio)
    cnt = px.rolling(LB_D, min_periods=LB_MIN).count()
    score[cnt < LB_MIN] = np.nan
    return score.reindex(me)


def build_top3_weights(cols, me, scores, elig):
    """Top-N_TOP sectors by score, equal-weighted; needs >=N_TOP."""
    Bm = pd.DataFrame(0.0, index=me, columns=cols)
    for t in me:
        s = scores.loc[t].dropna()
        e = elig.loc[t]
        cands = [c for c in s.index if e.get(c, False)]
        if len(cands) < N_TOP:
            continue
        picks = s[cands].sort_values(ascending=False).index[:N_TOP]
        Bm.loc[t, picks] = 1.0 / N_TOP
    return Bm


# Per-algorithm ticker roles - the single place to update tickers.
# "market" role = S&P 500 proxy (EW-9 composite substitution, documented).
_TICKERS = {"market": "SPY"}


# ============================================================
# MODE REGISTRY
# ============================================================
MODE_REGISTRY = {
    "sassetti_roc60": {
        "tickers": _TICKERS,
        "label": "ROC-60: top-3 sectors by 60d rate of change, EW, monthly",
    },
    "sassetti_capm60": {
        "tickers": _TICKERS,
        "label": "CAPM-alpha-60: top-3 sectors by 60d Jensen's alpha, EW, monthly",
    },
    "sassetti_macd60": {
        "tickers": _TICKERS,
        "label": "MACD-RS-60: top-3 sectors by MACD(12,26,9) on fund/market ratio, EW, monthly",
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"SectorSassettiAlgo": ["sassetti_roc60", "sassetti_capm60", "sassetti_macd60"]}


# ============================================================
# STRATEGY
# ============================================================
class SectorSassettiAlgo(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "SectorSassettiAlgo":
        key = mode.lower()
        if key not in MODE_REGISTRY:
            raise ValueError(f"Unknown sassetti mode: {mode}")
        cfg = MODE_REGISTRY[key].copy()
        return SectorSassettiAlgo(mode=key, config=cfg, **kwargs)

    def __init__(self, mode="sassetti_roc60", config=None, **kwargs):
        super().__init__(min_history_months=4, **kwargs)
        self.config = config if config is not None else {}
        self.mode = mode
        self._px = None
        self._Bm = None

    def _prepare(self, prices_daily=None):
        if self._px is not None:
            return
        px = _with_sector_panel(prices_daily)
        self._px = px
        mkt_ticker = self.config["tickers"]["market"]
        mkt = market_proxy(px, mkt_ticker)
        me = month_ends(px.index)
        cols = list(px.columns)
        elig = eligible_mask(px)
        if self.mode == "sassetti_roc60":
            scores = score_roc60(px, me)
        elif self.mode == "sassetti_capm60":
            ff5 = load_ff5()
            cash_ret = build_cash_daily(px.index, ff5)
            scores = score_capm60(px, me, mkt, cash_ret)
        else:
            scores = score_macd60(px, me, mkt)
        Bm = build_top3_weights(cols, me, scores, elig)
        Bm = Bm[(Bm.abs().sum(axis=1) > 1e-12)]  # no pre-history weights
        self._Bm = Bm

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
        # and per-date eligibility is handled inside the signal builders
        # (insufficient history -> NaN score -> not selectable).
        return self.run_daily_direct(S)


# ============================================================
# MAIN - validation
# ============================================================
def main():
    from utils_plotting import compute_stats, plot_standard_dashboard

    px = load_sector_panel()
    print(f"Sector panel: {px.shape} {px.index[0].date()} -> {px.index[-1].date()}")

    # Benchmark: equal-weight 11 sectors, monthly rebalance, eligible-only
    pxm = month_end(px[px.notna().any(axis=1)], "last")
    cols = list(px.columns)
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
        algo = SectorSassettiAlgo.from_registry(mode)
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
        print(f"  EW-11   CAGR {bs['CAGR']:.2%}  Sharpe {bs['Sharpe']:.2f}  MaxDD {bs['MaxDD']:.2%}")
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

        out_png = os.path.join(os.path.dirname(REPO_DATA), "plots", f"strategy_sector_sassetti_{mode}.png")
        os.makedirs(os.path.dirname(out_png), exist_ok=True)
        try:
            plot_standard_dashboard(eq, beq, port_rets=port, weights=res._B, title=f"Sassetti-Tani {mode}")
            import matplotlib.pyplot as plt

            plt.savefig(out_png, dpi=110, bbox_inches="tight")
            plt.close()
            print(f"  plot -> {out_png}")
        except Exception as e:
            print(f"  plot skipped: {e}")

    out = os.path.join(REPO_DATA, f"sectorsassetti_validation_{pd.Timestamp.now():%Y%m%d}.csv")
    pd.DataFrame(rows).to_csv(out, index=False)
    print(f"\nWrote {out}")


if __name__ == "__main__":
    main()
