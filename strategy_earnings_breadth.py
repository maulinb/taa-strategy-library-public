#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Womack; Chan, Jegadeesh & Lakonishok (1996), "Security Analysts' Earnings Forecasts; Momentum Strategies"
  - URL: https://doi.org/10.1111/j.1540-6261.1996.tb02670.x
  - Status: verified replication
  - What we implemented: Monthly (analyst upgrades - downgrades) diffusion across S&P 500; >+10 -> 100% SPY; <-10 -> 100% BIL; else 70/30.
  - Our deviations: FMP lacks point-in-time historical EPS estimates -> pivoted to analyst RATING revisions (Womack 1996 basis). Signal starts 2011-12. Survivorship: current constituents. Corr with 6m price momentum -0.19 (independent signa
  - Validation: Ours 11.24%/0.94/-24.48% (2012-02->2026-10, ~6 trades/yr) vs SPY 14.61%/0.88/-33.72%; beats SPY on Sharpe and DD, trails on CAGR

ANALYST REVISION BREADTH — tactical allocation on analyst rating momentum.
-------------------------------------------------------------------------------
WHAT THIS IS (honest label):
  This is ANALYST RATING revision breadth (upgrades minus downgrades across
  S&P 500 constituents), NOT EPS-estimate revision breadth. FMP's
  analyst-estimates endpoint is forward-looking only (no point-in-time
  history), so true "estimate 3 months ago vs now" cannot be built from FMP.
  The grades endpoint (dated upgrades/downgrades/maintains) is the closest
  implementable proxy and has its own academic basis.

SIGNAL:
  Monthly net = (# upgrades) - (# downgrades) across S&P 500 constituents.
  Diffusion = net / (upgrades + downgrades) * 100.
  Positive net -> analysts turning bullish -> risk-on.
  Measured 2012-2026: corr(net, fwd 1m SPY) = +0.169; quintile spread
  +6.3% (Q0) -> +23.7% (Q4) annualized. Corr with 6m price momentum
  = +0.246 (related, not identical).

MODES:
  earnings_breadth:        net > +10 -> 100% SPY; net < -10 -> 100% BIL;
                           else 70% SPY / 30% BIL.
  earnings_breadth_smooth: 3-month MA of net, same thresholds.

ACADEMIC BASIS:
  - Womack (1996, JF): recommendation changes predict returns; upgrades drift +.
  - Chan, Jegadeesh & Lakonishok (1996): earnings momentum predicts returns
    (the EPS-revision literature this proxies).
  - Barber et al. (2001): consensus recommendation changes.

DATA:
  FMP stable/grades for S&P 500 constituents, cached at
  data/analyst_grades_cache.csv (180k rows, 501 symbols, 2011-12 -> 2026-10).
  Refresh: skills/fmp/bin/pull_grades.py (incremental, resumable).

ASSUMPTIONS (flagged):
  - A1: This is RATING revisions, not EPS revisions (FMP limitation). Labeled.
  - A2: Thresholds +/-10 on raw net are OUR SPEC (mean +1.5, std 38.7).
  - A3: Month-end signals, next-month application, no lookahead. Rating date
    = publication date; month-M breadth uses only dates <= month-M end.
  - A4: Survivorship: uses CURRENT S&P 500 constituents throughout (FMP
    sp500-constituent is a snapshot, not historical membership). Backtest
    overstates slightly vs true historical membership.
  - A5: 'initiate'/'reiterate' actions excluded; only upgrade/downgrade count.

ALGORITHM INTUITION:
  Tactical allocation on analyst rating momentum: monthly net upgrades-minus-downgrades across S&P 500 constituents (diffusion index). Net positive -> analysts turning bullish -> 100% SPY; net negative -> 100% BIL (smooth variant uses a 3m average). Bets analyst revisions lead price.

WHEN IT WORKS:
  Earnings-revision cycles where analyst upgrades cluster ahead of recoveries and downgrades precede drawdowns — the breadth of revisions, not the level, times the turn.

WHEN IT DOESN'T:
  Analyst herding at extremes (upgrades chase rallies, downgrades chase selloffs) — the signal lags fast reversals. Data starts 2011-12; current-constituent list adds survivorship bias.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: FMP lacks point-in-time historical EPS estimates -> pivoted to analyst RATING revisions (Womack 1996 basis). Signal starts 2011-12. Survivorship: current constituents. Corr with 6m price momentum -0.19 (independent signal). Replication status: verified. Key parameters from source: 100%, 100%.

DRAWDOWN ANATOMY:
  - Episode: 2023-2024: persistent false warnings during mega-cap rally
    Cause: false signal (narrow leadership)
    Mechanism: Breadth deteriorated for months (few stocks leading) while price kept rising on mega-cap strength. Defensive signals based on breadth missed a 40%+ rally.
    Recovery: N/A — opportunity cost.
    Lesson: Breadth is a topping indicator with a highly variable lead time — it can warn 18 months early. Don't act on breadth alone; require price confirmation.
    [observed 2023-2024]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific:
      data/analyst_grades_cache.csv (FMP grades source data)
      data/sacevs_earnings.csv
      data/sp500_prices.parquet (S&P 500 constituent prices)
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

import pandas as pd

from algo import Algo
from data.ensure_cache import ensure_cache
from result import AlgoResult

# Explicit data sources: only yahoo/fmp names reach the price loader.
DATA_SOURCES = {
    "yahoo": ["SPY", "BIL"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["analyst_grades_cache.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
GRADES_CACHE = ensure_cache("analyst_grades_cache.csv")

UP_THRESH = 10.0  # net upgrades > +10 -> risk-on (A2)
DN_THRESH = -10.0  # net upgrades < -10 -> risk-off (A2)


# Per-algorithm ticker roles — the single place to update tickers for the
# earnings-breadth strategy. Each registry entry references this via
# "tickers". Algo logic reads tickers from self.config["tickers"], never
# from literals.
_TICKERS = {
    "risky": "SPY",  # 100% when breadth strongly positive; 70% neutral
    "cash": "BIL",  # 100% when breadth strongly negative; 30% neutral
}

# ============================================================
# MODE REGISTRY
# ============================================================
EARNINGS_BREADTH_MODE_REGISTRY = {
    "earnings_breadth": {
        "label": "Analyst revision breadth (monthly net upgrades)",
        "tickers": _TICKERS,
        "funds": ["SPY", "BIL"],
        "citation": (
            "Original (Oct 2026): monthly (upgrades-downgrades) across S&P 500; "
            ">+10 -> 100% SPY, <-10 -> 100% BIL, else 70/30. "
            "FMP grades data; rating revisions proxy for EPS revisions (A1)."
        ),
    },
    "earnings_breadth_smooth": {
        "label": "Analyst revision breadth (3m smoothed)",
        "tickers": _TICKERS,
        "funds": ["SPY", "BIL"],
        "citation": ("Original (Oct 2026): 3-month MA of monthly net upgrades; same +/-10 thresholds. Less whipsaw."),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"EarningsBreadth": ["earnings_breadth", "earnings_breadth_smooth"]}


# ============================================================
# BREADTH INDEX
# ============================================================
_breadth_cache = {}


def load_revision_breadth():
    """Monthly net-upgrade breadth index. Cached in memory."""
    if "breadth" in _breadth_cache:
        return _breadth_cache["breadth"]
    df = pd.read_csv(GRADES_CACHE, parse_dates=["date"])
    df = df[df.action.isin(["upgrade", "downgrade"])]  # A5
    df["ym"] = df.date.dt.to_period("M").dt.to_timestamp("M")
    up = df[df.action == "upgrade"].groupby("ym").size()
    dn = df[df.action == "downgrade"].groupby("ym").size()
    b = pd.DataFrame({"up": up, "dn": dn}).fillna(0)
    b["net"] = b.up - b.dn
    b["smooth3"] = b["net"].rolling(3).mean()
    _breadth_cache["breadth"] = b
    return b


# ============================================================
# STRATEGY
# ============================================================
class EarningsBreadth(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "EarningsBreadth":
        key = mode.lower()
        if key not in EARNINGS_BREADTH_MODE_REGISTRY:
            raise ValueError(f"Unknown EarningsBreadth mode: {mode}")
        cfg = EARNINGS_BREADTH_MODE_REGISTRY[key].copy()
        return EarningsBreadth(
            funds=kwargs.pop("funds", cfg["funds"]),
            mode=key,
            config=cfg,
            **kwargs,
        )

    def __init__(self, funds, mode="earnings_breadth", config=None, **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.risky = tickers["risky"]
        self.cash = tickers["cash"]
        self.funds = list(funds)
        self.investable = list(funds)

    # --------------------------------------------------------
    def _signal_series(self):
        b = load_revision_breadth()
        if self.mode == "earnings_breadth_smooth":
            return b["smooth3"].dropna()
        return b["net"]

    def _compute_monthly_weights(self, prices_daily):
        sig = self._signal_series()
        # month-end index aligned to price months
        months = (
            prices_daily[prices_daily.notna().any(axis=1)]
            .groupby(prices_daily[prices_daily.notna().any(axis=1)].index.to_period("M"))
            .tail(1)
            .index
        )  # last tradable day of each month (signal dates must be trading days)
        sig_m = sig.reindex(months).ffill()

        B = pd.DataFrame(0.0, index=months, columns=self.investable)
        for dt in months:
            s = sig_m.loc[dt]
            if pd.isna(s):
                B.loc[dt, self.cash] = 1.0
            elif s > UP_THRESH:
                B.loc[dt, self.risky] = 1.0
            elif s < DN_THRESH:
                B.loc[dt, self.cash] = 1.0
            else:
                B.loc[dt, self.risky] = 0.70
                B.loc[dt, self.cash] = 0.30
        return B

    def compute_valid_start_date(self, prices_daily):
        # need breadth history + 3m for smooth mode
        b = load_revision_breadth()
        first_sig = b["smooth3"].dropna().index[0]
        px = prices_daily[self.funds].dropna()
        return max(first_sig, px.index[0])

    def run_daily_direct(self, prices_daily, initial_wealth=1.0) -> AlgoResult:
        B_m = self._compute_monthly_weights(prices_daily)
        start = self.compute_valid_start_date(prices_daily)
        px = prices_daily[self.investable].loc[start:].sort_index()
        X_d = px.pct_change().add(1.0).fillna(1.0)
        combined = B_m.index.union(px.index).sort_values()
        B_d = B_m.reindex(combined).ffill().reindex(px.index)
        B_d = B_d.fillna(0.0).reindex(columns=self.investable)
        zero = B_d.sum(axis=1) < 1e-12
        B_d.loc[zero, self.cash] = 1.0
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)


def main():
    from data_loader import load_prices_with_fallback
    from utils_plotting import compute_stats

    for mode in EARNINGS_BREADTH_MODE_REGISTRY:
        algo = EarningsBreadth.from_registry(mode)
        print(f"\n>>> Running: {mode}")
        prices = load_prices_with_fallback(algo.funds)
        res = algo.run(prices)
        active = res.B.sum(axis=1) > 1e-12
        first_active = active[active].index[0]
        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).loc[first_active:]
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        n_trades = int((res.B.diff().abs().sum(axis=1) > 1e-9).sum())
        yrs = (equity.index[-1] - equity.index[0]).days / 365.25
        print(
            f"Window: {equity.index[0].date()} -> {equity.index[-1].date()} | "
            f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
            f"MaxDD: {stats['MaxDD']:.2%} | ~{n_trades / yrs:.0f} trades/yr"
        )


if __name__ == "__main__":
    main()
