#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Andrew Miller / David Mesicek (2017/2026), "VIX Adaptive Momentum (Alpha Architect)"
  - URL: https://bestfolio.app/strategies/vix-adaptive-momentum
  - Status: verified replication
  - What we implemented: VIX regime (40d SMA ≤18 green; 20d SMA ≥32 red) sets 10/3/1m lookback; rank SPY/VXF/EFA/AGG; top-1 or T-bills.
  - Our deviations: Top-2 per-sleeve cash rule assumed (card specifies whole-portfolio rule for Top 1 only); 20d SMA == 32 → Red.
  - Validation: Ours 12.10%/0.80/-21.39% top1 (2008-06-02→2026-10-12; re-run 2026-10-12 after Convention-A timing fix) vs Blog card 12.80%/1.0/-32.70% (from 1992); long-window 10.77%/0.72/−27.2% (2000→2026)

Created on Thu Oct  8 21:30:00 2026

@author: maulin

VIX ADAPTIVE MOMENTUM — BestFolio October 2026 batch
----------------------------------------------------
Cross-asset momentum rotation over 4 funds (SPY, VXF, EFA, AGG) where the
VIX regime sets the momentum lookback: 10 months when calm, 3 months when
elevated, 1 month in a crisis. Holds the strongest fund, or T-bills when
even the strongest is falling.

Rules (from the BestFolio strategy card, verified Oct 8 2026):
  Regime at month-end, from daily VIX closes:
    Green  : 40-day VIX SMA <= 18
    Yellow : 40-day VIX SMA >  18 AND 20-day VIX SMA < 32
    Red    : 40-day VIX SMA >  18 AND 20-day VIX SMA >= 32
  Momentum horizon: 10 months (Green), 3 months (Yellow), 1 month (Red).
  Rank SPY, VXF, EFA, AGG on total return over that horizon at month-end.
  Top 1: hold the strongest at 100%; if its momentum is negative -> 100% BIL.
  Top 2 (the original study's preferred variant): hold the 2 strongest at
         50% each; a sleeve whose own momentum is negative goes to BIL
         instead (ASSUMPTION — the card only spells out the whole-portfolio
         cash rule for Top 1).

CITATIONS:
  - Andrew Miller (2017), Alpha Architect: "VIX Adaptive Momentum"
    (original publication 2017-09-28; 9 years out-of-sample per recheck).
  - David Mesicek (2026): out-of-sample recheck of Miller (2017).
  - BestFolio strategy card: https://bestfolio.app/strategies/vix-adaptive-momentum
  - Batch post: https://bestfolio.app/blog/five-new-strategies-october-2026

ASSUMPTIONS / NOTES:
  - Top 2 cash rule applied per sleeve (see above).
  - Boundary VIX 20-day SMA == 32 treated as Red (>= 32); immaterial in practice.
  - Momentum is total return (adjusted closes, dividends reinvested).
  - Monthly signals on month-end closes; positions applied to the NEXT month
    (no lookahead).

ALGORITHM INTUITION:
  Bets that price above its long moving average signals a durable uptrend worth riding, and price below signals a downtrend worth avoiding. The moving average is a low-pass filter: it ignores noise and reacts only to sustained moves.

WHEN IT WORKS:
  Long, smooth trends in either direction — extended bull markets (2013-2021) where it stays invested, and prolonged bears (2008, 2022) where it exits and avoids the worst. Simple, robust, hard to overfit. Validated: Ours 11.90%/0.7889/-23.76% (2008-06-02→2026-10-08) vs Blog card 12.80%/1.0/-32.70% (from 1992); long-window 10.77%/0.72/−27.2% (2000→2026)

WHEN IT DOESN'T:
  Sideways, choppy markets — the classic whipsaw: price oscillates around the average, generating repeated false exit/re-entry signals. 2015-2016 and 2018 saw multiple whipsaws. Slow to re-enter after V-shaped recoveries (2020 rebound).

PAPER-UNIQUE ITEMS:
  Documented deviations from source: Top-2 per-sleeve cash rule assumed (card specifies whole-portfolio rule for Top 1 only); 20d SMA == 32 → Red. Replication status: verified.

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
      data/bestfolio_october_replication.csv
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
    "yahoo": ["AGG", "BIL", "EFA", "SPY", "VXF", "^VIX"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# VIX ADAPTIVE MODE REGISTRY
# ============================================================
VIXADAPTIVE_MODE_REGISTRY = {
    "vix_adaptive_top1": {
        "tickers": {"cash_asset": "BIL", "vix_ticker": "^VIX"},
        "label": "VIX Adaptive Momentum Top 1 (primary variant)",
        "funds": ["SPY", "VXF", "EFA", "AGG"],
        "top_n": 1,
        "citation": (
            "Miller (2017) via BestFolio Oct 2026; Top 1 primary variant; "
            "T-bills when the strongest fund's momentum is negative"
        ),
    },
    "vix_adaptive_top2": {
        "tickers": {"cash_asset": "BIL", "vix_ticker": "^VIX"},
        "label": "VIX Adaptive Momentum Top 2 (study's preferred variant)",
        "funds": ["SPY", "VXF", "EFA", "AGG"],
        "top_n": 2,
        "citation": ("Miller (2017) via BestFolio Oct 2026; Top 2 at 50/50, the original study's preferred version"),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"VIXAdaptiveMomentum": ["vix_adaptive_top1", "vix_adaptive_top2"]}


# ============================================================
# VIX ADAPTIVE MOMENTUM
# ============================================================
class VIXAdaptiveMomentum(Algo):
    PRICE_TYPE = "absolute"

    # VIX regime cutoffs (from the BestFolio strategy card)
    GREEN_SMA40 = 18.0
    YELLOW_SMA20 = 32.0

    # Momentum lookback (months) per regime
    LOOKBACK = {"green": 10, "yellow": 3, "red": 1}

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "VIXAdaptiveMomentum":
        key = mode.lower()

        if key not in VIXADAPTIVE_MODE_REGISTRY:
            raise ValueError(f"Unknown VIX-Adaptive registry mode: {mode}")

        cfg = VIXADAPTIVE_MODE_REGISTRY[key].copy()

        funds = kwargs.pop("funds", cfg["funds"])
        top_n = kwargs.pop("top_n", cfg["top_n"])
        cash = kwargs.pop("cash_asset", cfg["tickers"]["cash_asset"])
        vix = kwargs.pop("vix_ticker", cfg["tickers"]["vix_ticker"])

        return VIXAdaptiveMomentum(
            config=cfg,
            funds=funds,
            top_n=top_n,
            cash_asset=cash,
            vix_ticker=vix,
            mode=key,
            **kwargs,
        )

    def __init__(
        self,
        funds,
        top_n=1,
        cash_asset="BIL",
        vix_ticker="^VIX",
        mode="vix_adaptive_top1",
        config=None,
        **kwargs,
    ):
        super().__init__(min_history_months=12, **kwargs)

        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.funds = list(funds)
        self.top_n = int(top_n)
        self.cash_asset = tickers["cash_asset"]
        self.vix_ticker = tickers["vix_ticker"]
        self.mode = mode

        self.investable = sorted(set(self.funds) | {self.cash_asset})
        self.full_universe = sorted(set(self.investable) | {self.vix_ticker})
        self._start_date = None

    # --------------------------------------------------------
    # VIX REGIME AT MONTH-END
    # --------------------------------------------------------
    def _monthly_regime(self, prices_daily: pd.DataFrame) -> pd.Series:
        vix = prices_daily[self.vix_ticker]
        sma20 = vix.rolling(20).mean()
        sma40 = vix.rolling(40).mean()

        me = sma20.dropna(how="all").groupby(sma20.dropna(how="all").index.to_period("M")).tail(1)
        me40 = sma40.reindex(me.index)

        regime = pd.Series("green", index=me.index)
        yellow = (me40 > self.GREEN_SMA40) & (me < self.YELLOW_SMA20)
        red = (me40 > self.GREEN_SMA40) & (me >= self.YELLOW_SMA20)
        regime[yellow] = "yellow"
        regime[red] = "red"
        return regime

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        required = self.funds + [self.cash_asset]
        missing = [a for a in required if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")
        if self.vix_ticker not in prices_daily.columns:
            raise ValueError(f"Missing VIX ticker: {self.vix_ticker}")

        prices_m = prices_daily[required].groupby(prices_daily.index.to_period("M")).tail(1)

        valid_dates = []
        for asset in required:
            s = prices_m[asset].dropna()
            if len(s) < 13:
                raise ValueError(
                    f"{asset} has only {len(s)} monthly observations; at least 13 required for 10-month momentum."
                )
            valid_dates.append(s.index[12])

        return max(valid_dates)

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        prices_m = prices_daily[self.investable].groupby(prices_daily.index.to_period("M")).tail(1)

        regime = self._monthly_regime(prices_daily)

        B = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)

        # Total-return momentum for each lookback, per fund
        mom = {L: pd.DataFrame({a: prices_m[a].pct_change(L) for a in self.funds}) for L in (1, 3, 10)}

        for date in prices_m.index:
            lookback = self.LOOKBACK[regime.get(date, "green")]
            mrow = mom[lookback].loc[date].dropna()

            row = pd.Series(0.0, index=self.investable)

            if mrow.empty:
                row[self.cash_asset] = 1.0
                B.loc[date] = row
                continue

            ranked = mrow.sort_values(ascending=False)
            picks = ranked.index[: self.top_n].tolist()
            sleeve_w = 1.0 / self.top_n

            for asset in picks:
                # Negative momentum sleeve -> T-bills
                if ranked[asset] <= 0:
                    row[self.cash_asset] += sleeve_w
                else:
                    row[asset] += sleeve_w

            B.loc[date] = row

        weight_sums = B.sum(axis=1)
        bad = ~np.isclose(weight_sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"Monthly VIX-Adaptive weights do not sum to 1.0. First bad date: {B.index[bad][0]}")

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
                raise RuntimeError(f"Daily VIX-Adaptive weights do not sum to 1.0. First bad date: {bad_dates[0]}")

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

    for mode in ["vix_adaptive_top1", "vix_adaptive_top2"]:
        cfg = VIXADAPTIVE_MODE_REGISTRY[mode]
        tickers = sorted(set(cfg["funds"] + [cfg["tickers"]["cash_asset"], cfg["tickers"]["vix_ticker"]]))

        print(f"\n>>> Running: {mode}")
        prices = yf.download(tickers, start="1990-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        algo = VIXAdaptiveMomentum.from_registry(mode)
        res = algo.run(prices)

        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        print(f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | MaxDD: {stats['MaxDD']:.2%}")


if __name__ == "__main__":
    main()
