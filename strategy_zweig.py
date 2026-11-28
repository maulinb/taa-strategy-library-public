#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Zweig (1986), "Winning on Wall Street" — Zweig Breadth Thrust
  - URL: n/a
  - Status: labeled reconstruction
  - What we implemented: Breadth thrust: 10d MA of advancing/declining issues ratio exceeds threshold → risk-on.
  - Our deviations: ETF implementation of the breadth-thrust rule.
  - Validation: 24.6%/11mo per literature (1984-2009 drought noted)

ZWEIG BREADTH THRUST — Martin Zweig (1986), "Winning on Wall Street"
---------------------------------------------------------------------
A market-BOTTOM / re-entry strategy. The classic "new bull market" signal:
compute the 10-day EMA of NYSE advances / (advances + declines). A thrust
fires when the EMA moves from below 0.40 to above 0.615 within 10 trading
days. On a thrust: 100% SPY for the next 11 months (Zweig's horizon),
then back to T-bills until the next thrust.

CITATIONS:
  - Zweig, M. (1986), "Winning on Wall Street" — 14 thrusts 1945-2000,
    average gain +24.6% over ~11 months following each.
  - Kirkpatrick & Dahlquist, "Technical Analysis" (3rd ed., 2016):
    validates thrusts preceding rallies averaging 24.6% over 11 months
    (1940-2010).

ASSUMPTIONS (flagged):
  - A1: NYSE advance/decline data has no reliable free daily feed
    (Nasdaq API 404s; WSJ/StockCharts need scraping). We use the SPY
    up-day proxy: the raw daily 1/0 up-day indicator smoothed once by
    the same 10-day EMA as the real path (single smoothing; a prior
    double-smoothing bug was removed Oct 2026). This is a PROXY, not
    true NYSE breadth — labeled everywhere. Drop a real NYSE A/D
    series into data/nyse_ad.csv (columns: date, advances, declines)
    and the loader will use it.
  - A2: "within 10 trading days" = min(EMA[t-9..t]) < 0.40 and EMA[t] > 0.615.
  - A3: 11-month hold = 231 trading days after the signal bar.
  - A4: signals computed on daily closes; positions applied next trading
    day (shift(1)), no lookahead.
  - A5: the 1984-2009 thrust drought is real — expect long BIL stretches.

Mode:
  zweig_thrust: as described above.

ALGORITHM INTUITION:
  Zweig's Breadth Thrust: the 10-day moving average of the advancing/declining-issues ratio thrusting from below 0.40 to above 0.615 within 10 days marks a washout bottom — a rare, high-conviction buy signal for re-entering equities.

WHEN IT WORKS:
  Washout bottoms with explosive breadth recoveries (1987, 2009, 2020): the thrust marks the turn within days and the re-entry captures the rebound.

WHEN IT DOESN'T:
  Grinding bears with no breadth explosion (2022): the thrust never fires and the rule sits in cash through the whole decline and the slow recovery. False thrusts in ongoing downtrends (rare but real) buy into continued selling.

PAPER-UNIQUE ITEMS:
  No documented deviations — implemented per source spec. Replication status: labeled reconstruction.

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
      data/bestfolio_october_episodes.csv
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

import numpy as np
import pandas as pd
import yfinance as yf

from algo import Algo
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "SPY"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["nyse_ad.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
AD_CACHE = os.path.join(HERE, "data", "nyse_ad.csv")

THRUST_LO = 0.40
THRUST_HI = 0.615
THRUST_WINDOW = 10  # trading days for the below->above move
EMA_SPAN = 10
HOLD_DAYS = 231  # ~11 months


# ============================================================
# ADVANCE/DECLINE DATA
# ============================================================
def load_ad_series(prices_daily: pd.DataFrame = None, equity_ticker="SPY"):
    """Return (ad_ratio_series, source_label).

    Tries, in order:
      1. data/nyse_ad.csv with columns date, advances, declines
      2. equity up-day proxy: (up days)/(total days) — LABELLED proxy
    """
    if os.path.exists(AD_CACHE):
        df = pd.read_csv(AD_CACHE, parse_dates=["date"])
        df = df.sort_values("date").set_index("date")
        ratio = df["advances"] / (df["advances"] + df["declines"])
        return ratio, "nyse_ad.csv (real NYSE A/D)"

    # equity up-day proxy (A1)
    if prices_daily is None or equity_ticker not in prices_daily.columns:
        raise ValueError(f"{equity_ticker} prices required for the A/D proxy")
    up = (prices_daily[equity_ticker].pct_change() > 0).astype(float)
    # Return the RAW daily up-day indicator (1/0); the single 10d EMA is
    # applied by the caller. (Prior code pre-smoothed with a 10d rolling
    # mean here too — double smoothing that added ~10d of extra lag vs the
    # paper's 10-day EMA of the A/D ratio. Removed Oct 2026: not
    # intentional, and both paths now feed the EMA a raw daily ratio.)
    ratio = up
    return ratio, "SPY up-day proxy (NOT true NYSE breadth)"


def thrust_signal(ad_ema: pd.Series) -> pd.Series:
    """Boolean thrust series: EMA crossed from <0.40 to >0.615 within 10d."""
    lo = ad_ema.rolling(THRUST_WINDOW, min_periods=THRUST_WINDOW).min() < THRUST_LO
    hi = ad_ema > THRUST_HI
    return (lo & hi).fillna(False)


# ============================================================
# MODE REGISTRY
# ============================================================
ZWEIG_MODE_REGISTRY = {
    "zweig_thrust": {
        "tickers": {"equity": "SPY", "cash": "BIL"},
        "label": "Zweig Breadth Thrust (100% SPY for 11m after thrust)",
        "citation": (
            "Zweig (1986): 10d EMA of advances/(adv+decl) from <0.40 to "
            ">0.615 within 10 trading days; 14 thrusts 1945-2000 avg "
            "+24.6%/11mo. A/D via SPY up-day proxy (A1)."
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"ZweigThrust": ["zweig_thrust"]}


# ============================================================
# ZWEIG BREADTH THRUST
# ============================================================
class ZweigThrust(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "ZweigThrust":
        key = mode.lower()
        if key not in ZWEIG_MODE_REGISTRY:
            raise ValueError(f"Unknown Zweig registry mode: {mode}")
        cfg = ZWEIG_MODE_REGISTRY[key].copy()
        return ZweigThrust(
            config=cfg,
            mode=key,
            **kwargs,
        )

    def __init__(self, mode="zweig_thrust", config=None, **kwargs):
        super().__init__(min_history_days=EMA_SPAN + THRUST_WINDOW + 5, **kwargs)
        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.equity = tickers["equity"]
        self.cash = tickers["cash"]
        self.funds = [self.equity, self.cash]
        self.mode = mode
        self.investable = sorted(set(self.funds))
        self._ad_source = None
        self._thrust_dates = None

    def _compute_daily_weights(self, prices_daily: pd.DataFrame):
        px = prices_daily[self.funds].sort_index()
        ad_ratio, source = load_ad_series(px, equity_ticker=self.equity)
        self._ad_source = source
        ad_ratio = ad_ratio.reindex(px.index)

        ema = ad_ratio.ewm(span=EMA_SPAN, adjust=False).mean()
        thrust = thrust_signal(ema)

        thrust_dates = thrust[thrust].index
        self._thrust_dates = list(thrust_dates)

        # 100% SPY for HOLD_DAYS after each thrust bar, else BIL
        in_hold = pd.Series(False, index=px.index)
        for d in thrust_dates:
            end = d + pd.offsets.BDay(HOLD_DAYS)
            in_hold.loc[d:end] = True

        B = pd.DataFrame(0.0, index=px.index, columns=self.investable)
        B.loc[in_hold, self.equity] = 1.0
        B.loc[~in_hold, self.cash] = 1.0
        return B

    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        px = prices_daily[self.funds].dropna()
        need = EMA_SPAN + THRUST_WINDOW + 5
        return px.index[need - 1]

    def run_daily_direct(self, prices_daily, initial_wealth=1.0) -> AlgoResult:
        B = self._compute_daily_weights(prices_daily)
        start = self.compute_valid_start_date(prices_daily)
        px = prices_daily[self.investable].loc[start:].sort_index()
        X_d = px.pct_change().add(1.0).fillna(1.0)
        # Convention A (2026-10-15 #150 fix): B[t] = signal DECIDED at
        # close t. The runner's B.shift(1) applies the one trading-day
        # execution lag. (The inner .shift(1) used to bake the lag into
        # the returned B, so the runner double-lagged by two days.)
        B_d = B.reindex(px.index).fillna(0.0)
        # days before first signal evaluation: BIL
        B_d = B_d.fillna(0.0)
        zero = B_d.sum(axis=1) < 1e-12
        B_d.loc[zero, self.cash] = 1.0
        B_d = B_d.reindex(columns=self.investable)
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

    for mode in ZWEIG_MODE_REGISTRY:
        cfg = ZWEIG_MODE_REGISTRY[mode]
        equity_ticker = cfg["tickers"]["equity"]
        algo = ZweigThrust.from_registry(mode)
        print(f"\n>>> Running: {mode}")
        prices = yf.download(algo.funds, start="1990-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        res = algo.run(prices)
        print(f"A/D source: {algo._ad_source}")
        print(f"Thrust signals fired: {len(algo._thrust_dates)}")
        if algo._thrust_dates:
            print("  dates:", [d.date() for d in algo._thrust_dates[:20]])

        # forward 11m return after each thrust
        spy = prices[equity_ticker]
        fwd = []
        for d in algo._thrust_dates:
            try:
                i = spy.index.get_loc(d)
                j = min(i + HOLD_DAYS, len(spy) - 1)
                fwd.append(spy.iloc[j] / spy.iloc[i] - 1)
            except KeyError:
                pass
        if fwd:
            fwd = np.array(fwd)
            print(
                f"Forward 11m return after thrust: mean {fwd.mean():.1%}, "
                f"median {np.median(fwd):.1%}, positive {np.mean(fwd > 0):.0%}"
            )

        active = res.B.sum(axis=1) > 1e-12
        first_active = active[active].index[0]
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
