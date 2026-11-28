#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Absorption Ratio Timing — Kritzman, Li, Page & Rigobon (2011).

SOURCE:
  - Paper: Kritzman, M., Li, Y., Page, S. & Rigobon, R. (2011),
    "Principal Components as a Measure of Systemic Risk," Journal of
    Portfolio Management, 37(4), 112-126.
  - URL: https://doi.org/10.3905/jpm.2011.37.4.112
  - Replication status: FAITHFUL RECONSTRUCTION of the paper's measure
    and its documented market implications. The paper defines the
    absorption ratio and documents that (1) stocks depreciate following
    spikes in the AR, (2) AR rises in advance of market turbulence,
    (3) most global crises coincide with positive AR shifts. It does not
    publish a complete month-by-month trading rule; the standardized-shift
    timing rule below follows the practitioner implementation of the
    paper's findings (documented in open-source replications) and is
    labeled where we choose.
  - What we implemented: monthly absorption ratio = fraction of total
    variance of a multi-asset return panel explained by the top-k
    principal components: AR = sum(top-k eigenvals) / sum(all eigenvals),
    computed on trailing 252-day covariance of [SPY, TLT, GLD, EFA, QQQ,
    IEF] daily returns (k=2; our choice — the paper uses a fixed small
    number of eigenvectors). Signal: standardized shift
    dAR = (AR_21d_avg - AR_252d_avg) / std_252d (our monthly adaptation of
    the 15d/1y practitioner version). dAR > +1 -> 100% defensive;
    dAR < -1 -> 100% equity; else 50/50. Signals at month-end t,
    positions for t+1 (no lookahead).
  - Our deviations: (1) paper uses 51 industry/country indices; we use 6
    liquid ETFs (same concept, coarser panel); (2) monthly cadence vs the
    paper's event-study framing — our +/-1σ rule is a labeled
    implementation choice; (3) k=2 eigenvectors is our choice.
  - Validation: paper's documented findings (no single backtest number
    published): AR spikes precede turbulence; equity drawdowns follow AR
    spikes on average. Our measured numbers are reported by __main__ below.

ALGORITHM INTUITION:
  When markets are calm, different assets dance to their own drummers —
  many independent risk factors, low absorption ratio. When systemic risk
  builds, everything starts moving together: a few common factors explain
  most of the variance, and the absorption ratio rises. High AR means the
  market is fragile — tightly coupled, so a shock propagates fast and
  wide. Unlike volatility (which measures how much things move), AR
  measures how uniformly they move. It is a fragility gauge, not a fear
  gauge.

WHEN IT WORKS:
  Pre-crisis coupling episodes: AR rose before 2008 and before several
  other stress events as correlations tightened. Slow-building systemic
  fragility where the coupling precedes the shock by weeks/months.

WHEN IT DOESN'T:
  Exogenous shocks with no coupling prelude (COVID: AR was low into Feb
  2020 — the shock came from outside the financial system). False
  positives: AR can stay elevated during strong coordinated bull markets
  (everything rising together also couples). Mean-reversion after AR
  spikes: the paper notes stocks APPRECIATE after sharp AR declines.

PAPER-UNIQUE ITEMS:
  - AR is a variance-fraction, NOT a correlation average: it weights
    correlations by their relevance (the paper shows average correlation
    misses what AR captures).
  - Fragility, not direction: high AR does not predict the sign of the
    next move, only that the system is brittle.
  - The standardized-shift signal (+/-1σ) is the practitioner
    implementation; the paper itself is an event study, not a strategy.
  - k=2 eigenvectors on 6 ETFs is our panel choice; the paper's 51-asset
    panel would give a finer but less tradable signal.

DRAWDOWN ANATOMY (observed, 2006-11-30 -> 2026-10-15):
  - absorption_3way: 5.41% CAGR / 0.66 Sharpe / -17.82% MaxDD.
    absorption_binary: 5.81% / 0.54 / -26.64%. Respectable risk-adjusted
    numbers (Sharpe 0.66 on the 3-way) but meaningful return give-up vs
    buy-and-hold — the price of fragility insurance.
    [observed; re-measured 2026-10-15 after #196 last-trading-day fix]
  - The +/-1σ rule spends significant time in the 50/50 middle state,
    which dampens both drawdowns and recoveries. Binary variant captures
    more upside but with deeper drawdowns (-28%).
    [observed]
  - Lesson: AR works as advertised (fragility gauge), but the timing
    rule is conservative. Best used as a risk overlay or in combination,
    not as a standalone return engine.
    [inferred]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "absorption")
  - Full library run: data/final_summary_report.csv
  - Strategy-specific: data/absorption_validation.csv (written by __main__)
  - Plots: plots/ (dashboard PNGs)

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

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["EFA", "GLD", "IEF", "QQQ", "SHY", "SPY", "TLT"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["absorption_validation.csv", "taa_prices.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
TAA_PRICES = os.path.join(DATA, "taa_prices.csv")

ABSORPTION_MODE_REGISTRY = {
    "absorption_3way": {
        "label": "Kritzman et al. (2011) Absorption Ratio: 3-way SPY/TLT/SHY on +/-1σ AR shift",
        "tickers": {"risk": "SPY", "bond": "TLT", "cash": "SHY"},
        "panel": ["SPY", "TLT", "GLD", "EFA", "QQQ", "IEF"],
        "n_pc": 2,
        "cov_window": 252,
        "short_window": 21,
        "long_window": 252,
        "z_threshold": 1.0,
        "citation": (
            "Kritzman, Li, Page & Rigobon (2011) 'Principal Components as a "
            "Measure of Systemic Risk', JPM 37(4): AR = top-k PCA variance "
            "fraction; spikes precede turbulence, drawdowns follow. Our rule: "
            "dAR=(AR_21d-AR_252d)/sd_252d; >+1 -> 100% SHY; <-1 -> 100% SPY; "
            "else 50/50 SPY/TLT."
        ),
    },
    "absorption_binary": {
        "label": "Kritzman et al. (2011) Absorption Ratio: binary SPY vs SHY on +1σ AR shift",
        "tickers": {"risk": "SPY", "cash": "SHY"},
        "panel": ["SPY", "TLT", "GLD", "EFA", "QQQ", "IEF"],
        "n_pc": 2,
        "cov_window": 252,
        "short_window": 21,
        "long_window": 252,
        "z_threshold": 1.0,
        "citation": ("Kritzman et al. (2011), JPM 37(4). Binary variant: dAR>+1 -> 100% SHY else 100% SPY."),
    },
}

MODE_REGISTRY = ABSORPTION_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"AbsorptionRatio": ["absorption_3way", "absorption_binary"]}


class AbsorptionRatio(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "AbsorptionRatio":
        key = mode.lower()
        if key not in ABSORPTION_MODE_REGISTRY:
            raise ValueError(f"Unknown AbsorptionRatio mode: {mode}")
        cfg = ABSORPTION_MODE_REGISTRY[key].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return AbsorptionRatio(tickers=tickers, mode=key, **kwargs)

    def __init__(self, tickers, mode="absorption_3way", **kwargs):
        super().__init__(min_history_months=14, **kwargs)
        cfg = ABSORPTION_MODE_REGISTRY[mode]
        self.tickers = dict(tickers)
        self.mode = mode
        self.panel = list(cfg["panel"])
        self.n_pc = int(cfg["n_pc"])
        self.cov_window = int(cfg["cov_window"])
        self.short_window = int(cfg["short_window"])
        self.long_window = int(cfg["long_window"])
        self.z_threshold = float(cfg["z_threshold"])
        self.investable = []

    def _daily_ar(self, rets):
        """Daily absorption ratio: top-n_pc PCA variance fraction."""
        ar = pd.Series(np.nan, index=rets.index)
        for i in range(self.cov_window, len(rets)):
            window = rets.iloc[i - self.cov_window : i]
            cov = window.cov().values
            try:
                eigvals = np.linalg.eigvalsh(cov)
            except np.linalg.LinAlgError:
                continue
            eigvals = np.sort(eigvals)[::-1]
            total = eigvals.sum()
            if total <= 0:
                continue
            ar.iloc[i] = eigvals[: self.n_pc].sum() / total
        return ar

    def run(self, S, initial_wealth=10000.0):
        """Standard runner interface: Algo.run(prices) -> AlgoResult.

        S is the daily close-price panel; it must contain the PCA panel
        (SPY, TLT, GLD, EFA, QQQ, IEF) plus the mode's allocation legs.
        """
        taa_daily = S.sort_index()
        need = set(self.panel) | set(self.tickers.values())
        missing = [t for t in need if t not in taa_daily.columns]
        if missing:
            raise ValueError(f"AbsorptionRatio: missing tickers in price panel: {missing}")
        rets = taa_daily[self.panel].pct_change().dropna()

        ar = self._daily_ar(rets)
        ar_s = ar.rolling(self.short_window).mean()
        ar_l = ar.rolling(self.long_window).mean()
        ar_sd = ar.rolling(self.long_window).std()
        dar = (ar_s - ar_l) / ar_sd.replace(0, np.nan)

        # Last trading day of each calendar month (not calendar month-ends,
        # which are non-trading days ~30% of the time). FIXED 2026-10-15
        # (#196): calendar labels surfaced the signal a day late after the
        # runner's B.shift(1). Same pattern as #98 (strategy_tutor_student).
        _valid = taa_daily[taa_daily.notna().any(axis=1)]
        month_ends = _valid.groupby(_valid.index.to_period("M")).tail(1).index
        dar_m = dar.reindex(month_ends, method="ffill")

        if self.mode == "absorption_3way":
            cols = [self.tickers["risk"], self.tickers["bond"], self.tickers["cash"]]
        else:
            cols = [self.tickers["risk"], self.tickers["cash"]]
        Bm = pd.DataFrame(0.0, index=month_ends, columns=cols)
        self.investable = cols
        first_ok = dar_m.dropna().index.min()
        for me in month_ends:
            if pd.isna(first_ok) or me < first_ok:
                continue
            z = dar_m.loc[me]
            if z > self.z_threshold:
                Bm.loc[me, self.tickers["cash"]] = 1.0
            elif z < -self.z_threshold:
                Bm.loc[me, self.tickers["risk"]] = 1.0
            else:
                if self.mode == "absorption_3way":
                    Bm.loc[me, self.tickers["risk"]] = 0.5
                    Bm.loc[me, self.tickers["bond"]] = 0.5
                else:
                    Bm.loc[me, self.tickers["risk"]] = 1.0

        X_d = taa_daily.pct_change(fill_method=None).add(1.0).fillna(1.0)
        B_d = Bm.reindex(taa_daily.index, method="ffill").fillna(0.0)
        if pd.notna(first_ok):
            start = B_d.index[B_d.index >= first_ok][0]
            X_d = X_d.loc[start:]
            B_d = B_d.loc[start:]
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        res.absorption_ratio = ar
        res.dar = dar
        return res


from taa_common.metrics import stats_9abae25 as _stats

if __name__ == "__main__":
    taa_daily = pd.read_csv(TAA_PRICES, index_col=0, parse_dates=True).sort_index()
    rows = []
    for mode in ABSORPTION_MODE_REGISTRY:
        algo = AbsorptionRatio.from_registry(mode)
        res = algo.run(taa_daily)
        cagr, sharpe, dd, d0, d1 = _stats(res)
        print(f"{mode}: CAGR={cagr:.2%} Sharpe={sharpe:.2f} MaxDD={dd:.2%} [{d0} -> {d1}]")
        rows.append({"mode": mode, "cagr": cagr, "sharpe": sharpe, "maxdd": dd, "start": str(d0), "end": str(d1)})
    pd.DataFrame(rows).to_csv(os.path.join(DATA, "absorption_validation.csv"), index=False)
    print("wrote data/absorption_validation.csv")
