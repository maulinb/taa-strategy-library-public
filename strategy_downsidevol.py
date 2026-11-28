#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Downside-Volatility-Managed Portfolios -- LOCAL BUILD
========================================================

LOCAL RESEARCH BUILD ONLY. Not pushed.

This file implements ONLY the downside-volatility-managed
algorithm of Qiao, Yan & Deng (SSRN 3237241), corroborated by
Wang, Yan & Zheng (Financial Analysts Journal 77(1), 2021).
Modes are variants of one algorithm/paper; other volatility
papers live in separate files (MP structural principle,
2026-10-10).

Within each month, downside days are daily returns at or below
that month's mean daily return; downside variance is their mean
squared deviation about that same monthly mean (averaged over
downside days, not over all days). This is not a zero-threshold
semivariance, and it is not the Markowitz semi-deviation variant
the paper uses only as a robustness check. The managed weight is
proportional to 1 / last month's downside VARIANCE.

The paper's normalising constant is set after the fact so the
managed and unmanaged series share the same full-sample standard
deviation -- a look-ahead fit. It is NOT copied here; ASSUMPTION
A3 replaces it with a causal expanding constant.

MODE
----
  downside_vmm   w = c_d(t) / downside_var(t-1) on SPY/BIL,
                 causal constant A3, capped at 100% SPY (A2),
                 remainder BIL.

TIMING (repo convention): monthly signals are computed from
prices through month-end close t and earn from t+1.
run_daily_direct() returns signal-date weights in B; the repo
runner's B.shift(1) turns them into holdings.

SOURCE:
  - Paper/site: Qiao, Yan & Deng, "Downside Volatility-Managed
    Portfolios", SSRN 3237241 (2018, rev. 2020); corroborated by Wang,
    Yan & Zheng, "Downside Volatility-Managed Portfolios", Financial
    Analysts Journal 77(1), 2021.
  - Status: local research build (NOT pushed) — labeled reconstruction.
  - What we implemented: the paper's downside-variance managed weight,
    w = c_d / downside_var(t-1), on SPY with BIL as the unscaled
    remainder; downside days = daily returns at/below the month's mean
    daily return; capped at 100% SPY, no leverage.
  - Deviations: the paper's normalising constant is fitted so managed
    and unmanaged series share the same FULL-SAMPLE standard deviation
    (look-ahead) — replaced here by the causal expanding constant A3.
  - Validation: none on file [needs review].

ALGORITHM INTUITION:
  Scale equity exposure inversely to recent downside variance (not
  total variance): cut risk when the left tail is fat, add risk when
  downside is quiet. Downside variance is a purer fear gauge than
  total vol because upside spikes don't trigger de-risking.

WHEN IT WORKS:
  Volatility regimes driven by downside shocks (2008, 2020): the
  downside estimator spikes faster than total vol, cutting exposure
  earlier.

WHEN IT DOESN'T:
  Low-vol melt-ups where the causal constant mis-scales (early sample,
  <36 paired months); whipsaw months where downside variance mean-
  reverts faster than the monthly rebalance.

PAPER-UNIQUE ITEMS:
  Downside days defined vs the MONTH'S OWN MEAN daily return (not a
  zero threshold); downside variance averaged over downside days only;
  paper's full-sample vol-matching constant deliberately NOT copied
  (replaced by causal expanding A3 — this is the file's reason to
  exist).

DRAWDOWN ANATOMY:
  - No measured drawdown episodes recorded for this implementation yet
    [needs review].

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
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
    "Qiao_Yan_Deng_2018": (
        "Qiao, X., Yan, S. & Deng, B., 'Downside Volatility-"
        "Managed Portfolios', SSRN 3237241 (2018, rev. 2020); "
        "Journal of Portfolio Management, forthcoming. Rule used "
        "here: monthly downside variance from daily returns at or "
        "below the month's mean daily return (deviations about "
        "that mean, averaged over downside days); managed weight "
        "proportional to 1 / last month's downside variance. The "
        "paper's normalising constant is full-sample fitted; it "
        "is replaced here by the causal constant in ASSUMPTIONS."
    ),
    "Wang_Yan_Zheng_2021": (
        "Wang, Yan & Zheng, 'Downside Volatility-Managed "
        "Portfolios', Financial Analysts Journal 77(1), 2021, "
        "DOI 10.1080/0015198X.2020.1822705. Corroborating "
        "evidence on tradable funds that downside scaling beats "
        "total-volatility scaling; no separate mode is built "
        "from it (same chassis as Qiao/Yan/Deng)."
    ),
}

ASSUMPTIONS = [
    "A1 (ETF translation): the paper scales factor excess "
    "returns. Here the risky leg is SPY and the unscaled "
    "remainder is BIL. Input prices are assumed to be "
    "total-return adjusted closes, as supplied by the repo "
    "runner; no separate risk-free series is used.",
    "A2 (leverage decision, deliberate): risky weight is capped "
    "at CAP = 1.0, floored at 0.0, BIL = 1 - w, so weights sum "
    "to 1 with no leverage and no negative cash.",
    "A3 (CAUSAL scaling constant, replaces a look-ahead paper "
    "constant): c_d at signal date t is estimated on data "
    "through t only: c_d = std of unmanaged monthly SPY "
    "returns / std of raw managed monthly returns (raw weight "
    "1/downside-variance applied to each month's return), both "
    "standard deviations expanding over the same paired months "
    "with ddof=0. First signal requires >= 36 paired months. "
    "No full-sample quantity enters any weight.",
    "A4 (downside estimator, from paper): within each month, "
    "downside days are daily SPY returns at or below that "
    "month's mean daily return; downside variance is the mean "
    "squared deviation about that monthly mean over downside "
    "days only (>= 3 downside days required, and >= 15 daily "
    "returns in the month). Denominators are floored at 1e-12 "
    "to avoid division by zero in degenerate months.",
    "A5: months with insufficient data, missing downside days, "
    "or a zero expanding raw-managed standard deviation produce "
    "no new signal (the previous signal, if any, is carried by "
    "the repo's forward-fill of signal-date rows).",
]

CAP = 1.0  # A2: no leverage, SPY + BIL = 1
MIN_DAYS_PER_MONTH = 15
DOWNSIDE_MIN_PAIRED_MONTHS = 36  # A3: causal-c minimum
DENOM_FLOOR = 1e-12

# Per-algorithm ticker roles — the single place to update tickers for the
# downside-vol strategy. The registry entry references this via "tickers".
# Algo logic reads tickers from self.config["tickers"], never from literals.
_TICKERS = {
    "risky": "SPY",  # volatility-managed risky leg
    "cash": "BIL",  # cash leg (1 - w)
}

DOWNSIDE_MODE_REGISTRY = {
    "downside_vmm": {
        "label": "Downside-volatility-managed SPY/BIL (Qiao-Yan-Deng; causal c, A3)",
        "tickers": _TICKERS,
    },
}

MODE_PARAMS = {k: {"tickers": list(DOWNSIDE_MODE_REGISTRY[k]["tickers"].values())} for k in DOWNSIDE_MODE_REGISTRY}


def _monthly_stats(px: pd.DataFrame, risky: str) -> pd.DataFrame:
    """Per-month SPY volatility inputs, indexed by signal date.

    The index is the last trading day of each month (the repo's
    month-end signal date). Every column uses only daily returns
    inside that month, except ``sigma_target``, which is the
    expanding standard deviation of all daily returns up to and
    including that month-end (A3).
    """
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


class DownsideVolAlgo(Algo):
    """Qiao-Yan-Deng downside-volatility-managed portfolio."""

    PRICE_TYPE = "absolute"

    def __init__(self, mode="downside_vmm", config=None, **kwargs):
        super().__init__(**kwargs)
        if mode not in DOWNSIDE_MODE_REGISTRY:
            raise ValueError(f"Unknown downside-vol mode: {mode}")
        self.mode = mode
        self.config = config if config is not None else {}
        self.cap = CAP
        self.tickers = list(MODE_PARAMS[mode]["tickers"])
        self.investable = list(self.tickers)
        self.all_assets = list(self.tickers)

    @classmethod
    def from_registry(cls, mode="downside_vmm", **kwargs):
        if mode not in DOWNSIDE_MODE_REGISTRY:
            raise ValueError(f"Unknown downside-vol mode: {mode}. Available: {list(DOWNSIDE_MODE_REGISTRY)}")
        cfg = DOWNSIDE_MODE_REGISTRY[mode].copy()
        return cls(mode=mode, config=cfg, **kwargs)

    @staticmethod
    def _causal_c(stats: pd.DataFrame, upto: int) -> float:
        """Expanding vol-matching constant using rows <= upto.

        Pairs each month k >= 1 with the downside variance of
        month k-1, exactly as the weights do. Returns NaN until
        at least DOWNSIDE_MIN_PAIRED_MONTHS pairs are available.
        """
        pairs = []
        for k in range(1, upto + 1):
            denom = stats["downside_var"].iloc[k - 1]
            r_k = stats["monthly_ret"].iloc[k]
            if pd.notna(denom) and pd.notna(r_k) and denom > 0:
                pairs.append((r_k, r_k / max(denom, DENOM_FLOOR)))
        if len(pairs) < DOWNSIDE_MIN_PAIRED_MONTHS:
            return np.nan
        arr = np.asarray(pairs, dtype=float)
        std_raw = arr[:, 1].std(ddof=0)
        if not np.isfinite(std_raw) or std_raw == 0:
            return np.nan
        return float(arr[:, 0].std(ddof=0) / std_raw)

    def _monthly_weights(self, px: pd.DataFrame):
        tickers = self.config["tickers"]
        _RISKY, _CASH = tickers["risky"], tickers["cash"]
        stats = _monthly_stats(px, _RISKY)
        cols = [_RISKY, _CASH]
        B_m = pd.DataFrame(0.0, index=stats.index, columns=cols)
        diag = pd.DataFrame(index=stats.index, columns=["denominator", "c", "w_raw", "w"], dtype=float)

        for i, date in enumerate(stats.index):
            if i == 0:
                continue
            denom = stats["downside_var"].iloc[i]
            diag.loc[date, "denominator"] = denom
            if pd.isna(denom):
                continue
            c = self._causal_c(stats, i)
            diag.loc[date, "c"] = c
            if pd.isna(c):
                continue
            w_raw = c / max(denom, DENOM_FLOOR)
            w = float(np.clip(w_raw, 0.0, self.cap))
            diag.loc[date, "w_raw"] = w_raw
            diag.loc[date, "w"] = w
            B_m.loc[date, _RISKY] = w
            B_m.loc[date, _CASH] = 1.0 - w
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


MODE_REGISTRY = {k: DownsideVolAlgo for k in DOWNSIDE_MODE_REGISTRY}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"DownsideVolAlgo": ["downside_vmm"]}


def main():
    import yfinance as yf

    _t0 = DOWNSIDE_MODE_REGISTRY["downside_vmm"]["tickers"]
    px = yf.download([_t0["risky"], _t0["cash"]], start="2005-01-01", auto_adjust=True, progress=False)["Close"]
    if isinstance(px.columns, pd.MultiIndex):
        px.columns = px.columns.get_level_values(-1)
    for mode in DOWNSIDE_MODE_REGISTRY:
        algo = DownsideVolAlgo.from_registry(mode)
        res = algo.run_daily_direct(px.ffill())
        port = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        equity = (1 + port).cumprod()
        yrs = len(port) / 252.0
        cagr = equity.iloc[-1] ** (1 / yrs) - 1
        print(f"{mode:14s} CAGR {cagr:6.2%}  {equity.index[0].date()}->{equity.index[-1].date()}")


if __name__ == "__main__":
    main()
