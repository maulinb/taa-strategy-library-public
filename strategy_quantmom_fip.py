#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
GRAY & VOGEL QUANTITATIVE MOMENTUM — FROG-IN-THE-PAN (FIP) FILTER.
==================================================================
Not all momentum is equal: a stock that grinds steadily upward
("frog in the pan" — investors underreact to slow, continuous good
news, like a frog not noticing slowly heating water) has more
persistent momentum than a stock that spiked on one discrete event.

    12-1 momentum  = close(T-1m) / close(T-12m) - 1   (Jegadeesh-Titman)
    Information Discreteness (ID) =
        sign(past-12m return) x (% negative days - % positive days)
    computed over the trailing 252 trading days of daily returns.
    Lower ID = smoother path = higher-quality momentum.

At each quarterly rebalance (Feb/May/Aug/Nov month-ends — the book's
seasonality prescription): PIT S&P 500 members are ranked by 12-1
momentum; the top decile is taken; the half with the LOWEST ID (smoothest
paths) is kept; top 50 equal-weight (qmom_fip). The qmom_plain control
skips the FIP filter (top-decile 12-1 momentum, top 50 EW). Quarterly
rebalance, next-open execution, 2bps half-turnover cost.

SURVIVORSHIP BIAS WARNING (Oct 11, 2026):
  Membership is point-in-time (data/investable_universe.py), but the price
  panel (data/sp500_ohlcv.parquet) only covers 672 of 1177 ever-members.
  Treat CAGRs below as UPPER BOUNDS (see strategy_piotroski.py for the
  measured impact on the sibling stock-picker family).

SOURCE:
  - Book: Gray, W.R. & Vogel, J.R. (2016), "Quantitative Momentum: A
    Practitioner's Guide to Building a Momentum-Based Stock Selection
    System" (Wiley).
  - Underlying paper: Gray & Vogel on information discreteness ("frog in
    the pan"): continuous-information winners persist; discrete jumpers
    mean-revert as attention fades.
  - Status: labeled reconstruction (book prose + published formulas;
    the S&P 500 universe, 50-name cap and quarterly months are OUR SPEC
    matching the book's 50-stock, quarter-end-rebalanced design).
  - What we implemented: 12-1 momentum rank, top decile, ID filter
    keeping the smoothest half, top 50 EW, rebalance at Feb/May/Aug/Nov
    month-ends, next-open, 2bps.
  - Deviations from the book:
      * Universe is PIT S&P 500 (large-cap) vs the book's CRSP large-cap
        universe (their final screen runs on the largest ~1000 stocks).
      * Top-decile -> smoothest-half -> top-50 cap: the book's investable
        implementation holds ~50 names; the cap keeps it implementable
        here (documented).
      * ID sign uses the 12-month return including the most recent
        month; momentum rank skips it (12-1). The book is not explicit
        on the skip convention for the sign term.
  - Published numbers we validate against (book, 1927-2014, CRSP):
      * High-quality (smooth-path) momentum outperformed low-quality
        (discrete-path) momentum by ~4pp/yr and the S&P 500 by 7+pp/yr.
      * Quarter-end (seasonal) rebalancing adds ~0.5pp/yr vs
        seasonality-agnostic rebalancing.
      * Live implementation: Alpha Architect QMOM ETF (Nov 2015).
  - Validation (measured) 2026-10-11, PIT S&P 500, Feb 2017 -> Oct 2026
    (12-1 momentum + 252d ID need history), quarterly Feb/May/Aug/Nov
    rebalance, next-open, 2bps:
      qmom_fip    12.11% CAGR / 0.60 Sharpe / -36.38% MaxDD / 2.4x TO
      qmom_plain  13.92% / 0.69 / -36.56% / 2.1x
    CONTRARY RESULT: the FIP smoothness filter did NOT help in this
    window — plain 12-1 momentum beat it by 1.8pp/yr. The book's
    4pp/yr smooth-vs-jumpy edge (1927-2014, CRSP) did not carry into
    2017-2026 large-cap momentum, where jumpy winners (post-earnings
    gap-ups in mega-cap tech) kept working. Both modes beat the market
    on a risk-adjusted basis; keep the FIP mode as the documented
    specification and qmom_plain as the control. CAGRs are UPPER BOUNDS
    (survivorship caveat).

ALGORITHM INTUITION:
  Momentum persists because investors underreact — but only to
  INFORMATION THAT ARRIVES QUIETLY. A +40% year built from 140 up-days
  and 112 down-days means steady positive surprises the market keeps
  mispricing; a +40% year from one +35% earnings gap is already priced.
  ID separates the two with just the sign pattern of daily returns. The
  bet: smooth winners keep drifting up; jumpy winners snap back.

WHEN IT WORKS:
  Persistent trending regimes with dispersed leadership (e.g.,
  2016-2019, 2023-2024): smooth winners compound while the filter
  discards one-day wonders.

WHEN IT DOESN'T:
  Momentum crashes and V-reversals (Mar 2020, 2022): the screen holds
  stale smooth winners into the drawdown; quarter-end rebalance is slow
  to rotate. Also lags hard in sharp factor rotations when yesterday's
  smooth winners become today's losers.

PAPER-UNIQUE ITEMS:
  - 12-1 momentum: close(T-1m)/close(T-12m) - 1 on monthly closes.
  - ID = sign(ret_12m) * (frac_neg_days - frac_pos_days), daily returns
    over trailing 252 trading days ending at T. Zero-return (flat) days
    count as neither (book: "percentages of negative days, flat days,
    and positive days").
  - Selection cascade: rank by 12-1 momentum -> top decile (of PIT
    members with valid momentum) -> keep lower-ID half -> top 50 by
    momentum, EW. qmom_plain skips the ID step (top 50 of the decile).
  - Rebalance ONLY at Feb/May/Aug/Nov month-ends (book's seasonality);
    B_m carries no rows in other months so the engine does not trade
    on drift (documented).
  - Coverage: starts Feb 2017 (12m momentum + 252 trading days from the
    2015-01-02 price panel start). Eligible counts in validation CSV.
  - Turnover: quarterly rotation; reported explicitly per mode.
  - Execution accounting (fixed 2026-11-14 per #177): the honest engine
    trades at next open (overnight gap to the old position, 2bps costs).
    The runner-facing X_d encodes the EXACT honest daily return
    uniformly on every day (not close-to-close), so the library runner's
    (B.shift(1)*(X-1)) reproduces the simulated equity to machine
    precision. Same issue class as #165 (nr7 fill-aware X).

DRAWDOWN ANATOMY:
  (From Oct 11, 2026 validation; episode decomposition not yet run.)
  - Momentum MaxDDs cluster at trend breaks (COVID crash, 2022 bear);
    the FIP filter does not hedge market beta — it selects WHICH
    winners, not WHETHER to hold winners. Observed vs inferred: MaxDD
    depths observed; episode attribution inferred — needs review.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "quantmom_fip")
  - Strategy-specific: data/quantmom_fip_validation_20261011.csv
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

import numpy as np
import pandas as pd

from algo import Algo
from result import AlgoResult

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stock_pit as sp  # noqa: E402
from stock_pit import GAMMA  # noqa: E402

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "data"))
from investable_universe import members_on  # noqa: E402

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["SPY"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["quantmom_fip_validation_20261011.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")

TOP_N = 50
REBAL_MONTHS = (2, 5, 8, 11)  # quarter-end months (book's seasonality)

MODE_PARAMS = {
    # Flagship: 12-1 momentum top decile, smoothest half by ID, top 50.
    "qmom_fip": {"fip": True, "tickers": {}},
    # Control: 12-1 momentum top decile, no FIP filter, top 50.
    "qmom_plain": {"fip": False, "tickers": {}},
}
MODE_REGISTRY = {k: None for k in MODE_PARAMS}  # filled after class def


# ============================================================
# STRATEGY
# ============================================================
class QuantMomFip(Algo):
    """Gray & Vogel quantitative momentum with frog-in-the-pan filter."""

    PIT_MANAGED_UNIVERSE = True  # #25 follow-up: loads own panel; runner supplies minimal frame

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "QuantMomFip":
        key = mode.lower()
        if key not in MODE_PARAMS:
            raise ValueError(f"Unknown quantmom_fip mode: {mode}")
        cfg = MODE_PARAMS[key].copy()
        return QuantMomFip(mode=key, **cfg, **kwargs)

    def __init__(self, mode="qmom_fip", fip=True, gamma=GAMMA, top_n=TOP_N, tickers=None, **kwargs):
        super().__init__(min_history_months=14, **kwargs)
        self.mode = mode
        self.fip = bool(fip)
        self.gamma = float(gamma)
        self.top_n = int(top_n)
        self.tickers = tickers or {}
        self._coverage = {}

    def _monthly_weights(self, months, closes, closes_m):
        tickers = list(closes_m.columns)
        B = pd.DataFrame(0.0, index=months, columns=tickers)
        mom = closes_m.shift(1) / closes_m.shift(12) - 1.0  # 12-1
        ret12 = closes_m / closes_m.shift(12) - 1.0  # ID sign
        dret = closes.pct_change(fill_method=None)
        pos = (dret > 0).rolling(252, min_periods=200).mean()
        neg = (dret < 0).rolling(252, min_periods=200).mean()
        # month-end snapshots of the trailing-252d day-count fractions
        pos_m = pos[pos.notna().any(axis=1)].resample("ME").last()
        neg_m = neg[neg.notna().any(axis=1)].resample("ME").last()

        for T in months[12:]:
            if T.month not in REBAL_MONTHS:
                continue
            tstr = T.date().isoformat()
            members = [t for t in members_on("sp500", tstr) if t in closes_m.columns]
            if not members:
                continue
            m = mom.loc[T, members].dropna()
            if len(m) < 20:
                continue
            decile_n = max(1, int(len(m) * 0.10))
            winners = m.sort_values(ascending=False).head(decile_n)
            if self.fip:
                pm = pos_m.loc[T, winners.index]
                nm = neg_m.loc[T, winners.index]
                r12 = ret12.loc[T, winners.index]
                valid = pm.notna() & nm.notna() & r12.notna() & (r12 != 0)
                wv = winners[valid[valid].index]
                self._coverage[T] = (len(members), len(m), len(wv))
                if len(wv) == 0:
                    continue
                id_ = np.sign(r12.loc[wv.index]) * (nm.loc[wv.index] - pm.loc[wv.index])
                keep_n = max(1, int(len(wv) / 2))
                smooth = id_.sort_values().head(keep_n).index
                picks = m.loc[smooth].sort_values(ascending=False).head(self.top_n).index.tolist()
            else:
                self._coverage[T] = (len(members), len(m), len(winners))
                picks = winners.head(self.top_n).index.tolist()
            if picks:
                B.loc[T, picks] = 1.0 / len(picks)
        # keep only rebalance rows: no trading on drift between quarters
        B = B.loc[[T for T in B.index if T.month in REBAL_MONTHS]]
        return B

    def run(self, S=None, n_jobs=1, log_progress=True):
        closes, opens = sp.load_ohlcv()
        months = sp.monthly_index()
        closes_m = closes[closes.notna().any(axis=1)].resample("ME").last()
        B_m = self._monthly_weights(months, closes, closes_m)
        eq, to = sp.execute_next_open(closes, opens, B_m, self.gamma)
        X_d = closes.pct_change(fill_method=None).add(1.0).fillna(1.0)
        B_d = B_m.reindex(closes.index, method="ffill").fillna(0.0)
        # Fill-aware X (#177 pattern; cf. strategy_darvas.py _run_open).
        # The honest engine trades at next open (overnight gap belongs to
        # the OLD position, new position earns intraday only, minus 2bps
        # costs), but the runner always computes (B.shift(1)*(X-1)) with
        # X as close-to-close, which misattributes the overnight gap and
        # misses the costs. Encode the EXACT honest daily return R[d]
        # uniformly into X_d[d] so that B.shift(1)[d] @ (X_d[d]-1) == R[d]
        # to machine precision. B rows sum to 1.0 (long-only), so the
        # uniform encoding applies on every invested day.
        idx = eq.index
        X_d = X_d.loc[idx]
        B_d = B_d.loc[idx]
        honest_rets = eq.pct_change().fillna(0.0)
        B_shifted = B_d.shift(1)
        n_cash_mismatch = 0
        for day in idx:
            R = honest_rets.loc[day]
            w_sum = float(B_shifted.loc[day].sum())
            if w_sum > 1e-12:
                X_d.loc[day] = 1.0 + R / w_sum
            elif abs(R) > 1e-12:
                # B=0 but honest return non-zero (e.g., cash-transition
                # day). Cannot be encoded with zero weights; the runner
                # will miss it. (Rare.)
                n_cash_mismatch += 1
        res = AlgoResult(X_d, B_d)
        res.mode = self.mode
        res.execution = "open"
        res.equity_net = eq
        res.daily_turnover = to
        res.n_cash_mismatch_days = n_cash_mismatch
        return res


MODE_REGISTRY = {k: QuantMomFip for k in MODE_PARAMS}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"QuantMomFip": ["qmom_fip", "qmom_plain"]}


# ============================================================
# VALIDATION
# ============================================================
def main():
    rows = []
    for mode in MODE_PARAMS:
        a = QuantMomFip.from_registry(mode)
        res = a.run()
        eq = res.equity_net
        cagr, sharpe, maxdd, years = sp.metrics(eq)
        to_yr = res.daily_turnover.sum() / years
        cov = list(a._coverage.values())
        rows.append(
            {
                "mode": mode,
                "CAGR": round(cagr, 4),
                "Sharpe": round(sharpe, 4),
                "MaxDD": round(maxdd, 4),
                "turnover_yr": round(to_yr, 2),
                "years": round(years, 2),
                "avg_members": round(float(np.mean([c[0] for c in cov])), 1),
                "avg_mom_elig": round(float(np.mean([c[1] for c in cov])), 1),
                "avg_decile": round(float(np.mean([c[2] for c in cov])), 1),
                "start": str(eq.index[0].date()),
                "end": str(eq.index[-1].date()),
            }
        )
        print(f"{mode:12s} CAGR {cagr:7.2%}  Sharpe {sharpe:5.2f}  MaxDD {maxdd:7.2%}  TO/yr {to_yr:5.1f}x")
    out = os.path.join(DATA, "quantmom_fip_validation_20261011.csv")
    pd.DataFrame(rows).to_csv(out, index=False)
    print("wrote", out)


if __name__ == "__main__":
    main()
