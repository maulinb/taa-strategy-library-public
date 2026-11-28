#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Bollinger Bands mean-reversion and pattern system on SPY.

SOURCE:
  - Paper/site: je-suis-tm/quant-trading, "Bollinger Bands Pattern
    Recognition backtest.py" (https://github.com/je-suis-tm/quant-trading),
    2018. Implements John Bollinger's bands (SMA20 +/- 2 sigma) plus a
    "Bottom W" double-bottom pattern recognizer: within a 75-day window,
    find first bottom touching the lower band, a middle peak near the
    mid band, a second (higher) bottom touching the lower band, then a
    breakout above the upper band = long signal.
  - Replication status: LABELED RECONSTRUCTION — faithful port of the
    band math and W-pattern logic to our framework with Convention-A
    close execution. No published CAGR/Sharpe to validate against.
  - What we implemented: three modes on SPY daily bars.
    bb_revert: long SPY when Close < lower band (oversold bounce),
      exit to BIL when Close > mid band. bb_breakout: long SPY when
      Close > upper band (trend continuation), exit to BIL when Close
      < mid band. bb_wpattern: long SPY for 20 days after a confirmed
      Bottom-W double bottom, else BIL.
  - Validation: run `python3 strategy_bollinger.py`; per-mode CSV at
    data/bollinger_validation_20261012.csv.
  - Our deviations: Convention-A close execution (signals at close t
    apply at close t+1 via the runner's one-day shift); BIL cash leg;
    SPY only. The W-pattern uses our own clean-room implementation of
    the described 4-condition logic.

ALGORITHM INTUITION:
  Bollinger Bands adapt to volatility: the bands widen in volatile
  markets and contract in calm ones. Mean-reversion bets that tags of
  the outer bands are overreactions that snap back to the mean.
  Breakout bets the opposite — that a band break starts a new trend.
  The Bottom-W pattern is a specific double-bottom: two tests of the
  lower band with a higher second low shows sellers exhausted twice,
  and the breakout confirms buyers took control.

WHEN IT WORKS:
  bb_revert: range-bound, mean-reverting markets where overextensions
  snap back. bb_breakout: strong trending markets where breakouts
  follow through. bb_wpattern: bottoming markets after selloffs.
  [inferred from logic]

WHEN IT DOESN'T:
  bb_revert: trending markets — catches falling knives as the bands
  ride down. bb_breakout: choppy markets — buys every false breakout.
  bb_wpattern: V-bottoms with no double-test; the pattern never forms.
  [inferred]

PAPER-UNIQUE ITEMS:
  - The Bottom-W 4-condition pattern specification (75-day window,
    lower-band touches, mid-band peak, higher second low, upper-band
    breakout) is je-suis-tm's codification, not standard Bollinger
    literature.
  - Classic (20, 2) band parameters throughout.

DRAWDOWN ANATOMY (observed, run `python3 strategy_bollinger.py`):
  - bb_revert: 6.02% / 0.508 / -36.58%. Mean-reversion captures
    oversold bounces but gets run over in sustained selloffs — the
    bands expand with the downtrend and "oversold" keeps getting more
    oversold (2008, 2020).
  - bb_breakout: 1.42% / 0.232 / -31.54%. Buys false breakouts in
    chop; the exit-below-mid rule cuts winners too early in real
    trends.
  - bb_wpattern: 0.92% / 0.498 / -5.34%. Fires rarely (strict
    4-condition pattern); mostly in BIL, so tiny drawdown but also
    tiny return — a capital-preservation mode, not a return engine.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (bollinger rows).
  - Validation: data/bollinger_validation_20261012.csv.
  - 2026-10-13 audit fix: removed the in-code w.shift(1); B_d[t] now carries
    the signal decided at close t (Convention A) and the runner's B.shift(1)
    applies the one-day execution lag. Previously double-shifted (two-day
    stale signal). Re-validate on the next full run.
  - 2026-10-30 tail-alignment fix (worktree only, needs review on
    promotion): run_daily_direct aligns weights and returns with the
    shared Algo.align_weights_returns helper instead of a strict
    .loc. In the Oct 30 run the turtle panel ran one session ahead
    (2026-10-29 vs 2026-10-28) and the strict lookup skipped all 3
    modes. Historical results are unchanged — signals are causal,
    and the only dropped row is the final, unexecutable signal
    under Convention-A close execution.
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
    "csv": ["bollinger_validation_20261012.csv", "taa_prices.csv"],
}


HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")

BB_MODE_REGISTRY = {
    "bb_revert": {
        "tickers": {"equity": "SPY", "cash": "BIL"},
        "window": 20,
        "num_std": 2.0,
        "description": "Long SPY when Close < lower band; exit to BIL above mid band",
    },
    "bb_breakout": {
        "tickers": {"equity": "SPY", "cash": "BIL"},
        "window": 20,
        "num_std": 2.0,
        "description": "Long SPY when Close > upper band; exit to BIL below mid band",
    },
    "bb_wpattern": {
        "tickers": {"equity": "SPY", "cash": "BIL"},
        "window": 20,
        "num_std": 2.0,
        "hold_days": 20,
        "description": "Long SPY 20d after Bottom-W double bottom; else BIL",
    },
}
MODE_REGISTRY = BB_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"BollingerBands": ["bb_revert", "bb_breakout", "bb_wpattern"]}


from taa_common.ohlc import _ticker_ohlc


def _bands(close: pd.Series, window: int, num_std: float):
    mid = close.rolling(window).mean()
    std = close.rolling(window).std()
    upper = mid + num_std * std
    lower = mid - num_std * std
    return upper, mid, lower


class BollingerBands(Algo):
    """Bollinger Bands systems on SPY."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "BollingerBands":
        key = mode.lower()
        if key not in BB_MODE_REGISTRY:
            raise ValueError(f"Unknown BollingerBands mode: {mode}")
        cfg = BB_MODE_REGISTRY[key].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return BollingerBands(
            tickers=tickers,
            mode=key,
            window=kwargs.pop("window", cfg["window"]),
            num_std=kwargs.pop("num_std", cfg["num_std"]),
            hold_days=kwargs.pop("hold_days", cfg.get("hold_days", 20)),
            **kwargs,
        )

    def __init__(self, tickers, mode="bb_revert", window=20, num_std=2.0, hold_days=20, **kwargs):
        super().__init__(min_history_months=12, **kwargs)
        self.tickers = dict(tickers)
        self.mode = mode
        self.window = int(window)
        self.num_std = float(num_std)
        self.hold_days = int(hold_days)
        self.equity = self.tickers["equity"]
        self.cash = self.tickers["cash"]
        self.investable = []

    def _detect_w(self, close: pd.Series, upper: pd.Series, mid: pd.Series, lower: pd.Series) -> pd.Series:
        """Detect Bottom-W double-bottom pattern.

        Within a 75-day lookback ending at t:
        1. First bottom: price touches/breaks lower band
        2. Middle peak: price recovers to near mid band
        3. Second bottom: price touches lower band again, HIGHER than first
        4. Breakout: price closes above upper band at t
        All conditions use data <= t (no lookahead).
        """
        out = pd.Series(False, index=close.index)
        period = 75
        vals = close.values
        up = upper.values
        md = mid.values
        lo = lower.values
        for i in range(period, len(vals)):
            if not (vals[i] > up[i]):
                continue  # need breakout at t
            # Search back for the W structure
            found = False
            # second bottom: most recent lower-band touch before t
            for m in range(i - 1, i - period, -1):
                if vals[m] <= lo[m]:
                    # middle peak: recovery toward mid band between m and i
                    seg = vals[m:i]
                    md_seg = md[m:i]
                    # peak = max distance recovery; require close to mid
                    peak_idx = m + np.argmax(seg)
                    if abs(seg[peak_idx - m] - md_seg[peak_idx - m]) > 0.5 * abs(md_seg[peak_idx - m] - lo[peak_idx]):
                        continue
                    # first bottom: earlier lower-band touch, lower than m
                    for k in range(m - 1, i - period, -1):
                        if vals[k] <= lo[k] and vals[k] < vals[m]:
                            found = True
                            break
                    break
            out.iloc[i] = found
        return out

    def _compute_weights(self, ohlc):
        c = ohlc["Close"]
        upper, mid, lower = _bands(c, self.window, self.num_std)

        if self.mode == "bb_revert":
            # Long when oversold (below lower band); exit above mid
            sig = pd.Series(0.0, index=c.index)
            sig[c < lower] = 1.0
            # state machine: enter on lower touch, exit on mid cross
            pos = pd.Series(0.0, index=c.index)
            in_pos = False
            for i in range(len(c)):
                if not in_pos and c.iloc[i] < lower.iloc[i]:
                    in_pos = True
                elif in_pos and c.iloc[i] > mid.iloc[i]:
                    in_pos = False
                pos.iloc[i] = 1.0 if in_pos else 0.0
            w = pos
        elif self.mode == "bb_breakout":
            pos = pd.Series(0.0, index=c.index)
            in_pos = False
            for i in range(len(c)):
                if not in_pos and c.iloc[i] > upper.iloc[i]:
                    in_pos = True
                elif in_pos and c.iloc[i] < mid.iloc[i]:
                    in_pos = False
                pos.iloc[i] = 1.0 if in_pos else 0.0
            w = pos
        else:  # bb_wpattern
            wpat = self._detect_w(c, upper, mid, lower)
            active = wpat.astype(int).rolling(self.hold_days, min_periods=1).max() > 0
            w = active.astype(float)

        w[mid.isna()] = np.nan
        # Convention A (fixed 2026-10-13): w[t] = signal decided at close t
        # (data through t); the runner's B.shift(1) applies the one-day
        # execution lag. The old w.shift(1) here stacked with the
        # runner's shift into a two-day stale signal.

        cols = [self.equity, self.cash]
        B = pd.DataFrame(0.0, index=ohlc.index, columns=cols)
        B[self.equity] = w
        B[self.cash] = 1.0 - w
        ok = B[self.equity].notna()
        if not ok.any():
            return B.iloc[0:0], ohlc
        B = B.loc[ok.index[ok][0] :]
        self.investable = cols
        return B, ohlc

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0) -> AlgoResult:
        if prices_daily is not None and self.equity in prices_daily.columns:
            # Bollinger only needs closes; use supplied data when available
            ohlc = pd.DataFrame({"Close": prices_daily[self.equity].astype(float)}).dropna()
        else:
            df = pd.read_parquet(ensure_cache("turtle_etf_ohlc.parquet"))
            ohlc = _ticker_ohlc(df, self.equity)
        B, _ = self._compute_weights(ohlc)
        if len(B) == 0:
            raise RuntimeError("BollingerBands: no valid weights.")
        px_close = (
            prices_daily
            if prices_daily is not None
            else pd.read_csv(ensure_cache("taa_prices.csv"), index_col=0, parse_dates=True).astype(float).sort_index()
        )
        cols = [self.equity, self.cash]
        rets = px_close[cols].pct_change(fill_method=None).add(1.0).fillna(1.0)
        # 2026-10-30 tail-alignment fix (shared helper): weights come
        # from the turtle panel while returns come from taa_prices,
        # and the two panels can diverge by one session at the tail.
        # The old strict rets.loc[B.index] raised KeyError on that
        # final row and skipped all 3 modes. See Algo.align_weights_returns.
        B, rets = self.align_weights_returns(B, rets)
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
    print("BOLLINGER BANDS (je-suis-tm/quant-trading reconstruction)")
    print("=" * 72)
    for mode in BB_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        try:
            a = BollingerBands.from_registry(mode)
            res = a.run_daily_direct()
            # Standalone main(): no runner shift applies — lag explicitly.
            eq = (1 + (res.B.shift(1) * (res.X - 1)).sum(axis=1)).cumprod()
            s = compute_stats(eq)
            rows.append({"mode": mode, "cagr": s["CAGR"], "sharpe": s["Sharpe"], "maxdd": s["MaxDD"]})
            print(f"  CAGR {s['CAGR']:.2%}  Sharpe {s['Sharpe']:.3f}  MaxDD {s['MaxDD']:.2%}", flush=True)
        except Exception as e:  # noqa
            print(f"  FAILED: {e}", flush=True)
            rows.append({"mode": mode, "cagr": np.nan, "sharpe": np.nan, "maxdd": np.nan})
    pd.DataFrame(rows).to_csv(os.path.join(DATA, "bollinger_validation_20261012.csv"), index=False)
    print("\nwrote data/bollinger_validation_20261012.csv")


if __name__ == "__main__":
    main()
