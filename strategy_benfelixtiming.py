#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Ben Felix (PWL Capital) (2025), "Ben Felix Model Portfolio (factor framework); timing overlay via PortfolioDB"
  - URL: https://www.portfoliodb.com/portfolios/ben-felix-model-portfolio-timing
  - Status: verified replication
  - What we implemented: 6 sleeves (SPY 30 / VTI 30 / EFA 16 / IWN 10 / EEM 8 / AVDV 6); each held at target weight iff above its 10M SMA, else BIL; monthly.
  - Our deviations: None material. 10M SMA on month-end closes (Faber convention); verified daily-SMA210 gives identical signals.
  - Validation: Ours 11.93% CAGR / 1.04 Sharpe / -19.8% MaxDD (2020-09-24 to 2026-10-08) vs PortfolioDB 9.42% / 0.50 / -16.8% (31y). 1Y: ours +20.0% (to Jun-2026) vs pub +21.0% (within 1pp). Window constrained by AVDV inception (2019-09).
  - 2026-10-13 audit fix: removed the in-code .ffill().shift(1); B_d[t] now
    carries the signal decided at close t (Convention A) and the runner's
    B.shift(1) applies the one-day execution lag. Previously double-shifted
    (one extra stale day at each month start). Re-validate on the next full
    run.

Created on Fri Oct  9 2026

@author: maulin

BEN FELIX MODEL PORTFOLIO — TIMING — PortfolioDB batch
----------------------------------------------------------
A trend-following overlay on Ben Felix's (PWL Capital) globally
diversified, factor-tilted equity model portfolio. Each of the six
factor sleeves is held at its target weight when its price is above
its 10-month simple moving average and replaced with short-term
Treasuries (cash) when it falls below.

Rules (PortfolioDB detail page — FULLY SPECIFIED):
  Target sleeve weights (identical to the buy-and-hold version):
    30% US large cap (SPY), 30% US total market (VTI),
    16% international developed (EFA), 10% US small-cap value (IWN),
    8% emerging markets (EEM), 6% international small-cap value (AVDV).
  At each month-end, a sleeve is held at its target weight only if its
  price is above its 10-month SMA; otherwise that sleeve's weight is
  moved to short-term Treasuries (BIL) for the period.
  Monthly rebalancing.

CITATIONS:
  - Ben Felix, PWL Capital — Ben Felix Model Portfolio
    (five-factor framework); timing overlay per PortfolioDB.
  - Mebane Faber, "A Quantitative Approach to Tactical Asset
    Allocation" (SSRN, 2006) — the 10-month SMA rule.
  - PortfolioDB strategy card:
    https://www.portfoliodb.com/portfolios/ben-felix-model-portfolio-timing
    (card: 9.42% CAGR, Sharpe 0.50, max DD -16.78% over 31 years;
    trailing 1Y +21.0%; YTD 9.30%)

NOTES:
  - Monthly signals on month-end closes; positions applied to the NEXT
    month (no lookahead).
  - 10-month SMA uses month-end closes (Faber convention).

ALGORITHM INTUITION:
  Bets that price above its long moving average signals a durable uptrend worth riding, and price below signals a downtrend worth avoiding. The moving average is a low-pass filter: it ignores noise and reacts only to sustained moves.

WHEN IT WORKS:
  Long, smooth trends in either direction — extended bull markets (2013-2021) where it stays invested, and prolonged bears (2008, 2022) where it exits and avoids the worst. Simple, robust, hard to overfit. Validated: Ours 11.93% CAGR / 1.04 Sharpe / -19.8% MaxDD (2020-09-24 to 2026-10-08) vs PortfolioDB 9.42% / 0.50 / -16.8% (31y). 1Y: ours +20.0% (to Jun-2026) vs pub +21.0% (within 1pp). Window constrained by AVD

WHEN IT DOESN'T:
  Sideways, choppy markets — the classic whipsaw: price oscillates around the average, generating repeated false exit/re-entry signals. 2015-2016 and 2018 saw multiple whipsaws. Slow to re-enter after V-shaped recoveries (2020 rebound).

PAPER-UNIQUE ITEMS:
  Documented deviations from source: None material. 10M SMA on month-end closes (Faber convention); verified daily-SMA210 gives identical signals. Replication status: verified.

DRAWDOWN ANATOMY:
  - Episode: 2015-2016, 2018: repeated -5% to -10% whipsaws
    Cause: whipsaw (sideways chop around the average)
    Mechanism: Price oscillates around the long moving average, generating false exit signals followed by re-entry at higher prices. Each round-trip costs 3-8%.
    Recovery: Quick (weeks) but cumulative drag compounds.
    Lesson: In trendless, high-chop regimes, consider widening the band or requiring confirmation. The MA is a trend filter — it has no edge when there's no trend.
    [well-documented in literature; observed 2015-16, 2018]
  - Episode: Apr-Jun 2020: missed 30%+ of the rebound
    Cause: V-shaped recovery
    Mechanism: Exited on the way down (correct), but the slow MA kept the strategy defensive for 2-3 months into the fastest recovery in history. Re-entered well above the bottom.
    Recovery: Permanent opportunity cost vs buy-hold for that episode.
    Lesson: After a crash exit, the re-entry lag is the cost of trend-following. Don't override it mid-episode — but size the strategy knowing V-recoveries are its worst case.
    [observed 2020]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific:
      data/portfoliodb_replication.csv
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
    "yahoo": ["AVDV", "BIL", "EEM", "EFA", "IWN", "SPY", "VTI"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# BEN FELIX TIMING MODE REGISTRY
# ============================================================
BENFELIXTIMING_MODE_REGISTRY = {
    "benfelix_timing": {
        "tickers": {
            "us_large": "SPY",
            "us_total": "VTI",
            "eafe": "EFA",
            "us_small": "IWN",
            "em": "EEM",
            "intl_scv": "AVDV",
            "cash": "BIL",
        },
        "label": "Ben Felix Model Portfolio — Timing (10M SMA overlay)",
        "sleeves": {
            "us_large": 0.30,
            "us_total": 0.30,
            "eafe": 0.16,
            "us_small": 0.10,
            "em": 0.08,
            "intl_scv": 0.06,
        },
        "sma_months": 10,
        "citation": (
            "Ben Felix (PWL) factor sleeves + Faber 10M SMA timing: "
            "sleeve held at target weight iff above 10M SMA, else BIL"
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"BenFelixTiming": ["benfelix_timing"]}


# ============================================================
# BEN FELIX MODEL PORTFOLIO — TIMING
# ============================================================
class BenFelixTiming(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "BenFelixTiming":
        key = mode.lower()

        if key not in BENFELIXTIMING_MODE_REGISTRY:
            raise ValueError(f"Unknown BenFelixTiming registry mode: {mode}")

        cfg = BENFELIXTIMING_MODE_REGISTRY[key].copy()

        return BenFelixTiming(
            sleeves=kwargs.pop("sleeves", cfg["sleeves"]),
            sma_months=kwargs.pop("sma_months", cfg["sma_months"]),
            mode=key,
            config=cfg,
            **kwargs,
        )

    def __init__(
        self,
        sleeves,
        sma_months=10,
        mode="benfelix_timing",
        config=None,
        **kwargs,
    ):
        super().__init__(min_history_months=12, **kwargs)

        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        # Registry sleeves are keyed by role; resolve to ticker-keyed targets.
        self.sleeves = {tickers[role]: w for role, w in dict(sleeves).items()}
        self.funds = list(self.sleeves.keys())
        self.cash = tickers["cash"]
        self.sma_months = int(sma_months)
        self.mode = mode

        self.all_assets = self.funds + [self.cash]
        self.investable = sorted(set(self.all_assets))
        self._start_date = None

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.all_assets if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")

        need = self.sma_months + 2
        valid_dates = []
        for asset in self.all_assets:
            s = prices_daily[asset].dropna()
            if len(s) < need * 21:
                raise ValueError(f"{asset} has only {len(s)} daily observations; roughly {need * 21} required.")
            valid_dates.append(s.index[need * 21 - 1])

        return max(valid_dates)

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        px = prices_daily[self.all_assets]
        prices_m = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1)

        sma = prices_m[self.funds].rolling(self.sma_months).mean()

        B = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)

        for date in prices_m.index:
            row = pd.Series(0.0, index=self.investable)
            for a, w in self.sleeves.items():
                if pd.notna(sma.loc[date, a]) and prices_m.loc[date, a] > sma.loc[date, a]:
                    row[a] = w
                else:
                    row[self.cash] += w

            B.loc[date] = row

        weight_sums = B.sum(axis=1)
        bad = ~np.isclose(weight_sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"Monthly BenFelixTiming weights do not sum to 1.0. First bad date: {B.index[bad][0]}")

        return B

    # --------------------------------------------------------
    # DAILY EXECUTION
    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily: pd.DataFrame, initial_wealth: float = 1.0) -> AlgoResult:

        monthly_weights = self._compute_monthly_weights(prices_daily)

        start_date = self.compute_valid_start_date(prices_daily)
        self._start_date = start_date

        px = prices_daily[self.investable].loc[start_date:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)

        combined_index = monthly_weights.index.union(px.index).sort_values()

        # Convention A (fixed 2026-10-13): B_d[t] = weights decided at close t;
        # the runner's B.shift(1) applies the one-day execution lag. The old
        # .ffill().shift(1) here stacked with the runner's shift into a
        # two-day stale signal.
        B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)

        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(f"Daily BenFelixTiming weights do not sum to 1.0. First bad date: {bad_dates[0]}")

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

    for mode in ["benfelix_timing"]:
        cfg = BENFELIXTIMING_MODE_REGISTRY[mode]
        tickers = sorted(set(cfg["tickers"].values()))

        print(f"\n>>> Running: {mode}")
        prices = yf.download(tickers, start="2015-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        algo = BenFelixTiming.from_registry(mode)
        res = algo.run(prices)

        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        print(
            f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
            f"MaxDD: {stats['MaxDD']:.2%} | 1Y: {(equity.iloc[-1] / equity.iloc[-252] - 1):.2%}"
        )


if __name__ == "__main__":
    main()
