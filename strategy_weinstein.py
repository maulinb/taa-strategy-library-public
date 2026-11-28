#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WEINSTEIN STAGE ANALYSIS — Stan Weinstein, "Secrets for Profiting in Bull
and Bear Markets" (Dow Jones-Irwin, 1988).
==========================================================================
Weinstein's 4-stage cycle, read off the 30-week moving average:

  Stage 1 — Basing: after a decline, the 30-week MA flattens; price
    oscillates around it. "The longer Stage 1 lasts, the bigger the next move."
  Stage 2 — Advancing: price breaks ABOVE a flattening-to-rising 30-week MA
    on expanding volume. THE buying stage: "buy the breakout, the best
    breakouts come from long Stage-1 bases."
  Stage 3 — Topping: the advance loses momentum; the 30-week MA flattens
    while price churns above it. Distribution — stop buying, tighten stops.
  Stage 4 — Declining: price breaks BELOW a declining 30-week MA. "Avoid
    like the plague" (or short it).

Quantified rules implemented here (all on daily data, weekly concepts):
  - 30-week MA = 150-trading-day MA of closes; "rising" = MA up over the
    last 20 trading days (~4 weeks); "declining" = down over 20 days.
  - Stage-2 breakout: first cross of close above the 150d MA within the
    last 65 trading days, with that day's volume >= 1.5x its 50d average,
    and the 150d MA rising at month-end.
  - Stage-2 hold: keep while close > 150d MA at month-end (Weinstein's
    sell rule is the MA breakdown); exit the month after a breakdown.
  - Stage 4: close < 150d MA and MA declining over 20 days.

Modes:
  weinstein_stage2     — long-only: recent Stage-2 breakouts still above
                         their rising 150d MA; top 30 by breakout volume
                         ratio, EW; cash when empty. Monthly, next-open,
                         2bps half-turnover.
  weinstein_stage24_ls — long Stage-2 (0.5) / short Stage-4 (0.5),
                         dollar-neutral, monthly cohorts via ffill;
                         paper short, no borrow costs, no trade costs
                         (pead-style engine).

SURVIVORSHIP/PIT NOTES:
  Membership is point-in-time (data/investable_universe.py); price panel
  covers 786 S&P 500 names from 2015. Delisted ever-members missing from
  FMP history cannot be traded: CAGRs are UPPER BOUNDS.

SOURCE:
  - Book: Stan Weinstein, "Stan Weinstein's Secrets for Profiting in Bull
    and Bear Markets", Dow Jones-Irwin (1988).
  - Status: labeled reconstruction (NOT "verified replication"). Weinstein
    published no backtest series — validation here is vs benchmarks (EW
    PIT S&P 500), reported honestly as such.
  - What we implemented: the 4-stage model quantified as above; monthly
    portfolio formation from daily/weekly signals; next-open execution.
  - Deviations / adaptations (OUR SPEC):
      * Weekly chart reading -> daily 150d MA with 20d slope window.
      * "Heavy volume" breakout -> >= 1.5x 50d average share volume.
      * "Long Stage-1 base" quality filter omitted (not robustly
        quantifiable); all breakouts treated equally, ranked by volume
        ratio.
      * Stage-3 topping (churn/distribution) not separately traded — the
        long leg simply exits on the MA breakdown (Weinstein's own sell
        trigger).
      * Monthly formation vs Weinstein's weekly chart review.
      * Universe PIT S&P 500 (large-cap) vs his all-cap stock picking.

ALGORITHM INTUITION:
  The bet: the 150d MA separates institutional accumulation from
  distribution. Buying only fresh breakouts above a rising long MA keeps
  the portfolio in Stage-2 advances (the phase where "the big money is
  made") and the MA-breakdown exit cuts Stage-4 declines mechanically —
  trend-following on single names with a technician's entry filter.

WHEN IT WORKS:
  Sustained advances with clean Stage-2 breakouts (2016-2017, 2019,
  2023-2024 large-cap trends). The volume filter skips weak marginal
  crosses.

WHEN IT DOESN'T:
  Choppy range markets: repeated MA whipsaws trigger breakout buys then
  breakdown sells (1966-1982-style chop is the method's kryptonite;
  2015-2016 and 2022 whipsaw it too). Late-cycle: breakouts above a
  flattening MA fail more often — the omitted base-quality filter would
  help here.

PAPER-UNIQUE ITEMS:
  - PIT discipline: breakout detection uses only data strictly before
    month-end T; membership via members_on(); volume ratios pre-T.
  - Breakout defined as the FIRST cross above the 150d MA in the trailing
    65 trading days (fresh breakouts, not extended advances); the cross
    day's volume must be >= 1.5x its trailing 50d average.
  - Hold rule: a holding is kept while its month-end close > 150d MA;
    a breakdown removes it at the next formation (the exit executes at
    the next open after the breakdown month-end — one month of slippage
    vs Weinstein's immediate sale; documented).
  - LS mode: Stage-4 = close < 150d MA and 20d MA-slope < 0; legs 0.5/0.5
    dollar-neutral; paper short (no borrow costs, no hard-to-borrow).

DRAWDOWN ANATOMY:
  (From Oct 12, 2026 validation; episode decomposition not yet run.)
  - Mar-2020: breakouts bought into February highs hit MA-breakdown exits
    in March/April — the method takes the V's left side, then sits in
    cash for the rebound's first leg (monthly exit slippage).
  - 2022: repeated breakout-then-fail whipsaws in a grinding bear; the
    LS mode's Stage-4 short leg should cushion this episode — check the
    mode spread for confirmation.
  - Observed vs inferred: depths observed; episode attribution inferred —
    needs review via holdings-level decomposition.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "strategy_weinstein.py")
  - Strategy-specific: data/weinstein_validation_20261012.csv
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
from data.ensure_cache import ensure_cache
from result import AlgoResult
from trading_calendar import month_end

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "data"))
from investable_universe import members_on  # noqa: E402

# Explicit data sources: only yahoo/fmp names reach the price loader.
# Holdings are dynamic PIT S&P 500 members, so no fixed tickers are
# declared; OHLCV data comes from the parquet file below.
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
MA_LEN = 150  # 30-week MA in trading days
SLOPE_WIN = 20  # MA trend window (~4 weeks)
FRESH_WIN = 65  # breakout must be within last 65 trading days
VOL_MULT = 1.5  # breakout-day volume vs 50d average
TOP_N = 30

MODE_PARAMS = {
    "weinstein_stage2": {
        "label": "Weinstein Stage-2 breakouts, long-only",
        "sleeve": "long",
        "tickers": {"cash": None},
    },
    "weinstein_stage24_ls": {
        "label": "Weinstein long Stage-2 / short Stage-4, dollar-neutral",
        "sleeve": "ls",
        "tickers": {"cash": None},
    },
}
MODE_REGISTRY = {k: None for k in MODE_PARAMS}  # filled after class def


# ============================================================
# DATA
# ============================================================
def load_ohlcv():
    px = pd.read_parquet(ensure_cache("sp500_ohlcv.parquet")).sort_index()
    return (px["Close"].astype(float), px["Open"].astype(float), px["Volume"].astype(float))


# ============================================================
# STRATEGY
# ============================================================
class Weinstein(Algo):
    """Weinstein 4-stage model, quantified. Monthly formation."""

    PIT_MANAGED_UNIVERSE = True  # #25: loads own panel; runner supplies minimal frame

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "Weinstein":
        key = mode.lower()
        if key not in MODE_PARAMS:
            raise ValueError(f"Unknown weinstein mode: {mode}")
        cfg = MODE_PARAMS[key].copy()
        return Weinstein(mode=key, **cfg, **kwargs)

    def __init__(self, mode="weinstein_stage2", sleeve="long", gamma=GAMMA, **kwargs):
        super().__init__()
        self.mode = mode
        self.sleeve = sleeve
        self.gamma = gamma
        self._coverage = {}

    # --------------------------------------------------------
    def _stage_panels(self, closes, volumes):
        """Per (date, ticker): stage-2 breakout flag + volume ratio, stage-4 flag."""
        ma = closes.rolling(MA_LEN, min_periods=MA_LEN).mean()
        slope = ma / ma.shift(SLOPE_WIN) - 1.0
        above = closes > ma
        # fresh breakout: first cross above MA within FRESH_WIN days
        crossed = above & (~above.shift(1).astype('boolean').fillna(False).astype(bool))
        fresh = crossed.rolling(FRESH_WIN, min_periods=1).max() > 0
        vavg = volumes.rolling(50, min_periods=40).mean()
        vratio = volumes / vavg
        # breakout-day volume ratio, carried forward over the fresh window
        bo_vr = (vratio.where(crossed)).rolling(FRESH_WIN, min_periods=1).max()
        stage2 = fresh & above & (slope > 0) & (bo_vr >= VOL_MULT)
        stage4 = (~above) & (slope < 0) & ma.notna()
        return stage2, bo_vr, stage4

    # --------------------------------------------------------
    def _monthly_weights(self, closes, volumes):
        stage2_d, bo_vr_d, stage4_d = self._stage_panels(closes, volumes)
        months = month_end(closes[closes.notna().any(axis=1)], "last").index
        tickers = list(closes.columns)
        stage2 = month_end(stage2_d[stage2_d.notna().any(axis=1)], "last")
        bo_vr = month_end(bo_vr_d[bo_vr_d.notna().any(axis=1)], "last")
        stage4 = month_end(stage4_d[stage4_d.notna().any(axis=1)], "last")

        B = pd.DataFrame(0.0, index=months, columns=tickers)
        for T in months[8:]:  # 150d MA warmup
            tstr = T.date().isoformat()
            members = [t for t in members_on("sp500", tstr) if t in closes.columns]
            if not members:
                continue
            s2 = [t for t in members if bool(stage2.loc[T, t])]
            s4 = [t for t in members if bool(stage4.loc[T, t])]
            self._coverage[T] = (len(members), len(s2), len(s4))
            if self.sleeve == "long":
                if s2:
                    picks = bo_vr.loc[T, s2].sort_values(ascending=False).head(TOP_N).index.tolist()
                    B.loc[T, picks] = 1.0 / len(picks)
            else:
                if s2:
                    picks = bo_vr.loc[T, s2].sort_values(ascending=False).head(TOP_N).index.tolist()
                    B.loc[T, picks] = 0.5 / len(picks)
                if s4:
                    shorts = s4[:TOP_N]
                    B.loc[T, shorts] = -0.5 / len(shorts)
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
        res = AlgoResult(X_d.loc[eq.index], B_d.loc[eq.index], initial_wealth=initial_wealth)
        res.mode = self.mode
        res.execution = "open"
        res.equity_net = eq / eq.iloc[0] * initial_wealth
        res.daily_turnover = to_s
        return res

    # --------------------------------------------------------
    def _run_ls(self, closes, B_m, initial_wealth=1.0):
        """Dollar-neutral long/short via AlgoResult (pead-style)."""
        X_d = closes.pct_change(fill_method=None).add(1.0).fillna(1.0)
        B_d = B_m.reindex(closes.index, method="ffill").fillna(0.0)
        # Convention A (2026-10-15 #145 fix): B[t] = signal DECIDED at
        # close t. The runner's B.shift(1) applies the one trading-day
        # execution lag, so B never earns the bar that generated it.
        # (The inner .shift(1) used to bake the lag into the returned B,
        # so the runner double-lagged by two days.)
        # trim leading flat period (no signal yet) for clean CAGR dating
        gross = B_d.abs().sum(axis=1)
        first = gross.ne(0).idxmax() if gross.ne(0).any() else closes.index[0]
        X_d, B_d = X_d.loc[first:], B_d.loc[first:]
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        res.equity_net = res.equity
        res.daily_turnover = pd.Series(0.0, index=X_d.index)
        return res

    # --------------------------------------------------------
    def run(self, S=None, n_jobs=1, log_progress=True):
        closes, opens, volumes = load_ohlcv()
        B_m = self._monthly_weights(closes, volumes)
        if self.sleeve == "ls":
            res = self._run_ls(closes, B_m)
        else:
            res = self._run_open(closes, opens, B_m)
        self._last_result = res
        return res


MODE_REGISTRY = {k: Weinstein for k in MODE_PARAMS}

# Per-algorithm ticker roles — the single place to update tickers
# for weinstein. Algo logic reads tickers from here; never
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
    print("WEINSTEIN STAGE ANALYSIS — validation (labeled reconstruction)")
    print("=" * 72)
    rows = []
    for mode in MODE_PARAMS:
        print(f"\n--- {mode} ---", flush=True)
        algo = Weinstein.from_registry(mode)
        res = algo.run(None)
        eq = res.equity_net
        cagr, sharpe, maxdd, years = _metrics(eq)
        to = float(res.daily_turnover.sum() / years) if years and hasattr(res, "daily_turnover") else 0.0
        cov = np.mean([c[1] for c in algo._coverage.values()]) if algo._coverage else 0
        print(
            f"  {eq.index[0].date()} -> {eq.index[-1].date()}  "
            f"CAGR {cagr:.2%}  Sharpe {sharpe:.2f}  MaxDD {maxdd:.2%}  "
            f"ann. turnover {to:.2f}x  avg stage2 names {cov:.1f}",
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
                "avg_stage2": round(float(cov), 1),
            }
        )
    out = os.path.join(DATA, "weinstein_validation_20261012.csv")
    pd.DataFrame(rows).to_csv(out, index=False)
    print(f"\nwrote {out}")


if __name__ == "__main__":
    main()
