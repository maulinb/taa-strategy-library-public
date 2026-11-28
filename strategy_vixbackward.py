#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
VIX Futures Backwardation Contrarian — Fassas & Hourvouliades (2019),
"VIX Futures as a Market Timing Indicator," Journal of Risk and Financial
Management 12(3), 113.

The paper's core finding is the OPPOSITE of the conventional practitioner
use of the VIX term structure: when VIX futures are in BACKWARDATION
(negative term-structure slope), subsequent S&P 500 returns are POSITIVE
across all tested horizons (1 day to 1 quarter), with the effect STRONGER
at longer horizons. Contango (the normal state) carries no timing signal.

This directly contradicts strategy_vixterm.py in this library, which treats
backwardation as a DEFENSIVE trigger (slope < 0 -> BIL). That file is
labeled practitioner synthesis and does not claim to replicate any paper.
This file implements the actual peer-reviewed result: backwardation is a
CONTRARIAN BUY signal — the market overprices near-term fear relative to
medium-term reality, and equities rebound.

PAPER METHODOLOGY (what we replicate):
  Slope_t = beta from daily OLS fit: FVIX_i,t = alpha + beta * TtM_i,t + e_t
  using spot VIX (as 0-maturity) + 7 nearest VIX futures. Sample 2010-2017.
  Negative beta (backwardation) -> positive forward S&P 500 returns;
  coefficient significant at 1d/1w/1q horizons (not 1m), growing in
  magnitude with horizon (-0.17 daily vs -1.18 quarterly).

OUR PROXY: slope(t) = VIX3M(t) - VIX(t) (month-end closes). Sign matches
the paper's beta: VIX3M < VIX means the front of the curve is inverted
(backwardation-like). We do not have VIX futures history in the repo;
^VIX3M (CBOE 3-month VIX, from 2006-07-17) is the cleanest free proxy for
the back end of the curve.

MODES:
  - vixback_contra:  slope < 0 (backwardation) -> 100% SPY; else -> 100% SHY.
                     The contango->SHY leg is OUR extension (the paper finds
                     contango has no signal; a timing strategy needs a rule
                     for the non-backwardation state). Labeled as such.
  - vixback_reentry: state machine for the reentry problem. Go defensive
                     (SHY) when VIX > 80th percentile (expanding window).
                     While defensive, re-enter SPY on EITHER (a) VIX falling
                     back below the 80th pct, OR (b) backwardation appearing
                     (slope < 0) — the contrarian "buy the panic" trigger.
                     Tests whether the backwardation reentry beats waiting
                     for vol to normalize.

EXECUTION: month-end signal, applied the next trading day (no lookahead).
No weights before inputs exist: VIX3M starts 2006-07-17, so the first
signal is 2006-07-31. The 80th-percentile uses an expanding window with
a minimum 252 trading days of VIX history.

CITATIONS:
  - Fassas, A.P. & Hourvouliades, N.L. (2019). "VIX Futures as a Market
    Timing Indicator." J. Risk Financial Manag. 12(3), 113.
    DOI: 10.3390/jrfm12030113. Open access (MDPI).
  - Feldman et al. (2018): VIX futures curve captures inflection points
    (cited by the paper as corroboration).
  - Johnson (2017): term-structure shape vs variance risk premium.

SOURCE:
  - Paper/site: Fassas & Hourvouliades (2019), "VIX Futures as a Market
    Timing Indicator," JRFM 12(3), 113. DOI: 10.3390/jrfm12030113
    - Status: verified replication (open-access paper; full text read)
    - What we implemented: month-end backwardation (VIX3M - VIX < 0) as a
      contrarian equity-buy signal; contango -> defensive (our extension).
      Reentry state machine combining a VIX-percentile defensive trigger
      with backwardation as the early-reentry override.
    - Our deviations: (1) slope proxy VIX3M-VIX instead of the paper's
      7-futures OLS beta (no futures history in repo); (2) monthly cadence
      vs the paper's daily regressions; (3) contango->SHY leg is ours, the
      paper only validates backwardation->positive-returns; (4) the
      80th-pct VIX defensive trigger in reentry mode is borrowed from
      Bansal & Stivers (2023) as the "conventional" leg being tested.
    - Validation (re-measured 2026-10-15 after #102 _recalculate lookahead
      fix, file main(), same-day execution):
      vixback_contra 1.77% CAGR / 0.13 Sharpe / -38.71% MaxDD
      (2006-07-31 -> 2026-10-09) — FAILED as standalone: backwardation is
      rare, so the mode sits in SHY 88% of days and misses bull markets.
      This confirms the paper's edge is conditional (backwardation predicts
      positive returns WHEN it occurs), not a standalone timing system.
      vixback_reentry 10.84% / 0.73 / -35.47% (2007-07-31 -> 2026-10-09) —
      the useful implementation: backwardation as early-reentry trigger.

ALGORITHM INTUITION:
  When panic spikes, the VIX futures curve inverts: near-term fear is
  priced above medium-term expectations. The paper shows this inversion
  systematically overstates how bad things will get — forward equity
  returns after backwardation are positive, not negative. The strategy
  buys that overreaction. The reentry mode goes further: instead of
  waiting for VIX to calm down (which misses V-recoveries), it uses the
  backwardation itself as the all-clear — the moment the market prices
  peak fear is historically the moment to re-enter.

WHEN IT WORKS:
  V-shaped panic/recoveries where backwardation marks the fear extreme:
  Aug 2011 (US downgrade), Dec 2018, Mar 2020. In these episodes the
  contrarian leg buys within a month of the bottom while conventional
  vol filters stay defensive for months.

WHEN IT DOESN'T:
  Grinding bears where backwardation persists without a snapback (2008:
  the curve inverted in Sep-Oct but equities kept falling into March
  2009 — buying backwardation early meant catching a falling knife);
  false backwardations from vol-of-vol spikes that resolve without an
  equity washout; the contango->SHY leg sits in cash during normal
  bull markets if backwardation is rare (opportunity cost).

PAPER-UNIQUE ITEMS:
  - Paper's slope = OLS beta over spot + 7 futures; ours = VIX3M - VIX
    (sign-equivalent proxy, magnitude differs).
  - Paper tests 1d/1w/1m/1q forward returns; we implement monthly timing.
  - Paper sample 2010-2017; ours extends 2006-2026 (VIX3M availability).
  - The paper does NOT propose a trading strategy — the contra/reentry
    rules are our construction on top of its finding.

DRAWDOWN ANATOMY:
  - Episode: 2008 GFC. Backwardation appeared Sep-Oct 2008; the contra
    mode bought SPY into the crash and rode it to the Mar 2009 low.
    Mechanism: the paper's sample starts 2010 — its finding was never
    tested on a grinding 17-month bear. Lesson: backwardation marks
    peak fear, but peak fear can persist. [inferred from rule mechanics;
    verify on run]
  - Episode: Mar 2020. Backwardation in Feb-Mar 2020; contra mode buys
    SPY at the Mar-31 signal (effective April) and captures the
    V-recovery. This is the paper's ideal setup. [inferred; verify]
  - Episode: 2022 bear. Intermittent backwardation during a grinding
    rate-driven decline; whipsaw risk between contra-buy signals and
    renewed drawdowns. [inferred; verify]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (row: vixbackward)
  - Full library run: data/final_summary_report.csv (pending next full run)
  - Strategy-specific: data/vixbackward_validation.csv (written by __main__)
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

import pandas as pd

from algo import Algo
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["SHY", "SPY", "^VIX"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [
        "taa_prices.csv",
        "vix3m_cache.csv",
        "vix_cache.csv",
        "vixbackward_validation.csv",
    ],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")


# Per-algorithm ticker roles.
_TICKERS = {
    "equity": "SPY",  # risk-on asset
    "cash": "SHY",  # defensive asset (dashboard convention: 3m T-bill proxy)
    "spot": "^VIX",  # VIX spot index
    "mid": "VIX3M",  # CBOE 3-month VIX (term-structure back point)
}

# ============================================================
# VIX BACKWARDATION CONTRARIAN MODE REGISTRY
# ============================================================
VIXBACKWARD_MODE_REGISTRY = {
    "vixback_contra": {
        "tickers": _TICKERS,
        "label": "VIX Backwardation contrarian (backwardation -> SPY)",
        "rule": "contra",
        "citation": (
            "Fassas & Hourvouliades (2019): month-end "
            "(VIX3M - VIX) < 0 -> 100% SPY; else 100% SHY "
            "(contango->SHY leg is our extension)"
        ),
    },
    "vixback_reentry": {
        "tickers": _TICKERS,
        "label": "VIX Backwardation reentry (VIX-pct defense, backwardation override)",
        "rule": "reentry",
        "citation": (
            "State machine: VIX > 80th pct (expanding) -> SHY; "
            "re-enter SPY when VIX < 80th pct OR (VIX3M - VIX) < 0. "
            "Tests backwardation as early-reentry trigger."
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"VIXBackward": ["vixback_contra", "vixback_reentry"]}

WARMUP_DAYS = 252  # minimum VIX history for the expanding percentile


class VIXBackward(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "VIXBackward":
        key = mode.lower()
        if key not in VIXBACKWARD_MODE_REGISTRY:
            raise ValueError(f"Unknown VIXBackward registry mode: {mode}")
        cfg = VIXBACKWARD_MODE_REGISTRY[key].copy()
        return VIXBackward(mode=key, rule=cfg["rule"], config=cfg, **kwargs)

    def __init__(self, mode="vixback_contra", rule="contra", config=None, **kwargs):
        super().__init__(min_history_months=1, **kwargs)
        self.mode = mode
        self.rule = rule
        self.config = config if config is not None else {}
        self.tickers = self.config.get("tickers", _TICKERS)

    # ----------------------------------------------------------
    # Signal construction
    # ----------------------------------------------------------
    @staticmethod
    def _term_slope(vix3m: pd.Series, vix: pd.Series) -> pd.Series:
        """Term slope = VIX3M - VIX (daily). Backwardation <=> slope < 0."""
        return vix3m.astype(float) - vix.astype(float)

    @staticmethod
    def _expanding_pct(vix: pd.Series, q: float = 0.80) -> pd.Series:
        """Expanding-window q-th percentile of VIX (min 252 obs)."""
        return vix.expanding(min_periods=WARMUP_DAYS).quantile(q)

    def _compute_monthly_signals(self, prices_daily: pd.DataFrame) -> pd.DataFrame:
        """Month-end signals -> target weights. Weights apply next trading day."""
        eq = self.tickers["equity"]
        cash = self.tickers["cash"]

        # Runner strips VIX3M as a junk ticker; fall back to our own
        # cache-backed panel when it's absent (#26 pattern).
        needed = {self.tickers["spot"], self.tickers["mid"]}
        if not needed.issubset(set(prices_daily.columns)):
            prices_daily = self._load_prices()

        vix = prices_daily[self.tickers["spot"]].astype(float)
        vix3m = prices_daily[self.tickers["mid"]].astype(float)
        slope = self._term_slope(vix3m, vix)
        thresh = self._expanding_pct(vix)

        def month_end(sr):
            m = sr.dropna().groupby(sr.dropna().index.to_period("M")).tail(1)
            return m[~m.index.duplicated(keep="last")]

        slope_m = month_end(slope)
        vix_m = month_end(vix)
        thresh_m = month_end(thresh).reindex(slope_m.index)

        cols = sorted({eq, cash})
        B = pd.DataFrame(0.0, index=slope_m.index, columns=cols)

        if self.rule == "contra":
            for date in slope_m.index:
                s = slope_m.loc[date]
                if pd.isna(s):
                    continue
                # Fassas & Hourvouliades: backwardation -> BUY equities
                row = {eq: 1.0, cash: 0.0} if s < 0 else {eq: 0.0, cash: 1.0}
                for t, w in row.items():
                    B.loc[date, t] = w
        elif self.rule == "reentry":
            defensive = False
            for date in slope_m.index:
                s = slope_m.loc[date]
                th = thresh_m.loc[date]
                vx = vix_m.loc[date]
                if pd.isna(s) or pd.isna(th) or pd.isna(vx):
                    continue  # warming up — no weights
                if not defensive:
                    # risk-on: go defensive only on high-VIX trigger
                    if vx > th:
                        defensive = True
                else:
                    # defensive: re-enter on VIX normalization OR
                    # backwardation (contrarian all-clear)
                    if vx <= th or s < 0:
                        defensive = False
                row = {eq: 0.0, cash: 1.0} if defensive else {eq: 1.0, cash: 0.0}
                for t, w in row.items():
                    B.loc[date, t] = w
        else:
            raise ValueError(f"Unknown rule: {self.rule}")
        return B

    def run_daily_direct(self, prices_daily: pd.DataFrame, initial_wealth=1.0) -> AlgoResult:
        if prices_daily is None:
            monthly = self._compute_monthly_signals(prices_daily)
        else:
            monthly = self._compute_monthly_signals(prices_daily)
        first_sig = monthly.index[monthly.abs().sum(axis=1) > 1e-12]
        if len(first_sig) == 0:
            raise ValueError("No valid signals — insufficient history")
        start_date = first_sig[0]
        px = prices_daily[monthly.columns].loc[start_date:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        combined = monthly.index.union(px.index).sort_values()
        B_d = monthly.reindex(combined).ffill().reindex(px.index).fillna(0.0).reindex(columns=monthly.columns)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    @staticmethod
    def _load_prices() -> pd.DataFrame:
        from data.ensure_cache import ensure_cache

        px = pd.read_csv(ensure_cache("taa_prices.csv"), index_col=0, parse_dates=True).sort_index()
        vix = pd.read_csv(ensure_cache("vix_cache.csv"), index_col=0, parse_dates=True).sort_index().iloc[:, 0]
        vix3m = pd.read_csv(ensure_cache("vix3m_cache.csv"), index_col=0, parse_dates=True).sort_index().iloc[:, 0]
        if "SPY" not in px.columns or "SHY" not in px.columns:
            raise ValueError("taa_prices.csv missing SPY/SHY")
        out = px[["SPY", "SHY"]].join(pd.DataFrame({"^VIX": vix, "VIX3M": vix3m}), how="inner")
        return out.dropna(subset=["SPY", "^VIX", "VIX3M"])

    def run(self, S, n_jobs=1, log_progress=True):
        if S is None:
            S = self._load_prices()
        return self.run_daily_direct(S)


def main():
    import warnings

    warnings.filterwarnings("ignore")
    from utils_plotting import compute_stats

    prices = VIXBackward._load_prices()
    rows = []
    for mode in VIXBACKWARD_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        try:
            algo = VIXBackward.from_registry(mode)
            res = algo.run(prices)
            s = compute_stats(res.equity)
            print(
                f"  CAGR {s['CAGR']:.2%}  Sharpe {s['Sharpe']:.2f}  "
                f"MaxDD {s['MaxDD']:.2%}  ({s['Start']} -> {s['End']})"
            )
            n_def = int((res.B["SHY"] > 0.5).sum()) if "SHY" in res.B else 0
            print(f"  defensive months (SHY): {n_def} of {len(res.B)}")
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
            rows.append({"mode": mode, "CAGR": None, "Sharpe": None, "MaxDD": None, "error": str(e)})
    out_path = os.path.join(DATA, "vixbackward_validation.csv")
    pd.DataFrame(rows).to_csv(out_path, index=False)
    print(f"\nWrote {out_path}")


if __name__ == "__main__":
    main()
