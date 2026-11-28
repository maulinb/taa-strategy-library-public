#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Original research — defensive/cyclical sector spread with
    6m momentum selection + sector P/E rotation (Oct 10, 2026)
  - URL: n/a
  - Status: original research
  - What we implemented: 11 SPDR sector ETFs traded directly (monthly).
    secdef_spread_ls: long top-2 defensive (XLU/XLP/XLV) by 6m momentum /
    short bottom-2 cyclical (XLE/XLF/XLI) by 6m momentum, dollar-neutral.
    secdef_spread_lo: long-only top-2 defensive, rest BIL.
    secdef_perotation: monthly, equal-weight 3 cheapest sectors by P/E
    z-score (sector median annual P/E vs own trailing 10yr, FMP).
    secdef_combined: top-3 by average of cheapness-rank and
    defensive-rank. All: 2bps on turnover, next-trading-day execution.
  - Our deviations: n/a - original research. Group definitions
    (def=XLU/XLP/XLV, cyc=XLE/XLF/XLI), 6m momentum, top-2/bottom-2
    picks, 3-cheapest rule, rank-average combination are OUR SPEC.
  - Validation (2026-10-10, monthly, 2bps, next-trading-day):
      secdef_spread_ls  1999-06->2026-10  -1.37% / -0.15 / -38.3%  beta -0.25
      secdef_spread_lo  2007-05->2026-10   4.61% /  0.60 / -19.4%  beta  0.30
      secdef_perotation 2002-04->2026-10   4.14% /  0.23 / -55.2%  beta  0.84
      secdef_combined   2002-04->2026-10   5.08% /  0.32 / -49.9%  beta  0.72
      SPY buy-and-hold  1993->2026        10.87% /  0.59 / -55.2%
      EW-11 sectors     1998->2026         7.94% /  0.50 / -44.9%
    Verdict: DOCUMENTED NEGATIVE. No mode beats SPY or EW-11. The L/S
    spread has negative drift (short the equity premium). P/E rotation
    on cap-weighted sector ETFs does not replicate the value effect
    seen in constituent-level work (cf strategy_defcyc defcyc_valuation
    16.22% — that used equal-weighted constituent indexes, i.e. a
    small-cap tilt, a different bet).
    Sibling file strategy_defcyc.py covers the same theme with different
    mechanics (constituent-level sector indexes, annual rebalance,
    SPY/BIL timing) — cross-reference, do not merge.

ALGORITHM INTUITION:
  Two distinct bets. (1) Spread: defensives and cyclicals take turns
  leading across the business cycle; ranking *within* each group by 6m
  momentum concentrates on the current leaders/laggards instead of
  holding the whole group. The long/short version isolates the spread
  itself (market-neutral); the long-only version is a defensive tilt.
  (2) P/E rotation: sectors, like stocks, exhibit value — a sector
  trading cheap vs its own 10yr history tends to mean-revert. The
  combined mode asks whether cheapness and defensiveness stack.

WHEN IT WORKS / WHEN IT DOESN'T:
  Works: clear cyclical regimes with sector dispersion — early-recovery
  cyclical rallies (2009, 2020H2), late-cycle defensive leadership
  (2007-08, 2022 defensives fell less), sector value years (2003-07,
  2021). Doesn't work: macro-dominated markets where correlations go
  to 1 and all sectors fall together (2008Q4, 2022) — rotation among
  losers; mega-cap concentration making "sectors" a proxy for 5 stocks
  (XLK/XLC ≈ big tech); low-dispersion grind markets where turnover
  costs exceed the spread.

PAPER-UNIQUE ITEMS:
  No paper — original research. Key spec choices: defensive group =
  XLU/XLP/XLV, cyclical = XLE/XLF/XLI (task spec; XLK/XLY/XLB treated
  neutral); 6m momentum lookback; top-2 long / bottom-2 short;
  P/E = sector median ANNUAL P/E (FMP ratios, positive only), z-score vs
  trailing 10yr (min 7yr), vintage assigned March Y+1 (PIT-safe, 10-Ks
  filed); monthly rebalance; 2bps turnover cost; eligibility rule —
  an ETF is only pickable once it has 126 trading days of history
  (XLC from 2018-12, XLRE from 2016-04), never backfilled.
  - REFRAMED MODE `secdef_spread_reframed` (our addition, Oct 2026;
    approach B -- regime-gated short): the short bottom-2 cyclical leg
    is taken only in defensive regimes (SPY month-end close < 200-day
    MA, PIT); in bull regimes the book holds the top-2 defensive longs
    only. Long leg identical to `secdef_spread_ls` every month.
    Rationale: the spread is structurally short the equity risk premium
    (cyclicals outrun defensives long-run); the short leg's job is
    hedging drawdowns, not harvesting a premium that isn't there.

DRAWDOWN ANATOMY:
  [observed 2026-10-10 validation]
  - Episode: spread_ls, Mar 2020 -> Aug 2026 (trough), -38.3%, NOT recovered
    Cause: 6-year bleed, not a crash. Defensives spiked into the COVID
    crash (spread peaked Mar 2020), then cyclicals ripped for years
    (reopening, AI capex) while the short cyclical leg kept rising.
    Mechanism: the L/S spread is a structural bet that defensives
    outperform over time; they don't — cyclicals have higher long-run
    returns, so the spread has negative drift (-1.37% CAGR).
    Recovery: none to date (6.4 years and counting).
    Lesson: a defensive-vs-cyclical L/S spread is short the equity risk
    premium itself. Negative expected return; at best a hedge, and an
    expensive one.
  - Episode: perotation/combined, Oct 2007 -> Mar 2009, -55.2% / -49.9%
    Cause: GFC — "cheap" sectors (financials, energy, materials on
    trailing P/E) were value traps; all 11 sectors fell together.
    Mechanism: trailing P/E cheapness in a credit crisis = distress,
    not value. Correlation -> 1 kills rotation.
    Recovery: perotation 5.1y (May 2014), combined 4.6y (Oct 2013).
    Lesson: sector value needs dispersion and time; in fast macro
    drawdowns cheap cyclicals fall first and hardest.
  - Episode: spread_lo, Dec 2007 -> Mar 2009, -19.4%
    Cause: GFC; defensive longs fell less than market (beta 0.30).
    Mechanism: low-beta portfolio, not alpha — it loses less, then
    lags the recovery.
    Recovery: 3.1y (Jan 2011).
    Lesson: this mode is a low-volatility tilt, nothing more.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search strategy_sectordef)
  - Full library run: data/final_summary_report.csv
  - Strategy-specific validation: data/sectordef_validation_YYYYMMDD.csv
    (written by main())
  - Inputs: data/sector_etf_prices_11.parquet (11 XL* daily closes),
    data/sector_pe_cache.csv (FMP annual P/E, via ensure_cache)
  - Sibling: strategy_defcyc.py (constituent-level, annual framework)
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
from data.ensure_cache import ensure_cache
from result import AlgoResult
from trading_calendar import month_end

REPO_DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
PANEL_11 = os.path.join(REPO_DATA, "sector_etf_prices_11.parquet")
PE_CACHE = ensure_cache("sector_pe_cache.csv")  # portable (#122)

SECTOR_ETFS_11 = ["XLB", "XLC", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY", "XLRE"]
DEFENSIVE = ["XLU", "XLP", "XLV"]
CYCLICAL = ["XLE", "XLF", "XLI"]

SECTOR_TO_ETF = {
    "Basic Materials": "XLB",
    "Communication Services": "XLC",
    "Consumer Cyclical": "XLY",
    "Consumer Defensive": "XLP",
    "Energy": "XLE",
    "Financial Services": "XLF",
    "Healthcare": "XLV",
    "Industrials": "XLI",
    "Real Estate": "XLRE",
    "Technology": "XLK",
    "Utilities": "XLU",
}

MOM_LB_D = 126  # 6m momentum lookback (trading days)
MOM_MIN_D = 120  # min observations for a valid momentum read
N_LONG = 2  # top-N defensive longs
N_SHORT = 2  # bottom-N cyclical shorts
N_CHEAP = 3  # cheapest sectors in P/E rotation
PE_HIST_Y = 10
PE_MIN_Y = 7
COST_BPS = 0.0002  # 2bps on turnover


# Explicit data sources (§8.10): only yahoo/fmp names reach the price
# loader. The 11 sector ETFs (and BIL/SPY) are real Yahoo tickers; the
# strategy uses the runner's panel when it carries them, else the
# cached parquet.
DATA_SOURCES = {
    "yahoo": ["BIL", "SPY", "XLB", "XLC", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY", "XLRE"],
    "fmp": [],
    "fred": [],
    "parquet": ["sector_etf_prices_11.parquet"],
    "csv": ["sector_pe_cache.csv"],
}


# ============================================================
# DATA LOADERS
# ============================================================
def load_sector_panel():
    """Daily closes for all 11 XL* sector ETFs (cached parquet)."""
    if not os.path.exists(PANEL_11):
        raise FileNotFoundError(f"Missing {PANEL_11}")
    px = pd.read_parquet(PANEL_11)
    return px[SECTOR_ETFS_11].sort_index()


def load_pe_zscores():
    """Sector P/E z-score panel, monthly, PIT-safe.

    Sector median ANNUAL P/E (FMP, positive only) -> z vs trailing 10yr
    (min 7yr). Fiscal-year Y vintage assigned to March Y+1 month-end
    (10-Ks filed by then), forward-filled monthly. Columns = ETF tickers.
    """
    df = pd.read_csv(PE_CACHE, parse_dates=["date"])
    df["pe"] = pd.to_numeric(df["pe"], errors="coerce")
    df = df[(df["pe"] > 0) & df["sector"].isin(SECTOR_TO_ETF)].copy()
    df["y"] = df["date"].dt.year
    this_year = pd.Timestamp.now().year
    df = df[df["y"] < this_year]  # no partial-year P/E
    df["etf"] = df["sector"].map(SECTOR_TO_ETF)
    med = df.groupby(["y", "etf"])["pe"].median().unstack()
    med.index = pd.to_datetime(med.index, format="%Y")  # Jan 1 of year Y+1
    roll_mean = med.rolling(PE_HIST_Y, min_periods=PE_MIN_Y).mean()
    roll_std = med.rolling(PE_HIST_Y, min_periods=PE_MIN_Y).std()
    z = (med - roll_mean) / roll_std.replace(0, np.nan)
    # PIT-safe vintage: FY-Y data tradeable from March Y+1 month-end
    z.index = (z.index + pd.DateOffset(months=2)).to_period("M").to_timestamp("M")
    monthly = month_end(z[z.notna().any(axis=1)], "last").ffill()
    return monthly


def momentum_6m(px_daily: pd.DataFrame) -> pd.DataFrame:
    """6m total return at each month-end; NaN unless >=120 daily obs."""
    pxm = month_end(px_daily[px_daily.notna().any(axis=1)], "last")
    mom = pxm.pct_change(MOM_LB_D // 21)
    cnt = px_daily.rolling(MOM_LB_D, min_periods=MOM_MIN_D).count()
    cntm = month_end(cnt[cnt.notna().any(axis=1)], "last")
    mom[cntm < MOM_MIN_D] = np.nan
    return mom


def eligible_mask(px_daily: pd.DataFrame) -> pd.DataFrame:
    """True where ETF has >=126 trading days of history (no backfill)."""
    cnt = px_daily.rolling(MOM_LB_D, min_periods=MOM_LB_D).count()
    return cnt.reindex(month_end(px_daily[px_daily.notna().any(axis=1)], "last").index, method="ffill").notna()


# ============================================================
# SIGNAL BUILDERS (month-end weights)
# ============================================================
def build_spread_weights(cols, pxm_idx, mom, elig, long_only: bool, short_gate=None):
    """Top-N defensive longs by 6m mom; (LS only) bottom-N cyclical shorts.

    short_gate: optional pd.Series indexed like pxm_idx (bool). When given
    (reframed mode), the short leg is taken only on gate-True months; the
    long leg is identical to the LS version in every month.
    """
    idx = pxm_idx.intersection(mom.index)
    cols = list(cols)
    Bm = pd.DataFrame(0.0, index=idx, columns=cols)
    for dt in idx:
        m = mom.loc[dt]
        e = elig.loc[dt]
        d = [t for t in DEFENSIVE if e.get(t, False) and pd.notna(m.get(t))]
        c = [t for t in CYCLICAL if e.get(t, False) and pd.notna(m.get(t))]
        if len(d) < N_LONG:
            continue
        longs = m[d].sort_values(ascending=False).index[:N_LONG]
        Bm.loc[dt, longs] = 0.5 / N_LONG
        gate_on = True if short_gate is None else bool(short_gate.get(dt, True))
        if not long_only and gate_on and len(c) >= N_SHORT:
            shorts = m[c].sort_values(ascending=True).index[:N_SHORT]
            Bm.loc[dt, shorts] = -0.5 / N_SHORT
    return Bm


def build_perotation_weights(cols, pxm_idx, z_monthly, elig):
    """Equal-weight N_CHEAP cheapest sectors by -z(P/E), eligible only."""
    idx = z_monthly.index.intersection(pxm_idx)
    cols = list(cols)
    Bm = pd.DataFrame(0.0, index=idx, columns=cols)
    for dt in idx:
        z = z_monthly.loc[dt]
        e = elig.loc[dt] if dt in elig.index else pd.Series(False, index=cols)
        cands = [t for t in cols if e.get(t, False) and pd.notna(z.get(t))]
        if len(cands) < N_CHEAP:
            continue
        cheap = z[cands].sort_values().index[:N_CHEAP]  # lowest z = cheapest
        Bm.loc[dt, cheap] = 1.0 / N_CHEAP
    return Bm


def build_combined_weights(cols, pxm_idx, z_monthly, elig):
    """Top-3 by average of cheapness-rank and defensive-rank."""
    idx = z_monthly.index.intersection(pxm_idx)
    cols = list(cols)
    Bm = pd.DataFrame(0.0, index=idx, columns=cols)
    def_rank = {t: (1 if t in DEFENSIVE else 3 if t in CYCLICAL else 2) for t in cols}
    for dt in idx:
        z = z_monthly.loc[dt]
        e = elig.loc[dt] if dt in elig.index else pd.Series(False, index=cols)
        cands = [t for t in cols if e.get(t, False) and pd.notna(z.get(t))]
        if len(cands) < N_CHEAP:
            continue
        r_val = z[cands].rank()  # 1 = cheapest
        r_def = pd.Series({t: def_rank[t] for t in cands}).rank()
        score = (r_val + r_def) / 2.0
        picks = score.sort_values().index[:N_CHEAP]
        Bm.loc[dt, picks] = 1.0 / N_CHEAP
    return Bm


# Per-algorithm ticker roles — the single place to update tickers for
# SectorDef. Each registry entry references this via "tickers". Sector
# group membership (SECTOR_ETFS_11 / DEFENSIVE / CYCLICAL) stays as
# module-level lists (universes, never merged into the tickers dict).
_TICKERS = {
    "cash": "BIL",  # T-bill cash (long-only mode remainder)
}


# ============================================================
# MODE REGISTRY
# ============================================================
MODE_REGISTRY = {
    "secdef_spread_ls": {
        "tickers": _TICKERS,
        "label": "Def/cyc spread L/S: long top-2 defensive / short bottom-2 cyclical by 6m momentum",
        "needs_bil": False,
    },
    "secdef_spread_lo": {
        "tickers": _TICKERS,
        "label": "Defensive long-only: top-2 defensive by 6m momentum, rest BIL",
        "needs_bil": True,
    },
    "secdef_spread_reframed": {
        "tickers": _TICKERS,
        "label": "Def/cyc spread, regime-gated short (reframed): short cyclicals only in defensive regimes",
        "needs_bil": False,
        "gated_short": True,
    },
    "secdef_perotation": {
        "tickers": _TICKERS,
        "label": "Sector P/E rotation: 3 cheapest sectors by P/E z-score",
        "needs_bil": False,
    },
    "secdef_combined": {
        "tickers": _TICKERS,
        "label": "Combined: top-3 by avg(cheapness rank, defensive rank)",
        "needs_bil": False,
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {
    "SectorDefAlgo": [
        "secdef_spread_ls",
        "secdef_spread_lo",
        "secdef_spread_reframed",
        "secdef_perotation",
        "secdef_combined",
    ],
}


# ============================================================
# STRATEGY
# ============================================================
class SectorDefAlgo(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "SectorDefAlgo":
        key = mode.lower()
        if key not in MODE_REGISTRY:
            raise ValueError(f"Unknown sectordef mode: {mode}")
        cfg = MODE_REGISTRY[key].copy()
        return SectorDefAlgo(mode=key, config=cfg, **kwargs)

    def __init__(self, mode="secdef_spread_ls", config=None, **kwargs):
        super().__init__(min_history_months=7, **kwargs)
        self.config = config if config is not None else {}
        self.mode = mode
        self._px = None
        self._Bm = None

    def _prepare(self, prices_daily=None):
        if self._px is not None:
            return
        # The runner only passes the registry tickers (BIL), so the supplied
        # panel usually lacks the 11 sector ETFs. Use it only when it has
        # them all; otherwise load the full-history sector panel.
        if prices_daily is not None and set(SECTOR_ETFS_11).issubset(prices_daily.columns):
            px = prices_daily[SECTOR_ETFS_11].sort_index()
        elif os.path.exists(PANEL_11):
            px = load_sector_panel()
        else:
            from data_loader import load_prices_with_fallback

            px = load_prices_with_fallback(SECTOR_ETFS_11)[SECTOR_ETFS_11]
            px = px[px.index.dayofweek < 5].sort_index()
        self._px = px
        cols = list(px.columns)
        pxm_idx = month_end(px[px.notna().any(axis=1)], "last").index
        mom = momentum_6m(px)
        elig = eligible_mask(px)
        if self.mode in ("secdef_spread_ls", "secdef_spread_lo", "secdef_spread_reframed"):
            gate = None
            if self.mode == "secdef_spread_reframed":
                # Regime gate (approach B): short cyclicals only in
                # defensive regimes (SPY month-end < 200d MA, PIT).
                # In bull regimes the spread runs long-defensives only --
                # shorting cyclicals into a cyclical rally doubles the pain.
                # Prefer the supplied panel's SPY; fall back to disk.
                if prices_daily is not None and "SPY" in prices_daily.columns:
                    spy = prices_daily["SPY"].dropna()
                else:
                    from data_loader import load_prices_with_fallback

                    spy = load_prices_with_fallback(["SPY"])["SPY"].dropna()
                spy = spy[spy.index.weekday < 5]
                spy_m = month_end(spy, "last")
                ma200 = month_end(spy.rolling(200, min_periods=200).mean(), "last")
                gate = pd.Series(
                    {
                        dt: bool(spy_m.loc[dt] < ma200.loc[dt])
                        if dt in spy_m.index and pd.notna(ma200.loc[dt])
                        else True
                        for dt in pxm_idx
                    }
                )
            Bm = build_spread_weights(
                cols, pxm_idx, mom, elig, long_only=self.mode == "secdef_spread_lo", short_gate=gate
            )
        else:
            z = load_pe_zscores()
            if self.mode == "secdef_perotation":
                Bm = build_perotation_weights(cols, pxm_idx, z, elig)
            else:
                Bm = build_combined_weights(cols, pxm_idx, z, elig)
        # keep only months with nonzero weights (no pre-history weights)
        Bm = Bm[(Bm.abs().sum(axis=1) > 1e-12)]
        self._Bm = Bm

    def compute_valid_start_date(self, prices_daily=None) -> pd.Timestamp:
        self._prepare()
        return self._Bm.index[0]

    def _to_daily(self, Bm, px_daily, cols):
        B = Bm.reindex(Bm.index.union(px_daily.index)).ffill().reindex(px_daily.index).fillna(0.0)
        return B.reindex(columns=cols).fillna(0.0)

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0) -> AlgoResult:
        if prices_daily is None:
            self._prepare(None)
        else:
            self._prepare(prices_daily)
        px = self._px
        start = self._Bm.index[0]
        cols = list(self._Bm.columns)

        if MODE_REGISTRY[self.mode]["needs_bil"]:
            cash = self.config["tickers"]["cash"]
            # Prefer the supplied panel's cash column; fall back to disk.
            if prices_daily is not None and cash in prices_daily.columns:
                bil = prices_daily[cash].dropna()
            else:
                from data_loader import load_prices_with_fallback

                bil = load_prices_with_fallback([cash])[cash]
            bil = bil[bil.index.dayofweek < 5]
            start = max(start, bil.index[0])
            px = px.copy()
            px[cash] = bil.reindex(px.index).ffill()
            cols = cols + [cash]
            Bm = self._Bm.copy()
            Bm[cash] = 1.0 - Bm[SECTOR_ETFS_11].sum(axis=1)
            Bm = Bm.loc[start:]
        else:
            Bm = self._Bm.loc[start:]

        px = px.loc[start:].sort_index()
        X_d = px[cols].pct_change().add(1.0).fillna(1.0)
        # Convention A: B_d[t] = decision at t; execution via the single
        # B_d.shift(1) (runner convention). (Fixed Oct 13 2026: was
        # pre-shifted, which the runner then shifted a second day.)
        B_d = self._to_daily(Bm[cols], px, cols)
        B_exec = B_d.shift(1).fillna(0.0)
        # costs: 2bps on turnover at rebalance
        turnover = B_exec.diff().abs().sum(axis=1).fillna(0.0) / 2.0
        port = (B_exec * (X_d - 1)).sum(axis=1) - turnover * COST_BPS
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        res.turnover_ = turnover
        res.port_rets_ = port
        return res

    def run(self, S=None, n_jobs=1, log_progress=True):
        # NOTE: do NOT strip_until_all_tickers_valid on the 11-ETF panel —
        # that would start at XLC inception (2018). Eligibility is handled
        # per-date inside the signal builders (no pre-history weights).
        return self.run_daily_direct(S)


# ============================================================
# MAIN — validation
# ============================================================
def _ew11_benchmark(px: pd.DataFrame):
    """Equal-weight 11 sectors, monthly rebalance, eligible-only, 2bps."""
    elig = eligible_mask(px)
    pxm_idx = month_end(px[px.notna().any(axis=1)], "last").index
    cols = list(px.columns)
    Bm = pd.DataFrame(0.0, index=pxm_idx, columns=cols)
    for dt in pxm_idx:
        e = elig.loc[dt]
        ok = [t for t in cols if e.get(t, False)]
        if ok:
            Bm.loc[dt, ok] = 1.0 / len(ok)
    Bm = Bm[(Bm.abs().sum(axis=1) > 1e-12)]
    B = (Bm.reindex(Bm.index.union(px.index)).ffill().reindex(px.index).fillna(0.0)).reindex(columns=cols).fillna(0.0)
    B_d = B.shift(1).fillna(0.0)
    X_d = px.pct_change().add(1.0).fillna(1.0)
    turnover = B_d.diff().abs().sum(axis=1).fillna(0.0) / 2.0
    port = (B_d * (X_d - 1)).sum(axis=1) - turnover * COST_BPS
    return port, turnover


def main():
    from data_loader import load_prices_with_fallback
    from utils_plotting import compute_stats

    px = load_sector_panel()
    print(f"Sector panel: {px.shape} {px.index[0].date()} -> {px.index[-1].date()}")
    z = load_pe_zscores()
    print(f"P/E z-scores: {z.shape} {z.index[0].date()} -> {z.index[-1].date()}")

    spy = load_prices_with_fallback(["SPY"])["SPY"]
    spy = spy[spy.index.dayofweek < 5]
    spy_rets = spy.pct_change()

    rows = []
    for mode in MODE_REGISTRY:
        algo = SectorDefAlgo.from_registry(mode)
        print(f"\n>>> {mode}: {MODE_REGISTRY[mode]['label']}")
        res = algo.run_daily_direct()
        port = res.port_rets_.dropna()
        eq = (1 + port).cumprod()
        s = compute_stats(eq)
        to = res.turnover_
        to_yr = to.sum() / (len(to) / 252.0)
        # beta / correlation vs SPY on overlapping daily returns
        common = pd.concat([port, spy_rets], axis=1, join="inner").dropna()
        common.columns = ["p", "spy"]
        beta = common["p"].cov(common["spy"]) / common["spy"].var() if common["spy"].var() > 0 else np.nan
        corr = common["p"].corr(common["spy"])
        print(f"  window {eq.index[0].date()} -> {eq.index[-1].date()}")
        print(f"  CAGR {s['CAGR']:.2%}  Sharpe {s['Sharpe']:.2f}  MaxDD {s['MaxDD']:.2%}  TO/yr {to_yr:.1f}x")
        print(f"  beta vs SPY {beta:.2f}  corr vs SPY {corr:.2f}")
        rows.append(
            dict(
                mode=mode,
                start=str(eq.index[0].date()),
                end=str(eq.index[-1].date()),
                CAGR=s["CAGR"],
                Sharpe=s["Sharpe"],
                MaxDD=s["MaxDD"],
                turnover_yr=to_yr,
                beta_spy=beta,
                corr_spy=corr,
            )
        )

    # benchmarks
    for name, _fn in [("SPY buy-and-hold", None), ("EW-11 sectors", "ew")]:
        if name.startswith("SPY"):
            eq = spy / spy.iloc[0]
            s = compute_stats(eq)
            print(f"\n>>> {name}")
            print(f"  window {eq.index[0].date()} -> {eq.index[-1].date()}")
            print(f"  CAGR {s['CAGR']:.2%}  Sharpe {s['Sharpe']:.2f}  MaxDD {s['MaxDD']:.2%}")
            rows.append(
                dict(
                    mode="bench_spy",
                    start=str(eq.index[0].date()),
                    end=str(eq.index[-1].date()),
                    CAGR=s["CAGR"],
                    Sharpe=s["Sharpe"],
                    MaxDD=s["MaxDD"],
                    turnover_yr=0.0,
                    beta_spy=1.0,
                    corr_spy=1.0,
                )
            )
        else:
            port, to = _ew11_benchmark(px)
            port = port.dropna()
            eq = (1 + port).cumprod()
            s = compute_stats(eq)
            to_yr = to.sum() / (len(to) / 252.0)
            print(f"\n>>> {name}")
            print(f"  window {eq.index[0].date()} -> {eq.index[-1].date()}")
            print(f"  CAGR {s['CAGR']:.2%}  Sharpe {s['Sharpe']:.2f}  MaxDD {s['MaxDD']:.2%}  TO/yr {to_yr:.1f}x")
            rows.append(
                dict(
                    mode="bench_ew11",
                    start=str(eq.index[0].date()),
                    end=str(eq.index[-1].date()),
                    CAGR=s["CAGR"],
                    Sharpe=s["Sharpe"],
                    MaxDD=s["MaxDD"],
                    turnover_yr=to_yr,
                    beta_spy=np.nan,
                    corr_spy=np.nan,
                )
            )

    out = os.path.join(REPO_DATA, f"sectordef_validation_{pd.Timestamp.now():%Y%m%d}.csv")
    pd.DataFrame(rows).to_csv(out, index=False)
    print(f"\nWrote {out}")


if __name__ == "__main__":
    main()
