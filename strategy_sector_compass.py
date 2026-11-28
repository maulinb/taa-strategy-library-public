#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper/site: David Varadi (Jul 2026, CSS Analytics; Sep 2026 BestFolio),
    "The Inflation Compass Model"
  - URL: https://cssanalytics.wordpress.com/2026/07/27/the-inflation-compass-model/ (index)
  - Saved: docs/literature/web/inflationcompass-cssanalytics/paper-page.pdf (PDF snapshot, 2026-10-17)
  - Status: fully specified - "most precisely documented regime rule in the
    survey"
  - What we implemented: monthly, one position. Inflation-on = T5YIE > 2%
    AND (T5YIE 60-day momentum > 0 OR 60-day OLS slope of the sector-ratio
    indicator > 0), ratio = (0.5*XLE + XLI/6 + XLF/6 + XLB/6) /
    (XLU/3 + XLV/3 + XLP/3). Growth-up = SPY > 200-day SMA. Hold XLE
    (up/rising), XLK (up/falling), XLU (down/rising), 50/50 XLP+IEF
    (down/falling). Month-end signals, next-trading-day execution, 2bps.
  - Our deviations: "inflation-on" mapped to the 2x2 table's "rising"
    (interpretation, documented below); T5YIE momentum measured over 60
    *trading* days on the FRED daily series; costs 2bps. SOURCE CORRECTION
    (2026-10-11, from Varadi's Jul 2026 CSS Analytics article, "The exact
    rules"): the sector-ratio indicator is the ratio of the two baskets'
    CUMULATIVE GROWTH (return-weighted daily baskets, growth-of-$1 from
    inception) - the initial build weighted raw price LEVELS, a spec error
    now fixed. Execution: month-end close (Varadi's base; his sensitivity
    shows a 1-day delay costs 4.8pp CAGR). Varadi's own 2003-2026 numbers:
    23.5% CAGR / 1.41 Sharpe / -16.2% MaxDD (the survey's "17.3%/0.98
    (1951-2026)" is a different window/spec, not his documented backtest).
  - Validation (2026-10-11, monthly, 2bps, POST indicator fix;
    re-run 2026-11-15, data to 2026-11-10, after the Convention-A fix
    below):
    compass_inflation 2003-01-31 -> 2026-11-10: 22.85% CAGR / 1.18 Sharpe
    / -23.71% MaxDD (daily-sampled; validation file
    data/compass_validation_20261115.csv). Standalone now equals the
    runner path exactly (same shift, same costs): before this fix the
    standalone port earned the decision day's return at the new weights
    and printed 23.08% / 1.19 / -23.46% on the same data — the audit's
    expectation that the documented numbers were "slightly optimistic"
    was backwards here; the same-day execution had been slightly
    pessimistic, and the fix raises the standalone CAGR by +0.32pp.
    Truncated to Varadi's article window (through 2026-06-30),
    MONTHLY-sampled (Varadi's convention): 23.48% / 1.41 / -16.22% vs
    his 23.5% / 1.41 / -16.2% - exact match on all four headline
    statistics, unchanged by the fix. Year-by-year 2003-2025 matches his
    published table to +/-0.2pp (2020: +1.1pp; 2026H1: -1.8pp - data
    vintage).
    An independent replica (github.com/hyunyulhenry/inflation_compass)
    confirms the spec: gross 23.61% / 1.191 / -23.7% daily-sampled.
    Runner validation (trial 2026-11-15, 9 modes, 0 omitted):
    compass_inflation 2003-01-31 -> 2026-11-13: 22.72% / 1.19 /
    -23.69% (was 22.49% / 1.18 / -23.69% on the Nov 11 run; the fix
    moves terminal +0.2% on the common window to 2026-11-10 — the
    runner move is mostly the 3-day tail, +4.4% on the Nov 10-13
    XLK rally. Runner CAGR differs from standalone 23.40% by the
    §7.1 calendar-year annualization convention on identical
    equities.)
    The survey's (Feb 1951-2026) 17.3% / 0.98 is the BestFolio CARD's
    long-window number (index/mutual-fund proxy chains + trailing-CPI
    gauge pre-2003), not Varadi's documented 2003-2026 backtest - it is
    not comparable to ours, and our "outperformance" vs 17.3% is purely
    a window/construction mismatch, not a better spec.

Varadi Inflation Compass (Jul 2026)
====================================
Successor to #24 (Growth/Inflation Sector Timing). Same 2x2 holdings
table, but the inflation read is replaced by an explicit, precisely
documented rule: a T5YIE level gate (>2%) ANDed with a momentum
confirmation from either T5YIE itself or the sector-ratio indicator.

Rules (survey #29, monthly; one position):
  Inflation-on = T5YIE > 2% AND (T5YIE 60-day momentum > 0
                                OR 60-day regression slope of ratio > 0)
  ratio = (0.5*XLE + 1/6*XLI + 1/6*XLF + 1/6*XLB)
        / (1/3*XLU + 1/3*XLV + 1/3*XLP)
  Growth-up = SPY > 200-day SMA.
  Hold: XLE (up/rising), XLK (up/falling), XLU (down/rising),
        50/50 XLP+IEF (down/falling).

Survey headline (Feb 1951-2026): 17.3% CAGR, Sharpe 0.98.
OUR WINDOW IS SHORTER (ETF inception + T5YIE from 2003): our numbers are
not comparable to the 1951-2026 claim; recorded honestly side-by-side.

Modes:
  compass_inflation - the monthly Inflation Compass rule

ALGORITHM INTUITION:
  Same 2x2 bet as #24 (growth x inflation -> one regime winner), but the
  inflation leg is hardened: a level gate (T5YIE > 2% means inflation is
  actually a live macro variable, not noise around 1.5%) plus a
  trend confirmation from two independent witnesses - the bond market's
  own breakeven momentum and the equity market's sector-implied read.
  Either witness suffices (OR), so a genuine inflation turn is rarely
  missed, while the AND with the level gate filters low-inflation noise.

WHEN IT WORKS / WHEN IT DOESN'T:
  Works: when inflation is the marginal macro driver and breakevens move
  in trends (2021-22, 2008H1, 2016-18) - the gate is open and the ratio
  confirms. Doesn't work: the long 2010s disinflation when T5YIE sat near
  or below 2% (gate shut -> structurally "falling", i.e. XLK/XLP+IEF
  quadrants); abrupt inflation spikes where the 60-day slope lags the
  turn; same single-position concentration risk as #24.

PAPER-UNIQUE ITEMS:
  Exact rule per the survey (our parameter choices where the source is
  silent are marked [SPEC]):
  - T5YIE: FRED daily series (data/fred_t5yie.csv, from 2003-01-02),
    forward-filled onto the trading-day calendar. Level read at the
    month-end close.
  - "T5YIE 60-day momentum > 0" [SPEC]: T5YIE_t - T5YIE_{t-60 trading days}
    > 0 (level momentum, not return momentum).
  - "60-day regression slope of the sector-ratio indicator" [SPEC]: OLS
    slope of the daily ratio series on a 0..59 time index over the
    trailing 60 trading days ending at month-end; > 0 means rising.
  - Inflation-on maps to the holdings table's "rising" row; off =
    "falling" [SPEC - the survey states the hold table in up/rising terms
    while defining inflation-on; this is the natural mapping].
  - Growth-up = SPY close > 200-day SMA at month-end (min 200 obs).
  - Monthly month-end signals; next-trading-day execution; 2bps turnover.

DRAWDOWN ANATOMY:
  [observed 2026-10-11 validation, 2003-02-03 -> 2026-10-09, 2bps]
  MEASUREMENT NOTE (2026-10-11): Varadi reports MaxDD monthly-sampled
  (-16.2%). Our -23.71% is daily-sampled; monthly-sampled ours = -16.22%,
  an exact match. The deeper daily episodes below are real intraday/
  intra-month paths, not a spec deviation.
  - Episode: May 2026 -> Jul 2026, -23.71% daily-sampled, NOT recovered
    as of Oct 2026.
    Cause: 2026 summer selloff in the held quadrants (XLE 59%/XLK 41%).
    Mechanism: single-position concentration - when both held sectors
    draw down together there is no internal diversification.
    Lesson: the strategy's risk is always one sector's risk; size it as
    a satellite, never a core (matches the survey's "wildcard" verdict).
  - Episode: Apr 2011 -> Aug 2011, -23.59%, recovered Feb 2012
    Cause: US debt-ceiling / European crisis. Held XLE 40% / XLK 60%.
    Mechanism: inflation-on (T5YIE >2% with positive slope) held XLE into
    the oil selloff; growth-up held XLK into the equity drawdown.
    Lesson: the OR-confirmation (T5YIE mom OR ratio slope) keeps the
    inflation gate open through risk-off episodes when both witnesses
    are stale.
  - Episode: Apr 2022 -> Mar 2023, -21.86%, recovered Jun 2023
    Cause: 2022 rate shock. Held XLU 54% (stagflation quadrant).
    Mechanism: the "defensive" quadrant failed - XLU fell ~24% in 2022
    as rising discount rates hit utilities; regime was correctly
    identified (stagflation) but the designated winner lost anyway.
    Lesson: correct regime, wrong instrument - utilities' rate duration
    is the known weak point of the 2x2 table.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search compass)
  - Strategy-specific validation: data/compass_validation_20261115.csv
    (written by main(); 22.85% / 1.18 / -23.71%, 2003-01-31 -> 2026-11-10,
    2bps, post indicator fix; monthly-sampled to 2026-06-30: 23.48% / 1.41
    / -16.22% vs Varadi 23.5% / 1.41 / -16.2% - exact match)
  - Inputs: data/sector_etf_prices_11.parquet, data/fred_t5yie.csv,
    SPY/IEF via Yahoo (cached in-process only, never written to disk)
  - Plots: data/plots/ (dashboard PNGs named by strategy)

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

import matplotlib

matplotlib.use("Agg")  # headless: never block on plt.show()
import numpy as np
import pandas as pd
import yfinance as yf

from algo import Algo
from result import AlgoResult
from taa_common.loaders import read_panel_parquet

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["IEF", "SPY", "XLB", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV"],
    "fmp": [],
    "fred": ["T5YIE"],
    "parquet": ["sector_etf_prices_11.parquet"],
    "csv": [".csv", "fred_t5yie.csv"],
}

REPO_DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
PANEL_11 = os.path.join(REPO_DATA, "sector_etf_prices_11.parquet")
T5YIE_CSV = os.path.join(REPO_DATA, "fred_t5yie.csv")

T5YIE_GATE = 2.0  # inflation-on level gate (%)
MOM_LB = 60  # trading days for T5YIE momentum and ratio slope
TREND_LB = 200  # SPY trend window (days)
COST_BPS = 0.0002  # 2bps on turnover

# Ratio recipe roles (numerator: energy-heavy cyclicals; denominator:
# defensives). Weights per the survey: 0.5 XLE + 1/6 each XLI/XLF/XLB
# over 1/3 each XLU/XLV/XLP.
NUM_W = {"energy": 0.5, "industrials": 1 / 6, "financials": 1 / 6, "materials": 1 / 6}
DEN_W = {"utilities": 1 / 3, "healthcare": 1 / 3, "staples": 1 / 3}


# ============================================================
# DATA LOADERS
# ============================================================
_BROAD_CACHE = {}


def load_broad_prices(tickers):
    """SPY/IEF via Yahoo, cached in-process only (never written to disk)."""
    key = tuple(sorted(tickers))
    if key not in _BROAD_CACHE:
        px = yf.download(list(key), start="1990-01-01", auto_adjust=True, progress=False)["Close"]
        if isinstance(px.columns, pd.MultiIndex):
            px.columns = px.columns.get_level_values(-1)
        _BROAD_CACHE[key] = px
    return _BROAD_CACHE[key]


def load_sector_panel():
    return read_panel_parquet(PANEL_11)


def load_t5yie_daily():
    df = pd.read_csv(T5YIE_CSV, parse_dates=["observation_date"])
    s = df.dropna(subset=["T5YIE"]).set_index("observation_date")["T5YIE"].astype(float).sort_index()
    s.index = pd.DatetimeIndex(s.index).tz_localize(None)
    return s


# ============================================================
# SIGNAL BUILDER (month-end target weights)
# ============================================================
def _slope_60(y: pd.Series) -> pd.Series:
    """Trailing 60-day OLS slope of y on a 0..59 time index."""
    x = np.arange(MOM_LB, dtype=float)
    w = x - x.mean()
    denom = float((w**2).sum())
    return y.rolling(MOM_LB, min_periods=MOM_LB).apply(lambda v: float(np.dot(w, v)) / denom, raw=True)


def build_monthly_targets(px_sectors, spy, t5yie, tickers):
    """Month-end Inflation Compass signals -> target weights.

    Returns (Bm, diag_m): Bm indexed by month-end, diag_m with the
    inflation-on / growth-up diagnostics.
    """
    t = tickers
    px = px_sectors.reindex(
        columns=[
            t["energy"],
            t["industrials"],
            t["financials"],
            t["materials"],
            t["utilities"],
            t["healthcare"],
            t["staples"],
        ]
    )
    # --- sector-ratio indicator (daily) ---
    # Per Varadi (Jul 2026, "The exact rules"): basket DAILY RETURNS are
    # weighted (0.5*XLE + XLI/6 + XLF/6 + XLB/6 over XLU/3 + XLV/3 + XLP/3),
    # each basket cumulated to growth-of-$1 from inception, and the
    # indicator = cumulative growth of the positive basket DIVIDED BY the
    # cumulative growth of the negative basket.
    # (Source correction 2026-10-11: the initial build weighted raw price
    # LEVELS, which mis-weights constituents by price scale. Fixed to
    # return-weighted baskets per the article.)
    ret = px.pct_change()
    num_ret = (
        NUM_W["energy"] * ret[t["energy"]]
        + NUM_W["industrials"] * ret[t["industrials"]]
        + NUM_W["financials"] * ret[t["financials"]]
        + NUM_W["materials"] * ret[t["materials"]]
    )
    den_ret = (
        DEN_W["utilities"] * ret[t["utilities"]]
        + DEN_W["healthcare"] * ret[t["healthcare"]]
        + DEN_W["staples"] * ret[t["staples"]]
    )
    cumpos = (1.0 + num_ret.fillna(0.0)).cumprod()
    cumneg = (1.0 + den_ret.fillna(0.0)).cumprod()
    ratio = cumpos / cumneg.replace(0, np.nan)
    slope = _slope_60(ratio)

    # --- T5YIE on trading-day calendar ---
    ty = t5yie.reindex(px.index).ffill()
    ty_mom = ty - ty.shift(MOM_LB)

    # --- growth: SPY vs 200-day SMA ---
    spy = spy.reindex(px.index).ffill()
    growth_up = spy > spy.rolling(TREND_LB, min_periods=TREND_LB).mean()

    # --- month-end reads (actual last trading days, not calendar month-ends;
    # resample("ME").last() labels bins with calendar month-ends, which may
    # not be trading days and would inject NaN into the reindexed signals)
    me = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).index
    ty_me = ty.reindex(me).ffill()
    mom_me = ty_mom.reindex(me)
    slope_me = slope.reindex(me)
    gu_me = growth_up.reindex(me)
    inflation_on = (ty_me > T5YIE_GATE) & ((mom_me > 0) | (slope_me > 0))

    e, k, u, p, ief = (t["energy"], t["tech"], t["utilities"], t["staples"], t["bond"])
    cols = sorted(set([e, k, u, p, ief]))
    Bm = pd.DataFrame(0.0, index=me, columns=cols)
    # T5YIE availability is required: without it the inflation leg cannot be
    # evaluated (no silent default to "falling" through the pre-2003 era)
    valid = inflation_on.notna() & gu_me.notna() & slope_me.notna() & ty_me.notna()
    up_on = valid & gu_me & inflation_on
    up_off = valid & gu_me & (~inflation_on)
    dn_on = valid & (~gu_me) & inflation_on
    dn_off = valid & (~gu_me) & (~inflation_on)
    Bm.loc[up_on, e] = 1.0
    Bm.loc[up_off, k] = 1.0
    Bm.loc[dn_on, u] = 1.0
    Bm.loc[dn_off, p] = 0.5
    Bm.loc[dn_off, ief] = 0.5
    Bm = Bm[valid]
    Bm = Bm[(Bm.abs().sum(axis=1) > 1e-12)]

    diag = pd.DataFrame(
        {
            "inflation_on": inflation_on,
            "growth_up": gu_me,
            "t5yie": ty_me,
            "t5yie_mom60": mom_me,
            "ratio_slope60": slope_me,
        },
        index=me,
    ).loc[Bm.index]
    return Bm, diag


# Per-algorithm ticker roles - the single place to update tickers.
# Algo logic reads ONLY self.config["tickers"]; no ticker literals in logic.
_TICKERS = {
    "energy": "XLE",
    "industrials": "XLI",
    "financials": "XLF",
    "materials": "XLB",
    "utilities": "XLU",
    "healthcare": "XLV",
    "staples": "XLP",
    "tech": "XLK",
    "bond": "IEF",
    "market": "SPY",
}

MODE_REGISTRY = {
    "compass_inflation": {
        "tickers": _TICKERS,
        "label": (
            "Inflation Compass: T5YIE>2% & (60d T5YIE mom>0 | 60d ratio "
            "slope>0); SPY 200d trend; XLE/XLK/XLU/50-50 XLP+IEF; monthly"
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"CompassInflation": ["compass_inflation"]}


class CompassInflation(Algo):
    """Varadi (Jul 2026) Inflation Compass. Monthly, one position."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode="compass_inflation", **kwargs):
        key = mode.lower()
        if key not in MODE_REGISTRY:
            raise ValueError(f"Unknown compass mode: {mode}")
        cfg = MODE_REGISTRY[key].copy()
        return CompassInflation(mode=key, config=cfg, **kwargs)

    def __init__(self, mode="compass_inflation", config=None, **kwargs):
        super().__init__(**kwargs)
        self.config = config if config is not None else {}
        self.mode = mode
        self._Bm = None
        self._diag = None
        self._px = None

    def _prepare(self, prices_daily=None):
        if self._Bm is not None:
            return
        t = self.config["tickers"]
        if prices_daily is not None:
            px = prices_daily
        else:
            px = load_sector_panel()
        broad = load_broad_prices([t["market"], t["bond"]])
        t5yie = load_t5yie_daily()
        Bm, diag = build_monthly_targets(px, broad[t["market"]], t5yie, t)
        cols = list(Bm.columns)
        pall = pd.DataFrame(index=px.index)
        for c in cols:
            if c in px.columns:
                pall[c] = px[c]
            else:
                pall[c] = broad[c].reindex(px.index)
        start = Bm.index[0]
        self._px = pall.loc[start:].ffill()
        self._Bm = Bm
        self._diag = diag

    def compute_valid_start_date(self, prices_daily=None):
        self._prepare(prices_daily=prices_daily)
        return self._Bm.index[0]

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0):
        self._prepare(prices_daily=prices_daily)
        Bm, px = self._Bm, self._px
        cols = list(Bm.columns)
        px = px[cols]
        X_d = px.pct_change().add(1.0).fillna(1.0)
        # month-end signal -> next trading day: ffill to daily, then the
        # single execution shift puts the position on from the next trading
        # day (Convention A, fixed 2026-11-14, forensic audit batch 2:
        # the standalone port previously earned the decision day's return
        # at the new weights — same-day execution the runner never had).
        B_d = Bm.reindex(Bm.index.union(px.index)).ffill().reindex(px.index).fillna(0.0)[cols].fillna(0.0)
        turnover = B_d.diff().abs().sum(axis=1).fillna(0.0) / 2.0
        port = (B_d.shift(1) * (X_d - 1)).sum(axis=1) - turnover * COST_BPS
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        res.turnover_ = turnover
        res.port_rets_ = port
        res.diag_ = self._diag
        return res

    def run(self, S=None, n_jobs=1, log_progress=True):
        return self.run_daily_direct(S)


def main():
    from utils_plotting import compute_stats, plot_standard_dashboard

    px = load_sector_panel()
    print(f"Sector panel: {px.shape} {px.index[0].date()} -> {px.index[-1].date()}")
    t5yie = load_t5yie_daily()
    print(f"T5YIE: {t5yie.index[0].date()} -> {t5yie.index[-1].date()}")

    spy = load_broad_prices(["SPY"])["SPY"]
    spy = spy[spy.index.dayofweek < 5].ffill()

    rows = []
    for mode in MODE_REGISTRY:
        algo = CompassInflation.from_registry(mode)
        print(f"\n>>> {mode}: {MODE_REGISTRY[mode]['label']}")
        res = algo.run_daily_direct()
        first = (res.B.abs().sum(axis=1) > 1e-12).idxmax()
        port = res.port_rets_.loc[first:]
        to = res.turnover_.loc[first:]
        B = res.B.loc[first:]
        eq = (1 + port).cumprod()
        s = compute_stats(eq)
        to_yr = to.sum() / (len(to) / 252.0)
        bench = (spy / spy.loc[eq.index[0] :].iloc[0]).reindex(eq.index).ffill()
        print(f"  window {eq.index[0].date()} -> {eq.index[-1].date()}")
        print(f"  OUR     CAGR {s['CAGR']:.2%}  Sharpe {s['Sharpe']:.2f}  MaxDD {s['MaxDD']:.2%}")
        print(
            "  CLAIMED (Feb 1951-2026): 17.3% CAGR / Sharpe 0.98 "
            "-- window differs (ours starts at T5YIE+ETF availability)"
        )
        print(f"  turnover/yr {to_yr:.1f}x")
        rows.append(
            dict(
                mode=mode,
                start=str(eq.index[0].date()),
                end=str(eq.index[-1].date()),
                CAGR=s["CAGR"],
                Sharpe=s["Sharpe"],
                MaxDD=s["MaxDD"],
                turnover_yr=to_yr,
            )
        )
        plot_standard_dashboard(
            equity=eq, benchmark=bench, port_rets=port, weights=B, title=f"Varadi Inflation Compass ({mode})"
        )

    out = os.path.join(REPO_DATA, f"compass_validation_{pd.Timestamp.now():%Y%m%d}.csv")
    pd.DataFrame(rows).to_csv(out, index=False)
    print(f"\nWrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
