#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Multi-asset skewness trading (cross-sectional skewness sort).

SOURCE:
  - Practitioner blog: Radovan Vojtko & Marek Lievaj, Quantpedia,
    "Multi-Asset Skewness Trading Strategy" (~2025). Explores the
    skewness effect beyond the original commodities scope: the anomaly
    is the tendency of assets with the LOWEST trailing skewness to
    outperform assets with the HIGHEST trailing skewness, found across
    commodities, currencies, fixed income and equities. The multi-asset
    strategy exploiting it is reported at 7.67% annual return when
    leveraged to 15% volatility (Sharpe 0.49, yearly volatility 15.57%).
  - Replication status: LABELED RECONSTRUCTION. The article's
    DIRECTION is verified from the source text: long the lowest-
    skewness assets / short the highest-skewness assets (the skewness
    premium -- investors overpay for positively-skewed "lottery"
    payoffs, so negative/low-skew assets earn the premium; the
    lottery-preference direction is REJECTED by the source).
    Construction details (trailing window, sort breakpoints, asset
    universe, rebalance cadence, vol-targeting mechanics) were NOT
    retrievable at build time (article page fetch failed 2026-10-13),
    so they are spec choices documented below -- do not attribute them
    to Vojtko/Lievaj.
  - What we implemented: monthly-rebalanced dollar-neutral
    cross-sectional sort on trailing 60-trading-day daily-return
    skewness over an 8-ETF multi-asset universe (equities SPY/EFA/EEM,
    bonds TLT/IEF, gold GLD, commodities DBC, USD UUP). Each month-end:
    rank assets by skewness ascending; long the bottom tercile
    (lowest skew, equal-weighted, 100% gross) and short the top
    tercile (highest skew, equal-weighted, 100% gross); net zero.
    No leverage (the article's 15%-vol scaling is noted but not
    replicated -- our gross exposure is fixed at 200%).
  - Our deviations: (1) Universe is our 8-liquid-ETF choice, not the
    article's (unknown to us). (2) 60-trading-day skewness window is
    our choice. (3) Tercile split with floor(N/3) names per leg (2
    long / 2 short of 8) is our choice. (4) Unlevered; article scales
    to 15% vol. (5) Rebalance monthly (article cadence unknown).
  - Validation: compare Sharpe/return qualitatively to the article's
    0.49 Sharpe / 7.67%-at-15%-vol; see data/skewtrade_validation.csv.
    MEASURED (2026-10-13, our spec, SHY-universe 2007-05-31->2026-10-13):
    -0.48% CAGR / -0.03 Sharpe / -67.55% MaxDD at 16.40% vol -- does NOT
    replicate the article. Leg attribution (100%-gross each): long
    low-skew leg +6.58%/0.52/-33.34%, high-skew assets (the short leg's
    holdings, signed long) +5.23%/0.41/-57.70% -- i.e. the DIRECTION is
    correct (low-skew beat high-skew by ~1.3pp), but the spread mean is
    far too weak to survive 16% vol drag at 200% gross. Sign-flipped
    (long high-skew) is worse: -2.92% CAGR. Kept as a documented
    negative reconstruction; the gap is most plausibly the unknown
    construction parameters (window/breakpoints/universe) and our
    narrow 8-ETF cross-section vs the authors' broader one.

ALGORITHM INTUITION:
  Investors like lottery tickets: they overpay for assets whose return
  distribution has a fat right tail (positive skew -- small chance of a
  huge win), accepting lower expected returns for the privilege. The
  mirror image -- assets with negatively-skewed distributions
  (crash-prone, "picking up pennies") -- must offer a return premium
  to clear the market. Sorting the cross-section by trailing skewness
  and buying low-skew / selling high-skew harvests that skewness
  premium across asset classes at once, diversifying the single-name
  lottery dynamics into a multi-asset factor.

WHEN IT WORKS:
  Works when the skewness premium is being paid: calm-to-mildly-
  stressed markets where crash risk is real but not realized, so
  low-skew assets keep earning their compensation and high-skew
  lottery assets keep lagging. The article finds the effect across
  commodities, currencies, fixed income and equities -- breadth is the
  point: at any time some sleeve is paying the premium.
  [direction from the article; regime reasoning ours]

WHEN IT DOESN'T:
  Fails precisely when negative skew realizes: a crash month makes the
  low-skew long book the epicenter of losses (2008, 2020 -- the long
  leg IS the crash-prone leg), while the high-skew short book can gap
  up on flight-to-lottery flows. Also fails in strong momentum regimes
  where trailing skewness is dominated by one big up-move (the sort
  chases stale crash-risk estimates). Turnover is monthly on a noisy
  60-day statistic -- expect whipsaw in the ranks.
  [mechanism reasoning; episodes from our sample]

PAPER-UNIQUE ITEMS:
  - Direction is LOW-skew OUTPERFORMS (long low-skew, short high-skew).
    This is the skewness-premium direction, opposite to a naive
    "buy lottery tickets" reading. Verified from the article text;
    do not flip the sign.
  - Dollar-neutral long/short book (net zero, 200% gross), always
    invested -- no cash leg in our spec.
  - Skewness is computed on DAILY returns over the trailing 60 trading
    days ending at the month-end signal date (no lookahead: the signal
    month's own daily returns through month-end are included, the
    position starts the next trading day).
  - Leg size = floor(N/3) names per side (2 of 8); equal-weighted
    within each leg at 100%/-100% gross. Middle tercile is held as
    neither long nor short.
  - Assets with undefined skewness in a month (fewer than 60 valid
    daily returns, or zero variance) are excluded from that month's
    sort rather than filled.
  - LABELED RECONSTRUCTION: window, breakpoints, universe, monthly
    cadence, and the no-leverage choice are ours, not the authors'.

DRAWDOWN ANATOMY:
  - Episode: crash-month realization of negative skew (observed in our
    sample: worst drawdown peak 2008-11-20 -> trough 2019-01-03,
    -67.55%).
    Cause: the long book is selected FOR crash-proneness; the GFC and
    its aftermath (European debt crisis, 2015-16, 2018) kept realizing
    left-tail hits on the low-skew holdings, while the high-skew short
    book contained rebounding safe havens -- an 11-year underwater
    stretch.
    Mechanism: trailing skewness says "this asset gets hit hard in
    stress"; the strategy owns exactly those assets into the stress
    event. The premium is compensation for this exact episode.
    Lesson: skewness premium is not a hedge -- it is paid to be
    short crash insurance. Size accordingly and expect the worst
    drawdown to coincide with equity crises.
    [observed in our sample]
  - Episode: article context (paraphrased): the reported 15.57%
    yearly volatility with 0.49 Sharpe implies meaningful
    peak-to-trough episodes even in the authors' sample; a 200%-gross
    multi-asset long/short book is not a low-volatility strategy.
    [from the article's reported vol]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (NOT edited by this build;
    add a row via the maintainer's process)
  - Full library run: data/final_summary_report.csv (after next full run)
  - Strategy-specific: data/skewtrade_validation.csv (written by __main__)
  - Plots: plots/ (dashboard PNGs)

MAINTENANCE NOTE FOR AI AGENTS:
  If you modify this strategy's logic, thresholds, universe, rebalance
  rules, or data sources, you MUST update the documentation sections
  above to match. Specifically:
  - Logic/threshold change -> update ALGORITHM INTUITION and PAPER-UNIQUE ITEMS
  - New validation run -> update WHERE TO FIND RESULTS with new file paths
  - New drawdown episode observed -> append to DRAWDOWN ANATOMY
  - Regime behavior changed -> update WHEN IT WORKS / WHEN IT DOESN'T
  - Source correction -> update SOURCE block and paper_algorithm_map.csv
  - If the article's construction details are ever recovered, replace
    the spec choices and drop the LABELED RECONSTRUCTION tag only when
    every parameter is verified.
  Do not leave stale documentation. A file whose docs contradict its code
  is worse than a file with no docs. When in doubt, mark a section
  "needs review" rather than leaving it wrong.
"""

import os

import numpy as np
import pandas as pd
from scipy.stats import skew as scipy_skew

from algo import Algo
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["DBC", "EEM", "EFA", "GLD", "IEF", "SPY", "TLT", "UUP"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["skewtrade_validation.csv", "taa_prices.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
TAA_PRICES = os.path.join(DATA, "taa_prices.csv")

# ============================================================
# SKEWNESS-TRADING MODE REGISTRY
# ============================================================
SKEWTRADE_MODE_REGISTRY = {
    "skewtrade": {
        "label": "Multi-asset skewness sort: long low-skew / short high-skew, monthly",
        "tickers": {
            "us_equity": "SPY",
            "dm_equity": "EFA",
            "em_equity": "EEM",
            "lt_bond": "TLT",
            "it_bond": "IEF",
            "gold": "GLD",
            "commod": "DBC",
            "usd": "UUP",
        },
        "skew_window_days": 60,  # trailing trading days for skewness
        "legs": "tercile",  # bottom tercile long, top tercile short
        "citation": (
            "Vojtko & Lievaj, Quantpedia (~2025), 'Multi-Asset Skewness "
            "Trading Strategy' -- lowest-skewness assets outperform "
            "highest-skewness assets; 7.67% p.a. at 15% vol, Sharpe 0.49. "
            "LABELED RECONSTRUCTION: direction verified; construction "
            "parameters are the implementer's spec."
        ),
    },
}

MODE_REGISTRY = SKEWTRADE_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"SkewTrade": ["skewtrade"]}


class SkewTrade(Algo):
    """Cross-sectional skewness sort, dollar-neutral long/short.

    Each month-end, trailing-60-trading-day daily-return skewness is
    computed per asset; the bottom tercile (lowest skew) is bought and
    the top tercile (highest skew) is sold short, equal-weighted within
    each leg at 100%/-100% gross. Labeled reconstruction -- see module
    docstring.
    """

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "SkewTrade":
        key = mode.lower()
        if key not in SKEWTRADE_MODE_REGISTRY:
            raise ValueError(f"Unknown skew-trade mode: {mode}")
        cfg = SKEWTRADE_MODE_REGISTRY[key].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return SkewTrade(
            tickers=tickers,
            mode=key,
            skew_window_days=kwargs.pop("skew_window_days", cfg.get("skew_window_days", 60)),
            **kwargs,
        )

    def __init__(self, tickers, mode="skewtrade", skew_window_days=60, **kwargs):
        # 60 trading days ~= 3 calendar months; +1 month margin so the
        # first signal month always has a full window after the strip.
        super().__init__(min_history_months=4, **kwargs)
        self.tickers = dict(tickers)
        self.mode = mode
        self.skew_window_days = int(skew_window_days)
        self.universe = list(self.tickers.values())
        self.investable = sorted(set(self.universe))

    def _trailing_skew(self, daily_rets: pd.DataFrame) -> pd.Series:
        """Sample skewness of the last `skew_window_days` daily returns.

        daily_rets: daily simple returns indexed by date, through the
        signal date inclusive (no lookahead). Assets with < window
        observations or zero variance -> NaN (excluded from the sort).
        """
        W = self.skew_window_days
        out = {}
        for col in daily_rets.columns:
            r = daily_rets[col].dropna().iloc[-W:]
            if len(r) < W or r.std(ddof=1) < 1e-12:
                out[col] = np.nan
                continue
            out[col] = float(scipy_skew(r.values, bias=False))
        return pd.Series(out)

    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        px = prices_daily[self.universe]
        # Daily returns through each date (signal date inclusive).
        rets_d = px.pct_change(fill_method=None)
        prices_m = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1)
        month_ends = prices_m.index
        W = self.skew_window_days

        cols = self.investable
        B = pd.DataFrame(0.0, index=month_ends, columns=cols)

        for _i, date in enumerate(month_ends):
            # Warmup: need a full W-day window ending at the signal date.
            hist = rets_d.loc[:date]
            if len(hist) < W + 1:
                continue
            sk = self._trailing_skew(hist)
            sk = sk.dropna()
            n = len(sk)
            if n < 3:
                continue
            k = max(1, n // 3)  # floor(N/3) names per leg
            ranked = sk.sort_values()  # ascending: lowest skew first
            longs = ranked.index[:k]
            shorts = ranked.index[-k:]
            row = pd.Series(0.0, index=cols)
            row[longs] = 1.0 / k
            row[shorts] = -1.0 / k
            B.loc[date] = row
        return B

    def run_daily_direct(self, prices_daily, initial_wealth=1.0) -> AlgoResult:
        monthly_weights = self._compute_monthly_weights(prices_daily)
        first_sig = monthly_weights.index[monthly_weights.abs().sum(axis=1) > 1e-12]
        if len(first_sig) == 0:
            raise ValueError("No valid signals -- insufficient history")
        start_date = first_sig[0]
        px = prices_daily[self.investable].loc[start_date:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        combined = monthly_weights.index.union(px.index).sort_values()
        B_d = monthly_weights.reindex(combined).ffill().reindex(px.index).fillna(0.0).reindex(columns=self.investable)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)


def main():
    import warnings

    warnings.filterwarnings("ignore")
    from utils_plotting import compute_stats

    cfg = SKEWTRADE_MODE_REGISTRY["skewtrade"]
    universe = list(cfg["tickers"].values())
    print("Loading TAA prices for", universe, flush=True)
    px = pd.read_csv(TAA_PRICES, index_col=0, parse_dates=True).sort_index()
    prices = px[universe]

    rows = []
    for mode in SKEWTRADE_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        try:
            algo = SkewTrade.from_registry(mode)
            res = algo.run(prices)
            # Convention A: B_d[t] holds the month-end-t decision; the
            # 1-day execution lag is applied here via shift(1), exactly
            # as the library runner does.
            port = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
            equity = (1 + port).cumprod()
            s = compute_stats(equity)
            roll_max = equity.cummax()
            dd = equity / roll_max - 1.0
            trough = dd.idxmin()
            peak = equity.loc[:trough].idxmax()
            print(
                f"  CAGR {s['CAGR']:.2%}  Sharpe {s['Sharpe']:.2f}  "
                f"MaxDD {s['MaxDD']:.2%}  vol {s['Vol']:.2%}  "
                f"({s['Start']} -> {s['End']})"
            )
            print(f"  worst DD: peak {peak.date()} -> trough {trough.date()} ({dd.min():.2%})")
            rows.append(
                {
                    "mode": mode,
                    "CAGR": s["CAGR"],
                    "Sharpe": s["Sharpe"],
                    "MaxDD": s["MaxDD"],
                    "vol": s.get("Vol"),
                    "start": str(s["Start"]),
                    "end": str(s["End"]),
                    "dd_peak": str(peak.date()),
                    "dd_trough": str(trough.date()),
                }
            )
        except Exception as e:
            print(f"  FAIL: {type(e).__name__}: {e}")
            rows.append({"mode": mode, "CAGR": None, "Sharpe": None, "MaxDD": None, "error": str(e)})
    print("\nArticle reference (Vojtko/Lievaj, multi-asset): 7.67% p.a. at 15% vol, Sharpe 0.49, yearly vol 15.57%.")
    out_path = os.path.join(DATA, "skewtrade_validation.csv")
    pd.DataFrame(rows).to_csv(out_path, index=False)
    print(f"Wrote {out_path}")


if __name__ == "__main__":
    main()
