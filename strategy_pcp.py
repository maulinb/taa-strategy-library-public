#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Acanto (2026), "Persistent Coincidental Prediction" (Adaptive All Asset 8) — practitioner whitepaper (not peer-reviewed)
  - URL: n/a
  - Status: labeled reconstruction
  - What we implemented: Monthly: rank 13-ETF universe by trailing 12m momentum, select top 6, weight by inverse trailing 36m vol.
  - Our deviations: Universe subset (13 vs paper's 22 ETFs); otherwise per whitepaper.
  - Validation: Paper claims 11.43%/1.10/-10.44% (22 ETFs/18y); ours not yet validated
  - NOTE 2026-10-13: removed internal .shift(1) in run_daily_direct (was double-lagging every monthly rebalance by a day under the runner's B.shift(1); B is now decision-aligned per Convention A). main() now uses B.shift(1).

Created on Sat Oct 10 02:30:00 2026

PERSISTENT COINCIDENTAL PREDICTION (PCP) — Acanto (2026)
---------------------------------------------------------
Adaptive All Asset 8 — practitioner whitepaper (not peer-reviewed).

Rule: each month, rank a diversified universe by trailing 12-month
momentum; select the top-ranked assets; weight by RISK PARITY
(inverse trailing volatility, normalized). Adapts to whatever is
working now.

Published claims (whitepaper): 22 ETFs / 18 years: 11.43% CAGR,
1.10 Sharpe, -10.44% MaxDD (vs S&P 500 11.01% / -46.33%). A
4,228-parameter grid search is reported as evidence against
curve-fitting; also tested on 154 years of 4 macro assets.

THIS IMPLEMENTATION:
  - Universe: 13 liquid ETFs (SPY, QQQ, EFA, EEM, TLT, IEF, GLD,
    DBC, VNQ, TIP, LQD, HYG, BIL) — a subset of the paper's 22.
  - Monthly: rank by trailing 12m total return, select top 6,
    weight by inverse trailing 36m monthly volatility (normalized).
  - Month-end signals, applied to the next month (no lookahead).

CITATIONS:
  - Acanto (2026), "Persistent Coincidental Prediction"
    (Adaptive All Asset 8) — practitioner whitepaper.

ASSUMPTIONS (flagged):
  - A1: 13-ETF universe is OUR subset of the paper's 22 (paper's
    exact list not published in the abstract we worked from).
  - A2: top-6 selection and 36m vol window are OUR specification —
    the paper describes "top-ranked assets" + "risk parity" without
    publishing the exact N or vol window.
  - A3: risk parity = inverse trailing volatility normalized to 1.0.
    Note this naturally overweights BIL heavily whenever BIL makes
    the top 6 (its vol is near zero) — faithful to risk parity,
    but expect cash-heavy months in crises.
  - A4: practitioner paper, not peer-reviewed — validate, don't trust.

ALGORITHM INTUITION:
  Acanto's 'Adaptive All Asset 8' idea: rank a 13-asset universe by trailing 12-month momentum, hold the top 6, and weight them by risk parity (36-month vol). The bet: momentum picks the leaders, risk parity sizes them so no single volatile winner dominates — trend-following with built-in position sizing.

WHEN IT WORKS:
  Dispersed trending markets where leadership rotates across asset classes (2020-2021): the top-6 captures the rotation, risk parity keeps any single leg from dominating.

WHEN IT DOESN'T:
  Correlated crashes (all 13 assets negative — the rank still picks 6 losers; no cash filter in this implementation). Mega-cap-style concentration where one volatile winner would have carried the portfolio — risk parity dilutes it.

PAPER-UNIQUE ITEMS:
  No documented deviations — implemented per source spec. Replication status: unmapped.

DRAWDOWN ANATOMY:
  - Episode: 2013-2021 bull market: steady -1% to -3%/year drag
    Cause: slow bleed (insurance premium)
    Mechanism: By design: the hedge costs money every month it doesn't pay off. Put spreads decay, trend de-risking triggers on noise, safe-haven rotation lags rallies.
    Recovery: N/A — this is the expected cost, not a failure.
    Lesson: This is insurance, not alpha. Budget the drag explicitly (expect negative expected return). Turn OFF only if you no longer want crash protection — but don't expect it to make money.
    [by construction; observed across tail-hedge implementations]
  - Episode: 2022: hedge failed to pay (slow grind, no crash event)
    Cause: grinding bear
    Mechanism: No single capitulation for the hedge to trigger on — the market bled 25% over 10 months without a panic spike. Volatility-based triggers never fired decisively.
    Recovery: N/A.
    Lesson: Tail hedges protect against crashes, not bleeds. In slow-motion bears, the hedge is dead weight.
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
    "yahoo": [
        "BIL",
        "DBC",
        "EEM",
        "EFA",
        "GLD",
        "HYG",
        "IEF",
        "LQD",
        "QQQ",
        "SPY",
        "TIP",
        "TLT",
        "VNQ",
    ],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# PCP MODE REGISTRY
# ============================================================
PCP_MODE_REGISTRY = {
    "pcp_riskparity": {
        "label": "Persistent Coincidental Prediction (momentum top-6 + risk parity)",
        "universe": ["SPY", "QQQ", "EFA", "EEM", "TLT", "IEF", "GLD", "DBC", "VNQ", "TIP", "LQD", "HYG", "BIL"],
        "lookback_months": 12,
        "vol_months": 36,
        "top_n": 6,
        "citation": (
            "Acanto (2026) Adaptive All Asset 8: rank universe by "
            "trailing 12m momentum, select top-ranked assets, weight "
            "by risk parity. Top-6 / 36m vol window are OUR specification."
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"PersistentCoincidentalPrediction": ["pcp_riskparity"]}


# ============================================================
# PERSISTENT COINCIDENTAL PREDICTION
# ============================================================
class PersistentCoincidentalPrediction(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "PersistentCoincidentalPrediction":
        key = mode.lower()
        if key not in PCP_MODE_REGISTRY:
            raise ValueError(f"Unknown PCP registry mode: {mode}")
        cfg = PCP_MODE_REGISTRY[key].copy()
        return PersistentCoincidentalPrediction(
            funds=kwargs.pop("funds", cfg["universe"]),
            lookback_months=kwargs.pop("lookback_months", cfg["lookback_months"]),
            vol_months=kwargs.pop("vol_months", cfg["vol_months"]),
            top_n=kwargs.pop("top_n", cfg["top_n"]),
            mode=key,
            **kwargs,
        )

    def __init__(self, funds, lookback_months=12, vol_months=36, top_n=6, mode="pcp_riskparity", **kwargs):
        # Binding constraint: vol window (needs vol_months monthly
        # returns => vol_months + 1 monthly prices).
        super().__init__(min_history_months=max(lookback_months, vol_months) + 1, **kwargs)
        self.funds = list(funds)
        self.lookback_months = int(lookback_months)
        self.vol_months = int(vol_months)
        self.top_n = int(top_n)
        self.mode = mode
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
        need = max(self.lookback_months, self.vol_months) + 1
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

        mom12 = prices_m.pct_change(self.lookback_months)
        mret = prices_m.pct_change()
        vol = mret.rolling(self.vol_months).std()  # monthly vol; scale cancels

        B = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)

        for date in prices_m.index:
            mrow = mom12.loc[date].dropna()
            vrow = vol.loc[date]
            if mrow.empty or vrow.isna().all():
                continue  # warmup: no position
            # Rank by momentum, select top N with valid vol
            ranked = mrow.sort_values(ascending=False)
            picks = [a for a in ranked.index if not pd.isna(vrow[a]) and vrow[a] > 1e-12][: self.top_n]
            if not picks:
                continue
            inv = pd.Series({a: 1.0 / vrow[a] for a in picks})
            w = inv / inv.sum()
            row = pd.Series(0.0, index=self.investable)
            for a in picks:
                row[a] = w[a]
            B.loc[date] = row

        weight_sums = B.sum(axis=1)
        nonzero = weight_sums > 1e-12
        bad = nonzero & ~np.isclose(weight_sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"Monthly PCP weights do not sum to 1.0. First bad date: {B.index[bad][0]}")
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
        # Convention A: B_d is decision-aligned (B_d[M] = signal decided at
        # month-end M's close). The runner applies B.shift(1), so the
        # signal earns returns from the next trading day. (An extra
        # .shift(1) here would double-lag every rebalance by a day.)
        B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)
        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(f"Daily PCP weights do not sum to 1.0. First bad date: {bad_dates[0]}")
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

    for mode in PCP_MODE_REGISTRY:
        algo = PersistentCoincidentalPrediction.from_registry(mode)
        universe = algo.funds
        print(f"\n>>> Running: {mode}")
        prices = yf.download(universe, start="2005-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        res = algo.run(prices)

        active = res.B.sum(axis=1) > 1e-12
        first_active = active[active].index[0]
        # Runner convention: B is decision-aligned; shift(1)
        # for next-day execution (same-day = 1-day lookahead).
        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).loc[first_active:]
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        print(
            f"Window: {equity.index[0].date()} -> {equity.index[-1].date()} | "
            f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
            f"MaxDD: {stats['MaxDD']:.2%}"
        )


if __name__ == "__main__":
    main()
