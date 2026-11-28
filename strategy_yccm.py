#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Sihvonen (2024), "Yield Curve Momentum," Review of Finance 28(3), 805-830
  - URL: https://doi.org/10.1093/rof/rfae003
  - NOTE (2026-10-11): docstring previously cited rfad029, which is the wrong paper
    ("Property rights, political connections..."). Sihvonen's "Yield Curve Momentum"
    is rfae003 per OpenAlex. DOI corrected.
  - Status: labeled reconstruction
  - What we implemented: 1m time-series momentum per Treasury maturity bucket on excess returns over T-bills; hold if positive, exit if negative.
  - Our deviations: ETF bucket proxies; none material.
  - Validation: Paper: significant 1m TSMOM 1971-2019; ours not yet validated

Created on Sat Oct 10 02:35:00 2026

YIELD CURVE MOMENTUM — Sihvonen (2024)
---------------------------------------
Markus Sihvonen, "Yield Curve Momentum," Review of Finance 28(3),
805-830.

Rule: 1-month time-series momentum per Treasury maturity bucket —
hold the bucket if its past-month EXCESS return (over T-bills) was
positive, exit to T-bills if negative. The effect is strongest at
short maturities but present across the curve. Sihvonen documents
that past returns predict even controlling for current yields and
macro variables (violates the spanning condition).

Published: statistically significant 1-month TSMOM across
maturities, 1971-2019, "profitably exploited e.g. using futures
contracts". The paper documents the anomaly (per-maturity t-stats),
NOT a packaged strategy backtest — there is no headline CAGR/Sharpe
to replicate. Our numbers below are the honest ETF translation.

THIS IMPLEMENTATION:
  - Universe: SHY (short), IEF (intermediate), TLT (long) as
    maturity buckets; BIL as the T-bill leg / fallback.
  - Monthly: per bucket, trailing 1m excess return over BIL;
    hold buckets with positive excess, equal-weight held buckets;
    100% BIL if none qualify.
  - Month-end signals, applied to the next month (no lookahead).

CITATIONS:
  - Sihvonen (2024), Review of Finance 28(3), 805-830.

ASSUMPTIONS (flagged):
  - A1: ETF buckets (SHY/IEF/TLT) proxy the paper's maturity-sorted
    bond portfolios (paper uses 1971-2019 bond data / futures).
  - A2: equal-weighting of qualifying buckets and 100%-BIL fallback
    are OUR packaging of the documented anomaly.
  - A3: fastest signal in the library (1m lookback) — expect high
    turnover; turnover is reported in validation.

EXPECTED PROPERTIES:
  - High turnover by construction (monthly 1m signal on 3 buckets).
  - Weak standalone packaging per the paper — best viewed as a
    sleeve or overlay input, not a core strategy.

ALGORITHM INTUITION:
  Bets that bond returns are forecastable from carry (term/credit spreads), trend (bond momentum), or equity-gated regimes (flight-to-safety). Duration is the lever: long duration when conditions favor bonds, short when they don't.

WHEN IT WORKS:
  Clear rate regimes — falling-rate environments (2008, 2019-2020) where long duration pays massively. Equity-hedge variants capture the flight-to-safety bid during equity stress.

WHEN IT DOESN'T:
  Rising-rate shocks (2022) — the worst bond bear market in history broke most bond-timing models that assumed bonds hedge equities. Bond momentum specifically has been in drawdown since the early 2000s per Hoffstein's own caveat.

PAPER-UNIQUE ITEMS:
  No documented deviations — implemented per source spec. Replication status: labeled reconstruction.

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

import numpy as np
import pandas as pd
import yfinance as yf

from algo import Algo
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "IEF", "SHY", "TLT"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# YCCM MODE REGISTRY
# ============================================================
YCCM_MODE_REGISTRY = {
    "yccm_1m": {
        "tickers": {"cash": "BIL"},
        "label": "Yield Curve Momentum (1m TSMOM per bucket, excess over BIL)",
        "buckets": ["SHY", "IEF", "TLT"],
        "lookback_months": 1,
        "citation": (
            "Sihvonen (2024), RoF 28(3): hold each maturity bucket if "
            "its past-month excess return over T-bills is positive, "
            "else T-bills. Equal-weight packaging is ours."
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"YieldCurveMomentum": ["yccm_1m"]}


# ============================================================
# YIELD CURVE MOMENTUM
# ============================================================
class YieldCurveMomentum(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "YieldCurveMomentum":
        key = mode.lower()
        if key not in YCCM_MODE_REGISTRY:
            raise ValueError(f"Unknown YCCM registry mode: {mode}")
        cfg = YCCM_MODE_REGISTRY[key].copy()
        return YieldCurveMomentum(
            config=cfg,
            buckets=kwargs.pop("buckets", cfg["buckets"]),
            cash=kwargs.pop("cash", cfg["tickers"]["cash"]),
            lookback_months=kwargs.pop("lookback_months", cfg["lookback_months"]),
            mode=key,
            **kwargs,
        )

    def __init__(self, buckets, cash="BIL", lookback_months=1, mode="yccm_1m", config=None, **kwargs):
        super().__init__(min_history_months=lookback_months + 1, **kwargs)
        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.buckets = list(buckets)
        self.cash = tickers["cash"]
        self.lookback_months = int(lookback_months)
        self.mode = mode
        self.funds = self.buckets + [self.cash]
        self.investable = sorted(set(self.funds))
        self._start_date = None

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.funds if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")
        prices_m = prices_daily[self.funds].groupby(prices_daily.index.to_period("M")).tail(1)
        need = self.lookback_months + 1
        valid_dates = []
        for asset in self.funds:
            s = prices_m[asset].dropna()
            if len(s) < need:
                raise ValueError(f"{asset} has only {len(s)} monthly observations; at least {need} required.")
            valid_dates.append(s.index[need - 1])
        return max(valid_dates)

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        prices_m = prices_daily[self.funds].groupby(prices_daily.index.to_period("M")).tail(1)

        ret1 = prices_m.pct_change(self.lookback_months)
        # Excess return of each bucket over T-bills
        excess = ret1[self.buckets].sub(ret1[self.cash], axis=0)

        B = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)

        for date in prices_m.index:
            erow = excess.loc[date]
            if erow.isna().any():
                continue  # warmup: no position
            held = [b for b in self.buckets if erow[b] > 0]
            row = pd.Series(0.0, index=self.investable)
            if held:
                w = 1.0 / len(held)
                for b in held:
                    row[b] = w
            else:
                row[self.cash] = 1.0
            B.loc[date] = row

        weight_sums = B.sum(axis=1)
        nonzero = weight_sums > 1e-12
        bad = nonzero & ~np.isclose(weight_sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"Monthly YCCM weights do not sum to 1.0. First bad date: {B.index[bad][0]}")
        return B

    # --------------------------------------------------------
    # DAILY EXECUTION
    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily: pd.DataFrame, initial_wealth: float = 1.0) -> AlgoResult:
        monthly_weights = self._compute_monthly_weights(prices_daily)
        start_date = self.compute_valid_start_date(prices_daily)
        self._start_date = start_date

        px = prices_daily[self.investable].loc[start_date:].sort_index()
        X_d = px.pct_change().add(1.0).fillna(1.0)

        combined_index = monthly_weights.index.union(px.index).sort_values()
        B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)
        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(f"Daily YCCM weights do not sum to 1.0. First bad date: {bad_dates[0]}")
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)


# ============================================================
# MAIN
# ============================================================
def main():
    from utils_plotting import compute_stats

    for mode in YCCM_MODE_REGISTRY:
        algo = YieldCurveMomentum.from_registry(mode)
        universe = algo.funds
        print(f"\n>>> Running: {mode}")
        prices = yf.download(universe, start="2005-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        res = algo.run(prices)

        active = res.B.sum(axis=1) > 1e-12
        first_active = active[active].index[0]
        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).loc[first_active:]
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)

        # Turnover: fraction of month-ends where the allocation changed
        Bm = res.B.groupby(res.B.index.to_period("M")).tail(1)
        Bm = Bm.loc[Bm.sum(axis=1) > 1e-12]
        changes = (Bm.diff().abs().sum(axis=1) > 1e-8).mean()

        print(
            f"Window: {equity.index[0].date()} -> {equity.index[-1].date()} | "
            f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
            f"MaxDD: {stats['MaxDD']:.2%}"
        )
        print(f"Turnover: allocation changed on {changes:.1%} of month-ends")


if __name__ == "__main__":
    main()
