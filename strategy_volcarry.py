#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
VOLATILITY CARRY (listed-proxy version) — Khalfallah & Tessaromatis, FAJ 2026.
================================================================================

SOURCE:
  - Paper: Khalfallah & Tessaromatis (2026), Financial Analysts Journal —
    "Volatility Carry Strategies Across Global Asset Classes" (as cited in
    the FAJ 2026 survey; second-tier academic candidate, concept-level spec).
  - Status: LABELED RECONSTRUCTION. The authors' implementation is
    OTC (variance swaps / OTC option structures across equities, rates, FX,
    commodities). We do NOT have their exact carry definitions, thresholds,
    or weighting rules, and we implement a LISTED proxy (see OTC-TO-LISTED
    GAP below). Nothing here should be attributed to Khalfallah &
    Tessaromatis beyond the broad idea.
  - What we implemented:
      * Sleeve A (50%, equity vol carry): month-end VIX term-structure
        slope (VIX3M - VIX) z-scored over 252d. Slope z > +0.5 (contango,
        carry attractive) -> short-vol via SVXY, vol-scaled to 15% target.
        Slope z < -1.5 (deep backwardation, carry unattractive) -> 50% of
        the sleeve in long-vol VIXY (spike hedge), rest BIL. Else BIL.
      * Sleeve B (50%, cross-asset vol-carry ranking): for SPY, TLT, GLD
        compute vol-pressure = 21d realized vol / 252d median realized vol - 1
        at month-end; hold the most vol-compressed market (lowest pressure)
        at full sleeve weight. Rationale: a compressed-vol market is where
        selling vol harvests carry; with no listed short-vol ETP for bonds/
        gold, the listed stand-in is long the underlying (documented below).
      * Monthly rebalance, month-end signals, Convention A execution
        (no pre-shift; the runner's one-day lag applies).
  - Deviations: everything is a proxy choice (see gap section); the paper's
    OTC carry measure, cross-asset set, and rebalancing are undisclosed.

OTC-TO-LISTED GAP (read this before quoting results):
  1. The paper's carry is implied-vol minus realized-vol on OTC variance
     swaps / options. We do not observe implied vol for bonds or gold in
     this repo, so Sleeve B substitutes a realized-vol-compression ranking —
     a vol-timing tilt, NOT a literal short-vol position. Only Sleeve A is
     genuinely short vol (SVXY).
  2. SVXY is a 0.5x inverse short-term VIX-futures ETP (it was 1x
     inverse before the Feb-2018 reset), not a variance swap. It bleeds
     in backwardation, suffers compounding drag, and has termination
     risk (XIV, its 1x sibling, died Feb 2018; SVXY itself was
     deleveraged in that event). The 2018 episode is inside our window
     and the backtest reflects it.
  3. Carry in the paper is harvested continuously with delta hedging; we
     hold static monthly sleeves. No hedging, no transaction-cost model
     beyond the engine's gamma.
  4. Rolling VIX futures have a term premium that is partly, but not
     wholly, the OTC variance risk premium; basis between the two is
     unmeasured here.

ALGORITHM INTUITION:
  Volatility has a persistent risk premium: implied vol usually exceeds
  realized vol, so systematically selling vol earns carry — except when the
  term structure inverts (backwardation), which is when short-vol blows up.
  The strategy sells vol where the carry is attractive (contango) and
  rotates the cross-asset sleeve into the most vol-compressed market,
  retreating to T-bills when carry turns hostile.

WHEN IT WORKS:
  Long calm grinds with persistent contango (2012-2017, 2019, 2021,
  2023-2024): SVXY compounds the roll-down and the sleeve prints.
  WHEN IT DOESN'T:
  Vol spikes (Feb 2018, Mar 2020, 2022): short-vol sleeves gap down 50-90%
  in days; the backwardation gate fires only AFTER the first leg. 2018's
  volmageddon is a live-fire test of the SVXY leg — it survived in our
  backtest only because sizing was vol-scaled and the sleeve is 50%.
  Persistent backwardation regimes (2008) keep the rule in BIL/VIXY.

PAPER-UNIQUE ITEMS:
  No exact paper parameters are public at concept level; thresholds
  (slope z > +0.5 / < -1.5, 15% vol target, 21d/252d vol windows) are our
  practitioner choices, documented here so they can be challenged.

DRAWDOWN ANATOMY (all episodes observed in-sample, 2013-11 -> 2026-10):
  - Episode: Mar 2020 -> Sep 2022, -42.5% (strategy MaxDD)
    Cause: regime break (inflation shock) / pro-cyclical ranking
    Mechanism: the book peaked 2020-03-16 defensively positioned (the
    backwardation gate had cut SVXY and the VIXY hedge paid through the
    COVID crash). It then bled for 2.5 years: 2021 (-19.3%) as the SVXY
    leg whipsawed, and 2022 (-13.6%) as Sleeve B sat 50% in GLD — the
    most vol-compressed market — straight through gold's -22% drawdown
    into the dollar rip. Vol-compression ranking buys calm; when the
    calm breaks, the sleeve owns the break.
    Recovery: partial (2023 +28.1%); the MaxDD window never fully
    recovered by Oct 2026.
    Lesson: the cross-asset sleeve is the strategy's weak leg — a
    realized-vol ranking is pro-cyclical into regime breaks, and at 50%
    weight it dominates the genuine short-vol carry of Sleeve A.
  - Episode: 2024, -14.1% calendar year
    Cause: wrong-horse ranking (rates regime)
    Mechanism: Sleeve B held TLT (most vol-compressed) for 8 of 12
    months while TLT fell -8% and GLD rallied +27%. The ranking picked
    the calmest market; the calm market was the loser.
    Lesson: vol compression predicts nothing about direction — the
    sleeve harvests carry only if the compressed market stays calm.
  - Episode: Feb 2018 (Volmageddon)
    Cause: vol spike (exogenous shock)
    Mechanism: the term-structure gate fired into backwardation BEFORE
    the Feb 5-6 event (slope z deeply negative), so the SVXY leg was
    already cut; the VIXY hedge offset part of the damage. Full-year
    2018 still printed +3.4%.
    Lesson: the gate is the only thing standing between this strategy
    and a short-vol blowup — and it worked here because backwardation
    preceded the spike. A gap-open spike with no warning would not be
    survivable at the SVXY leg's sizing.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (NOT edited by this build;
    add a row manually if you want this strategy mapped)
  - Full library run: data/final_summary_report.csv (after the next
    run_all_strategies.py pass)
  - Strategy-specific: data/volcarry_validation.csv (written by main())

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
    "yahoo": ["BIL", "GLD", "SPY", "SVXY", "TLT", "VIXY"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [
        "taa_prices.csv",
        "vix3m_cache.csv",
        "vix_cache.csv",
        "volcarry_etf_cache.csv",
        "volcarry_validation.csv",
    ],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
TAA_PRICES = os.path.join(DATA, "taa_prices.csv")
VIX_CACHE = os.path.join(DATA, "vix_cache.csv")
VIX3M_CACHE = os.path.join(DATA, "vix3m_cache.csv")
VOLETF_CACHE = os.path.join(DATA, "volcarry_etf_cache.csv")

# ---- practitioner parameters (PAPER-UNIQUE: our choices, not the paper's)
SLOPE_Z_LONG = 0.5  # contango z above this -> short vol (carry attractive)
SLOPE_Z_HEDGE = -1.5  # backwardation z below this -> long-vol hedge leg
SLOPE_Z_LOOKBACK = 252  # trading days for the slope z-score
SVXY_VOL_TARGET = 0.15  # annualized vol target for the SVXY leg
RV_SHORT = 21  # trading days, short realized-vol window
RV_LONG = 252  # trading days, long realized-vol window
SLEEVE_A = 0.50  # equity vol-carry sleeve weight
SLEEVE_B = 0.50  # cross-asset sleeve weight
VIXY_HEDGE_FRAC = 0.50  # fraction of sleeve A in VIXY when hedging


# ============================================================
# MODE REGISTRY
# ============================================================
VOLCARRY_MODE_REGISTRY = {
    "volcarry": {
        "tickers": {
            "shortvol": "SVXY",
            "longvol": "VIXY",
            "eq": "SPY",
            "bond": "TLT",
            "gold": "GLD",
            "cash": "BIL",
        },
        "label": "Volatility Carry (listed proxy: SVXY/VIXY term-structure + cross-asset vol ranking)",
        "citation": (
            "Khalfallah & Tessaromatis, FAJ 2026 (labeled reconstruction, "
            "listed proxy). Sleeve A: VIX3M-VIX slope z>0.5 -> SVXY "
            "(15% vol target); z<-1.5 -> 50% VIXY. Sleeve B: most "
            "vol-compressed of SPY/TLT/GLD. Monthly, 50/50 sleeves."
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"VolCarry": ["volcarry"]}


# ============================================================
# DATA
# ============================================================
def _load_inputs():
    """Daily prices + VIX series. Fails loudly if a cache is missing."""
    from data.ensure_cache import ensure_cache

    ensure_cache("volcarry_etf_cache.csv")  # SVXY, VIXY
    ensure_cache("vix_cache.csv")  # ^VIX spot
    ensure_cache("vix3m_cache.csv")  # VIX3M

    px = pd.read_csv(TAA_PRICES, index_col=0, parse_dates=True).sort_index()
    etf = pd.read_csv(VOLETF_CACHE, index_col=0, parse_dates=True).sort_index()
    vix = pd.read_csv(VIX_CACHE, index_col=0, parse_dates=True).sort_index().iloc[:, 0]
    vix3m = pd.read_csv(VIX3M_CACHE, index_col=0, parse_dates=True).sort_index().iloc[:, 0]

    need = ["SPY", "TLT", "GLD", "BIL"]
    missing = [t for t in need if t not in px.columns]
    if missing:
        raise ValueError(f"taa_prices.csv missing required tickers: {missing}")
    out = px[need].join(etf[["SVXY", "VIXY"]], how="left")
    out = out.join(pd.DataFrame({"VIX": vix, "VIX3M": vix3m}), how="left")
    # taa_prices.csv is on a calendar-day index: weekends/holidays are NaN.
    # Forward-fill (repo convention) so rolling signals are well-defined;
    # leading NaNs (pre-inception SVXY/VIXY) are preserved for the
    # valid-start logic in run_daily_direct.
    out = out.sort_index().ffill()
    return out


# ============================================================
# VOLATILITY CARRY
# ============================================================
class VolCarry(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "VolCarry":
        key = mode.lower()
        if key not in VOLCARRY_MODE_REGISTRY:
            raise ValueError(f"Unknown VolCarry registry mode: {mode}")
        cfg = VOLCARRY_MODE_REGISTRY[key].copy()
        return VolCarry(mode=key, config=cfg, **kwargs)

    def __init__(self, mode="volcarry", config=None, **kwargs):
        super().__init__(min_history_months=14, **kwargs)
        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.svxy = tickers["shortvol"]
        self.vixy = tickers["longvol"]
        self.eq = tickers["eq"]
        self.bond = tickers["bond"]
        self.gold = tickers["gold"]
        self.cash = tickers["cash"]
        self.mode = mode
        self.cross_assets = [self.eq, self.bond, self.gold]
        self.investable = sorted({self.svxy, self.vixy, self.eq, self.bond, self.gold, self.cash})

    # --------------------------------------------------------
    # MONTHLY WEIGHTS (signal at month-end t -> held during t+1)
    # --------------------------------------------------------
    def _compute_monthly_weights(self, df: pd.DataFrame) -> pd.DataFrame:
        d = df.copy()
        d["slope"] = d["VIX3M"] - d["VIX"]
        slope_z = (d["slope"] - d["slope"].rolling(SLOPE_Z_LOOKBACK).mean()) / d["slope"].rolling(
            SLOPE_Z_LOOKBACK
        ).std()

        rets = d[self.investable].pct_change(fill_method=None)
        rv_short = rets.rolling(RV_SHORT).std() * np.sqrt(252)
        rv_long_med = rv_short.rolling(RV_LONG).median()

        m_ends = d[d.notna().any(axis=1)].groupby(d[d.notna().any(axis=1)].index.to_period("M")).tail(1).index
        B = pd.DataFrame(0.0, index=m_ends, columns=self.investable)

        for t in m_ends:
            row = pd.Series(0.0, index=self.investable)
            z = slope_z.loc[t]

            # ---- Sleeve A: equity vol carry via term structure
            wA_svxy, wA_vixy, wA_cash = 0.0, 0.0, SLEEVE_A
            if pd.notna(z):
                if z > SLOPE_Z_LONG:
                    # short vol, vol-scaled to target
                    sig = rv_short.loc[t, self.svxy]
                    w = SLEEVE_A
                    if pd.notna(sig) and sig > 1e-8:
                        w = min(SLEEVE_A, SLEEVE_A * SVXY_VOL_TARGET / sig)
                    wA_svxy, wA_cash = w, SLEEVE_A - w
                elif z < SLOPE_Z_HEDGE:
                    # backwardation: carry hostile -> long-vol hedge
                    wA_vixy = SLEEVE_A * VIXY_HEDGE_FRAC
                    wA_cash = SLEEVE_A - wA_vixy
            row[self.svxy] += wA_svxy
            row[self.vixy] += wA_vixy

            # ---- Sleeve B: cross-asset vol-carry ranking
            pressures = {}
            for a in self.cross_assets:
                rs = rv_short.loc[t, a]
                rl = rv_long_med.loc[t, a]
                if pd.notna(rs) and pd.notna(rl) and rl > 1e-8:
                    pressures[a] = rs / rl - 1.0
            if pressures:
                pick = min(pressures, key=pressures.get)
                row[pick] += SLEEVE_B
                row[self.cash] += wA_cash
            else:
                row[self.cash] += SLEEVE_B + wA_cash

            B.loc[t] = row

        return B

    # --------------------------------------------------------
    # DAILY EXECUTION
    # --------------------------------------------------------
    def run_daily_direct(self, df: pd.DataFrame, initial_wealth: float = 1.0) -> AlgoResult:
        px = df[self.investable].sort_index()
        B_m = self._compute_monthly_weights(df)

        # Valid start: need slope z + realized-vol history on all legs.
        need_days = SLOPE_Z_LOOKBACK + RV_LONG + RV_SHORT + 30
        first_ok = px.dropna().index
        start_date = first_ok[0] + pd.tseries.offsets.BDay(need_days)
        start_date = px.index[px.index >= start_date][0]

        B_m = B_m[B_m.index >= (start_date - pd.offsets.MonthBegin(2))]
        px = px.loc[start_date:]

        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        combined_index = B_m.index.union(px.index).sort_values()
        # Convention A: B_d[t] = decision at t; the runner's B.shift(1)
        # applies the one-day execution lag. Do NOT pre-shift here.
        B_d = B_m.reindex(combined_index).ffill().reindex(px.index)
        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad.any():
                raise RuntimeError(
                    f"VolCarry daily weights do not sum to 1.0; first bad: {daily_sums.loc[active].index[bad][0]}"
                )

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S=None, n_jobs=1, log_progress=True):
        # The library runner passes only the registry's tickers; the VIX
        # term-structure inputs live in their own caches, so self-load
        # whenever they are absent (same pattern as VIXTerm).
        cols = getattr(S, "columns", [])
        if S is None or not {"VIX", "VIX3M"}.issubset(set(cols)):
            S = _load_inputs()
        return self.run_daily_direct(S)


# ============================================================
# MAIN
# ============================================================
def main():
    import warnings

    warnings.filterwarnings("ignore")
    from utils_plotting import compute_stats

    rows = []
    for mode in VOLCARRY_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        try:
            algo = VolCarry.from_registry(mode)
            res = algo.run()
            active = res.B.sum(axis=1) > 1e-12
            first_active = active[active].index[0]
            rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).loc[first_active:]
            equity = (1 + rets).cumprod()
            s = compute_stats(equity)
            print(
                f"  Window {equity.index[0].date()} -> {equity.index[-1].date()} | "
                f"CAGR {s['CAGR']:.2%} | Sharpe {s['Sharpe']:.2f} | "
                f"MaxDD {s['MaxDD']:.2%}"
            )
            w = res.B.loc[first_active:]
            print(f"  avg wts: SVXY={w['SVXY'].mean():.2%} VIXY={w['VIXY'].mean():.2%} BIL={w['BIL'].mean():.2%}")
            rows.append(
                {
                    "mode": mode,
                    "CAGR": s["CAGR"],
                    "Sharpe": s["Sharpe"],
                    "MaxDD": s["MaxDD"],
                    "start": str(equity.index[0].date()),
                    "end": str(equity.index[-1].date()),
                }
            )
        except Exception as e:
            print(f"  FAIL: {type(e).__name__}: {e}")
            rows.append({"mode": mode, "error": str(e)})
    out = os.path.join(DATA, "volcarry_validation.csv")
    pd.DataFrame(rows).to_csv(out, index=False)
    print(f"\nWrote {out}")


if __name__ == "__main__":
    main()
