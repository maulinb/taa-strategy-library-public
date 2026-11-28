#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Lazy Man's Momentum Strategy (LMMS) — Javier Estrada, Oct 2025
(IESE Business School; published Financial Economics Letters 2026).

SOURCE:
  - Paper/site: Javier Estrada, "The Lazy Man's Momentum Strategy",
    Oct 2025 (working paper); Financial Economics Letters 2026, 5(1).
    URL: https://blog.iese.edu/jestrada/files/2026/02/LMMS.pdf
  - Status: verified (rules + numbers read directly from the paper).
  - What we implemented: at the end of June and end of December each
    year, rank developed-market countries by their 6-month total return;
    long-only portfolio = equal-weighted top half (n//2) of countries
    ("Winners"); hold 6 months; rebalance semi-annually. Long-short mode
    = long Winners / short Losers (bottom half), dollar-neutral. Lazier
    mode = same ranking but rebalanced once a year (end of June only),
    held 12 months. Country = iShares single-country ETF (paper's
    Exhibit A2 tickers; USA = SPY; Portugal has no ETF and is excluded).
    Countries enter the sample when their ETF data starts (PIT).
  - Our deviations: paper uses MSCI country total-return indexes from
    Dec/1969 (17->23 countries) through Dec/2024; we use liquid ETF
    proxies from inception (~1996->2026, 22 countries, no Portugal).
    Formation window is calendar 6 months on month-end closes, matching
    the paper. Weights drift buy-and-hold between rebalances. If fewer
    than 4 countries have 6+ months of data at a rebalance date, the
    portfolio sits in cash (paper never hit this; it always had >=17).
    Cash earns 0%.
  - Validation: paper (MSCI, Jun/1970->Dec/2024): Winners AGM 13.09%,
    ASD 16.88%, TV $81,600 per $100 vs World 10.34% / 14.80% /
    $21,320; WML long-short AGM 3.46%, ASD 8.99%, AM 0.32%/mo;
    Lazier AGM 12.28%, ASD 17.37%. OUR ETF replication (1996-12->
    2026-10, 22 country ETFs): long-only 8.47% CAGR / 0.51 Sharpe /
    -63.69% MaxDD; long-short 1.32% / 0.20 / -34.39%; lazier 7.34% /
    0.45 / -62.46%. Common window 2001-08->2026-10 vs EFA: 7.94% /
    0.48 vs 6.38% / 0.40 — beats the World benchmark by +1.56pp with
    lower vol, same direction as the paper's +2.75pp; lazier < LMMS
    matches the paper's ranking. Window/universe-proxy gaps expected.

ALGORITHM INTUITION:
  Country-level momentum: economies and their equity markets trend for
  many months at a time. Ranking countries twice a year on 6-month
  returns and holding the top half captures persistent leadership while
  rebalancing so rarely that turnover costs are trivial — momentum for
  people who don't want to trade. The country lens diversifies away
  single-stock noise.

WHEN IT WORKS:
  Sustained multi-quarter divergences across developed markets (e.g.
  US/tech-led years, Japan 2023-24, European value runs). Persistent
  leadership lets the 6-month formation pick winners that keep winning.

WHEN IT DOESN'T:
  Synchronized global selloffs where every country falls (ranking is
  relative; the long-only portfolio holds the "least bad" fallers and
  loses anyway). Sharp V-reversals at rebalance dates (Dec 2018, Mar
  2020): the portfolio buys what just worked right before the turn.

PAPER-UNIQUE ITEMS:
  - Semi-annual rebalancing (end of June / end of December) — the
    "lazy" core; Vanguard-cited as a reasonable cost/risk balance.
  - Formation on exactly 6 months of past returns (not 12); omitting
    the most recent month does NOT help here (paper Exhibit 2, Panel B).
  - Small portfolios: top half of ~20 country indexes (8-11 names),
    equal-weighted — no stock-level data needed.
  - Lazier variant (annual rebalance) is strictly worse: 12.28% vs
    13.09% AGM, higher vol, lower terminal wealth.

DRAWDOWN ANATOMY:
  Paper does not report MaxDD; needs review. Mechanism: long-only
  Winners is ~87% correlated to the World benchmark (Rho 0.87) with
  higher vol (16.9% vs 14.8%), so it rides equity drawdowns (2008,
  2020, 2022) with modest amplification; the long-short WML is nearly
  uncorrelated to the market (Rho -0.06) but carries 9% vol of its own.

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

from dataclasses import dataclass
from typing import Dict, List

import numpy as np
import pandas as pd

from algo import Algo

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": [
        "EDEN",
        "EFA",
        "EFNL",
        "EIRL",
        "EIS",
        "ENOR",
        "ENZL",
        "EWA",
        "EWC",
        "EWD",
        "EWG",
        "EWH",
        "EWI",
        "EWJ",
        "EWK",
        "EWL",
        "EWN",
        "EWO",
        "EWP",
        "EWQ",
        "EWS",
        "EWU",
        "SPY",
    ],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# Paper Exhibit A2 tickers (Portugal has no ETF -> excluded).
LMMS_UNIVERSE = [
    "EWA",
    "EWO",
    "EWK",
    "EWC",
    "EDEN",
    "EFNL",
    "EWQ",
    "EWG",
    "EWH",
    "EIRL",
    "EIS",
    "EWI",
    "EWJ",
    "EWN",
    "ENZL",
    "ENOR",
    "EWS",
    "EWP",
    "EWD",
    "EWL",
    "EWU",
    "SPY",  # USA via SPY (paper uses IVV)
]


# ============================================================
# LMMS MODE REGISTRY
# ============================================================
LMMS_MODE_REGISTRY: Dict[str, Dict] = {
    "lmms_longonly": {
        "label": "LMMS Long-Only Winners",
        "tickers": {"universe": LMMS_UNIVERSE, "benchmark": "EFA"},
        "rebalance_months": (6, 12),
        "long_short": False,
    },
    "lmms_longshort": {
        "label": "LMMS Long-Short (Winners - Losers)",
        "tickers": {"universe": LMMS_UNIVERSE, "benchmark": "EFA"},
        "rebalance_months": (6, 12),
        "long_short": True,
    },
    "lmms_lazier": {
        "label": "LMMS Lazier (annual rebalance)",
        "tickers": {"universe": LMMS_UNIVERSE, "benchmark": "EFA"},
        "rebalance_months": (6,),
        "long_short": False,
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"LazyMomentum": ["lmms_longonly", "lmms_longshort", "lmms_lazier"]}


@dataclass
class LMMSResults:
    B: pd.DataFrame  # daily weights (applied t -> t+1 via shift in runner)
    X: pd.DataFrame  # gross returns
    equity: pd.Series


class LazyMomentum(Algo):
    """Estrada (2025) Lazy Man's Momentum Strategy on country ETFs."""

    MIN_COUNTRIES = 4  # below this, sit in cash (paper never had <17)

    def __init__(self, tickers=None, rebalance_months=(6, 12), long_short=False, name="LMMS", **kwargs):
        super().__init__(min_history_days=200, **kwargs)
        cfg = LMMS_MODE_REGISTRY["lmms_longonly"]
        roles = dict(tickers or cfg["tickers"])
        self.universe: List[str] = list(roles["universe"])
        self.rebalance_months = tuple(rebalance_months)
        self.long_short = bool(long_short)
        self.name = name

    @classmethod
    def from_registry(cls, mode: str, **kwargs) -> "LazyMomentum":
        key = mode.lower()
        if key not in LMMS_MODE_REGISTRY:
            raise ValueError(f"Unknown LMMS registry mode: {mode}")
        cfg = LMMS_MODE_REGISTRY[key].copy()
        label = cfg.pop("label")
        tickers = kwargs.pop("tickers", cfg.pop("tickers"))
        return cls(tickers=tickers, name=label, **cfg, **kwargs)

    def required_tickers(self) -> List[str]:
        return list(self.universe)

    def _formation_dates(self, me_idx: pd.DatetimeIndex) -> List[pd.Timestamp]:
        return [d for d in me_idx if d.month in self.rebalance_months]

    def run(self, price_df: pd.DataFrame) -> LMMSResults:
        cols = [t for t in self.universe if t in price_df.columns]
        prices = price_df[cols].sort_index()
        prices = prices[~prices.index.duplicated(keep="first")]
        prices = prices.replace(0, np.nan).ffill()

        # Month-end closes (last TRADING day of month); 6-month formation return = P[t]/P[t-6m] - 1.
        # NB: resample('ME').last() drops months ending on weekends/holidays;
        # groupby(to_period) keeps the last trading day of every month.
        _valid = prices[prices.notna().any(axis=1)]
        me = _valid.loc[_valid.groupby(_valid.index.to_period("M")).tail(1).index]
        rets6 = me / me.shift(6) - 1.0
        me_dates = me.index.intersection(prices.index)
        form_dates = self._formation_dates(me_dates)

        # --- fixed-share bookkeeping (buy-and-hold drift between rebalances) ---
        # Long-only: one share book; long-short: separate long/short books
        # so each side compounds its own P&L and the LS return is the
        # zero-cost winners-minus-losers series (paper's WML).
        sh_long = pd.DataFrame(0.0, index=prices.index, columns=cols)
        sh_short = pd.DataFrame(0.0, index=prices.index, columns=cols)
        s_long = pd.Series(0.0, index=cols)
        s_short = pd.Series(0.0, index=cols)
        first_form = None
        for t in form_dates:
            hist = me.loc[:t]
            # eligible: 6+ months of data at t
            elig = [c for c in cols if hist[c].notna().sum() >= 7 and not pd.isna(rets6.loc[t, c])]
            if len(elig) < self.MIN_COUNTRIES:
                continue
            if first_form is None:
                first_form = t
            ranked = sorted(elig, key=lambda c: rets6.loc[t, c], reverse=True)
            n_win = len(ranked) // 2
            winners = ranked[:n_win]
            losers = ranked[n_win:]
            px_t = prices.loc[t]
            v_long = float((s_long * px_t).sum())
            if not np.isfinite(v_long) or v_long <= 0:
                v_long = 1.0
            s_long = pd.Series(0.0, index=cols)
            for c in winners:
                s_long[c] = (v_long / n_win) / px_t[c]
            if self.long_short:
                v_short = float(-(s_short * px_t).sum())
                if not np.isfinite(v_short) or v_short <= 0:
                    v_short = 1.0
                s_short = pd.Series(0.0, index=cols)
                for c in losers:
                    s_short[c] = -(v_short / len(losers)) / px_t[c]
            sh_long.loc[t:] = s_long.values
            sh_short.loc[t:] = s_short.values

        if first_form is None:
            raise ValueError("LMMS: no valid formation date in data")

        v_long = (sh_long * prices).sum(axis=1).replace(0, np.nan)
        w = sh_long.mul(prices).div(v_long, axis=0).fillna(0.0)
        if self.long_short:
            v_short = (-(sh_short * prices).sum(axis=1)).replace(0, np.nan)
            w = w.add(sh_short.mul(prices).div(v_short, axis=0).fillna(0.0), fill_value=0.0)

        # --- never emit weights before first formation / data ---
        w = w.loc[first_form:]
        prices = prices.loc[first_form:]

        X = prices.pct_change().add(1.0).fillna(1.0)
        port = (w.shift(1) * (X - 1.0)).sum(axis=1)
        equity = (1.0 + port.fillna(0.0)).cumprod()
        return LMMSResults(B=w, X=X, equity=equity)


__all__ = ["LazyMomentum", "LMMS_MODE_REGISTRY", "LMMSResults", "LMMS_UNIVERSE"]

# ============================================================
if __name__ == "__main__":
    for _smoke_mode in LMMS_MODE_REGISTRY:
        _smoke_algo = LazyMomentum.from_registry(_smoke_mode)
        print(f"constructed OK: {_smoke_mode} -> {type(_smoke_algo).__name__}")
