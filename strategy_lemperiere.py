#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Lempérière, Deremble, Seager, Potters & Bouchaud (2014),
    "Two Centuries of Trend Following," Journal of Investment Strategies
    3(3), pp. 41-61 (Capital Fund Management).
  - URL: https://arxiv.org/abs/1404.3274 (open arXiv version, v1)
  - Status: labeled reconstruction (paper trades futures incl. shorts
    across 27 contracts; ours trades 7 ETFs long/short or long-only)
  - What we implemented: the paper's Eq. (1)-(2) trend signal: reference
    price = EMA of past prices (decay n months, latest price excluded);
    signal s_n = (p - EMA) / sigma_n with sigma_n = EMA of absolute
    monthly price changes (same decay); risk-managed position
    +/-sigma_n^{-1} in the direction of sign(s_n); n = 5 months (paper's
    focus), n = 10 as robustness. Equal-risk aggregation across assets.
  - Our deviations: 7 ETFs (SPY/EFA/TLT/IEF/GLD/DBC/UUP, 4 asset classes)
    vs 27 futures (7 commodities, 7 bonds, 7 indices, 6 FX); ETF returns
    instead of futures price changes; window 2008-2026 vs 1960-2011
    (futures) / 1800-2011 (spot); long-only variant is our adaptation.
  - Validation: Paper: Sharpe 0.8, t-stat 5.9 (5.0 de-biased) for n=5
    on futures since 1960; Sharpe 0.72, t-stat 10.5 (9.8 de-biased)
    over two centuries; n=2..20 all Sharpe 0.57-0.83 (Table 1). Ours:
    see main() output and WHERE TO FIND RESULTS.

LEMPÉRIÈRE ET AL. (2014) TWO-CENTURIES TREND FOLLOWING
=====================================================
The CFM "two centuries of trend following" rule: go long (short) each
asset when its price sits above (below) an exponential moving average,
sized inversely to recent volatility so every sleeve contributes equal
risk. The paper's headline result is the extraordinary stability of
the effect -- t-stat ~5 since 1960, ~10 since 1800, positive in every
decade -- making trend one of the most significant anomalies on record.

ALGORITHM INTUITION:
  Bets that prices underreact to news for months at a time
  (extrapolative expectations), so the sign of the distance from a
  slow moving average predicts next month's direction. Sizing by
  1/volatility keeps a calm bond sleeve from being drowned out by a
  wild commodity sleeve -- the diversification is in risk units, not
  dollars.

WHEN IT WORKS:
  Sustained multi-month trends in any sleeve -- 2008 (bonds/gold up,
  equities down: the short equity legs pay), 2020-2021 commodity
  rally, 2022 (short bonds). The paper shows the signal works in every
  decade and every sector since 1800.

WHEN IT DOESN'T:
  Sharp V-reversals (the signal is still pointing the old way when
  the market snaps back) and choppy range-bound regimes where the
  sign flips monthly and the strategy pays whipsaw costs. The paper
  notes short-horizon trends have "significantly withered" recently
  while long trends persist -- hence n=5, not n=2.

PAPER-UNIQUE ITEMS:
  - Signal (paper Eq. 1): s_n(t) = (p(t-1) - pi_{n,t-1}) / sigma_n(t-1);
    pi = EMA of past prices EXCLUDING the latest (decay n months);
    sigma_n = EMA of absolute monthly price changes (same decay).
  - Position (paper Eq. 2): +/- sigma_n^{-1} per contract, sign from
    sign(s_n). Returns-based translation: w_i = sign(s_i)/vol_i /
    sum_j(1/vol_j) with vol_i = sigma_i/p_i, so sum|w| = 1 and each
    sleeve has equal standalone volatility.
  - n = 5 months (paper's focus; Table 1: SR 0.78, t-stat 5.7);
    n = 10 (SR 0.76) as the robustness mode.
  - Saturation: the paper finds P&L saturates for large |signal|
    (fundamentalists lean against strong trends); Eq. (2) itself uses
    sign(), which we keep -- no extra leverage on strong signals.
  - Replication status: labeled reconstruction (futures -> ETFs).

DRAWDOWN ANATOMY:
  - Episode: Mar 2020 COVID crash
    Cause: fastest drawdown on record -- monthly signal can't react
    Mechanism: February signal still long equities into the March
    collapse; the March signal flips short/safe only after the damage.
    Recovery: April signal re-longs into the rebound; whipsaw cost is
    one bad month, not a lost year.
    Lesson: monthly trend is structurally late to crashes but also
    quick to forgive -- the cost of being late is bounded by the
    monthly cadence.
    [observed on our window; consistent with paper's 2008 behavior]
  - Episode: 2022 rate shock
    Cause: bonds and equities falling together
    Mechanism: long bond sleeves (positive signal from the 2020-21
    rally) bleed as rates spike; the signal flips short only after
    months of losses.
    Recovery: shorts/cash positioning into late 2022 stabilizes.
    Lesson: trend needs the trend to exist -- a regime break against
    a crowded long signal is the worst case; the 1/vol sizing at
    least prevents the bond sleeve from dominating the book.
    [observed on our window]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename --
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific: research/academic_pre2024_hunt_20261012.md
    (Sharpe/t-stat validation table vs paper Tables 1-2)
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
    "yahoo": ["BIL", "DBC", "EFA", "GLD", "IEF", "SPY", "TLT", "UUP"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["taa_prices.csv"],
}

# Ticker roles live in MODE_REGISTRY["tickers"] (per-algorithm);
# Algo logic reads them from config, never ticker literals.
# Paper's 4 asset classes via 7 ETFs.


def _last_tradable_day_index(daily_index):
    return daily_index.to_series().groupby(daily_index.to_period("M")).tail(1).index


class LemperiereTrend(Algo):
    """Lempérière et al. (2014) EMA-distance trend, risk-managed."""

    PRICE_TYPE = "absolute"

    def __init__(self, mode="lemp5_ls", config=None, **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        cfg = config or MODE_REGISTRY[mode]
        self.tickers_cfg = cfg["tickers"]
        # mode format: lemp{n}_{ls|longonly}
        n = int(mode.split("_")[0].replace("lemp", ""))
        self.n = n
        self.long_only = mode.endswith("longonly")
        self.universe = [t for k, t in self.tickers_cfg.items() if k != "cash"]
        self.cash = self.tickers_cfg["cash"]
        self.tickers = list(self.universe) + [self.cash]
        self.investable = list(self.tickers)
        self.all_assets = list(self.tickers)

    @classmethod
    def from_registry(cls, mode="lemp5_ls", **kwargs):
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown LemperiereTrend mode: {mode}")
        return cls(mode=mode, config=MODE_REGISTRY[mode], **kwargs)

    def _signals(self, px_m):
        """Paper Eq. (1): s_n = (p - EMA_excl) / sigma, both shifted so the
        EMA/sigma at signal date t exclude p_t (paper: 'excluding p(t)')."""
        n = self.n
        alpha = 1.0 / n  # decay rate n months
        ema = px_m.ewm(alpha=alpha, adjust=False).mean().shift(1)
        sigma_px = px_m.diff().abs().ewm(alpha=alpha, adjust=False).mean().shift(1)
        s = (px_m - ema) / sigma_px.replace(0.0, np.nan)
        vol = sigma_px / px_m  # relative vol for returns-based sizing
        return s, vol

    def _compute_monthly_weights(self, prices_daily):
        px = prices_daily[self.universe].dropna(how="all")
        td = _last_tradable_day_index(px.index)
        px_m = px.loc[td]
        # require full 7-ETF history (DBC 2006, UUP 2007 bind)
        px_m = px_m.dropna()

        s, vol = self._signals(px_m)
        inv_vol = 1.0 / vol.replace(0.0, np.nan)

        B_m = pd.DataFrame(0.0, index=px_m.index, columns=self.tickers)
        sign_s = np.sign(s)
        if self.long_only:
            pos = (sign_s > 0).astype(float)
            w = inv_vol.mul(pos).div(inv_vol.mul(pos).sum(axis=1), axis=0).fillna(0.0)
            B_m[self.universe] = w
            B_m[self.cash] = 1.0 - w.sum(axis=1)
        else:
            w = sign_s.mul(inv_vol).div(inv_vol.sum(axis=1), axis=0).fillna(0.0)
            B_m[self.universe] = w
            B_m[self.cash] = 0.0
        # no signal before EMAs/sigma have data
        first = s.notna().all(axis=1).idxmax()
        B_m.loc[:first] = 0.0
        return B_m

    def compute_valid_start_date(self, prices_daily):
        px = prices_daily[self.universe].dropna()
        return px.index[0]

    def run_daily_direct(self, prices_daily, initial_wealth=1.0):
        B_m = self._compute_monthly_weights(prices_daily)
        start = self.compute_valid_start_date(prices_daily)
        px = prices_daily.loc[start:, self.tickers].sort_index()
        px = px.dropna(how="all")
        # BIL may start later than the ETF universe; fill cash leg ffill
        px[self.cash] = px[self.cash].ffill()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        # Convention A: B_d[t] = target weights decided at close t;
        # the runner/library consumer applies the single execution shift.
        B_d = B_m.reindex(px.index).ffill().fillna(0.0).reindex(columns=self.tickers)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_daily_direct(S)


MODE_REGISTRY = {
    "lemp5_ls": {
        "tickers": {
            "spy": "SPY",
            "efa": "EFA",
            "tlt": "TLT",
            "ief": "IEF",
            "gld": "GLD",
            "dbc": "DBC",
            "uup": "UUP",
            "cash": "BIL",
        },
        "label": "Lemperiere n=5 long/short (paper spec, Eq.1-2)",
        "citation": (
            "Lemperiere, Deremble, Seager, Potters & Bouchaud "
            "(2014): EMA-distance signal, 1/vol risk-managed "
            "sizing, n=5 months."
        ),
    },
    "lemp5_longonly": {
        "tickers": {
            "spy": "SPY",
            "efa": "EFA",
            "tlt": "TLT",
            "ief": "IEF",
            "gld": "GLD",
            "dbc": "DBC",
            "uup": "UUP",
            "cash": "BIL",
        },
        "label": "Lemperiere n=5 long-only (risk-weighted positives)",
        "citation": ("Lemperiere et al. (2014) signal, long-only adaptation (paper is long/short)."),
    },
    "lemp10_ls": {
        "tickers": {
            "spy": "SPY",
            "efa": "EFA",
            "tlt": "TLT",
            "ief": "IEF",
            "gld": "GLD",
            "dbc": "DBC",
            "uup": "UUP",
            "cash": "BIL",
        },
        "label": "Lemperiere n=10 long/short (paper Table 1 robustness)",
        "citation": ("Lemperiere et al. (2014), Table 1: n=10 Sharpe 0.76."),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"LemperiereTrend": ["lemp5_ls", "lemp5_longonly", "lemp10_ls"]}


def main():
    from data.ensure_cache import ensure_cache
    from utils_plotting import compute_stats

    px = pd.read_csv(ensure_cache("taa_prices.csv"), index_col=0, parse_dates=True)
    print("=" * 72)
    print("LEMPERIERE ET AL. (2014) TWO-CENTURIES TREND FOLLOWING")
    print("Paper: Sharpe 0.8 / t-stat 5.9 (n=5, futures, 1960+); 0.72 / 10.5")
    print("  over two centuries. n=2..20 all Sharpe 0.57-0.83.")
    print("=" * 72)
    for mode in MODE_REGISTRY:
        algo = LemperiereTrend.from_registry(mode)
        res = algo.run(px)
        port = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        first_active = res.B.abs().sum(axis=1)
        first_active = first_active[first_active > 0].index[0]
        port = port[port.index >= first_active]
        eq = (1 + port).cumprod()
        stats = compute_stats(eq)
        yrs = (eq.index[-1] - eq.index[0]).days / 365.25
        tstat = stats["Sharpe"] * np.sqrt(yrs)
        print(f"\n--- {mode} ---")
        print(f"  {eq.index[0].date()} -> {eq.index[-1].date()} ({yrs:.1f}y)")
        print(
            f"  CAGR {stats['CAGR']:.2%}  Sharpe {stats['Sharpe']:.2f}  MaxDD {stats['MaxDD']:.2%}  t-stat ~{tstat:.1f}"
        )


if __name__ == "__main__":
    main()
