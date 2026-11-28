#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Heikin-Ashi marubozu-reversal trend system on SPY.

SOURCE:
  - Paper/site: je-suis-tm/quant-trading, "Heikin-Ashi backtest.py"
    (https://github.com/je-suis-tm/quant-trading), 2018. Community
    implementation of the well-known Heikin-Ashi candlestick technique
    ( Investopedia / quantiacs.com "Intro to Algorithmic Trading with
    Heikin-Ashi").
  - Replication status: LABELED RECONSTRUCTION — faithful port of the
    repo's signal rules to our framework (daily SPY, Convention-A close execution,
    BIL cash leg). The original backtests on 2015-2018 SPY with same-day
    execution; no published CAGR/Sharpe to validate against.
  - What we implemented: Heikin-Ashi candle construction
    (HA close = (O+H+L+C)/4; HA open = (prev HA open + prev HA close)/2;
    HA high/low = max/min of HA open, HA close, High, Low). LONG signal
    when four conditions hold (bearish HA marubozu with expanding body):
    HA open > HA close, HA open == HA high, |body| expanding vs prior
    bar, prior bar also bearish. EXIT (flatten) when bullish HA marubozu
    forms (HA open < HA close, HA open == HA low, prior bullish).
    Position sizing: up to `max_pos` concurrent unit positions
    (default 3, mirroring the original's stop-loss-limit accumulation);
    exit clears all. Signals computed at close, applied next trading day
    (one shift, no lookahead).
  - Validation: run `python3 strategy_heikinashi.py`; per-mode CSV at
    data/heikinashi_validation_20261012.csv.
  - Our deviations: Convention-A close execution (original: same-day close);
    BIL cash leg (original: unspecified cash); SPY only (original also
    SPY); vectorized where possible but the signal loop is inherently
    sequential (kept faithful).

ALGORITHM INTUITION:
  Heikin-Ashi candles average out noise: each candle's open is the
  midpoint of the prior HA open/close, so choppy indecision gets
  smoothed into clean trending runs. A "marubozu" (no wick on one side)
  means conviction — buyers/sellers controlled the whole bar. This
  system treats a bearish HA marubozu with an *expanding* body as a
  capitulation/reversal setup: sellers exhausted themselves, so it buys
  the dip. It exits when a bullish HA marubozu appears (buyers now in
  full control — the reversal already happened, take profit / stand
  aside). Counter-trend by design: it buys into fear, sells into greed.

WHEN IT WORKS:
  Sharp V-reversals: flash crashes and panic selloffs where a bearish
  marubozu marks the washout (e.g., March 2020, Dec 2018). The expanding
  body requirement filters out mild pullbacks. [inferred from logic]
  Mean-reverting chop: buys dips in sideways markets and exits on the
  bounce. [inferred]

WHEN IT DOESN'T:
  Sustained grinding bears (2008, 2022): bearish marubozus keep forming
  all the way down — the system keeps buying into a falling knife and
  the exit (bullish marubozu) arrives far too late. No stop-loss in the
  base rule; the max-position cap is the only brake. [inferred]
  Strong straight-up trends: rarely triggers (needs bearish setups),
  so it sits in cash while the market runs. [inferred]

PAPER-UNIQUE ITEMS:
  - Oct 2026 execution-timing fix: removed the internal w.shift(1) — the repo runner already applies the single execution shift B.shift(1), so the extra shift was delaying every daily signal by one day. B[t] is now the position decided at close t.
  - Four-condition long trigger (bearish HA marubozu + expanding body +
    prior bearish) vs the common two-condition HA trend rule (green/red
    candle). The expansion filter is the repo's own addition.
  - Asymmetric exit: only three conditions (bullish marubozu), no body
    expansion required — exits faster than it enters.
  - Position accumulation up to a cap (max_pos=3) rather than single
    all-in/all-out: repeated signals add units.
  - HA candle math uses raw High/Low (not HA-transformed) for the
    high/low — matches the repo exactly.

DRAWDOWN ANATOMY (observed, run `python3 strategy_heikinashi.py`):
  - See data/heikinashi_validation_20261012.csv for the measured
    worst episodes. Expected character: clustered dip-buying into
    waterfall declines (2008, 2020, 2022) with exits lagging the turn.
    [to be filled by the validation run]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (heikinashi rows).
  - Validation: data/heikinashi_validation_20261012.csv.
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
    "csv": ["heikinashi_validation_20261012.csv", "taa_prices.csv"],
}


HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")

from taa_common.ohlc import _ticker_ohlc_v2 as _ticker_ohlc

HA_MODE_REGISTRY = {
    "ha_maru3": {
        "tickers": {"equity": "SPY", "cash": "BIL"},
        "max_pos": 3,
        "description": "Heikin-Ashi bearish-marubozu dip-buy, cap 3 units",
    },
    "ha_maru1": {
        "tickers": {"equity": "SPY", "cash": "BIL"},
        "max_pos": 1,
        "description": "Heikin-Ashi, single unit (no accumulation)",
    },
}
MODE_REGISTRY = HA_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"HeikinAshi": ["ha_maru3", "ha_maru1"]}


def _heikin_ashi(ohlc: pd.DataFrame) -> pd.DataFrame:
    """Build HA candles. ohlc needs Open/High/Low/Close columns."""
    df = ohlc.copy()
    ha_close = (df["Open"] + df["High"] + df["Low"] + df["Close"]) / 4.0
    ha_open = pd.Series(index=df.index, dtype=float)
    ha_open.iloc[0] = df["Open"].iloc[0]
    # Sequential by construction (each HA open depends on prior HA values).
    for i in range(1, len(df)):
        ha_open.iloc[i] = (ha_open.iloc[i - 1] + ha_close.iloc[i - 1]) / 2.0
    ha_high = pd.concat([ha_open, ha_close, df["High"]], axis=1).max(axis=1)
    ha_low = pd.concat([ha_open, ha_close, df["Low"]], axis=1).min(axis=1)
    return pd.DataFrame(
        {"HA open": ha_open, "HA close": ha_close, "HA high": ha_high, "HA low": ha_low}, index=df.index
    )


class HeikinAshi(Algo):
    """Heikin-Ashi marubozu-reversal system on SPY."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "HeikinAshi":
        key = mode.lower()
        if key not in HA_MODE_REGISTRY:
            raise ValueError(f"Unknown HeikinAshi mode: {mode}")
        cfg = HA_MODE_REGISTRY[key].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return HeikinAshi(tickers=tickers, mode=key, max_pos=kwargs.pop("max_pos", cfg["max_pos"]), **kwargs)

    def __init__(self, tickers, mode="ha_maru3", max_pos=3, **kwargs):
        super().__init__(min_history_months=12, **kwargs)
        self.tickers = dict(tickers)
        self.mode = mode
        self.max_pos = int(max_pos)
        self.equity = self.tickers["equity"]
        self.cash = self.tickers["cash"]
        self.investable = []

    def _load_ohlc(self):
        df = pd.read_parquet(ensure_cache("turtle_etf_ohlc.parquet"))
        return _ticker_ohlc(df, self.equity)

    def _compute_weights(self, ohlc):
        ha = _heikin_ashi(ohlc)
        ho = ha["HA open"].to_numpy()
        hc = ha["HA close"].to_numpy()
        hh = ha["HA high"].to_numpy()
        hl = ha["HA low"].to_numpy()
        n = len(ha)
        # Unit-position signal decided at close t (causal: uses bars <= t).
        pos = np.zeros(n)
        cur = 0
        for i in range(1, n):
            body = abs(ho[i] - hc[i])
            pbody = abs(ho[i - 1] - hc[i - 1])
            long_trig = ho[i] > hc[i] and ho[i] == hh[i] and body > pbody and ho[i - 1] > hc[i - 1]
            exit_trig = ho[i] < hc[i] and ho[i] == hl[i] and ho[i - 1] < hc[i - 1]
            if long_trig and cur < self.max_pos:
                cur += 1
            elif exit_trig:
                cur = 0
            pos[i] = cur / self.max_pos
        w_sig = pd.Series(pos, index=ha.index)
        # Repo Convention A: B[t] = position decided at close t. The runner
        # (run_all_strategies) and Algo.compute_daily_returns() apply the
        # single execution shift B.shift(1), so no shift here — the old
        # internal shift(1) delayed every signal by an extra day (the
        # "AlgoResult does not shift" assumption was wrong). Fixed Oct 2026.
        w = w_sig
        cols = [self.equity, self.cash]
        B = pd.DataFrame(0.0, index=ha.index, columns=cols)
        B[self.equity] = w
        B[self.cash] = 1.0 - w
        ok = B[self.equity].notna()
        if not ok.any():
            return B.iloc[0:0], ohlc
        B = B.loc[ok.index[ok][0] :]
        self.investable = cols
        return B, ohlc

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0) -> AlgoResult:
        if prices_daily is not None and {"Open", "High", "Low", "Close"}.issubset(prices_daily.columns):
            ohlc = prices_daily[["Open", "High", "Low", "Close"]]
        else:
            ohlc = self._load_ohlc()
        B, _ = self._compute_weights(ohlc)
        if len(B) == 0:
            raise RuntimeError("HeikinAshi: no valid weights.")
        # Need close-to-close gross returns for equity; BIL from close px.
        import pandas as pd  # noqa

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
    print("HEIKIN-ASHI MARUBOZU SYSTEM (je-suis-tm/quant-trading reconstruction)")
    print("=" * 72)
    for mode in HA_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        try:
            a = HeikinAshi.from_registry(mode)
            res = a.run_daily_direct()
            # Standalone main(): no runner shift — lag explicitly.
            eq = (1 + (res.B.shift(1) * (res.X - 1)).sum(axis=1)).cumprod()
            s = compute_stats(eq)
            rows.append({"mode": mode, "cagr": s["CAGR"], "sharpe": s["Sharpe"], "maxdd": s["MaxDD"]})
            print(f"  CAGR {s['CAGR']:.2%}  Sharpe {s['Sharpe']:.3f}  MaxDD {s['MaxDD']:.2%}", flush=True)
        except Exception as e:  # noqa
            print(f"  FAILED: {e}", flush=True)
            rows.append({"mode": mode, "cagr": np.nan, "sharpe": np.nan, "maxdd": np.nan})
    pd.DataFrame(rows).to_csv(os.path.join(DATA, "heikinashi_validation_20261012.csv"), index=False)
    print("\nwrote data/heikinashi_validation_20261012.csv")


if __name__ == "__main__":
    main()
