#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Valuation-Boundary Time-Series Momentum (Suominen & Hjalmarsson 2026).

SOURCE:
  - Paper: Matti Suominen & Erik Hjalmarsson, "Boundaries of Time
    Series Momentum", SSRN 6867878, posted June 2026 (49 pp).
  - Public summaries read: Quantpedia article "Boundaries of Time
    Series Momentum" (28 Aug 2026,
    https://quantpedia.com/boundaries-of-time-series-momentum/) and the
    SSRN abstract page. The SSRN full-text PDF is download-gated;
    the exact "Boundaries" variable construction was therefore NOT
    independently verified from the paper text.
  - Replication status: LABELED RECONSTRUCTION. Paper finding: equity
    time-series momentum performs well in mid-valuation regimes but
    breaks down near historical valuation extremes, where the direction
    of the equity market commonly turns; controlling for 12-month
    equity return reversals when valuation measures are near their
    10- or 20-year historical extremes raises the R^2 of a predictive
    regression of TSM returns by ~550%. Valuation anchors: Shiller's
    CAPE, aggregate dividend yield, and the government bond yield-curve
    slope (term spread), each measured against 10-/20-year extremes.
  - What we implemented: 12-month TSM on SPY (long if 12m return > 0,
    else BIL) plus a "Boundaries" regime flag: HIGH when any anchor is
    in the top or bottom decile of its trailing window — CAPE: 20y
    window (top/bottom decile); SPY TTM dividend yield: 10y window;
    12-month moving average of the 10y-2y term spread: 20y window.
    All anchors are lagged one month (publication lag); all percentile
    ranks are trailing (causal). When the flag is HIGH the overlay
    either exits to cash (boundaries_cash, boundaries2_cash) or flips
    the TSM position contrarian (boundaries_reversal) — the flip
    implements the paper's documented "12-month equity return reversals
    in extreme valuation regimes".
  - Our deviations: decile tails, window lengths (20y/10y/20y), the
    1-month publication lag, the 12m MA smoothing of the term spread,
    and the exact overlay actions (exit vs flip) are OUR SPEC — the
    paper's "Boundaries" variable parametrization could not be read
    from the open summary. Paper backtests to ~1927 (index data) and
    20 international markets; ours is SPY-only from real tickers.
    The paper's TSM is on the equity market; we use SPY raw 12m return.
  - Validation: run `python3 strategy_tsmboundaries.py`; per-mode CSV at
    data/tsmboundaries_validation_20261012.csv (gitignored, regenerable).

ALGORITHM INTUITION:
  Time-series momentum is a bet that trends continue. Suominen &
  Hjalmarsson's finding is that this bet has macro boundaries: when
  valuation anchors sit in mid-range, the economy is in a normal
  business cycle and trends persist; when CAPE, dividend yield, or the
  yield-curve slope stretch toward their 10- to 20-year extremes,
  prices are reflecting a macro turning point, past equity returns
  start moving the economy (growth, recession risk, monetary policy
  become tightly linked to prior returns), and the trend fractures
  into a sharp 12-month reversal. The strategy is therefore plain
  12m TSM in normal times with a valuation-boundary circuit breaker:
  when any anchor hits an extreme, stop chasing the trend (exit to
  cash) or fade it (flip contrarian).

WHEN IT WORKS:
  Mid-valuation regimes where trends run to completion — the long
  2012-2019 and 2023-2025 equity grinds: boundaries quiet, base TSM
  rides, overlays do nothing. The boundary overlay earns its keep at
  valuation extremes that precede reversals: the 2000 dot-com peak
  (CAPE top decile) and the 2007 pre-GFC top, where exiting/fading
  the late-bull TSM position dodges the subsequent drawdown.
  [paper claim + inferred from design]

WHEN IT DOESN'T (observed, 2007-2026):
  The boundary flag is sparse, not surgical: active 31.6% of months
  since 2007, firing only 5 months in the 2007-2009 GFC window (May,
  Jul, Aug 2007 pre-crash; Nov-Dec 2009 after) and flickering on/off
  through 2020. The overlays therefore pay a steady cost — sitting in
  cash (or contrarian) through bull months when the flag fires early,
  late, or on a non-crisis extreme — while catching only part of the
  real crashes. Net (2007-06-01 -> 2026-10-12): boundaries_cash
  6.86%/0.60 vs base 10.60%/0.72, with MaxDD cut only -33.7% -> -28.3%.
  Valuation-driven overrides add nothing in mid-regime whipsaws where
  no boundary is ever crossed, and extremes that keep extending (CAPE
  top-decile for years) strand the overlay out of position.
  [observed]

PAPER-UNIQUE ITEMS:
  - Valuation anchors are the macro trio named in the paper — CAPE,
    aggregate dividend yield, yield-curve slope — not price-based
    regime signals.
  - Boundaries are defined against 10-/20-year historical extremes
    (trailing percentile ranks, both tails: extremes on either side
    kill momentum per the paper), not against fixed thresholds.
  - The term spread enters as a moving average (the paper uses moving
    averages of the term spread), not the raw monthly print.
  - The reversal mode implements the paper's documented mechanism —
    "large absolute 12-month returns negatively predict momentum
    returns" near extremes — as a literal position flip, which is
    more aggressive than the paper's R^2 regressions imply.

DRAWDOWN ANATOMY (observed, 2007-06-01 -> 2026-10-12):
  All four modes share the same trough date, 2020-03-23: tsm_base
  -33.72%, boundaries_cash -28.32%, boundaries_reversal -28.32%,
  boundaries2_cash -33.72%. The boundary flag was active in
  Dec 2019-Jan 2020 (term-spread extreme), so the cash/reversal
  overlays entered the COVID crash flat and re-entered late — a
  partial dodge, not an escape. The 2008-09 crash: flag fired
  May/Jul/Aug 2007 (CAPE top-decile pre-peak) but was OFF through
  Sep 2008-Mar 2009, so no protection during the main GFC drawdown
  (the base mode's GFC trough was shallower than 2020's). Lesson:
  valuation extremes are early and sticky — they precede crashes by
  months and persist after, so a binary boundary overlay earns only
  a ~5pp MaxDD reduction while costing ~3.7pp CAGR.
  [observed]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "tsmboundaries")
  - Full library run: data/final_summary_report.csv (after next run)
  - Strategy-specific: data/tsmboundaries_validation_20261012.csv
    (written by __main__; gitignored, regenerate with
    `python3 strategy_tsmboundaries.py`)
  - Plots: plots/ (dashboard PNGs named by strategy)

_ext MODES (Nov 25, 2026 - low-drawdown batch D2):
  - boundaries_cash_ext: BIL cash leg -> synthetic DTB3-accrued TBILL. Signals, thresholds and allocations identical to the original. Full-window 8.56%/0.7117/-28.32% (1993-01-29->2026-11-23). Overlap vs original: -0.76pp (+0.06pp post-warmup) CAGR. KNOWN DISCREPANCY: original warmup is 100% cash by construction (NaN>0 is False); _ext is the honest series.
  - boundaries_reversal_ext: BIL cash leg -> synthetic DTB3-accrued TBILL. Signals, thresholds and allocations identical to the original. Full-window 8.59%/0.6695/-28.32% (1993-01-29->2026-11-23). Overlap vs original: -0.90pp (+0.06pp post-warmup) CAGR. KNOWN DISCREPANCY: same warmup-cash artifact as boundaries_cash_ext.
  Cash leg construction (all _ext modes): synthetic DTB3-accrued T-bill
  series (TBILL) built from FRED DTB3 via load_fred_with_fallback
  (force_local=True), monthly rate DTB3%/12 spread geometrically across
  trading days, accruing at the prior month-end rate (PIT-fixed; same
  construction as strategy_shu_jump.py). Standalone check 2007-05-30 to
  2026-11-23: TBILL 1.52% vs BIL 1.41%/yr (+0.11pp, expense-ratio level).
  Originals untouched by construction.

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
from functools import lru_cache

import numpy as np
import pandas as pd

from algo import Algo
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "SPY"],
    "fmp": [],
    "fred": ["DTB3"],
    "parquet": [],
    "csv": [
        "cape_monthly.csv",
        "carry_divyields.csv",
        "taa_prices.csv",
        "tsmboundaries_validation_20261012.csv",
        "yieldcurve_spread.csv",
    ],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")


def _repo_data_path(*parts):
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", *parts)


@lru_cache(maxsize=1)
def _load_dtb3():
    """Daily 3-month T-bill rate (annualized %, FRED DTB3), local cache."""
    from data_loader import load_fred_with_fallback

    dtb3 = load_fred_with_fallback("DTB3", csv_path=_repo_data_path("fred_cache.csv"), force_local=True)
    if dtb3 is None or dtb3.dropna().empty:
        raise ValueError("FRED DTB3 unavailable — cannot build T-bill leg.")
    return dtb3.ffill()


def _synthetic_tbill_prices(dates: pd.DatetimeIndex, dtb3: pd.Series) -> pd.Series:
    """Daily synthetic T-bill total-return price series.

    Same PIT-fixed construction as strategy_shu_jump.py: monthly simple
    return = (DTB3 annualized %) / 12, spread evenly (geometric) across
    the month's trading days, accruing at the rate observed at the end of
    month m-1 — the rate actually known when month m begins. Validated
    Nov 2026: 1.52% CAGR vs BIL's 1.39% over 2007-05-30→2026-11-10
    (gap ≈ BIL's expense ratio; the synthetic series carries no fund fee).
    """
    dtb3 = dtb3.reindex(dates).ffill().bfill()
    me = dtb3.dropna(how="all").groupby(dtb3.dropna(how="all").index.to_period("M")).tail(1)
    me.index = pd.DatetimeIndex(me.index).to_period("M").to_timestamp("M")
    monthly_ret = me / 100.0 / 12.0
    # Shift by one month: month m's accrual uses month m-1's month-end
    # rate. The first month has no prior rate; the bfill below covers
    # that single edge month.
    monthly_ret = monthly_ret.set_axis(monthly_ret.index.to_period("M")).shift(1)
    monthly_ret.index = monthly_ret.index.to_timestamp("M")
    month_end = dates.to_period("M").to_timestamp("M")
    months = pd.DatetimeIndex(sorted(set(month_end)))
    r_m = monthly_ret.reindex(months).ffill().bfill()
    n_days = month_end.value_counts()
    r_m_day = r_m.reindex(month_end).to_numpy()
    n_day = n_days.reindex(month_end).to_numpy()
    r_d = (1.0 + r_m_day) ** (1.0 / n_day) - 1.0
    return pd.Series(1.0 + r_d, index=dates).cumprod()


TAA_PRICES = os.path.join(DATA, "taa_prices.csv")
CAPE_CSV = os.path.join(DATA, "cape_monthly.csv")
DIVYLD_CSV = os.path.join(DATA, "carry_divyields.csv")
SPREAD_CSV = os.path.join(DATA, "yieldcurve_spread.csv")

# Paper-informed spec choices (ours; the paper text was not open):
CAPE_WIN = 240  # 20y trailing window for CAPE percentile
DY_WIN = 120  # 10y trailing window for dividend-yield percentile
SPREAD_WIN = 240  # 20y trailing window for term-spread percentile
SPREAD_MA = 12  # paper uses moving averages of the term spread
TAIL = 0.10  # extreme = top/bottom decile
TSM_LB = 12  # 12-month TSM lookback (paper's horizon)
ANCHOR_LAG = 1  # 1-month publication lag on all anchors

_TICKERS = {"equity": "SPY", "cash": "BIL"}


def _pct_rank_trailing(x: pd.Series, window: int) -> pd.Series:
    """Causal trailing percentile rank: rank of x_t within the past
    `window` observations (inclusive of t), mapped to [0,1]."""
    r = x.rolling(window, min_periods=window).apply(lambda w: pd.Series(w).rank(pct=True).iloc[-1], raw=False)
    return r


def _extreme_flag(ranks: pd.Series, tail: float = TAIL) -> pd.Series:
    return (ranks >= 1.0 - tail) | (ranks <= tail)


TSMBOUNDARIES_MODE_REGISTRY = {
    "tsm_base": {
        "tickers": _TICKERS,
        "label": "12m TSM on SPY (no boundary overlay)",
        "citation": ("Suominen & Hjalmarsson 2026, base case: 12m time-series momentum on the equity market."),
    },
    "boundaries_cash": {
        "tickers": _TICKERS,
        "label": "12m TSM; boundary HIGH (CAPE|DY|spread extreme) -> BIL",
        "citation": ("Our overlay: scale risk to zero at valuation boundaries (paper's practitioner takeaway)."),
    },
    "boundaries_reversal": {
        "tickers": _TICKERS,
        "label": "12m TSM; boundary HIGH -> flip position (contrarian)",
        "citation": (
            "Our overlay: fade the trend at boundaries (paper's '12m equity return reversals in extreme regimes')."
        ),
    },
    "boundaries2_cash": {
        "tickers": _TICKERS,
        "label": ("12m TSM; boundary HIGH (CAPE|spread only, longer history) -> BIL"),
        "citation": (
            "Long-history variant: drops the 2000+ dividend-yield anchor so the test starts ~2008 and covers the GFC."
        ),
    },
    # _ext modes (low-drawdown extension, Nov 25 2026, batch D2): the held
    # BIL cash leg is the synthetic DTB3-accrued T-bill series ("TBILL",
    # built in run() from FRED DTB3 — same construction as
    # strategy_shu_jump.py), so the track record extends to SPY inception
    # (1993-01-29; first 12m-TSM signal ~1994-01) with no duration
    # change. Boundary flags, TSM rule, and overlay actions are identical
    # to the originals; only the cash leg's return series changes (DTB3 ≈
    # BIL + ~0.13pp/yr, the fund's expense ratio — measured overlap cost
    # in the docstring).
    "boundaries_cash_ext": {
        "tickers": {"equity": "SPY", "cash": "TBILL"},
        "label": "12m TSM; boundary HIGH (CAPE|DY|spread extreme) -> TBILL",
        "fred": ["DTB3"],
        "citation": (
            "Our overlay: scale risk to zero at valuation boundaries (paper's practitioner takeaway). "
            "_ext: held cash is the DTB3-accrued synthetic T-bill series, not the BIL fund."
        ),
    },
    "boundaries_reversal_ext": {
        "tickers": {"equity": "SPY", "cash": "TBILL"},
        "label": "12m TSM; boundary HIGH -> flip position (contrarian), TBILL cash",
        "fred": ["DTB3"],
        "citation": (
            "Our overlay: fade the trend at boundaries (paper's '12m equity return reversals in extreme regimes'). "
            "_ext: held cash is the DTB3-accrued synthetic T-bill series, not the BIL fund."
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {
    "TSMBoundaries": [
        "tsm_base",
        "boundaries_cash",
        "boundaries_reversal",
        "boundaries2_cash",
        "boundaries_cash_ext",
        "boundaries_reversal_ext",
    ]
}


class TSMBoundaries(Algo):
    """Valuation-boundary-gated 12m time-series momentum on SPY."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "TSMBoundaries":
        key = mode.lower()
        if key not in TSMBOUNDARIES_MODE_REGISTRY:
            raise ValueError(f"Unknown TSMBoundaries mode: {mode}")
        cfg = TSMBOUNDARIES_MODE_REGISTRY[key].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return TSMBoundaries(tickers=tickers, mode=key, **kwargs)

    def __init__(self, tickers, mode="tsm_base", **kwargs):
        super().__init__(min_history_months=15, **kwargs)
        self.tickers = dict(tickers)
        self.mode = mode
        self.equity = self.tickers["equity"]
        self.cash = self.tickers["cash"]
        self.investable = [self.equity, self.cash]

    # ---------- data ----------
    def _load_prices(self):
        # on_bad_lines="skip": a concurrent pull can leave ragged rows.
        px = pd.read_csv(TAA_PRICES, index_col=0, parse_dates=True, on_bad_lines="skip").astype(float)
        # The cache carries one corrupt row ("7676" as the date); coerce
        # and drop it rather than crashing.
        ts = pd.to_datetime(px.index, format="mixed", errors="coerce")
        px = px[ts.notna()]
        px.index = ts[ts.notna()]
        px = px.sort_index()
        # The cache can be mid-refresh by a concurrent pull: dedupe dates.
        px = px[~px.index.duplicated(keep="last")]
        cols = [self.equity, self.cash]
        missing = [t for t in cols if t not in px.columns]
        if missing:
            raise ValueError(f"taa_prices.csv missing: {missing}")
        return px[cols].dropna()

    @staticmethod
    def _load_anchors():
        cape = pd.read_csv(CAPE_CSV, index_col=0, parse_dates=True)
        cape.index = pd.to_datetime(cape.index)
        cape = cape["CAPE"].sort_index().astype(float)
        dy = pd.read_csv(DIVYLD_CSV, index_col=0, parse_dates=True)
        dy.index = pd.to_datetime(dy.index)
        dy = dy["SPY"].sort_index().astype(float).dropna()
        spr = pd.read_csv(SPREAD_CSV, index_col=0, parse_dates=True)
        spr.index = pd.to_datetime(spr.index)
        spr = spr["spread_10y2y"].sort_index().astype(float).dropna()
        spr_ma = spr.rolling(SPREAD_MA).mean()
        # One-month publication lag on every anchor.
        return (cape.shift(ANCHOR_LAG), dy.shift(ANCHOR_LAG), spr_ma.shift(ANCHOR_LAG))

    def _boundaries_flag(self, months: pd.DatetimeIndex):
        """HIGH (=True) when any anchor sits at a 10-/20-year extreme.
        All inputs causal: trailing windows + publication lag applied."""
        cape, dy, spr_ma = self._load_anchors()
        r_cape = _pct_rank_trailing(cape, CAPE_WIN)
        r_dy = _pct_rank_trailing(dy, DY_WIN)
        r_spr = _pct_rank_trailing(spr_ma, SPREAD_WIN)
        full = pd.DataFrame(
            {
                "cape": _extreme_flag(r_cape),
                "dy": _extreme_flag(r_dy),
                "spr": _extreme_flag(r_spr),
            }
        )
        full3 = full[["cape", "dy", "spr"]].any(axis=1)
        full2 = full[["cape", "spr"]].any(axis=1)
        idx = months
        f3 = full3.reindex(idx)
        f2 = full2.reindex(idx)
        return (
            f3.fillna(False).infer_objects(copy=False).astype(bool),
            f2.fillna(False).infer_objects(copy=False).astype(bool),
        )

    # ---------- weights ----------
    def _compute_monthly(self, px):
        prices_m = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1)
        # prices_m keeps the original DatetimeIndex (last trading day).
        # Drop a trailing incomplete month (partial-month signal).
        last = prices_m.index[-1]
        if last != last + pd.offsets.BMonthEnd(0):
            prices_m = prices_m.iloc[:-1]
        tsm_ret = prices_m[self.equity].pct_change(TSM_LB)
        tsm_long = tsm_ret > 0
        b3, b2 = self._boundaries_flag(prices_m.index)

        B = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)
        w_eq = pd.Series(np.nan, index=prices_m.index)
        ok = tsm_long.notna()
        # _ext modes run their base mode's overlay (same rule, DTB3 cash
        # leg); the registry key keeps the _ext identity in res.mode.
        _m = self.mode[:-4] if self.mode.endswith("_ext") else self.mode
        if _m == "tsm_base":
            w_eq = tsm_long.astype(float).where(ok)
        elif _m == "boundaries_cash":
            w_eq = (tsm_long & ~b3).astype(float).where(ok)
        elif _m == "boundaries_reversal":
            w_eq = (tsm_long ^ b3).astype(float).where(ok)
        elif _m == "boundaries2_cash":
            w_eq = (tsm_long & ~b2).astype(float).where(ok)
        else:
            raise ValueError(f"Unknown TSMBoundaries mode: {self.mode}")

        B[self.equity] = w_eq
        B[self.cash] = 1.0 - w_eq
        # Trim warmup: no weights before the first valid signal.
        ok2 = B[self.equity].notna()
        if not ok2.any():
            return B.iloc[0:0]
        start = ok2.index[ok2][0]
        B = B.loc[start:]
        sums = B.sum(axis=1)
        bad = ~np.isclose(sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"TSMBoundaries weights do not sum to 1.0. First bad: {B.index[bad][0]}")
        return B

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0) -> AlgoResult:
        px = prices_daily if prices_daily is not None else self._load_prices()
        B_m = self._compute_monthly(px)
        if len(B_m) == 0:
            raise RuntimeError("TSMBoundaries: no valid weights (check data).")
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        combined = B_m.index.union(px.index).sort_values()
        # Convention A (2026-10-15 #138 fix): B[t] = weights DECIDED at
        # close t. The runner's B.shift(1) applies the one trading-day
        # execution lag. (The inner .shift(1) used to bake the lag into
        # the returned B, so the runner double-lagged by two days.)
        B_d = B_m.reindex(combined).ffill().reindex(px.index)
        # No weights before first valid monthly signal.
        B_d = B_d.loc[B_m.index[0] :].fillna(0.0)
        B_d = B_d.reindex(columns=self.investable)
        X_d = X_d.loc[B_d.index]
        res = AlgoResult(X_d, B_d[self.investable], initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        if self.cash == "TBILL":
            # _ext modes: the held cash leg is the synthetic DTB3-accrued
            # T-bill series, built here over the handed panel's index.
            # Select the equity column only first, so no stale BIL column
            # rides along into run_daily_direct's X. Originals
            # (cash == "BIL") are untouched.
            S = S[[self.equity]].copy()
            S[self.cash] = _synthetic_tbill_prices(S.index, _load_dtb3())
        return self.run_daily_direct(S)


def main():
    import warnings

    warnings.filterwarnings("ignore")
    from utils_plotting import compute_stats

    rows = []
    for mode in TSMBOUNDARIES_MODE_REGISTRY:
        algo = TSMBoundaries.from_registry(mode)
        res = algo.run(None)
        active = res.B.sum(axis=1) > 1e-12
        first = active[active].index[0]
        # Convention A: B holds decision-date weights; the runner applies
        # B.shift(1). main() previously used unshifted B (1-day lookahead
        # in the printed stats; the engine was already correct).
        rets = (res.B.shift(1).fillna(0.0) * (res.X - 1)).sum(axis=1).loc[first:]
        eq = (1 + rets).cumprod()
        st = compute_stats(eq)
        rows.append(
            {
                "mode": mode,
                "start": str(eq.index[0].date()),
                "end": str(eq.index[-1].date()),
                "CAGR": round(float(st["CAGR"]), 4),
                "Sharpe": round(float(st["Sharpe"]), 3),
                "MaxDD": round(float(st["MaxDD"]), 4),
            }
        )
        print(
            f"{mode:22s} {eq.index[0].date()}->{eq.index[-1].date()} "
            f"CAGR {st['CAGR']:.2%} Sharpe {st['Sharpe']:.2f} "
            f"MaxDD {st['MaxDD']:.2%}"
        )
    out = pd.DataFrame(rows)
    path = os.path.join(DATA, "tsmboundaries_validation_20261012.csv")
    out.to_csv(path, index=False)
    print("wrote", path)


if __name__ == "__main__":
    main()
