#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Conditional Volatility Targeting -- LOCAL BUILD
================================================

LOCAL RESEARCH BUILD ONLY. Not pushed.

This file implements ONLY Bongaerts, Kang & van Dijk (2020),
"Conditional Volatility Targeting", Financial Analysts Journal
76(4), DOI 10.1080/0015198X.2020.1790853. Modes are variants of
one algorithm/paper; other volatility papers live in separate
files (MP structural principle, 2026-10-10).

The paper forecasts next month's volatility with the previous
month's realized volatility, targets the expanding long-run
volatility of all returns available to date (first computed after
at least 10 years), classifies the forecast by expanding quintiles
of monthly realized volatility, and scales by target/forecast ONLY
in the extreme low/high states (paper low-state leverage cap 200%).
Medium states are unscaled. The paper scales unfunded futures and
factor excess returns; ASSUMPTIONS label the SPY/BIL ETF
translation and the no-leverage cap used here.

MODE
----
  condvol   Paper rule above on SPY/BIL, capped at 100% SPY
            (ASSUMPTION A2), remainder BIL.

TIMING (repo convention): monthly signals are computed from
prices through month-end close t and earn from t+1.
run_daily_direct() returns signal-date weights in B; the repo
runner's B.shift(1) turns them into holdings.

SOURCE:
  - Paper/site: Bongaerts, Kang & van Dijk (2020), "Conditional
    Volatility Targeting", Financial Analysts Journal 76(4)
  - URL: https://doi.org/10.1080/0015198X.2020.1790853
    (open PDF: https://repub.eur.nl/pub/130215/)
  - Status: implemented per paper with labeled ETF-translation
    assumptions (A1–A5 in header)
  - What we implemented: previous-month realized vol forecasts next
    month; target = expanding long-run vol (10y minimum); scale by
    target/forecast ONLY in extreme low/high vol quintiles; SPY/BIL,
    capped at 100% SPY (no leverage, A2).
  - Our deviations: paper scales unfunded futures/factor excess
    returns with a 200% low-state leverage cap — we use SPY/BIL with
    no leverage; paper drops the last trading day of the forecast
    month, we use the full month (A4).
  - Validation: needs review — no paper-figure comparison on file.

ALGORITHM INTUITION:
  Bets that volatility is persistent month-to-month (last month's
  realized vol predicts next month's) and that scaling exposure to a
  long-run vol target only in extreme states avoids the churn of
  continuous vol targeting. Medium-vol months are left alone.

WHEN IT WORKS:
  Volatility regimes that persist for months — scaling down through a
  grinding high-vol bear (2008, 2022) cuts drawdowns; calm periods
  stay fully invested.

WHEN IT DOESN'T:
  Volatility spikes that reverse within weeks (1987-style V-shapes):
  the month-end signal de-risks after the damage and re-risks after
  the rebound. Also underperforms buy-and-hold in long calm bull
  markets (the low-state scale-up is capped at 100% here, unlike the
  paper's 200%).

PAPER-UNIQUE ITEMS:
  Documented deviations from source: ETF translation (A1), no-leverage
  cap (A2), expanding-target details (A3), repo timing simplification
  (A4), expanding-quintile state details (A5). Replication status:
  needs review.

DRAWDOWN ANATOMY:
  - needs review: no strategy-specific drawdown episodes measured yet.
    By construction the worst case is a fast spike-and-reverse where
    the monthly rebalance lags both legs.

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
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from algo import Algo  # noqa: E402
from result import AlgoResult  # noqa: E402

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "SPY"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

CITATIONS = {
    "Bongaerts_Kang_vanDijk_2020": (
        "Bongaerts, D., Kang, X. & van Dijk, M., 'Conditional "
        "Volatility Targeting', Financial Analysts Journal 76(4), "
        "2020, DOI 10.1080/0015198X.2020.1790853. Open PDF: "
        "https://repub.eur.nl/pub/130215/"
        "Bongaerts-Kang-van-Dijk-Conditional-volatility-targeting"
        "-2020-FAJ.pdf (read 2026-10-10). Rule used "
        "here: previous-month realized vol (std of daily returns) "
        "forecasts next month; target = expanding long-run vol "
        "from all daily returns to date, first computed after at "
        "least 10 years; states = expanding quintiles of monthly "
        "realized vol; scale by target/forecast only in the top "
        "and bottom quintiles (leverage cap 200% in the paper); "
        "medium states unscaled."
    ),
}

ASSUMPTIONS = [
    "A1 (ETF translation): the paper scales unfunded futures or "
    "factor excess returns. Here the risky leg is SPY and the "
    "unscaled remainder is BIL. Input prices are assumed to be "
    "total-return adjusted closes, as supplied by the repo "
    "runner; no separate risk-free series is used.",
    "A2 (leverage decision, deliberate): risky weight is capped "
    "at CAP = 1.0, floored at 0.0, BIL = 1 - w, so weights sum "
    "to 1 with no leverage and no negative cash. The paper's "
    "200% low-state leverage cap is therefore NOT implemented; "
    "low-extreme months are truncated to 100% SPY (identical to "
    "unscaled), while high-extreme scale-downs are preserved "
    "exactly.",
    "A3 (conditional target, from paper): sigma_target at a "
    "signal date is the expanding standard deviation of all SPY "
    "daily returns up to and including that signal month, and "
    "the first condvol signal requires at least 120 monthly "
    "realized-volatility observations (the paper's minimum "
    "10 years of returns).",
    "A4 (repo timing simplification): the paper drops the last "
    "trading day of the forecast month so the signal is known a "
    "day before rebalancing. Repo convention decides at the "
    "month-end close t and earns from t+1 via B.shift(1), so "
    "all trading days of the signal month, including the last, "
    "are used. No return is earned on the signal day itself.",
    "A5 (conditional state details): monthly realized vol is "
    "the sample standard deviation (ddof=1) of the month's "
    "daily SPY simple returns, requiring >= 15 daily returns. "
    "States use expanding 20th/80th percentiles of the monthly "
    "realized-vol history including the signal month: at or "
    "below the 20th percentile = low, at or above the 80th = "
    "high, otherwise medium. This is the standard expanding-"
    "quantile reading of the paper's expanding quintiles.",
]

CAP = 1.0  # A2: no leverage, SPY + BIL = 1
MIN_DAYS_PER_MONTH = 15
CONDVOL_MIN_MONTHS = 120  # A3: paper's 10-year minimum

CONDVOL_MODE_REGISTRY = {
    "condvol": {
        "tickers": {
            "risky": "SPY",  # risky leg (volatility signal asset)
            "cash": "BIL",  # T-bill cash (volatility-scaled remainder)
        },
        "label": "Conditional volatility targeting, SPY/BIL (Bongaerts-Kang-van Dijk 2020; ETF cap A2)",
    },
}


def _monthly_stats(px: pd.DataFrame, tickers: dict) -> pd.DataFrame:
    """Per-month risky-leg volatility inputs, indexed by signal date.

    The index is the last trading day of each month (the repo's
    month-end signal date). Every column uses only daily returns
    inside that month, except ``sigma_target``, which is the
    expanding standard deviation of all daily returns up to and
    including that month-end (A3).
    """
    risky = tickers["risky"]
    ret = px[risky].pct_change()
    periods = px.index.to_period("M")
    month_end_dates = px.groupby(periods).tail(1).index

    expanding_std = ret.expanding().std(ddof=1)

    rows = {}
    for date in month_end_dates:
        r_m = ret.loc[periods == date.to_period("M")].dropna()
        n = len(r_m)
        if n < MIN_DAYS_PER_MONTH:
            sigma = rv = dvar = np.nan
        else:
            sigma = float(r_m.std(ddof=1))
            rv = float((r_m**2).sum())
            mean_m = float(r_m.mean())
            down = r_m[r_m <= mean_m]
            dvar = float(((down - mean_m) ** 2).mean()) if len(down) >= 3 else np.nan
        rows[date] = {
            "sigma": sigma,
            "rv": rv,
            "downside_var": dvar,
            "sigma_target": float(expanding_std.loc[date]),
            "n_days": n,
        }
    stats = pd.DataFrame.from_dict(rows, orient="index")
    stats.index.name = None

    monthly_prices = px[risky].groupby(periods).last()
    monthly_prices.index = month_end_dates
    stats["monthly_ret"] = monthly_prices.pct_change()
    return stats


class ConditionalVolAlgo(Algo):
    """Bongaerts-Kang-van Dijk conditional volatility targeting."""

    PRICE_TYPE = "absolute"

    def __init__(self, mode="condvol", config=None, **kwargs):
        super().__init__(**kwargs)
        if mode not in CONDVOL_MODE_REGISTRY:
            raise ValueError(f"Unknown condvol mode: {mode}")
        self.mode = mode
        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.risky = tickers["risky"]
        self.cash = tickers["cash"]
        self.cap = CAP
        self.tickers = [self.risky, self.cash]
        self.investable = list(self.tickers)
        self.all_assets = list(self.tickers)

    @classmethod
    def from_registry(cls, mode="condvol", **kwargs):
        if mode not in CONDVOL_MODE_REGISTRY:
            raise ValueError(f"Unknown condvol mode: {mode}. Available: {list(CONDVOL_MODE_REGISTRY)}")
        cfg = CONDVOL_MODE_REGISTRY[mode].copy()
        return cls(mode=mode, config=cfg, **kwargs)

    def _monthly_weights(self, px: pd.DataFrame):
        tickers = self.config["tickers"]
        stats = _monthly_stats(px, tickers)
        cols = [tickers["risky"], tickers["cash"]]
        B_m = pd.DataFrame(0.0, index=stats.index, columns=cols)
        diag = pd.DataFrame(
            index=stats.index, columns=["sigma_prev", "sigma_target", "state", "w_raw", "w"], dtype=float
        )
        diag["state"] = None

        sigmas = stats["sigma"]
        for i, date in enumerate(stats.index):
            if i == 0:
                continue
            sigma_prev = sigmas.iloc[i]  # signal month just ended
            target = stats["sigma_target"].iloc[i]
            diag.loc[date, "sigma_prev"] = sigma_prev
            diag.loc[date, "sigma_target"] = target
            if pd.isna(sigma_prev) or pd.isna(target):
                continue
            history = sigmas.iloc[: i + 1].dropna()
            if len(history) < CONDVOL_MIN_MONTHS:
                continue
            q20 = history.quantile(0.20)
            q80 = history.quantile(0.80)
            if sigma_prev <= q20:
                state = "low"
            elif sigma_prev >= q80:
                state = "high"
            else:
                state = "medium"
            diag.loc[date, "state"] = state
            # Middle states are unscaled by construction.
            w_raw = 1.0 if state == "medium" else target / sigma_prev
            w = float(np.clip(w_raw, 0.0, self.cap))
            diag.loc[date, "w_raw"] = w_raw
            diag.loc[date, "w"] = w
            B_m.loc[date, tickers["risky"]] = w
            B_m.loc[date, tickers["cash"]] = 1.0 - w
        return B_m, diag

    def run_daily_direct(self, prices_daily, initial_wealth=1.0):
        px = prices_daily[self.tickers].sort_index().ffill()
        B_m, diag = self._monthly_weights(px)

        # Daily signal frame: each day carries the most recent
        # month-end signal (decided at that month-end close).
        B_sig = B_m.reindex(px.index, method="ffill").fillna(0.0)
        active = B_m.sum(axis=1) > 1e-12
        if not active.any():
            raise ValueError("No valid monthly signals (history?)")
        first_sig = active.idxmax()
        B_sig = B_sig.loc[first_sig:]

        X = px.loc[B_sig.index, B_sig.columns].pct_change().add(1.0)
        X = X.fillna(1.0)

        res = AlgoResult(X, B_sig, initial_wealth=initial_wealth)
        res.mode = self.mode
        res.monthly_weights = B_m
        res.monthly_diagnostics = diag
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        # Repo runner pattern: algo.run(Close frame) delegates to
        # run_daily_direct; the runner applies B.shift(1).
        return self.run_daily_direct(S)


MODE_REGISTRY = {k: ConditionalVolAlgo for k in CONDVOL_MODE_REGISTRY}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"ConditionalVolAlgo": ["condvol"]}


def main():
    import yfinance as yf

    cfg = CONDVOL_MODE_REGISTRY["condvol"]
    tickers = list(cfg["tickers"].values())
    px = yf.download(tickers, start="2005-01-01", auto_adjust=True, progress=False)["Close"]
    if isinstance(px.columns, pd.MultiIndex):
        px.columns = px.columns.get_level_values(-1)
    for mode in CONDVOL_MODE_REGISTRY:
        algo = ConditionalVolAlgo.from_registry(mode)
        res = algo.run_daily_direct(px.ffill())
        port = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        equity = (1 + port).cumprod()
        yrs = len(port) / 252.0
        cagr = equity.iloc[-1] ** (1 / yrs) - 1
        print(f"{mode:14s} CAGR {cagr:6.2%}  {equity.index[0].date()}->{equity.index[-1].date()}")


if __name__ == "__main__":
    main()
