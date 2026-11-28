#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Parabolic SAR trend-following system on SPY.

SOURCE:
  - Paper/site: je-suis-tm/quant-trading, "Parabolic SAR backtest.py"
    (https://github.com/je-suis-tm/quant-trading), 2018. Community
    implementation of Welles Wilder's Parabolic SAR (Wilder 1978, "New
    Concepts in Technical Trading Systems").
  - Replication status: LABELED RECONSTRUCTION — faithful port of the
    repo's signal rule (long when SAR < close, flat when SAR > close) to
    our framework with Convention-A close execution and a BIL cash leg.
    The original used a custom SAR implementation; we use the textbook
    Wilder recursion (AF starts 0.02, steps 0.02, caps 0.20). No
    published CAGR/Sharpe to validate against.
  - What we implemented: textbook Parabolic SAR on daily SPY OHLC.
    Long/flat: 100% SPY when SAR(t) < close(t), else 100% BIL.
    Modes are sar_longflat and sar_tight only (see SAR_MODE_REGISTRY);
    there is no short leg.
    Signals at close, applied next trading day (one shift, no lookahead).
  - Validation: run `python3 strategy_parabolicsar.py`; per-mode CSV at
    data/parabolicsar_validation_20261012.csv.
  - NOTE 2026-10-13: removed internal w_sig.shift(1) (was double-lagging every signal by a day under the runner's B.shift(1); B is now decision-aligned). main() now uses B.shift(1).
  - Our deviations: Convention-A close execution (original: same-day —
    the signal-day close move is not captured);
    standard Wilder AF schedule (original repo's custom loop matches
    Wilder's within rounding); BIL cash leg.

ALGORITHM INTUITION:
  The Parabolic SAR is a trailing stop that accelerates: it starts far
  from price and each day moves closer by an acceleration factor that
  grows the longer the trend lasts (0.02 -> 0.20). In an uptrend the SAR
  dots sit below price and ratchet up; when price finally breaks below
  a dot, the system flips. It is a pure trend-following exit/entry
  machine: it stays long through wiggles (SAR far away early) but
  cuts quickly once a trend matures (SAR hugging price). The flip side
  is whipsaw — in sideways markets price crosses the dots constantly.

WHEN IT WORKS:
  Clean sustained trends (2013, 2017, 2019): SAR trails well below,
  the system rides the whole move. Fast crash exits: because AF ramps
  in a mature trend, the SAR is close to price at tops and flips out
  quickly (faster than a 200DMA). [inferred from logic]

WHEN IT DOESN'T:
  Sideways chop (2015, 2018-Q4, 2023): price oscillates across the SAR
  dots — repeated false flips bleed return. V-bottoms (Mar 2020): the
  SAR flips short/flat at the lows and re-enters late. [inferred]

PAPER-UNIQUE ITEMS:
  - Wilder's AF schedule (0.02 start, +0.02 per new extreme, 0.20 cap)
    exactly — many "SAR" implementations use different defaults.
  - Extreme-point (EP) ratchet: SAR can never move against the trend
    (long SAR only rises) — enforced explicitly.
  - Two-bar SAR initialization on flips per Wilder's rule (SAR set to
    prior EP on reversal).
  - Binary long/flat only in sar_longflat; sar_tight uses AF cap 0.10
    (less whipsaw, later exits) as a sensitivity mode.

DRAWDOWN ANATOMY (observed, run `python3 strategy_parabolicsar.py`):
  - See data/parabolicsar_validation_20261012.csv. Expected character:
    whipsaw clusters in chop (2015-16, 2018) and late re-entry after
    V-bottoms (2020). [to be filled by the validation run]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (parabolicsar rows).
  - Validation: data/parabolicsar_validation_20261012.csv.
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
    "csv": ["parabolicsar_validation_20261012.csv", "taa_prices.csv"],
}


HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")

from taa_common.ohlc import _ohlc_from_closes
from taa_common.ohlc import _ticker_ohlc_v2 as _ticker_ohlc

SAR_MODE_REGISTRY = {
    "sar_longflat": {
        "tickers": {"equity": "SPY", "cash": "BIL"},
        "af_start": 0.02,
        "af_step": 0.02,
        "af_max": 0.20,
        "description": "Wilder SAR, long/flat",
    },
    "sar_tight": {
        "tickers": {"equity": "SPY", "cash": "BIL"},
        "af_start": 0.02,
        "af_step": 0.02,
        "af_max": 0.10,
        "description": "Wilder SAR with 0.10 AF cap (fewer flips)",
    },
}
MODE_REGISTRY = SAR_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"ParabolicSAR": ["sar_longflat", "sar_tight"]}


def _parabolic_sar(
    high: pd.Series, low: pd.Series, close: pd.Series, af_start=0.02, af_step=0.02, af_max=0.20
) -> pd.Series:
    """Textbook Wilder Parabolic SAR. long=True encoded as +1, short as -1
    via the returned SAR series; caller compares SAR vs close."""
    h = high.to_numpy()
    l = low.to_numpy()
    n = len(h)
    sar = np.full(n, np.nan)
    # Start long.
    bull = True
    af = af_start
    ep = h[0]
    sar[0] = l[0]
    for i in range(1, n):
        prev_sar = sar[i - 1]
        if bull:
            s = prev_sar + af * (ep - prev_sar)
            # SAR can never be above the prior two lows.
            s = min(s, l[i - 1], l[i - 2] if i >= 2 else l[i - 1])
            if l[i] < s:
                # Flip to short.
                bull = False
                s = ep  # Wilder: SAR set to prior EP on reversal
                ep = l[i]
                af = af_start
            else:
                if h[i] > ep:
                    ep = h[i]
                    af = min(af + af_step, af_max)
        else:
            s = prev_sar + af * (ep - prev_sar)
            s = max(s, h[i - 1], h[i - 2] if i >= 2 else h[i - 1])
            if h[i] > s:
                bull = True
                s = ep
                ep = h[i]
                af = af_start
            else:
                if l[i] < ep:
                    ep = l[i]
                    af = min(af + af_step, af_max)
        sar[i] = s
    return pd.Series(sar, index=high.index)


class ParabolicSAR(Algo):
    """Wilder Parabolic SAR trend system on SPY."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "ParabolicSAR":
        key = mode.lower()
        if key not in SAR_MODE_REGISTRY:
            raise ValueError(f"Unknown ParabolicSAR mode: {mode}")
        cfg = SAR_MODE_REGISTRY[key].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return ParabolicSAR(
            tickers=tickers,
            mode=key,
            af_start=kwargs.pop("af_start", cfg["af_start"]),
            af_step=kwargs.pop("af_step", cfg["af_step"]),
            af_max=kwargs.pop("af_max", cfg["af_max"]),
            **kwargs,
        )

    def __init__(self, tickers, mode="sar_longflat", af_start=0.02, af_step=0.02, af_max=0.20, **kwargs):
        super().__init__(min_history_months=12, **kwargs)
        self.tickers = dict(tickers)
        self.mode = mode
        self.af_start = af_start
        self.af_step = af_step
        self.af_max = af_max
        self.equity = self.tickers["equity"]
        self.cash = self.tickers["cash"]
        self.investable = []

    def _load_ohlc(self, prices_daily=None):
        if prices_daily is not None:
            df = _ohlc_from_closes(prices_daily.astype(float).sort_index(), self.equity)
        else:
            df = pd.read_parquet(ensure_cache("turtle_etf_ohlc.parquet"))
        ohlc = _ticker_ohlc(df, self.equity)
        return ohlc[["High", "Low", "Close"]]

    def _compute_weights(self, ohlc):
        sar = _parabolic_sar(ohlc["High"], ohlc["Low"], ohlc["Close"], self.af_start, self.af_step, self.af_max)
        # Long when SAR < close (SAR dots below price = uptrend).
        w_sig = (sar < ohlc["Close"]).astype(float)
        w_sig[sar.isna()] = np.nan
        # Convention A: keep the signal decision-aligned (w_sig[t] formed
        # at day t's close). The runner applies B.shift(1) for next-day
        # execution. (A .shift(1) here would double-lag every signal by
        # a day under the runner.)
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
        if prices_daily is None:
            ohlc = self._load_ohlc(None)
        else:
            ohlc = self._load_ohlc(prices_daily)
        B, _ = self._compute_weights(ohlc)
        if len(B) == 0:
            raise RuntimeError("ParabolicSAR: no valid weights.")
        if prices_daily is not None:
            px_close = prices_daily.astype(float).sort_index()
        else:
            px_close = (
                pd.read_csv(ensure_cache("taa_prices.csv"), index_col=0, parse_dates=True).astype(float).sort_index()
            )
        cols = [self.equity, self.cash]
        rets = px_close[cols].pct_change(fill_method=None).add(1.0).fillna(1.0)
        rets = rets.loc[B.index]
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
    print("PARABOLIC SAR (Wilder 1978; je-suis-tm/quant-trading reconstruction)")
    print("=" * 72)
    for mode in SAR_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        try:
            a = ParabolicSAR.from_registry(mode)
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
    pd.DataFrame(rows).to_csv(os.path.join(DATA, "parabolicsar_validation_20261012.csv"), index=False)
    print("\nwrote data/parabolicsar_validation_20261012.csv")


if __name__ == "__main__":
    main()
