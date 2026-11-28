#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WDPPO Rotation Signal (Weekly-and-Daily PPO).

SOURCE:
  - Strategy spec: https://github.com/vipvipvip/swingtraderandoptimizer
    (FINDINGS.md). Note: FINDINGS.md was not directly reachable at build
    time (HTTP 404 on the raw path); the rule below follows the formula
    given in the build task, which quotes FINDINGS.md verbatim.
  - Replication status: FAITHFUL PORT of the stated rule.
  - What we implemented: WeeklyAndDailyPPO =
      (EMA60wk - EMA130wk) / EMA130wk * 100
      + (EMA12d - EMA26d) / EMA130wk * 100
    computed at each month-end from daily closes (weekly closes = last
    trading-day close of each calendar week; weekly EMAs ffill'd to the
    signal date from the most recent completed week — strictly no
    lookahead). Long when PPO > 0, flat (BIL cash) otherwise.
  - Modes: wdppo_spy (100% SPY when its PPO > 0, else 100% BIL);
    wdppo_rotation (rank a 6-ETF universe [SPY, QQQ, IWM, DIA, EFA, EEM]
    by PPO; hold up to the top 3 with PPO > 0, equal-weighted;
    unfilled slots sit in BIL — our documented interpretation of
    "hold top 3 when PPO > 0").
  - Our deviations: (a) monthly month-end signals / next-open
    execution (the source repo is an intraday/minutely swing system;
    this is the library's monthly convention); (b) weekly EMA warmup:
    signals require >= 130 weekly closes so EMA130wk is out of its
    seed phase (documented choice); (c) no transaction costs (library
    convention).

ALGORITHM INTUITION:
  The PPO fuses two trend clocks into one number: a slow weekly
  MACD-style term (EMA60wk - EMA130wk, ~1-2.5 year trend) and a fast
  daily term (EMA12d - EMA26d, ~1-month momentum), both normalized by
  the slow weekly EMA so the units are percent. PPO > 0 means the
  long trend AND the recent wiggle point up — a dual-confirmation
  filter. The rotation mode applies the same gauge cross-sectionally:
  hold only the ETFs whose dual trend is positive, ranked by
  conviction.

WHEN IT WORKS:
  Sustained multi-month trends where weekly and daily clocks agree
  (2012-2019 US large-cap drift, 2023-2024): stays long and compounds.
  Works in protracted bears (2008, 2022): the weekly term turns
  negative within a few months and parks in cash through the worst.

WHEN IT DOESN'T:
  Whipsaw regimes where the fast daily term flips sign against a
  flat weekly term (2010-2011, 2015-2016): the sum hovers near zero
  and the binary long/flat rule churns. Fast V-crashes (2020): the
  weekly EMAs are far too slow — PPO stays positive through the
  March-2020 fall and flips negative only after the rebound has
  started, selling low. The rotation mode additionally suffers when
  all six ETFs' PPOs disagree (sector dispersion without trend).

PAPER-UNIQUE ITEMS:
  - Dual-clock PPO: weekly EMA60/130 trend plus daily EMA12/26
    momentum in a single oscillator, normalized by the slow weekly
    EMA (percent units).
  - Binary 0/1 gate on PPO > 0 — no scaling, no partial exposure.
  - Rotation variant ranks by the raw PPO value (conviction-weighted
    selection, equal-weighted holding).

DRAWDOWN ANATOMY:
  - Episode: 2020 COVID crash (OBSERVED, wdppo_spy): MaxDD -33.72%
    troughing 2020-03-23; full-year 2020 +17.5%. SPY PPO was +6.04 at
    Feb-29 and still +1.46 at Mar-31 — the weekly EMAs never flipped,
    so the strategy rode SPY down and reaped the rebound fully long.
    The predicted slow-signal failure, exactly as theorized.
    [observed 2026-10-14]
  - Episode: 2008 GFC (OBSERVED): wdppo_spy -17.4% calendar-2008
    (PPO -5.05 by Dec-08 — exited mid-crisis, partial protection);
    wdppo_rotation -38.3% calendar-2008 with MaxDD -54.47% troughing
    2008-10-27 — ranking by PPO kept it in high-beta EEM/IWM deep
    into the crash; the weekly trend was far too slow for 2008's
    waterfall. [observed 2026-10-14]
  - Episode: 2022 bear market (expected): both clocks negative for
    most of 2022 — should sit in cash; risk is premature re-entry on
    bear-market rallies when the daily term flips briefly positive.
    [inferred — update with observed]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "wdppo")
  - Full library run: data/final_summary_report.csv
  - Strategy-specific: data/wdppo_validation.csv (written by __main__)
  - Plots: plots/ (dashboard PNGs)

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

import numpy as np
import pandas as pd

from algo import Algo
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "DIA", "EEM", "EFA", "IWM", "QQQ", "SPY"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["taa_prices.csv", "wdppo_validation.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
TAA_PRICES = os.path.join(DATA, "taa_prices.csv")

# PPO parameters (per FINDINGS.md formula).
EMA_WK_FAST = 60
EMA_WK_SLOW = 130
EMA_D_FAST = 12
EMA_D_SLOW = 26
WK_WARMUP = 130  # weekly closes required before EMA130wk is trusted

ROTATION_UNIVERSE = ["SPY", "QQQ", "IWM", "DIA", "EFA", "EEM"]
ROTATION_TOP_N = 3

# ============================================================
# WDPPO MODE REGISTRY
# ============================================================
WDPPO_MODE_REGISTRY = {
    "wdppo_spy": {
        "tickers": {"equity": "SPY", "cash": "BIL"},
        "label": "WDPPO on SPY: 100% SPY when PPO > 0 else 100% BIL",
        "universe": ["SPY"],
        "top_n": 1,
        "citation": (
            "WeeklyAndDailyPPO = (EMA60wk-EMA130wk)/EMA130wk*100 + "
            "(EMA12d-EMA26d)/EMA130wk*100; long SPY when PPO > 0, "
            "flat (BIL) otherwise. vipvipvip/"
            "swingtraderandoptimizer FINDINGS.md rule."
        ),
    },
    "wdppo_rotation": {
        "tickers": {"equity": "SPY", "cash": "BIL", "universe": ROTATION_UNIVERSE},
        "label": "WDPPO rotation: top-3 PPO>0 ETFs of SPY/QQQ/IWM/DIA/EFA/EEM",
        "universe": ROTATION_UNIVERSE,
        "top_n": ROTATION_TOP_N,
        "citation": (
            "Same PPO gauge computed per ETF over "
            "SPY/QQQ/IWM/DIA/EFA/EEM; hold up to the top 3 with "
            "PPO > 0, equal-weighted, remainder in BIL. "
            "Interpretation of 'hold top 3 when PPO > 0' — "
            "documented assumption."
        ),
    },
}

MODE_REGISTRY = WDPPO_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"WDPPO": ["wdppo_spy", "wdppo_rotation"]}


class WDPPO(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "WDPPO":
        key = mode.lower()
        if key not in WDPPO_MODE_REGISTRY:
            raise ValueError(f"Unknown WDPPO mode: {key}")
        cfg = WDPPO_MODE_REGISTRY[key].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return WDPPO(
            tickers=tickers,
            mode=key,
            universe=kwargs.pop("universe", cfg["universe"]),
            top_n=kwargs.pop("top_n", cfg["top_n"]),
            **kwargs,
        )

    def __init__(self, tickers, mode="wdppo_spy", universe=("SPY",), top_n=1, **kwargs):
        super().__init__(min_history_months=12, **kwargs)
        self.tickers = dict(tickers)
        self.mode = mode
        self.universe = list(universe)
        self.top_n = top_n
        self.cash = self.tickers["cash"]
        self.investable = []

    def _load_prices(self):
        px = pd.read_csv(TAA_PRICES, index_col=0, parse_dates=True).astype(float)
        px = px.sort_index()
        # Trading-days-only: drop weekend rows the panel carries.
        px = px[px.index.weekday < 5]
        needed = list(dict.fromkeys(self.universe + [self.cash]))
        missing = [t for t in needed if t not in px.columns]
        if missing:
            raise ValueError(f"taa_prices.csv missing: {missing}")
        return px[needed]

    @staticmethod
    def _ppo(daily: pd.Series) -> pd.Series:
        """WeeklyAndDailyPPO on a daily close series (dropna'd).

        Weekly closes = last trading-day close of each calendar week;
        weekly EMAs are ffill'd to daily dates from the most recent
        COMPLETED week (no lookahead). NaN until EMA130wk has
        WK_WARMUP weekly closes.
        """
        d = daily.dropna()
        wk = d.resample("W").last()
        ew60 = wk.ewm(span=EMA_WK_FAST, adjust=True).mean()
        ew130 = wk.ewm(span=EMA_WK_SLOW, adjust=True).mean()
        # Warmup: EMA130wk trusted only after WK_WARMUP weekly closes.
        valid_wk = wk.notna().cumsum() >= WK_WARMUP
        ew130 = ew130.where(valid_wk)
        ew60 = ew60.where(valid_wk)
        ed12 = d.ewm(span=EMA_D_FAST, adjust=True).mean()
        ed26 = d.ewm(span=EMA_D_SLOW, adjust=True).mean()
        # Align weekly EMAs to daily dates (completed-week values only).
        ew60_d = ew60.reindex(d.index, method="ffill")
        ew130_d = ew130.reindex(d.index, method="ffill")
        ppo = ((ew60_d - ew130_d) / ew130_d + (ed12 - ed26) / ew130_d) * 100.0
        return ppo.reindex(daily.index)

    def _compute_monthly_weights(self, px_daily):
        ppo = {t: self._ppo(px_daily[t]) for t in self.universe}

        months = (
            px_daily[px_daily.notna().any(axis=1)]
            .index.to_series()
            .groupby(px_daily[px_daily.notna().any(axis=1)].index.to_period("M"))
            .tail(1)
            .index
        )
        cols = self.universe + [self.cash]
        B = pd.DataFrame(0.0, index=months, columns=cols)
        self.investable = cols

        for rdate in months:
            # Last daily observation on or before month-end (no lookahead).
            d = px_daily.index[px_daily.index <= rdate].max()
            if pd.isna(d):
                continue
            vals = {}
            for t in self.universe:
                try:
                    v = ppo[t].loc[d]
                except KeyError:
                    v = np.nan
                if np.isfinite(v):
                    vals[t] = v
            if not vals:
                continue
            qualifying = sorted((t for t, v in vals.items() if v > 0.0), key=lambda t: vals[t], reverse=True)[
                : self.top_n
            ]
            if not qualifying:
                B.loc[rdate, self.cash] = 1.0
            else:
                w = 1.0 / len(qualifying)
                for t in qualifying:
                    B.loc[rdate, t] = w
                # Unfilled slots sit in cash (rotation mode with < top_n
                # qualifiers); single-ticker mode is 100% or 0%.
                if len(qualifying) < self.top_n and self.top_n > 1:
                    B.loc[rdate, self.cash] = 1.0 - w * len(qualifying)

        # Trim pre-history: no weights before first valid signal.
        active = B.sum(axis=1) > 1e-12
        if not active.any():
            return B
        first_r = B.index[active][0]
        B = B.loc[first_r:].reindex(months).ffill().fillna(0.0)

        sums = B.sum(axis=1)
        bad = active.reindex(months).fillna(False) & ~np.isclose(sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"WDPPO weights do not sum to 1.0. First bad: {B.index[bad][0]}")
        return B

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0) -> AlgoResult:
        px = prices_daily if prices_daily is not None else self._load_prices()
        B_m = self._compute_monthly_weights(px)
        start = B_m[B_m.sum(axis=1) > 1e-12].index.min()
        px = px.loc[start:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        keep = [c for c in self.investable if c in px.columns]
        X_d, B_m = X_d[keep], B_m[keep]
        # Convention A: B_d[t] = weights decided at close t (no lookahead);
        # the runner's B.shift(1) applies the one-day execution lag.
        B_d = B_m.reindex(px.index).ffill().fillna(0.0)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_daily_direct(S)


def main():
    import warnings

    warnings.filterwarnings("ignore")
    from utils_plotting import compute_stats

    rows = []
    for mode in WDPPO_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        try:
            algo = WDPPO.from_registry(mode)
            res = algo.run(None)
            s = compute_stats((1 + (res.B.shift(1) * (res.X - 1)).sum(axis=1)).cumprod())
            print(
                f"  CAGR {s['CAGR']:.2%}  Sharpe {s['Sharpe']:.2f}  "
                f"MaxDD {s['MaxDD']:.2%}  "
                f"({s['Start']} -> {s['End']})"
            )
            rows.append(
                {
                    "mode": mode,
                    "CAGR": s["CAGR"],
                    "Sharpe": s["Sharpe"],
                    "MaxDD": s["MaxDD"],
                    "start": str(s["Start"]),
                    "end": str(s["End"]),
                }
            )
        except Exception as e:
            print(f"  FAIL: {type(e).__name__}: {e}")
            rows.append({"mode": mode, "CAGR": None, "error": str(e)})
    out_path = os.path.join(DATA, "wdppo_validation.csv")
    pd.DataFrame(rows).to_csv(out_path, index=False)
    print(f"\nWrote {out_path}")


if __name__ == "__main__":
    main()
