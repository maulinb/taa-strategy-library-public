#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Awesome Oscillator (Bill Williams) trend system on SPY.

SOURCE:
  - Paper/site: je-suis-tm/quant-trading, "Awesome Oscillator
    backtest.py" (https://github.com/je-suis-tm/quant-trading), 2018.
    Implements Bill Williams' Awesome Oscillator (Williams 1998,
    "New Trading Dimensions"): AO = SMA5(median price) - SMA34(median
    price), where median price = (High + Low) / 2.
  - Replication status: LABELED RECONSTRUCTION — faithful port of the
    repo's rule (long when AO fast MA >= slow MA) to our framework with
    next-open execution and a BIL cash leg. No published CAGR/Sharpe
    to validate against.
  - What we implemented: AO(5,34) on SPY median price. awesome_cross:
    100% SPY when SMA5(med) >= SMA34(med), else 100% BIL.
    awesome_zero: 100% SPY when AO > 0 (equivalent to the cross on the
    oscillator itself, kept as a labeled variant). Signals at close,
    applied next trading day (one shift, no lookahead).
  - Validation: run `python3 strategy_awesome.py`; per-mode CSV at
    data/awesome_validation_20261012.csv.
  - Our deviations: next-open execution (original: same-day);
    BIL cash leg; SPY only.

ALGORITHM INTUITION:
  The Awesome Oscillator measures the gap between short-term (5-bar)
  and medium-term (34-bar) momentum using the *median* price instead
  of the close — Williams' argument is that the median better reflects
  the bar's consensus value. When the fast average sits above the slow
  one, near-term momentum exceeds the baseline: stay long. It is a
  MACD with (5,34) on median price rather than (12,26) on closes —
  faster and twitchier than MACD, slower than a 5/20 price crossover.

WHEN IT WORKS:
  Smooth medium-term trends: the 34-bar baseline filters chop that
  would whipsaw a 5/20 system, while the 5-bar fast leg still reacts
  faster than MACD. [inferred from logic]

WHEN IT DOESN'T:
  Chop around the 34-bar average: repeated crosses with no follow
  through. Sharp reversals: the 34-bar leg lags badly (same failure
  as every slow-MA system). [inferred]

PAPER-UNIQUE ITEMS:
  - Median-price MAs (not closes) — the Williams signature; most
    crossover systems use closes.
  - (5,34) pair — Williams' chosen lengths (34 is a Fibonacci number);
    not the (12,26,9) MACD standard.
  - No signal line / histogram in the base rule — pure fast-vs-slow
    cross, simpler than MACD's triple structure.

DRAWDOWN ANATOMY (observed, run `python3 strategy_awesome.py`):
  - See data/awesome_validation_20261012.csv. Expected character:
    whipsaw in range-bound markets; late exits in fast selloffs.
    [to be filled by the validation run]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (awesome rows).
  - Validation: data/awesome_validation_20261012.csv.
  - 2026-10-13 audit fix: removed the in-code w_sig.shift(1); B_d[t] now
    carries the signal decided at close t (Convention A) and the runner's
    B.shift(1) applies the one-day execution lag. Previously double-shifted
    (two-day stale signal). Re-validate on the next full run.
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
    "csv": ["awesome_validation_20261012.csv", "taa_prices.csv"],
}


HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")

from taa_common.ohlc import _ticker_ohlc_v2 as _ticker_ohlc

AO_MODE_REGISTRY = {
    "awesome_cross": {
        "tickers": {"equity": "SPY", "cash": "BIL"},
        "fast": 5,
        "slow": 34,
        "description": "AO(5,34): long when SMA5(med) >= SMA34(med)",
    },
    "awesome_zero": {
        "tickers": {"equity": "SPY", "cash": "BIL"},
        "fast": 5,
        "slow": 34,
        "description": "AO(5,34): long when AO > 0 (zero-line cross)",
    },
}
MODE_REGISTRY = AO_MODE_REGISTRY


class AwesomeOscillator(Algo):
    """Bill Williams Awesome Oscillator system on SPY."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "AwesomeOscillator":
        key = mode.lower()
        if key not in AO_MODE_REGISTRY:
            raise ValueError(f"Unknown AwesomeOscillator mode: {mode}")
        cfg = AO_MODE_REGISTRY[key].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return AwesomeOscillator(
            tickers=tickers,
            mode=key,
            fast=kwargs.pop("fast", cfg["fast"]),
            slow=kwargs.pop("slow", cfg["slow"]),
            **kwargs,
        )

    def __init__(self, tickers, mode="awesome_cross", fast=5, slow=34, **kwargs):
        super().__init__(min_history_months=12, **kwargs)
        self.tickers = dict(tickers)
        self.mode = mode
        self.fast = int(fast)
        self.slow = int(slow)
        self.equity = self.tickers["equity"]
        self.cash = self.tickers["cash"]
        self.investable = []

    def _load_ohlc(self):
        df = pd.read_parquet(ensure_cache("turtle_etf_ohlc.parquet"))
        ohlc = _ticker_ohlc(df, self.equity)
        return ohlc[["High", "Low"]]

    def _compute_weights(self, ohlc):
        med = (ohlc["High"] + ohlc["Low"]) / 2.0
        ma_fast = med.rolling(self.fast).mean()
        ma_slow = med.rolling(self.slow).mean()
        ao = ma_fast - ma_slow
        if self.mode == "awesome_cross":
            w_sig = (ma_fast >= ma_slow).astype(float)
        else:  # awesome_zero
            w_sig = (ao > 0).astype(float)
        w_sig[ma_slow.isna()] = np.nan
        # Convention A (fixed 2026-10-13): w[t] = signal decided at close t
        # (data through t); the runner's B.shift(1) applies the one-day
        # execution lag. The old w_sig.shift(1) here stacked with the
        # runner's shift into a two-day stale signal.
        w = w_sig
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
        if prices_daily is not None and {"High", "Low"}.issubset(prices_daily.columns):
            ohlc = prices_daily[["High", "Low"]]
        else:
            ohlc = self._load_ohlc()
        B, _ = self._compute_weights(ohlc)
        if len(B) == 0:
            raise RuntimeError("AwesomeOscillator: no valid weights.")
        px_close = (
            prices_daily
            if prices_daily is not None
            else pd.read_csv(ensure_cache("taa_prices.csv"), index_col=0, parse_dates=True).astype(float).sort_index()
        )
        cols = [self.equity, self.cash]
        rets = px_close[cols].pct_change(fill_method=None).add(1.0).fillna(1.0)
        # The runner's panel can start later than the OHLC cache (common
        # valid period after dropna); align on the shared dates.
        idx = B.index.intersection(rets.index)
        if len(idx) == 0:
            raise RuntimeError("no overlap between weights and price panel")
        B = B.loc[idx]
        rets = rets.loc[idx]
        res = AlgoResult(rets, B[cols], initial_wealth=initial_wealth)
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
    print("AWESOME OSCILLATOR (Bill Williams; je-suis-tm/quant-trading recon.)")
    print("=" * 72)
    for mode in AO_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        try:
            a = AwesomeOscillator.from_registry(mode)
            res = a.run_daily_direct()
            # Standalone main(): no runner shift applies — lag explicitly.
            eq = (1 + (res.B.shift(1) * (res.X - 1)).sum(axis=1)).cumprod()
            s = compute_stats(eq)
            rows.append({"mode": mode, "cagr": s["CAGR"], "sharpe": s["Sharpe"], "maxdd": s["MaxDD"]})
            print(f"  CAGR {s['CAGR']:.2%}  Sharpe {s['Sharpe']:.3f}  MaxDD {s['MaxDD']:.2%}", flush=True)
        except Exception as e:  # noqa
            print(f"  FAILED: {e}", flush=True)
            rows.append({"mode": mode, "cagr": np.nan, "sharpe": np.nan, "maxdd": np.nan})
    pd.DataFrame(rows).to_csv(os.path.join(DATA, "awesome_validation_20261012.csv"), index=False)
    print("\nwrote data/awesome_validation_20261012.csv")


if __name__ == "__main__":
    main()
