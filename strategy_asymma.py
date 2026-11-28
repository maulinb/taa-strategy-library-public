#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Asymmetric Moving-Average Crossover (Chu 2017) — slow in, fast out.

SOURCE:
  - Paper/site: Chu, "Asymmetry between Uptrend and Downtrend Identification:
    A Tale of Moving Average Trading Strategy" (SSRN 2903855, 2017),
    via Quantpedia post "Analysis of Asymmetrical Moving Average for
    Buy/Sell Signals" (16 March 2017):
    https://quantpedia.com/analysis-of-asymmetrical-moving-average-for-buysell-signals/
  - Replication status: LABELED RECONSTRUCTION of the paper's core rule.
    The paper tests MA lengths for buy-signals pl in {60, 90, 120, 150}
    days on daily index data from 8 developed markets and finds a short
    sell-signal length ql in [5, 7] days is always best; asymmetric beats
    both the symmetric MA rule and buy-and-hold on the paper's sample.
  - What we implemented: index-level timing on SPY with the paper's
    asymmetric pair — ENTER long when close > SMA(120) (buy-signal length
    pl=120, the middle of the paper's tested set); EXIT to cash when
    close < SMA(6) (sell-signal length ql=6, the middle of the paper's
    recommended 5-7). Between the two MAs the prior state persists
    (hysteresis band). State is evaluated on daily closes; the portfolio
    rebalances monthly to the state at month-end. Risk-on = 100% SPY,
    defensive = 100% BIL.
  - Validation: the paper reports average-return-of-long-positions figures
    by (pl, ql) pair on 8 country indexes, not a single tradable
    CAGR/Sharpe/MaxDD — no published headline to validate against. See
    data/asymma_validation.csv for our measured stats.
  - Our deviations:
    D1. pl=120 is our choice from the paper's tested set {60,90,120,150}
        (no single winner is named; 120 is the representative middle).
    D2. Monthly rebalance of a daily-evaluated state (the paper trades on
        daily signals); the state at the last trading day of the month is
        what the portfolio holds.
    D3. Long/flat only with BIL as the flat leg; the paper evaluates long
        positions, no short leg specified.
    D4. Applied to SPY (US) rather than the paper's 8-country panel.

ALGORITHM INTUITION:
  Selloffs are faster than rallies because risk aversion makes investors
  dump longs at the first sign of a downturn, while entries are
  idiosyncratic and slow. A symmetric MA pair treats both transitions
  with the same patience and therefore exits too late. The asymmetric
  rule encodes the stylized fact directly: be slow and demanding to get
  in (price must clear a 120-day average — a real uptrend, not a bounce),
  but be hair-trigger on the way out (price slipping under a 6-day
  average means the bid has vanished — leave now). The hysteresis band
  between SMA(6) and SMA(120) is the point: it suppresses the whipsaw
  that kills symmetric crossovers in chop, because small pullbacks that
  hold above the 6-day line never trigger an exit.

WHEN IT WORKS:
  Grinding uptrends with sharp but brief shakeouts (the 6-day exit rides
  through noise that a symmetric 120/120 rule would... actually the
  reverse): sustained trends where the 120-day entry confirms late but
  the 6-day exit cuts drawdowns fast — 2008-style waterfall declines
  exit within days of the break instead of months. [inferred from paper
  results — update with observed]

WHEN IT DOESN'T:
  V-shaped whipsaws: the 6-day exit fires on the crash leg, then the
  120-day re-entry demands a full trend rebuild and misses the rebound
  (2020: out near the bottom, back in months late). Choppy range markets
  where price oscillates across the 6-day line generate repeated
  exit/re-entry friction. [inferred from strategy type — update with
  observed]

PAPER-UNIQUE ITEMS:
  - Asymmetric (pl, ql) pair (120, 6): entry patience and exit urgency are
    governed by DIFFERENT moving averages — the paper's whole contribution.
  - Hysteresis state machine rather than a single crossover line: between
    SMA(6) and SMA(120) the regime persists, which is what distinguishes
    this from strategy_goldencross.py (symmetric 50/200 cross, no memory)
    and from strategy_200dmadefense.py (single 200d MA, no band).
  - Unrelated to strategy_asymmetric.py (stress/VRP throttle) despite the
    similar filename stem — different asymmetry entirely.
  - Index-level timing (SPY vs BIL), not PIT stock selection.

DRAWDOWN ANATOMY (observed 1993-07-30 -> 2026-10-13):
  - Episode: dot-com bust: peak 1999-11-30 -> trough 2002-12-27
    (-24.6%, MaxDD) -> recovered 2004-12-22.
    Cause: grinding bear.
    Mechanism: the slow 120-day entry got long during the late-1999
    blowoff top; the 6-day exit fired repeatedly on the way down but
    each re-entry demanded a rebuilt 120-day uptrend that never came,
    so the book chopped between brief SPY exposure and BIL while the
    market ground lower. Slow-in/fast-out is expensive when the
    "uptrend" it waits for is a bear-market rally.
    Recovery: ~2 years. Lesson: the asymmetry assumes real uptrends
    exist to enter; in a grinding bear it manufactures whipsaw.
    [observed]
  - Episode: 2008 GFC: peak 2007-11-01 -> trough 2008-06-27 (-15.7%)
    -> recovered 2009-07-23.
    Cause: waterfall decline.
    Mechanism: the 6-day exit fired within days of the 2007 top — the
    paper's fast-exit working as designed — but re-entry needed
    close > 120-day SMA, which did not happen until mid-2009, so the
    strategy sat in BIL through the entire V-bottom and rebound.
    Recovery: ~1 year after trough. Lesson: the exit is the easy half;
    the 120-day re-entry is punitively slow after V-shapes (same
    failure in 2020, smaller scale).
    [observed]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (NOT edited by this file — row
    to be added by the map maintainer; search "asymma")
  - Full library run: data/final_summary_report.csv
  - Strategy-specific: data/asymma_validation.csv (written by __main__)
  - Plots: plots/ (dashboard PNGs named by strategy)

_ext MODES (Nov 25, 2026 - low-drawdown batch D2):
  - asymma_ext: BIL cash leg -> synthetic DTB3-accrued TBILL. Signals, thresholds and allocations identical to the original. Full-window 7.00%/0.7099/-18.72% (1993-07-30->2026-11-23). Overlap vs original: +0.07pp CAGR. No discrepancy.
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
    "csv": ["asymma_validation.csv", "taa_prices.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
TAA_PRICES = os.path.join(DATA, "taa_prices.csv")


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


# Per-algorithm ticker roles.
_TICKERS = {
    "equity": "SPY",  # risk-on asset
    "cash": "BIL",  # defensive leg when the fast exit fires
}

# ============================================================
# ASYMMETRIC-MA MODE REGISTRY
# ============================================================
ASYMMA_MODE_REGISTRY = {
    "asymma": {
        "tickers": _TICKERS,
        "label": "Asymmetric MA (Chu 2017): enter SPY above 120d SMA, exit below 6d SMA",
        "buy_ma": 120,  # pl: buy-signal MA length (paper's tested set {60,90,120,150})
        "sell_ma": 6,  # ql: sell-signal MA length (paper's recommended 5-7)
        "citation": (
            "Chu (2017, SSRN 2903855): distinct MA lengths for uptrend vs "
            "downtrend identification — slow 120d entry, fast 6d exit, "
            "hysteresis between. Labeled reconstruction."
        ),
    },
    # _ext mode (low-drawdown extension, Nov 25 2026, batch D2): the held
    # BIL cash leg (defensive when the fast exit fires) is the synthetic
    # DTB3-accrued T-bill series ("TBILL", built in run() from FRED
    # DTB3 — same construction as strategy_shu_jump.py), so the track
    # record extends to the first 120d-entry signal (1993-07-21) with no
    # duration change. The (120, 6) pair, hysteresis, and monthly
    # rebalance are identical to the original; only the cash leg's
    # return series changes (DTB3 ≈ BIL + ~0.13pp/yr, the fund's expense
    # ratio — measured overlap cost in the docstring).
    "asymma_ext": {
        "tickers": {"equity": "SPY", "cash": "TBILL"},
        "label": "Asymmetric MA, extended (Chu 2017, DTB3 cash)",
        "buy_ma": 120,
        "sell_ma": 6,
        "fred": ["DTB3"],
        "citation": (
            "Chu (2017, SSRN 2903855): distinct MA lengths for uptrend vs "
            "downtrend identification — slow 120d entry, fast 6d exit, "
            "hysteresis between. Labeled reconstruction. _ext: held cash "
            "is the DTB3-accrued synthetic T-bill series, not the BIL fund."
        ),
    },
}

MODE_REGISTRY = ASYMMA_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"AsymmetricMA": ["asymma", "asymma_ext"]}


class AsymmetricMA(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "AsymmetricMA":
        key = mode.lower()
        if key not in ASYMMA_MODE_REGISTRY:
            raise ValueError(f"Unknown AsymmetricMA mode: {mode}")
        cfg = ASYMMA_MODE_REGISTRY[key].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return AsymmetricMA(
            tickers=tickers,
            mode=key,
            buy_ma=kwargs.pop("buy_ma", cfg.get("buy_ma", 120)),
            sell_ma=kwargs.pop("sell_ma", cfg.get("sell_ma", 6)),
            **kwargs,
        )

    def __init__(self, tickers, mode="asymma", buy_ma=120, sell_ma=6, **kwargs):
        super().__init__(min_history_months=12, **kwargs)
        self.tickers = dict(tickers)
        self.mode = mode
        self.buy_ma = int(buy_ma)
        self.sell_ma = int(sell_ma)
        self.equity = self.tickers["equity"]
        self.cash = self.tickers["cash"]
        self.investable = []

    def _load_prices(self):
        px = pd.read_csv(TAA_PRICES, index_col=0, parse_dates=True).astype(float)
        px = px.sort_index()
        needed = {self.equity, self.cash}
        missing = [t for t in needed if t not in px.columns]
        if missing:
            raise ValueError(f"taa_prices.csv missing: {missing}")
        return px

    def _compute_monthly_weights(self, px_daily):
        """Daily asymmetric state machine, sampled at month-ends.

        state = 1 (risk-on) while close > SMA(buy_ma) persists;
        state = 0 (defensive) once close < SMA(sell_ma); between the two
        the prior state is kept (hysteresis). No lookahead: state on day t
        uses only closes <= t.
        """
        px = px_daily[self.equity].dropna()
        ma_buy = px.rolling(self.buy_ma).mean()
        ma_sell = px.rolling(self.sell_ma).mean()

        # Daily state series aligned to the full daily index.
        state = pd.Series(np.nan, index=px_daily.index, dtype=float)
        cur = 0.0
        started = False
        for d in px.index:
            b = ma_buy.loc[d]
            s = ma_sell.loc[d]
            c = px.loc[d]
            if not (np.isfinite(b) and np.isfinite(s) and np.isfinite(c)):
                continue
            if not started:
                # Initialize from position (avoid a long artificial flat).
                cur = 1.0 if c > b else 0.0
                started = True
            else:
                if cur == 0.0 and c > b:
                    cur = 1.0  # slow entry: clear the long MA
                elif cur == 1.0 and c < s:
                    cur = 0.0  # fast exit: lost the short MA
            state.loc[d] = cur
        state = state.ffill()

        months = (
            px_daily[px_daily.notna().any(axis=1)]
            .groupby(px_daily[px_daily.notna().any(axis=1)].index.to_period("M"))
            .tail(1)
            .index
        )  # last tradable day of each month (signal dates must be trading days)
        cols = sorted(set(px_daily.columns))
        B = pd.DataFrame(0.0, index=months, columns=cols)
        self.investable = cols

        first_valid = state.dropna().index.min()
        if pd.isna(first_valid):
            return B

        for rdate in months:
            if rdate < first_valid:
                continue
            # Last daily observation on or before month-end (no lookahead)
            d = state.index[state.index <= rdate].max()
            if pd.isna(d):
                continue
            st = state.loc[d]
            if not np.isfinite(st):
                continue
            if st == 1.0:
                B.loc[rdate, self.equity] = 1.0
            else:
                B.loc[rdate, self.cash] = 1.0

        # Trim pre-history: no weights before first valid signal
        active = B.sum(axis=1) > 1e-12
        if not active.any():
            return B
        first_r = B.index[active][0]
        B = B.loc[first_r:].reindex(months).ffill().fillna(0.0)

        sums = B.sum(axis=1)
        bad = active & ~np.isclose(sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"AsymmetricMA weights do not sum to 1.0. First bad: {B.index[bad][0]}")
        return B

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0) -> AlgoResult:
        px = prices_daily if prices_daily is not None else self._load_prices()
        B_m = self._compute_monthly_weights(px)
        start = B_m[B_m.sum(axis=1) > 1e-12].index.min()
        px = px.loc[start:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        keep = [c for c in self.investable if c in px.columns]
        X_d, B_m = X_d[keep], B_m[keep]
        # Convention A: B_d[t] = weights decided at close t (no lookahead);
        # the runner's B.shift(1) applies the one-day execution lag.
        B_d = B_m.reindex(px.index).ffill().fillna(0.0)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        if self.cash == "TBILL":
            # _ext mode: the held cash leg is the synthetic DTB3-accrued
            # T-bill series, built here over the handed panel's index.
            # Select the equity column only first, so no stale BIL column
            # rides along into run_daily_direct's weights. Originals
            # (cash == "BIL") are untouched.
            S = S[[self.equity]].copy()
            S[self.cash] = _synthetic_tbill_prices(S.index, _load_dtb3())
        return self.run_daily_direct(S)


def main():
    import warnings

    warnings.filterwarnings("ignore")
    from utils_plotting import compute_stats

    rows = []
    for mode in ASYMMA_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        try:
            algo = AsymmetricMA.from_registry(mode)
            res = algo.run(None)
            s = compute_stats((1 + (res.B.shift(1) * (res.X - 1)).sum(axis=1)).cumprod())
            print(
                f"  CAGR {s['CAGR']:.2%}  Sharpe {s['Sharpe']:.2f}  "
                f"MaxDD {s['MaxDD']:.2%}  "
                f"({s['Start']} -> {s['End']})"
            )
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
            rows.append({"mode": mode, "CAGR": None, "error": str(e)})
    out_path = os.path.join(DATA, "asymma_validation.csv")
    pd.DataFrame(rows).to_csv(out_path, index=False)
    print(f"\nWrote {out_path}")


if __name__ == "__main__":
    main()
