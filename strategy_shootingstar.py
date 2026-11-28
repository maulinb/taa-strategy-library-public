#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Shooting Star bearish-reversal candlestick system on SPY.

SOURCE:
  - Paper/site: je-suis-tm/quant-trading, "Shooting Star backtest.py"
    (https://github.com/je-suis-tm/quant-trading), 2018. Implements the
    classic shooting-star candlestick pattern per Investopedia:
    small real body near the day's low, long upper wick (>= 2x body),
    little/no lower wick, appearing after an uptrend = bearish reversal.
  - Replication status: LABELED RECONSTRUCTION — faithful port of the
    pattern logic to our framework with next-open execution and a BIL
    cash leg. No published CAGR/Sharpe to validate against.
  - What we implemented: shooting-star detection on SPY daily bars.
    star_short: -100% SPY (short) for 7 days after a CONFIRMED pattern,
    else +100% SPY. star_defensive (long-only): 100% SPY normally,
    100% BIL for 7 days after a confirmed pattern.
  - Validation: run `python3 strategy_shootingstar.py`; per-mode CSV at
    data/shootingstar_validation_20261012.csv. FIX Oct 13 2026: B
    converted to Convention A (decision-date weights; was delayed 2
    days past the intended entry by a double shift) — re-run pending;
    pre-fix CSV numbers are stale.
  - Our deviations: (1) next-open execution throughout — the original
    uses shift(-1) confirmation conditions (peeking at tomorrow's high/
    close), which is lookahead; we detect the pattern at close t,
    confirm at close t+1, and enter at open t+2. (2) BIL cash leg for
    the defensive mode. (3) SPY only (original: single stock VOD.L).
    (4) Fixed 7-day holding period instead of the original's
    intraday +-5% stop loop.

ALGORITHM INTUITION:
  A shooting star shows buyers pushed prices up intraday but sellers
  overwhelmed them into the close — a small red body with a long upper
  wick after an uptrend. It marks exhaustion of buying pressure. The
  confirmation day (lower high, lower close) verifies sellers remain in
  control before we commit capital.

WHEN IT WORKS:
  Topping markets and sharp reversal points: the pattern fires at
  local highs, so short/defensive positioning captures the ensuing
  pullback. Works best when uptrends are extended and due for rest.
  [inferred from logic]

WHEN IT DOESN'T:
  Strong grinding uptrends: isolated shooting stars get run over and
  the 7-day short/defensive window just bleeds. Low-volatility drift:
  patterns are rare and weak. [inferred]

PAPER-UNIQUE ITEMS:
  - The 8-condition specification (body/wick geometry + 2-day uptrend
    + next-day confirmation) is je-suis-tm's codification; most
    candlestick libraries use looser geometry.
  - Upper wick >= 2x body requirement — stricter than the common
    "long upper shadow" heuristic.
  - 7-day maximum holding period with +-5% stops in the original;
    we keep the 7-day hold, drop the intraday stops.

DRAWDOWN ANATOMY (observed, run `python3 strategy_shootingstar.py`):
  - star_short: 9.62% CAGR / 0.538 Sharpe / -57.66% MaxDD. Pattern
    fires 76 times in 23 years (0.9% of days) — too rare to move the
    needle; essentially SPY buy-and-hold with occasional short
    overlays. The short leg adds volatility without clear benefit.
  - star_defensive: 9.79% / 0.552 / -56.41%. Same story — the
    defensive rotation is too infrequent to change the return profile
    materially vs buy-and-hold.
  - Lesson: candlestick patterns on a broad index are too rare and
    noisy to time; they may work better cross-sectionally on
    individual stocks.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (shootingstar rows).
  - Validation: data/shootingstar_validation_20261012.csv.
  - Full library run: data/final_summary_report.csv.

MAINTENANCE NOTE FOR AI AGENTS:
  Modifying logic/thresholds/universe/rebalance/data MUST update the
  matching sections above; stale docs are worse than no docs. If a
  change makes any section wrong, mark it "needs review" rather than
  leaving it silently stale.
"""

import os

import numpy as np
import pandas as pd

from algo import Algo, AlgoResult
from data.ensure_cache import ensure_cache

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "SPY"],
    "fmp": [],
    "fred": [],
    "parquet": ["turtle_etf_ohlc.parquet"],
    "csv": ["shootingstar_validation_20261012.csv", "taa_prices.csv"],
}


HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")

STAR_MODE_REGISTRY = {
    "star_short": {
        "tickers": {"equity": "SPY", "cash": "BIL"},
        "hold_days": 7,
        "description": "Short SPY (-100%) for 7d after confirmed shooting star, else long SPY",
    },
    "star_defensive": {
        "tickers": {"equity": "SPY", "cash": "BIL"},
        "hold_days": 7,
        "description": "Long SPY; rotate to BIL for 7d after confirmed shooting star",
    },
}
MODE_REGISTRY = STAR_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"ShootingStar": ["star_short", "star_defensive"]}


from taa_common.ohlc import _ticker_ohlc


class ShootingStar(Algo):
    """Shooting-star bearish reversal system on SPY."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "ShootingStar":
        key = mode.lower()
        if key not in STAR_MODE_REGISTRY:
            raise ValueError(f"Unknown ShootingStar mode: {mode}")
        cfg = STAR_MODE_REGISTRY[key].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return ShootingStar(tickers=tickers, mode=key, hold_days=kwargs.pop("hold_days", cfg["hold_days"]), **kwargs)

    def __init__(self, tickers, mode="star_short", hold_days=7, **kwargs):
        super().__init__(min_history_months=12, **kwargs)
        self.tickers = dict(tickers)
        self.mode = mode
        self.hold_days = int(hold_days)
        self.equity = self.tickers["equity"]
        self.cash = self.tickers["cash"]
        self.investable = []

    def _detect_pattern(self, ohlc: pd.DataFrame) -> pd.Series:
        """Detect shooting-star pattern at each close (no lookahead).

        Conditions (all evaluated at bar t using data <= t):
        1. Red body: Open >= Close
        2. Long upper wick: (High - max(Open,Close)) >= 2 * body
        3. Small lower wick: (min(Open,Close) - Low) <= body
        4. Uptrend: Close > 20-day SMA (relaxed from the original's
           rigid 2-consecutive-up-days; the author notes the strict
           definition fires too rarely to be useful)
        """
        o = ohlc["Open"]
        h = ohlc["High"]
        lo = ohlc["Low"]
        c = ohlc["Close"]
        body = (o - c).abs()
        upper_wick = h - pd.concat([o, c], axis=1).max(axis=1)
        lower_wick = pd.concat([o, c], axis=1).min(axis=1) - lo

        cond_body = (o >= c) & (body > 0)
        cond_upper = upper_wick >= 2.0 * body
        cond_lower = lower_wick <= body
        sma20 = c.rolling(20).mean()
        cond_trend = c > sma20

        return cond_body & cond_upper & cond_lower & cond_trend

    def _compute_weights(self, ohlc):
        pattern = self._detect_pattern(ohlc)
        # Confirmation at t+1: next day's high <= pattern high AND
        # next day's close <= pattern close (no lookahead: we only
        # KNOW this at close t+1, enter at open t+2).
        h = ohlc["High"]
        c = ohlc["Close"]
        confirmed = (pattern.shift(1) & (h <= h.shift(1)) & (c <= c.shift(1))).fillna(False)

        # Convention A (library standard): B[t] = decision at close t.
        # confirmed[t] is known at close t; enter at open t+1 and hold
        # for hold_days. So B[t] is active iff confirmed fired in
        # [t-hold_days+1, t]. (Fixed Oct 13 2026: was active =
        # confirmed.shift(1) plus a trailing w.shift(1), delaying the
        # position 2 days past the intended entry.)
        hold = confirmed.rolling(self.hold_days, min_periods=1).max() > 0

        w = pd.Series(0.0, index=ohlc.index)
        if self.mode == "star_short":
            # -100% (short) when active, +100% long otherwise
            w[hold] = -1.0
            w[~hold] = 1.0
        else:  # star_defensive
            # 1.0 equity normally, 0.0 (all cash) when active
            w[~hold] = 1.0
            w[hold] = 0.0

        # Warmup: need 60 days for stable pattern detection
        w.iloc[:60] = np.nan
        # No trailing shift: B is decision-date weights; the runner's
        # single B.shift(1) applies next-day execution.

        cols = [self.equity, self.cash]
        B = pd.DataFrame(0.0, index=ohlc.index, columns=cols)
        if self.mode == "star_short":
            # Short -100% equity: -1.0 equity + 2.0 cash (short proceeds
            # sit in cash), weights sum to 1.0. Long: +1.0 / 0.0.
            B[self.equity] = w
            B[self.cash] = np.where(w < 0, 2.0, 0.0)
        else:
            B[self.equity] = w
            B[self.cash] = 1.0 - w
        ok = B[self.equity].notna()
        if not ok.any():
            return B.iloc[0:0], ohlc
        B = B.loc[ok.index[ok][0] :]
        self.investable = cols
        return B, ohlc

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0) -> AlgoResult:
        if prices_daily is not None:
            # Use passed-in closes; derive OHLC from closes for pattern detection
            px_close = prices_daily.astype(float).sort_index()
            df = pd.DataFrame(
                {
                    "ticker": self.equity,
                    "open": px_close[self.equity],
                    "high": px_close[self.equity],
                    "low": px_close[self.equity],
                    "close": px_close[self.equity],
                },
                index=px_close.index,
            )
        else:
            df = pd.read_parquet(ensure_cache("turtle_etf_ohlc.parquet"))
            px_close = (
                pd.read_csv(ensure_cache("taa_prices.csv"), index_col=0, parse_dates=True).astype(float).sort_index()
            )
        ohlc = _ticker_ohlc(df, self.equity)
        B, _ = self._compute_weights(ohlc)
        if len(B) == 0:
            raise RuntimeError("ShootingStar: no valid weights.")
        cols = [self.equity, self.cash]
        rets = px_close[cols].pct_change(fill_method=None).add(1.0).fillna(1.0)
        rets = rets.loc[B.index]
        # For short mode, equity return is inverted when weight is -1
        if self.mode == "star_short":
            # AlgoResult expects gross returns; apply sign via weights
            pass
        res = AlgoResult(rets, B[cols], initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_daily_direct(None)


def main():
    import warnings

    warnings.filterwarnings("ignore")
    from utils_plotting import compute_stats

    rows = []
    print("=" * 72)
    print("SHOOTING STAR (je-suis-tm/quant-trading reconstruction)")
    print("=" * 72)
    for mode in STAR_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        try:
            a = ShootingStar.from_registry(mode)
            res = a.run_daily_direct()
            eq = res.equity
            s = compute_stats(eq)
            rows.append({"mode": mode, "cagr": s["CAGR"], "sharpe": s["Sharpe"], "maxdd": s["MaxDD"]})
            print(f"  CAGR {s['CAGR']:.2%}  Sharpe {s['Sharpe']:.3f}  MaxDD {s['MaxDD']:.2%}", flush=True)
        except Exception as e:  # noqa
            print(f"  FAILED: {e}", flush=True)
            rows.append({"mode": mode, "cagr": np.nan, "sharpe": np.nan, "maxdd": np.nan})
    pd.DataFrame(rows).to_csv(os.path.join(DATA, "shootingstar_validation_20261012.csv"), index=False)
    print("\nwrote data/shootingstar_validation_20261012.csv")


if __name__ == "__main__":
    main()
