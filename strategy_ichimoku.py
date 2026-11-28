#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Ichimoku Cloud trend system on SPY.

SOURCE:
  - Paper/site: Ichimoku Kinko Hyo (Gochi Hosoda, 1960s) as
    implemented in sakshamverma2030/algorithmic-trading-framework-in-
    crypto-python (https://github.com/sakshamverma2030/
    algorithmic-trading-framework-in-crypto-python), 2026. Standard
    components: Tenkan-sen (9), Kijun-sen (26), Senkou Span A/B (52),
    displacement 26.
  - Replication status: LABELED RECONSTRUCTION — standard Hosoda
    rules ported to our framework with Convention-A close execution and a BIL
    cash leg. No published CAGR/Sharpe to validate against.
  - What we implemented: two modes on SPY daily bars.
    ichi_trend: 100% SPY when Close > cloud top AND Tenkan > Kijun,
      else 100% BIL. ichi_full: adds Chikou confirmation
      (Close[t] > Close[t-26]); exit when Close < cloud bottom OR
      Tenkan crosses below Kijun.
  - Validation: run `python3 strategy_ichimoku.py`; per-mode CSV at
    data/ichimoku_validation_20261012.csv.
  - Our deviations: Convention-A close execution (signals at close t,
    positions effective from the next trading day); BIL cash leg; SPY only. Cloud displacement handled
    causally: the cloud "visible" at t is the span computed at t-26
    (shifted forward 26); Chikou evaluated as Close[t] > Close[t-26],
    never using future data.

ALGORITHM INTUITION:
  Ichimoku is five indicators in one: Tenkan/Kijun capture short and
  medium momentum via midpoint (not average) of recent ranges;
  the cloud (Senkou A/B) projects support/resistance 26 days forward;
  Chikou confirms trend by comparing today's close to the price 26
  days ago. Price above the cloud with Tenkan above Kijun means
  short, medium, and forward-projected momentum all agree: strong
  uptrend. The cloud's thickness shows conviction — thin clouds flip
  easily.

WHEN IT WORKS:
  Sustained trends: the multi-confirmation structure keeps you in
  long trends and the cloud provides dynamic support. 2009-2020
  style grinding bull markets. [inferred from logic]

WHEN IT DOESN'T:
  Range-bound chop: TK crosses whipsaw and price oscillates around
  the cloud, generating repeated false signals. The 26-day
  displacement makes all components laggy in fast reversals.
  [inferred]

PAPER-UNIQUE ITEMS:
  - Oct 2026 execution-timing fix: removed the internal w.shift(1) — the repo runner already applies the single execution shift B.shift(1), so the extra shift was delaying every daily signal by one day. B[t] is now the position decided at close t.
  - Midpoint-based lines (HH+LL)/2, not moving averages — reacts to
    range expansion/contraction, not just closes.
  - 26-day forward displacement of the cloud — unique among
    indicators; requires careful causal handling.
  - Chikou span as a 26-day momentum confirmation, not a signal line.
  - Standard Hosoda parameters (9/26/52/26) from the 6-day trading
    week; kept as-is.

DRAWDOWN ANATOMY (observed, run `python3 strategy_ichimoku.py`):
  - ichi_trend: 5.52% / 0.605 / -28.26%. Classic trend-system
    profile: gives up ~4pp CAGR vs buy-and-hold but halves the
    drawdown. Late to exit waterfall declines (cloud displacement
    lags); whipsawed in 2015-16 chop.
  - ichi_full: 5.87% / 0.613 / -30.41%. Chikou confirmation adds a
    small edge over the basic TK+cloud rule — fewer false entries,
    slightly better risk-adjusted return.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (ichimoku rows).
  - Validation: data/ichimoku_validation_20261012.csv.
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
    "csv": ["ichimoku_validation_20261012.csv", "taa_prices.csv"],
}


HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")

ICHI_MODE_REGISTRY = {
    "ichi_trend": {
        "tickers": {"equity": "SPY", "cash": "BIL"},
        "tenkan": 9,
        "kijun": 26,
        "senkou_b": 52,
        "disp": 26,
        "description": "Long SPY when Close > cloud top and Tenkan > Kijun; else BIL",
    },
    "ichi_full": {
        "tickers": {"equity": "SPY", "cash": "BIL"},
        "tenkan": 9,
        "kijun": 26,
        "senkou_b": 52,
        "disp": 26,
        "description": "ichi_trend + Chikou confirmation; exit on cloud break or TK cross down",
    },
}
MODE_REGISTRY = ICHI_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"Ichimoku": ["ichi_trend", "ichi_full"]}


from taa_common.ohlc import _ohlc_from_closes, _ticker_ohlc


def _ichimoku(ohlc: pd.DataFrame, tenkan: int, kijun: int, senkou_b: int, disp: int):
    h = ohlc["High"]
    lo = ohlc["Low"]
    c = ohlc["Close"]
    tenkan_sen = (h.rolling(tenkan).max() + lo.rolling(tenkan).min()) / 2
    kijun_sen = (h.rolling(kijun).max() + lo.rolling(kijun).min()) / 2
    # Cloud visible at t = spans computed at t - disp
    span_a = ((tenkan_sen + kijun_sen) / 2).shift(disp)
    span_b = ((h.rolling(senkou_b).max() + lo.rolling(senkou_b).min()) / 2).shift(disp)
    cloud_top = pd.concat([span_a, span_b], axis=1).max(axis=1)
    cloud_bot = pd.concat([span_a, span_b], axis=1).min(axis=1)
    # Chikou confirmation (causal): Close[t] > Close[t - disp]
    chikou_ok = c > c.shift(disp)
    return tenkan_sen, kijun_sen, cloud_top, cloud_bot, chikou_ok


class Ichimoku(Algo):
    """Ichimoku Cloud trend system on SPY."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "Ichimoku":
        key = mode.lower()
        if key not in ICHI_MODE_REGISTRY:
            raise ValueError(f"Unknown Ichimoku mode: {mode}")
        cfg = ICHI_MODE_REGISTRY[key].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return Ichimoku(
            tickers=tickers,
            mode=key,
            tenkan=kwargs.pop("tenkan", cfg["tenkan"]),
            kijun=kwargs.pop("kijun", cfg["kijun"]),
            senkou_b=kwargs.pop("senkou_b", cfg["senkou_b"]),
            disp=kwargs.pop("disp", cfg["disp"]),
            **kwargs,
        )

    def __init__(self, tickers, mode="ichi_trend", tenkan=9, kijun=26, senkou_b=52, disp=26, **kwargs):
        super().__init__(min_history_months=12, **kwargs)
        self.tickers = dict(tickers)
        self.mode = mode
        self.tenkan = int(tenkan)
        self.kijun = int(kijun)
        self.senkou_b = int(senkou_b)
        self.disp = int(disp)
        self.equity = self.tickers["equity"]
        self.cash = self.tickers["cash"]
        self.investable = []

    def _compute_weights(self, ohlc):
        c = ohlc["Close"]
        tenkan_sen, kijun_sen, cloud_top, cloud_bot, chikou_ok = _ichimoku(
            ohlc, self.tenkan, self.kijun, self.senkou_b, self.disp
        )

        above_cloud = c > cloud_top
        tk_bull = tenkan_sen > kijun_sen

        if self.mode == "ichi_trend":
            w = (above_cloud & tk_bull).astype(float)
        else:  # ichi_full — state machine with explicit exit
            pos = pd.Series(0.0, index=c.index)
            in_pos = False
            tk_cross_down = (tenkan_sen < kijun_sen) & (tenkan_sen.shift(1) >= kijun_sen.shift(1))
            for i in range(len(c)):
                if not in_pos:
                    if above_cloud.iloc[i] and tk_bull.iloc[i] and chikou_ok.iloc[i]:
                        in_pos = True
                else:
                    if c.iloc[i] < cloud_bot.iloc[i] or tk_cross_down.iloc[i]:
                        in_pos = False
                pos.iloc[i] = 1.0 if in_pos else 0.0
            w = pos

        w[cloud_top.isna()] = np.nan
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
            raise RuntimeError("Ichimoku: no valid weights.")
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
    print("ICHIMOKU CLOUD (Hosoda; labeled reconstruction)")
    print("=" * 72)
    for mode in ICHI_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        try:
            a = Ichimoku.from_registry(mode)
            res = a.run_daily_direct()
            # Standalone main(): no runner shift — lag explicitly.
            eq = (1 + (res.B.shift(1) * (res.X - 1)).sum(axis=1)).cumprod()
            s = compute_stats(eq)
            rows.append({"mode": mode, "cagr": s["CAGR"], "sharpe": s["Sharpe"], "maxdd": s["MaxDD"]})
            print(f"  CAGR {s['CAGR']:.2%}  Sharpe {s['Sharpe']:.3f}  MaxDD {s['MaxDD']:.2%}", flush=True)
        except Exception as e:  # noqa
            print(f"  FAILED: {e}", flush=True)
            rows.append({"mode": mode, "cagr": np.nan, "sharpe": np.nan, "maxdd": np.nan})
    pd.DataFrame(rows).to_csv(os.path.join(DATA, "ichimoku_validation_20261012.csv"), index=False)
    print("\nwrote data/ichimoku_validation_20261012.csv")


if __name__ == "__main__":
    main()
