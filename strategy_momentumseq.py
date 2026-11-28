#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Momentum Sequence Strategy on SPY (TradingView "Momentum Sequence Strategy+ [Herman]" reconstruction).

SOURCE:
  - Site: TradingView, "Momentum Sequence Strategy+ [Herman]" by helmans13
    (https://www.tradingview.com/script/mmrInMTp-Momentum-Sequence-Strategy-Herman/),
    2026. Open-source Pine Script v6.
  - Replication status: LABELED RECONSTRUCTION — faithful port of the candle-
    sequence logic to our framework with next-open execution and a BIL cash
    leg. No published CAGR/Sharpe to validate against (author presents it as
    a research tool, not an optimized system).
  - What we implemented: pure price-action sequence detection on SPY daily
    bars. Long: bearish Main Candle followed by N consecutive bullish candles
    (each closing higher than the last, all lows above the Main Candle's
    low) -> enter long at next open. Stop at the Main Candle's low; take
    profit at R-multiple (default 1.5R) measured from entry. Short side is
    the exact mirror. One position at a time.
  - Validation: run `python3 strategy_momentumseq.py`; per-mode CSV at
    data/momentumseq_validation_20261012.csv.
  - NOTE 2026-10-13: B now shifted back one day (B[t]=w[t+1]) so the runner's B.shift(1) credits each held day's close-to-close return (was crediting the next day). main() now uses B.shift(1).
  - Our deviations: (1) next-open execution throughout — signal completes at
    close t, we enter at open t+1 (the original notes its own fill-price vs
    target-calculation gap); (2) BIL cash leg when flat (original is always
    in/out of the single instrument); (3) SPY daily only (original is
    timeframe-agnostic); (4) a 20-trading-day max holding cap so a position
    that drifts sideways without hitting stop or target does not sit forever
    (original holds until stop/target).

ALGORITHM INTUITION:
  A bearish candle followed by a run of steadily rising bullish candles
  whose lows never undercut the bearish candle's low shows sellers tried
  once and failed, then buyers took control step by step without giving
  ground. The Main Candle's low is the structural invalidation point: if
  price returns there, the thesis is dead. The R-multiple target turns the
  pattern's own risk distance into a proportional reward objective.

WHEN IT WORKS:
  Clean reversal points after sharp selloffs: the pattern fires at local
  bottoms where a single capitulation candle is followed by steady repair.
  Trending markets with orderly pullbacks: the sequence often completes
  mid-trend as a continuation signal. [inferred from logic]
WHEN IT DOESN'T:
  Choppy sideways markets: sequences complete but chop through the tight
  stop (Main Candle low is often close). Gap-heavy tapes: the stop is set
  from the Main Candle's low, but overnight gaps can skip it. Strong
  momentum crashes: the pattern needs N calm rising candles, which don't
  appear in freefall. [inferred from logic]

PAPER-UNIQUE ITEMS:
  - Pure OHLC-sequence logic: no moving averages, oscillators, volume, or
    higher-timeframe data — the signal is only the relationship between
    consecutive candles. This is rare among published strategies.
  - The "protected extreme" concept: the Main Candle's extreme must hold
    through the entire confirmation sequence, otherwise the setup is void.
  - Monotonic-close requirement: each confirmation candle must close above
    the prior one — stricter than "N up candles".
  - R-based target measured from the signal candle's close in the original;
    we measure from our actual next-open entry.

DRAWDOWN ANATOMY (observed, run `python3 strategy_momentumseq.py`):
  - seq5_long: 1.67% CAGR / 0.506 Sharpe / -11.74% MaxDD. Sequences are
    rare on daily SPY; the strategy sits in cash most of the time, so the
    return barely beats T-bills while the Sharpe reflects low volatility
    rather than edge.
  - seq3_long: 4.31% / 0.693 / -15.95%. Shorter sequences fire more often
    and catch more reversals; the best of the four modes but still well
    short of buy-and-hold.
  - seq5_both: 1.21% / 0.181 / -23.70%. Adding the short side hurts —
    bearish sequences on SPY are bull traps more often than not.
  - Lesson: candle-sequence patterns on a broad index ETF are too
    infrequent and too weak to beat buy-and-hold; they may work better
    cross-sectionally on individual stocks.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (momentumseq rows).
  - Validation: data/momentumseq_validation_20261012.csv.
  - Full library run: data/final_summary_report.csv.

MAINTENANCE NOTE FOR AI AGENTS:
  Modifying logic/thresholds/universe/rebalance/data MUST update the
  matching sections above; stale docs are worse than no docs. If a change
  makes any section wrong, mark it "needs review" rather than leaving it
  silently stale.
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
    "csv": ["momentumseq_validation_20261012.csv", "taa_prices.csv"],
}


HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")

SEQ_MODE_REGISTRY = {
    "seq5_long": {
        "tickers": {"equity": "SPY", "cash": "BIL"},
        "n_follow": 5,
        "r_mult": 1.5,
        "allow_short": False,
        "description": "Long-only: bearish main + 5 rising bullish candles, 1.5R target",
    },
    "seq3_long": {
        "tickers": {"equity": "SPY", "cash": "BIL"},
        "n_follow": 3,
        "r_mult": 1.5,
        "allow_short": False,
        "description": "Long-only: bearish main + 3 rising bullish candles, 1.5R target",
    },
    "seq5_both": {
        "tickers": {"equity": "SPY", "cash": "BIL"},
        "n_follow": 5,
        "r_mult": 1.5,
        "allow_short": True,
        "description": "Long+short: 5-candle sequences both directions, 1.5R target",
    },
    "seq5_long_2r": {
        "tickers": {"equity": "SPY", "cash": "BIL"},
        "n_follow": 5,
        "r_mult": 2.0,
        "allow_short": False,
        "description": "Long-only: bearish main + 5 rising bullish candles, 2R target",
    },
}
MODE_REGISTRY = SEQ_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"MomentumSeq": ["seq5_long", "seq3_long", "seq5_both", "seq5_long_2r"]}

MAX_HOLD_DAYS = 20


from taa_common.ohlc import _ohlc_from_closes, _ticker_ohlc


class MomentumSeq(Algo):
    """Momentum-sequence price-action system on SPY."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "MomentumSeq":
        key = mode.lower()
        if key not in SEQ_MODE_REGISTRY:
            raise ValueError(f"Unknown MomentumSeq mode: {mode}")
        cfg = SEQ_MODE_REGISTRY[key].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return MomentumSeq(
            tickers=tickers,
            mode=key,
            n_follow=kwargs.pop("n_follow", cfg["n_follow"]),
            r_mult=kwargs.pop("r_mult", cfg["r_mult"]),
            allow_short=kwargs.pop("allow_short", cfg["allow_short"]),
            **kwargs,
        )

    def __init__(self, tickers, mode="seq5_long", n_follow=5, r_mult=1.5, allow_short=False, **kwargs):
        super().__init__(min_history_months=12, **kwargs)
        self.tickers = dict(tickers)
        self.mode = mode
        self.n_follow = int(n_follow)
        self.r_mult = float(r_mult)
        self.allow_short = bool(allow_short)
        self.equity = self.tickers["equity"]
        self.cash = self.tickers["cash"]
        self.investable = []

    def _detect_sequences(self, ohlc: pd.DataFrame):
        """Detect completed long/short sequences at each close (no lookahead).

        Long sequence completing at bar t: bar t-N is bearish; bars
        t-N+1..t are all bullish, each closing above the prior close, and
        every one of their lows is strictly above bar t-N's low.
        Short is the mirror image.
        """
        o = ohlc["Open"]
        h = ohlc["High"]
        lo = ohlc["Low"]
        c = ohlc["Close"]
        n = self.n_follow

        bullish = c > o
        bearish = c < o

        long_sig = pd.Series(False, index=ohlc.index)
        short_sig = pd.Series(False, index=ohlc.index)
        # Store the Main Candle extreme for stop placement
        main_low = pd.Series(np.nan, index=ohlc.index)
        main_high = pd.Series(np.nan, index=ohlc.index)

        # Vectorized check over the window
        for i in range(n, len(ohlc)):
            # Long: main candle at i-n is bearish
            if bearish.iloc[i - n]:
                ok = True
                prev_close = c.iloc[i - n]
                mlo = lo.iloc[i - n]
                for j in range(i - n + 1, i + 1):
                    if not bullish.iloc[j]:
                        ok = False
                        break
                    if c.iloc[j] <= prev_close:
                        ok = False
                        break
                    if lo.iloc[j] <= mlo:
                        ok = False
                        break
                    prev_close = c.iloc[j]
                if ok:
                    long_sig.iloc[i] = True
                    main_low.iloc[i] = mlo
            # Short: main candle at i-n is bullish
            if self.allow_short and bullish.iloc[i - n]:
                ok = True
                prev_close = c.iloc[i - n]
                mhi = h.iloc[i - n]
                for j in range(i - n + 1, i + 1):
                    if not bearish.iloc[j]:
                        ok = False
                        break
                    if c.iloc[j] >= prev_close:
                        ok = False
                        break
                    if h.iloc[j] >= mhi:
                        ok = False
                        break
                    prev_close = c.iloc[j]
                if ok:
                    short_sig.iloc[i] = True
                    main_high.iloc[i] = mhi
        return long_sig, short_sig, main_low, main_high

    def _compute_weights(self, ohlc):
        long_sig, short_sig, main_low, main_high = self._detect_sequences(ohlc)
        o = ohlc["Open"]
        h = ohlc["High"]
        lo = ohlc["Low"]
        idx = ohlc.index

        # Weight series: +1 long, -1 short, 0 flat. Simulate day by day:
        # signal completes at close t -> enter at open t+1.
        w = pd.Series(0.0, index=idx)
        pos = 0  # 0 flat, 1 long, -1 short
        entry_px = np.nan
        stop_px = np.nan
        target_px = np.nan
        hold_days = 0

        for k in range(1, len(idx)):
            # k is "today"; decisions use data through close k-1, and we
            # check today's bar for stop/target only if already in a
            # position entered on a prior day.
            if pos != 0:
                # Check stop/target against today's bar
                if pos == 1:
                    if lo.iloc[k] <= stop_px:
                        pos = 0  # stopped out
                    elif h.iloc[k] >= target_px:
                        pos = 0  # target hit
                    elif hold_days >= MAX_HOLD_DAYS:
                        pos = 0
                    else:
                        hold_days += 1
                else:  # pos == -1
                    if h.iloc[k] >= stop_px:
                        pos = 0
                    elif lo.iloc[k] <= target_px:
                        pos = 0
                    elif hold_days >= MAX_HOLD_DAYS:
                        pos = 0
                    else:
                        hold_days += 1
            if pos == 0:
                # New signal from close k-1 -> enter at open k
                if long_sig.iloc[k - 1]:
                    entry_px = o.iloc[k]
                    stop_px = main_low.iloc[k - 1]
                    risk = entry_px - stop_px
                    if risk > 0:
                        target_px = entry_px + self.r_mult * risk
                        pos = 1
                        hold_days = 0
                elif short_sig.iloc[k - 1]:
                    entry_px = o.iloc[k]
                    stop_px = main_high.iloc[k - 1]
                    risk = stop_px - entry_px
                    if risk > 0:
                        target_px = entry_px - self.r_mult * risk
                        pos = -1
                        hold_days = 0
            w.iloc[k] = float(pos)

        # Warmup: need enough history for sequence detection
        w.iloc[:60] = np.nan

        # Runner convention (Convention A): w[k] is the position HELD
        # during day k (entered at day k's open on the prior close's
        # signal). Shift back one day so the runner's B.shift(1) credits
        # day k's close-to-close return to the position held that day.
        # (Entry is at the open; close-to-close is the documented proxy
        # for the open-to-close holding period.)
        w_aligned = w.shift(-1)
        w_aligned.iloc[-1] = w.iloc[-1]  # last row never earns; keep for plots

        cols = [self.equity, self.cash]
        B = pd.DataFrame(0.0, index=idx, columns=cols)
        B[self.equity] = w_aligned
        # Short: -1 equity + 2 cash (proceeds in cash). Long: +1/0. Flat: 0/1.
        B[self.cash] = np.where(w_aligned < 0, 2.0, 1.0 - w_aligned.abs())
        ok = w.notna()
        if not ok.any():
            return B.iloc[0:0], ohlc
        B = B.loc[ok.index[ok][0] :]
        self.investable = cols
        return B, ohlc

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0) -> AlgoResult:
        if prices_daily is not None:
            px_close = prices_daily.astype(float).sort_index()
            df = _ohlc_from_closes(px_close, self.equity)
        else:
            df = pd.read_parquet(ensure_cache("turtle_etf_ohlc.parquet"))
            px_close = (
                pd.read_csv(ensure_cache("taa_prices.csv"), index_col=0, parse_dates=True).astype(float).sort_index()
            )
        ohlc = _ticker_ohlc(df, self.equity)
        B, _ = self._compute_weights(ohlc)
        if len(B) == 0:
            raise RuntimeError("MomentumSeq: no valid weights.")
        cols = [self.equity, self.cash]
        # Drop weekend rows BEFORE pct_change: SPY/BIL are NaN on weekends,
        # so Monday pct_change would be NaN->filled to 1.0, zeroing ~12y of
        # Monday P&L.
        rets = px_close[cols].dropna().pct_change(fill_method=None).add(1.0).fillna(1.0)
        # Reindex to B.index (trading days); weekends get 1.0 (no return)
        rets = rets.reindex(B.index).fillna(1.0)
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
    print("MOMENTUM SEQUENCE (TradingView Herman reconstruction)")
    print("=" * 72)
    for mode in SEQ_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        try:
            a = MomentumSeq.from_registry(mode)
            res = a.run_daily_direct()
            # Runner convention: B is decision-aligned; shift(1) for
            # next-day execution (same-day would be a 1-day lookahead).
            rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1)
            eq = (1 + rets).cumprod()
            s = compute_stats(eq)
            rows.append({"mode": mode, "cagr": s["CAGR"], "sharpe": s["Sharpe"], "maxdd": s["MaxDD"]})
            print(f"  CAGR {s['CAGR']:.2%}  Sharpe {s['Sharpe']:.3f}  MaxDD {s['MaxDD']:.2%}", flush=True)
        except Exception as e:  # noqa
            print(f"  FAILED: {e}", flush=True)
            rows.append({"mode": mode, "cagr": np.nan, "sharpe": np.nan, "maxdd": np.nan})
    pd.DataFrame(rows).to_csv(os.path.join(DATA, "momentumseq_validation_20261012.csv"), index=False)
    print("\nwrote data/momentumseq_validation_20261012.csv")


if __name__ == "__main__":
    main()
