#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MOMENTUM STOCK SELECTION — configurable cross-sectional momentum sleeve.
--------------------------------------------------------------------------
Picks top-N stocks by momentum from a point-in-time index universe
(S&P 500 / Nasdaq-100 / Dow 30 via data/investable_universe.py), with
configurable lookback, hold period, concentration, and an absolute-momentum
cash filter.

SURVIVORSHIP BIAS WARNING (Oct 10, 2026):
  These modes use point-in-time index membership (see
  data/investable_universe.py), which removes the classic survivorship bias
  of backtesting on CURRENT constituents. But the bias is only as good as
  the price data: delisted/removed stocks need price history to be
  tradeable in the backtest, and FMP only has pre-2021 prices for ~52% of
  historical tickers (~60% coverage overall).
  Measured impact (strategy_stockpick_pit.py, Oct 2026): momentum-only
  24.26% CAGR on current constituents -> 13.74% on ever-members (-10.5pp);
  Piotroski+momentum 18.03% -> 12.72% (-5.3pp). Treat the CAGRs below as
  UPPER BOUNDS — the true bias-free numbers are lower, and the remaining
  uncovered delisted names skew surviving results upward.

SOURCE:
  - Paper/site: Original research — configurable momentum stock-selection
    sleeve built for the library (Oct 2026). Draws on Jegadeesh & Titman
    (1993, JF) for cross-sectional momentum, and Keller's 13612U convention
    (strategy_haa3.py) for the multi-horizon composite legs.
  - URL: n/a (original research)
  - Status: original research
  - What we implemented: monthly (or lower-frequency) rebalance; rank index
    members by momentum score; equal-weight top N; optional absolute filter
    (score < 0 -> BIL for that slot); forced liquidation on index removal.
  - Our deviations: n/a — original research; lookback/hold grid is OUR SPEC.
  - Validation: see WHERE TO FIND RESULTS.

ALGORITHM INTUITION:
  Cross-sectional momentum: stocks that outperformed their index peers over
  the formation window tend to keep outperforming over the holding window.
  The strategy bets that relative-strength persistence (the Jegadeesh-Titman
  effect) survives transaction-free monthly rebalancing, and that an absolute
  filter (no long positions in negative-momentum names) trims the left tail
  in bear markets by parking those slots in T-bills.

WHEN IT WORKS:
  Trending markets with dispersion — when winners keep winning and the
  cross-sectional spread is wide (e.g., 2017-2021 large-cap momentum run).
  Lower-frequency holds (3m/12m) work when trends persist for quarters.

WHEN IT DOESN'T:
  Sharp reversals and V-shaped recoveries — momentum loads the pre-crash
  winners, then holds them through the drawdown (Mar 2020 archetype).
  High-turnover monthly holds bleed in choppy, rotation-heavy markets.
  See DRAWDOWN ANATOMY.

PAPER-UNIQUE ITEMS:
  - Fixed lookbacks skip the most recent month (3-1, 6-1, 12-1), the
    Jegadeesh-Titman convention to dodge 1-month reversal.
  - 13612 composites do NOT skip (Keller convention): r1/r3/r6/r12 all end
    at month-end t. 13612U = equal-weight; 13612W = recency-tilted
    [0.4, 0.3, 0.2, 0.1] (OUR SPEC).
  - Absolute filter: ranking score < 0 -> that 1/N slot goes to BIL
    (not pro-rated across survivors).
  - Universe is point-in-time (members_on), not current constituents —
    no survivorship bias by construction.
  - Forced liquidation: a holding removed from the index is excluded from
    the next rebalance's candidate set (automatic sale).

DRAWDOWN ANATOMY:
  (Populated from validation; see data/stockmom_validation.csv.)
  - Momentum-crash episodes: after sharp market reversals the sleeve holds
    stale winners into the drawdown; recovery lags until the ranking
    refreshes. Mechanism: ranking is backward-looking by construction.
  - Bear-market grind: without the absolute filter, the sleeve stays fully
    invested in "least-bad" names; the filter converts these slots to BIL.
  - Observed vs inferred: inferred from strategy type until validation
    populates specific episodes.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "strategy_stockmom.py")
  - Full library run: data/final_summary_report.csv
  - Strategy-specific: data/stockmom_validation.csv
  - Plots: plots/ (dashboard PNGs named by strategy)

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
import warnings

import numpy as np
import pandas as pd

from algo import Algo
from result import AlgoResult
from trading_calendar import month_end

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "data"))
from investable_universe import members_on  # noqa: E402

from data.ensure_cache import ensure_cache  # noqa: E402
from taa_common.loaders import main_plus_pit_panel

# DATA_SOURCES (#41/#43, Nov 2026): this module loads its own panel and
# ignores the runner panel (run() -> run_daily_direct(None)), but the
# runner's declare-then-use rule (d844a2d9) fails any module without a
# declaration. Declared sources are the data the code actually reads:
# cash tickers BIL/VFISX (yahoo), S&P 500 price + PIT-membership panels,
# and the BIL/VFISX daily cash series. No logic change — the runner panel
# is still ignored; this only unblocks the runner.
DATA_SOURCES = {
    "yahoo": ["BIL", "VFISX"],
    "fmp": [],
    "fred": [],
    "parquet": ["sp500_prices.parquet", "sp500_pit_prices.parquet"],
    "csv": ["taa_prices.csv", "vfisx_daily.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")

# 13612W recency-tilted weights for (r1, r3, r6, r12) — OUR SPEC
W13612 = np.array([0.4, 0.3, 0.2, 0.1])

# Hold schedules: which month-ends trigger a rebalance
HOLD_MONTHS = {
    "1m": None,  # every month-end
    "3m": (3, 6, 9, 12),  # quarter-ends
    "6m": (6, 12),  # half-year ends
    "12m": (12,),  # year-end
}


# ============================================================
# MODE REGISTRY — phased build
# Phase 1: lookback sweep (sp500, 1m hold, top 25, abs filter)
# Phase 2: hold sweep on best 2 lookbacks (added after Phase 1 results)
# Phase 3: concentration + universe on best config (added after Phase 2)
# Phase 4: absolute filter A/B on best config (added after Phase 3)
# ============================================================
def _m(label, **kw):
    d = {"label": label}
    d.update(kw)
    return d


def _lb_mode(lb):
    lb_name = {"13612w": "13612W (recency-tilted)", "13612u": "13612U (equal-weight)"}.get(lb, f"{lb}-1")
    return _m(
        f"S&P 500, {lb_name} momentum, monthly hold, top 25, absolute filter",
        index="sp500",
        lookback=lb,
        hold="1m",
        top_n=25,
        abs_filter=True,
    )


STOCKMOM_MODE_REGISTRY = {
    f"mom_sp500_lb{lb}_h1m_n25_abs": _lb_mode(lb)
    for lb in ["3", "4", "5", "6", "7", "8", "9", "10", "11", "12", "13612w", "13612u"]
}

# Alias expected by the runner's discovery convention
MODE_REGISTRY = STOCKMOM_MODE_REGISTRY


# ============================================================
# DATA LOADERS
# ============================================================
def load_stock_panel():
    """Combined price panel: main (current members, 1995->) overlaid with
    PIT panel (removed members, 2021->). PIT fills tickers missing from main.
    Returns daily closes DataFrame."""
    return main_plus_pit_panel(ensure_cache("sp500_prices.parquet"), ensure_cache("sp500_pit_prices.parquet"))


def load_bil_monthly():
    """BIL month-end closes from the shared TAA price CSV."""
    px = pd.read_csv(ensure_cache("taa_prices.csv"), index_col=0, parse_dates=True)
    return month_end(px["BIL"].astype(float), "last")


# ============================================================
# STRATEGY
# ============================================================
class StockMomentum(Algo):
    PRICE_TYPE = "absolute"
    # Cash-slot ticker. Override per-mode via the `cash` kwarg (e.g. "VFISX"
    # for a longer cash history than BIL). All "BIL" logic below keys off this.
    CASH = "BIL"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "StockMomentum":
        key = mode.lower()
        if key not in STOCKMOM_MODE_REGISTRY:
            raise ValueError(f"Unknown stockmom mode: {mode}")
        cfg = STOCKMOM_MODE_REGISTRY[key].copy()
        cfg.pop("label", None)
        return StockMomentum(mode=key, **cfg, **kwargs)

    def __init__(
        self,
        mode="mom_sp500_lb12_h1m_n25_abs",
        index="sp500",
        lookback="12",
        hold="1m",
        top_n=25,
        abs_filter=True,
        **kwargs,
    ):
        # 13612 needs 13 month-ends; fixed 12-1 needs 13 too (t-1 .. t-13).
        super().__init__(min_history_months=14, **kwargs)
        self.mode = mode
        self.index = index
        self.lookback = lookback
        self.hold = hold
        self.top_n = int(top_n)
        self.abs_filter = bool(abs_filter)
        self._picks = {}  # rebalance date -> list of tickers
        self._coverage = {}  # rebalance date -> (n_candidates, n_members)
        self.investable = []  # set in _compute_monthly_weights

    # --------------------------------------------------------
    def _momentum_scores(self, px_m):
        """DataFrame of momentum scores (one column per ticker).

        Fixed lookbacks (3/6/12): p(t-1)/p(t-n) - 1  (skip most recent month).
        13612 composites (Keller convention, NO skip):
            r1 = p(t)/p(t-1)-1, r3 = p(t)/p(t-3)-1,
            r6 = p(t)/p(t-6)-1, r12 = p(t)/p(t-12)-1
            13612U = mean ; 13612W = W13612-weighted mean.
        """
        lb = self.lookback
        if lb not in ("13612w", "13612u"):
            n = int(lb)  # 3..12
            if not 1 <= n <= 12:
                raise ValueError(f"Lookback out of range: {lb}")
            return px_m.shift(1) / px_m.shift(n + 1) - 1.0
        # 13612 composites
        r1 = px_m / px_m.shift(1) - 1.0
        r3 = px_m / px_m.shift(3) - 1.0
        r6 = px_m / px_m.shift(6) - 1.0
        r12 = px_m / px_m.shift(12) - 1.0
        if lb == "13612u":
            return (r1 + r3 + r6 + r12) / 4.0
        elif lb == "13612w":
            w = W13612
            return r1 * w[0] + r3 * w[1] + r6 * w[2] + r12 * w[3]
        raise ValueError(f"Unknown lookback: {lb}")

    def _rebalance_dates(self, months):
        sched = HOLD_MONTHS[self.hold]
        if sched is None:
            return list(months)
        return [m for m in months if m.month in sched]

    def _compute_monthly_weights(self, px_daily):
        C = self.CASH
        # Month-end closes for stocks; cash month-end for the cash slot
        px_m = month_end(px_daily[px_daily.notna().any(axis=1)], "last")
        # last-tradable-day labels (values unchanged; signal dates must be trading days)
        _td = (
            px_daily[px_daily.notna().any(axis=1)]
            .groupby(px_daily[px_daily.notna().any(axis=1)].index.to_period("M"))
            .tail(1)
            .index
        )
        px_m = px_m.set_axis(px_m.index.to_period("M")).reindex(_td.to_period("M"))
        px_m.index = _td
        months = px_m.index  # last tradable day of each month
        scores = self._momentum_scores(px_m)

        # Universe of all tickers that could ever appear (for columns)
        all_tickers = sorted(set(px_daily.columns))
        cols = all_tickers + [C]
        B = pd.DataFrame(0.0, index=months, columns=cols)
        self.investable = cols

        rdates = self._rebalance_dates(months)
        # need enough history for the score to exist
        first_score = scores.dropna(how="all").index.min()

        for rdate in rdates:
            if rdate < first_score:
                continue  # no pre-history weight emission
            # --- point-in-time candidate set ---
            try:
                members = set(members_on(self.index, rdate.date().isoformat()))
            except FileNotFoundError as e:
                raise RuntimeError(str(e)) from e
            srow = scores.loc[rdate].dropna()
            # candidates: members with a valid score (sufficient price history)
            cands = [t for t in srow.index if t in members]
            self._coverage[rdate] = (len(cands), len(members))
            if not cands:
                continue
            ranked = srow[cands].sort_values(ascending=False)
            picks = list(ranked.index[: self.top_n])
            self._picks[rdate] = picks

            # --- allocate: equal weight; abs filter -> cash for losers ---
            # #41/#43 (Nov 2026): normalize by the ACTUAL number of picks,
            # not top_n. In thin early months a small universe (DOW30) can
            # have fewer valid-score candidates than top_n (e.g. 18 on
            # 1996-01-31 for the mom3 dow30_n20 modes) — 1/top_n then sums
            # to < 1.0 and the run fails ("weights do not sum to 1.0").
            # When len(picks) == top_n this is identical; it only changes
            # months where candidates < top_n (equal-weight the available
            # picks instead of failing).
            w = 1.0 / len(picks)
            cash_w = 0.0
            for t in picks:
                if self.abs_filter and ranked[t] < 0:
                    cash_w += w  # failed absolute filter -> cash slot
                else:
                    B.loc[rdate, t] = w
            # Forced liquidation is automatic: tickers not in `members`
            # never enter `cands`, so removed holdings are sold here.
            if cash_w > 0:
                B.loc[rdate, C] = cash_w

        # Carry holdings forward between rebalances (no trading):
        # exact weight vectors at rebalance dates, ffill between them.
        # (Naive ffill over the full frame would resurrect sold tickers.)
        first_r = next((d for d in rdates if d in self._picks and self._picks[d]), None)
        if first_r is None:
            return pd.DataFrame(0.0, index=months, columns=cols)
        rdates_valid = [d for d in rdates if d >= first_r and d in B.index]
        B = B.loc[rdates_valid].reindex(months).ffill().fillna(0.0)

        # Cash column needs prices: handled in run_daily_direct via panel
        # Only active months (post first rebalance) must sum to 1.0;
        # pre-history months are intentionally zero (no weight emission).
        sums = B.sum(axis=1)
        active = sums > 1e-12
        bad = active & ~np.isclose(sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"StockMomentum weights do not sum to 1.0. First bad date: {B.index[bad][0]}")
        return B

    # --------------------------------------------------------
    def turnover_annualized(self):
        """One-way turnover per year from recorded picks."""
        dates = sorted(self._picks)
        if len(dates) < 2:
            return float("nan")
        total = 0.0
        for a, b in zip(dates[:-1], dates[1:], strict=True):
            sa, sb = set(self._picks[a]), set(self._picks[b])
            # one-way turnover = fraction replaced
            total += len(sa - sb) / max(len(sa), 1)
        yrs = (dates[-1] - dates[0]).days / 365.25
        return total / yrs if yrs > 0 else float("nan")

    def coverage_report(self):
        if not self._coverage:
            return float("nan")
        return float(np.mean([c / max(m, 1) for c, m in self._coverage.values()]))

    # --------------------------------------------------------
    def _load_cash_daily(self):
        """Daily closes for the cash ticker (self.CASH)."""
        if self.CASH == "VFISX":
            df = pd.read_csv(ensure_cache("vfisx_daily.csv"), index_col=0, parse_dates=True)
            return df[df.columns[0]].astype(float).sort_index()
        return pd.read_csv(ensure_cache("taa_prices.csv"), index_col=0, parse_dates=True)["BIL"].astype(float)

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0) -> AlgoResult:
        C = self.CASH
        if prices_daily is not None:
            panel = prices_daily.astype(float).sort_index()
        else:
            panel = load_stock_panel()
        # Monthly weights from the stock panel only (months with stock data).
        B_m = self._compute_monthly_weights(panel)

        # Attach cash prices for the cash slot (aligns on shared dates).
        # VFISX path mirrors the old strategy_stockmom3.py exactly
        # (reindex + ffill); BIL path keeps the original behavior.
        if C == "VFISX":
            cash_d = self._load_cash_daily().reindex(panel.index).ffill()
        elif prices_daily is not None and C in prices_daily.columns:
            cash_d = prices_daily[C].astype(float)
        else:
            cash_d = self._load_cash_daily()
        px = panel.copy()
        px[C] = cash_d

        start = B_m[B_m.sum(axis=1) > 1e-12].index.min()
        px = px.loc[start:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        # limit X to investable columns (stocks + cash); drop never-held tickers
        keep = [c for c in self.investable if c in px.columns]
        X_d = X_d[keep]
        B_m = B_m[keep]
        B_d = B_m.reindex(px.index).ffill().fillna(0.0)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        # stock sleeve: loads its own panel internally (shared ETF frame
        # lacks individual tickers)
        return self.run_daily_direct(None)


# ============================================================
# MAIN — validation
# ============================================================
def _run_mode(mode):
    from utils_plotting import compute_stats

    algo = StockMomentum.from_registry(mode)
    res = algo.run(None)
    # Runner-convention equity: res.B holds signal-date weights
    # (Convention A); the single execution shift B.shift(1) gives
    # next-day execution. res.equity read standalone would be
    # same-day (not timing-safe).
    port = (res.B.shift(1).fillna(0.0) * (res.X - 1)).sum(axis=1)
    eq = (1.0 + port).cumprod()
    return algo, compute_stats(eq)


def main():
    warnings.filterwarnings("ignore")

    print("=" * 72)
    print("MOMENTUM STOCK SELECTION — validation")
    print("=" * 72)
    rows = []
    for mode in STOCKMOM_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        try:
            algo, s = _run_mode(mode)
            to = algo.turnover_annualized()
            cov = algo.coverage_report()
            print(
                f"  CAGR {s['CAGR']:.2%}  Sharpe {s['Sharpe']:.2f}  "
                f"MaxDD {s['MaxDD']:.2%}  turnover {to:.2f}/yr  "
                f"coverage {cov:.0%}",
                flush=True,
            )
            rows.append(
                {
                    "mode": mode,
                    "CAGR": s["CAGR"],
                    "Sharpe": s["Sharpe"],
                    "MaxDD": s["MaxDD"],
                    "turnover": to,
                    "coverage": cov,
                    "start": str(s["Start"]),
                    "end": str(s["End"]),
                }
            )
        except Exception as e:
            print(f"  FAIL: {type(e).__name__}: {e}", flush=True)
            rows.append(
                {
                    "mode": mode,
                    "CAGR": None,
                    "Sharpe": None,
                    "MaxDD": None,
                    "turnover": None,
                    "coverage": None,
                    "start": None,
                    "end": None,
                    "error": str(e),
                }
            )

    out = pd.DataFrame(rows)
    out_path = os.path.join(DATA, "stockmom_validation.csv")
    out.to_csv(out_path, index=False)
    print(f"\nWrote {out_path}")

    # Key comparisons — Phase 1: lookback sweep
    print("\n" + "=" * 72)
    print("PHASE 1 — LOOKBACK SWEEP (sp500, 1m hold, top 25, abs filter)")
    print("=" * 72)
    lbs = ["3", "4", "5", "6", "7", "8", "9", "10", "11", "12", "13612w", "13612u"]
    best = None
    for lb in lbs:
        r = out[out["mode"] == f"mom_sp500_lb{lb}_h1m_n25_abs"]
        if len(r) and r.iloc[0]["CAGR"] is not None:
            rr = r.iloc[0]
            print(
                f"  lb{lb:>7}: CAGR {rr['CAGR']:.2%}  Sharpe {rr['Sharpe']:.2f}  "
                f"MaxDD {rr['MaxDD']:.2%}  turnover {rr['turnover']:.2f}/yr"
            )
            if best is None or rr["Sharpe"] > best[1]:
                best = (lb, rr["Sharpe"])
    if best:
        print(f"\n  Best lookback by Sharpe: lb{best[0]} ({best[1]:.2f})")


if __name__ == "__main__":
    main()
