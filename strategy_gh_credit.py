#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Greenwood & Hanson (2013), credit rotation, Review of Financial Studies — OUR ADAPTATION
  - URL: n/a
  - Status: labeled reconstruction
  - What we implemented: Credit-market rotation adapted from Greenwood & Hanson's issuer-quality / credit-cycle logic.
  - Our deviations: Our adaptation of the paper's framework to ETF timing; not a direct replication.
  - Validation: Correct 2008/2020 behavior per Oct 10 notes; 4.00%/0.72

Greenwood & Hanson Credit Rotation (2013, RFS) -- OUR ADAPTATION
=================================================================
Greenwood & Hanson, "Issuer Quality and Corporate Bond Returns,"
Review of Financial Studies (NBER WP 17197).

Paper concept: when the junk share of trailing-12m corporate issuance is
high (credit boom, deteriorating issuer quality), subsequent excess
corporate bond returns are low / often negative -> underweight credit,
rotate to Treasuries. When issuance quality is healthy -> overweight
credit. "A deterioration in issuer quality is a more reliable signal of
credit market overheating than rapid aggregate credit growth."

Published: forecasting result, NOT a packaged backtest -- univariate R^2
  up to 30% at 3-year horizon for excess corporate bond returns.
  There is NO published strategy CAGR/Sharpe/MaxDD to replicate.

OUR implementation (labeled adaptation):
  - Signal proxy: BAML HY OAS spread (FRED BAMLH0A0HYM2). Exact issuance
    data (FISD/Warga) is not available; wide spreads = stress/dislocation,
    tight spreads = healthy issuance environment. This inverts the paper's
    timing slightly (paper: high junk share PREDICTS poor returns; we use
    spread LEVELS vs history as the regime gauge).
  - Monthly month-end signal, applied next month (no lookahead):
      spread > trailing 24m median + 100bps  -> 100% IEF (Treasuries)
      spread < trailing 24m median           -> HYG 60% / LQD 40%
      in between (neutral zone)               -> HYG 30% / LQD 20% / IEF 50%
  - Thresholds (+100bps buffer) are OUR choice, not the paper's.

Modes:
  gh_credit - three-zone credit/Treasury rotation.

ASSUMPTIONS (flagged):
  - A1: HY OAS level-vs-median proxies the paper's issuer-quality signal.
  - A2: +100bps buffer and the three-zone map are our design.
  - A3: FRED series used at month-end (1-day publication lag tolerated).
  - A5: Spliced signal -- BAML HY OAS where available (~2023+; FRED
    restricts its history), Moody's BAA minus 10Y Treasury before that
    (1962+). Both in pct pts; the vs-24m-median regime is self-normalizing.

ALGORITHM INTUITION:
  Bets that bond returns are forecastable from carry (term/credit spreads), trend (bond momentum), or equity-gated regimes (flight-to-safety). Duration is the lever: long duration when conditions favor bonds, short when they don't.

WHEN IT WORKS:
  Clear rate regimes — falling-rate environments (2008, 2019-2020) where long duration pays massively. Equity-hedge variants capture the flight-to-safety bid during equity stress.

WHEN IT DOESN'T:
  Rising-rate shocks (2022) — the worst bond bear market in history broke most bond-timing models that assumed bonds hedge equities. Bond momentum specifically has been in drawdown since the early 2000s per Hoffstein's own caveat.

PAPER-UNIQUE ITEMS:
  No documented deviations — implemented per source spec. Replication status: unmapped.

DRAWDOWN ANATOMY:
  - Episode: 2022: -15% to -30% (worst bond bear market in history)
    Cause: regime change
    Mechanism: Models trained on 40 years of falling rates had no precedent for rapid hiking. Duration — normally the return engine — became the loss engine. Bond momentum's post-2000 drawdown (per Hoffstein) deepened.
    Recovery: Multi-year; dependent on rate cycle.
    Lesson: Bond-timing models carry 40 years of falling-rate bias. Stress-test against rising-rate regimes explicitly; the 2022 episode broke assumptions baked into most calibrations.
    [observed 2022]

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

import os

import numpy as np
import pandas as pd

from algo import Algo
from trading_calendar import month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "HYG", "IEF", "LQD", "SHY", "SPY", "TLT"],
    "fmp": [],
    "fred": ["BAA", "BAMLH0A0HYM2", "DGS10"],
    "parquet": [],
    "csv": ["fred_cache.csv", "fred_daily_cache.csv"],
}

CITATIONS = {
    "GHCredit": (
        "Greenwood & Hanson (2013), 'Issuer Quality and Corporate "
        "Bond Returns,' Review of Financial Studies. Forecasting "
        "paper; strategy wrapper is our adaptation."
    ),
}

ASSUMPTIONS = [
    "A1: BAML HY OAS (BAMLH0A0HYM2) proxies issuer-quality regime.",
    "A2: +100bps buffer / three-zone allocation are our design.",
    "A3: Month-end FRED value; 1-day publication lag tolerated.",
    "A4: 12m minimum spread history; 24m median expanding before that.",
    "A5: Spliced signal -- HY OAS ~2023+ (FRED restricts history), "
    "Moody's BAA minus 10Y Treasury before (1962+). Self-normalizing "
    "vs-24m-median regime.",
]

ALL_COLS = ["HYG", "LQD", "IEF", "BIL", "SPY", "TLT", "SHY"]
FRED_SID = "BAMLH0A0HYM2"
BUFFER_BPS = 100  # our choice

GH_MODE_REGISTRY = {
    "gh_credit": {
        # Per-algorithm ticker roles — logic reads tickers ONLY via
        # self.config["tickers"]; ALL_COLS below stays the download universe.
        "tickers": {
            "hy": "HYG",  # high-yield credit leg
            "ig": "LQD",  # investment-grade credit leg
            "treasury": "IEF",  # defensive Treasury leg
        },
        "label": "G&H credit rotation (HY OAS vs 24m median)",
        "citation": ("Greenwood & Hanson (2013) concept; thresholds and wrapper are our adaptation."),
    },
}


def _load_hy_spread(idx: pd.DatetimeIndex) -> pd.Series:
    """Credit-spread signal, causal and spliced.

    Primary: BAML HY OAS (BAMLH0A0HYM2, daily) where available (~2023+;
    FRED restricts full history on this series).
    Proxy for longer history: Moody's BAA yield minus 10Y Treasury
    (BAA, DGS10 from the monthly FRED cache, 1962+), ffilled to daily.
    Both are in percentage points; regime logic (vs 24m median) is
    self-normalizing per series. Labeled A5.
    """
    base_dir = os.path.dirname(os.path.abspath(__file__))
    # --- HY OAS (daily cache) ---
    hy = None
    cache = os.path.join(base_dir, "data", "fred_daily_cache.csv")
    try:
        if os.path.exists(cache):
            c = pd.read_csv(cache, index_col=0, parse_dates=True)
            if FRED_SID in c.columns:
                hy = c[FRED_SID].dropna()
    except Exception:
        hy = None
    try:
        import pandas_datareader.data as web

        need_full = hy is None or len(hy) < 200 or (idx[-1] - hy.index[-1]).days > 10 or hy.index[0].year > 1997
        if need_full:
            d = web.DataReader(FRED_SID, "fred", start="1996-01-01")
            full = d[FRED_SID].dropna()
            if hy is not None:
                full = full.combine_first(hy)
            hy = full
            try:
                os.makedirs(os.path.dirname(cache), exist_ok=True)
                c = pd.read_csv(cache, index_col=0, parse_dates=True) if os.path.exists(cache) else pd.DataFrame()
                uidx = c.index.union(hy.index).sort_values()
                c = c.reindex(uidx)
                c[FRED_SID] = hy.reindex(uidx).combine_first(c[FRED_SID] if FRED_SID in c.columns else None)
                c.to_csv(cache)
            except Exception as e:
                print(
                    f"WARNING: gh_credit HY OAS cache write failed ({e}); continuing with in-memory data.", flush=True
                )
    except Exception as e:
        print(f"WARNING: gh_credit FRED HY OAS fetch failed ({e}); falling back to cached/proxy spread.", flush=True)
    # --- BAA-10Y proxy (monthly cache, 1962+) ---
    proxy = None
    mc = os.path.join(base_dir, "data", "fred_cache.csv")
    try:
        m = pd.read_csv(mc, index_col=0, parse_dates=True)
        if "BAA" in m.columns and "DGS10" in m.columns:
            proxy = (m["BAA"] - m["DGS10"]).dropna()
    except Exception:
        proxy = None
    # --- splice: HY OAS preferred, proxy fills earlier history ---
    if hy is not None and len(hy):
        sig_daily = hy.reindex(idx).ffill()
    else:
        sig_daily = pd.Series(np.nan, index=idx)
    if proxy is not None and len(proxy):
        proxy_daily = proxy.reindex(idx, method="ffill")
        sig_daily = sig_daily.combine_first(proxy_daily)
    return sig_daily


class GHCredit(Algo):
    """Credit/Treasury rotation on HY spread regime (G&H adaptation)."""

    PRICE_TYPE = "absolute"

    def __init__(self, mode: str = "gh_credit", config=None, **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        self.config = config if config is not None else {}

    @classmethod
    def from_registry(cls, mode: str = "gh_credit", **kwargs):
        # Explicit GH_MODE_REGISTRY reference for runner association.
        if mode not in GH_MODE_REGISTRY:
            raise ValueError(f"Unknown G&H mode: {mode}")
        cfg = GH_MODE_REGISTRY[mode].copy()
        return cls(mode=mode, config=cfg, **kwargs)

    def _monthly_weights(self, px_m: pd.DataFrame, spread_m: pd.Series) -> pd.DataFrame:
        cols = [c for c in ALL_COLS if c in px_m.columns]
        w = pd.DataFrame(0.0, index=px_m.index, columns=cols)
        tickers = self.config["tickers"]
        hy, ig, treasury = tickers["hy"], tickers["ig"], tickers["treasury"]
        # trailing 24m median, expanding before 24m available
        med24 = spread_m.rolling(24, min_periods=12).median()
        buf = BUFFER_BPS / 100.0  # bps -> percentage points (OAS in %)

        for dt in px_m.index:
            sp = spread_m.loc[dt]
            md = med24.loc[dt]
            if pd.isna(sp) or pd.isna(md):
                continue
            if sp > md + buf:
                if treasury in cols:
                    w.loc[dt, treasury] = 1.0
            elif sp < md:
                if hy in cols:
                    w.loc[dt, hy] = 0.6
                if ig in cols:
                    w.loc[dt, ig] = 0.4
            else:  # neutral zone
                if hy in cols:
                    w.loc[dt, hy] = 0.3
                if ig in cols:
                    w.loc[dt, ig] = 0.2
                if treasury in cols:
                    w.loc[dt, treasury] = 0.5
        # guard: no weights before spread history exists
        first_spread = spread_m.first_valid_index()
        if first_spread is not None:
            w.loc[px_m.index < first_spread] = 0.0
        # require 12m of spread history
        valid = spread_m.notna()
        first_ok = None
        cumsum = valid.cumsum()
        ok_idx = cumsum[cumsum >= 12].index
        if len(ok_idx):
            first_ok = ok_idx[0]
            w.loc[px_m.index < first_ok] = 0.0
        return w

    def weights(self, X: pd.DataFrame, **kwargs) -> pd.DataFrame:
        cols = [c for c in ALL_COLS if c in X.columns]
        px_m = month_end(X[cols], "last")
        spread = _load_hy_spread(X.index)
        # month-end spread, causal (last available daily value)
        spread_m = month_end(spread.dropna(how="all"), "last").reindex(px_m.index).ffill()
        w_m = self._monthly_weights(px_m, spread_m)
        b = w_m.reindex(X.index, method="ffill").fillna(0.0)
        return b[cols]


MODE_REGISTRY = {k: GHCredit for k in GH_MODE_REGISTRY}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"GHCredit": ["gh_credit"]}


def main():
    from data_loader import load_prices_with_fallback
    from utils_plotting import compute_stats

    tickers = list(GH_MODE_REGISTRY["gh_credit"]["tickers"].values()) + ["BIL"]
    prices = load_prices_with_fallback(tickers)
    px = prices[[c for c in tickers if c in prices.columns]].dropna(how="all")
    for mode in GH_MODE_REGISTRY:
        algo = GHCredit.from_registry(mode)
        res = algo.run(px)
        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        eq = (1 + rets).cumprod()
        first = (res.B.sum(axis=1) > 1e-12).idxmax()
        eq = eq.loc[first:]
        s = compute_stats(eq)
        print(
            f"{mode:16s} {first.date()} -> {eq.index[-1].date()}  "
            f"CAGR={s['CAGR']:.2%} Sharpe={s['Sharpe']:.2f} "
            f"MaxDD={s['MaxDD']:.2%}"
        )


if __name__ == "__main__":
    main()
