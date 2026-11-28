#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper/site: David Varadi (2025), "Growth and Inflation Sector Timing"
    via AllocateSmartly
  - URL: https://allocatesmartly.com/david-varadis-growth-and-inflation-sector-timing-a-wildcard-strategy/ (verified live)
  - Status: fully specified (survey verdict)
  - What we implemented: 2x2 regime. Growth = SPY above/below 200-day SMA.
    Inflation = Sector-Implied Expected Inflation = (inflation-beta+ basket)
    / (inflation-beta- basket); rising = ratio above its 60-day MA. One
    sector held: XLE (growth-up / inflation-rising), XLK (up / falling),
    XLU (down / rising), 50/50 XLP+IEF (down / falling). Daily evaluation,
    next-trading-day execution, 2bps on turnover.
  - Our deviations: the rising/falling trigger on the ratio (60-day MA
    crossover) is OUR implementation of Varadi's "inflation expectation
    up/down" (his exact trigger is undisclosed); costs 2bps vs the
    article's 0.1%-per-trade friction assumption. Turnover: the tracked
    version was turnover-reduced in collaboration with Varadi (<6
    changes/yr); his ORIGINAL traded much more frequently (per the
    article's geek note) - ours implements the original daily-evaluation
    spirit, so higher turnover is faithful, not a bug.
  - Validation (2026-10-11, daily, 2bps): varadi_growth_inflation
    1999-12-23 -> 2026-10-09: 10.00% CAGR / 0.50 Sharpe / -50.62% MaxDD;
    23.9 regime changes/yr (tracked version claims <6; Varadi's original
    traded much more frequently per the article's geek note).
  - FORENSIC VERDICT (2026-10-11): fixed baskets VALIDATED against the
    AllocateSmartly article (live page + PDF mirror,
    tradingstrategy-ai/docs): positive-beta = Energy / Industrials /
    Financials / Materials, negative-beta = Utilities / Health Care /
    Staples - stated as Varadi's empirical finding (fixed membership,
    not a ranking). Our implementation matches the ORIGINAL (disclosed)
    variant: daily regime evaluation, 2x2 quadrants, fixed baskets. It
    does NOT replicate the AS-tracked turnover-reduced variant, whose
    mechanism is undisclosed (geek note only says Varadi "worked with
    us to reduce turnover"). Turnover forensics (independent re-run):
    inflation leg flips 16.9/yr vs growth leg 6.6/yr - the ratio-vs-MA
    crossover is the flicker source; hysteresis (<=3% band) bottoms at
    10.7/yr, longer ratio MAs (120/200d) at 18.8/yr, min-hold/
    confirmation can approach 6/yr but NO such mechanism is hinted
    anywhere in the article - implementing one would be invention, not
    replication. The <6/yr figure therefore benchmarks a different,
    undisclosed variant; against the disclosed original rule (which the
    article itself says "exhibited very high turnover"), our ~24/yr is
    faithful, not a failure.

Varadi Growth/Inflation Sector Timing (2025)
=============================================
Lineage: Conover et al. (2008) monetary-conditions rotation with a
market-implied inflation read instead of the Fed-funds read.

Rules (survey #24):
  - Growth regime: SPY above its 200-day trend -> growth-up, else down.
  - Inflation regime: Sector-Implied Expected Inflation rising/falling.
  - Holdings: XLE (up/rising), XLK (up/falling), XLU (down/rising),
    50/50 XLP+IEF (down/falling). Daily eval; <6 changes/yr claimed.

Survey headline (from 1991, net): wildcard - 24% EOM drawdown in 2025,
+39% YTD at writing; no beat vs S&P 500 since 2008; corr to SPX 0.60.

Modes:
  varadi_growth_inflation - the 2x2 regime rule (daily)

ALGORITHM INTUITION:
  The bet is that the macro regime that matters for sector leadership is
  2-dimensional (growth x inflation) and that both dimensions are readable
  from market prices in real time: growth from the broad market's own
  trend, inflation from which sectors are behaving like inflation hedges.
  Energy wins when growth is on and inflation is rising; tech wins in
  disinflationary growth; utilities win in stagflation; staples+bonds win
  when both are off. Holding exactly one "regime winner" concentrates the
  bet instead of diversifying across it.

WHEN IT WORKS / WHEN IT DOESN'T:
  Works: sustained, unambiguous macro regimes - 2021-22 (XLE leg),
  long disinflationary expansions (XLK leg). Doesn't work: choppy
  regime flickers where the daily signal whipsaws between quadrants;
  the 2025 episode in the survey (-24% EOM drawdown) is the cautionary
  case - a concentrated single-sector portfolio has single-sector risk.
  The 60-day MA trigger on the ratio is the only smoothing; when the
  ratio goes flat the crossover flickers, which is why the original
  (unmodified) strategy traded much more frequently than the tracked
  <6/yr version - turnover is the price of daily regime fidelity.

PAPER-UNIQUE ITEMS:
  SECTOR-IMPLIED EXPECTED INFLATION per the AllocateSmartly article
  (source correction 2026-10-11 - baskets are FIXED, not re-ranked):
    - Inflation-beta+ basket = Energy, Industrials, Financials, Materials
      (XLE/XLI/XLF/XLB); inflation-beta- basket = Utilities, Health Care,
      Staples (XLU/XLV/XLP). The article states these groupings as
      Varadi's empirical finding (sectors with strong positive/negative
      relationship with expected inflation).
    - Ratio_t = mean(P_t/P_{t-252} over beta+ basket) /
                mean(P_t/P_{t-252} over beta- basket), i.e. the relative
      252-day performance of the inflation-sensitive basket vs the
      inflation-insensitive basket, rebased every day (no fixed base
      date, no lookahead).
    - Inflation "rising" = Ratio_t above its trailing 60-day moving
      average; else "falling". [OUR IMPLEMENTATION of "inflation
      expectation up/down" - Varadi's exact trigger is undisclosed.]
  Growth: SPY close > 200-day SMA (min 200 obs) - "the current trend of
  the S&P 500" per the article. Daily signal evaluation per the article
  ("at the close of each trading day... buys the relevant ETF at the
  close"); execution is next-trading-day (weights decided at close t
  apply from day t+1, approximated close-to-close). 2bps on turnover
  (article assumes 0.1% per trade / 0.2% round trip - we keep the house
  2bps; deviation documented).
  TURNOVER NOTE: the article's geek note says the TRACKED version was
  modified with Varadi to reduce turnover (<6 changes/yr) while "Varadi's
  original traded much more frequently". Our daily-evaluation build
  follows the original; expect materially higher turnover - report the
  measured changes/yr honestly against the <6 claim.

DRAWDOWN ANATOMY:
  [observed 2026-10-11 validation, 1999-12-23 -> 2026-10-09, 2bps]
  - Episode: Mar 2000 -> Jul 2002, -50.62%, recovered Nov 2004 (4.7y)
    Cause: tech bust. Held mostly XLU (37% of episode) / XLK (15%).
    Mechanism: single-sector concentration + daily regime flicker - the
    strategy held XLK into the bust and XLU (also fell ~50%) in the
    growth-down quadrant; the inflation leg flipped 17.6x/yr, churning
    through quadrants instead of sitting out.
    Lesson: daily regime fidelity is expensive in grinding bears; a
    concentrated sector portfolio inherits the worst sector drawdown.
  - Episode: Oct 2018 -> Oct 2020, -41.88%, recovered Jun 2021
    Cause: COVID demand shock. Held XLE 45% / XLK 31%.
    Mechanism: inflation-on held XLE into the March 2020 oil collapse
    (-55% XLE); energy is the wrong quadrant in a demand collapse, and
    the ratio-vs-MA trigger lagged the turn.
    Lesson: the sector-implied inflation read is procyclical - it reads
    "rising" from energy strength that a demand shock then annihilates.
  - Episode: Dec 2021 -> Jun 2022, -33.66%, recovered Jan 2024
    Cause: 2022 rate shock. Held XLK 37% / XLP+IEF 24%+24%.
    Mechanism: growth stayed "up" (SPY vs 200d lagged) so the strategy
    held XLK into the tech drawdown; the defensive quadrant's IEF leg
    fell with bonds (-25% peak-to-trough), so "down/falling" wasn't
    defensive that year.
    Lesson: in a rate-driven bear both the growth leg (late signal) and
    the bond leg (duration) fail simultaneously.

WHERE TO FIND RESULTS:
  - Paper map: ~/workspace/sector_build/map_rows_D.csv (coordinator merges
    into data/paper_algorithm_map.csv)
  - Strategy-specific validation: data/varadi_validation_YYYYMMDD.csv
    (written by main())
  - Inputs: data/sector_etf_prices_11.parquet,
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

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": [
        "IEF",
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
    "parquet": ["sector_etf_prices_11.parquet"],
    "csv": [],
}

REPO_DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
PANEL_11 = os.path.join(REPO_DATA, "sector_etf_prices_11.parquet")
# --- signal parameters (documented in PAPER-UNIQUE ITEMS) ---
PERF_LB = 252  # rebasing window for the basket ratio
RATIO_MA = 60  # MA length for rising/falling classification
TREND_LB = 200  # SPY trend window (days)
COST_BPS = 0.0002  # 2bps on turnover

# Sector roles used by the inflation-beta universe (module-level universe,
# not per-mode roles; the held positions come from the tickers dict).
SECTOR_ROLES = [
    "materials",
    "comm",
    "energy",
    "financials",
    "industrials",
    "tech",
    "staples",
    "utilities",
    "healthcare",
    "discretionary",
    "realestate",
]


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
    if not os.path.exists(PANEL_11):
        raise FileNotFoundError(f"Missing {PANEL_11}")
    return pd.read_parquet(PANEL_11).sort_index()


# ============================================================
# SIGNAL BUILDER (daily target weights)
# ============================================================
def build_daily_targets(px_sectors, spy, tickers):
    """Daily 2x2 regime -> target weights. Index = trading days.

    Returns (W, diag) where W is the target-weight frame (decided at each
    day's close) and diag carries regime diagnostics.
    """
    sectors = [tickers[r] for r in SECTOR_ROLES]
    px = px_sectors[sectors].copy()

    # --- growth regime: SPY vs 200-day SMA ---
    spy = spy.reindex(px.index).ffill()
    trend = spy.rolling(TREND_LB, min_periods=TREND_LB).mean()
    growth_up = spy > trend

    # --- inflation-beta baskets: FIXED portfolios per the AllocateSmartly
    # article (source correction 2026-10-11): positive-beta = Energy,
    # Industrials, Financials, Materials; negative-beta = Utilities,
    # Health Care, Staples. (NOT re-ranked by trailing beta.)
    POS_ROLES = ["energy", "industrials", "financials", "materials"]
    NEG_ROLES = ["utilities", "healthcare", "staples"]
    pos = [tickers[r] for r in POS_ROLES]
    neg = [tickers[r] for r in NEG_ROLES]

    # --- basket ratio: mean 252d gross return of beta+ basket / beta- ---
    # (rebased every day; no fixed base date, no lookahead)
    gross = px / px.shift(PERF_LB)
    ratio = gross[pos].mean(axis=1) / gross[neg].mean(axis=1).replace(0, np.nan)
    ratio_ma = ratio.rolling(RATIO_MA, min_periods=RATIO_MA).mean()
    rising = ratio > ratio_ma

    # --- 2x2 -> position ---
    e, k, u, p, ief = (tickers["energy"], tickers["tech"], tickers["utilities"], tickers["staples"], tickers["bond"])
    cols = sorted(set([e, k, u, p, ief]))
    W = pd.DataFrame(0.0, index=px.index, columns=cols)
    valid = growth_up.notna() & rising.notna() & ratio.notna()
    up_rise = valid & growth_up & rising
    up_fall = valid & growth_up & (~rising)
    dn_rise = valid & (~growth_up) & rising
    dn_fall = valid & (~growth_up) & (~rising)
    W.loc[up_rise, e] = 1.0
    W.loc[up_fall, k] = 1.0
    W.loc[dn_rise, u] = 1.0
    W.loc[dn_fall, p] = 0.5
    W.loc[dn_fall, ief] = 0.5
    W = W[valid]

    diag = pd.DataFrame({"growth_up": growth_up, "rising": rising, "ratio": ratio}, index=px.index).loc[valid]
    return W, diag


# Per-algorithm ticker roles - the single place to update tickers.
# Algo logic reads ONLY self.config["tickers"]; no ticker literals in logic.
_TICKERS = {
    "materials": "XLB",
    "comm": "XLC",
    "energy": "XLE",
    "financials": "XLF",
    "industrials": "XLI",
    "tech": "XLK",
    "staples": "XLP",
    "utilities": "XLU",
    "healthcare": "XLV",
    "discretionary": "XLY",
    "realestate": "XLRE",
    "bond": "IEF",
    "market": "SPY",
}

MODE_REGISTRY = {
    "varadi_growth_inflation": {
        "tickers": _TICKERS,
        "label": (
            "Varadi 2x2 growth/inflation sector timing: SPY 200d trend x "
            "sector-implied expected inflation; XLE/XLK/XLU/50-50 XLP+IEF; daily"
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"VaradiGrowthInflation": ["varadi_growth_inflation"]}


class VaradiGrowthInflation(Algo):
    """Varadi (2025) Growth/Inflation Sector Timing. Daily evaluation."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode="varadi_growth_inflation", **kwargs):
        key = mode.lower()
        if key not in MODE_REGISTRY:
            raise ValueError(f"Unknown varadi mode: {mode}")
        cfg = MODE_REGISTRY[key].copy()
        return VaradiGrowthInflation(mode=key, config=cfg, **kwargs)

    def __init__(self, mode="varadi_growth_inflation", config=None, **kwargs):
        super().__init__(**kwargs)
        self.config = config if config is not None else {}
        self.mode = mode
        self._W = None
        self._diag = None
        self._px = None

    def _prepare(self, prices_daily=None):
        if self._W is not None:
            return
        tickers = self.config["tickers"]
        if prices_daily is not None:
            px = prices_daily
        else:
            px = load_sector_panel()
        broad = load_broad_prices([tickers["market"], tickers["bond"]])
        W, diag = build_daily_targets(px, broad[tickers["market"]], tickers)
        # price frame for held assets: sectors from the panel, bond from
        # broad-market download (IEF is not in the sector panel)
        cols = list(W.columns)
        pall = pd.DataFrame(index=W.index)
        for c in cols:
            if c in px.columns:
                pall[c] = px[c].reindex(W.index)
            else:
                pall[c] = broad[c].reindex(W.index)
        self._px = pall.ffill()
        self._W = W
        self._diag = diag

    def compute_valid_start_date(self, prices_daily=None):
        self._prepare(prices_daily=prices_daily)
        return self._W.index[0]

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0):
        self._prepare(prices_daily=prices_daily)
        W, px = self._W, self._px
        cols = list(W.columns)
        px = px.loc[W.index[0] :, cols]
        W = W.loc[px.index]
        X_d = px.pct_change().add(1.0).fillna(1.0)
        # Convention A: B_d[t] = decision at t (W is decided at each day's
        # close); the runner's B.shift(1) applies the one-day execution
        # lag. (Fixed Oct 13 2026: was pre-shifted, which the runner then
        # shifted a second day.)
        B_d = W.fillna(0.0)
        B_exec = B_d.shift(1).fillna(0.0)
        turnover = B_exec.diff().abs().sum(axis=1).fillna(0.0) / 2.0
        port = (B_exec * (X_d - 1)).sum(axis=1) - turnover * COST_BPS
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

    spy = load_broad_prices(["SPY"])["SPY"]
    spy = spy[spy.index.dayofweek < 5].ffill()

    rows = []
    for mode in MODE_REGISTRY:
        algo = VaradiGrowthInflation.from_registry(mode)
        print(f"\n>>> {mode}: {MODE_REGISTRY[mode]['label']}")
        res = algo.run_daily_direct()
        first = (res.B.abs().sum(axis=1) > 1e-12).idxmax()
        port = res.port_rets_.loc[first:]
        to = res.turnover_.loc[first:]
        B = res.B.loc[first:]
        eq = (1 + port).cumprod()
        s = compute_stats(eq)
        # regime-change frequency (paper claims <6/yr for the tracked,
        # turnover-reduced version; original traded much more frequently)
        pos = B.replace(0, np.nan).apply(lambda r: tuple(sorted(r.dropna().index)), axis=1)
        changes = (pos != pos.shift(1)).sum()
        # flip attribution: which leg drives the changes?
        dg = res.diag_.reindex(B.index)
        g_flips = (dg["growth_up"] != dg["growth_up"].shift(1)).sum()
        i_flips = (dg["rising"] != dg["rising"].shift(1)).sum()
        yrs = (eq.index[-1] - eq.index[0]).days / 365.25
        to_yr = to.sum() / (len(to) / 252.0)
        bench = (spy / spy.loc[eq.index[0] :].iloc[0]).reindex(eq.index).ffill()
        print(f"  window {eq.index[0].date()} -> {eq.index[-1].date()}")
        print(f"  OUR   CAGR {s['CAGR']:.2%}  Sharpe {s['Sharpe']:.2f}  MaxDD {s['MaxDD']:.2%}")
        print(
            "  CLAIMED (survey, from 1991 net): wildcard; -24% EOM DD in 2025; "
            "+39% YTD at writing; no beat vs SPX since 2008"
        )
        print(f"  regime changes/yr {changes / yrs:.1f} (tracked version: <6; original traded much more frequently)")
        print(
            f"  flip attribution/yr: growth leg {g_flips / yrs:.1f}, "
            f"inflation leg {i_flips / yrs:.1f}  turnover/yr {to_yr:.1f}x"
        )
        rows.append(
            dict(
                mode=mode,
                start=str(eq.index[0].date()),
                end=str(eq.index[-1].date()),
                CAGR=s["CAGR"],
                Sharpe=s["Sharpe"],
                MaxDD=s["MaxDD"],
                changes_per_yr=changes / yrs,
                growth_flips_per_yr=g_flips / yrs,
                infl_flips_per_yr=i_flips / yrs,
                turnover_yr=to_yr,
            )
        )
        plot_standard_dashboard(
            equity=eq, benchmark=bench, port_rets=port, weights=B, title=f"Varadi Growth-Inflation Timing ({mode})"
        )

    out = os.path.join(REPO_DATA, f"varadi_validation_{pd.Timestamp.now():%Y%m%d}.csv")
    pd.DataFrame(rows).to_csv(out, index=False)
    print(f"\nWrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
