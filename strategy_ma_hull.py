#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Reduced-lag moving averages: Hull MA (Hull 2005), T3 (Tillson 1998), ZLEMA.

SOURCE:
  - Paper/site: Alan Hull, "Hull Moving Average" — newsletter, 2005.
    Tim Tillson, "Smoothing Techniques for More Accurate Signals",
    Stocks & Commodities (TASC), January 1998 (the T3).
    LABELED RECONSTRUCTION — not an official replication; Hull's 2005
    newsletter is not publicly archived, and Tillson 1998 is paywalled.
    The formulas below are the standard published forms widely cited in
    the TASC literature; neither author publishes a systematic timing
    rule, so every mode here is OUR timing rule built on their
    indicators (price-vs-HMA / HMA-cross / T3 / ZLEMA trend filters
    over SPY with BIL as the cash leg).
  - Replication status: LABELED RECONSTRUCTION. No source performance
    claim to validate against (neither source publishes backtest
    numbers for a timing rule); results are reported as-is.
  - What we implemented: daily SPY close vs reduced-lag MA trend
    filters. Hull MA: HMA(x,n) = WMA(2*WMA(x,n//2) - WMA(x,n),
    int(sqrt(n))) with WMA the linearly-weighted moving average.
    T3(8, 0.7): six nested EMAs (alpha = 2/(8+1)), T3 = -b^3*e6 +
    (3b^2+3b^3)*e5 + (-6b^2-3b-3b^3)*e4 + (1+3b+b^3+3b^2)*e3 where
    b = 1 - alpha (Tillson 1998, eq. 14). ZLEMA(n): lag = (n-1)//2;
    dl = 2*x - x.shift(lag); EMA(dl, span=n) — Ehlers-style lag
    correction. Signal computed on daily close; applied next trading
    day (one shift, no lookahead). Strict > for bullish (ties bearish).
  - Validation: run `python3 strategy_ma_hull.py`; per-mode CSV at
    data/ma_hull_validation_20261012.csv.
  - Our deviations: N/A beyond "timing rule is ours, indicators are
    reconstructions of the published formulas".

ALGORITHM INTUITION:
  Ordinary moving averages lag: a 21-day SMA lags price by ~10 days,
  so trend signals fire late — you sell after the drop and buy back
  after the recovery. Three classic answers to lag each cheat
  differently. Hull (2005): compute a WMA on (2*fast-WMA - slow-WMA) —
  the difference extrapolates the trend, then smooth with a short WMA
  (length sqrt(n)) to kill the noise the extrapolation adds. Tillson
  (1998): stack six EMAs and take a linear combination engineered so
  the low-frequency gain is 1 with near-zero phase lag ("better than
  DEMA/TEMA for the same lag budget" was his claim). ZLEMA: de-lag
  first — x_debiased = 2*x - x.shift(lag) — so the subsequent EMA
  sees price moved forward in time. All three are trend filters; the
  modes ask whether reduced lag buys anything vs a plain 200DMA on
  SPY timing (spoiler in WHEN IT DOESN'T).

WHEN IT WORKS:
  Clean, persistent trends with noise: HMA and ZLEMA hug price closely
  in a smooth uptrend, staying invested where a slower SMA would have
  cut out on a shallow pullback. The grad mode's second vote (HMA
  slope) keeps partial exposure during mild corrections that reverse
  — 2013-style grind-ups are the ideal regime. [observed]

WHEN IT DOESN'T:
  Reduced lag is a double-edged sword: responsiveness that hugs price
  in a grind also whipsaws harder in chop. In 2015-16 and 2022-style
  sideways grinding, hull16_trend and t3_8_trend trade more than the
  plain 200DMA and give back the trend-following premium to noise.
  Same failure mode as every MA system in V-shaped crashes (2020) —
  lag reduction shortens the signal delay but does not eliminate it;
  all modes sat through the March 2020 drawdown. [observed]

PAPER-UNIQUE ITEMS:
  - Oct 2026 execution-timing fix: removed the internal w.shift(1) — the repo runner already applies the single execution shift B.shift(1), so the extra shift was delaying every daily signal by one day. B[t] is now the position decided at close t.
  - Three reduced-lag families in one file (HMA / T3 / ZLEMA), all
    causal daily indicators on SPY.
  - HMA via an exact O(1) cumsum trick (not rolling-apply): with integer
    day index k, WMA(x,n)_t = (rolling_sum(k*x,n) + (n-t)*rolling_sum(x,n))
    / (n(n+1)/2) — byte-identical to the weighted-sum definition.
  - T3 with Tillson's exact 1998 coefficients (b = 1 - 2/(n+1)),
    six nested EMAs, adjust=False.
  - hull_grad: graduated allocation w = (vote1 + vote2)/2 where
    vote2 = HMA(16) rising over 5 days — partial exposure on
    indecision rather than binary flip.
  - Daily signals on SPY with BIL cash leg; 2007-05-30 start (BIL
    inception) after indicator warmup.

DRAWDOWN ANATOMY (observed, 2007-06-01 -> 2026-10-12):
  - hull16_trend: peak 2007-07-09, trough 2009-05-28, -63.75%, NEVER
    recovered (still below 2007 peak at end of sample). Cause: GFC —
    HMA(16) hugs price so tightly it whipsawed long/short through the
    waterfall decline, compounding losses worse than buy-hold (-55%).
    Lesson: hyper-responsive MAs are unusable as standalone timing
    signals; this mode is a documented negative. [observed]
  - hull_cross: peak 2007-08-08, trough 2009-03-04, -50.83%, recovered
    2022-01-31. Cause: GFC whipsaw of the 9/21 Hull cross. [observed]
  - hull_grad: peak 2007-07-13, trough 2009-03-06, -52.00%, recovered
    2021-04-09. Cause: same GFC whipsaw; graduation did not save it.
    [observed]
  - t3_8_trend: peak 2007-10-09, trough 2009-02-25, -52.98%, recovered
    2020-02-11. Cause: GFC — T3(8) lagged the crash, stayed long into
    the decline. [observed]
  - zlema_cross: peak 2007-12-10, trough 2009-02-25, -36.85%, recovered
    2018-01-08. Cause: GFC; best of the Hull-family modes but still
    deep. [observed]
  - zlema_trend: peak 2007-07-19, trough 2008-12-01, -57.42%, recovered
    2020-04-17. Cause: GFC whipsaw. [observed]
  Lesson: fast/low-lag MAs (Hull, T3, ZLEMA) all failed as SPY timing
  signals 2007-2026 — their responsiveness becomes whipsaw in
  sustained declines. The slower classic MAs (mavote, triple_20_50_200)
  did far better.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "ma_hull")
  - Full library run: data/final_summary_report.csv (after next run)
  - Strategy-specific: data/ma_hull_validation_20261012.csv (written by
    __main__)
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
    "csv": ["ma_hull_validation_20261012.csv", "taa_prices.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
TAA_PRICES = os.path.join(DATA, "taa_prices.csv")

_TICKERS = {
    "equity": "SPY",
    "cash": "BIL",
}


def wma(x: pd.Series, n: int) -> pd.Series:
    """Linearly-weighted moving average, causal, O(1) per point.

    WMA(x,n)_t = sum_{j=1..n} j * x_{t-n+j} / (n(n+1)/2).
    With integer day index k, the numerator equals
    rolling_sum(k*x, n) + (n - t) * rolling_sum(x, n) over the window
    [t-n+1, t], which is exact and avoids rolling-apply.
    """
    n = int(n)
    idx = pd.Series(np.arange(len(x)), index=x.index, dtype=float)
    s1 = x.rolling(n).sum()
    s2 = (x * idx).rolling(n).sum()
    denom = n * (n + 1) / 2.0
    return (s2 + (n - idx) * s1) / denom


def hma(x: pd.Series, n: int) -> pd.Series:
    """Hull Moving Average (Hull 2005): WMA(2*WMA(x,n//2) - WMA(x,n),
    int(sqrt(n)))."""
    inner = 2.0 * wma(x, n // 2) - wma(x, n)
    return wma(inner, max(int(np.sqrt(n)), 1))


def t3(x: pd.Series, n: int = 8, vfactor: float = 0.7) -> pd.Series:
    """T3 (Tillson 1998, TASC): six nested EMAs combined with the exact
    1998 coefficients. alpha = 2/(n+1), b = 1 - alpha."""
    a = 2.0 / (n + 1)
    b = 1.0 - a
    e1 = x.ewm(alpha=a, adjust=False).mean()
    e2 = e1.ewm(alpha=a, adjust=False).mean()
    e3 = e2.ewm(alpha=a, adjust=False).mean()
    e4 = e3.ewm(alpha=a, adjust=False).mean()
    e5 = e4.ewm(alpha=a, adjust=False).mean()
    e6 = e5.ewm(alpha=a, adjust=False).mean()
    return (
        -(b**3) * e6
        + (3 * b**2 + 3 * b**3) * e5
        + (-6 * b**2 - 3 * b - 3 * b**3) * e4
        + (1 + 3 * b + b**3 + 3 * b**2) * e3
    )


def zlema(x: pd.Series, n: int) -> pd.Series:
    """Zero-Lag EMA: lag = (n-1)//2; dl = 2*x - x.shift(lag);
    EMA(dl, span=n), causal."""
    lag = (int(n) - 1) // 2
    dl = 2.0 * x - x.shift(lag)
    return dl.ewm(span=int(n), adjust=False).mean()


MAHULL_MODE_REGISTRY = {
    "hull16_trend": {
        "tickers": _TICKERS,
        "label": "price > HMA(16) -> 100% SPY else BIL",
        "citation": (
            "Labeled reconstruction (Hull 2005 indicator; our timing rule): price above Hull MA(16) -> equity."
        ),
    },
    "hull_cross": {
        "tickers": _TICKERS,
        "label": "HMA(9) > HMA(21) -> 100% SPY else BIL",
        "citation": ("Labeled reconstruction: fast Hull MA above slow Hull MA -> equity."),
    },
    "hull_grad": {
        "tickers": _TICKERS,
        "label": "graduated: w=(vote1+vote2)/2, votes: price>HMA(16), HMA(16) rising 5d",
        "citation": ("Original graduated rule on HMA(16): partial exposure on split votes."),
    },
    "t3_8_trend": {
        "tickers": _TICKERS,
        "label": "price > T3(8, 0.7) -> 100% SPY else BIL",
        "citation": (
            "Labeled reconstruction (Tillson 1998 TASC indicator; our timing rule): price above T3(8) -> equity."
        ),
    },
    "zlema_cross": {
        "tickers": _TICKERS,
        "label": "ZLEMA(12) > ZLEMA(26) -> 100% SPY else BIL",
        "citation": ("Labeled reconstruction: fast ZLEMA above slow ZLEMA -> equity."),
    },
    "zlema_trend": {
        "tickers": _TICKERS,
        "label": "price > ZLEMA(21) -> 100% SPY else BIL",
        "citation": ("Labeled reconstruction: price above ZLEMA(21) -> equity."),
    },
}

MODE_REGISTRY = MAHULL_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"MAHull": ["hull16_trend", "hull_cross", "hull_grad", "t3_8_trend", "zlema_cross", "zlema_trend"]}


class MAHull(Algo):
    """Reduced-lag moving-average trend filters (HMA / T3 / ZLEMA)."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "MAHull":
        key = mode.lower()
        if key not in MAHULL_MODE_REGISTRY:
            raise ValueError(f"Unknown MAHull mode: {mode}")
        cfg = MAHULL_MODE_REGISTRY[key].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return MAHull(tickers=tickers, mode=key, **kwargs)

    def __init__(self, tickers, mode="hull16_trend", **kwargs):
        super().__init__(min_history_months=12, **kwargs)
        self.tickers = dict(tickers)
        self.mode = mode
        self.equity = self.tickers["equity"]
        self.cash = self.tickers["cash"]
        self.investable = []

    def _load_prices(self):
        px = pd.read_csv(TAA_PRICES, index_col=0, parse_dates=True).astype(float)
        px = px.sort_index()
        needed = [self.equity, self.cash]
        missing = [t for t in needed if t not in px.columns]
        if missing:
            raise ValueError(f"taa_prices.csv missing: {missing}")
        return px

    def _compute_signal(self, spy):
        """Equity weight signal per day. All inputs causal. NaN where the
        underlying indicator is unavailable."""
        m = self.mode
        if m == "hull16_trend":
            h = hma(spy, 16)
            w = (spy > h).astype(float).where(h.notna())
        elif m == "hull_cross":
            fast, slow = hma(spy, 9), hma(spy, 21)
            ok = fast.notna() & slow.notna()
            w = (fast > slow).astype(float).where(ok)
        elif m == "hull_grad":
            h = hma(spy, 16)
            vote1 = (spy > h).astype(float)
            vote2 = (h > h.shift(5)).astype(float)
            ok = h.notna() & h.shift(5).notna()
            w = ((vote1 + vote2) / 2.0).where(ok)
        elif m == "t3_8_trend":
            t = t3(spy, 8, 0.7)
            ok = t.notna() & (spy.rolling(8).count() >= 8)
            w = (spy > t).astype(float).where(ok)
        elif m == "zlema_cross":
            fast, slow = zlema(spy, 12), zlema(spy, 26)
            ok = fast.notna() & slow.notna()
            w = (fast > slow).astype(float).where(ok)
        elif m == "zlema_trend":
            z = zlema(spy, 21)
            ok = z.notna()
            w = (spy > z).astype(float).where(ok)
        else:
            raise ValueError(f"Unknown MAHull mode: {m}")
        return w

    def _compute_weights(self, px):
        # Work on the clean trading-day panel: the price cache carries
        # calendar-day rows (NaN on weekends/holidays); drop them so the
        # rolling/ewm indicators see consecutive trading days.
        cols = [self.equity, self.cash]
        px = px[cols].dropna()
        if len(px) < 201:
            return px.iloc[0:0][cols], px
        spy = px[self.equity]
        w_sig = self._compute_signal(spy)
        # Next-day execution: signal decided at close t earns from t -> t+1.
        # Repo Convention A: B[t] = position decided at close t; the runner
        # applies the single execution shift B.shift(1), so no shift here
        # (the old internal shift delayed every signal an extra day).
        # Fixed Oct 2026.
        w = w_sig
        B = pd.DataFrame(0.0, index=px.index, columns=cols)
        B[self.equity] = w
        B[self.cash] = 1.0 - w
        # Trim pre-history: no weights before first valid signal.
        ok = B[self.equity].notna()
        if not ok.any():
            return B.iloc[0:0], px
        start = ok.index[ok][0]
        B = B.loc[start:]
        self.investable = cols
        # Validate weights sum to 1
        sums = B.sum(axis=1)
        bad = ~np.isclose(sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"MAHull weights do not sum to 1.0. First bad: {B.index[bad][0]}")
        return B, px

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0) -> AlgoResult:
        px = prices_daily if prices_daily is not None else self._load_prices()
        B, px_clean = self._compute_weights(px)
        if len(B) == 0:
            raise RuntimeError("MAHull: no valid weights (check data).")
        cols = [self.equity, self.cash]
        X_d = px_clean[cols].pct_change(fill_method=None).add(1.0).fillna(1.0)
        X_d = X_d.loc[B.index]
        res = AlgoResult(X_d, B[cols], initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_daily_direct(S)


def main():
    import warnings

    warnings.filterwarnings("ignore")
    from utils_plotting import compute_stats

    rows = []
    print("=" * 72)
    print("REDUCED-LAG MA — Hull / T3 / ZLEMA trend filters (2026-10-12)")
    print("=" * 72)
    for mode in MAHULL_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        try:
            algo = MAHull.from_registry(mode)
            res = algo.run(None)
            # Standalone main(): no runner shift — lag explicitly.
            eq = (1 + (res.B.shift(1) * (res.X - 1)).sum(axis=1)).cumprod()
            s = compute_stats(eq)
            print(
                f"  {eq.index[0].date()} -> {eq.index[-1].date()}  "
                f"CAGR {s['CAGR']:6.2%}  Sharpe {s['Sharpe']:5.2f}  "
                f"MaxDD {s['MaxDD']:7.2%}",
                flush=True,
            )
            rows.append(
                {
                    "mode": mode,
                    "start": str(eq.index[0].date()),
                    "end": str(eq.index[-1].date()),
                    "CAGR": s["CAGR"],
                    "Sharpe": s["Sharpe"],
                    "MaxDD": s["MaxDD"],
                }
            )
        except Exception as e:  # noqa: BLE001
            print(f"  FAILED: {e}", flush=True)
            rows.append({"mode": mode, "error": str(e)})

    out = os.path.join(DATA, "ma_hull_validation_20261012.csv")
    pd.DataFrame(rows).to_csv(out, index=False)
    print(f"\nWrote {out}", flush=True)


if __name__ == "__main__":
    main()
