#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CARRY MOMENTUM (concept-level reconstruction).

SOURCE:
  - Source: "Carry Momentum" (2022), concept-level spec: momentum applied
    to CARRY itself — rank assets by their carry (not price momentum),
    long high-carry / short low-carry, with a momentum overlay on the
    carry signal.
  - URL: none (no exact-titled paper identified in the open literature).
  - Status: LABELED RECONSTRUCTION. The closest identified works are:
    (a) Hutchinson, Kyziropoulos, O'Brien, O'Reilly & Sharma (2022),
        "Are carry, momentum and value still there in currencies?",
        Int. Rev. of Financial Analysis 83 — covers carry + cross-sectional
        and time-series momentum in currencies (and finds the currency
        predictability largely faded post-publication);
    (b) the practitioner "carry momentum" signal enhancement (carry +
        3-month price-momentum overlay: assets with positive carry AND
        positive momentum are the highest-Sharpe bucket; positive carry
        with negative momentum is the crash-avoidance filter).
    Neither is the cited 2022 "Carry Momentum" paper's exact rule set,
    so nothing here may be attributed to it. Thresholds, windows and the
    delta-carry gate below are OUR spec.
  - What we implemented: a pooled cross-asset long/short rank on ETF-price
    carry proxies, with the momentum overlay applied to the CARRY SIGNAL
    ITSELF (3-month change in carry must agree with the rank side).
  - Validation: no published figures to validate against (concept-level).
    Measured 2026-10-13: carrymom2 1.22% CAGR / 0.15 Sharpe / -37.74%
    MaxDD (2007-06-01 -> 2026-10-13, next-close, 2bps half-turnover).
  - 2026-10-13: built as a labeled reconstruction at the build spec's
    direction.

DIFFERENTIATION vs the repo's existing carry strategies:
  - strategy_carry.py (Koijen et al. 2018, labeled reconstruction):
    long-only legs, each ranked WITHIN its asset class (equity/bond/FX),
    composite = 1/3 each. No momentum overlay, no short leg.
  - strategy_comcarry.py: commodity-only term-structure-momentum proxy
    (basis = r63 - r252/4), XS long-only / XS long-short / regime modes.
    Ranks on the basis proxy level only — no delta-carry overlay, and no
    cross-asset pooling.
  - THIS file: pooled CROSS-ASSET long/short on carry z-scores
    (commodities + currencies + bonds ranked together), with the momentum
    overlay applied to the carry signal itself (delta-carry gate), not to
    prices. The differentiator is the construction, not the proxies —
    the carry proxies are deliberately re-used from strategy_carry /
    strategy_comcarry and labeled as such (see ASSUMPTIONS).

RULES (mode: carrymom2):
  Universe (ETF-price proxies, PIT phased-in by actual listing date):
    commodities: DBC, GSG, USO, DBA, DBB, GLD, SLV
    currencies:  FXE, FXY, FXA, FXC, FXB
    bonds:       TLT, IEF, AGG, SHY
    cash:        BIL
  At each month-end T (all quantities use prices <= T, no lookahead):
    1. Carry proxy per asset (ETF-price proxies, labeled):
         commodities: basis_i = ret_63d(i) - ret_252d(i)/4
                      (term-structure signature; same family as comcarry)
         currencies:  carry_i = ret_63d(i)
                      (rate-differential proxy; same as strategy_carry A3)
         bonds:       carry_i = ret_252d(i) - ret_252d(SHY)
                      (term-premium proxy; same as strategy_carry bond leg)
    2. Cross-asset z-score within class:
         z_i = (carry_i - mean_class) / std_class
       (pools classes with different carry units; classes with std ~ 0
       are dropped for that month).
    3. Rank by z. Long candidates = top-3 z; short candidates = bottom-3 z.
    4. MOMENTUM OVERLAY ON THE CARRY SIGNAL: delta_carry_i =
       carry_i(T) - carry_i(T - 63d). Long gate: delta_carry_i >= 0
       (carry must be stable or improving — no catching a carry that is
       being repriced away); short gate: delta_carry_i <= 0. Assets failing
       the gate are excluded for the month.
    5. Weights: longs share +0.5 gross equally; shorts share -0.5 gross
       equally (dollar-neutral). If EITHER leg is empty after the gate,
       the whole month goes to BIL (stand aside — the overlay vetoed the
       book). No short rebate (shared engine convention).
  Monthly month-end signals; execution via stock_pit.execute_next_open
  with opens := closes (ETF panel has no opens), i.e. next-close execution
  under Convention A (signals are NOT pre-shifted inside).

ASSUMPTIONS (flagged):
  - A1: ETF-price carry proxies stand in for futures-curve / rate carry.
    For commodities this is the comcarry basis proxy; for FX the 3m
    return embeds spot moves, not just the rate differential; for bonds
    the 12m return differential embeds price moves, not just coupon.
  - A2: z-scoring within class assumes carry is comparable across classes
    only in standardized units — a strong assumption in stress when
    class volatilities spike.
  - A3: delta-carry gate thresholds (0) and top/bottom-3, 63d delta
    window are OUR spec, not from any paper.
  - A4: long-short is dollar-neutral; the shared engine gives no short
    rebate and charges 2bps half-turnover.

ALGORITHM INTUITION:
  Carry persists, but it also reprices: a high-carry asset whose carry is
  collapsing (rate cut priced in, curve flipping to contango) is a yield
  trap, and a deeply negative-carry asset whose carry is recovering is a
  short about to squeeze. Ranking on the carry LEVEL captures the premium;
  gating on the carry's 3-month CHANGE (momentum applied to carry itself)
  filters out the legs that are being repriced against you. The cross-asset
  pool lets the book rotate toward whichever complex is currently paying
  the most carry — energy backwardation, EM-rate differentials, or a
  steep Treasury curve — instead of being stuck inside one asset class.

WHEN IT WORKS:
  Persistent carry regimes with slow repricing: 2021-2022 commodity
  backwardation, mid-2000s FX carry, steep-curve years. The long-short
  book also works when carry disperses across complexes (one backwardated,
  one contangoed).

WHEN IT DOESN'T:
  Carry unwinds (2008, Mar 2020): the delta-carry gate stands the book
  down to cash, but only after the month the unwind starts — the gate is
  backward-looking and whipsaws when carry flips sign repeatedly. FX legs
  suffer when spot crashes overwhelm the rate differential (the proxy
  can't separate the two). Prolonged low-dispersion regimes leave both
  legs thin and the book mostly in BIL, earning nothing.

PAPER-UNIQUE ITEMS:
  - Pooled cross-asset z-score rank on carry (top-3 long / bottom-3 short,
    +/-0.5 gross) — our spec.
  - delta-carry gate: 3m change in the carry signal must agree with the
    rank side (>= 0 for longs, <= 0 for shorts); vetoed month -> 100% BIL.
  - Carry proxies re-used from strategy_carry / strategy_comcarry (labeled
    above); the novelty is the pooled long-short construction + carry-
    signal momentum overlay.
  - Next-close execution via opens:=closes through the shared engine.

DRAWDOWN ANATOMY (observed, validation run 2026-10-13,
2007-06-01 -> 2026-10-13, next-close, 2bps):
  - Episode: peak 2009-08-24 -> trough 2022-02-09, -37.74%,
    recovered 2026-03-20 (12.5 years underwater). Cause: secular
    commodity bear market + repeated carry unwinds (2014-16 oil collapse,
    2020) inside a dollar-neutral book with no absolute regime filter.
    Mechanism: the delta-carry gate vetoed only 7% of months, so the book
    stayed invested through persistent contango / low-dispersion regimes
    where relative carry cannot overcome an absolute bear market — both
    legs bled slowly for a decade. Lesson: momentum-on-carry improves
    leg selection but does not replace a regime filter; relative edges
    need an outright stand-aside rule to survive super-cycle downturns.
    [observed]
  - Episode: peak 2008-01-02 -> trough 2008-04-25, -12%,
    recovered 2008-09-16. Cause: GFC carry unwind — high-carry FX and
    commodity legs collapsed as spreads blew out. Mechanism: the
    delta-carry gate is backward-looking (3m change); it kept the book
    long into the first months of the unwind. Lesson: the overlay gates
    slow repricing, not crashes. [observed]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "carrymom2")
  - Full library run: data/final_summary_report.csv
  - Strategy-specific: data/carrymom2_validation.csv (written by __main__)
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
    "yahoo": [
        "AGG",
        "BIL",
        "DBA",
        "DBB",
        "DBC",
        "FXA",
        "FXB",
        "FXC",
        "FXE",
        "FXY",
        "GLD",
        "GSG",
        "IEF",
        "SHY",
        "SLV",
        "TLT",
        "USO",
    ],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["carrymom2_validation.csv", "taa_prices.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
TAA_PRICES = os.path.join(DATA, "taa_prices.csv")

COMMODITIES = ["DBC", "GSG", "USO", "DBA", "DBB", "GLD", "SLV"]
CURRENCIES = ["FXE", "FXY", "FXA", "FXC", "FXB"]
BONDS = ["TLT", "IEF", "AGG", "SHY"]
CASH = "BIL"

NEAR = 63  # trading days (~3m) for near-leg / delta window
FAR = 252  # trading days (~12m) for trend leg
MIN_HIST = FAR + 2 * NEAR + 10  # need carry + delta-carry history
TOP_N = 3  # names per leg
LEG_GROSS = 0.5  # gross exposure per leg (dollar-neutral book)

MODE_PARAMS = {
    "carrymom2": {
        "label": "Carry momentum: pooled cross-asset long/short carry rank with delta-carry momentum overlay",
        "style": "carrymom2",
        "tickers": {"cash": CASH, "commodities": COMMODITIES, "currencies": CURRENCIES, "bonds": BONDS},
        "citation": (
            "Concept-level 'Carry Momentum' (2022): momentum applied to "
            "carry itself — rank assets by carry, long high / short low, "
            "momentum overlay on the carry signal. LABELED RECONSTRUCTION; "
            "no exact-titled paper identified; thresholds are our spec. "
            "Closest identified works: Hutchinson et al. (2022) IRFA 83 "
            "(carry+momentum in currencies) and the carry+3m-momentum "
            "signal-enhancement literature."
        ),
    },
}
MODE_REGISTRY = {k: None for k in MODE_PARAMS}  # filled after class def


class CarryMom2(Algo):
    """Pooled cross-asset carry rank with delta-carry momentum overlay."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "CarryMom2":
        key = mode.lower()
        if key not in MODE_PARAMS:
            raise ValueError(f"Unknown carrymom2 mode: {mode}")
        cfg = MODE_PARAMS[key].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return CarryMom2(mode=key, tickers=tickers, **kwargs)

    def __init__(self, mode="carrymom2", gamma=GAMMA, tickers=None, **kwargs):
        super().__init__(min_history_months=16, **kwargs)
        self.mode = mode
        self.gamma = float(gamma)
        self.tickers = dict(tickers or MODE_PARAMS[mode]["tickers"])
        self.cash = self.tickers["cash"]
        self.classes = {k: list(v) for k, v in self.tickers.items() if k != "cash"}
        self.all_assets = sorted({t for ts in self.classes.values() for t in ts})
        self._diag = {}

    # --------------------------------------------------------
    # CARRY PROXIES (all PIT: history strictly <= month-end T)
    # --------------------------------------------------------
    def _carry_panel(self, hist: pd.DataFrame):
        """carry and 3m-delta-carry per asset, given history <= T."""
        carry = {}
        for cls, names in self.classes.items():
            for t in names:
                s = hist[t].dropna()
                if len(s) < MIN_HIST:
                    continue
                p0 = s.iloc[-1]
                if cls == "commodities":
                    r_near = p0 / s.iloc[-1 - NEAR] - 1.0
                    r_far = p0 / s.iloc[-1 - FAR] - 1.0
                    c = r_near - r_far / 4.0
                elif cls == "currencies":
                    c = p0 / s.iloc[-1 - NEAR] - 1.0
                else:  # bonds: 12m excess over SHY
                    shy = hist["SHY"].dropna()
                    if len(shy) < MIN_HIST:
                        continue
                    c = (p0 / s.iloc[-1 - FAR] - 1.0) - (shy.iloc[-1] / shy.iloc[-1 - FAR] - 1.0)
                # delta-carry: change in carry over the last NEAR days
                # (recompute the same proxy NEAR days ago, strictly PIT)
                s_lag = s.iloc[:-NEAR]
                if len(s_lag) < MIN_HIST:
                    continue
                p0l = s_lag.iloc[-1]
                if cls == "commodities":
                    cl = (p0l / s_lag.iloc[-1 - NEAR] - 1.0) - (p0l / s_lag.iloc[-1 - FAR] - 1.0) / 4.0
                elif cls == "currencies":
                    cl = p0l / s_lag.iloc[-1 - NEAR] - 1.0
                else:
                    shl = shy.iloc[:-NEAR]
                    cl = (p0l / s_lag.iloc[-1 - FAR] - 1.0) - (shl.iloc[-1] / shl.iloc[-1 - FAR] - 1.0)
                carry[t] = (float(c), float(cl), cls)
        return carry

    def _monthly_weights(self, px: pd.DataFrame):
        cols = self.all_assets + [self.cash]
        months = month_end(px[px.notna().any(axis=1)], "last").index
        B = pd.DataFrame(0.0, index=months, columns=cols)
        n_veto, n_sig = 0, 0
        spreads = []
        bil_px = px[self.cash]
        for T in months:
            d = px.index[px.index <= T].max()
            hist = px.loc[:d]
            panel = self._carry_panel(hist)
            if len(panel) < 2 * TOP_N:
                # Pre-history: leave the row all-zero (deliberate cash;
                # the engine trims the leading pre-signal period) rather
                # than parking in BIL before BIL itself is listed, which
                # would fake a flat traded history back to 1980.
                if np.isfinite(bil_px.loc[d]):
                    B.loc[T, self.cash] = 1.0
                continue
            # z-score carry within class, pool across classes
            zs, dcs = {}, {}
            for _cls, names in self.classes.items():
                vals = {t: panel[t][0] for t in names if t in panel}
                if len(vals) < 2:
                    continue
                v = pd.Series(vals)
                sd = v.std()
                if not np.isfinite(sd) or sd < 1e-12:
                    continue
                for t in v.index:
                    zs[t] = (v[t] - v.mean()) / sd
                    dcs[t] = panel[t][1]  # delta-carry (lagged level)
            if len(zs) < 2 * TOP_N:
                if np.isfinite(bil_px.loc[d]):
                    B.loc[T, self.cash] = 1.0
                continue
            z = pd.Series(zs).sort_values(ascending=False)
            dc = pd.Series({t: panel[t][0] - dcs[t] for t in z.index})
            longs = [t for t in z.head(TOP_N).index if dc[t] >= 0]
            shorts = [t for t in z.tail(TOP_N).index if dc[t] <= 0]
            n_sig += 1
            spreads.append(float(z.head(TOP_N).mean() - z.tail(TOP_N).mean()))
            if not longs or not shorts:
                # delta-carry overlay vetoed a leg -> stand aside
                n_veto += 1
                B.loc[T, self.cash] = 1.0
                continue
            for t in longs:
                B.loc[T, t] = LEG_GROSS / len(longs)
            for t in shorts:
                B.loc[T, t] = -LEG_GROSS / len(shorts)
        self._diag["n_signals"] = n_sig
        self._diag["veto_frac"] = n_veto / n_sig if n_sig else np.nan
        self._diag["mean_carry_spread_z"] = float(np.mean(spreads)) if spreads else np.nan
        return B

    def run(self, S=None, n_jobs=1, log_progress=True):
        px = pd.read_csv(TAA_PRICES, index_col=0, parse_dates=True)[self.all_assets + [self.cash]]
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


MODE_REGISTRY = {k: CarryMom2 for k in MODE_PARAMS}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"CarryMom2": ["carrymom2"]}


# ============================================================
# VALIDATION
# ============================================================
def main():
    rows = []
    for mode in MODE_PARAMS:
        print(f"\n--- {mode} ---", flush=True)
        try:
            a = CarryMom2.from_registry(mode)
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
            print(
                f"  veto months (delta-carry gate): "
                f"{d.get('veto_frac', float('nan')):.1%} of "
                f"{d.get('n_signals', 0)} signals; "
                f"mean carry spread {d.get('mean_carry_spread_z', float('nan')):.2f} z"
            )
            rows.append(
                {
                    "mode": mode,
                    "CAGR": round(cagr, 4),
                    "Sharpe": round(sharpe, 4),
                    "MaxDD": round(maxdd, 4),
                    "turnover_yr": round(to_yr, 2),
                    "years": round(years, 2),
                    "veto_frac": round(d.get("veto_frac", float("nan")), 3),
                    "mean_carry_spread_z": round(d.get("mean_carry_spread_z", float("nan")), 3),
                    "start": str(eq.index[0].date()),
                    "end": str(eq.index[-1].date()),
                }
            )
        except Exception as e:
            print(f"  FAIL: {type(e).__name__}: {e}")
            rows.append({"mode": mode, "CAGR": None, "error": str(e)})
    out = os.path.join(DATA, "carrymom2_validation.csv")
    pd.DataFrame(rows).to_csv(out, index=False)
    print(f"\nwrote {out}")
    print(
        "Note: labeled reconstruction of a concept-level spec; ETF-price "
        "carry proxies, no futures-curve data. No published figures to "
        "validate against."
    )


if __name__ == "__main__":
    main()
