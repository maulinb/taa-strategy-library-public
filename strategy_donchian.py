#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Turtle Trading rules — Richard Dennis / William Eckhardt (1980s); documented in Curtis Faith, "Way of the Turtle" (McGraw-Hill, 2007)
  - URL: n/a
  - Status: labeled reconstruction (NOT "verified replication": validation
    vs published Turtle figures is not yet done — status corrected Oct 12
    2026; previously claimed verified replication while also saying
    not-yet-validated)
  - What we implemented: Turtle System 1 (20d entry/10d exit) + System 2 (55d entry/20d exit), N = 20d EMA of true range, 2N stops, pyramiding; adapted for ETFs.
  - Our deviations: Adapted for ETFs (no futures sizing); otherwise faithful incl. skip rule.
  - Validation: not yet validated vs published Turtle figures
  - 2026-10-13 audit fix (MAJOR robustness): weights() called
    yf.download on every backtest run (slow, non-reproducible, fatal
    offline). OHLC now comes from data/donchian_ohlc_<ticker>.csv,
    downloaded once and cached; signals are unchanged (same
    reindex-then-rolling construction).
  - 2026-11-19 fix #228 (double execution lag): the inner .shift(1) on
    both weights paths was removed per Convention A (the runner applies
    the single execution lag). Post-fix runner trial (data through
    2026-11-10): turtle_s1 4.14%/0.63/-12.76%, turtle_s2 3.53%/0.49/
    -17.84%, turtle_s1_ls -0.60%/-0.07/-25.58%, turtle_s2_ls 0.39%/
    0.04/-23.97%, donchian_channel_regime 5.64%/0.53/-31.13% (pre-fix:
    4.88/4.32/0.11/1.08/7.87% CAGR). Every mode falls — the accidental
    extra day had acted as a confirmation filter; the lower numbers are
    the honest cost of Convention-A correctness.

Donchian Channel / Turtle Trading system.

Faithful implementation of the Turtle Trading rules (Richard Dennis /
William Eckhardt, 1980s; documented in Curtis Faith, "Way of the Turtle",
McGraw-Hill 2007), adapted for ETFs.

Turtle rules implemented:
  System 1: 20-day breakout entry; 10-day breakout exit; skip entry if
            the last S1 breakout was profitable (proper skip rule with
            shadow tracking).
  System 2: 55-day breakout entry; 20-day breakout exit; no skip rule.
  N: 20-day exponential moving average of True Range.
  Position sizing: 1 unit = (1% x equity) / N shares; each unit risks 2%
            at the 2N stop.
  Stop-loss: 2N from entry, moved to breakeven after first pyramid add.
  Pyramiding: add 1 unit at +0.5N, +1.0N, +1.5N (max 4 units).

ETF adaptations (flagged):
  A1: OHLC from yfinance (shared cache holds closes only). Breakout
      signals use close vs prior channel. weights() returns signal-date
      weights per Convention A (#228: the old inner shifts that baked a
      second lag into the returned weights were removed); the runner
      applies the single execution lag, so fills occur at close t+1.
  A2: Weight capped at 1.0 (long/flat) or [-1, 1] (long/short). The
      Turtles used futures leverage; we do not exceed 100% per side.
  A3: donchian_channel_regime mode is NOT a Turtle rule -- it is a
      separate channel-position regime filter included for comparison.

Modes:
  turtle_s1       - System 1 (20d entry / 10d exit), long/flat
  turtle_s2       - System 2 (55d entry / 20d exit), long/flat
  turtle_s1_ls    - System 1, long/short
  turtle_s2_ls    - System 2, long/short
  donchian_channel_regime - (NOT Turtle) channel position -> bull/bear.

CITATIONS
- Faith, C. "Way of the Turtle", McGraw-Hill (2007).
- Covel, M. "Trend Following", 5th ed. (2017).

ALGORITHM INTUITION:
  Bets that price breaking out of a recent range (Donchian channel, moving-average cross) signals a new trend worth following. Breakouts capture the start of sustained moves; the channel defines the recent equilibrium to break from.

WHEN IT WORKS:
  Clean trending breakouts — strong momentum markets where price decisively leaves its range and keeps going. 2019-2021 trend markets rewarded breakout entries.

WHEN IT DOESN'T:
  Range-bound, mean-reverting markets — false breakouts that reverse immediately are the classic failure (2015-2016, 2018). Whipsaw city when volatility expands without direction.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: ETF adaptation (no futures sizing); otherwise faithful incl. skip rule. Replication status: labeled reconstruction (not yet validated vs published figures).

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

import logging
import os

import numpy as np
import pandas as pd

from algo import Algo

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "SPY"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [".csv"],
}

logger = logging.getLogger(__name__)

# Per-algorithm ticker roles — the single place to update tickers for the
# Donchian Turtle. Each registry entry references this via "tickers".
# Algo logic reads tickers from self.config["tickers"], never from literals.
_TICKERS = {
    "risky": "SPY",  # traded asset (turtle breakout system)
    "cash": "BIL",  # safe remainder (1 - |position|)
}

DONCHIAN_MODE_REGISTRY = {
    "turtle_s1": {"system": 1, "long_short": False, "tickers": _TICKERS},
    "turtle_s2": {"system": 2, "long_short": False, "tickers": _TICKERS},
    "turtle_s1_ls": {"system": 1, "long_short": True, "tickers": _TICKERS},
    "turtle_s2_ls": {"system": 2, "long_short": True, "tickers": _TICKERS},
    "donchian_channel_regime": {"system": 0, "long_short": False, "tickers": _TICKERS},
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"DonchianTurtle": ["turtle_s1", "turtle_s2", "turtle_s1_ls", "turtle_s2_ls", "donchian_channel_regime"]}

RISK_PCT = 0.01  # 1% equity risk per unit at 1N
STOP_N = 2.0  # stop-loss at 2N
PYRAMID_STEP = 0.5  # add unit every 0.5N
MAX_UNITS = 4


def _true_range(high: pd.Series, low: pd.Series, close: pd.Series) -> pd.Series:
    prev_close = close.shift(1)
    return pd.concat(
        [
            high - low,
            (high - prev_close).abs(),
            (low - prev_close).abs(),
        ],
        axis=1,
    ).max(axis=1)


def _atr(high: pd.Series, low: pd.Series, close: pd.Series, n: int = 20) -> pd.Series:
    return _true_range(high, low, close).ewm(span=n, adjust=False).mean()


def _donchian(high: pd.Series, low: pd.Series, n: int):
    return high.rolling(n).max(), low.rolling(n).min()


def _load_ohlc_cached(ticker: str, start: pd.Timestamp, end: pd.Timestamp) -> pd.DataFrame:
    """SPY OHLC with a local disk cache (2026-10-13 audit fix).

    Previously weights() called yf.download on EVERY backtest run: slow,
    non-reproducible (Yahoo revisions silently change history), and fatal
    when offline. Now data/donchian_ohlc_<ticker>.csv is read when it
    covers [start, end]; otherwise the full span is downloaded once and
    the cache is (over)written, with a printed notice so the download is
    never a silent surprise. A failed download raises loudly.
    """
    import yfinance as yf

    repo_root = os.path.dirname(os.path.abspath(__file__))
    cache_path = os.path.join(repo_root, "data", f"donchian_ohlc_{ticker}.csv")
    start_ts, end_ts = pd.Timestamp(start), pd.Timestamp(end)
    if os.path.exists(cache_path):
        try:
            cached = pd.read_csv(cache_path, index_col=0, parse_dates=True)
            if len(cached) and cached.index[0] <= start_ts and cached.index[-1] >= end_ts:
                return cached
        except Exception as e:
            logger.warning(f"[donchian] corrupt cache for {ticker} ignored ({e}); re-downloading")
    print(f"  [donchian] downloading OHLC for {ticker} -> {cache_path}", flush=True)
    ohlc = yf.download(
        ticker,
        start="1990-01-01",
        end=(end_ts + pd.Timedelta(days=5)).strftime("%Y-%m-%d"),
        progress=False,
        auto_adjust=True,
    )
    if ohlc is None or len(ohlc) == 0:
        raise RuntimeError(f"donchian: yfinance download failed for {ticker} and no cache at {cache_path}")
    if isinstance(ohlc.columns, pd.MultiIndex):
        ohlc.columns = ohlc.columns.get_level_values(0)
    ohlc = ohlc[["Open", "High", "Low", "Close"]]
    ohlc.to_csv(cache_path)
    return ohlc


class DonchianTurtle(Algo):
    """Turtle breakout system on SPY with proper stops/pyramiding."""

    PRICE_TYPE = "absolute"

    def __init__(self, mode: str = "turtle_s2", config=None, **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        self.config = config if config is not None else {}
        cfg = DONCHIAN_MODE_REGISTRY[mode]
        self.system = cfg["system"]
        self.long_short = cfg["long_short"]
        self.ticker = self.config["tickers"]["risky"]

    @classmethod
    def from_registry(cls, mode: str = "turtle_s2", **kwargs):
        # Explicit MODE_REGISTRY reference: the runner greps from_registry
        # source text to associate registries with classes.
        _ = DONCHIAN_MODE_REGISTRY
        if mode not in DONCHIAN_MODE_REGISTRY:
            raise ValueError(f"Unknown Donchian mode: {mode}")
        cfg = DONCHIAN_MODE_REGISTRY[mode].copy()
        return cls(mode=mode, config=cfg, **kwargs)

    def _turtle_positions(self, high: pd.Series, low: pd.Series, close: pd.Series) -> pd.Series:
        sys1 = self.system == 1
        entry_n = 20 if sys1 else 55
        exit_n = 10 if sys1 else 20

        hi_entry, lo_entry = _donchian(high, low, entry_n)
        hi_exit, lo_exit = _donchian(high, low, exit_n)
        n = _atr(high, low, close, 20)

        idx = close.index
        pos_weight = pd.Series(0.0, index=idx)

        # --- trade state ---
        units = 0  # signed unit count
        entry_px = np.nan  # first unit entry price
        stop_px = np.nan  # current stop
        # S1 skip: track last completed S1 breakout P&L (incl. shadow)
        last_s1_profitable = False
        shadow_entry = np.nan  # shadow-track skipped breakouts
        shadow_dir = 0

        for i, dt in enumerate(idx):
            px = close.loc[dt]
            nv = n.loc[dt]
            if pd.isna(px) or pd.isna(nv) or nv <= 0:
                pos_weight.loc[dt] = pos_weight.iloc[i - 1] if i else 0.0
                continue

            # --- exits & stops for open position ---
            if units != 0:
                direction = 1 if units > 0 else -1
                # stop-loss check (2N from entry, ratcheted to breakeven)
                stopped = (px <= stop_px) if direction > 0 else (px >= stop_px)
                # breakout exit check
                broke = False
                if direction > 0 and px < lo_exit.shift(1).loc[dt]:
                    broke = True
                elif direction < 0 and px > hi_exit.shift(1).loc[dt]:
                    broke = True
                if stopped or broke:
                    # record P&L for S1 skip rule
                    if sys1:
                        pnl = (px - entry_px) * direction
                        last_s1_profitable = pnl > 0
                    units, entry_px, stop_px = 0, np.nan, np.nan

            # --- pyramid adds ---
            if units != 0:
                direction = 1 if units > 0 else -1
                # add at +0.5N steps from last add level
                add_level = entry_px + direction * (abs(units) * PYRAMID_STEP * nv)
                moved = (px >= add_level) if direction > 0 else (px <= add_level)
                if moved and abs(units) < MAX_UNITS:
                    units += direction
                    # ratchet stop to breakeven after first add
                    if abs(units) == 2:
                        stop_px = entry_px

            # --- entries ---
            if units == 0:
                le = px > hi_entry.shift(1).loc[dt]
                se = px < lo_entry.shift(1).loc[dt]
                # resolve shadow tracking for skipped S1 breakouts
                if sys1 and shadow_dir != 0 and not pd.isna(shadow_entry):
                    spnl = (px - shadow_entry) * shadow_dir
                    # shadow exit on opposite breakout
                    shadow_broke = (shadow_dir > 0 and px < lo_exit.shift(1).loc[dt]) or (
                        shadow_dir < 0 and px > hi_exit.shift(1).loc[dt]
                    )
                    if shadow_broke or abs(spnl) >= 2 * nv:
                        last_s1_profitable = spnl > 0
                        shadow_dir, shadow_entry = 0, np.nan
                take_long = le and not (sys1 and last_s1_profitable)
                take_short = se and self.long_short and not (sys1 and last_s1_profitable)
                if take_long:
                    units, entry_px = 1, px
                    stop_px = px - STOP_N * nv
                    last_s1_profitable = False
                    shadow_dir, shadow_entry = 0, np.nan
                elif take_short:
                    units, entry_px = -1, px
                    stop_px = px + STOP_N * nv
                    last_s1_profitable = False
                    shadow_dir, shadow_entry = 0, np.nan
                elif sys1 and (le or (se and self.long_short)):
                    # skipped by rule: shadow-track it
                    shadow_dir = 1 if le else -1
                    shadow_entry = px

            # --- convert units to weight: w = units * 1% * px / N ---
            w = units * RISK_PCT * px / nv
            if self.long_short:
                w = float(np.clip(w, -1, 1))
            else:
                w = float(np.clip(w, 0, 1))
            pos_weight.loc[dt] = w

        # #228: removed inner .shift(1) -- double execution lag. weights()
        # returns signal-date weights per Convention A; the runner applies
        # the single execution lag.
        return pos_weight

    def _regime_positions(self, high: pd.Series, low: pd.Series, close: pd.Series):
        hi55, lo55 = _donchian(high, low, 55)
        rng = (hi55 - lo55).replace(0, np.nan)
        # #228: removed inner .shift(1) -- double execution lag. weights()
        # returns signal-date weights per Convention A; the runner applies
        # the single execution lag.
        pct = ((close - lo55) / rng).clip(0, 1)
        w_spy = pd.Series(0.5, index=close.index)
        w_spy[pct > 0.8] = 1.0
        w_spy[pct < 0.2] = 0.0
        return w_spy.fillna(0.5)

    def weights(self, X: pd.DataFrame, **kwargs) -> pd.DataFrame:
        tickers = self.config["tickers"]
        _RISKY, _CASH = tickers["risky"], tickers["cash"]
        # Local disk cache (2026-10-13 audit fix): no live download per run.
        ohlc = _load_ohlc_cached(_RISKY, X.index[0], X.index[-1])
        high = ohlc["High"].reindex(X.index).ffill()
        low = ohlc["Low"].reindex(X.index).ffill()
        close = X[_RISKY] if _RISKY in X.columns else X.iloc[:, 0]

        cols = [_RISKY, _CASH]
        B = pd.DataFrame(0.0, index=X.index, columns=cols)
        if self.system == 0:
            w_spy = self._regime_positions(high, low, close)
        else:
            w_spy = self._turtle_positions(high, low, close)
        B[_RISKY] = w_spy
        B[_CASH] = (1.0 - B[_RISKY].abs()).clip(lower=0.0)
        return B


def main():
    from data_loader import load_prices_with_fallback
    from utils_plotting import compute_stats

    _t0 = DONCHIAN_MODE_REGISTRY["turtle_s2"]["tickers"]
    tickers = [_t0["risky"], _t0["cash"]]
    prices = load_prices_with_fallback(tickers)
    for mode in DONCHIAN_MODE_REGISTRY:
        algo = DonchianTurtle.from_registry(mode)
        res = algo.run(prices[tickers].dropna())
        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        eq = (1 + rets).cumprod()
        s = compute_stats(eq)
        print(f"{mode}: CAGR={s['CAGR']:.2%} Sharpe={s['Sharpe']:.2f} MaxDD={s['MaxDD']:.2%}")


if __name__ == "__main__":
    main()
