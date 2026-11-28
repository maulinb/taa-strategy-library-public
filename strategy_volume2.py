#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Volume Indicators II (curated standalone trading rule)
=======================================================

Companion to strategy_volume.py: same file structure (CITATIONS,
ASSUMPTIONS, MODE_PARAMS, from_registry, run_daily_direct). The sole
retained mode is labelled 'indicator-rule (practitioner)', not
'verified paper': the indicator is published, while the SPY/BIL
long-cash rule is the standard practitioner reading stated below.

Retained mode — Ease of Movement (emv)
   - Richard W. Arms Jr. EMV = midpoint move / box ratio,
     box ratio = (Volume / divisor) / (High - Low).
   - Canonical correction (2026-10-09): the 1-period EMV is smoothed
     with a 14-period SIMPLE moving average, not an EMA.
   - Rule: long SPY when the 14-day SMA of EMV > 0; otherwise BIL.

Omitted modes (2026-10-09 evidence screen; local 2005-2026 run):
  elder_force      - omitted: 2.21% CAGR, -40.68% MaxDD gross and
                     -4.66% CAGR at 5bp; 139x annual turnover.
  nvi_smart_money  - omitted despite 8.92% CAGR gross / 8.85% at 5bp:
                     -57.86% MaxDD is not an acceptable drawdown for
                     that return, so it fails this stricter screen.
  nvi_pvi_confirm  - omitted: 1.65% CAGR and -10.14% MaxDD; the PVI
                     gate leaves it in BIL about 92-94% of the time.
  klinger          - omitted: 2.04% CAGR, -49.79% MaxDD gross and
                     -1.70% CAGR at 5bp; whipsaw-prone.
  vpt              - omitted: 4.52% CAGR, -37.41% MaxDD gross and
                     only 1.81% CAGR at 5bp; mediocre and cost-sensitive.

Universe for the retained mode: SPY (signal + holding) vs BIL (cash).
Signals are computed on Close_t and earn close-to-close returns from
t+1 (daily weights shifted by one day, strategy_rsi2.py style); there
is no same-day signal/return leakage.
SOURCE:
  - Paper/site: Richard W. Arms Jr., Ease of Movement (EMV)
      indicator (published); the SPY/BIL long-cash rule is the standard
      practitioner reading
    - Status: labeled 'indicator-rule (practitioner)' — NOT a verified
      paper replication
    - What we implemented: 14-day SMA of 1-period EMV; long SPY iff
      SMA > 0, else BIL; daily.
    - Our deviations: the trading rule is our practitioner spec, not
      Arms's.
    - Validation: retained after the 2026-10-09 evidence screen; other
      volume modes omitted (elder_force, nvi_smart_money,
      nvi_pvi_confirm, klinger, vpt — documented in-file with numbers).

ALGORITHM INTUITION:
  Ease of Movement = midpoint move / box ratio: prices that rise on light volume move "easily". Bets positive smoothed EMV marks a healthy uptrend worth riding.

WHEN IT WORKS:
  Sustained uptrends where price rises on light volume: smoothed EMV stays positive and the rule rides SPY through the trend.

WHEN IT DOESN'T:
  Choppy markets where EMV flickers around zero: the SPY/BIL switch whipsaws on volume noise. Heavy-volume selloffs where EMV goes negative only after the damage.

PAPER-UNIQUE ITEMS:
  - Canonical correction (2026-10-09): 1-period EMV smoothed
      with a 14-period SIMPLE moving average, not an EMA.
    - Rule: long SPY when 14d SMA of EMV > 0, else BIL.

DRAWDOWN ANATOMY:
  needs review — populate from a validation run.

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
import sys

import numpy as np
import pandas as pd
import yfinance as yf

logger = logging.getLogger(__name__)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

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
    "csv": [],
}

CITATIONS = {
    "Arms": (
        "Arms, R.W. Jr. Ease of Movement (EMV): midpoint move / "
        "box ratio ((Volume/divisor)/(High-Low)); 14-period SMA "
        "and zero-cross rule."
    ),
}

ASSUMPTIONS = [
    "A1: Volume from yfinance (may have gaps for old data), as in strategy_volume.py A1.",
    "A2: OHLCV fetched inside this file (_get_ohlcv_data), exactly as "
    "strategy_volume.py fetches volume. No shared loader is added.",
    "A3: The retained rule is 'indicator-rule (practitioner)': the "
    "indicator is published, while the SPY/BIL long-cash rule is our "
    "standard reading, not a published backtest. Do not cite it as a "
    "paper strategy.",
    "A4: Daily signals at Close_t, weights shifted 1 day (earn t+1 close-to-close).",
    "A5: Cash (BIL) earns its own close-to-close return in X, as in "
    "strategy_volume.py; transaction costs are not modelled.",
    "A6: CURATED 2026-10-09 (round 5): only the corrected EMV mode "
    "is retained. The five omitted modes and their evidence are "
    "listed in the file header. Pre-inception BIL weight earns 0%, "
    "consistent with the repo CASH = flat 1.0 convention; samples "
    "are not truncated to BIL inception (2007).",
]

MODE_PARAMS = {
    "emv": {"tickers": ["SPY", "BIL"]},
}


class Volume2Strategy(Algo):
    """Volume Indicators II, curated to the corrected Arms EMV mode.

    Companion to VolumeStrategy."""

    PRICE_TYPE = "absolute"

    def __init__(self, mode="emv", **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        self.tickers = list(MODE_PARAMS[mode]["tickers"])
        self.investable = list(self.tickers)
        self.all_assets = list(self.tickers)

    @classmethod
    def from_registry(cls, mode="emv", **kwargs):
        return cls(mode=mode, **kwargs)

    def _get_ohlcv_data(self, ticker):
        """Get OHLCV for ticker (strategy_volume.py::_get_volume_data
        pattern, widened from Volume to the full OHLCV frame)."""
        try:
            data = yf.download(ticker, start="2005-01-01", auto_adjust=True, progress=False, threads=False)
            if isinstance(data.columns, pd.MultiIndex):
                data.columns = data.columns.get_level_values(0)
            data = data[["Open", "High", "Low", "Close", "Volume"]]
            if data.dropna(how="all").empty:
                raise ValueError("empty download")
            return data
        except Exception as e:
            logger.warning(f"[volume2] OHLCV download failed for {ticker} ({e})")
            return None

    def _get_spy_ohlcv(self, prices_daily=None, ohlcv=None):
        if isinstance(ohlcv, dict) and "SPY" in ohlcv:
            return ohlcv["SPY"].copy().sort_index()
        data = self._get_ohlcv_data("SPY")
        if data is not None:
            return data
        # QF-07: no Close-only/volume=0 fallback (EMV is then never > 0,
        # so the strategy silently sat in BIL); let the runner record it.
        raise ValueError("No OHLCV available for SPY")

    # ── indicator signal (True = long SPY), indexed by Close date ────
    def _sig_emv(self, d, divisor=10000.0):
        mid = (d["High"] + d["Low"]) / 2.0
        mid_move = mid - mid.shift(1)
        box = (d["Volume"] / divisor) / (d["High"] - d["Low"]).replace(0, np.nan)
        emv = (mid_move / box).replace([np.inf, -np.inf], np.nan)
        # Canonical Arms smoothing is a 14-period simple moving average.
        return emv.fillna(0.0).rolling(14).mean() > 0

    def run_daily_direct(self, prices_daily=None, ohlcv=None, initial_wealth=1.0):
        d = self._get_spy_ohlcv(prices_daily=prices_daily, ohlcv=ohlcv)
        if self.mode == "emv":
            long = self._sig_emv(d)
        else:
            raise ValueError(f"Unknown mode {self.mode}")

        # Prices for SPY/BIL close-to-close relatives. BIL Close comes
        # from prices_daily when supplied, else its own download.
        if prices_daily is not None and "BIL" in prices_daily.columns and "SPY" in prices_daily.columns:
            px = prices_daily[["SPY", "BIL"]].copy()
        else:
            bil = self._get_ohlcv_data("BIL")
            if bil is None:
                raise ValueError("No Close data for BIL")
            px = pd.DataFrame({"SPY": d["Close"], "BIL": bil["Close"]})
        px = px.sort_index()
        px = px[~px.index.duplicated(keep="first")].ffill()
        # Pandas 3 (Nov 18, 2026): reindex() of a bool Series with missing
        # labels (180 US-holiday dates present in taa_prices but absent
        # from the yfinance OHLCV panel) upcasts to object dtype, and
        # fillna(False) no longer downcasts back to bool as it did under
        # pandas 2. `~` on the object-dtype Series then applies Python's
        # bitwise invert to the bool objects (~True == -2, ~False == -1),
        # so `B_d.loc[~long, "BIL"]` raises KeyError. Cast explicitly to
        # bool: value-identical to the pandas-2 behavior (missing dates
        # get False -> BIL, exactly as fillna(False) produced there).
        long = long.reindex(px.index).fillna(False).astype(bool)

        B_d = pd.DataFrame(0.0, index=px.index, columns=["SPY", "BIL"])
        B_d.loc[long, "SPY"] = 1.0
        B_d.loc[~long, "BIL"] = 1.0
        # Signal on Close_t earns from t+1 (strategy_rsi2.py style).
        # Convention A: B_d[t] = weights decided at close t; the runner's
        # B.shift(1) applies the execution lag. (Previously shifted here AND
        # by the runner = 2-day lag in library numbers; fixed Oct 12, 2026.)
        B_d = B_d.fillna(0.0)
        held = B_d.abs().sum(axis=1) > 1e-12
        if held.any():
            first = held.idxmax()
            px, B_d = px.loc[first:], B_d.loc[first:]

        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        # Thin wrapper, strategy_haa3.py style: run_all_strategies.py
        # calls algo.run(sub); OHLCV is fetched inside this file.
        return self.run_daily_direct(S)


MODE_REGISTRY = {k: Volume2Strategy for k in MODE_PARAMS}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"Volume2Strategy": ["emv"]}


def main():
    from utils_plotting import compute_stats

    for mode in MODE_PARAMS:
        print(f"\nRunning {mode}...")
        px = yf.download(["SPY", "BIL"], start="2010-01-01", auto_adjust=True, progress=False)["Close"]
        if isinstance(px.columns, pd.MultiIndex):
            px.columns = px.columns.get_level_values(-1)
        algo = Volume2Strategy.from_registry(mode)
        try:
            res = algo.run_daily_direct(px.ffill())
        except Exception as e:
            print(f"{mode}: FAILED ({e})")
            continue
        port = (res.B.shift(1) * (res.X - 1)).sum(axis=1)  # t+1, Convention A
        equity = (1 + port).cumprod()
        first = (res.B.abs().sum(axis=1) > 1e-12).idxmax()
        equity = equity.loc[first:]
        stats = compute_stats(equity)
        print(f"{mode:20s} {stats['CAGR']:6.2%} / {stats['Sharpe']:.2f} / {stats['MaxDD']:7.2%}")


if __name__ == "__main__":
    main()
