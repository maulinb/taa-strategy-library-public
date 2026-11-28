#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper/site: Molyboga, Swedroe & Qian (2020), "Short-Term Trend:
      A Jewel Hidden in Daily Returns", Journal of Portfolio Management
      46(3), 80-93. https://doi.org/10.3905/jpm.2020.1.186
      (SSRN working-paper page: https://papers.ssrn.com — search
      "Short-Term Trend: A Jewel Hidden in Daily Returns").
    - Status: LABELED RECONSTRUCTION — the paper is paywalled; this
      implementation is built from the published concept (time-series
      momentum on DAILY returns, short lookbacks, vol-scaled sizing,
      weekly rebalancing) plus the rule specification in the build
      brief. No open summary with exact published figures was found,
      so there is no published number to validate against.
    - What we implemented: per-asset time-series momentum on daily
      ETF closes over 21/63/252-day lookbacks (direction = sign of the
      mean of the three lookback signs); vol-based position sizing
      (each sleeve targeted at 10% annualized vol from 63-day realized
      vol, portfolio scaled by 1/sqrt(N) for ~10% ex-ante vol);
      weekly rebalancing (last trading day of each week) with a
      monthly-rebalance comparison mode; 1-day signal-execution gap
      via the runner's Convention A (B.shift(1)).
    - Our deviations (all flagged [OUR SPEC]):
        * Universe: the paper used ~78 futures contracts across
          equities/bonds/commodities/FX; we use four liquid ETF
          proxies (SPY/TLT/GLD/DBC) available in the repo's price
          caches — no futures data, no FX sleeve.
        * Signal aggregation: paper's exact multi-lookback weighting
          is undisclosed; we use equal-weighted sign voting across
          the three lookbacks.
        * Vol target 10% and the 1/sqrt(N) portfolio scaling are OUR
          specification (paper targets constant portfolio vol; exact
          target undisclosed). Per-asset leverage clipped at 3x.
        * Long/short per sleeve (paper-faithful for futures); gross
          exposure is NOT capped at 100% — it floats with vol
          targeting, as in managed-futures practice.
    - Validation (re-run 2026-10-13, Convention A, yfinance daily,
      common history from DBC inception):
      shorttrend_weekly 5.45% / 0.46 / -27.66% (2007-05-18->2026-10-13,
      realized vol 11.7% vs 10% target);
      shorttrend_monthly 4.90% / 0.40 / -23.53% (2007-05-31->2026-10-13,
      realized vol 12.2%).
      Crisis-alpha check (observed): 2008 +12.8%, 2020 +8.7%, 2022
      +1.0% — the short-horizon sleeve earned its keep in every
      recent crisis. No published figure to validate against — labeled
      reconstruction; figures are OUR backtest only.

ALGORITHM INTUITION:
  Classic time-series momentum (Moskowitz-Ooi-Pedersen) works on
    12-month signals rebalanced monthly; the paper's insight is that
    the SAME mechanism operates at much shorter horizons in DAILY
    data — 1/3/12-month lookbacks re-estimated weekly pick up
    trends that monthly signals are too slow to catch, and the
    short-horizon sleeve is nearly uncorrelated with traditional
    trend, so it diversifies a TAA library rather than duplicating
    it. Vol-scaling (10% per sleeve) keeps a quiet bond future and a
    violent commodity future contributing equal risk, so no single
    sleeve dominates the portfolio.

WHEN IT WORKS:
  Sustained multi-week trends in any sleeve. Observed crisis alpha:
    2008 +12.8% (short equities/commodities, long bonds into the
    GFC), 2020 +8.7% (weekly flip caught the bond rally and the
    commodity short after a one-week -5.8% hit), 2022 +1.0% flat in
    a year SPY lost ~-18%. The 2014-15 oil slide and the 2022 bond
    bear were the commodity/bond sleeves' best episodes — short
    lookbacks flip fast and vol-scaling sizes the trendy sleeve up.

WHEN IT DOESN'T:
  Whipsaw regimes where 21-day signals flip faster than the trend
    persists — choppy range-bound markets (2015-16, 2018) grind the
    weekly sleeve through transaction-less but real mark-to-market
    whipsaws. Vol-targeting also deleverages exactly when
    diversification is most needed: in a volatility spike every
    sleeve shrinks toward its 10% target, so the portfolio can be
    under-exposed through the early recovery.

PAPER-UNIQUE ITEMS:
  - Time-series momentum on DAILY data (not monthly): 21/63/252-day
      lookbacks, equal-weighted sign vote per asset.
  - Vol-based position sizing: sleeve weight = direction x
      (10% ann. target / 63-day realized vol), 3x clip; portfolio
      scaled by 1/sqrt(N) for ~10% ex-ante portfolio vol.
  - WEEKLY rebalancing (last trading day of each ISO week; ISO year
      used at year-end so the first-January rebalance is never dropped)
      vs the library's monthly norm; monthly mode kept for comparison.
  - 1-day signal-execution gap: signals from close-t data are stored
      at row t and the runner's B.shift(1) applies them from t+1
      (Convention A) — no pre-shift inside the strategy.
  - [OUR SPEC] deviations: 4-ETF proxy universe (no futures/FX);
      equal-weighted sign vote; 10% vol target; 3x clip. Status:
      labeled reconstruction.

DRAWDOWN ANATOMY:
  - Episode: Aug 2015 -> Dec 2018, weekly -27.7% peak-to-trough
      (2015-08-25 -> 2018-12-13) — the strategy's MaxDD. [observed]
    Cause: grinding multi-year chop, not a crash.
    Mechanism: two legs. First, the 2015-16 commodity collapse
      (-10.7% into Mar 2016): the 21-day sleeve whipsawed trying to
      short the waterfall. Second, 2017-18 range-bound chop (-20.6%
      from Feb 2017): low-vol drift with no persistent trend in any
      sleeve, so the weekly sign vote flipped direction almost every
      rebalance and bled on both sides of every wiggle.
    Recovery: by mid-2019 (2019 trend resumption).
    Lesson: short-horizon trend's return comes in bursts; the
      in-between chop is the multi-year premium paid for crisis
      alpha. The monthly mode fared better here (-23.5% MaxDD
      overall) — slower signals whipsaw less in chop.
  - Episode: Sep 2022 -> Nov 2023, weekly -24.8% peak-to-trough
      (2022-09-27 -> 2023-11-08). [observed]
    Cause: regime-transition whipsaw (end of the bond bear, choppy
      equity bottom).
    Mechanism: correctly short duration through the 2022 bond bear
      (the year's big winner, +1.0% for 2022), then whipsawed on the
      violent 2023 rotations — long/short flips in bonds and
      commodities around the SVB episode and the oil spike/collapse.
    Recovery: by mid-2024.
    Lesson: the strategy exits trends well but re-enters new ones
      badly; transition years are its worst environment.
  - Episode: Mar 2020 — the dog that didn't bark: -5.8% (2020-03-09
      -> 2020-03-13), then +8.7% for full-year 2020. [observed]
    Cause: flash crash met a weekly rebalance.
    Mechanism: entered March positioned for the January uptrend, took
      the hit for one week, then flipped to short equities/long
      bonds/short commodities and rode the crisis trends — textbook
      short-horizon crisis alpha (+12.8% in 2008 the same way).
    Lesson: weekly rebalancing is fast enough for a V-shaped shock
      but not for a one-day gap; the 1-day execution gap cost little
      here because the trend persisted for months.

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

from algo import Algo
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["DBC", "GLD", "SPY", "TLT"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

LOOKBACKS = (21, 63, 252)  # 1m / 3m / 12m on daily data
VOL_WINDOW = 63  # realized-vol window (trading days)
VOL_TARGET = 0.10  # per-sleeve annualized vol target
MAX_LEV = 3.0  # per-sleeve leverage clip
WARMUP_DAYS = 320  # > 252 + VOL_WINDOW


# ============================================================
# MODE REGISTRY
# ============================================================
SHORT_TREND_MODE_REGISTRY = {
    "shorttrend_weekly": {
        "tickers": {
            "equity": "SPY",
            "bond": "TLT",
            "gold": "GLD",
            "commodity": "DBC",
        },
        "label": "Short-Term Trend, weekly (Molyboga/Swedroe/Qian 2020, labeled reconstruction)",
        "rebalance": "weekly",
        "citation": (
            "Molyboga, Swedroe & Qian (2020), JPM 46(3). TS momentum on "
            "daily data, 21/63/252d lookbacks, vol-scaled sizing, weekly "
            "rebalance, 1-day execution gap. Universe is 4 liquid ETF "
            "proxies (paper used ~78 futures). Status: labeled "
            "reconstruction."
        ),
    },
    "shorttrend_monthly": {
        "tickers": {
            "equity": "SPY",
            "bond": "TLT",
            "gold": "GLD",
            "commodity": "DBC",
        },
        "label": "Short-Term Trend, monthly (comparison variant)",
        "rebalance": "monthly",
        "citation": (
            "Monthly-rebalance comparison variant of shorttrend_weekly; "
            "same signals and vol sizing, rebalanced at month-ends."
        ),
    },
}


# ============================================================
# SHORT-TERM TREND (WEEKLY)
# ============================================================
class ShortTermTrend(Algo):
    """Daily time-series momentum, vol-scaled, weekly/monthly rebalance."""

    PRICE_TYPE = "absolute"

    def __init__(self, mode="shorttrend_weekly", **kwargs):
        super().__init__(min_history_days=WARMUP_DAYS, **kwargs)
        self.mode = mode
        cfg = SHORT_TREND_MODE_REGISTRY[mode]
        self.rebalance = cfg["rebalance"]
        self.tickers = list(cfg["tickers"].values())
        self.roles = dict(cfg["tickers"])
        self.investable = list(self.tickers)

    def init_weights(self, columns):
        return pd.Series(0.0, index=columns)

    @classmethod
    def from_registry(cls, mode="shorttrend_weekly", **kwargs):
        key = mode.lower()
        if key not in SHORT_TREND_MODE_REGISTRY:
            raise ValueError(f"Unknown ShortTrend registry mode: {mode}")
        kwargs.pop("mode", None)
        return cls(mode=key, **kwargs)

    def required_tickers(self):
        return set(self.tickers)

    def _signals(self, px: pd.DataFrame) -> pd.DataFrame:
        """Target weights at every date (NaN where warmup incomplete).

        Direction = sign of the equal-weighted sign vote across the
        21/63/252-day cumulative returns; size = VOL_TARGET / 63-day
        realized vol (annualized), clipped at MAX_LEV; portfolio scaled
        by 1/sqrt(N) for ~VOL_TARGET ex-ante vol (diagonal approx).
        All inputs use data available at the close of each date.
        """
        tickers = [t for t in self.tickers if t in px.columns]
        rets = px[tickers].pct_change(fill_method=None)

        # Sign vote across lookbacks (cumulative return through date t).
        votes = pd.DataFrame(0.0, index=px.index, columns=tickers)
        for lb in LOOKBACKS:
            cumret = px[tickers] / px[tickers].shift(lb) - 1.0
            votes += np.sign(cumret)
        direction = np.sign(votes)  # {-1, +1}: majority vote of the three
        # lookback signs (a 2-vs-1 split still takes the majority side)

        vol = rets.rolling(VOL_WINDOW).std(ddof=1) * np.sqrt(252)
        vol = vol.clip(lower=0.01)  # avoid div-by-zero in dead series

        w = direction * (VOL_TARGET / vol)
        w = w.clip(-MAX_LEV, MAX_LEV)
        n = len(tickers)
        w = w / np.sqrt(n)
        # Warmup: nothing before the longest lookback + vol window.
        w.iloc[: WARMUP_DAYS - 1] = np.nan
        return w

    def run_daily_direct(self, prices_daily, initial_wealth=1.0):
        px = prices_daily[[t for t in self.tickers if t in prices_daily.columns]]
        # Common valid history only: no weights before ALL sleeves have
        # data (matches the runner's dropna(any) convention; avoids
        # zero-filling through a sleeve's pre-inception period).
        px = px.dropna(axis=0, how="any")
        if px.shape[1] < 1:
            raise ValueError("ShortTermTrend needs price history")

        w = self._signals(px)

        # Rebalance dates: last trading day of each week, or month-ends.
        # The signal stored at the rebalance date uses data through that
        # date's close; the runner's B.shift(1) applies it from the next
        # trading day (Convention A: the 1-day execution gap).
        if self.rebalance == "weekly":
            iso = px.index.isocalendar()
            # ISO year + ISO week: calendar year mismatches ISO week at
            # year-end (Dec 31 can sit in ISO week 1 of the next year),
            # which would merge the first-January rebalance into the
            # December group and drop it (~1 wk/yr stale).
            rb = px.groupby([iso.year, iso.week]).tail(1).index
        else:
            rb = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).index

        Bm = pd.DataFrame(np.nan, index=rb, columns=px.columns)
        Bm.loc[rb] = w.loc[rb].values
        combined = Bm.index.union(px.index).sort_values()
        B = Bm.reindex(combined).ffill().reindex(px.index).fillna(0.0)

        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        res = AlgoResult(X_d, B, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res


MODE_REGISTRY = SHORT_TREND_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"ShortTermTrend": ["shorttrend_weekly", "shorttrend_monthly"]}


def main():
    import yfinance as yf

    from utils_plotting import compute_stats

    tickers = sorted({t for p in SHORT_TREND_MODE_REGISTRY.values() for t in p["tickers"].values()})
    print("Downloading tickers...")
    px = yf.download(tickers, start="2000-01-01", auto_adjust=True)["Close"]
    if isinstance(px.columns, pd.MultiIndex):
        px.columns = px.columns.get_level_values(-1)
    px = px.ffill()
    for mode in SHORT_TREND_MODE_REGISTRY:
        algo = ShortTermTrend.from_registry(mode)
        try:
            res = algo.run_daily_direct(px)
        except Exception as e:
            print(f"{mode}: FAILED ({type(e).__name__}: {e})")
            continue
        port = (res.B.shift(1) * (res.X - 1)).sum(axis=1)
        equity = (1 + port).cumprod()
        # First-active: gross exposure (abs-sum), not net — long/short
        # sleeves can net near zero while still exposed.
        first = (res.B.abs().sum(axis=1) > 1e-12).idxmax()
        last = res.B.index[-1]
        equity = equity.loc[first:last]
        stats = compute_stats(equity)
        print(
            f"{mode:20s} {first.date()} -> {last.date()}  "
            f"{stats['CAGR']:6.2%} / {stats['Sharpe']:.2f} / {stats['MaxDD']:7.2%}"
        )


if __name__ == "__main__":
    main()
