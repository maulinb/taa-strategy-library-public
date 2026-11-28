#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Overnight Stock Momentum — Haghani, Ragulin & Dewey (2022/2024).

SOURCE:
  - Paper/site: Victor Haghani, Vladimir Ragulin & Richard Dewey.
    "Night Moves: Is the Overnight Drift the Grandmother of All Market
    Anomalies?" Journal of Investment Management 22(2), 2024 (SSRN 2022,
    DOI 10.2139/ssrn.4139328). 2024 Harry M. Markowitz Award.
  - URL: https://dx.doi.org/10.2139/ssrn.4139328
  - Replication status: LABELED ADAPTATION (stock-level, our rule
    choices). The paper's headline — ~38%/yr before costs, t-stat ~17
    since 1995 — is for a stock-level long-short overnight portfolio on
    a broad US universe. We implement the cross-sectional idea on S&P
    500 PIT members, 2015-2026, with OUR formation/rebalance choices
    (see deviations). Numeric match is not expected; the comparison is
    qualitative (does overnight momentum exist in large caps 2015+?).
  - What we implemented:
      overnight_mom_top10    - Each month-end, rank PIT S&P 500 members
                               by trailing-252-trading-day compounded
                               OVERNIGHT return (close-to-open legs only).
                               Long the top decile, equal weight, held
                               ONLY overnight (buy at close, sell at next
                               open — zero intraday exposure), monthly
                               rebalance.
      overnight_mom_longshort- Same, plus short the bottom overnight-
                               momentum decile (0.5/0.5 gross,
                               dollar-neutral, daily-reset book).
  - Our deviations: (1) S&P 500 large-cap 2015+ vs the paper's broader
    universe since 1995. (2) Trailing-252d formation and monthly
    rebalance are OUR choices (the paper tests several horizons). (3)
    The paper's 38%/yr is BEFORE costs; ours is reported gross too for
    comparability, with a net-of-daily-trading-cost diagnostic (the
    honest version of this strategy trades twice a day — costs are
    enormous; see below). (4) No short rebate / borrow fee modeled.
  - Validation: ours (gross, PIT, 2016-01 -> 2026-10) vs paper's ~38%/yr
    t~17 before costs (1995+, broad US L/S overnight). Expect ours
    lower: large caps, shorter window, monthly cadence. See
    data/nightmom_validation.csv.
  - NOTE 2026-10-12: net_equity() used res.r (same-day weights), letting
    each monthly signal earn its own signal-day overnight leg on[T] =
    Open_T/Close_{T-1} — a 1-day lookahead (top10 21.75% -> 20.24% CAGR).
    Fixed to B.shift(1) (runner convention); validation CSV/map numbers
    were already on the shifted convention and now reproduce exactly.

ALGORITHM INTUITION:
  Most of the equity premium arrives overnight: stocks that have been
  gapping up overnight keep gapping up (overnight momentum), and the
  effect is one of the strongest documented anomalies. Holding only the
  overnight leg (close -> open) harvests the drift while dodging
  intraday drawdowns entirely. The long-short version bets the
  cross-section of overnight drift persists: buy chronic overnight
  winners, short chronic overnight losers, sleep through the trading day.

WHEN IT WORKS:
  When the overnight drift regime is intact — which has been most of
  modern US large-cap history: patient institutional/retail order flow
  accumulates overnight and prices gap in the direction of the drift.
  Works best in calm, trending markets where overnight leadership is
  stable month to month.

WHEN IT DOESN'T:
  Overnight gap risk: holders take the full brunt of bad-news gaps
  (earnings bombs, geopolitics, Mar 2020) with no intraday offset and
  no chance to exit mid-day. Intraday-dominant regimes leave the
  strategy flat while the market runs. Costs: this strategy trades
  EVERY stock EVERY day (buy close, sell open) — at 2bp half-turnover
  that is ~8bp/day drag on a gross-1.0 book, ~19%/yr, which can exceed
  the entire gross edge. The short leg faces unmodeled borrow costs.
  [partly inferred — update with observed episodes after validation]

PAPER-UNIQUE ITEMS:
  - Overnight leg: Open_t / Close_{t-1} from data/sp500_ohlcv.parquet
    (never adjusted-Close mixed with raw Open — both from the same
    OHLCV pull).
  - Formation: trailing 252 trading days of compounded overnight legs
    (prod of legs - 1), measured at month-end close; requires a full
    252 valid legs (warmup ~1 year, first signal 2016-01).
  - Universe: PIT S&P 500 members on the signal date
    (data.investable_universe.members_on — no survivorship bias).
  - Position timing: signal at month-end close T; book held during
    overnight legs of days (T, next month-end] — buy close, sell open,
    daily. Weights shift(1) so the first leg earned is Open_{T+1} /
    Close_T, decided exactly at the signal. No lookahead.
  - Turnover accounting: each held name turns over 2x gross per day
    (close buy + open sell); reported as annual turnover.

DRAWDOWN ANATOMY (observed, 2016-02 -> 2026-10):
  - Episode: COVID overnight gap crash, top10 gross. Peak 2020-02-12 ->
    trough 2020-03-19 (-30.4%), recovered 2020-06-05. Cause: exogenous
    crash. Mechanism: overnight-only holders absorbed nightly gap-downs
    with no intraday offset and no chance to exit mid-day; the long book
    is structurally long gap risk. Lesson: the strategy's edge (dodging
    intraday drawdowns) inverts exactly when gaps ARE the drawdown.
  - Episode: momentum leadership rotations (e.g., Apr 2025 tariff
    shock; LS trough 2025-04-11, -7.4%). Mechanism: sharp reversals in
    overnight leadership whipsaw the monthly-rebalanced book. Lesson:
    the LS leg is calmer (-7.5% max) but gives back gross edge fast
    when leadership flips.
  - Episode: costs as slow bleed (diagnostic, not a dated episode):
    at 2bp half-turnover the 2x-daily-churn book loses ~11-12pp/yr
    (top10 gross 20.29% -> net 8.78%; LS gross 7.91% -> net -2.42%).
    Lesson: reported gross is paper-comparable; any real implementation
    must solve the trading-cost problem first.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "nightmom")
  - Full library run: data/final_summary_report.csv
  - Strategy-specific: data/nightmom_validation.csv (written by __main__)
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
import sys

import numpy as np
import pandas as pd

from algo import Algo
from result import AlgoResult

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import stock_pit as sp  # noqa: E402
from data.investable_universe import members_on  # noqa: E402
from stock_pit import GAMMA  # noqa: E402

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["nightmom_validation.csv"],
}

DATA = os.path.join(HERE, "data")
FORMATION_DAYS = 252  # trailing trading days of overnight legs

# ============================================================
# OVERNIGHT MOMENTUM MODE REGISTRY
# ============================================================
NIGHTMOM_MODE_REGISTRY = {
    "overnight_mom_top10": {
        "label": "Overnight momentum top-decile long-only (252d overnight formation, monthly)",
        "tickers": {"cash": "BIL"},
        "index": "sp500",
        "long_only": True,
        "citation": (
            "Haghani, Ragulin & Dewey (2024, JoIM; SSRN 2022) 'Night Moves': "
            "stock-level overnight momentum ~38%/yr before costs, t-stat ~17 "
            "since 1995. Labeled adaptation: S&P 500 PIT 2015+, our "
            "252d/monthly rule choices."
        ),
    },
    "overnight_mom_longshort": {
        "label": "Overnight momentum L/S (252d overnight formation, monthly, deciles)",
        "tickers": {"cash": "BIL"},
        "index": "sp500",
        "long_only": False,
        "citation": (
            "Haghani, Ragulin & Dewey (2024, JoIM) long-short overnight "
            "portfolio. Labeled adaptation: S&P 500 PIT 2015+, 0.5/0.5 "
            "dollar-neutral, our 252d/monthly rule choices."
        ),
    },
}

MODE_REGISTRY = NIGHTMOM_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"OvernightMomentum": ["overnight_mom_top10", "overnight_mom_longshort"]}


class OvernightMomentum(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "OvernightMomentum":
        key = mode.lower()
        if key not in NIGHTMOM_MODE_REGISTRY:
            raise ValueError(f"Unknown OvernightMomentum mode: {mode}")
        cfg = NIGHTMOM_MODE_REGISTRY[key].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return OvernightMomentum(
            tickers=tickers,
            mode=key,
            index=kwargs.pop("index", cfg.get("index", "sp500")),
            long_only=kwargs.pop("long_only", cfg["long_only"]),
            **kwargs,
        )

    def __init__(self, tickers, mode="overnight_mom_top10", index="sp500", long_only=True, **kwargs):
        super().__init__(min_history_months=14, **kwargs)
        self.tickers = dict(tickers)
        self.mode = mode
        self.index = index
        self.long_only = long_only
        self.investable = []
        self._picks = {}

    def _overnight_legs(self, closes: pd.DataFrame, opens: pd.DataFrame) -> pd.DataFrame:
        """on[t] = Open_t / Close_{t-1}; NaN where either side missing."""
        return opens.div(closes.shift(1))

    def _compute_monthly_weights(self, closes, opens, on):
        # Last trading day of each month (calendar month-end can fall on a
        # non-trading day, which would silently skip that month's signal).
        s = closes.index.to_series()
        months = pd.DatetimeIndex(sorted(s.groupby(s.dt.to_period("M")).tail(1).unique()))
        cols = list(closes.columns)
        B = pd.DataFrame(0.0, index=months, columns=cols)
        pos_of = {d: i for i, d in enumerate(closes.index)}
        log_on = np.log(on)
        for T in months:
            i = pos_of.get(T)
            if i is None or i < FORMATION_DAYS:
                continue  # warmup: need 252 full overnight legs
            try:
                members = set(members_on(self.index, T.date().isoformat()))
            except FileNotFoundError as e:
                raise RuntimeError(str(e)) from e
            win = log_on.iloc[i - FORMATION_DAYS + 1 : i + 1]
            ok = win.notna().all(axis=0)
            elig = [t for t in members if t in closes.columns and ok[t]]
            if len(elig) < 100:
                continue
            form = np.exp(win[elig].sum(axis=0)) - 1.0
            form = form.dropna()
            n = len(form)
            d = max(1, n // 10)
            ranked = form.sort_values()
            longs = ranked.index[-d:].tolist()  # top decile overnight drift
            shorts = ranked.index[:d].tolist()  # bottom decile
            self._picks[T] = {"long": longs, "short": [] if self.long_only else shorts}
            if self.long_only:
                B.loc[T, longs] = 1.0 / len(longs)
            else:
                B.loc[T, longs] = 0.5 / len(longs)
                B.loc[T, shorts] = -0.5 / len(shorts)
        B = B.loc[B.abs().sum(axis=1) > 1e-12]
        return B

    def run(self, S=None, n_jobs=1, log_progress=True) -> AlgoResult:
        closes, opens = sp.load_ohlcv()
        on = self._overnight_legs(closes, opens)
        B_m = self._compute_monthly_weights(closes, opens, on)
        if B_m.empty:
            raise ValueError("No valid overnight-momentum signals in sample.")
        # X = overnight-leg relatives (1.0 where the leg is unavailable —
        # that name earns nothing that night, matching the engine's leg
        # fallback). B_d is decision-aligned: B_d[T] holds the signal
        # formed at T's close. The runner applies B.shift(1), so the
        # signal earns legs from day T+1 onward (first leg
        # Open_{T+1}/Close_T — no lookahead). NOTE: main()/net_equity
        # must apply the same shift(1); using res.r directly would let
        # B_d[T] earn on[T] = Open_T/Close_{T-1}, a leg that ended at
        # T's open, hours BEFORE the T-close signal existed.
        X_d = on.fillna(1.0)
        keep = [c for c in B_m.columns if c in X_d.columns]
        X_d, B_m = X_d[keep], B_m[keep]
        B_d = B_m.reindex(X_d.index).ffill().fillna(0.0)
        # Trim the warmup: no weights before the first valid signal.
        first = B_d.abs().sum(axis=1).gt(1e-12).idxmax()
        X_d, B_d = X_d.loc[first:], B_d.loc[first:]
        self.investable = keep
        res = AlgoResult(X_d, B_d, initial_wealth=1.0)
        res.mode = self.mode
        res.execution = "overnight-legs"
        return res

    def net_equity(self, res: AlgoResult):
        """Gross equity plus a net-of-daily-trading-cost diagnostic.

        The book turns over 2x gross every day (buy at close, sell at
        next open); cost = gamma * 2 * gross_exposure per day. The paper
        reports BEFORE costs; this diagnostic shows the honest version.
        """
        # Runner convention: B is decision-aligned, so shift(1) — the
        # signal formed at T's close earns overnight legs from T+1 onward.
        # (res.r applies same-day weights, which would be a 1-day lookahead
        # on each monthly signal day.)
        r = ((res.X - 1) * res.B.shift(1)).sum(axis=1) + 1
        gross_exp = res.B.abs().sum(axis=1)
        cost = GAMMA * 2.0 * gross_exp
        r_net = (r - cost).clip(lower=1e-10)
        return r.cumprod(), r_net.cumprod(), float(gross_exp.mean())


def main():
    import warnings

    warnings.filterwarnings("ignore")
    from utils_plotting import compute_stats

    rows = []
    for mode in NIGHTMOM_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        try:
            algo = OvernightMomentum.from_registry(mode)
            res = algo.run(None)
            eq_gross, eq_net, avg_gross = algo.net_equity(res)
            s_g = compute_stats(eq_gross)
            s_n = compute_stats(eq_net)
            # annual turnover: 2x gross exposure every trading day
            to_ann = float((res.B.abs().sum(axis=1) * 2.0).mean() * 252.0)
            n_picks = np.mean([len(v["long"]) + len(v["short"]) for v in algo._picks.values()]) if algo._picks else 0
            print(
                f"  GROSS CAGR {s_g['CAGR']:.2%}  Sharpe {s_g['Sharpe']:.2f}  "
                f"MaxDD {s_g['MaxDD']:.2%}  ({s_g['Start']} -> {s_g['End']})"
            )
            print(
                f"  NET   CAGR {s_n['CAGR']:.2%}  (2bp half-turnover, 2x daily churn)  "
                f"annual turnover {to_ann:.0f}x  avg names/signal {n_picks:.0f}"
            )
            rows.append(
                {
                    "mode": mode,
                    "CAGR_gross": s_g["CAGR"],
                    "Sharpe_gross": s_g["Sharpe"],
                    "MaxDD_gross": s_g["MaxDD"],
                    "CAGR_net_dailycost": s_n["CAGR"],
                    "annual_turnover": to_ann,
                    "avg_names": n_picks,
                    "start": str(s_g["Start"]),
                    "end": str(s_g["End"]),
                }
            )
        except Exception as e:
            print(f"  FAIL: {type(e).__name__}: {e}")
            rows.append({"mode": mode, "CAGR_gross": None, "error": str(e)})
    out_path = os.path.join(DATA, "nightmom_validation.csv")
    pd.DataFrame(rows).to_csv(out_path, index=False)
    print(f"\nWrote {out_path}")
    print(
        "Paper: Haghani et al. (2024) ~38%/yr before costs, t-stat ~17, "
        "stock-level L/S overnight since 1995. Ours: S&P 500 PIT 2016+, "
        "labeled adaptation — compare qualitatively, not numerically."
    )


if __name__ == "__main__":
    main()
