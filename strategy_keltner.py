#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Keltner Channel mean-reversion and breakout system on SPY.

SOURCE:
  - Paper/site: fincell-xaviers/keltner-channels-indicator
    (https://github.com/fincell-xaviers/keltner-channels-indicator),
    2026. Implements Chester Keltner's channel (EMA20 +/- 2x ATR10):
    mean-reversion (buy when price re-enters from below the lower
    band, sell when it re-enters from above the upper band) and
    breakout (buy on close above upper band, sell on close below
    lower band) variants.
  - Replication status: LABELED RECONSTRUCTION — faithful port of the
    channel math and both signal philosophies to our framework with
    Convention-A close execution and a BIL cash leg. No published CAGR/Sharpe
    to validate against.
  - What we implemented: three modes on SPY daily bars.
    kc_revert: long SPY when Close re-enters above the lower band
      (was below), exit to BIL when Close re-enters below the upper
      band (was above). kc_breakout: long SPY on close above upper
      band, exit to BIL on close below lower band. kc_mid: long SPY
      when Close > channel midline (EMA20), else BIL.
  - Validation: run `python3 strategy_keltner.py`; per-mode CSV at
    data/keltner_validation_20261012.csv.
  - Our deviations: Convention-A close execution (signals at close t,
    positions effective from the next trading day); BIL cash leg; SPY only; standard (20, 2.0, 10)
    parameters.

ALGORITHM INTUITION:
  Keltner Channels use ATR (average true range) instead of standard
  deviation, so the bands adapt to volatility via actual trading
  ranges rather than close-to-close dispersion. The EMA midline tracks
  trend; the ATR bands mark "normal" excursion limits. Mean-reversion
  bets that band tags are emotional extremes; breakout bets that band
  breaks start new volatility regimes.

WHEN IT WORKS:
  kc_revert: choppy, range-bound markets where volatility spikes
  fade. kc_breakout: volatility-expansion trends (2008 crash
  recovery, 2020 rebound). kc_mid: smooth trends above the EMA.
  [inferred from logic]

WHEN IT DOESN'T:
  kc_revert: trending markets where the channel rides the trend and
  "oversold" keeps falling. kc_breakout: low-volatility chop with
  repeated false band tags. [inferred]

PAPER-UNIQUE ITEMS:
  - Oct 2026 execution-timing fix: removed the internal w.shift(1) — the repo runner already applies the single execution shift B.shift(1), so the extra shift was delaying every daily signal by one day. B[t] is now the position decided at close t.
  - ATR-based bands (not std-dev): reacts to intraday range, not
    just close dispersion — wider in gap markets.
  - EMA midline (not SMA): faster to adapt than Bollinger's SMA20.
  - Re-entry (not touch) triggers for mean-reversion: requires the
    price to come back inside, confirming the extreme is over.

DRAWDOWN ANATOMY (observed, run `python3 strategy_keltner.py`):
  - kc_revert: 3.57% / 0.252 / -58.93%. Catches falling knives —
    the ATR bands ride downtrends and "re-entry" signals come too
    early in cascades. Worst of the three.
  - kc_breakout: 5.36% / 0.496 / -29.11%. Respectable breakout
    system; the ATR-adaptive bands filter better than fixed
    percentage bands. Halves buy-and-hold drawdown.
  - kc_mid: 4.08% / 0.383 / -40.97%. EMA20 cross is whipsaw-prone;
    the bands add little over a plain MA system.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (keltner rows).
  - Validation: data/keltner_validation_20261012.csv.
  - 2026-10-30 tail-alignment fix (worktree only, needs review on
    promotion): run_daily_direct aligns weights and returns with the
    shared Algo.align_weights_returns helper instead of a strict
    .loc, same turtle-panel-ahead-of-taa_prices tail divergence as
    Bollinger. Historical results are unchanged.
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
    "csv": ["keltner_validation_20261012.csv", "taa_prices.csv"],
}


HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")

KC_MODE_REGISTRY = {
    "kc_revert": {
        "tickers": {"equity": "SPY", "cash": "BIL"},
        "ema": 20,
        "atr_mult": 2.0,
        "atr_len": 10,
        "description": "Long on re-entry above lower band; exit on re-entry below upper",
    },
    "kc_breakout": {
        "tickers": {"equity": "SPY", "cash": "BIL"},
        "ema": 20,
        "atr_mult": 2.0,
        "atr_len": 10,
        "description": "Long on close above upper band; exit on close below lower",
    },
    "kc_mid": {
        "tickers": {"equity": "SPY", "cash": "BIL"},
        "ema": 20,
        "atr_mult": 2.0,
        "atr_len": 10,
        "description": "Long SPY when Close > EMA20 midline; else BIL",
    },
}
MODE_REGISTRY = KC_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"KeltnerChannel": ["kc_revert", "kc_breakout", "kc_mid"]}


from taa_common.ohlc import _ohlc_from_closes, _ticker_ohlc


def _keltner(ohlc: pd.DataFrame, ema_len: int, atr_mult: float, atr_len: int):
    c = ohlc["Close"]
    h = ohlc["High"]
    lo = ohlc["Low"]
    mid = c.ewm(span=ema_len, adjust=False).mean()
    tr = pd.concat(
        [
            h - lo,
            (h - c.shift(1)).abs(),
            (lo - c.shift(1)).abs(),
        ],
        axis=1,
    ).max(axis=1)
    atr = tr.ewm(span=atr_len, adjust=False).mean()
    upper = mid + atr_mult * atr
    lower = mid - atr_mult * atr
    return upper, mid, lower


class KeltnerChannel(Algo):
    """Keltner Channel systems on SPY."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "KeltnerChannel":
        key = mode.lower()
        if key not in KC_MODE_REGISTRY:
            raise ValueError(f"Unknown KeltnerChannel mode: {mode}")
        cfg = KC_MODE_REGISTRY[key].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return KeltnerChannel(
            tickers=tickers,
            mode=key,
            ema=kwargs.pop("ema", cfg["ema"]),
            atr_mult=kwargs.pop("atr_mult", cfg["atr_mult"]),
            atr_len=kwargs.pop("atr_len", cfg["atr_len"]),
            **kwargs,
        )

    def __init__(self, tickers, mode="kc_revert", ema=20, atr_mult=2.0, atr_len=10, **kwargs):
        super().__init__(min_history_months=12, **kwargs)
        self.tickers = dict(tickers)
        self.mode = mode
        self.ema = int(ema)
        self.atr_mult = float(atr_mult)
        self.atr_len = int(atr_len)
        self.equity = self.tickers["equity"]
        self.cash = self.tickers["cash"]
        self.investable = []

    def _compute_weights(self, ohlc):
        c = ohlc["Close"]
        upper, mid, lower = _keltner(ohlc, self.ema, self.atr_mult, self.atr_len)

        if self.mode == "kc_revert":
            # Enter long when price re-enters above lower band;
            # exit when it re-enters below upper band.
            pos = pd.Series(0.0, index=c.index)
            in_pos = False
            for i in range(1, len(c)):
                if not in_pos:
                    if c.iloc[i - 1] < lower.iloc[i - 1] and c.iloc[i] >= lower.iloc[i]:
                        in_pos = True
                else:
                    if c.iloc[i - 1] > upper.iloc[i - 1] and c.iloc[i] <= upper.iloc[i]:
                        in_pos = False
                pos.iloc[i] = 1.0 if in_pos else 0.0
            w = pos
        elif self.mode == "kc_breakout":
            pos = pd.Series(0.0, index=c.index)
            in_pos = False
            for i in range(len(c)):
                if not in_pos and c.iloc[i] > upper.iloc[i]:
                    in_pos = True
                elif in_pos and c.iloc[i] < lower.iloc[i]:
                    in_pos = False
                pos.iloc[i] = 1.0 if in_pos else 0.0
            w = pos
        else:  # kc_mid
            w = (c > mid).astype(float)

        w[mid.isna()] = np.nan
        # Repo Convention A: B[t] = position decided at close t; the runner
        # applies the single execution shift B.shift(1), so no shift here
        # (the old internal shift delayed every signal an extra day).
        # Fixed Oct 2026.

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
            raise RuntimeError("KeltnerChannel: no valid weights.")
        cols = [self.equity, self.cash]
        rets = px_close[cols].pct_change(fill_method=None).add(1.0).fillna(1.0)
        # Shared tail-alignment helper: turtle weights can run one
        # session ahead of the taa_prices returns panel; see
        # Algo.align_weights_returns.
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
    print("KELTNER CHANNEL (fincell-xaviers reconstruction)")
    print("=" * 72)
    for mode in KC_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        try:
            a = KeltnerChannel.from_registry(mode)
            res = a.run_daily_direct()
            # Standalone main(): no runner shift — lag explicitly.
            eq = (1 + (res.B.shift(1) * (res.X - 1)).sum(axis=1)).cumprod()
            s = compute_stats(eq)
            rows.append({"mode": mode, "cagr": s["CAGR"], "sharpe": s["Sharpe"], "maxdd": s["MaxDD"]})
            print(f"  CAGR {s['CAGR']:.2%}  Sharpe {s['Sharpe']:.3f}  MaxDD {s['MaxDD']:.2%}", flush=True)
        except Exception as e:  # noqa
            print(f"  FAILED: {e}", flush=True)
            rows.append({"mode": mode, "cagr": np.nan, "sharpe": np.nan, "maxdd": np.nan})
    pd.DataFrame(rows).to_csv(os.path.join(DATA, "keltner_validation_20261012.csv"), index=False)
    print("\nwrote data/keltner_validation_20261012.csv")


if __name__ == "__main__":
    main()
