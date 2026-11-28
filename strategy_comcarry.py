#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
COMMODITY CARRY / TERM-STRUCTURE MOMENTUM (ETF-PROXY IMPLEMENTATION).
=====================================================================
Academic carry (Koijen, Moskowitz, Pedersen & Vrugt 2018, RFS, "Carry";
Gorton & Rouwenhorst 2006; Fuertes, Miffre & Rallis 2010, JBF) is
defined on FUTURES CURVES: carry/roll yield = the return from rolling
exposure along the term structure (positive in backwardation, negative
in contango). The canonical implementation sorts commodities by roll
yield and goes long backwardated / short contangoed contracts.

DATA LIMITATION (honest, verified 2026-10-11):
  - No futures-curve data exists in this repo (data/ has ETF daily
    closes only).
  - The FMP connector's futures endpoints refused connection, so no
    live curve could be pulled.
  Therefore this file implements a LABELED ETF-PRICE PROXY of carry,
  not the papers' futures construction. Do not attribute its results
  to Koijen et al. / Gorton-Rouwenhorst.

THE PROXY (term-structure momentum):
  A futures-rolling ETF's price return = spot return + roll yield. The
  roll-yield component is persistent and shows up as the near-term price
  path outperforming its long-run trend when the curve is backwardated
  (positive roll accrues to the ETF) and underperforming in contango
  (roll bleed, e.g. USO's contango decay). We define, per ETF i at
  month-end T (all observable at T, no lookahead):

      basis_i(T) = ret_63d(i) − ret_252d(i)/4

  i.e. the 3-month return minus its pro-rata share of the 12-month
  return. Positive = near-term strength consistent with positive roll
  (backwardation signature); negative = contango signature. This is the
  ETF-price analogue of Fuertes et al.'s "term-structure momentum"
  (momentum in roll returns), and the regime version is the
  implementable form of "long GSG when the GSCI curve is in
  backwardation, else BIL".

MODES:
  - carry_xs_longonly : long the top-3 ETFs by basis (basis>0 only),
                        equal-weight; remainder/uninvested -> BIL.
  - carry_xs_longshort: long top-2 / short bottom-2 by basis,
                        dollar-neutral, ±0.25 each (gross 1.0).
                        Labeled: shorting commodity ETFs; the engine
                        gives no short rebate (documented assumption).
  - carry_regime     : broad carry regime — if the mean 3m basis across
                        the basket > 0 (backwardation regime), hold the
                        equal-weight 7-ETF basket; else 100% BIL.

UNIVERSE (all in data/taa_prices.csv daily closes):
  DBC, GSG, USO (broad/energy rolling-futures), DBA, DBB (ag/base
  metals), GLD, SLV (physical metals — near-zero roll, control leg),
  BIL (cash). The basket phases in as ETFs list (GLD 2004-11, DBC/GSG/
  USO 2006, DBA/DBB 2007-01); the backtest starts 2005-12-01 with the
  then-available subset (4-5 ETFs), full 7-ETF basket from 2008-01.
  Early-period rows use fewer names — labeled, not padded.

EXECUTION: monthly month-end signals; the ETF panel has no opens, so we
  reuse stock_pit.execute_next_open with opens := closes, which reduces
  exactly to next-close (T+1 close) execution with 2bps half-turnover
  cost. Signed weights supported (per-leg renormalization).

SOURCE (claims, not re-verified here):
  - Koijen et al. (2018, RFS): carry Sharpe ~1.2 pooled across asset
    classes; commodity carry a significant contributor.
  - Gorton & Rouwenhorst (2006): commodity futures 1959-2004 excess
    return ~10.8%/yr; roll yield drives cross-sectional differences.
  - Fuertes, Miffre & Rallis (2010, JBF): term-structure momentum
    (long backwardated / short contangoed on roll-return momentum) is
    significantly profitable.
  Our numbers are NOT comparable to these (different construction,
  different universe, ETF proxy) — they stand alone with the caveats
  above.

ALGORITHM INTUITION:
  Futures curves mean-revert in shape but trend in level: energy curves
  spend years in contango (storage economics) then flip to backwardation
  in shortages. A rolling ETF bleeds in contango and earns in
  backwardation, and that bleed/earn is the most persistent component of
  its return — more persistent than spot momentum (Gorton-Rouwenhorst).
  Ranking ETFs by the near-term-vs-trend basis proxy tilts the book
  toward whatever the curve is currently paying you to hold, and the
  regime mode steps aside to T-bills when the whole complex is in
  contango (the 2015-2019 oil-contango years being the textbook case).

WHEN IT WORKS:
  Curve-shape regimes with persistence: prolonged backwardation in
  energy (2021-2022) or metals; the XS mode additionally works when
  curve shapes disperse across sectors (energy backwardated while ag
  is contangoed).

WHEN IT DOESN'T:
  Spot-driven crashes where curve shape is irrelevant (Mar 2020:
  everything falls regardless of roll); whipsawing curve flips around
  OPEC decisions; the long-short mode suffers when the whole complex
  trends one way on spot (the short leg has no roll edge to offset
  spot beta). The proxy also misfires when a 3m spot spike (not roll)
  drives the basis positive.

PAPER-UNIQUE ITEMS:
  - basis_i = ret_63d − ret_252d/4 measured on month-end closes.
  - XS ranks the 7-ETF basket monthly; regime uses the cross-sectional
    mean basis.
  - GLD/SLV included as physical (roll-free) control legs.
  - Next-close execution via opens:=closes through the shared engine.

DRAWDOWN ANATOMY (observed, validation run 2026-10-11, 2005-12->2026-10):
  - Episode: Apr 2011 - Mar 2020 commodity bear market. XS long-only
    MaxDD -56.9% (peak 2011-04-08, trough 2020-03-19). Cause: secular
    commodity bear (spot collapse + persistent contango bleed);
    backwardation-regime months were only ~52% of the sample, so the
    long book spent years holding bleeding carry.
    Mechanism: the 3m basis proxy kept finding "least-bad" longs in a
    complex where the whole curve was in contango — relative carry
    cannot save an absolute bear market. Lesson: carry is a relative
    edge; it needs the regime mode (or an outright short) to survive
    a commodity super-cycle downturn. [observed]
  - Episode: Feb 2009 - Oct 2014. XS long-short MaxDD -52.3% (peak
    2009-02-18, trough 2014-10-20). Cause: the short-contango leg got
    run over by the 2009-2011 commodity rebound; shorts in a
    spot-driven bull market overwhelm roll yield. [observed]
  - The carry_regime mode sidestepped the worst: -36.2% MaxDD (trough
    2015-11-30), sitting in BIL through the deepest contango years.
    [observed]

VALIDATION (measured 2026-10-11, 2005-12-01->2026-10-11, next-close,
2bps):
  - carry_xs_longonly  10.34% CAGR / 0.53 Sharpe / -56.89% MaxDD
  - carry_xs_longshort  0.98% / 0.12 / -52.33% (documented weak/negative)
  - carry_regime        6.26% / 0.48 / -36.24%
  Mean 3m basis proxy over the sample: negative for 6 of 7 ETFs
  (DBA -0.10%, DBB -0.11%, DBC -0.12%, GLD -0.29%, GSG -0.07%,
  SLV -0.44%; USO +0.18%) — consistent with average contango bleed.
  These are NOT the papers' futures-carry numbers (different
  construction, ETF proxy); they stand alone with the caveats above.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "comcarry")
  - Full library run: data/final_summary_report.csv
  - Strategy-specific: data/comcarry_validation.csv (written by __main__)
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

# Explicit data sources: only yahoo/fmp names reach the price loader.
DATA_SOURCES = {
    "yahoo": ["DBC", "GSG", "USO", "DBA", "DBB", "GLD", "SLV", "BIL"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["taa_prices.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
TAA_PRICES = os.path.join(DATA, "taa_prices.csv")

BASKET = ["DBC", "GSG", "USO", "DBA", "DBB", "GLD", "SLV"]
CASH = "BIL"
NEAR = 63  # trading days (~3m) for the near leg of the basis proxy
FAR = 252  # trading days (~12m) for the trend leg
TOP_N = 3  # longs in the XS long-only mode
LS_N = 2  # names per leg in the XS long-short mode

MODE_PARAMS = {
    "carry_xs_longonly": {"style": "xs_longonly", "tickers": {"cash": CASH, "basket": BASKET}},
    "carry_xs_longshort": {"style": "xs_longshort", "tickers": {"cash": CASH, "basket": BASKET}},
    "carry_regime": {"style": "regime", "tickers": {"cash": CASH, "basket": BASKET}},
}
MODE_REGISTRY = {k: None for k in MODE_PARAMS}  # filled after class def


# ============================================================
# STRATEGY
# ============================================================
class ComCarry(Algo):
    """Commodity carry via ETF term-structure-momentum proxy."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "ComCarry":
        key = mode.lower()
        if key not in MODE_PARAMS:
            raise ValueError(f"Unknown comcarry mode: {mode}")
        cfg = MODE_PARAMS[key].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return ComCarry(mode=key, style=cfg["style"], tickers=tickers, **kwargs)

    def __init__(self, mode="carry_regime", style="regime", gamma=GAMMA, tickers=None, **kwargs):
        super().__init__(min_history_months=14, **kwargs)
        self.mode = mode
        self.style = style
        self.gamma = float(gamma)
        self.tickers = dict(tickers or {"cash": CASH, "basket": BASKET})
        self.basket = list(self.tickers["basket"])
        self.cash = self.tickers["cash"]
        self._diag = {}

    def _monthly_weights(self, px, trading_days=None):
        cols = self.basket + [self.cash]
        # Last tradable day of each calendar month (NOT the calendar
        # month-end label: on weekend/holiday month-ends a calendar label
        # delays runner signal application by one trading day). trading_days
        # must come from the non-ffilled panel — after ffill, weekend rows
        # carry Friday's values and look tradable.
        td = px.index if trading_days is None else trading_days
        months = pd.DatetimeIndex(td.to_series().groupby(td.to_period("M")).tail(1).index)
        B = pd.DataFrame(0.0, index=months, columns=cols)
        # T is already the last trading day of the month
        rets = {}
        for T in months:
            d = T
            hist = px.loc[:d]
            if len(hist) < FAR + 5:
                continue
            p0 = hist.iloc[-1]
            p_near = hist.iloc[-1 - NEAR]
            p_far = hist.iloc[-1 - FAR]
            r_near = p0 / p_near - 1.0
            r_far = p0 / p_far - 1.0
            basis = (r_near - r_far / 4.0).dropna()
            basis = basis[[c for c in self.basket if c in basis.index]]
            if len(basis) == 0:
                continue
            rets[T] = basis
            if self.style == "xs_longonly":
                ranked = basis.sort_values(ascending=False)
                longs = [t for t in ranked.head(TOP_N).index if ranked[t] > 0]
                if longs:
                    w = 1.0 / len(longs)
                    for t in longs:
                        B.loc[T, t] = w
                    B.loc[T, self.cash] = 1.0 - w * len(longs)
                else:
                    B.loc[T, self.cash] = 1.0
            elif self.style == "xs_longshort":
                if len(basis) >= 2 * LS_N:
                    ranked = basis.sort_values(ascending=False)
                    longs = ranked.head(LS_N).index.tolist()
                    shorts = ranked.tail(LS_N).index.tolist()
                    for t in longs:
                        B.loc[T, t] = 0.5 / len(longs)
                    for t in shorts:
                        B.loc[T, t] = -0.5 / len(shorts)
                else:
                    B.loc[T, self.cash] = 1.0
            else:  # regime
                if basis.mean() > 0:
                    w = 1.0 / len(basis)
                    for t in basis.index:
                        B.loc[T, t] = w
                else:
                    B.loc[T, self.cash] = 1.0
        self._diag["n_signals"] = len(rets)
        if rets:
            allb = pd.DataFrame(rets).T
            self._diag["mean_basis"] = allb.mean().to_dict()
            self._diag["frac_backwardated"] = float((allb.mean(axis=1) > 0).mean())
        return B

    def run(self, S=None, n_jobs=1, log_progress=True):
        px = pd.read_csv(TAA_PRICES, index_col=0, parse_dates=True)[self.basket + [self.cash]]
        px = px.astype(float).sort_index()
        # Trading days BEFORE ffill: weekend/holiday rows are NaN here for
        # the whole basket+cash slice, and become ffill artifacts after.
        trading_days = px[px.notna().any(axis=1)].index
        px = px.ffill()
        B_m = self._monthly_weights(px, trading_days=trading_days)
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


MODE_REGISTRY = {k: ComCarry for k in MODE_PARAMS}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"ComCarry": ["carry_xs_longonly", "carry_xs_longshort", "carry_regime"]}


# ============================================================
# VALIDATION
# ============================================================
def main():
    rows = []
    for mode in MODE_PARAMS:
        print(f"\n--- {mode} ---", flush=True)
        try:
            a = ComCarry.from_registry(mode)
            res = a.run()
            eq = res.equity_net
            cagr, sharpe, maxdd, years = sp.metrics(eq)
            to_yr = res.daily_turnover.sum() / years if years else 0.0
            d = a._diag
            print(
                f"  CAGR {cagr:7.2%}  Sharpe {sharpe:5.2f}  "
                f"MaxDD {maxdd:7.2%}  TO/yr {to_yr:5.1f}x  "
                f"({eq.index[0].date()} -> {eq.index[-1].date()})"
            )
            mb = d.get("mean_basis", {})
            if mb:
                print("  mean 3m basis proxy: " + " ".join(f"{k}={v:+.2%}" for k, v in mb.items()))
                print(f"  backwardation-regime months: {d.get('frac_backwardated', float('nan')):.1%}")
            rows.append(
                {
                    "mode": mode,
                    "CAGR": round(cagr, 4),
                    "Sharpe": round(sharpe, 4),
                    "MaxDD": round(maxdd, 4),
                    "turnover_yr": round(to_yr, 2),
                    "years": round(years, 2),
                    "frac_backwardated": round(d.get("frac_backwardated", float("nan")), 3),
                    "start": str(eq.index[0].date()),
                    "end": str(eq.index[-1].date()),
                }
            )
        except Exception as e:
            print(f"  FAIL: {type(e).__name__}: {e}")
            rows.append({"mode": mode, "CAGR": None, "error": str(e)})
    out = os.path.join(DATA, "comcarry_validation.csv")
    pd.DataFrame(rows).to_csv(out, index=False)
    print(f"\nwrote {out}")
    print(
        "Note: ETF-price proxy of futures carry (no curve data available); "
        "results are NOT the papers' futures-carry numbers."
    )


if __name__ == "__main__":
    main()
