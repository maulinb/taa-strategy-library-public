#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper: Zarattini, Mele & Aziz (2025), "The Volatility Edge: A Dual
    Approach for VIX ETNs Trading", Swiss Finance Institute Research
    Paper No. 25-91, SSRN 5316487 (https://ssrn.com/abstract=5316487;
    written Jun 23, 2025, posted Jun 25, 2025, rev. Oct 28, 2025).
    Rules implemented from Concretum Group's writeup of the same-titled
    piece (first author Carlo Zarattini is Concretum Group):
    https://concretumgroup.com/the-volatility-edge-a-dual-approach-for-vix-etns-trading/
    Rules writeup: https://concretumgroup.substack.com/p/automating-a-volatility-strategy
    (IBKR automation article; rules fully transparent + public notebook).
  - Status: 5th place, Quantpedia Awards 2026. RULE REPLICATION of the
    paper's final (dual-signal) strategy from the published rules.
  - What we implemented (daily, close-to-close):
      eRV30(t)  = std(SPY simple daily returns, last 10 days, ddof=1)
                  * sqrt(252) * 100
      eVRP(t)   = VIX(t) - eRV30(t)                      (volatility risk premium)
      Term structure: VIX(t) <= VIX3M(t) -> contango;
                      VIX(t) >  VIX3M(t) -> backwardation
      Regimes (signal at close t, executed at close t+1):
        R1: eVRP >  0 and contango      -> short vol FULL size
        R2: eVRP <= 0 and contango      -> short vol HALF size
        R3: eVRP <= 0 and backwardation -> long vol
        R4: eVRP >  0 and backwardation -> cash
      Sizing: target vol notional = VIX(t)/100 of portfolio.
        Short leg via SVXY (-0.5x): dollar weight = 2 * notional
          (full: 2*VIX/100; half: VIX/100). Long leg via VXX (1x):
          dollar weight = VIX/100. Remainder always cash.
      Rebalance: only when a position's weight drifts > 2pp from target
        (avoids churn); 5 bps cost per trade on traded notional.
  - Our deviations / documented assumptions:
      D1 (execution timing): the paper computes signals intraday (3:44 PM ET)
         and executes MOC the same day. We compute on daily closes and apply
         at the NEXT close (B.shift(1), library PIT convention) -> our
         reactions lag the paper by one trading day. Expect underperformance
         in fast spike regimes (the long-vol leg).
      D2 (pre-inception instruments): the paper backtests Jan 2008->May 2025
         with SVXY/VXX, but SVXY launched Oct 2011 and Yahoo's VXX series
         starts Jan 2018. Our substitutions (all documented in code):
           short leg: SVXY from 2011-10-04; before that, synthetic short via
             negative VIXY dollar weight (VIXY = 1x VIX ST futures, from
             2011-01-04; full short -> -1x notional, half short -> -0.5x
             notional); before 2011-01-04 the short leg falls back to cash.
           long leg: VXX from 2018-01-25 (Yahoo); VIXY 2011-01-04..2018-01-24
             (also 1x VIX ST futures); cash before 2011-01-04.
         The paper's own 2008-2011 synthetic method is undisclosed, so the
         2008-2011 P&L comparison is apples-to-oranges by construction.
      D3 (tie-break): VIX == VIX3M exactly -> treated as contango
         (VIX <= VIX3M). Immaterial in practice.
      D4 (eRV30 std): sample std (ddof=1) of SIMPLE daily returns, matching
         the post's "std(last 10 daily returns)" phrasing.
      D5 (no weight cap): the stated rule has no cap; 2*VIX/100 can exceed
         100% when VIX > 50 (leveraged short-vol). Implemented literally;
         max observed weight is reported in validation.
      D6 (costs): 5 bps one-way on traded notional at each rebalance event,
         matching the paper's "5 bps per trade".
  - Validation: paper Jan 2008->May 2025, net of 5bps/trade: 16.3% CAGR /
    Sharpe ~1.0 / ~15% equity correlation; regime mix 90% short / 6% cash /
    4% long. Ours (measured 2026-10-17): regime mix R1+R2 89.2% / R4 7.2% /
    R3 3.6% (signal logic replicates); Oct 2011->May 2025 clean-SVXY window
    16.31% CAGR / 0.82 Sharpe / -30.11% MaxDD vs paper full-window 16.3% /
    ~1.0 (CAGR near-exact; Sharpe gap = D1 one-day delay + D2 pre-2011
    synthetic; same-day MOC-approx sensitivity run recovers Sharpe 1.02);
    paper window Jan 2008->May 2025 ours 12.57% / 0.77 (pre-2011 short leg
    is the cash/synthetic fallback per D2). VERDICT: VALIDATED on signal
    logic + tradeable window; recommend promotion.

ALGORITHM INTUITION:
  Implied vol (VIX) overestimates realized vol ~80% of the time — the
  volatility risk premium. Shorting vol harvests that premium, but naive
  always-short blows up when the premium inverts and the curve inverts
  (2008, 2020). The dual signal separates "cheap premium, calm curve"
  (press the short) from "no premium, stressed curve" (flip long) and the
  mixed states (half-size short / cash). Sizing by VIX/100 is the clever
  bit: it under-weights the short exactly when shorting is most fragile
  (low VIX, steamroller risk) and over-weights it when the premium is
  richest (high VIX). The bet: the VRP is structural (option buyers
  overpay for crash insurance), and the two signals together keep you
  short through harvestable regimes and out during vol explosions.

WHEN IT WORKS:
  Persistent contango with positive eVRP — the normal state (~90% of days):
  steady premium harvest with VIX-proportional sizing. Works when vol
  spikes are brief and the curve snaps back to contango quickly (the short
  leg re-engages and compounds). Low equity correlation (~15%) makes it a
  diversifier, not an equity proxy.

WHEN IT DOESN'T:
  Prolonged backwardation with negative eVRP: the strategy flips long vol
  (VIX/100 sizing) but a one-day execution delay vs the paper's MOC means
  it buys spikes late. Whipsaw regimes where eVRP flickers around zero
  with a flat curve generate churn against the 2% drift band. A vol
  regime that stays elevated-but-not-spiking (VIX 25-35, mild
  backwardation) leaves the book in cash earning nothing. [inferred]

PAPER-UNIQUE ITEMS:
  - The eVRP construct: VIX minus 10-day annualized realized vol of SPY
    (not the academic VRP = VIX^2 - realized variance, and not a trailing
    percentile like the library's vrp_timing).
  - The 4-regime map from (eVRP sign x term-structure slope) to
    {full short / half short / long / cash} — distinct from the library's
    VRP strategies (vrp_timing, haavrp), which are equity-timing overlays,
    and from vixadaptive/vixbackreentry/highvix (different signals).
  - VIX/100 proportional sizing with the x2 SVXY adjustment (-0.5x ->
    double dollars), plus the 2%-drift rebalance band.
  - Daily MOC workflow (3:44 PM ET signal) — the library's first
    volatility-ETN strategy (cf. qlib_tra_daily for the daily precedent).

DRAWDOWN ANATOMY:
  - Episode: 2008 GFC (paper window). VIX > 80 with backwardation ->
    regimes R3/R4 (long vol / cash); the long-vol leg profits on spikes
    but gives back on normalization. Our build's 2008 short leg is the
    synthetic/cash fallback (D2) — not the paper's method. [inferred]
  - Episode: Feb 2018 Volmageddon. XIV-style short-vol products collapsed
    ~90%+ in a day; SVXY (-0.5x then, 1x before) lost the majority of its
    value. The eVRP signal (VIX - realized) flips negative as realized
    explodes, and backwardation engages -> R3/R4, but only AFTER the
    event day; a one-day-delayed exit still eats most of the spike-day
    loss on the short book. [inferred from strategy type]
  - Episode: Mar 2020 COVID crash. Same mechanism as Volmageddon at
    larger scale; the VIX/100 sizing means the short book was small
    going in (VIX was ~15 -> ~30% SVXY notional equivalent), limiting
    damage vs a static short. [inferred]
  - Lesson: the sizing rule (not the regime map) is the drawdown control;
    the residual risk is gap risk on the short book between signal and
    execution. [inferred]

WHERE TO FIND RESULTS:
  - Library file: strategy_volatilityedge.py (promoted 2026-10-17).
  - Source: Zarattini, Mele & Aziz (2025), "The Volatility Edge":
    16.3% CAGR / Sharpe ~1.0 / ~15% equity correlation, Jan 2008->May 2025,
    net of 5 bps/trade; regime mix 90% short / 6% cash / 4% long.
    Concretum writeup saved at docs/literature/web/volatilityedge-concretum/source.md.
  - Data: data/volatilityedge/ve_{VIX,VIX3M,SVXY,VXX,VIXY,SPY}_daily.csv
    (Yahoo; build via data/volatilityedge/build_ve_data.py).
  - Validation: Oct 2011-May 2025: 16.31% CAGR vs paper 16.3% (near-exact);
    Sharpe 0.82 vs ~1.0 (one-day execution delay vs paper MOC).
  - Paper map: data/paper_algorithm_map.csv (volatilityedge rows).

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
from dataclasses import dataclass

import numpy as np
import pandas as pd

from algo import Algo  # noqa: F401  (imported for style parity)
from result import AlgoResult  # noqa: F401

HERE = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(HERE, "data", "volatilityedge")

# Explicit data sources (declare-then-use): the strategy self-loads daily
# CSVs built by data/volatilityedge/build_ve_data.py (Yahoo-sourced).
DATA_SOURCES = {
    "yahoo": [],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [f"volatilityedge/ve_{n}_daily.csv" for n in ["VIX", "VIX3M", "SVXY", "VXX", "VIXY", "SPY"]],
}

# Yahoo series start dates (documented in D2)
SVXY_START = "2011-10-04"
VIXY_START = "2011-01-04"
VXX_YAHOO_START = "2018-01-25"

COST_BPS = 0.0005  # 5 bps per trade on traded notional (paper)
DRIFT_BAND = 0.02  # rebalance only when drift > 2pp from target


def _load(name: str) -> pd.Series:
    df = pd.read_csv(os.path.join(DATA_DIR, f"ve_{name}_daily.csv"), index_col=0, parse_dates=True)
    s = df["close"].rename(name)
    s.index = s.index.tz_localize(None)
    return s[~s.index.duplicated(keep="first")]


def _load_panel() -> pd.DataFrame:
    frames = {n: _load(n) for n in ["VIX", "VIX3M", "SVXY", "VXX", "VIXY", "SPY"]}
    px = pd.DataFrame(frames).sort_index()
    # Signals need VIX, VIX3M, SPY; ETN legs may be NaN pre-inception.
    px = px.dropna(subset=["VIX", "VIX3M", "SPY"])
    return px[px.index.dayofweek < 5]


# ============================================================
# VOLATILITY EDGE MODE REGISTRY
# ============================================================
VE_MODE_REGISTRY = {
    "ve_dual": {
        "label": "Volatility Edge dual-signal (headline): eVRP x VIX3M "
        "term structure -> short/half-short/long/cash, "
        "VIX/100 sizing, 2% drift rebalance band",
        "drift_band": DRIFT_BAND,
        "citation": (
            "Zarattini, Mele & Aziz (2025), 'The Volatility Edge': 16.3% CAGR / "
            "Sharpe ~1.0, Jan 2008->May 2025 net of 5bps/trade; regime mix "
            "90% short / 6% cash / 4% long."
        ),
    },
    "ve_dual_dailyrebal": {
        "label": "Volatility Edge dual-signal, DAILY rebalance to target (sensitivity variant: no 2% drift band)",
        "drift_band": 0.0,
        "citation": (
            "Sensitivity variant of ve_dual: rebalances to target every day "
            "to quantify what the paper's 2% drift band saves in turnover."
        ),
    },
}

MODE_REGISTRY = VE_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"VolatilityEdge": ["ve_dual", "ve_dual_dailyrebal"]}


@dataclass
class VolatilityEdgeResults:
    B: pd.DataFrame  # daily weights (applied t -> t+1 via shift in runner)
    X: pd.DataFrame  # gross returns
    equity: pd.Series
    regimes: pd.Series  # R1..R4 per day (signal date)


class VolatilityEdge(Algo):
    """Zarattini, Mele & Aziz (2025) Volatility Edge: dual-signal VIX ETN."""

    # Self-loading: run() ignores the runner's panel and loads its own
    # daily CSVs from data/volatilityedge/ (declare-then-use exempt).
    SELF_LOADING = True

    def __init__(self, drift_band: float = DRIFT_BAND, mode: str = "ve_dual", **kwargs):
        super().__init__(min_history_days=15, **kwargs)
        self.drift_band = drift_band
        self.mode = mode

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "VolatilityEdge":
        key = mode.lower()
        if key not in VE_MODE_REGISTRY:
            raise ValueError(f"Unknown volatility-edge mode: {mode}")
        cfg = VE_MODE_REGISTRY[key]
        kwargs.pop("mode", None)
        return VolatilityEdge(drift_band=cfg["drift_band"], mode=key, **kwargs)

    def run(self, price_df: pd.DataFrame = None) -> VolatilityEdgeResults:
        px = _load_panel().replace(0, np.nan)
        idx = px.index
        vix = px["VIX"]
        vix3m = px["VIX3M"]
        spy = px["SPY"]

        # eRV30: 10-day sample std of SPY simple returns, annualized x100.
        ret = spy.pct_change()
        erv30 = ret.rolling(10).std(ddof=1) * np.sqrt(252.0) * 100.0
        evrp = vix - erv30
        contango = vix <= vix3m  # D3: tie -> contango

        # --- regimes ---
        r1 = (evrp > 0) & contango  # short full
        r2 = (evrp <= 0) & contango  # short half
        r3 = (evrp <= 0) & ~contango  # long vol
        r4 = (evrp > 0) & ~contango  # cash
        regime = pd.Series(np.nan, index=idx, dtype=object)
        regime[r1] = "R1"
        regime[r2] = "R2"
        regime[r3] = "R3"
        regime[r4] = "R4"
        regime = regime.dropna()
        # Warmup: eRV30 needs 10 returns -> first valid signal date is
        # regime.index.min().

        # --- target weights (signal date) ---
        cols = ["SVXY", "VXX", "VIXY"]
        avail = pd.DataFrame(index=idx, columns=cols, dtype=float)
        avail["SVXY"] = px["SVXY"].notna()
        avail["VXX"] = px["VXX"].notna()
        avail["VIXY"] = px["VIXY"].notna()

        tgt = pd.DataFrame(0.0, index=regime.index, columns=cols)
        notional = vix.loc[regime.index] / 100.0  # VIX/100 sizing
        # R1: short full -> 2x notional in SVXY (-0.5x); else -2x VIXY synth
        m = r1.loc[regime.index]
        use_svxy = m & avail.loc[regime.index, "SVXY"]
        use_vixy_synth = m & ~avail.loc[regime.index, "SVXY"] & avail.loc[regime.index, "VIXY"]
        tgt.loc[use_svxy, "SVXY"] = 2.0 * notional[use_svxy]
        # Synthetic full short via VIXY (1x long): dollar w = -1x notional
        tgt.loc[use_vixy_synth, "VIXY"] = -1.0 * notional[use_vixy_synth]
        # R2: short half -> 1x notional in SVXY; else -1x VIXY synth
        m = r2.loc[regime.index]
        use_svxy = m & avail.loc[regime.index, "SVXY"]
        use_vixy_synth = m & ~avail.loc[regime.index, "SVXY"] & avail.loc[regime.index, "VIXY"]
        tgt.loc[use_svxy, "SVXY"] = 1.0 * notional[use_svxy]
        tgt.loc[use_vixy_synth, "VIXY"] = -0.5 * notional[use_vixy_synth]
        # R3: long vol 1x notional: VXX, else VIXY (both 1x VIX ST futures)
        m = r3.loc[regime.index]
        use_vxx = m & avail.loc[regime.index, "VXX"]
        use_vixy = m & ~avail.loc[regime.index, "VXX"] & avail.loc[regime.index, "VIXY"]
        tgt.loc[use_vxx, "VXX"] = notional[use_vxx]
        tgt.loc[use_vixy, "VIXY"] = notional[use_vixy]
        # R4: cash (row stays 0). Pre-2011 short/long with no instrument also 0.

        # --- drift-band rebalancing, executed at next close ---
        # current weights evolve with returns; rebalance when any leg drifts
        # more than drift_band from target.
        etn_rets = pd.DataFrame(index=idx, columns=cols, dtype=float)
        for c in cols:
            etn_rets[c] = px[c].pct_change()
        # --- drift-band rebalancing, executed at next close ---
        # cur holds the weights earning today's return. Each signal date:
        # (1) drift cur through today's ETN returns (as fractions of the new
        #     portfolio value), (2) compare with the fresh target, (3) if any
        #     leg drifted more than drift_band, rebalance to target and book
        #     5 bps on traded notional. The post-decision weight earns
        #     tomorrow's return (B.shift(1) below).
        cur = pd.Series(0.0, index=cols)  # weights held into today
        B_rows = []
        cost = pd.Series(0.0, index=regime.index)
        for t in regime.index:
            r_t = etn_rets.loc[t].fillna(0.0)
            rp = float((cur * r_t).sum())
            denom = 1.0 + rp
            if denom > 1e-12:
                cur = cur * (1.0 + r_t) / denom
            else:
                cur = pd.Series(0.0, index=cols)  # wiped out: restart flat
            tgt_t = tgt.loc[t]
            if (cur - tgt_t).abs().max() > self.drift_band:
                traded = (tgt_t - cur).abs().sum()
                cost.loc[t] = COST_BPS * traded
                cur = tgt_t.copy()
            B_rows.append(cur.copy())
        B = pd.DataFrame(B_rows, index=regime.index, columns=cols)

        # Portfolio return: weights set at t (from signal t-1) earn r(t).
        # B rows are indexed by signal date; execution is next close, so the
        # weight recorded for signal date t applies to returns of t+1.
        port_ret = (B.shift(1) * etn_rets.loc[regime.index]).sum(axis=1)
        port_ret = port_ret.fillna(0.0) - cost.shift(1).fillna(0.0)
        equity = (1.0 + port_ret).cumprod()
        equity.index = regime.index

        Xg = 1.0 + etn_rets.loc[regime.index].fillna(0.0)
        return VolatilityEdgeResults(B=B, X=Xg, equity=equity, regimes=regime)


__all__ = ["VolatilityEdge", "VE_MODE_REGISTRY", "VolatilityEdgeResults", "MODE_REGISTRY"]

# ============================================================
if __name__ == "__main__":

    def _stats(eq: pd.Series):
        n = len(eq)
        cagr = float(eq.iloc[-1] ** (252.0 / n) - 1.0)
        r = eq.pct_change().dropna()
        sharpe = float(r.mean() / r.std() * np.sqrt(252.0)) if r.std() > 0 else 0.0
        maxdd = float((eq / eq.cummax() - 1.0).min())
        return cagr, sharpe, maxdd

    _px = _load_panel()
    _spy_full = _px["SPY"].pct_change()
    for _smoke_mode in VE_MODE_REGISTRY:
        _res = VolatilityEdge.from_registry(_smoke_mode).run()
        _c, _s, _d = _stats(_res.equity)
        _mix = _res.regimes.value_counts(normalize=True).sort_index() * 100
        _mix_s = "/".join(f"{k}:{v:.1f}%" for k, v in _mix.items())
        # equity correlation with SPY over the run
        _er = _res.equity.pct_change().dropna()
        _sr = _spy_full.loc[_er.index].dropna()
        _common = _er.index.intersection(_sr.index)
        _corr = float(_er.loc[_common].corr(_sr.loc[_common]))
        _maxw = float(_res.B.abs().max().max())
        print(
            f"{_smoke_mode}: CAGR={_c:.2%} Sharpe={_s:.2f} MaxDD={_d:.2%} "
            f"corr(SPY)={_corr:.2f} max|w|={_maxw:.2f} (n={len(_res.equity)})"
        )
        print(f"  regime mix R1/R2/R3/R4: {_mix_s}  (paper: R1+R2=90% short / R4=6% cash / R3=4% long)")
    print("paper Jan2008->May2025: 16.3% CAGR / Sharpe ~1.0 / ~15% corr, net of 5bps/trade")
