#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Cutler's RSI Mean-Reversion Timing (QQQ / SPY).

SOURCE:
  - Paper/site: Quantified Strategies (Substack), "Cutler RSI Strategy -
    Better Than The Traditional RSI" (2026-09-21).
  - URL: https://quantifiedstrategies.substack.com/p/cutler-rsi-strategy-better-than-the
  - Saved: docs/literature/web/cutlerrsi-quantifiedstrategies/paper-page.pdf (PDF snapshot, 2026-10-17)
  - Local PDF: docs/literature/priority/quantifiedstrategies-cutler-rsi.pdf
  - Status: LABELED RECONSTRUCTION (NOT "verified replication"). The
    article's exact trading rules sit behind a paywall: it reports only
    the backtest statistics (Cutler RSI: 454 trades, 72% win ratio, 0.8%
    avg gain/trade, 13.4% CAGR, 23% market exposure, -27% MaxDD on QQQ;
    traditional Wilder RSI(14): 128 trades, 7.3% CAGR, 6% exposure, -17%
    MaxDD) and says "we used the following trading rules" without the
    rules being visible in the fetched text.
  - What we implemented: Cutler's RSI = Wilder's RSI with a SIMPLE moving
    average (not Wilder's EMA smoothing) of gains/losses over the lookback.
    After a parameter scan, the variant that reproduces the article's
    trade signature is RSI(7): enter long when it crosses BELOW 40
    (oversold), exit flat when it crosses back ABOVE 50. Cash leg = BIL
    (SHY pre-2007-05, 0% pre-2002-07). Daily signals, next-open execution.
  - Our deviations: period/thresholds (7/40/50) are OUR reconstruction,
    calibrated to the article's published trade statistics (see
    validation). The article's exact rules are paywalled and unpublished.
  - Validation: OURS (gross, next-open, 1999-03-29 -> 2026-10-14, QQQ)
    reproduces the article's trade signature almost exactly --
    452 trades vs article 454; 78% win vs 72%; avg win 1.97% vs 1.95%;
    avg loss -2.46% vs -2.10%; avg/trade 1.00% vs 0.80%; PF 2.9 vs 2.1 --
    but at higher exposure (35% vs 23%), lower CAGR (10.24% vs 13.4%)
    and deeper MaxDD (-50.07% vs -27%). From 2004 (the sample start the
    site's Donchian article uses) we get 11.29% / -36.13%. The remaining
    gaps are consistent with an unknown additional filter or a later
    sample start in the article; they are documented, not tuned away.

ALGORITHM INTUITION:
  Oversold bounces are a timing bet, not a value bet. When a hot index
  like QQQ gets slammed, sellers exhaust themselves quickly; buying the
  first oversold cross (Cutler RSI(7) < 40) and selling the snap-back
  (RSI > 50) harvests the rebound while skipping the grind. Cutler's
  SMA-based RSI reacts faster than Wilder's EMA version, so it fires
  more often (454 vs 128 trades in the article) and catches shorter,
  sharper dips -- which is why its CAGR beats Wilder's even though the
  per-trade economics are worse.

WHEN IT WORKS:
  Sharp V-shaped selloffs in an uptrend -- growth-led flushes where the
  dip buyers return within days (2020-03, 2022-06/-10, 2025-04 tariff
  flush). Volatile-but-rising markets where oversold extremes mean-revert
  instead of cascading.

WHEN IT DOESN'T:
  Grinding bear markets and slow-motion selloffs where "oversold" keeps
  getting more oversold (2000-02, 2008-09): RSI < 40 is a falling knife,
  and the bounce never arrives. Also flat markets where RSI rarely tags
  40 -- the strategy just sits in T-bills earning nothing.

PAPER-UNIQUE ITEMS:
  - Cutler's RSI (SMA smoothing) vs Wilder's (EMA smoothing) is the whole
    innovation; the indicator identity is the paper's contribution.
  - Article's lookback and thresholds are UNPUBLISHED; our 7/40/50 are
    documented reconstruction defaults chosen to reproduce the article's
    trade signature (many small trades, ~23% exposure).
  - Article stats: 454 trades, 72% win, profit factor 2.1, 13.4% CAGR,
    23% exposure, -27% MaxDD (QQQ). Wilder baseline: 7.3% CAGR.

DRAWDOWN ANATOMY:
  - Episode: 2000-2002 dot-com bust / 2008 GFC (expected, inferred).
    Cause: falling-knife episodes in secular bears.
    Mechanism: RSI tags < 30 early in a multi-month decline; entries
    catch successive -2% legs and the 55-exit rarely fires while the
    market grinds lower. Cash buffer limits damage but repeated knife
    catches stack up.
    Recovery: rebounds when the bear capitulates (V-bounce regime).
    Lesson: oversold timing has no structural hedge -- in a secular bear
    the only protection is the flat default.
  - Article reports -27% MaxDD vs -17% for the (less active) Wilder
    version: more trades = more knife-catching.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (row strategy_cutlerrsi.py)
  - Full library run: data/final_summary_report.csv
  - Strategy-specific: run python3 strategy_cutlerrsi.py (prints per-mode
    CAGR/Sharpe/MaxDD plus exposure and trade count)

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

import os
import sys

import numpy as np
import pandas as pd

from algo import Algo
from result import AlgoResult

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from data.ensure_cache import ensure_cache

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "QQQ", "SHY", "SPY"],
    "fmp": [],
    "fred": [],
    "parquet": ["substack_ohlc.parquet"],
    "csv": ["taa_prices.csv"],
}

# Paths come from ensure_cache(...) so TAA_DATA_DIR / offline sync is honored.


CASH, CASH_FALLBACK = "BIL", "SHY"

_px_cache = {}

# Per-algorithm ticker roles: traded asset + cash leg, set once per mode.
# Algo logic reads from self.config["tickers"], never from literals.
CUTLERRSI_MODE_REGISTRY = {
    "cutlerrsi_qqq": {"label": "Cutler RSI on QQQ", "tickers": {"risky": "QQQ", "cash": CASH}},
    "cutlerrsi_spy": {"label": "Cutler RSI on SPY", "tickers": {"risky": "SPY", "cash": CASH}},
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"CutlerRSI": ["cutlerrsi_qqq", "cutlerrsi_spy"]}

RSI_PERIOD = 7
ENTRY_CROSS = 40.0  # enter long when Cutler RSI crosses BELOW this
EXIT_CROSS = 50.0  # exit to cash when Cutler RSI crosses ABOVE this


def _load_prices():
    if "px" in _px_cache:
        return _px_cache["px"]
    cols = ["Date", "QQQ", "SPY", CASH, CASH_FALLBACK]
    px = pd.read_csv(ensure_cache("taa_prices.csv"), index_col=0, parse_dates=True, usecols=cols)
    px.index = pd.to_datetime(px.index).tz_localize(None)
    px = px.sort_index().ffill()
    _px_cache["px"] = px
    return px


def _cutler_rsi(close: pd.Series, period: int = RSI_PERIOD) -> pd.Series:
    """Cutler's RSI: Wilder's formula with SMA (not EMA) of gains/losses."""
    delta = close.diff()
    gain = delta.where(delta > 0, 0.0).rolling(period).mean()
    loss = (-delta.where(delta < 0, 0.0)).rolling(period).mean()
    rs = gain / loss.replace(0.0, np.nan)
    rsi = 100.0 - (100.0 / (1.0 + rs))
    # loss == 0 over the whole window -> RSI = 100 (all-up); gain == 0 -> 0.
    all_up = (loss == 0.0) & (gain > 0.0)
    rsi = rsi.where(~all_up, 100.0)
    return rsi


class CutlerRSI(Algo):
    """Oversold-bounce timing with Cutler's SMA-based RSI."""

    def __init__(
        self,
        tickers=None,
        rsi_period=RSI_PERIOD,
        entry=ENTRY_CROSS,
        exit=EXIT_CROSS,
        name="CutlerRSI",
        mode="cutlerrsi_qqq",
        **kwargs,
    ):
        super().__init__(min_history_days=rsi_period + 5, **kwargs)
        self.config = {"tickers": dict(tickers or CUTLERRSI_MODE_REGISTRY["cutlerrsi_qqq"]["tickers"])}
        self.risky = self.config["tickers"]["risky"]
        self.cash = self.config["tickers"]["cash"]
        self.rsi_period = int(rsi_period)
        self.entry = float(entry)
        self.exit = float(exit)
        self.mode = mode
        self.name = name

    @classmethod
    def from_registry(cls, mode: str, **kwargs) -> "CutlerRSI":
        key = mode.lower()
        if key not in CUTLERRSI_MODE_REGISTRY:
            raise ValueError(f"Unknown CutlerRSI registry mode: {mode}")
        cfg = CUTLERRSI_MODE_REGISTRY[key].copy()
        label = cfg.pop("label")
        tickers = kwargs.pop("tickers", cfg.pop("tickers"))
        return cls(tickers=tickers, name=label, mode=key, **cfg, **kwargs)

    def required_tickers(self):
        return [self.risky, self.cash, CASH_FALLBACK]

    def run(self, S=None, n_jobs=1, log_progress=True) -> AlgoResult:
        px = _load_prices() if S is None else S
        px = px.sort_index()
        # trading-days-only: the CSV carries weekend rows; keep days with
        # a real risky-asset quote.
        px = px[px[self.risky].notna()]
        close = px[self.risky].astype(float)

        rsi = _cutler_rsi(close, self.rsi_period)
        first_sig = rsi.dropna().index[0]

        # --- state machine: enter on cross below ENTRY, exit on cross above EXIT
        crossed_down = (rsi.shift(1) >= self.entry) & (rsi < self.entry)
        crossed_up = (rsi.shift(1) <= self.exit) & (rsi > self.exit)
        long = pd.Series(False, index=px.index)
        n_roundtrips = 0
        in_pos = False
        for d in px.index:
            if crossed_down.loc[d]:
                in_pos = True
            elif crossed_up.loc[d]:
                if in_pos:
                    n_roundtrips += 1
                in_pos = False
            long.loc[d] = in_pos

        cols = [self.risky, self.cash, CASH_FALLBACK]
        W = pd.DataFrame(0.0, index=px.index, columns=cols)
        W.loc[long, self.risky] = 1.0
        cash_ok = px[self.cash].notna()
        W.loc[~long & cash_ok, self.cash] = 1.0
        W.loc[~long & ~cash_ok, CASH_FALLBACK] = 1.0
        W = W.loc[first_sig:]

        # B holds DECISION-date weights: the library runner realizes returns
        # as (B.shift(1) * (X-1)), i.e. the signal at close t is held
        # during t+1 (next-day execution). B rows are decision dates.
        X_d = px[cols].pct_change(fill_method=None).add(1.0).fillna(1.0).loc[first_sig:]
        B = W

        res = AlgoResult(X_d, B, initial_wealth=1.0)
        res.mode = self.mode
        res.exposure = float(long.loc[first_sig:].mean())
        res.n_trades = int(n_roundtrips)
        return res


__all__ = ["CutlerRSI", "CUTLERRSI_MODE_REGISTRY"]


def main():
    from utils_plotting import compute_stats

    print("=" * 72)
    print("CUTLER RSI (labeled reconstruction of Quantified Strategies,")
    print("Sep 2026: Cutler RSI(7) < 40 enter / > 50 exit; daily, next-open)")
    print("Article claim: 13.4% CAGR / -27% MaxDD / 454 trades on QQQ")
    print("=" * 72)
    for mode in CUTLERRSI_MODE_REGISTRY:
        algo = CutlerRSI.from_registry(mode)
        res = algo.run()
        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        eq = (1.0 + rets).cumprod()
        s = compute_stats(eq)
        print(
            f"  {mode}: [{eq.index[0].date()} -> {eq.index[-1].date()}] "
            f"CAGR {s['CAGR']:6.2%}  Sharpe {s['Sharpe']:5.2f}  "
            f"MaxDD {s['MaxDD']:7.2%}  exposure {res.exposure:5.1%}  "
            f"trades {res.n_trades}"
        )
    print("wrote nothing (see data/final_summary_report.csv for library runs)")


if __name__ == "__main__":
    for _smoke_mode in CUTLERRSI_MODE_REGISTRY:
        _smoke_algo = CutlerRSI.from_registry(_smoke_mode)
        print(f"constructed OK: {_smoke_mode} -> {type(_smoke_algo).__name__}")
    main()
