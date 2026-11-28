#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper: Molyboga et al., Journal of Alternative Investments (2020),
    "Carry + time-series momentum conditioned on the basis sign."
    Concept-level spec: take time-series momentum signals only when the
    carry/basis agrees with the momentum direction (long momentum only if
    carry positive, short momentum only if carry negative). Published claim
    passed to us: +0.17 Sharpe improvement over the unfiltered baseline.
  - Status: LABELED RECONSTRUCTION. Exact signal definitions (basis
    formula, momentum lookback, weighting) could not be verified from an
    open source (web search 2026-10-13 surfaced no open copy of the paper);
    parameters below are our spec, flagged as assumptions.
  - What we implemented: commodity-ETF time-series momentum (sign of the
    trailing 12m return) with a basis-agreement filter; ETF-price basis
    proxy per strategy_comcarry.py: basis_i = ret_63d - ret_252d/4.
  - Deviations: paper is on futures curves with true roll yield; we have
    no curve data in the repo, so basis is the ETF-price proxy (documented
    limitation shared with strategy_comcarry.py).
  - Validation: measured vs the +0.17 Sharpe claim below (our universe and
    construction differ, so this is a directional check, not a replication).

ALGORITHM INTUITION:
  Trend and carry are usually treated as separate factors, but they
  interact: a trend in the direction of positive carry gets paid twice
  (price appreciation plus roll yield), while a trend against carry fights
  the curve's bleed every month. The filter is a veto — it doesn't create
  signals, it kills the ones the curve is working against. On rolling-futures
  ETFs the basis proxy is the closest observable to the curve: near-term
  outperformance of the 12m trend smells like backwardation (positive
  roll accruing), underperformance like contango bleed.

WHEN IT WORKS:
  - Persistent curve regimes with trending spots (2021-2022 energy:
    backwardated curves + uptrends — the filter keeps every long).
  - Choppy spot markets where curve bleed dominates: the filter parks
    contangoed names in cash instead of holding decaying longs.

WHEN IT DOESN'T:
  - Curve flips at trend turns: at a market bottom the spot momentum turns
    positive while the curve is still in contango (2020 oil) — the filter
    vetoes the recovery trade and lags the unfiltered version.
  - Correlated commodity bull runs (2009-2011): the veto rarely binds, so
    the filtered and plain versions are near-identical minus whipsaw.

PAPER-UNIQUE ITEMS:
  - basis_i(T) = ret_63d(i) - ret_252d(i)/4, measured on month-end closes
    (same ETF-proxy convention as strategy_comcarry.py).
  - Momentum: sign of the trailing-252d total return (12m TSMOM; no
    1-month skip — flagged in A3).
  - carrytsmom: position_i = sign(mom_i) IF sign(mom_i) == sign(basis_i)
    (basis_i != 0), else flat; equal weight 1/N_active across taken
    positions; uninvested capital -> BIL.
  - tsmom_plain: position_i = sign(mom_i) for every name, 1/N each;
    unfiltered baseline for the +0.17 Sharpe comparison.
  - Month-end signals, next-close execution (opens := closes), 2 bps
    half-turnover cost.

ASSUMPTIONS (flagged):
  - A1: ETF-price basis proxy stands in for futures roll yield (no curve
    data in repo). A 3m spot spike can fake a positive basis.
  - A2: five rolling-futures commodity ETFs (DBC, GSG, USO, DBA, DBB)
    stand in for the paper's commodity futures universe; GLD/SLV excluded
    (physical, near-zero roll). Basket complete from 2007-01, signals from
    2008-01.
  - A3: 12m momentum with no 1-month skip (paper's exact lookback
    unverified).
  - A4: short commodity-ETF positions get no short rebate (engine behavior).

DRAWDOWN ANATOMY (observed, validation run 2026-10-13,
2007-03-01->2026-10-13, next-close, 2bps):
  - Episode: Jul 2008 - Apr 2020. carrytsmom MaxDD -90.33% (peak
    2008-07-03, trough 2020-04-28); tsmom_plain -91.40% on the same
    dates. Cause: secular commodity bear market — the book went long at
    the July-2008 top on 12m momentum, rode the crash down, then spent
    2014-2020 in a grinding contango/spot bear. Mechanism: gross-1.0
    signed book with no volatility scaling; 25% annualized vol turned a
    slightly positive arithmetic mean into geometric decay (volatility
    drag), and monthly sign flips whipsawed around OPEC/COVID shocks.
    Lesson: unscaled commodity TSMOM on a 5-ETF book is a volatility
    machine, not a return engine; the basis filter did not change this.
    [observed]
  - Episode: Apr 2024 - Sep 2024. carrytsmom second DD -19.66% (peak
    2024-04-25, trough 2024-09-10). Cause: trend/basis whipsaw — energy
    momentum flipped while curves stayed mixed, and the veto kept the
    book half-invested through the chop. [observed]

VALIDATION (measured 2026-10-13, 2007-03-01->2026-10-13):
  - carrytsmom   -3.26% CAGR / -0.05 Sharpe / -90.33% MaxDD / 7.2x TO-yr
    (basis filter vetoed 50.1% of signals)
  - tsmom_plain  -0.82% CAGR /  0.10 Sharpe / -91.40% MaxDD / 6.3x TO-yr
  - Sharpe improvement (filtered - plain): -0.15, opposite sign to the
    paper's +0.17 claim. This is a DOCUMENTED CONTRARY result on our
    construction (5-ETF price-proxy universe, no vol scaling, 12m
    momentum): the basis veto removed as many good trends as bad ones,
    and neither version survived the commodity super-cycle bust. The
    paper's figure is on futures with true roll yield and is not
    replicated here.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "carrytsmom")
    -- NOTE: do not edit that file; row to be added by the map maintainer.
  - Full library run: data/final_summary_report.csv
  - Strategy-specific: data/carrytsmom_validation.csv (written by __main__)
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

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stock_pit as sp  # noqa: E402
from stock_pit import GAMMA  # noqa: E402
from trading_calendar import month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "DBA", "DBB", "DBC", "GSG", "USO"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["carrytsmom_validation.csv", "taa_prices.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
TAA_PRICES = os.path.join(DATA, "taa_prices.csv")

BASKET = ["DBC", "GSG", "USO", "DBA", "DBB"]
CASH = "BIL"
NEAR = 63  # trading days (~3m) for the basis proxy
FAR = 252  # trading days (~12m) for momentum and the trend leg

MODE_PARAMS = {
    "carrytsmom": {"style": "basis_filtered", "tickers": {"cash": CASH, "basket": BASKET}},
    "tsmom_plain": {"style": "unfiltered", "tickers": {"cash": CASH, "basket": BASKET}},
}
MODE_REGISTRY = {k: None for k in MODE_PARAMS}  # filled after class def


# ============================================================
# STRATEGY
# ============================================================
class CarryTsMom(Algo):
    """Time-series momentum on commodity ETFs, gated by the basis sign."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "CarryTsMom":
        key = mode.lower()
        if key not in MODE_PARAMS:
            raise ValueError(f"Unknown carrytsmom mode: {mode}")
        cfg = MODE_PARAMS[key].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return CarryTsMom(mode=key, style=cfg["style"], tickers=tickers, **kwargs)

    def __init__(self, mode="carrytsmom", style="basis_filtered", gamma=GAMMA, tickers=None, **kwargs):
        super().__init__(min_history_months=14, **kwargs)
        self.mode = mode
        self.style = style
        self.gamma = float(gamma)
        self.tickers = dict(tickers or {"cash": CASH, "basket": BASKET})
        self.basket = list(self.tickers["basket"])
        self.cash = self.tickers["cash"]
        self._diag = {}

    def _signals(self, hist):
        """Return (momentum_sign, basis) Series at the last row of hist."""
        hist.iloc[-1]
        mom, basis = {}, {}
        for t in self.basket:
            if t not in hist.columns:
                continue
            s = hist[t].dropna()
            if len(s) < FAR + 5:
                continue
            r_near = s.iloc[-1] / s.iloc[-1 - NEAR] - 1.0
            r_far = s.iloc[-1] / s.iloc[-1 - FAR] - 1.0
            mom[t] = np.sign(r_far)
            basis[t] = r_near - r_far / 4.0
        return pd.Series(mom), pd.Series(basis)

    def _monthly_weights(self, px):
        cols = self.basket + [self.cash]
        months = month_end(px[px.notna().any(axis=1)], "last").index
        B = pd.DataFrame(0.0, index=months, columns=cols)
        n_sig = 0
        n_vetoed = 0
        for T in months:
            d = px.index[px.index <= T].max()
            hist = px.loc[:d]
            if len(hist) < FAR + 5:
                continue
            mom, basis = self._signals(hist)
            mom = mom[[c for c in self.basket if c in mom.index]]
            if len(mom) == 0:
                continue
            n_sig += 1
            if self.style == "basis_filtered":
                take = {
                    t: mom[t]
                    for t in mom.index
                    if mom[t] != 0 and basis.get(t, 0) != 0 and np.sign(mom[t]) == np.sign(basis[t])
                }
                n_vetoed += len(mom) - len(take)
            else:
                take = {t: mom[t] for t in mom.index if mom[t] != 0}
            if take:
                w = 1.0 / len(take)
                for t, sgn in take.items():
                    B.loc[T, t] = sgn * w
            else:
                B.loc[T, self.cash] = 1.0
        self._diag["n_signals"] = n_sig
        self._diag["frac_vetoed"] = n_vetoed / (n_sig * len(self.basket)) if n_sig else float("nan")
        return B

    def run(self, S=None, n_jobs=1, log_progress=True):
        px = pd.read_csv(TAA_PRICES, index_col=0, parse_dates=True)[self.basket + [self.cash]]
        px = px.astype(float).sort_index().ffill()
        B_m = self._monthly_weights(px)
        # No opens in the ETF panel: opens := closes reduces the shared
        # engine to next-close (T+1 close) execution. Documented above.
        eq, to = sp.execute_next_open(px, px, B_m, self.gamma)

        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        B_d = B_m.reindex(px.index, method="ffill").fillna(0.0)
        res = AlgoResult(X_d.loc[eq.index], B_d.loc[eq.index])
        res.mode = self.mode
        res.execution = "next-close (opens:=closes; ETF panel has no opens)"
        res.equity_net = eq
        res.daily_turnover = to
        return res


MODE_REGISTRY = {k: CarryTsMom for k in MODE_PARAMS}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"CarryTsMom": ["carrytsmom", "tsmom_plain"]}


# ============================================================
# VALIDATION
# ============================================================
def main():
    rows = []
    stats = {}
    for mode in MODE_PARAMS:
        print(f"\n--- {mode} ---", flush=True)
        try:
            a = CarryTsMom.from_registry(mode)
            res = a.run()
            eq = res.equity_net
            cagr, sharpe, maxdd, years = sp.metrics(eq)
            to_yr = res.daily_turnover.sum() / years if years else 0.0
            stats[mode] = sharpe
            print(
                f"  CAGR {cagr:7.2%}  Sharpe {sharpe:5.2f}  "
                f"MaxDD {maxdd:7.2%}  TO/yr {to_yr:5.1f}x  "
                f"({eq.index[0].date()} -> {eq.index[-1].date()})"
            )
            if mode == "carrytsmom":
                print(f"  signals vetoed by basis filter: {a._diag.get('frac_vetoed', float('nan')):.1%}")
            dd = eq / eq.cummax() - 1.0
            t = dd.idxmin()
            p = eq.loc[:t].idxmax()
            print(f"  worst DD: peak {p.date()} trough {t.date()} depth {dd.min():.2%}")
            rows.append(
                {
                    "mode": mode,
                    "CAGR": round(cagr, 4),
                    "Sharpe": round(sharpe, 4),
                    "MaxDD": round(maxdd, 4),
                    "turnover_yr": round(to_yr, 2),
                    "years": round(years, 2),
                    "frac_vetoed": round(a._diag.get("frac_vetoed", float("nan")), 3),
                    "worst_dd_peak": str(p.date()),
                    "worst_dd_trough": str(t.date()),
                    "start": str(eq.index[0].date()),
                    "end": str(eq.index[-1].date()),
                }
            )
        except Exception as e:
            print(f"  FAIL: {type(e).__name__}: {e}")
            rows.append({"mode": mode, "CAGR": None, "error": str(e)})
    if "carrytsmom" in stats and "tsmom_plain" in stats:
        d = stats["carrytsmom"] - stats["tsmom_plain"]
        print(f"\nSharpe improvement (filtered - plain): {d:+.2f} (paper claim: +0.17)")
        rows.append({"mode": "sharpe_delta_filtered_minus_plain", "Sharpe": round(d, 4), "CAGR": None})
    out = os.path.join(DATA, "carrytsmom_validation.csv")
    pd.DataFrame(rows).to_csv(out, index=False)
    print(f"\nwrote {out}")
    print(
        "Note: labeled reconstruction of Molyboga et al. (2020); basis is an ETF-price proxy, not futures roll yield."
    )


if __name__ == "__main__":
    main()
