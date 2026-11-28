#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SLOAN ACCRUALS ANOMALY — Richard G. Sloan (1996), "Do Stock Prices Fully
Reflect Information in Accruals and Cash Flows about Future Earnings?",
The Accounting Review 71(3): 289-315.
=========================================================================
Earnings = cash flows + accruals. Sloan showed the accrual component of
earnings is less persistent than the cash-flow component, yet the market
prices earnings as if both persist equally — so firms with HIGH accruals
(earnings propped up by non-cash items) subsequently underperform, and
firms with LOW accruals (cash-backed earnings) outperform.

  Accruals = (Net Income - Operating Cash Flow) / Average Total Assets
  (cash-flow-statement definition; Sloan's original is the balance-sheet
  definition — documented below).

  Hedge portfolio: LONG the lowest-accrual decile, SHORT the highest-
  accrual decile, reformed annually. Sloan (1962-1991): ~10.4%/yr.

Modes (annual December formation):
  accruals_ls    — long bottom decile / short top decile, 0.5/0.5
                   dollar-neutral; paper short, no borrow/trade costs
                   (pead-style AlgoResult engine)
  accruals_long  — long-only bottom quintile (investable variant);
                   monthly-riding annual portfolio, next-open, 2bps costs

SURVIVORSHIP/PIT NOTES:
  Membership is point-in-time (data/investable_universe.py); price panel
  covers 786 S&P 500 names from 2015. Delisted ever-members missing from
  FMP history cannot be traded: CAGRs are UPPER BOUNDS.

SOURCE:
  - Paper: Sloan, R.G. (1996), "Do Stock Prices Fully Reflect Information
    in Accruals and Cash Flows about Future Earnings?", TAR 71(3).
  - Status: labeled reconstruction (NOT "verified replication").
  - What we implemented: TTM accruals sort on PIT S&P 500; annual
    December formation; decile hedge + quintile long-only.
  - Deviations from Sloan (1996):
      * Accrual definition: cash-flow-statement (NI - CFO) instead of
        Sloan's balance-sheet definition (dWC - depreciation). The
        literature (e.g., Hribar & Collins 2002) shows the cash-flow
        definition is cleaner (avoids M&A/contamination artifacts);
        labeled as our choice.
      * TTM-quarterly accruals (needs 4 quarters) vs Sloan's annual.
      * Formation in December on latest PIT TTM vs Sloan's
        4-months-after-fiscal-year-end.
      * Universe PIT S&P 500 large-cap vs Sloan's NYSE/AMEX broad sample
        — expect a weaker anomaly (large caps are more efficiently
        priced; the anomaly has also decayed post-publication).
  - Validation target (published): Sloan's hedge ~10.4%/yr 1962-1991.
    Expect heavy decay on 2017+ large caps — the literature documents
    post-2000 attenuation (e.g., Green, Hand & Soliman).
  - 2026-10-13 audit fix: removed the extra .shift(1) in _run_ls; B_d[t] now
    carries the signal decided at close t (Convention A) and the runner's
    B.shift(1) applies the one-day execution lag. Previously double-shifted.
  - FIX 2026-11-14 (#17, MONTHEND): formations moved from calendar month-ends
    (`resample("ME")`) to last trading days (`trading_calendar.month_end(..., "last")`);
    the PIT fundamentals panels are relabelled to the same trading-day labels via
    `relabel_month_end`, and the T-12m lookup is now positional. Runner trial, frozen
    Nov 10, 2026 snapshot: accruals_ls 3.92% -> 3.97% / 0.83 -> 0.84 / -7.36% ->
    -7.40% MaxDD; accruals_long 12.96% / 0.65 / -38.20% unchanged (2018-01-02 ->
    2026-10-09; LS starts 2017-12-29 post-fix).

ALGORITHM INTUITION:
  The bet is on earnings fixation: investors overweight the bottom line
  and underweight its composition. High accruals (receivables build,
  inventory build, deferred everything) mean today's earnings borrowed
  from tomorrow — tomorrow disappoints. Low accruals mean cash-backed
  earnings that persist. The sort is a quality-of-earnings filter.

WHEN IT WORKS:
  Earnings-driven markets where balance-sheet stretch gets punished
  (late-cycle, credit tightening): high-accrual names guide down and the
  short leg pays.

WHEN IT DOESN'T:
  Liquidity-driven rallies where "quality of earnings" is ignored
  (2020-2021: unprofitable/high-accrual growth ripped). Post-publication
  decay: the easy alpha was arbitraged after the late-1990s.

PAPER-UNIQUE ITEMS:
  - PIT discipline: accruals at December T use TTM flows whose 4-quarter
    availability date (max acceptedDate) is <= T
    (data/fundamentals_ttm_pit.parquet); membership via members_on().
  - Scaling: accruals / average total assets = (ta[T] + ta[T-12m]) / 2,
    Sloan's convention.
  - Decile breakpoints on the cross-section at T (not NYSE breakpoints —
    our universe is large-cap only; documented).
  - Long-only leg holds the annual cohort all year (positions ride;
    next-open execution at formation only); LS leg is ffill'd monthly
    through AlgoResult with no costs (paper short).
  - 2026-10-15 audit fix (#197): _run_open's honest next-open engine
    (overnight gap to old position, 2bps turnover) is now encoded into
    X_d via the fill-aware X pattern (#177/#178) — runner accounting
    reproduces the honest simulation to machine precision.

DRAWDOWN ANATOMY:
  (From Oct 12, 2026 validation; episode decomposition not yet run.)
  - Mar-2020: both legs are equities; the hedge is not market-neutral in
    a crash (high-accrual shorts squeeze on stimulus; low-accrual longs
    are cyclicals that fall harder). Expect the LS MaxDD here.
  - 2020-2021 growth rally: the short leg (high accruals ~ unprofitable
    growth) is the pain trade — sustained negative drift, not a spike.
  - Observed vs inferred: depths observed; episode attribution inferred —
    needs review via holdings-level decomposition.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "strategy_accruals.py")
  - Strategy-specific: data/accruals_validation_20261012.csv
  - Plots: plots/ (dashboard PNGs named by strategy)

MAINTENANCE NOTE FOR AI AGENTS:
  If you modify this strategy's logic, thresholds, universe, rebalance
  rules, or data sources, you MUST update the documentation sections
  above to match. Specifically:
  - SOURCE: keep the deviation list accurate; any new proxy or dropped
    filter gets a bullet here.
  - PAPER-UNIQUE ITEMS: keep the PIT/audit details in sync with the code.
  - DRAWDOWN ANATOMY: mark observed vs inferred; never present an
    inferred episode as observed.
  - WHERE TO FIND RESULTS: keep file names correct.
  Stale docs are worse than no docs — mark "needs review" over wrong.
"""

import os
import sys

import numpy as np
import pandas as pd

from algo import Algo
from result import AlgoResult
from trading_calendar import month_end, relabel_month_end

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "data"))
from ensure_cache import ensure_cache  # noqa: E402
from investable_universe import members_on  # noqa: E402

# Explicit data sources: only yahoo/fmp names reach the price loader.
# PIT-managed universe (disclosed/membership tickers are dynamic); the
# strategy self-loads its price and fundamentals panels.
DATA_SOURCES = {
    "yahoo": [],
    "fmp": [],
    "fred": [],
    "parquet": ["fundamentals_ttm_pit.parquet", "sp500_ohlcv.parquet"],
    "csv": ["accruals_validation_20261012.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
try:
    SP500_OHLCV = ensure_cache("sp500_ohlcv.parquet")
    FUND_CACHE = ensure_cache("fundamentals_ttm_pit.parquet")
except Exception:
    # Import must never fail; runner ensures caches at startup.
    # Falls back to expected path; will fail loudly if actually used.
    SP500_OHLCV = os.path.join(DATA, "sp500_ohlcv.parquet")
    FUND_CACHE = os.path.join(DATA, "fundamentals_ttm_pit.parquet")

GAMMA = 0.0002  # 2bps half-turnover cost (Maulin's standing realistic cost)

MODE_PARAMS = {
    "accruals_ls": {
        "label": "Sloan accruals: long low decile / short high decile",
        "sleeve": "ls",
        "tickers": {"cash": None},
    },
    "accruals_long": {
        "label": "Sloan accruals: long-only low quintile",
        "sleeve": "long",
        "tickers": {"cash": None},
    },
}
MODE_REGISTRY = {k: None for k in MODE_PARAMS}  # filled after class def


# ============================================================
# DATA
# ============================================================
def load_ohlcv():
    px = pd.read_parquet(SP500_OHLCV).sort_index()
    return px["Close"].astype(float), px["Open"].astype(float)


def load_fund_panel():
    panel = pd.read_parquet(FUND_CACHE)
    return {f: panel[f] for f in panel.columns.levels[0]}


# ============================================================
# STRATEGY
# ============================================================
class Accruals(Algo):
    """Sloan (1996) accruals anomaly. Annual December formation."""

    PRICE_TYPE = "absolute"
    PIT_MANAGED_UNIVERSE = True

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "Accruals":
        key = mode.lower()
        if key not in MODE_PARAMS:
            raise ValueError(f"Unknown accruals mode: {mode}")
        cfg = MODE_PARAMS[key].copy()
        return Accruals(mode=key, **cfg, **kwargs)

    def __init__(self, mode="accruals_ls", sleeve="ls", gamma=GAMMA, **kwargs):
        super().__init__()
        self.mode = mode
        self.sleeve = sleeve
        self.gamma = gamma
        self._coverage = {}

    # --------------------------------------------------------
    def _annual_weights(self, closes, fund):
        # Month labels are last TRADING days (§2.2; fixed 2026-11-14, #17):
        # the old resample("ME").last() labelled December anchors with
        # calendar month-ends. Same month coverage, labels moved.
        months = month_end(closes[closes.notna().any(axis=1)], "last").index
        # Fundamental panels are indexed by calendar month-ends; relabel
        # them to the same last-trading-day labels so reindex(months)
        # aligns (otherwise ~30% of months would reindex to NaN).
        fund = {k: relabel_month_end(v, closes.index) for k, v in fund.items()}
        tickers = list(closes.columns)
        ni = fund["ni_ttm"].reindex(months)
        cfo = fund["cfo_ttm"].reindex(months)
        ta = fund["ta"].reindex(months)
        fcols = set(ni.columns)

        rebals = [T for T in months if T.month == 12 and T >= months[12]]
        B = pd.DataFrame(0.0, index=rebals, columns=tickers)
        for T in rebals:
            tstr = T.date().isoformat()
            members = [t for t in members_on("sp500", tstr) if t in closes.columns and t in fcols]
            if not members:
                continue
            # 12-months-back lookup is positional: T - DateOffset(12) is a
            # calendar month-end that no longer exists in the relabelled
            # (last-trading-day) months index.
            T12 = months[months.get_loc(T) - 12]
            avg_ta = (ta.loc[T].reindex(members) + ta.loc[T12].reindex(members)) / 2.0
            acc = ((ni.loc[T].reindex(members) - cfo.loc[T].reindex(members)) / avg_ta).dropna()
            acc = acc[np.isfinite(acc)]
            self._coverage[T] = (len(members), len(acc))
            if len(acc) < 20:
                continue
            lo = acc.quantile(0.1)
            hi = acc.quantile(0.9)
            if self.sleeve == "ls":
                longs = acc[acc <= lo].index.tolist()
                shorts = acc[acc >= hi].index.tolist()
                if longs and shorts:
                    B.loc[T, longs] = 0.5 / len(longs)
                    B.loc[T, shorts] = -0.5 / len(shorts)
            else:
                q20 = acc.quantile(0.2)
                longs = acc[acc <= q20].index.tolist()
                if longs:
                    B.loc[T, longs] = 1.0 / len(longs)
        return B

    # --------------------------------------------------------
    def _run_open(self, closes, opens, B_m, initial_wealth=1.0):
        """Annual decisions, honest next-open execution (long-only)."""
        tickers = list(closes.columns)
        n = len(tickers)
        idx = closes.index
        trade_map = {}
        for T, w in B_m.iterrows():
            if w.sum() > 0:
                pos = idx.searchsorted(T, side="right")
                if pos < len(idx):
                    trade_map[idx[pos]] = w.values.astype(float)

        P = closes.values
        O = opens.values
        n_days = len(idx)
        b_hat = np.zeros(n)
        wealth = np.full(n_days, initial_wealth)
        turnover = np.zeros(n_days)
        W = initial_wealth
        for d in range(1, n_days):
            o_rel = np.where(np.isfinite(O[d] / P[d - 1]), O[d] / P[d - 1], 1.0)
            c_rel = np.where(np.isfinite(P[d] / O[d]), P[d] / O[d], 1.0)
            W *= float(b_hat @ o_rel) + (1.0 - b_hat.sum())  # overnight
            day = idx[d]
            if day in trade_map:
                bo = b_hat * o_rel
                s = bo.sum()
                b_open = bo / s if s > 0 else np.zeros(n)
                w = trade_map[day].copy()
                w[~(np.isfinite(O[d]) & np.isfinite(P[d]))] = 0.0
                s = w.sum()
                w = w / s if s > 0 else np.zeros(n)
                to = np.abs(w - b_open).sum() / 2.0
                turnover[d] = to
                W *= 1.0 - self.gamma * to
                b_hat = w
            W *= float(b_hat @ c_rel) + (1.0 - b_hat.sum())  # intraday
            bc = b_hat * c_rel
            s = bc.sum()
            b_hat = bc / s if s > 0 else np.zeros(n)
            wealth[d] = W

        wsum = {d: trade_map[d].sum() for d in trade_map}
        traded = np.array([(idx[d] in wsum and wsum[idx[d]] > 0) for d in range(n_days)])
        first = int(np.argmax(traded)) if traded.any() else 0
        eq = pd.Series(wealth, index=idx).iloc[first:]
        to_s = pd.Series(turnover, index=idx).iloc[first:]

        X_d = closes.pct_change(fill_method=None).add(1.0).fillna(1.0)
        B_d = B_m.reindex(idx, method="ffill").fillna(0.0)

        # Fill-aware X (fixed 2026-10-15 per #197; same issue class as
        # #177 darvas and #178 defabsret). The honest engine above
        # compounds overnight (close->open) and intraday (open->close)
        # separately, and trades at the OPEN of the day after the
        # December formation (overnight gap belongs to the OLD position,
        # new position earns intraday only, minus 2bps costs). The runner
        # always computes (B.shift(1)*(X-1)) with X as close-to-close,
        # which (a) credits the new position with the overnight gap it
        # never earned, and (b) charges zero turnover. Instead, encode
        # the EXACT honest daily return R[d] uniformly into X_d[d] so
        # that B.shift(1)[d] @ (X_d[d]-1) == R[d] to machine precision.
        wealth_s = pd.Series(wealth, index=idx)
        honest_rets = wealth_s.pct_change().fillna(0.0)
        n_cash_mismatch = 0
        B_shifted = B_d.shift(1)
        for day in idx:
            if day not in X_d.index or day not in B_shifted.index:
                continue
            R = honest_rets.loc[day]
            b = B_shifted.loc[day].values
            w_sum = b.sum()
            if w_sum > 1e-12:
                X_d.loc[day] = 1.0 + R / w_sum
            elif abs(R) > 1e-12:
                # B=0 (all cash) so the runner records 0, but the honest
                # return is non-zero (e.g., cash-entry day: overnight gap
                # on the old position plus exit costs). Cannot be encoded
                # with zero weights; the runner will miss it. (Rare.)
                n_cash_mismatch += 1
        res = AlgoResult(X_d.loc[eq.index], B_d.loc[eq.index], initial_wealth=initial_wealth)
        res.mode = self.mode
        res.execution = "open"
        res.equity_net = eq / eq.iloc[0] * initial_wealth
        res.daily_turnover = to_s
        res.n_cash_mismatch_days = n_cash_mismatch
        return res

    # --------------------------------------------------------
    def _run_ls(self, closes, B_m, initial_wealth=1.0):
        """Dollar-neutral long/short via AlgoResult (pead-style)."""
        X_d = closes.pct_change(fill_method=None).add(1.0).fillna(1.0)
        B_d = B_m.reindex(closes.index, method="ffill").fillna(0.0)
        # Convention A (fixed 2026-10-13): B_d[t] = weights decided at close t,
        # unshifted; the shared runner's B.shift(1) applies the one-day
        # execution lag. (The old extra .shift(1) here stacked with the
        # runner's shift into a two-day stale signal.)
        # trim leading flat period (no signal yet) for clean CAGR dating
        gross = B_d.abs().sum(axis=1)
        first = gross.ne(0).idxmax() if gross.ne(0).any() else closes.index[0]
        X_d, B_d = X_d.loc[first:], B_d.loc[first:]
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        # Standalone path (no runner shift): lag explicitly for honest stats.
        res.equity_net = (1 + (B_d.shift(1) * (X_d - 1)).sum(axis=1)).cumprod()
        res.daily_turnover = pd.Series(0.0, index=X_d.index)
        return res

    # --------------------------------------------------------
    def run(self, S=None, n_jobs=1, log_progress=True):
        closes, opens = load_ohlcv()
        fund = load_fund_panel()
        B_m = self._annual_weights(closes, fund)
        if self.sleeve == "ls":
            res = self._run_ls(closes, B_m)
        else:
            res = self._run_open(closes, opens, B_m)
        self._last_result = res
        return res


MODE_REGISTRY = {k: Accruals for k in MODE_PARAMS}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"Accruals": ["accruals_ls", "accruals_long"]}

# Per-algorithm ticker roles — the single place to update tickers
# for accruals. Algo logic reads tickers from here; never
# hardcode ticker literals in logic. Role names are strategy-specific.
_TICKERS = {
    "cash": None,  # fully-invested sleeves; empty signal -> cash
}


# ============================================================
# VALIDATION
# ============================================================
from taa_common.metrics import _metrics


def main():
    print("=" * 72)
    print("SLOAN ACCRUALS — validation vs published ~10.4%/yr hedge (1962-91)")
    print("=" * 72)
    rows = []
    for mode in MODE_PARAMS:
        print(f"\n--- {mode} ---", flush=True)
        algo = Accruals.from_registry(mode)
        res = algo.run(None)
        eq = res.equity_net
        cagr, sharpe, maxdd, years = _metrics(eq)
        to = float(res.daily_turnover.sum() / years) if years and hasattr(res, "daily_turnover") else 0.0
        print(
            f"  {eq.index[0].date()} -> {eq.index[-1].date()}  "
            f"CAGR {cagr:.2%}  Sharpe {sharpe:.2f}  MaxDD {maxdd:.2%}  "
            f"ann. turnover {to:.2f}x",
            flush=True,
        )
        rows.append(
            {
                "mode": mode,
                "start": str(eq.index[0].date()),
                "end": str(eq.index[-1].date()),
                "cagr": round(cagr, 4),
                "sharpe": round(sharpe, 3),
                "maxdd": round(maxdd, 4),
                "years": round(years, 2),
                "annual_turnover": round(to, 2),
            }
        )
    out = os.path.join(DATA, "accruals_validation_20261012.csv")
    pd.DataFrame(rows).to_csv(out, index=False)
    print(f"\nwrote {out}")


if __name__ == "__main__":
    main()
