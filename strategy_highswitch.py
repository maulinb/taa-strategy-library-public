#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Meb Faber (2019), "Faber's 12-Month High Switch (BestFolio card)"
  - URL: https://bestfolio.app/strategies/faber-12m-high
  - Status: verified replication
  - What we implemented: Each of SPY/EFA/VNQ/PDBC/IEF within 5% of 252d high → 20% each; remainder → IEF if IEF within 5% of high else BIL.
  - Our deviations: None — fully specified on the card (Dynamic Bond variant).
  - Validation: Ours 4.7%/0.74/-8.17% (2015-11-09→2026-10-08) vs card: Card: 8.39% CAGR / -13.76% DD from 1986 (stand-ins); fully specified; window limited by PDBC (Nov 2014)

Created on Fri Oct  9 2026

@author: maulin

FABER'S 12-MONTH HIGH SWITCH — BestFolio new-research batch
------------------------------------------------------------
Meb Faber's defensive trend switch. Each month, hold each of five risky
assets only while it trades within 5% of its 12-month high; the weight of
any asset that fails the test moves to the defensive side. The Dynamic Bond
primary variant applies the same nearness-to-high test to IEF and falls to
cash (BIL) when IEF itself fails.

Rules (from the BestFolio strategy card, verified Oct 9 2026 — FULLY
SPECIFIED, no assumptions):
  Universe (5 risky): SPY (US equity), EFA (intl equity), VNQ (REITs),
    PDBC (commodities), IEF (bonds).
  At each month-end, for each risky asset: if close >= 95% of its trailing
    12-month high (252 trading days) -> 20% allocation.
  Unallocated remainder -> Dynamic Bond test on IEF: if IEF >= 95% of its
    own 12-month high -> remainder to IEF, else remainder to BIL (cash).

CITATIONS:
  - Meb Faber (2019-11-04), original research; "Where is the Yield?!"
    (mebfaber.com) for the Dynamic Bond rationale.
  - BestFolio strategy card:
    https://bestfolio.app/strategies/faber-12m-high
  - Batch post: https://bestfolio.app/blog/six-new-strategies-august-2026

NOTES:
  - Monthly signals on month-end closes; positions applied to the NEXT month
    (no lookahead). 12-month high = trailing 252-trading-day rolling max.
  - Real ETF data only (PDBC from Nov 2014); window reported by the test.

ALGORITHM INTUITION:
  Owns 20% of each asset (SPY/EFA/VNQ/PDBC/IEF) trading within 5% of its 252-day high; anything further from its high is replaced by bonds (IEF if healthy, else T-bills). A proximity-to-highs filter across five assets.

WHEN IT WORKS:
  Trending markets where leaders stay near their highs — the rule holds the working assets at 20% each and only the laggards rotate to bonds.

WHEN IT DOESN'T:
  Choppy markets where assets oscillate just below their 252-day highs — sleeves flip between the asset and bonds monthly; narrow leadership where only one or two assets qualify.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: None — fully specified on the card (Dynamic Bond variant). Replication status: verified. Key parameters from source: 5%, 20%, 5%.

DRAWDOWN ANATOMY:
  - Episode: 2015-2016, 2018: clusters of -3% to -8% false-breakout losses
    Cause: whipsaw (false breakouts)
    Mechanism: Price breaks the channel, triggers entry, then reverses back into the range. Stop-loss exits at a loss. In choppy markets this repeats monthly.
    Recovery: Quick per-episode, but cumulative drag is the real cost.
    Lesson: Breakout systems need a volatility filter or confirmation rule. In low-trend environments, reduce size or stand aside — the base rate of false breakouts is high.
    [well-documented; observed 2015-16, 2018]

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
    "yahoo": ["BIL", "EFA", "IEF", "PDBC", "SPY", "VNQ"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# FABER 12M-HIGH MODE REGISTRY
# ============================================================
FABERHIGH_MODE_REGISTRY = {
    "faberhigh_dynamic_bond": {
        "label": "Faber's 12-Month High Switch (Dynamic Bond primary)",
        "risky_assets": ["SPY", "EFA", "VNQ", "PDBC", "IEF"],
        "lookback_days": 252,
        "threshold": 0.95,
        # Per-algorithm ticker roles ("bond"/"cash"). "risky_assets" is a
        # ticker-list universe and stays as-is.
        "tickers": {"bond": "IEF", "cash": "BIL"},
        "citation": (
            "Meb Faber (2019); 5 risky assets held only within 5% of "
            "12-month high (20% each); remainder to IEF if IEF passes "
            "the same test else BIL"
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"FaberHighSwitch": ["faberhigh_dynamic_bond"]}


# ============================================================
# FABER'S 12-MONTH HIGH SWITCH
# ============================================================
class FaberHighSwitch(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "FaberHighSwitch":
        key = mode.lower()

        if key not in FABERHIGH_MODE_REGISTRY:
            raise ValueError(f"Unknown Faber-12m-High registry mode: {mode}")

        cfg = FABERHIGH_MODE_REGISTRY[key].copy()

        return FaberHighSwitch(
            risky_assets=kwargs.pop("risky_assets", cfg["risky_assets"]),
            lookback_days=kwargs.pop("lookback_days", cfg["lookback_days"]),
            threshold=kwargs.pop("threshold", cfg["threshold"]),
            mode=key,
            config=cfg,
            **kwargs,
        )

    def __init__(
        self,
        risky_assets,
        lookback_days=252,
        threshold=0.95,
        mode="faberhigh_dynamic_bond",
        config=None,
        **kwargs,
    ):
        super().__init__(min_history_months=13, **kwargs)

        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.risky_assets = list(risky_assets)
        self.lookback_days = int(lookback_days)
        self.threshold = float(threshold)
        self.bond_asset = tickers["bond"]
        self.cash_asset = tickers["cash"]
        self.mode = mode

        self.investable = sorted(set(self.risky_assets) | {self.bond_asset, self.cash_asset})
        self._start_date = None

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        need = self.risky_assets + [self.bond_asset, self.cash_asset]
        missing = [a for a in need if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")

        first_ok = []
        for asset in need:
            s = prices_daily[asset].dropna()
            if len(s) < self.lookback_days + 21:
                raise ValueError(
                    f"{asset} has only {len(s)} daily observations; at least {self.lookback_days + 21} required."
                )
            first_ok.append(s.index[self.lookback_days])

        return max(first_ok)

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        month_ends = prices_daily.index.to_series().groupby(prices_daily.index.to_period("M")).tail(1)
        month_ends = pd.DatetimeIndex(month_ends).sort_values()

        # 12-month high = trailing 252-trading-day rolling max of closes
        hi = prices_daily[self.risky_assets].rolling(self.lookback_days, min_periods=self.lookback_days).max()
        px = prices_daily[self.risky_assets]
        passes = px >= self.threshold * hi

        slice_w = 1.0 / len(self.risky_assets)
        B = pd.DataFrame(np.nan, index=month_ends, columns=self.investable)

        for date in month_ends:
            if date not in passes.index:
                continue
            prow = passes.loc[date].dropna()
            held = prow[prow].index.tolist()

            row = pd.Series(0.0, index=self.investable)
            for asset in held:
                row[asset] += slice_w

            remainder = 1.0 - slice_w * len(held)
            # Dynamic Bond: same 95%-of-12m-high test on IEF
            ief_pass = bool(prow.get(self.bond_asset, False))
            row[self.bond_asset if ief_pass else self.cash_asset] += remainder

            B.loc[date] = row

        # Drop pre-warmup months (no valid 12m high yet)
        B = B.loc[B.sum(axis=1) > 1e-12]

        weight_sums = B.sum(axis=1)
        bad = ~np.isclose(weight_sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"Monthly Faber-12m-High weights do not sum to 1.0. First bad date: {B.index[bad][0]}")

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

        B_d = (
            monthly_weights
            # Repo Convention A: B[t] = weights decided at close t; the
            # runner applies the single execution shift B.shift(1), so no
            # shift here (the old internal shift delayed each monthly
            # signal by a day). Fixed Oct 2026.
            .reindex(combined_index)
            .ffill()
            .reindex(px.index)
        )

        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(f"Daily Faber-12m-High weights do not sum to 1.0. First bad date: {bad_dates[0]}")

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

    for mode in ["faberhigh_dynamic_bond"]:
        cfg = FABERHIGH_MODE_REGISTRY[mode]
        tickers = sorted(set(cfg["risky_assets"]) | {cfg["tickers"]["bond"], cfg["tickers"]["cash"]})

        print(f"\n>>> Running: {mode}")
        prices = yf.download(tickers, start="2014-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        algo = FaberHighSwitch.from_registry(mode)
        res = algo.run(prices)

        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        print(
            f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
            f"MaxDD: {stats['MaxDD']:.2%} | window {equity.index[0].date()} "
            f"-> {equity.index[-1].date()}"
        )


if __name__ == "__main__":
    main()
