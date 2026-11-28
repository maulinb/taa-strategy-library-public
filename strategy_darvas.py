#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
DARVAS BOX — Nicolas Darvas, "How I Made $2,000,000 in the Stock Market"
(Harper, 1960).
=========================================================================
Darvas (a dancer trading by telegram in the 1950s) bought only stocks
moving to new highs and codified their action into "boxes":

  - A stock rises to a new high, then pulls back. The high prints the BOX
    TOP; the pullback low prints the BOX BOTTOM.
  - Buy when the price breaks ABOVE the box top on rising volume ("the
    stock tells you when to buy").
  - Place the stop just below the breakout level; as the stock advances it
    forms new, higher boxes — the stop ("box") rises with it. Darvas
    pyramided into rising boxes and never bought a stock going down.

Quantified rules implemented here:
  - Box top = highest high of the trailing 60 trading days; box bottom =
    lowest low of the trailing 60 trading days (the box that contains
    today's action).
  - Breakout: close crosses above the prior 60d box top within the last
    20 trading days, on volume >= 1.25x its 50d average that day.
  - New-highs filter (Darvas bought only new-high ground): box top >=
    90% of the 252d high.
  - Hold while month-end close > box bottom (the rising-box trailing stop);
    a close below the box bottom exits at the next formation.
  - No pyramiding (documented omission); equal-weight top 30 by breakout
    volume ratio.

Modes (monthly formation, next-open execution, 2bps half-turnover cost):
  darvas_box        — box-bottom trailing stop (baseline)
  darvas_box_tight  — stop at the box TOP (Darvas's original tight stop
                      just under the breakout; more whipsaw, smaller losses)

SURVIVORSHIP/PIT NOTES:
  Membership is point-in-time (data/investable_universe.py); price panel
  covers 786 S&P 500 names from 2015. Delisted ever-members missing from
  FMP history cannot be traded: CAGRs are UPPER BOUNDS.

SOURCE:
  - Book: Nicolas Darvas, "How I Made $2,000,000 in the Stock Market",
    Harper & Row (1960).
  - Status: labeled reconstruction (NOT "verified replication"). Darvas
    published trade anecdotes, not a backtest series — validation here is
    vs benchmarks (EW PIT S&P 500), reported honestly as such.
  - What we implemented: the box/breakout/stop mechanics above on PIT
    S&P 500; monthly formation; next-open execution.
  - Deviations / adaptations (OUR SPEC):
      * Telegram daily highs/lows -> daily OHLCV panel; 60d box window
        (Darvas's boxes spanned weeks; 60 trading days ~ 3 months).
      * "Rising volume" -> breakout-day volume >= 1.25x 50d average.
      * Stop: baseline uses box bottom (kinder); tight mode uses box top
        (Darvas's "just below the breakout" stop).
      * No pyramiding into rising boxes (position sizing fixed EW).
      * Monthly formation vs Darvas's daily telegram review; exit executes
        at the next open after the breakdown month-end (up to ~1 month of
        slippage vs his immediate stop; documented).
      * Universe PIT S&P 500 large-cap vs his all-cap new-high hunting.

ALGORITHM INTUITION:
  The bet: new-high breakouts on volume mark institutional accumulation;
  the box bottom is where the buyers showed up last — a natural,
  price-defined stop. The system buys strength (never weakness) and lets
  the rising box ratchet risk down to zero, exactly Darvas's "the stock
  tells you when to buy — and when to sell."

WHEN IT WORKS:
  Trending bull markets with healthy new-high breakouts (2016-2017,
  2019-2021, 2023-2024): breakouts follow through and boxes ratchet up.

WHEN IT DOESN'T:
  False-breakout regimes (2015-2016 chop, 2022 bear): breakouts fail back
  into the box and the stop takes a full box-height loss each time. The
  tight mode whipsaws harder but loses less per failure. Deep-V crashes:
  monthly exit slippage rides the gap down.

PAPER-UNIQUE ITEMS:
  - PIT discipline: box/breakout/volume use only data strictly before
    month-end T; membership via members_on().
  - Breakout freshness: the cross above the prior 60d box top must be
    within the last 20 trading days (fresh breakouts, not extended runs).
  - The new-highs filter (box top >= 0.90 x 252d high) is evaluated at T.
  - Hold rule: month-end close > box bottom (baseline) keeps the name;
    otherwise it is dropped at the next formation. The box is recomputed
    monthly, so the stop trails upward with the stock — Darvas's rising
    box, mechanized. Tight mode: the stop is the broken box-top level
    (carried forward 20 trading days) — the breakout must still hold
    above the old box top, Darvas's "just under the breakout" stop.
  - Execution accounting (fixed 2026-10-15 per #177): the honest engine
    trades at next open, crediting the overnight gap to the OLD position.
    The runner-facing X_d encodes the EXACT honest daily return
    uniformly on every day (not close-to-close), so the library runner's
    (B.shift(1)*(X-1)) reproduces the simulated equity to machine
    precision. Same issue class as #165 (nr7 fill-aware X).

DRAWDOWN ANATOMY:
  (From Oct 12, 2026 validation; episode decomposition not yet run.)
  - Expect MaxDD in failed-breakout clusters: 2022's bear-market rallies
    print textbook Darvas breakouts that fail back into the box; each
    costs roughly the box height.
  - Mar-2020: breakouts bought in February hit box-bottom stops in March;
    monthly formation delays the exit by up to a month.
  - Observed vs inferred: depths observed; episode attribution inferred —
    needs review via holdings-level decomposition.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "strategy_darvas.py")
  - Strategy-specific: data/darvas_validation_20261012.csv
  - Plots: plots/ (dashboard PNGs named by strategy)

MAINTENANCE NOTE FOR AI AGENTS:
  If you modify this strategy's logic, thresholds, universe, rebalance
  rules, or data sources, you MUST update the documentation sections
  above to match. Specifically:
  - SOURCE: keep the deviation list accurate; any new proxy or dropped
    rule gets a bullet here.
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
from investable_universe import members_on  # noqa: E402

from data.ensure_cache import ensure_cache
from trading_calendar import month_end

# Explicit data sources: only yahoo/fmp names reach the price loader.
# Dynamic S&P 500 screen universe (no fixed tickers); fully-invested sleeves.
DATA_SOURCES = {
    "yahoo": [],
    "fmp": [],
    "fred": [],
    "parquet": ["sp500_ohlcv.parquet"],
    "csv": [],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
SP500_OHLCV = os.path.join(DATA, "sp500_ohlcv.parquet")

GAMMA = 0.0002  # 2bps half-turnover cost (Maulin's standing realistic cost)
BOX_WIN = 60  # box lookback in trading days
FRESH_WIN = 20  # breakout must be within last 20 trading days
VOL_MULT = 1.25  # breakout-day volume vs 50d average
HIGH_WIN = 252  # new-highs filter window
HIGH_PCT = 0.90  # box top >= 90% of 252d high
TOP_N = 30

MODE_PARAMS = {
    "darvas_box": {
        "label": "Darvas box breakout, box-bottom trailing stop",
        "stop": "bottom",
        "tickers": {"cash": None},
    },
    "darvas_box_tight": {
        "label": "Darvas box breakout, tight stop at box top",
        "stop": "top",
        "tickers": {"cash": None},
    },
}
MODE_REGISTRY = {k: None for k in MODE_PARAMS}  # filled after class def


# ============================================================
# DATA
# ============================================================
def load_ohlcv():
    px = pd.read_parquet(ensure_cache("sp500_ohlcv.parquet")).sort_index()
    return (
        px["Close"].astype(float),
        px["Open"].astype(float),
        px["High"].astype(float),
        px["Low"].astype(float),
        px["Volume"].astype(float),
    )


# ============================================================
# STRATEGY
# ============================================================
class Darvas(Algo):
    """Darvas box breakout system. Monthly formation, next-open."""

    PRICE_TYPE = "absolute"
    PIT_MANAGED_UNIVERSE = True

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "Darvas":
        key = mode.lower()
        if key not in MODE_PARAMS:
            raise ValueError(f"Unknown darvas mode: {mode}")
        cfg = MODE_PARAMS[key].copy()
        return Darvas(mode=key, **cfg, **kwargs)

    def __init__(self, mode="darvas_box", stop="bottom", gamma=GAMMA, **kwargs):
        super().__init__()
        self.mode = mode
        self.stop = stop
        self.gamma = gamma
        self._coverage = {}

    # --------------------------------------------------------
    def _box_panels(self, closes, highs, lows, volumes):
        """Daily box-top / box-bottom / breakout-flag / breakout-volume-ratio.

        Also the breakout LEVEL (the old box top that was broken, carried
        forward FRESH_WIN days) — the tight stop sits just under it.
        """
        box_top = highs.rolling(BOX_WIN, min_periods=BOX_WIN).max()
        box_bot = lows.rolling(BOX_WIN, min_periods=BOX_WIN).min()
        # breakout: close crosses above the PREVIOUS box top
        crossed = closes > box_top.shift(1)
        fresh_cross = crossed & (~crossed.shift(1).astype('boolean').fillna(False).astype(bool))
        fresh = fresh_cross.rolling(FRESH_WIN, min_periods=1).max() > 0
        vavg = volumes.rolling(50, min_periods=40).mean()
        vratio = volumes / vavg
        bo_vr = vratio.where(fresh_cross).rolling(FRESH_WIN, min_periods=1).max()
        # the broken box-top level, carried forward (tight-stop reference)
        bo_level = box_top.shift(1).where(fresh_cross).rolling(FRESH_WIN, min_periods=1).max()
        hi252 = highs.rolling(HIGH_WIN, min_periods=200).max()
        near_high = box_top >= HIGH_PCT * hi252
        breakout = fresh & near_high & (bo_vr >= VOL_MULT)
        return box_top, box_bot, breakout, bo_vr, bo_level

    # --------------------------------------------------------
    def _monthly_weights(self, closes, highs, lows, volumes):
        box_top_d, box_bot_d, breakout_d, bo_vr_d, bo_level_d = self._box_panels(closes, highs, lows, volumes)
        months = month_end(closes[closes.notna().any(axis=1)], "last").index
        tickers = list(closes.columns)
        breakout = month_end(breakout_d[breakout_d.notna().any(axis=1)], "last")
        bo_vr = month_end(bo_vr_d[bo_vr_d.notna().any(axis=1)], "last")
        box_bot = month_end(box_bot_d[box_bot_d.notna().any(axis=1)], "last")
        bo_level = month_end(bo_level_d[bo_level_d.notna().any(axis=1)], "last")
        closes_m = month_end(closes[closes.notna().any(axis=1)], "last")

        B = pd.DataFrame(0.0, index=months, columns=tickers)
        for T in months[12:]:  # 252d high warmup
            tstr = T.date().isoformat()
            members = [t for t in members_on("sp500", tstr) if t in closes.columns]
            if not members:
                continue
            # baseline: trailing stop at box bottom; tight: stop just under
            # the broken box-top level (the breakout must still hold).
            stop_lvl = bo_level if self.stop == "top" else box_bot
            qual = [
                t
                for t in members
                if bool(breakout.loc[T, t]) and pd.notna(stop_lvl.loc[T, t]) and closes_m.loc[T, t] > stop_lvl.loc[T, t]
            ]
            self._coverage[T] = (len(members), len(qual))
            if qual:
                picks = bo_vr.loc[T, qual].sort_values(ascending=False).head(TOP_N).index.tolist()
                B.loc[T, picks] = 1.0 / len(picks)
        return B

    # --------------------------------------------------------
    def _run_open(self, closes, opens, B_m, initial_wealth=1.0):
        """Monthly decisions, honest next-open execution (long-only)."""
        tickers = list(closes.columns)
        n = len(tickers)
        idx = closes.index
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

        # Fill-aware X on ALL days (fixed 2026-10-15 per #177; same
        # issue class as #165 nr7). The honest engine compounds overnight
        # (close->open) and intraday (open->close) separately, and trades
        # at the OPEN of the day after month-end T (overnight gap belongs
        # to the OLD position, new position earns intraday only, minus
        # 2bps costs). The runner always computes (B.shift(1)*(X-1)) with
        # X as close-to-close, which (a) credits the new position with
        # the overnight gap it never earned, and (b) misses the
        # overnight/intraday compounding split. Instead, encode the EXACT
        # honest daily return R[d] uniformly into X_d[d] so that
        # B.shift(1)[d] @ (X_d[d]-1) == R[d] to machine precision.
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
    def run(self, S=None, n_jobs=1, log_progress=True):
        closes, opens, highs, lows, volumes = load_ohlcv()
        B_m = self._monthly_weights(closes, highs, lows, volumes)
        res = self._run_open(closes, opens, B_m)
        self._last_result = res
        return res


MODE_REGISTRY = {k: Darvas for k in MODE_PARAMS}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"Darvas": ["darvas_box", "darvas_box_tight"]}

# Per-algorithm ticker roles — the single place to update tickers
# for darvas. Algo logic reads tickers from here; never
# hardcode ticker literals in logic. Role names are strategy-specific.
_TICKERS = {
    "cash": None,  # fully-invested sleeve; empty signal -> cash
}


# ============================================================
# VALIDATION
# ============================================================
from taa_common.metrics import _metrics


def main():
    print("=" * 72)
    print("DARVAS BOX — validation (labeled reconstruction; no published target)")
    print("=" * 72)
    rows = []
    for mode in MODE_PARAMS:
        print(f"\n--- {mode} ---", flush=True)
        algo = Darvas.from_registry(mode)
        res = algo.run(None)
        eq = res.equity_net
        cagr, sharpe, maxdd, years = _metrics(eq)
        to = float(res.daily_turnover.sum() / years) if years else 0.0
        cov = np.mean([c[1] for c in algo._coverage.values()]) if algo._coverage else 0
        print(
            f"  {eq.index[0].date()} -> {eq.index[-1].date()}  "
            f"CAGR {cagr:.2%}  Sharpe {sharpe:.2f}  MaxDD {maxdd:.2%}  "
            f"ann. turnover {to:.2f}x  avg qualifiers {cov:.1f}",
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
                "avg_qualifiers": round(float(cov), 1),
            }
        )
    out = os.path.join(DATA, "darvas_validation_20261012.csv")
    pd.DataFrame(rows).to_csv(out, index=False)
    print(f"\nwrote {out}")


if __name__ == "__main__":
    main()
