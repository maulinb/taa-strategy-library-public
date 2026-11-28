#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Man AHL Multi-Speed Trend — double-EWMA crossover ("MAC") trend models at
multiple speeds, vol-scaled, equal risk across asset classes
(LABELED RECONSTRUCTION).

SOURCE:
  - Paper/site: Man AHL, "The Need for Speed in Trend-Following Strategies"
    (2023), Adi Mackic et al. Research piece comparing trend-following
    portfolios built from double-EWMA crossover (MAC) models at different
    speeds on ~50 liquid futures + FX markets, 1995-2022.
  - URL: https://www.man.com/maninstitutional (Man Institute research
    library; press summary at
    https://www.institutionalinvestor.com/article/2bstry1fcnggt1ck76pz4c/portfolio/how-to-make-one-of-the-best-performing-hedge-fund-strategies-even-better)
  - Status: LABELED RECONSTRUCTION — the paper publishes the speed
    comparison and its conclusions, NOT the exact MAC construction, the
    market list, the vol target, or the risk-budgeting mechanics.
  - What we implemented: double-EWMA crossover signal per market,
    sign(fast EWMA - slow EWMA), at three speeds parameterized by slow-EWMA
    span = trend-length sensitivity: fast (5d/20d ~ 4 weeks), medium
    (15d/60d ~ 12 weeks), slow (30d/120d ~ 24 weeks). Universe of 16
    liquid ETF proxies grouped in 4 asset classes (equity, bond, commodity,
    FX). Vol-scaled sizing: 60-day rolling annualized vol; 10% portfolio
    target vol split equally across the 4 classes; within a class each
    active market gets an equal vol budget. Monthly signals on the last
    trading day; applied next trading day (no lookahead).
  - Our deviations: (1) 50 futures+FX -> 16 ETF proxies (futures data not
    available); (2) speed parameterization assumed: slow span = published
    trend-length sensitivity (4w=20d, 12w=60d, 24w=120d), fast span =
    slow/4 — the paper does not publish the MAC construction; (3) 10%
    annual target vol assumed (undisclosed); (4) equal risk across 4 asset
    classes is our implementation of the paper's risk-parity-style
    allocation; (5) monthly rebalancing (paper's rebalance frequency
    undisclosed; faster models likely trade more often); (6) long/short via
    ETF proxies (no actual shorting of futures; negative weights proxy
    short futures exposure).
  - Validation: the paper's valuable result is the crisis-drawdown
    comparison across speeds (fastest = 4 weeks offered the best drawdown
    protection 1995-2022; a 60/40 + 10% trend allocation cut 2008/2020
    drawdowns ~30%). Our reconstruction reproduces that comparison on ETF
    proxies (1993-04-30 -> 2026-10-13):
      fast:  1.17% CAGR / 0.27 Sharpe / -21.10% MaxDD
      slow:  3.46% CAGR / 0.80 Sharpe / -10.05% MaxDD
      blend: 2.57% CAGR / 0.69 Sharpe /  -8.89% MaxDD
    Crisis windows (observed): GFC 2008 — fast +11.27%, slow +7.57%,
    blend +8.58%; COVID Feb-Mar 2020 — fast +9.50%, slow -0.73%,
    blend +4.12%; 2022 bear — fast +1.48%, slow +9.20%, blend +6.05%.
    The paper's qualitative story reproduces: the fast model gave the best
    crisis protection in the two sharp crash episodes (2008, COVID), while
    the slow model won the sustained-trend year (2022) and the blend
    diversified across all three. No published per-speed return numbers
    exist to match point-for-point; validation is qualitative (fast vs
    slow crisis behavior), not numeric. See data/ahlspeed_validation.csv.

ALGORITHM INTUITION:
  Bets that trend-following speed is itself a diversifier. A slow model
  (24-week sensitivity) rides long macro trends but is late to reversals;
  a fast model (4-week) cuts and flips quickly, catching crisis reversals
  early but chopping in trendless markets. Running both at multiple speeds
  with vol-scaled, risk-balanced sizing gives crisis alpha from the fast
  sleeve and trend capture from the slow sleeve, with no single speed
  dominating portfolio risk.

WHEN IT WORKS:
  Sharp crisis reversals (2008, Mar 2020): the fast model flips to short
  within weeks while the slow model is still long, producing the crisis
  alpha the paper documents — observed: fast +11.27% in 2008 and +9.50%
  in Feb-Mar 2020 vs slow +7.57% / -0.73%. Sustained directional regimes
  (2022 rates shock): slow models accumulate large profitable shorts/longs
  — observed: slow +9.20% in 2022 vs fast +1.48%.

WHEN IT DOESN'T:
  Range-bound chop (2010-2014, 2023-2024): fast models whipsaw, bleeding
  carry and turnover while slow models sit flat or drift — observed: fast
  -21.10% drawdown Oct 2009 -> Aug 2014, ~6 years to recover; fast -12.78%
  May 2022 -> Jan 2025, not yet recovered. Violent V-shaped reversals:
  even the fast model exits near the low and re-enters late. Correlated
  cross-asset shocks can concentrate risk despite equal class budgets.

PAPER-UNIQUE ITEMS:
  - The comparison itself is the contribution: identical MAC models at
    multiple speeds on the same universe, so speed is the ONLY variable —
    our modes make this reproducible (fast / slow / blend).
  - Double-EWMA crossover ("MAC") signal form, not breakout or
    time-series momentum.
  - Blending speeds for diversification rather than picking one speed.
  - Replication status: labeled reconstruction. Assumed parameters:
    speed spans (5/20, 15/60, 30/120 days), 16-ETF proxy universe, 10%
    target vol, equal risk across 4 asset classes, monthly rebalance.

DRAWDOWN ANATOMY:
  - Episode: fast model — post-GFC chop, peak 2009-10-14 ->
    trough 2014-08-04 (-21.10%), recovered 2020-08-04 (~6y)
    Cause: grinding range-bound markets 2010-2014 (European debt crisis
    headlines, risk-on/risk-off whipsaw).
    Mechanism: the 5d/20d MAC flipped long/short on every multi-week
    wiggle across 16 markets; each flip paid the spread of being wrong on
    the reversal while the slow model mostly sat out. Fast speed = fastest
    to bleed in trendless markets.
    Recovery: ~6 years underwater — the strategy's worst episode.
    Lesson: this is the paper's own caveat made concrete: fast models buy
    crisis protection with chronic chop losses. Size the fast sleeve as
    insurance, not as a return engine.
    [observed]
  - Episode: slow model — 2022 trend exit lag, peak 2022-09-27 ->
    trough 2024-01-17 (-10.05%), recovered 2026-01-06 (~3.3y)
    Cause: slow MAC late to exit crowded 2022 shorts-turned-reversals and
    late to re-enter 2023-2024 trends.
    Mechanism: 30d/120d spans need months of contrary data to flip; the
    model rode positions past their expiry and re-entered only after
    trends were well established.
    Recovery: ~3.3 years.
    Lesson: slow models harvest sustained trends but pay with long, deep
    lag drawdowns when regimes turn — the mirror image of the fast
    model's chop bleed.
    [observed]
  - Episode: blend — 2022-2024 regime turn, peak 2022-09-27 ->
    trough 2023-11-29 (-8.89%), recovered 2026-02-25 (~3.4y)
    Cause: both speeds struggled simultaneously — fast chopped on
    reversals, slow lagged exits (also 2011 debt-ceiling chop: -7.11%,
    Sep 2011 -> Jul 2012, recovered Oct 2014).
    Mechanism: speed diversification fails when NO speed has an edge:
    whipsaw punishes fast, lag punishes slow, and averaging cannot fix a
    market with no tradeable trend at any horizon.
    Recovery: ~3.4 years.
    Lesson: blending speeds smooths the ride (blend MaxDD -8.89% vs fast
    -21.10%) but does not eliminate trend-following's core vulnerability —
    trendless markets.
    [observed]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "ahlspeed")
  - Full library run: data/final_summary_report.csv
  - Strategy-specific: data/ahlspeed_validation.csv (written by __main__)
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
    "yahoo": [
        "DBC",
        "EEM",
        "EFA",
        "FXE",
        "FXY",
        "GLD",
        "HYG",
        "IEF",
        "IWM",
        "LQD",
        "QQQ",
        "SPY",
        "TIP",
        "TLT",
        "USO",
        "UUP",
    ],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["ahlspeed_validation.csv", "taa_prices.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
TAA_PRICES = os.path.join(DATA, "taa_prices.csv")

# 16 liquid ETF proxies for the paper's 50 futures+FX universe.
# Double-EWMA ("MAC") speed ladder: (fast span, slow span) in trading days.
# Slow span = the paper's "trend-length sensitivity"; fast span = slow/4
# (assumed — the paper does not publish the MAC construction).
SPEEDS = {
    "fast": (5, 20),  # ~4-week trend-length sensitivity
    "medium": (15, 60),  # ~12-week
    "slow": (30, 120),  # ~24-week
}

TARGET_VOL = 0.10  # portfolio annual target vol (assumed, undisclosed)
VOL_WINDOW = 60  # vol estimation window (trading days)
VOL_FLOOR = 0.02  # annualized vol floor to avoid sizing explosions

SQRT252 = np.sqrt(252.0)


# ============================================================
# MAN AHL MULTI-SPEED TREND MODE REGISTRY
# ============================================================
AHLSPEED_MODE_REGISTRY = {
    "ahlspeed_fast": {
        "label": "Man AHL multi-speed trend — FAST (5d/20d MAC), vol-scaled, equal risk across asset classes",
        "speeds": ["fast"],
        "tickers": {
            "equity": ["SPY", "QQQ", "IWM", "EFA", "EEM"],
            "bond": ["TLT", "IEF", "TIP", "HYG", "LQD"],
            "commodity": ["GLD", "DBC", "USO"],
            "fx": ["FXE", "FXY", "UUP"],
        },
        "citation": (
            "Man AHL 'The Need for Speed in Trend-Following Strategies' "
            "(2023): double-EWMA crossover models; 4-week speed offered the "
            "best drawdown protection 1995-2022. Speed parameterization, "
            "universe, and vol target are labeled-reconstruction "
            "assumptions (see module docstring)."
        ),
    },
    "ahlspeed_slow": {
        "label": "Man AHL multi-speed trend — SLOW (30d/120d MAC), vol-scaled, equal risk across asset classes",
        "speeds": ["slow"],
        "tickers": {
            "equity": ["SPY", "QQQ", "IWM", "EFA", "EEM"],
            "bond": ["TLT", "IEF", "TIP", "HYG", "LQD"],
            "commodity": ["GLD", "DBC", "USO"],
            "fx": ["FXE", "FXY", "UUP"],
        },
        "citation": (
            "Man AHL 'The Need for Speed' (2023): the 24-week-sensitivity "
            "model offered the weakest crisis protection in the paper's "
            "comparison — kept here so the speed comparison is "
            "reproducible. Assumptions per module docstring."
        ),
    },
    "ahlspeed_blend": {
        "label": "Man AHL multi-speed trend — BLEND (equal weight of fast/medium/slow MAC), vol-scaled, equal risk",
        "speeds": ["fast", "medium", "slow"],
        "tickers": {
            "equity": ["SPY", "QQQ", "IWM", "EFA", "EEM"],
            "bond": ["TLT", "IEF", "TIP", "HYG", "LQD"],
            "commodity": ["GLD", "DBC", "USO"],
            "fx": ["FXE", "FXY", "UUP"],
        },
        "citation": (
            "Man AHL 'The Need for Speed' (2023): blending models at "
            "different speeds diversifies trend capture and crisis "
            "response; investors 'should at least consider splitting "
            "investments across trend-following strategies that unfold at "
            "different time frames'. Equal blend of the three speed "
            "sleeves. Assumptions per module docstring."
        ),
    },
}

MODE_REGISTRY = AHLSPEED_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"AHLSpeed": ["ahlspeed_fast", "ahlspeed_slow", "ahlspeed_blend"]}


class AHLSpeed(Algo):
    """Multi-speed double-EWMA trend, vol-scaled, equal class risk."""

    PIT_MANAGED_UNIVERSE = True  # #25 follow-up: loads own panel; runner supplies minimal frame

    PRICE_TYPE = "absolute"

    def required_tickers(self) -> list:
        return list(self.all_tickers)

    @staticmethod
    def from_registry(mode: str = "ahlspeed_blend", **kwargs) -> "AHLSpeed":
        key = mode.lower()
        if key not in AHLSPEED_MODE_REGISTRY:
            raise ValueError(f"Unknown AHLSpeed mode: {mode}")
        cfg = AHLSPEED_MODE_REGISTRY[key].copy()
        return AHLSpeed(
            mode=key,
            speeds=kwargs.pop("speeds", list(cfg["speeds"])),
            tickers=kwargs.pop("tickers", cfg["tickers"]),
            **kwargs,
        )

    def __init__(self, mode="ahlspeed_blend", speeds=None, tickers=None, **kwargs):
        super().__init__(min_history_months=12, **kwargs)
        self.mode = mode
        self.speeds = list(speeds) if speeds else ["fast", "medium", "slow"]
        t = dict(tickers) if tickers is not None else dict(AHLSPEED_MODE_REGISTRY[mode]["tickers"])
        self.tickers = t
        self.asset_classes = {k: list(v) for k, v in t.items()}
        self.all_tickers = [x for cls in self.asset_classes.values() for x in cls]
        self.investable = []

    def _load_prices(self):
        px = pd.read_csv(TAA_PRICES, index_col=0, parse_dates=True).astype(float)
        px = px.sort_index()
        missing = [t for t in self.all_tickers if t not in px.columns]
        if missing:
            raise ValueError(f"taa_prices.csv missing: {missing}")
        px = px[self.all_tickers]
        # taa_prices.csv contains calendar (weekend/holiday) rows that are
        # all-NaN for our tickers: drop them so month-end signal dates are
        # trading days. (Other panel columns may carry weekend values, so
        # the drop must happen AFTER subsetting to our tickers.)
        px = px[px.notna().any(axis=1)]
        return px

    def _speed_weights(self, px_daily, fast_span, slow_span, months):
        """Monthly weight frame for one MAC speed (causal, no lookahead)."""
        # EWMA is causal: values at d use only data <= d.
        ef = px_daily.ewm(span=fast_span, adjust=False).mean()
        es = px_daily.ewm(span=slow_span, adjust=False).mean()
        sig = np.sign(ef - es)  # +1/-1/0
        # Vol: rolling 60d std of daily returns at close d uses returns <= d.
        vol = px_daily.pct_change(fill_method=None).rolling(VOL_WINDOW).std() * SQRT252
        vol = vol.clip(lower=VOL_FLOOR)

        B = pd.DataFrame(0.0, index=months, columns=self.all_tickers)
        n_classes = len(self.asset_classes)
        for rdate in months:
            sig_d = sig.loc[rdate]
            vol_d = vol.loc[rdate]
            px_d = px_daily.loc[rdate]
            for _cls, tickers in self.asset_classes.items():
                active = [
                    t
                    for t in tickers
                    if np.isfinite(sig_d[t]) and sig_d[t] != 0 and np.isfinite(vol_d[t]) and np.isfinite(px_d[t])
                ]
                if not active:
                    continue
                budget_each = (TARGET_VOL / n_classes) / len(active)
                for t in active:
                    B.loc[rdate, t] = sig_d[t] * budget_each / vol_d[t]
        return B

    def _compute_monthly_weights(self, px_daily):
        months = px_daily.groupby(px_daily.index.to_period("M")).tail(1).index  # last trading day
        frames = []
        for speed in self.speeds:
            fast_span, slow_span = SPEEDS[speed]
            frames.append(self._speed_weights(px_daily, fast_span, slow_span, months))
        B = sum(frames) / len(frames)  # equal blend of speed sleeves
        self.investable = list(self.all_tickers)

        # Trim pre-history: no weights before first non-zero signal row.
        active = B.abs().sum(axis=1) > 1e-12
        if not active.any():
            return B
        first_r = B.index[active][0]
        B = B.loc[first_r:].reindex(months).ffill().fillna(0.0)
        return B

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0) -> AlgoResult:
        px = prices_daily if prices_daily is not None else self._load_prices()
        B_m = self._compute_monthly_weights(px)
        start = B_m.abs().sum(axis=1).gt(1e-12).idxmax()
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


def _crisis_returns(res):
    """Total return of the (shifted) strategy over fixed crisis windows."""
    strat_ret = (res.B.shift(1) * (res.X - 1)).sum(axis=1)
    eq = (1 + strat_ret.fillna(0.0)).cumprod()
    out = {}
    for name, (a, b) in {
        "GFC_2008": ("2008-01-01", "2008-12-31"),
        "COVID_FebMar2020": ("2020-02-01", "2020-03-31"),
        "Bear_2022": ("2022-01-01", "2022-12-31"),
    }.items():
        w = eq.loc[a:b]
        out[name] = (w.iloc[-1] / w.iloc[0] - 1) if len(w) > 1 else np.nan
    return out


def main():
    import warnings

    warnings.filterwarnings("ignore")
    from utils_plotting import compute_stats

    rows = []
    for mode in AHLSPEED_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        try:
            algo = AHLSpeed.from_registry(mode)
            res = algo.run(None)
            s = compute_stats((1 + (res.B.shift(1) * (res.X - 1)).sum(axis=1)).cumprod())
            crises = _crisis_returns(res)
            print(
                f"  CAGR {s['CAGR']:.2%}  Sharpe {s['Sharpe']:.2f}  "
                f"MaxDD {s['MaxDD']:.2%}  "
                f"({s['Start']} -> {s['End']})"
            )
            for k, v in crises.items():
                print(f"    {k}: {v:+.2%}")
            rows.append(
                {
                    "mode": mode,
                    "CAGR": s["CAGR"],
                    "Sharpe": s["Sharpe"],
                    "MaxDD": s["MaxDD"],
                    "start": str(s["Start"]),
                    "end": str(s["End"]),
                    **{f"crisis_{k}": v for k, v in crises.items()},
                }
            )
        except Exception as e:
            print(f"  FAIL: {type(e).__name__}: {e}")
            rows.append({"mode": mode, "CAGR": None, "error": str(e)})

    out_path = os.path.join(DATA, "ahlspeed_validation.csv")
    pd.DataFrame(rows).to_csv(out_path, index=False)
    print(f"\nWrote {out_path}")


if __name__ == "__main__":
    main()
