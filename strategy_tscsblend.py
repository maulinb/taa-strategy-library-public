#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Olivier Schmid & Patrick Wirth (2021), "Optimal Allocation
    to Time-Series and Cross-Sectional Momentum", The Journal of Portfolio
    Management, Multi-Asset Special Issue 2021, Vol. 47 No. 4, pp. 160-179,
    DOI: 10.3905/jpm.2021.1.213.
  - URL: https://www.pm-research.com/content/iijpormgmt/47/4/160
    (paywalled; paper page verified via PM Research, Oct 2026)
  - Status: LABELED RECONSTRUCTION. The exact optimal-combination derivation
    (trend strengths + cross-instrument correlations driving the TS vs CS
    allocation) was not recoverable from open sources, so the blend is
    implemented as a trailing 36-month Sharpe-maximizing grid over the
    TS/CS mix — a reconstruction of the paper's *economic* rule (allocate
    toward whichever sleeve the recent data favors) rather than its
    analytical formula. Do not attribute specific numbers to the paper.
  - What we implemented: liquid-ETF universe (SPY/EFA/EEM/AGG/IEF/TLT/GLD/
    VNQ); TS sleeve = sign(12-1 formation) per ETF, equal-weighted, gross
    1.0 (Moskowitz-Ooi-Pedersen style); CS sleeve = long top-3 / short
    bottom-3 by 12-1 formation, equal-weighted, dollar-neutral, gross 1.0
    (Jegadeesh-Titman style). Modes: trailing-36m Sharpe-optimal TS weight
    (grid 0-1 step 0.05) vs fixed 50/50 baseline.
  - Our deviations: ETF proxies instead of the paper's futures/asset-class
    universe; monthly (not daily) signals; trailing-Sharpe optimization
    instead of the paper's correlation/trend-strength derivation; paper
    shorts with no borrow costs; both sleeves always gross-1.0 invested
    (no cash leg).
  - Validation (smoke test 2026-10-13, yfinance daily, Convention A t+1,
    true last-trading-day monthly signals):
    tscsblend_opt 0.56% / 0.06 / -28.33% (2008-11-28 -> 2026-10-13);
    tscsblend_50 2.80% / 0.26 / -30.19% (2005-11-30 -> 2026-10-13).
    The trailing-Sharpe optimizer does NOT beat the fixed 50/50 mix on
    this window (lower CAGR and Sharpe; slightly better MaxDD) — the
    "optimal" blend is backward-looking and chases whichever sleeve won
    the last 36 months. No paper figure available for comparison
    (paywalled); treat all numbers as reconstruction output, not
    replication.

strategy_tscsblend.py

Optimal TS/CS Momentum Blend — monthly EOM signals, daily buy-and-hold
between rebalances. Weights recorded at the signal date; the runner
applies them t+1 (Convention A — no pre-shift inside).

ALGORITHM INTUITION:
  Time-series momentum (buy each asset on its own trend) and cross-sectional
  momentum (buy relative winners, sell relative losers) are cousins that fail
  at different times: TS momentum whipsaws when many assets trend together
  then reverse; CS momentum crashes when winners/losers violently mean-revert
  (momentum crashes). Schmid & Wirth show the optimal mix depends on how
  strong and how correlated the trends are across instruments. When the data
  say TS has the better recent risk-adjusted payoff, lean TS; otherwise lean
  CS. Our reconstruction operationalizes this as a trailing-window
  Sharpe optimization of the blend weight.

WHEN IT WORKS / WHEN IT DOESN'T:
  - Works: multi-asset trending regimes where one sleeve clearly dominates
    (e.g., 2008-09 crisis: CS short losers/long bonds paid while TS stayed
    long equities too long; 2013-19 equity bull: TS rode the broad trend
    while CS churned). The optimizer tilts toward the winning sleeve.
  - Doesn't: synchronized reversals (Mar-Apr 2020 V-recovery) where both
    sleeves are positioned for the old regime — the optimizer is backward
    looking and the blend inherits both sleeves' whipsaw. Also flat,
    trendless multi-asset markets where 36m trailing Sharpe is noise and
    the optimal weight flickers.

PAPER-UNIQUE ITEMS:
  - The paper's allocation rule is driven by per-instrument trend strengths
    and the correlation structure across instruments: similar strong trends
    + low correlation favor absolute (TS) momentum; otherwise relative (CS)
    momentum. Our labeled reconstruction replaces that derivation with a
    trailing 36-month Sharpe grid search over the TS weight — same economic
    intuition (data-driven tilt toward the better sleeve), different
    machinery. Do not cite the paper for our specific weights or thresholds.
  - Formation window 12-1 (skip most recent month) follows the standard
    momentum literature (Moskowitz-Ooi-Pedersen; Jegadeesh-Titman).

DRAWDOWN ANATOMY:
  - Episode: Dec 2008 -> Sep 2009 (GFC rebound whipsaw): -28.33%
    peak-to-trough — the full-period MaxDD for the opt blend (50/50:
    -30.19%). The blends profited INTO the crisis (CS short-losers leg),
    then the Mar-2009 V-recovery crushed both sleeves: shorts squeezed,
    long-bond leg lagged the equity snapback. Textbook momentum crash
    (Daniel & Moskowitz 2016).
    Cause: V-shaped reversal after positioning for the old regime
    Mechanism: 12-1 formation keeps the crisis portfolio for months into
    the recovery; the 36m optimizer was still overweighting the sleeve
    that won during the crash.
    Lesson: TS/CS blends harvest crises well and give back in sharp
    recoveries — the blend does not diversify the momentum-crash itself.
    [observed in validation (tscsblend_opt, Oct 2026 smoke test)]
  - Episode: Feb-Mar 2020 (COVID crash): -16.77% peak-to-trough
    (2020-02-19 -> 2020-03-23), -18.00% maxDD in-window. Both sleeves long
    risk into the crash on 12-1 formation; the CS short leg only helped
    after the March month-end rebalance.
    Cause: V-shaped reversal (whipsaw)
    Mechanism: 12-1 formation cannot see a 1-month crash; optimizer is
    backward-looking over 36 months.
    Lesson: expect the blend to eat the full fast crash and part of the
    rebound, like any 12m-formation momentum strategy.
    [observed in validation (tscsblend_opt, Oct 2026 smoke test)]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (NOT updated by this build —
    per task instruction; add a row when the map is next edited)
  - Full library run: data/final_summary_report.csv
  - Strategy-specific: run `python3 strategy_tscsblend.py` (downloads via
    yfinance, prints per-mode CAGR/Sharpe/MaxDD)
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

import numpy as np
import pandas as pd

from algo import Algo
from result import AlgoResult
from trading_calendar import month_end

try:
    from utils_plotting import plot_standard_dashboard
except ImportError:  # pragma: no cover
    plot_standard_dashboard = None

# Explicit data sources: only yahoo/fmp names reach the price loader.
DATA_SOURCES = {
    "yahoo": ["SPY", "EFA", "EEM", "AGG", "IEF", "TLT", "GLD", "VNQ"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}


# =============================================================================
# Mode registry
# =============================================================================

TSCSBLEND_MODE_REGISTRY = {
    "tscsblend_opt": {
        "tickers": {
            "spy": "SPY",
            "efa": "EFA",
            "eem": "EEM",
            "agg": "AGG",
            "ief": "IEF",
            "tlt": "TLT",
            "gld": "GLD",
            "vnq": "VNQ",
        },
        "label": "Optimal TS/CS Momentum Blend (trailing-36m Sharpe mix)",
        "blend": "optimal",
        "opt_window_months": 36,
    },
    "tscsblend_50": {
        "tickers": {
            "spy": "SPY",
            "efa": "EFA",
            "eem": "EEM",
            "agg": "AGG",
            "ief": "IEF",
            "tlt": "TLT",
            "gld": "GLD",
            "vnq": "VNQ",
        },
        "label": "TS/CS Momentum Blend 50/50 (fixed baseline)",
        "blend": "fixed50",
        "opt_window_months": 36,
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"TSCSBlend": ["tscsblend_opt", "tscsblend_50"]}

UNIVERSE = ["SPY", "EFA", "EEM", "AGG", "IEF", "TLT", "GLD", "VNQ"]
N_CS_LEG = 3  # CS sleeve: long top-3 / short bottom-3


class TSCSBlend(Algo):
    PRICE_TYPE = "absolute"

    @classmethod
    def from_registry(cls, mode: str, **kwargs):
        if mode not in TSCSBLEND_MODE_REGISTRY:
            raise ValueError(f"Unknown TSCSBlend mode: {mode}")
        cfg = TSCSBLEND_MODE_REGISTRY[mode].copy()
        return cls(config=cfg, **cfg, **kwargs)

    def __init__(self, config=None, **kwargs):
        # Warmup: 12m formation + 36m optimization window for the opt mode.
        super().__init__(min_history_months=48 if kwargs.get("blend") == "optimal" else 13)
        self.config = config if config is not None else {}
        tickers = self.config.get("tickers", {})
        self.universe = [tickers.get(k, k.upper()) for k in ("spy", "efa", "eem", "agg", "ief", "tlt", "gld", "vnq")]
        self.blend = kwargs.get("blend", "fixed50")
        self.opt_window = int(kwargs.get("opt_window_months", 36))
        self.label = kwargs.get("label", "TS/CS Blend")

    def init_weights(self):
        """Required by Algo base class (unused — run() is overridden)."""
        return None

    @staticmethod
    def _formation(M: pd.DataFrame) -> pd.DataFrame:
        """12-1 formation returns on monthly closes (skip most recent month).

        formation(t) = M(t-1)/M(t-12) - 1. NaN until 13 monthly closes.
        """
        return M.shift(1) / M.shift(12) - 1.0

    def _sleeve_weights(self, form: pd.Series):
        """TS and CS sleeve weights from one month-end formation vector."""
        valid = form.dropna()
        n = len(valid)
        ts = pd.Series(0.0, index=form.index)
        cs = pd.Series(0.0, index=form.index)
        if n == 0:
            return ts, cs
        # TS sleeve: sign of own trend, equal-weighted, gross 1.0
        ts.loc[valid.index] = np.sign(valid.values) / n
        # CS sleeve: long top-N / short bottom-N, dollar-neutral, gross 1.0
        k = min(N_CS_LEG, n // 2)
        if k > 0:
            ranked = valid.sort_values()
            cs.loc[ranked.index[-k:]] = 1.0 / (2 * k)
            cs.loc[ranked.index[:k]] = -1.0 / (2 * k)
        return ts, cs

    def _optimal_ts_weight(self, ts_rets: pd.Series, cs_rets: pd.Series) -> float:
        """Trailing-window Sharpe-maximizing weight on the TS sleeve."""
        w = self.opt_window
        if len(ts_rets) < w:
            return 0.5
        t = ts_rets.iloc[-w:]
        c = cs_rets.iloc[-w:]
        best_w, best_sh = 0.5, -np.inf
        for grid_w in np.arange(0.0, 1.001, 0.05):
            port = grid_w * t + (1.0 - grid_w) * c
            sd = port.std()
            sh = port.mean() / sd if sd > 1e-12 else -np.inf
            if sh > best_sh:
                best_sh, best_w = sh, grid_w
        return float(best_w)

    def run(self, S: pd.DataFrame) -> AlgoResult:
        S = S.reindex(columns=self.universe).sort_index().ffill()
        valid_start = S.dropna(how="any").index.min()
        if pd.isna(valid_start):
            raise ValueError("No overlapping history for all required tickers")
        S = S.loc[valid_start:]

        # True last trading day of each calendar month (every month gets a
        # signal — NOT the calendar-month-end ∩ trading-day intersection,
        # which silently skips ~30% of months when month-end falls on a
        # weekend/holiday).
        monthly_dates = pd.DatetimeIndex(month_end(S.index.to_series(), "max").values)
        M = S.loc[monthly_dates]  # monthly closes for signals
        mrets = M.pct_change()
        form = self._formation(M)

        # Monthly sleeve weights + monthly sleeve returns (for the optimizer)
        ts_w = pd.DataFrame(0.0, index=monthly_dates, columns=self.universe)
        cs_w = pd.DataFrame(0.0, index=monthly_dates, columns=self.universe)
        for t in monthly_dates:
            f = form.loc[t]
            w_ts, w_cs = self._sleeve_weights(f)
            ts_w.loc[t] = w_ts
            cs_w.loc[t] = w_cs
        # sleeve return over month ending t uses weights set at t-1
        ts_rets = (ts_w.shift(1) * mrets).sum(axis=1).reindex(monthly_dates)
        cs_rets = (cs_w.shift(1) * mrets).sum(axis=1).reindex(monthly_dates)
        # active months only: exclude the pre-formation zero-weight tail so
        # the optimizer's trailing window is not diluted by flat months
        active_m = ts_w.shift(1).abs().sum(axis=1) > 1e-12

        B_monthly = pd.DataFrame(0.0, index=monthly_dates, columns=self.universe)
        for t in monthly_dates:
            # Need 12m formation + opt window of sleeve returns
            if form.loc[t].isna().all():
                continue
            w_ts_t, w_cs_t = ts_w.loc[t], cs_w.loc[t]
            if self.blend == "optimal":
                hist_ts = ts_rets.loc[:t][active_m.loc[:t]].dropna()
                hist_cs = cs_rets.loc[:t][active_m.loc[:t]].dropna()
                if len(hist_ts) < self.opt_window:
                    continue
                w = self._optimal_ts_weight(hist_ts, hist_cs)
            else:
                w = 0.5
            B_monthly.loc[t] = w * w_ts_t + (1.0 - w) * w_cs_t

        # Daily: buy-and-hold between month-end rebalances (forward-fill).
        X_daily = S.pct_change().add(1.0).fillna(1.0)
        B_daily = B_monthly.reindex(S.index).ffill().fillna(0.0)
        return AlgoResult(X_daily, B_daily)


# =============================================================================
# Smoke test / validation
# =============================================================================

from taa_common.metrics import compute_perf_summary


def main():
    import yfinance as yf

    print(f"Downloading data for {len(UNIVERSE)} tickers...")
    prices = yf.download(sorted(UNIVERSE), start="2000-01-01", auto_adjust=True, progress=False)["Close"].ffill()
    benchmark = prices["SPY"]

    for mode in TSCSBLEND_MODE_REGISTRY:
        print(f"\n{'=' * 60}")
        print(f"Running {mode}: {TSCSBLEND_MODE_REGISTRY[mode]['label']}")
        print(f"{'=' * 60}")
        strat = TSCSBlend.from_registry(mode)
        res = strat.run(prices)
        daily_rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        # Trim the pre-signal uninvested tail so the window starts at the
        # first active allocation (flat zero-weight days would dilute CAGR).
        active = res.B.abs().sum(axis=1)
        first_active = active[active > 1e-9].index.min()
        if pd.notna(first_active):
            daily_rets = daily_rets.loc[first_active:]
        equity = (1 + daily_rets).cumprod()
        cagr, max_dd, vol, sharpe = compute_perf_summary(equity, daily_rets)
        print(f"Period:       {equity.index[0].date()} -> {equity.index[-1].date()}")
        print(f"CAGR:         {cagr:8.2%}")
        print(f"Max Drawdown: {max_dd:8.2%}")
        print(f"Sharpe:       {sharpe:8.2f}")
        if plot_standard_dashboard is not None:
            bench = benchmark.reindex(equity.index).ffill()
            bench = bench / bench.iloc[0]
            plot_standard_dashboard(equity, bench, daily_rets, res.B, strat.label)


if __name__ == "__main__":
    main()
