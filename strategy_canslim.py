#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
QUARANTINED MODES (Oct 31, 2026): canslim_sm moved to research/sandbox/sandbox_strategy_canslim.py — see QUARANTINE.md. Kept modes of this file stay in the root library.

CAN SLIM — William J. O'Neil, "How to Make Money in Stocks" (1988).
===================================================================
O'Neil's seven-factor growth-stock system. The quantifiable factors:

  C — Current quarterly earnings: diluted EPS up >= 25% YoY (vs the same
      quarter last year); accelerating quarterly growth preferred.
  A — Annual earnings: >= 25% EPS growth in each of the last 3 years;
      ROE >= 17%.
  N — New: price within 15% of its 52-week high (new-high ground; the
      "new products / new management / new highs" leg, only the price
      part is quantifiable).
  S — Supply/demand: above-average volume as the stock advances (small
      float / tight supply — the demand leg).
  L — Leader vs laggard: 12-month relative-strength rating >= 80th
      percentile of the universe (IBD's RS Rating concept).
  I — Institutional sponsorship: rising fund ownership — NOT AVAILABLE in
      our data; omitted (documented below).
  M — Market direction: buy only when the general market is in a confirmed
      uptrend. O'Neil uses follow-through days; we use a breadth proxy
      (documented adaptation): >= 55% of PIT S&P 500 members above their
      200-day MA. When M fails the portfolio sits in cash.

Modes (monthly screen, next-open execution, 2bps half-turnover cost):
  canslim         — full C/A/N/S/L screen (PIT S&P 500) + M market gate
                    (cash when M fails)
  canslim_nogate  — screen only, always invested (isolates M's contribution)
  canslim_sm      — full screen on PIT S&P SmallCap 600 + M gate. O'Neil
                    fished for small/mid-cap growth, not mega-cap S&P 500
                    names — this is the more faithful universe.

EXECUTION NOTE (Nov 14, 2026; #100 Pattern-A):
  X is fill-aware: each day's X_d encodes the EXACT honest next-open
  daily return (overnight on the old position + intraday on the new,
  minus 2bps costs) uniformly, so the runner's close-to-close
  recomputation (B.shift(1)*(X-1)) reproduces equity_net to machine
  precision. Verified: runner CAGR -1.36%/Sharpe -0.30/MaxDD -22.19%
  == equity_net, 2019-11-01 -> 2026-10-09 (Nov 11 data vintage). The
  all-zero (trade-to-cash) month-end row in B_d is delayed by one day
  so the trade-day return has weights to attach to. Before this fix
  the runner reported -1.22%/-0.29/-22.59% (it credited the new
  position with the overnight gap and missed the compounding split).

CASH-LEG NOTE (Nov 20, 2026; library cash principle):
  The strict 6/6 screen passes in only 3 of 142 months (2019-10-31,
  2020-01-31, 2025-02-28), so the strategy sits in cash ~96% of days
  (mean BIL weight 96.44% over 2019-11-01 -> 2026-10-09). Cash now
  earns the 3-month T-bill rate via BIL: runner trial Nov 20, 2026
  (Nov-20 panel, 0 omitted) — canslim and canslim_nogate both
  +1.24% CAGR / +0.22 Sharpe / -14.14% MaxDD, vs -1.36% / -0.30 /
  -22.19% before (cash at 0%). Standalone reproduces the runner
  MaxDD exactly (-14.1425%) with a +0.000% final-equity gap. The two
  modes stay identical: the M gate never binds differentially over
  this window (it fails only in months the screen also passes
  nothing). BIL is an explicit column in B and X; B rows sum to 1.0.

SURVIVORSHIP/PIT NOTES:
  Membership is point-in-time (data/investable_universe.py); price panel
  covers 786 S&P 500 names from 2015. Delisted ever-members missing from
  FMP history cannot be traded: CAGRs are UPPER BOUNDS (sibling-family
  measurement, Oct 2026: momentum-only 24.26% on current constituents ->
  13.74% on ever-members).

SOURCE:
  - Book: William J. O'Neil, "How to Make Money in Stocks", McGraw-Hill
    (1988; 4th ed. 2009). IBD's RS Rating methodology for the L factor.
  - Status: labeled reconstruction (NOT "verified replication"). O'Neil
    never published a composite backtest series for CAN SLIM, so there is
    no published number to replicate against — validation here is vs
    benchmarks (EW PIT S&P 500, SPY-proxy), reported honestly as such.
  - What we implemented: all five quantifiable letters + the M gate on PIT
    data; pass-all screen -> top 25 by 12-1 RS, equal-weight; monthly
    rebalance; next-open execution; 2bps half-turnover cost.
  - Deviations / adaptations (OUR SPEC):
      * I (institutional sponsorship) omitted — no fund-ownership data.
      * N's "new products/management" omitted — only the new-highs leg.
      * C acceleration: quarterly EPS YoY growth now > YoY growth 12m ago
        (quarterly PIT EPS panel; 12m lags approximate 4-quarter lags).
      * A: "annual EPS up >=25% each of last 3 years" implemented as TTM
        diluted EPS up >=25% YoY in each of the last 3 years, all positive.
      * L: IBD RS Rating (>=80) -> 12-1 momentum >= 80th percentile of the
        PIT universe at T.
      * S: "increasing volume on advances" -> 20d avg volume >= 50d avg
        volume at T (mild demand confirmation; S&P 500 names all liquid).
      * M: O'Neil follow-through days -> breadth gate: fraction of PIT
        members above 200d MA >= 55%. Cash leg earns the 3-month
        T-bill rate via BIL (Nov 20, 2026, library cash principle —
        see below; the book specifies no cash yield and publishes no
        composite backtest, so there is no paper-zero to preserve).
      * Universe: canslim/canslim_nogate use PIT S&P 500 (large-cap) vs
        O'Neil's all-cap growth hunting ground — expect few true CAN SLIM
        names (the strict screen is a watchlist on large caps).
        canslim_sm uses PIT S&P SmallCap 600, the more faithful universe.

ALGORITHM INTUITION:
  The bet: institutional-grade growth (accelerating earnings + high ROE)
  in confirmed leaders (new highs, top-quintile RS, volume demand),
  bought only when the market tide is rising. Each letter is a veto —
  CAN SLIM is a consensus screen, not a ranking model.

WHEN IT WORKS:
  Growth-led bull markets with broad participation (2016-2017, 2019-2021):
  accelerating earners at new highs keep working and the M gate stays
  permissive.

WHEN IT DOESN'T:
  Value/cyclical rotations (2022): the screen structurally owns expensive
  growth into multiple compression. Whipsaw markets flip the M gate and
  grind the portfolio through cash round-trips. Narrow mega-cap rallies
  fail the breadth gate while the index rises — the gate lags.

PAPER-UNIQUE ITEMS:
  - PIT discipline: month-end T uses only fundamentals with acceptedDate
    <= T (data/fundamentals_ttm_pit.parquet); quarterly EPS YoY compares
    eps_q[T] vs eps_q[T-12m] (12m lag approximates the 4-quarter lag);
    volume ratios use data strictly before T.
  - RS percentile and breadth gate are cross-sectional at T over PIT
    members with valid prices.
  - Cash (M-gate failure) earns the 3-month T-bill rate via BIL —
    the cash sleeve is an explicit BIL position in B and X (Nov 20,
    2026, library cash principle). Before Nov 20, 2026 cash earned
    0% (T-bill yield omitted — conservative, documented); that
    understated the gated mode in high-rate regimes (2022–2023)
    by design. The O'Neil book specifies no cash yield and
    publishes no composite backtest, so there is no paper-zero
    figure to preserve: no dual mode, the cash leg itself changes.
  - Selection: pass-all -> rank by 12-1 momentum -> top 25 EW. Empty
    pass set -> cash (BIL return), not forced picks.

DRAWDOWN ANATOMY:
  (Measured Nov 20, 2026 on the post-BIL equity; both episodes observed.)
  - Mar 2025 (worst, -14.14%): peak 1.1745 on 2025-02-28 -> trough
    2025-03-13 (eq 1.0084). The Feb-28 signal's top-25 entered Mar 3
    into the growth selloff; the position rode the drawdown through
    March. NOT recovered as of 2026-10-09 (final equity 1.0891 vs
    peak 1.1745).
  - Feb 2020 (-11.27%): peak 1.1494 on 2020-02-19 -> trough 2020-02-27
    (eq 1.0198). The Jan-31 signal's top-25 rode the Feb selloff and
    exited Mar 2 (eq 1.0418) — BEFORE the March COVID crash, which the
    strategy sat out in cash. Recovered 2024-09-06, entirely via
    T-bill accrual in the cash years (no stock position in between).
  - Pre-BIL MaxDD was -22.19% (same episodes, deeper relative to the
    flat-cash peak); BIL compounding lifts the equity between
    episodes, shallowing the worst to -14.14%.
  - Observed vs inferred: depths observed; the M gate's role is
    inferred and minor — the gate never binds differentially over
    this window, so no drawdown episode is attributable to it.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "strategy_canslim.py")
  - Strategy-specific: data/canslim_validation_20261012.csv (Oct 12
    validation; superseded by the runner — retained for provenance)
  - Cash leg (Nov 20, 2026): runner trial, Nov-20 panel, 0 omitted —
    canslim and canslim_nogate both +1.24% CAGR / +0.22 Sharpe /
    -14.14% MaxDD, 2019-11-01 -> 2026-10-09 (was -1.36% / -0.30 /
    -22.19% with cash at 0%; the +2.60pp CAGR swing is the T-bill
    yield on a ~96% cash sleeve). tests/fixtures/expected/canslim.json
    locks the post-BIL golden (regenerated Nov 20, 2026; the prior
    golden was already stale — Oct-17 figures, pre-#100 fix).
  - Plots: plots/ (dashboard PNGs named by strategy)

MAINTENANCE NOTE FOR AI AGENTS:
  If you modify this strategy's logic, thresholds, universe, rebalance
  rules, or data sources, you MUST update the documentation sections
  above to match. Specifically:
  - SOURCE: keep the deviation list accurate; any new proxy or dropped
    factor gets a bullet here.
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

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "data"))
from ensure_cache import ensure_cache  # noqa: E402
from investable_universe import members_on  # noqa: E402

from trading_calendar import month_end

# Explicit data sources: only yahoo/fmp names reach the price loader.
# Self-loading PIT universes (screened tickers are dynamic); BIL is the
# cash leg (Nov 20, 2026): loaded from taa_prices.csv via ensure_cache
# in run() (raises loudly if missing) and credited to the uninvested
# remainder in the honest engine and in B/X. "L" was a junk discovery
# token (CAN SLIM factor letter) and stays out.
DATA_SOURCES = {
    "yahoo": ["BIL"],
    "fmp": [],
    "fred": [],
    "parquet": ["fundamentals_ttm_pit.parquet", "sp500_ohlcv.parquet", "sp600_ohlcv.parquet"],
    "csv": ["canslim_validation_20261012.csv", "taa_prices.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
SP500_OHLCV = os.path.join(DATA, "sp500_ohlcv.parquet")
try:
    FUND_CACHE = ensure_cache("fundamentals_ttm_pit.parquet")
except Exception:
    # Import must never fail; runner ensures caches at startup.
    # Falls back to expected path; will fail loudly if actually used.
    FUND_CACHE = os.path.join(DATA, "fundamentals_ttm_pit.parquet")

GAMMA = 0.0002  # 2bps half-turnover cost (Maulin's standing realistic cost)
TOP_N = 25
RS_PCT = 80  # L: RS rating cutoff (percentile)
M_BREADTH = 0.55  # M: fraction of members above 200d MA

MODE_PARAMS = {
    "canslim": {
        "label": "CAN SLIM full screen (S&P 500) + M market gate",
        "universe": "sp500",
        "use_m_gate": True,
        "tickers": {"cash": "BIL"},
    },
    "canslim_nogate": {
        "label": "CAN SLIM screen only, S&P 500 (no M gate)",
        "universe": "sp500",
        "use_m_gate": False,
        "tickers": {"cash": "BIL"},
    },
}
MODE_REGISTRY = {k: None for k in MODE_PARAMS}  # filled after class def


# ============================================================
# DATA
# ============================================================
def load_ohlcv(universe="sp500"):
    path = os.path.join(DATA, "sp600_ohlcv.parquet") if universe == "sp600" else SP500_OHLCV
    px = pd.read_parquet(path).sort_index()
    return (px["Close"].astype(float), px["Open"].astype(float), px["Volume"].astype(float))


def load_fund_panel():
    panel = pd.read_parquet(FUND_CACHE)
    return {f: panel[f] for f in panel.columns.levels[0]}


def load_bil_returns(idx):
    """Daily BIL returns aligned to ``idx`` (raises loudly if missing).

    BIL (3-month T-bill ETF, first valid 2007-05-30) is the cash leg
    (Nov 20, 2026, library cash principle). Loaded from the shared
    taa_prices.csv panel via ensure_cache — the same single source for
    standalone and runner runs, so the two paths cannot disagree.
    """
    path = ensure_cache("taa_prices.csv")
    px = pd.read_csv(path, index_col=0, parse_dates=True)
    if "BIL" not in px.columns:
        raise RuntimeError(f"BIL missing from taa_prices.csv ({path}) — cash leg cannot earn T-bills")
    bil = px["BIL"].astype(float).sort_index()
    bil = bil.reindex(pd.to_datetime(idx), method="ffill")
    if bil.isna().all():
        raise RuntimeError(f"BIL has no valid prices over the canslim window ({path})")
    rets = bil.pct_change(fill_method=None).fillna(0.0)
    if (rets.loc[bil.notna()] == 0.0).all():
        raise RuntimeError("BIL returns are all zero over the canslim window — cash leg not earning")
    return rets


# ============================================================
# STRATEGY
# ============================================================
class CanSlim(Algo):
    """O'Neil CAN SLIM screen. Monthly, next-open, top-25 EW."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "CanSlim":
        key = mode.lower()
        if key not in MODE_PARAMS:
            raise ValueError(f"Unknown canslim mode: {mode}")
        cfg = MODE_PARAMS[key].copy()
        return CanSlim(mode=key, **cfg, **kwargs)

    def __init__(self, mode="canslim", universe="sp500", use_m_gate=True, gamma=GAMMA, **kwargs):
        super().__init__()
        self.mode = mode
        self.universe = universe
        self.use_m_gate = use_m_gate
        self.gamma = gamma
        self._coverage = {}
        self._gate = {}

    # --------------------------------------------------------
    def _monthly_weights(self, closes, volumes, fund):
        months = month_end(closes[closes.notna().any(axis=1)], "last").index
        tickers = list(closes.columns)
        closes_m = month_end(closes[closes.notna().any(axis=1)], "last")
        mom = closes_m.shift(1) / closes_m.shift(12) - 1.0  # 12-1
        hi52 = month_end(closes.rolling(252, min_periods=200).max(), "last")
        v20 = month_end(volumes.rolling(20).mean(), "last")
        v50 = month_end(volumes.rolling(50).mean(), "last")
        ma200 = month_end(closes.rolling(200).mean(), "last")

        eps_q = fund["eps_q"].reindex(months)
        eps_ttm = fund["eps_ttm"].reindex(months)
        ni_ttm = fund["ni_ttm"].reindex(months)
        equity = fund["equity"].reindex(months)
        fcols = set(eps_q.columns)

        B = pd.DataFrame(0.0, index=months, columns=tickers)
        # positional 12/24/36-month lags (robust to leap-year Feb anchors)
        for i in range(36, len(months)):
            T = months[i]
            T12, T24, T36 = months[i - 12], months[i - 24], months[i - 36]
            tstr = T.date().isoformat()
            members = [t for t in members_on(self.universe, tstr) if t in closes.columns and t in fcols]
            if not members:
                continue
            # --- M gate: breadth over this universe ---
            if self.use_m_gate:
                abv = (closes_m.loc[T, members] > ma200.loc[T, members]).mean()
                self._gate[T] = bool(abv >= M_BREADTH)
                if not self._gate[T]:
                    self._coverage[T] = (len(members), 0)
                    continue  # cash

            def _r(panel, dt, members=members):
                return panel.loc[dt].reindex(members)

            m = pd.DataFrame(index=members)
            q, q4, q8 = _r(eps_q, T), _r(eps_q, T12), _r(eps_q, T24)
            g_now = q / q4 - 1.0
            g_prev = q4 / q8 - 1.0
            # C: quarterly EPS +25% YoY and accelerating
            m["C"] = (q4 > 0) & (g_now >= 0.25) & ((g_now >= g_prev) | ~(q8.notna() & (q8 > 0)))
            e0, e1, e2, e3 = (_r(eps_ttm, T), _r(eps_ttm, T12), _r(eps_ttm, T24), _r(eps_ttm, T36))
            # A: TTM EPS +25% YoY in each of last 3 years, all positive
            m["A"] = (
                (e0 > 0)
                & (e1 > 0)
                & (e2 > 0)
                & (e3 > 0)
                & (e0 / e1 - 1 >= 0.25)
                & (e1 / e2 - 1 >= 0.25)
                & (e2 / e3 - 1 >= 0.25)
            )
            # A2: ROE >= 17% (equity must be positive — a negative/negative
            # ratio would otherwise fake a pass)
            _eq = _r(equity, T)
            m["ROE"] = (_r(ni_ttm, T) / _eq >= 0.17) & (_eq > 0)
            # N: within 15% of 52-week high
            m["N"] = _r(closes_m, T) >= 0.85 * _r(hi52, T)
            # S: demand — 20d avg volume >= 50d avg volume
            m["S"] = (_r(v20, T) >= _r(v50, T)) & (_r(v50, T) > 0)
            # L: RS >= 80th percentile
            mr = mom.loc[T].reindex(members)
            m["L"] = mr >= mr.quantile(RS_PCT / 100.0)
            fac = m.fillna(False).astype(bool)
            npass = fac.sum(axis=1)
            strict = fac[npass == 6].index.tolist()
            self._coverage[T] = (len(members), len(strict))
            if strict:
                ranked = mr.loc[strict].sort_values(ascending=False).head(TOP_N).index.tolist()
                B.loc[T, ranked] = 1.0 / len(ranked)
        return B

    # --------------------------------------------------------
    def _run_open(self, closes, opens, B_m, initial_wealth=1.0, bil_rets=None):
        """Monthly decisions, honest next-open execution (long-only).

        The uninvested remainder earns the 3-month T-bill rate via BIL
        (Nov 20, 2026, library cash principle): ``bil_rets`` is the
        daily BIL return series aligned to ``closes.index``. The cash
        held at the previous close earns the full day's BIL return in
        the overnight step — the same convention the runner applies to
        a BIL weight via B.shift(1)*(X-1) — and 1.0 intraday, so a
        full-cash day returns exactly r_bil.
        """
        tickers = list(closes.columns)
        n = len(tickers)
        idx = closes.index
        if bil_rets is None:
            bil_arr = np.zeros(len(idx))
        else:
            bil_arr = np.asarray(bil_rets.reindex(idx).fillna(0.0), dtype=float)
        trade_map = {}
        for T, w in B_m.iterrows():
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
            W *= float(b_hat @ o_rel) + (1.0 - b_hat.sum()) * (1.0 + bil_arr[d])  # overnight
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
        # Delay all-zero (trade-to-cash) month-end rows by one day: on a
        # trade-to-cash day the honest return is the overnight gap on the
        # OLD position plus exit costs, but B.shift(1)[trade day] would
        # be the NEW (all-zero) weights, leaving the fill-aware X below
        # nothing to attach that day's return to. Recording the old
        # weights on the month-end row itself (the zero takes effect on
        # the trade day, when the exit actually happens) closes that gap
        # without touching re-entry days, where the NEW weights are what
        # B.shift(1) must carry. (#100 Pattern-A refinement of #177.)
        for T in B_m.index:
            if float(B_m.loc[T].sum()) == 0.0 and T in B_d.index:
                pos = idx.get_loc(T)
                if pos > 0:
                    B_d.loc[T] = B_d.iloc[pos - 1].values

        # Cash sleeve as an explicit BIL position (Nov 20, 2026): the
        # uninvested remainder, computed AFTER the zero-row delay above
        # so it reflects the final stock weights. B rows sum to 1.0 from
        # the first signal month on.
        B_d["BIL"] = 1.0 - B_d.sum(axis=1)
        X_d["BIL"] = 1.0 + pd.Series(bil_arr, index=idx)

        # Fill-aware X (fixed 2026-11-14 per #100 Pattern-A; same issue
        # class as #177 darvas / #178 defabsret / #165 nr7). The honest
        # engine compounds overnight (close->open) and intraday
        # (open->close) separately, and trades at the OPEN of the day
        # after month-end T (overnight gap belongs to the OLD position,
        # new position earns intraday only, minus 2bps costs). The runner
        # always computes (B.shift(1)*(X-1)) with X as close-to-close,
        # which (a) credits the new position with the overnight gap it
        # never earned, and (b) misses the overnight/intraday compounding
        # split. Instead, encode the EXACT honest daily return R[d]
        # uniformly into X_d[d] so that B.shift(1)[d] @ (X_d[d]-1) == R[d]
        # to machine precision.
        wealth_s = pd.Series(wealth, index=idx)
        honest_rets = wealth_s.pct_change().fillna(0.0)
        n_cash_mismatch = 0
        B_shifted = B_d.shift(1)
        for day in idx:
            if day not in X_d.index or day not in B_shifted.index:
                continue
            R = honest_rets.loc[day]
            b_row = B_shifted.loc[day].fillna(0.0)
            w_sum = float(b_row[tickers].sum())
            cash_w = float(b_row["BIL"])
            r_bil = float(bil_arr[idx.get_loc(day)])
            if w_sum > 1e-12:
                # Stocks carry R minus the BIL leg's contribution: the
                # runner credits BIL via its own column (cash_w * r_bil),
                # so the stock columns must encode only the remainder.
                # X_d["BIL"] above already carries 1 + r_bil.
                X_d.loc[day, tickers] = 1.0 + (R - cash_w * r_bil) / w_sum
            elif abs(R - cash_w * r_bil) > 1e-12:
                # No stock weight and the BIL leg does not cover R either
                # (only the very first trade day, which the runner drops
                # anyway). All-cash days are covered: the runner records
                # cash_w * r_bil = r_bil via the BIL column.
                n_cash_mismatch += 1
        res = AlgoResult(X_d.loc[eq.index], B_d.loc[eq.index], initial_wealth=initial_wealth)
        res.mode = self.mode
        res.execution = "open"
        res.equity_net = eq / eq.iloc[0] * initial_wealth
        res.daily_turnover = to_s
        res.n_cash_mismatch_days = n_cash_mismatch
        return res

    # --------------------------------------------------------
    def required_tickers(self):
        # run() self-loads its universe; give the runner a non-empty panel.
        return [_TICKERS["cash"]]

    def run(self, S=None, n_jobs=1, log_progress=True):
        closes, opens, volumes = load_ohlcv(self.universe)
        fund = load_fund_panel()
        bil_rets = load_bil_returns(closes.index)
        B_m = self._monthly_weights(closes, volumes, fund)
        res = self._run_open(closes, opens, B_m, bil_rets=bil_rets)
        self._last_result = res
        return res


MODE_REGISTRY = {k: CanSlim for k in MODE_PARAMS}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"CanSlim": ["canslim", "canslim_nogate"]}

# Per-algorithm ticker roles — the single place to update tickers
# for canslim. Algo logic reads tickers from here; never
# hardcode ticker literals in logic. Role names are strategy-specific.
_TICKERS = {
    "cash": "BIL",  # M-gate cash leg (earns BIL; Nov 20, 2026)
}


# ============================================================
# VALIDATION
# ============================================================
from taa_common.metrics import _metrics


def main():
    print("=" * 72)
    print("CAN SLIM — validation (labeled reconstruction; no published target)")
    print("=" * 72)
    rows = []
    for mode in MODE_PARAMS:
        print(f"\n--- {mode} ---", flush=True)
        algo = CanSlim.from_registry(mode)
        res = algo.run(None)
        eq = res.equity_net
        cagr, sharpe, maxdd, years = _metrics(eq)
        to = float(res.daily_turnover.sum() / years) if years else 0.0
        cov = np.mean([c[1] for c in algo._coverage.values()]) if algo._coverage else 0
        print(
            f"  {eq.index[0].date()} -> {eq.index[-1].date()}  "
            f"CAGR {cagr:.2%}  Sharpe {sharpe:.2f}  MaxDD {maxdd:.2%}  "
            f"ann. turnover {to:.2f}x  avg passers {cov:.1f}",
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
                "avg_passers": round(float(cov), 1),
            }
        )
    out = os.path.join(DATA, "canslim_validation_20261012.csv")
    pd.DataFrame(rows).to_csv(out, index=False)
    print(f"\nwrote {out}")


if __name__ == "__main__":
    main()
