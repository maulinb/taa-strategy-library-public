#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
VIX Term-Structure Equity Timing — PRACTITIONER SYNTHESIS (do NOT attribute
to any single paper).

Monthly equity timing driven by the VIX futures term-structure slope.
Backwardation (inverted curve: spot VIX above the 3-month point) clusters
left-tail equity risk — the practitioner finding (Johnson-type analysis)
this synthesis is built on: months entering in backwardation have a
heavily left-skewed equity return distribution, while contango months
carry the normal positive equity drift. Rule: month-end term slope < 0
(backwardation) -> defensive; slope >= 0 (contango) -> 100% SPY.

TERM SLOPE:
    slope(t) = VIX3M(t) - VIX(t)            (month-end closes)
Backwardation  <=>  slope < 0  (spot VIX > 3-month VIX).
VIX3M = CBOE 3-Month VIX index, the cleanest free proxy for the 3-month
point of the VIX term structure (data/vix3m_cache.csv, built by
data/pull_vix3m_cache.py, registered in data/ensure_cache.py; history
2006-07-17 -> present). ^VIX spot comes from the repo's existing
data/vix_cache.csv (1990 -> present).

DATA CHECK (Oct 11, 2026): the VXX/VIXM ETN ratio was evaluated as an
alternative slope proxy and REJECTED for the slope: Yahoo's VXX series
only starts 2018-01-25 (the pre-2018 VXX ETN series was renamed/delisted
around the Feb-2018 vol blowup; VXXB is delisted), so the ratio cannot
cover 2008-2017. VIXM is still used as the price series for the longvol
sleeve (data/vixterm_cache.csv, from 2011-01-04).

MODES:
  - vixterm_binary:   backwardation (slope < 0) -> 100% BIL, else 100% SPY
  - vixterm_zscore:   252-trading-day z-score of slope < -1 -> 100% BIL
                      (more sensitive: catches flattening before full
                      inversion), else 100% SPY
  - vixterm_gradual:  equity weight = trailing-252d percentile rank of
                      slope (steep contango ~ 100% SPY, deep
                      backwardation ~ 0% SPY), remainder in BIL
  - vixterm_longvol:  backwardation (slope < 0) -> 100% VIXM, else SPY.
                      *** RISK WARNING: LONG volatility in backwardation is a
                      contrarian, high-risk position. Backwardation means
                      realized vol is elevated NOW; if vol mean-reverts,
                      VIXM bleeds both decay (contango roll on the 5m strip)
                      and falling spot. ETN decay means long-vol sleeves lose
                      money most of the time they are NOT in a crisis. This
                      mode is included as a documented risk trade, not a
                      defensive one. ***

EXECUTION: month-end signal, applied the next trading day (no lookahead).
No weights are emitted before the signal inputs exist: VIX3M starts
2006-07-17 (binary/longvol first signal 2006-07-31); the zscore/gradual
modes need 252 trading days of slope history (first signal mid-2007).

CITATIONS:
  - Johnson-type practitioner analysis: VIX term-structure backwardation
    clusters left-tail equity months (practitioner result; no single paper —
    this file is labeled PRACTITIONER SYNTHESIS, not a replication).
  - CBOE VIX3M index methodology: https://www.cboe.com (3-month volatility
    expectation, constructed from VIX futures strip).

NOTES:
  - ^VIX spot is available in the repo (data/vix_cache.csv, 1990->) but
    the TERM SLOPE needs a back-month reference, hence ^VIX3M.
  - ETN price data is total-return; VIXM has had reverse splits,
    corrected via auto_adjust in the builder.

SOURCE:
  - Paper/site: PRACTITIONER SYNTHESIS — do NOT attribute to a published
    paper. Motivation: the widely-replicated practitioner finding that
    equity months starting in VIX-term backwardation have a left-skewed
    return distribution (Johnson-type analysis).
    - Status: labeled synthesis (original construction)
    - What we implemented: monthly binary/zscore/gradual/longvol VIX-term
      timing over SPY vs BIL (VIXM in longvol), slope = VIX3M - VIX at
      month-end, next-day execution.
    - Our deviations: everything (no published source specifies this rule).
    - Validation: see WHERE TO FIND RESULTS / __main__ output.

ALGORITHM INTUITION:
  The VIX futures curve is the market's term-price of insurance. A steep
  positive slope (contango) says insurance gets cheaper as fear fades —
  the normal, carry-earning equity environment. An inverted curve
  (backwardation) says the market is paying up for near-term protection —
  stress is live, and equity left-tail risk is elevated. The strategy is
  a crash-avoidance filter: sit out the months where the options market
  prices immediate fear.

WHEN IT WORKS:
  Volatility-clustered selloffs (2008, 2011, 2015-16, 2018-Q4, 2020):
  backwardation arrives with the stress and the filter moves to cash
  before the worst months. Deep backwardation months (Oct 2008, Aug 2011,
  Mar 2020) are exactly the months to miss.

WHEN IT DOESN'T:
  Whipsaw re-entries after V-recoveries (Apr 2020: backwardation persisted
  into the rebound, the filter stays defensive and misses the snapback);
  prolonged flat-curve regimes where the slope hovers near zero and the
  binary mode flip-flops; false alarms from single-month inversions that
  resolve without an equity drawdown.

PAPER-UNIQUE ITEMS:
  No paper to deviate from — original synthesis. Key construction choices
  that are OURS: slope = VIX3M - VIX month-end level; z < -1 on a 252-day
  window for the zscore mode; percentile-over-252d scaling for gradual;
  month-end cadence; BIL as the defensive asset; VIXM as the long-vol
  sleeve.

DRAWDOWN ANATOMY:
  - Episode: 2008 GFC. The term structure inverted hard in Sep-Oct 2008;
    the binary filter is defensive from October, missing the worst of the
    crash, but eats the September leg before the first month-end signal
    fires. [observed: binary 2008-09-30 -> BIL, re-enters SPY 2008-12-31]
  - Episode: Aug 2011. Backwardation spiked intra-month (VIX 48 on Aug 8)
    but the curve had normalized by month-end (slope +0.05 on Aug 31), so
    the month-end snapshot MISSED the August drawdown in all modes. Lesson:
    month-end sampling is blind to intra-month inversions; a daily-checked
    trigger would be more responsive at the cost of whipsaw. [observed]
  - Episode: Mar 2020. Backwardation in Feb-Mar 2020 correctly triggers
    defensive; the filter then misses part of the April V-recovery
    (re-enters SPY at the Apr-30 signal, effective May). [observed]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (row pending — add on next map update)
  - Full library run: data/final_summary_report.csv (pending next full run)
  - Strategy-specific: data/vixterm_validation.csv (written by __main__)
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
    "yahoo": ["BIL", "SPY", "VIXM", "^VIX"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [
        "taa_prices.csv",
        "vix3m_cache.csv",
        "vix_cache.csv",
        "vixterm_cache.csv",
        "vixterm_validation.csv",
    ],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")  # validation CSV out only (not cache reads)


# Per-algorithm ticker roles — the single place to update tickers for the
# VIX term-structure family. Each registry entry references this via "tickers".
_TICKERS = {
    "equity": "SPY",  # risk-on asset
    "cash": "BIL",  # defensive asset (T-bill ETF)
    "longvol": "VIXM",  # long-volatility asset for the longvol mode
    "spot": "^VIX",  # VIX spot index (term-structure front point)
    "mid": "VIX3M",  # CBOE 3-month VIX (term-structure back point)
}

# ============================================================
# VIX TERM-STRUCTURE MODE REGISTRY
# ============================================================
VIXTERM_MODE_REGISTRY = {
    "vixterm_binary": {
        "tickers": _TICKERS,
        "label": "VIX Term binary (backwardation -> BIL)",
        "rule": "binary",
        "citation": ("Practitioner synthesis: month-end (VIX3M - VIX) < 0 -> 100% BIL; else 100% SPY"),
    },
    "vixterm_zscore": {
        "tickers": _TICKERS,
        "label": "VIX Term zscore (slope z < -1 -> BIL)",
        "rule": "zscore",
        "citation": ("Practitioner synthesis: 252d z-score of (VIX3M - VIX) < -1 -> 100% BIL; else 100% SPY"),
    },
    "vixterm_gradual": {
        "tickers": _TICKERS,
        "label": "VIX Term gradual (equity = slope percentile)",
        "rule": "gradual",
        "citation": ("Practitioner synthesis: SPY weight = trailing-252d percentile rank of (VIX3M - VIX); rest BIL"),
    },
    "vixterm_longvol": {
        "tickers": _TICKERS,
        "label": "VIX Term long-vol (backwardation -> VIXM) [RISKY]",
        "rule": "longvol",
        "citation": (
            "Practitioner synthesis: backwardation -> 100% VIXM "
            "(long vol), else 100% SPY. RISKY: contrarian; ETN "
            "decay bleeds in non-crisis months."
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"VIXTerm": ["vixterm_binary", "vixterm_zscore", "vixterm_gradual", "vixterm_longvol"]}

ZSCORE_WINDOW = 252  # trading days for z-score / percentile warmup


class VIXTerm(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "VIXTerm":
        key = mode.lower()
        if key not in VIXTERM_MODE_REGISTRY:
            raise ValueError(f"Unknown VIXTerm registry mode: {mode}")
        cfg = VIXTERM_MODE_REGISTRY[key].copy()
        return VIXTerm(mode=key, rule=cfg["rule"], config=cfg, **kwargs)

    def __init__(self, mode="vixterm_binary", rule="binary", config=None, **kwargs):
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

    def _compute_monthly_signals(self, prices_daily: pd.DataFrame) -> pd.DataFrame:
        """Month-end signals -> target weights. Signal date is the LAST
        trading day of the month; weights apply from the NEXT trading day."""
        eq = self.tickers["equity"]
        cash = self.tickers["cash"]
        lv = self.tickers["longvol"]

        # #26: the runner strips VIX3M as a junk ticker (_NON_TICKERS), so it
        # is absent from the supplied frame. Fall back to our own cache-backed
        # panel, which always has it.
        needed = {self.tickers["spot"], self.tickers["mid"]}
        if not needed.issubset(set(prices_daily.columns)):
            prices_daily = self._load_prices()

        vix = prices_daily[self.tickers["spot"]].astype(float)
        vix3m = prices_daily[self.tickers["mid"]].astype(float)
        slope = self._term_slope(vix3m, vix)

        # z-score and percentile are computed on the DAILY slope series
        # (252 trading days); month-end snapshots are taken afterwards.
        z_d = (slope - slope.rolling(ZSCORE_WINDOW, min_periods=ZSCORE_WINDOW).mean()) / slope.rolling(
            ZSCORE_WINDOW, min_periods=ZSCORE_WINDOW
        ).std(ddof=1)
        pct_d = slope.rolling(ZSCORE_WINDOW, min_periods=ZSCORE_WINDOW).apply(
            lambda w: pd.Series(w).rank(pct=True).iloc[-1], raw=False
        )

        def month_end(sr):
            # last VALID observation of the month (the panel carries NaN
            # weekend/holiday rows; a literal tail(1) would grab those)
            m = sr.dropna().groupby(sr.dropna().index.to_period("M")).tail(1)
            return m[~m.index.duplicated(keep="last")]

        slope_m, z_m, pct_m = month_end(slope), month_end(z_d), month_end(pct_d)
        # align the warmup-dependent series to the slope calendar so the
        # loop below can use .loc on every slope date (NaN = warming up)
        z_m = z_m.reindex(slope_m.index)
        pct_m = pct_m.reindex(slope_m.index)

        cols = sorted({eq, cash, lv})
        B = pd.DataFrame(0.0, index=slope_m.index, columns=cols)

        for date in slope_m.index:
            s = slope_m.loc[date]
            if pd.isna(s):
                continue  # slope not yet available — no weights (warmup)
            zv, p = z_m.loc[date], pct_m.loc[date]
            if self.rule in ("zscore", "gradual") and (pd.isna(zv) or pd.isna(p)):
                continue  # 252d warmup not complete
            if self.rule == "longvol" and pd.isna(prices_daily[self.tickers["longvol"]].get(date, np.nan)):
                continue  # long-vol sleeve has no price history yet — no weights
            if self.rule == "binary":
                row = {eq: 0.0, cash: 1.0} if s < 0 else {eq: 1.0, cash: 0.0}
            elif self.rule == "zscore":
                row = {eq: 0.0, cash: 1.0} if zv < -1.0 else {eq: 1.0, cash: 0.0}
            elif self.rule == "gradual":
                row = {eq: float(np.clip(p, 0.0, 1.0)), cash: float(1.0 - np.clip(p, 0.0, 1.0))}
            elif self.rule == "longvol":
                row = {lv: 1.0} if s < 0 else {eq: 1.0}
            else:
                raise ValueError(f"Unknown rule: {self.rule}")
            for t, w in row.items():
                B.loc[date, t] = w
        # rows before warmup completes stay 0 -> excluded from the run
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
        vt = pd.read_csv(ensure_cache("vixterm_cache.csv"), index_col=0, parse_dates=True).sort_index()
        if "SPY" not in px.columns or "BIL" not in px.columns:
            raise ValueError("taa_prices.csv missing SPY/BIL")
        out = px[["SPY", "BIL"]].join(pd.DataFrame({"^VIX": vix, "VIX3M": vix3m}), how="inner")
        out = out.join(vt[["VIXM"]], how="left")
        return out.dropna(subset=["SPY", "^VIX", "VIX3M"])

    def run(self, S, n_jobs=1, log_progress=True):
        if S is None:
            S = self._load_prices()
        return self.run_daily_direct(S)


def main():
    import warnings

    warnings.filterwarnings("ignore")
    from utils_plotting import compute_stats

    prices = VIXTerm._load_prices()
    rows = []
    for mode in VIXTERM_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        try:
            algo = VIXTerm.from_registry(mode)
            res = algo.run(prices)
            s = compute_stats((1 + (res.B.shift(1) * (res.X - 1)).sum(axis=1)).cumprod())
            print(
                f"  CAGR {s['CAGR']:.2%}  Sharpe {s['Sharpe']:.2f}  "
                f"MaxDD {s['MaxDD']:.2%}  ({s['Start']} -> {s['End']})"
            )
            n_def = int((res.B["BIL"] > 0.5).sum()) if "BIL" in res.B else 0
            n_lv = int((res.B["VIXM"] > 0.5).sum()) if "VIXM" in res.B else 0
            print(f"  defensive days: BIL={n_def} VIXM(longvol)={n_lv} of {len(res.B)}")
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
    out_path = os.path.join(DATA, "vixterm_validation.csv")
    pd.DataFrame(rows).to_csv(out_path, index=False)
    print(f"\nWrote {out_path}")


if __name__ == "__main__":
    main()
