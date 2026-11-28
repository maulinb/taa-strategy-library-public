#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper: Andrews et al., Journal of Financial Economics (2024), "Concealed
    carry" (global bond slope carry). Concept-level spec: go long the bonds of
    countries with steep yield curves (high term spread = high carry) and
    short/flat those with flat curves.
  - Status: LABELED RECONSTRUCTION. Exact portfolio rules (country set,
    slope definition, weighting, rebalance cadence) could not be verified
    from an open source (web search 2026-10-13 surfaced only secondary
    coverage); parameters below are our spec, flagged as assumptions.
  - What we implemented: monthly cross-sectional sort of sovereign bond
    ETFs by a slope-carry proxy; long top-2 / short bottom-2, dollar-neutral
    legs, remainder in BIL.
  - Deviations: paper uses government-bond yield curves (10y minus short
    rate per country); we have no per-country yield series in the repo, so
    the slope is proxied by the trailing-12m realized term premium of each
    bond ETF over T-bills (see A1 below).
  - Validation: not validated vs published figures (none available to us).

ALGORITHM INTUITION:
  Carry on a bond = what you earn if the curve stays put: the yield pick-up
  of the long bond over the funding rate plus roll-down. Steep curves pay
  more carry. The paper's point ("concealed") is that this carry is partly
  hidden in standard factor models: bonds of steep-curve countries earn a
  persistent premium that looks like alpha but is really compensation for
  the curve bet. Sorting countries by slope and going long steep / short
  flat harvests that premium in a cross-section that diversifies the
  single-country duration bet.

WHEN IT WORKS:
  - Dispersed curve regimes: some central banks hiking (flat curves, e.g.
    US 2022-2023 inversion) while others stay easy (steep curves) — the
    cross-section has something to sort on.
  - Stable curves: when slopes persist, the long book collects carry month
    after month without being repriced.

WHEN IT DOESN'T:
  - Synchronized global rate shocks (2022): every curve reprices at once;
    the short-flat leg loses as curves re-steepen and the long leg takes
    duration losses — relative carry cannot offset a global bond bear.
  - Curve-flip whipsaws: central-bank pivots that invert a steep curve the
    month after you went long it (duration loss + carry reversal).

PAPER-UNIQUE ITEMS:
  - Slope-carry proxy per sovereign bond ETF i at month-end T:
      carry_i(T) = ret_252d(i) - ret_252d(BIL)
    i.e. the trailing-12m realized term premium over T-bills, standing in
    for the ex-ante term spread (10y yield minus short rate).
  - Monthly rank on carry_i; long the top 2 (+0.25 each), short the bottom
    2 (-0.25 each); gross 1.0, remainder BIL. Requires >= 4 names with a
    valid signal, else long-only top-2 (documented fallback).
  - Month-end signals, next-close execution (opens := closes), 2 bps
    half-turnover cost.

ASSUMPTIONS (flagged):
  - A1: realized 12m term premium proxies ex-ante slope. It bundles the
    true slope carry with duration-driven price changes from yield moves
    (the thing the paper is careful to separate). Expect our sort to be
    noisier than a yield-based sort, and to tilt toward countries whose
    bonds just rallied.
  - A2: five bond ETFs stand in for "countries": AGG (US), BWX (intl
    developed treasuries, unhedged), BNDX (intl, hedged), IGOV (intl
    treasuries), EMB (EM USD sovereign). They phase in as listed
    (BWX/EMB 2007, IGOV 2009, BNDX 2013); early rows sort fewer names.
  - A3: no short rebate on the short legs (shared engine behavior).
  - A4: 252d funding-leg history: before BIL has a full year, the carry
    uses whatever history exists (min 63d) — flagged, affects 2008 only.

DRAWDOWN ANATOMY (observed, validation run 2026-10-13,
2007-09-04->2026-10-13, next-close, 2bps):
  - Episode: Mar 2008 - Oct 2008. MaxDD -14.09% (peak 2008-03-14, trough
    2008-10-10). Cause: GFC — cross-country curve dispersion collapsed as
    flight-to-quality synchronized curves; EMB (EM USD sovereign) cratered
    in the EM selloff while the long book was positioned for steep-curve
    carry. Mechanism: relative carry cannot offset a correlated duration/
    credit shock — the short-flat legs did not rally enough to hedge the
    long legs' losses. Lesson: slope carry is a dispersion trade; it needs
    the curves to disagree, and in a global panic they don't. [observed]
  - Episode: Dec 2008 - Oct 2014. Second DD -9.77% (peak 2008-12-30,
    trough 2014-10-15). Cause: grinding ZIRP-era carry compression — every
    curve pinned flat, so the slope sort had almost nothing to rank on;
    2013 taper-tantrum duration losses on the long legs. Mechanism: when
    all slopes are near zero, the rank is noise and the book earns ~no
    carry while still taking duration risk. Lesson: flat-everywhere
    regimes are the slow bleed for this factor. [observed]

VALIDATION (measured 2026-10-13, 2007-09-04->2026-10-13):
  - concealedcarry  1.29% CAGR / 0.29 Sharpe / -14.09% MaxDD / 2.1x TO-yr
  No published figures were available to validate against; the numbers
  stand alone as a labeled reconstruction.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "concealedcarry")
    -- NOTE: do not edit that file; row to be added by the map maintainer.
  - Full library run: data/final_summary_report.csv
  - Strategy-specific: data/concealedcarry_validation.csv (written by __main__)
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
    "yahoo": ["AGG", "BIL", "BNDX", "BWX", "EMB", "IGOV"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["concealedcarry_validation.csv", "taa_prices.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
TAA_PRICES = os.path.join(DATA, "taa_prices.csv")

# Sovereign bond ETF proxies (phase in as listed; see A2).
BASKET = ["AGG", "BWX", "EMB", "IGOV", "BNDX"]
CASH = "BIL"
FAR = 252  # trading days (~12m) for the slope-carry proxy
MIN_HIST = 63  # minimum history for the funding leg in 2008 (A4)
N_LONG = 2
N_SHORT = 2
LEG_W = 0.25  # per-leg weight; gross 1.0

MODE_PARAMS = {
    "concealedcarry": {"style": "slope_carry_ls", "tickers": {"cash": CASH, "basket": BASKET}},
}
MODE_REGISTRY = {k: None for k in MODE_PARAMS}  # filled after class def


# ============================================================
# STRATEGY
# ============================================================
class ConcealedCarry(Algo):
    """Global bond slope carry via sovereign bond ETF proxies."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "ConcealedCarry":
        key = mode.lower()
        if key not in MODE_PARAMS:
            raise ValueError(f"Unknown concealedcarry mode: {mode}")
        cfg = MODE_PARAMS[key].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return ConcealedCarry(mode=key, style=cfg["style"], tickers=tickers, **kwargs)

    def __init__(self, mode="concealedcarry", style="slope_carry_ls", gamma=GAMMA, tickers=None, **kwargs):
        super().__init__(min_history_months=14, **kwargs)
        self.mode = mode
        self.style = style
        self.gamma = float(gamma)
        self.tickers = dict(tickers or {"cash": CASH, "basket": BASKET})
        self.basket = list(self.tickers["basket"])
        self.cash = self.tickers["cash"]
        self._diag = {}

    def _carry(self, hist):
        """Slope-carry proxy per ETF at the last row of hist (all PIT)."""
        hist.iloc[-1]
        out = {}
        for t in self.basket:
            if t not in hist.columns:
                continue
            s = hist[t].dropna()
            c = hist[self.cash].dropna()
            n = min(len(s), len(c))
            if n < MIN_HIST:
                continue
            n = min(n, FAR)
            r_i = s.iloc[-1] / s.iloc[-n] - 1.0
            r_c = c.iloc[-1] / c.iloc[-n] - 1.0
            out[t] = r_i - r_c
        return pd.Series(out)

    def _monthly_weights(self, px):
        cols = self.basket + [self.cash]
        months = month_end(px[px.notna().any(axis=1)], "last").index
        B = pd.DataFrame(0.0, index=months, columns=cols)
        n_sig = 0
        for T in months:
            d = px.index[px.index <= T].max()
            hist = px.loc[:d]
            if len(hist) < MIN_HIST + 5:
                continue
            carry = self._carry(hist)
            if len(carry) == 0:
                continue
            n_sig += 1
            ranked = carry.sort_values(ascending=False)
            if len(ranked) >= N_LONG + N_SHORT:
                longs = ranked.head(N_LONG).index.tolist()
                shorts = ranked.tail(N_SHORT).index.tolist()
                for t in longs:
                    B.loc[T, t] = LEG_W
                for t in shorts:
                    B.loc[T, t] = -LEG_W
                B.loc[T, self.cash] = 1.0 - LEG_W * (len(longs) - len(shorts))
            else:
                # Fallback: too few names for a long-short book -> long top-2.
                longs = ranked.head(N_LONG).index.tolist()
                if longs:
                    w = 1.0 / len(longs)
                    for t in longs:
                        B.loc[T, t] = w
                else:
                    B.loc[T, self.cash] = 1.0
        self._diag["n_signals"] = n_sig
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


MODE_REGISTRY = {k: ConcealedCarry for k in MODE_PARAMS}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"ConcealedCarry": ["concealedcarry"]}


# ============================================================
# VALIDATION
# ============================================================
def main():
    rows = []
    for mode in MODE_PARAMS:
        print(f"\n--- {mode} ---", flush=True)
        try:
            a = ConcealedCarry.from_registry(mode)
            res = a.run()
            eq = res.equity_net
            cagr, sharpe, maxdd, years = sp.metrics(eq)
            to_yr = res.daily_turnover.sum() / years if years else 0.0
            print(
                f"  CAGR {cagr:7.2%}  Sharpe {sharpe:5.2f}  "
                f"MaxDD {maxdd:7.2%}  TO/yr {to_yr:5.1f}x  "
                f"({eq.index[0].date()} -> {eq.index[-1].date()})"
            )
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
                    "worst_dd_peak": str(p.date()),
                    "worst_dd_trough": str(t.date()),
                    "start": str(eq.index[0].date()),
                    "end": str(eq.index[-1].date()),
                }
            )
        except Exception as e:
            print(f"  FAIL: {type(e).__name__}: {e}")
            rows.append({"mode": mode, "CAGR": None, "error": str(e)})
    out = os.path.join(DATA, "concealedcarry_validation.csv")
    pd.DataFrame(rows).to_csv(out, index=False)
    print(f"\nwrote {out}")
    print(
        "Note: labeled reconstruction of Andrews et al. (2024); slope is a "
        "realized-term-premium ETF proxy, not per-country yield curves."
    )


if __name__ == "__main__":
    main()
