#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Treasury Median Duration Rotation (FinTech 2026, semi-annual, 6-ETF ladder).

SOURCE:
  - Paper/site: Malhotra, Puppala & Pinsky, "Duration Rotation in U.S.
    Treasury Fixed-Income ETFs: Evidence for a 'Median' Strategy,"
    FinTech (MDPI) 2026, 5(2), 29 (published 7 Apr 2026). Open access.
  - URL: https://www.mdpi.com/2674-1032/5/2/29
    (DOI: https://doi.org/10.3390/fintech5020029)
  - Status: verified replication (paper read in full, Oct 13 2026).
  - What we implemented: the paper's base case. Universe = the complete
    iShares Treasury duration ladder (SHV, SHY, IEI, IEF, TLH, TLT).
    Semi-annual rebalance at end-of-June / end-of-December. Rank by total
    return over the prior rebalancing period (one-period lookback, i.e.
    prior 6 months for the base case); split into terciles (top-2
    Winners / middle-2 Median / bottom-2 Losers); hold the middle-2
    equal-weighted (50/50) for the next half-year. Trades at the adjusted
    close on the final trading day of each rebalancing period; no
    formation/holding gap.
  - Our deviations: (1) our run is GROSS of transaction costs; the
    paper's headline numbers are net of a 3.5 bps round-trip cost per
    rebalance event (gross-vs-net gap in the paper: 3 bps CAGR, 0.004
    Sharpe, 6 bps MaxDD -- immaterial). (2) The paper's passive
    benchmark is the Bloomberg U.S. Treasury Total Return Index
    (LUATTRUU), which we do not hold; we report benchmark context from
    the paper's published figures. (3) We validate against the paper's
    full-sample window (Jan 2007 -> end-2025) where our data allow.
  - Validation: Median (paper, net of costs): terminal $199.90 on $100
    invested Jan 2007; CAGR 3.79%; Sharpe 0.606 (rf = 0, deliberate --
    T-bill return is already embedded in bond ETF returns); MaxDD
    -11.6% (2022, on the paper's semi-annual observation grid).
    Benchmark LUATTRUU: $162; 2.17%; 0.494; -14.4%.
    Winners $144 / Losers $142 (winner-chasing loses in Treasuries).
    OURS (gross of costs, Yahoo adjusted closes, validated Oct 13 2026):
    Median terminal $206.87; CAGR 4.01%; Sharpe 0.628 (daily, rf=0);
    MaxDD -11.59% on the semi-annual grid (EXACT match to the paper's
    -11.6%), -13.74% monthly-grid, -15.05% daily-grid (intra-period
    moves are deeper than the paper's observation grid). Winners
    $141.86 (paper $144); Losers $151.43 (paper $142). Rank order and
    magnitudes replicate: Median >> Winners ~= Losers, Median beats the
    Treasury benchmark by ~190 bps/yr. Residual gaps (terminal +3.5%,
    CAGR +22 bps) are within data-vintage tolerance -- the authors'
    own Yahoo-vs-Bloomberg cross-check was within 0.1%/yr -- plus our
    gross-vs-net (+3 bps/yr) and the documented launch-edge adaptation.
    Expanding-window OOS 2012-2025: always-Median CAGR 2.15% vs B&H
    1.20%; Sharpe 0.481 vs 0.272; NW-HAC p = 0.0005; the adaptive rule
    selected Median in 26/27 periods (97%).
  - Relationship to strategy_medianduration.py: that file implements
    the companion monthly 4-bucket (SHV/SHY/IEF/TLT) variant. THIS file
    implements the FinTech 2026 semi-annual 6-ETF spec. Different
    paper spec, different file -- both kept.

ALGORITHM INTUITION:
  Bets that the middle of the Treasury duration curve is the sweet spot
  and that winner-chasing inside the curve is a losing game. Bond
  momentum is weak and mean-reverts within the curve: the top bucket
  tends to give back, the bottom bucket keeps lagging, and the median
  bucket avoids both the rate-risk of the long end (TLT drawdowns) and
  the return-drag of the short end (SHV in rising-rate regimes). It is a
  contrarian-within-trend bet: rank by recent return, then deliberately
  pick the center instead of the top.

WHEN IT WORKS:
  Steady rate regimes where the middle of the curve compounds (the
  2008-2021 low-rate era, where the authors note results are most
  pronounced); calm markets where duration risk is not repriced
  violently, so relative curve-shape positioning pays while level risk
  stays quiet.

WHEN IT DOESN'T:
  Sharp rate shocks (2022: MaxDD -11.6% in-sample and OOS) -- the whole
  curve sells off together and relative duration ranking offers no
  escape; the strategy is always fully invested with no cash leg. Rapid
  curve-regime flips right after a rebalance date lock in the wrong two
  buckets for six months. One-period execution lag costs ~74 bps CAGR
  at semi-annual frequency (paper Table: 3.79% -> 3.05%).

PAPER-UNIQUE ITEMS:
  - One-period lookback: rank on the prior REBALANCING period's total
    return (prior 6 months for semi-annual), not the usual 12-1
    momentum window.
  - Median tercile (ranks 3-4 of 6), not winners -- the paper's core
    claim; Winners ($144) and Losers ($142) both trail Median ($199.90).
  - No formation/holding gap: selection uses the most recent past
    period up to the final trading day of the rebalancing period.
  - December-aligned calendar (end-June / end-December); 12-anchor
    calendar robustness check: Median beats B&H in 10/12 anchors.
  - Sharpe/Sortino computed with risk-free rate = 0 (deliberate: the
    risk-free component is already embedded in Treasury ETF returns).
  - 3.5 bps round-trip transaction cost in headline numbers; break-even
    cost = 145 bps (41x the base case).
  - In-sample NW-HAC p = 0.031 does NOT survive Bonferroni across the
    nine strategy-frequency configs; authors characterize the evidence
    as "strongly suggestive rather than definitive." Block bootstrap:
    88% positive Sharpe difference but 95% CI includes zero.

DRAWDOWN ANATOMY:
  - Episode: 2022, -11.6% (paper's full-sample MaxDD, also the OOS
    window's MaxDD). Cause: rapid Fed hiking cycle -- the worst bond
    bear market in history. Mechanism: the entire Treasury curve sold
    off in level terms; relative duration ranking hedges curve-SHAPE
    risk, not LEVEL risk, and the strategy holds no cash. Recovery: as
    rates stabilized into 2023-24 (terminal wealth still doubled over
    the full sample). Lesson: relative rotation inside an asset class
    cannot dodge a level shock; pair with a level hedge (cash/puts) if
    2022-type drawdowns are unacceptable. [observed, from paper]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename --
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific: none -- see paper map and full library run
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
    "yahoo": ["IEF", "IEI", "SHV", "SHY", "TLH", "TLT"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# The complete iShares Treasury duration ladder (paper: "not a sample
# from a larger universe -- they are the universe").
TREASURY6_UNIVERSE = [
    "SHV",  # 0-1y (1-12 months)
    "SHY",  # 1-3y
    "IEI",  # 3-7y
    "IEF",  # 7-10y
    "TLH",  # 10-20y
    "TLT",  # 20y+
]


# ============================================================
# TREASURY MEDIAN MODE REGISTRY
# ============================================================
TREASURYMEDIAN_MODE_REGISTRY: Dict[str, Dict] = {
    "treasurymedian_median": {
        "label": "Treasury Median (middle-2 of 6, semi-annual) -- paper base case",
        "tickers": {
            "universe": TREASURY6_UNIVERSE,
            "short": "SHV",
            "short_mid": "SHY",
            "mid_short": "IEI",
            "mid": "IEF",
            "mid_long": "TLH",
            "long": "TLT",
        },
        "tercile": "median",
        "rebalance_months": (6, 12),
        "citation": (
            "Malhotra/Puppala/Pinsky 2026 FinTech: semi-annual median-tercile rotation on the 6-ETF Treasury ladder."
        ),
    },
    "treasurymedian_winners": {
        "label": "Treasury Winners (top-2 of 6, semi-annual) -- paper comparison",
        "tickers": {
            "universe": TREASURY6_UNIVERSE,
            "short": "SHV",
            "short_mid": "SHY",
            "mid_short": "IEI",
            "mid": "IEF",
            "mid_long": "TLH",
            "long": "TLT",
        },
        "tercile": "winners",
        "rebalance_months": (6, 12),
        "citation": (
            "Malhotra/Puppala/Pinsky 2026 FinTech: top-2 tercile, paper's winner-chasing comparison ($144 terminal)."
        ),
    },
    "treasurymedian_losers": {
        "label": "Treasury Losers (bottom-2 of 6, semi-annual) -- paper comparison",
        "tickers": {
            "universe": TREASURY6_UNIVERSE,
            "short": "SHV",
            "short_mid": "SHY",
            "mid_short": "IEI",
            "mid": "IEF",
            "mid_long": "TLH",
            "long": "TLT",
        },
        "tercile": "losers",
        "rebalance_months": (6, 12),
        "citation": (
            "Malhotra/Puppala/Pinsky 2026 FinTech: bottom-2 tercile, paper's loser comparison ($142 terminal)."
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"TreasuryMedian": ["treasurymedian_median", "treasurymedian_winners", "treasurymedian_losers"]}


@dataclass
class TreasuryMedianResults:
    B: pd.DataFrame  # daily weights (applied t -> t+1 via shift in runner)
    X: pd.DataFrame  # gross returns
    equity: pd.Series


class TreasuryMedian(Algo):
    """Malhotra/Puppala/Pinsky (2026) median-tercile Treasury rotation."""

    MIN_ETFS = 4  # need at least 4 names to form meaningful terciles

    def __init__(self, tickers=None, tercile="median", rebalance_months=(6, 12), name="TreasuryMedian", **kwargs):
        super().__init__(min_history_days=200, **kwargs)
        cfg = TREASURYMEDIAN_MODE_REGISTRY["treasurymedian_median"]
        roles = dict(tickers or cfg["tickers"])
        self.universe: List[str] = list(roles["universe"])
        self.tercile = str(tercile).lower()
        if self.tercile not in ("median", "winners", "losers"):
            raise ValueError(f"Unknown tercile: {tercile}")
        self.rebalance_months = tuple(rebalance_months)
        self.name = name

    @classmethod
    def from_registry(cls, mode: str, **kwargs) -> "TreasuryMedian":
        key = mode.lower()
        if key not in TREASURYMEDIAN_MODE_REGISTRY:
            raise ValueError(f"Unknown TreasuryMedian registry mode: {mode}")
        cfg = TREASURYMEDIAN_MODE_REGISTRY[key].copy()
        label = cfg.pop("label")
        tickers = kwargs.pop("tickers", cfg.pop("tickers"))
        return cls(tickers=tickers, name=label, **cfg, **kwargs)

    def required_tickers(self) -> List[str]:
        return list(self.universe)

    def _formation_dates(self, prices: pd.DataFrame) -> List[pd.Timestamp]:
        # Last TRADING day of each rebalance month present in the data
        # (paper: trades at the close of the final trading day of each
        # rebalancing period). Using calendar month-end labels directly
        # would silently skip rebalances when month-end falls on a weekend.
        per = prices.index.to_period("M")
        dates = []
        for p in sorted(set(per)):
            if p.month in self.rebalance_months:
                dates.append(prices.index[per == p][-1])
        return dates

    def run(self, price_df: pd.DataFrame) -> TreasuryMedianResults:
        cols = [t for t in self.universe if t in price_df.columns]
        prices = price_df[cols].sort_index()
        prices = prices[~prices.index.duplicated(keep="first")]
        prices = prices.replace(0, np.nan).ffill()

        # Month-end closes; one-period (6-month) formation return = P[t]/P[t-6m]-1.
        # Launch edge (documented adaptation): the four Jan-2007-launched
        # ETFs (SHV/IEI/TLH/TLT) have no pre-2007 history, so for the first
        # formation (Jun 2007) their formation return is measured from
        # their first available price (paper does not specify the
        # launch-edge handling; this is the natural reading of "total
        # return over the prior rebalancing period").
        me = prices[prices.notna().any(axis=1)].resample("ME").last()
        rets6 = me / me.shift(6) - 1.0
        first_valid = {c: prices[c].dropna().index[0] for c in cols}
        form_dates = self._formation_dates(prices)

        def formation_ret(t: pd.Timestamp, c: str) -> float:
            # t = last trading day of the formation month; rank on the
            # calendar month-end grid (values = last trading day's close).
            m_label = t.to_period("M").to_timestamp(how="E").normalize()
            r = rets6.loc[m_label, c] if m_label in rets6.index else np.nan
            if pd.notna(r):
                return float(r)
            hist = me.loc[:m_label, c].dropna()
            # fallback: from first available price; need a reasonable window
            if len(hist) >= 4 and (t - first_valid[c]).days >= 80:
                return float(me.loc[m_label, c] / hist.iloc[0] - 1.0)
            return np.nan

        # --- fixed-share bookkeeping (buy-and-hold drift between rebalances) ---
        sh = pd.DataFrame(0.0, index=prices.index, columns=cols)
        s = pd.Series(0.0, index=cols)
        first_form = None
        for t in form_dates:
            # eligible: 6+ months of data at t (prices are total-return adjusted)
            frets = {c: formation_ret(t, c) for c in cols}
            elig = [c for c in cols if pd.notna(frets[c])]
            if len(elig) < self.MIN_ETFS:
                continue
            if first_form is None:
                first_form = t
            ranked = sorted(elig, key=lambda c: frets[c], reverse=True)
            n = len(ranked) // 3  # tercile size (2 for the full 6-ETF ladder)
            if self.tercile == "winners":
                picks = ranked[:n]
            elif self.tercile == "losers":
                picks = ranked[-n:]
            else:  # median: middle tercile
                picks = ranked[n : 2 * n]
            px_t = prices.loc[t]
            v = float((s * px_t).sum())
            if not np.isfinite(v) or v <= 0:
                v = 1.0
            s = pd.Series(0.0, index=cols)
            for c in picks:
                s[c] = (v / len(picks)) / px_t[c]
            sh.loc[t:] = s.values

        if first_form is None:
            raise ValueError("TreasuryMedian: no valid formation date in data")

        v = (sh * prices).sum(axis=1).replace(0, np.nan)
        w = sh.mul(prices).div(v, axis=0).fillna(0.0)

        # --- never emit weights before first formation / data (no zero-fill) ---
        w = w.loc[first_form:]
        prices = prices.loc[first_form:]

        X = prices.pct_change().add(1.0).fillna(1.0)
        port = (w.shift(1) * (X - 1.0)).sum(axis=1)
        equity = (1.0 + port.fillna(0.0)).cumprod()
        return TreasuryMedianResults(B=w, X=X, equity=equity)


__all__ = ["TreasuryMedian", "TREASURYMEDIAN_MODE_REGISTRY", "TreasuryMedianResults", "TREASURY6_UNIVERSE"]


# ============================================================
if __name__ == "__main__":
    for _smoke_mode in TREASURYMEDIAN_MODE_REGISTRY:
        _smoke_algo = TreasuryMedian.from_registry(_smoke_mode)
        print(f"constructed OK: {_smoke_mode} -> {type(_smoke_algo).__name__}")
