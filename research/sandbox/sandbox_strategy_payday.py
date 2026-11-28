#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PAYDAY ANOMALY — Ma & Pratt, via Quantpedia.

Hold the S&P 500 index on the 16th calendar day of each month only;
flat the other ~251 trading days a year. Semi-monthly paychecks are
distributed on the 15th; the retirement-contribution portion reaches
the financial institution at the end of that day and is invested the
next day, the 16th — which the source paper finds is the 3rd-best
calendar day of the month (behind only the 1st and 2nd), with the
effect strengthening monotonically by decade from the 1950s through
the 2000s.

Published (Quantpedia strategy page, source-paper performance,
backtest 1980-2010, Table 4 Panel B):
  - Indicative performance 2.57% p.a. (annualised mean return of
    0.214% per month; 12 trading days a year)
  - Estimated volatility 4.31%
  - Maximum drawdown -12.06%
  - Sharpe ratio 0.6
  - 16th-day mean return significantly above other days
    (t = 2.62, p = 0.01 for 1950s-2010s; t = 3.07, p = 0.00 for
    1980s-2010s)

SOURCE:
  - Source paper: Ma, Aixin & Pratt, William Robert, "Payday
    Anomaly" (SSRN). Abstract: abnormal returns exist in the middle
    of the month; the 16th day statistically and economically
    outperforms all other calendar days except the 1st and 2nd. As
    institutions transition to bi-weekly pay schedules, however,
    the mid-month payday anomaly becomes less prominent.
  - Quantpedia strategy page: https://quantpedia.com/strategies/payday-anomaly
    (read in full 2026-10-27; rule + performance table are in text).
  - Also discussed in Quantpedia, "Case study – How to use
    Quantpedia" and "Calendar / Seasonal Trading and Momentum
    Factor" (buy SPY at close on the 15th, sell at close on the
    16th; trend-filter variant: trade only if SPY is above its
    200-day average).
  - Replication status: RULE REPLICATION on the paper's own
    universe (S&P 500 index, ^GSPC daily closes via yfinance,
    cached at data/GSPC_daily.csv). The paper's sample is the index;
    the tradable proxy is SPY (from 1993-01-29).
  - What was implemented: hold the index on the trading day whose
    calendar date is the 16th of the month (buy close of the 15th,
    sell close of the 16th = the 16th day's close-to-close return).
    If the 16th is not a trading day (weekend/holiday), no trade
    that month. Uninvested capital earns 0. Modes: plain
    (payday_16) and 200-day-SMA trend-filtered (payday_16_trend,
    per the Quantpedia case study's recommendation).
  - Deviations: (D1) Yahoo ^GSPC closes vs the paper's S&P 500
    series (same underlying index; Yahoo's series is price-only,
    no dividends — same basis as the paper's day-class means).
    (D2) Validation window 1980-2010 is matched exactly for the
    headline mode; full window runs to 2026-10-26. (D3) No
    transaction costs (one round trip a month; SPY spread ~1bp).
    (D4) The trend-filter mode uses the index's own 200-day SMA
    (the case study uses SPY's 200-day average — identical signal
    on the index).
  - Validation (2026-10-27, Yahoo ^GSPC closes; ours vs published,
    paper window 1980-2010):
      payday_16 (headline):
        per-event mean return +0.206% (published +0.214%/month —
        matched to 0.008pp); win rate 62.8%; best +5.14%, worst -5.16%.
        Annualised mean 1.73% vs published 2.57%; vol 3.24% vs
        4.31%; Sharpe 0.534 vs 0.6; MaxDD -7.66% vs -12.06%
        (published MaxDD basis "not stated").
      payday_16_trend (200-day SMA filter):
        per-event mean +0.215% (published +0.214% — exact to
        0.001pp); win rate 63.8%; Sharpe 0.570; MaxDD -5.07%.
      The annualised gap is a paper-side annualisation quirk, not
      a replication failure: the paper annualises 0.214% x 12, but
      only 261 of 372 months in 1980-2010 had a tradable 16th
      (8.4 trades/year — ~30% of 16ths fall on weekends/holidays),
      so the tradable annualised mean is 0.206% x 8.4 = 1.73%.
    Verdict: PARTIAL. The per-event edge replicates almost exactly
    (+0.206%/+0.215% vs +0.214%) and Sharpe is close (0.53/0.57
    vs 0.6), but the tradable annualised return is ~0.8pp below
    the paper's x12 figure, the MaxDD is shallower, and — the
    paper's own warning realised — the effect has REVERSED since
    2020: 2020-2026 per-event mean -0.281%, win rate 43.9%
    (full-window ann. mean 0.86%, Sharpe 0.29, MaxDD -16.33%).
    Decade means: 1980s +0.116%, 1990s +0.227%, 2000s +0.334%,
    2010s +0.228%, 2020s -0.281% per event. Do not promote on the
    headline alone; the live edge is dead-or-negative post-2020.

ALGORITHM INTUITION:
  A payday-flow artefact: a sizable share of semi-monthly
  paychecks lands on the 15th, and the retirement-contribution
  slice is swept into broad-market funds the next day. The buying
  is mechanical, calendar-fixed, and concentrated in one session a
  month, so the trade is a 12-days-a-year long-only rental of the
  index. It is the mid-month echo of the turn-of-the-month effect,
  with the same driver (payday flows) and a fraction of the
  frequency.

WHEN IT WORKS:
  Months when semi-monthly payrolls still dominate (the paper
  notes the highest average hourly earnings are still distributed
  semi-monthly, which favours the effect). The 16th ranked higher
  every decade from the 1950s through the 2000s. Bull-market
  months, when the flow lands on a rising tape (the trend-filter
  mode exploits exactly this).

WHEN IT DOESN'T:
  As bi-weekly pay schedules spread, the mid-month payday anomaly
  becomes less prominent — the paper itself flags this, and the
  16th's rank fell in the 2010s. Bear-market months: the flow is
  small relative to the day's volatility, and a single bad 16th
  (e.g. a crisis headline) can erase a year's gains. The edge is
  ~0.2% a month; one round trip a month at retail spreads is fine,
  but any slippage or a missed day destroys it.

PAPER-UNIQUE ITEMS:
  - Universe: S&P 500 index (1 instrument). Complexity: Simple.
  - Signal: calendar day 16 of each month, nothing else.
  - Holding period: exactly one trading day per month (12 days/yr).
  - Trend-filter variant (Quantpedia case study): trade only when
    SPY/index is above its 200-day average.
  - The 16th is the 3rd-best day of the month; the 1st and 2nd are
    better, but those belong to the turn-of-the-month strategy
    (strategy_turnmonth.py) — this build is the mid-month leg only.
  - Source paper's warning: the anomaly fades as pay schedules
    move bi-weekly — treat the 2010s+ numbers as the live test.

DRAWDOWN ANATOMY (this build — observed; full window 1950-01-03 ->
2026-10-26):
  - Worst (payday_16, OBSERVED): MaxDD -16.33%, peak 2020-01-16 ->
    trough 2026-10-16, NOT YET RECOVERED. Two drivers: (1) the
    single worst 16th on record, 2020-03-16, -11.98% (COVID crash
    Monday — the flow edge is meaningless against a -12% tape);
    (2) the post-2020 reversal of the anomaly itself (mean
    -0.281%/event 2020-2026), which keeps grinding the equity
    lower. Lesson: a 12-days-a-year edge has no capacity to absorb
    one catastrophic day, and its own decay is the second-order
    drawdown.
  - Worst (payday_16_trend, OBSERVED): MaxDD -5.65%, peak
    1978-05-16 -> trough 1983-05-16, recovered 1986-04-16. A slow
    1970s-stagflation bleed (filtered-out months earn 0 while
    held months drift down); worst held 16th 1993-02-16, -2.40%.
    The filter caps single-day damage (worst -2.40% vs -11.98%
    unfiltered) but cannot manufacture edge when the anomaly is
    absent — 2020-2026 filtered mean is -0.005%/event.
  - Best single 16th (OBSERVED): 2008-12-16, +5.14% (post-FOMC
    QE1 rally day) — the edge's upside is also tape-driven.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (NO row added — sandbox
    only until promotion is approved).
  - Strategy-specific: run
    `python3 research/sandbox/sandbox_strategy_payday.py`
    (per-mode CAGR / ann. mean / vol / Sharpe / MaxDD / Calmar on
    the daily series, plus mean 16th-day return, win rate and
    per-event stats, for the paper window 1980-2010 and the full
    window to 2026-10-26).
  - Spec: docs/specs/payday.md.
  - Literature: docs/literature/web/payday-anomaly/source.md
    (+ article text capture).
  - Data: data/GSPC_daily.csv (yfinance ^GSPC, 1950-01-03 ->
    2026-10-26; 19,326 rows).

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

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(os.path.dirname(_HERE))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from algo import Algo  # noqa: E402

# Paper window: 1980-2010 (Quantpedia source-paper performance).
PAPER_START = "1980-01-01"
PAPER_END = "2010-12-31"

MODE_REGISTRY = {
    "payday_16": {"label": "Hold S&P 500 on the 16th calendar day (headline)", "trend_filter": False},
    "payday_16_trend": {"label": "Hold on the 16th, only if index > 200-day SMA", "trend_filter": True},
}

_CACHE = {}


def _load():
    if "px" in _CACHE:
        return _CACHE["px"]
    path = os.path.join(_ROOT, "data", "GSPC_daily.csv")
    if not os.path.exists(path) or os.path.getsize(path) == 0:
        raise RuntimeError(
            "[payday] data/GSPC_daily.csv is missing or empty.\n"
            "Manual step: rebuild it via yfinance ^GSPC download "
            "(1950-01-01 -> present), then re-run this strategy."
        )
    df = pd.read_csv(path, parse_dates=["Date"])
    df = df.set_index("Date").sort_index()
    _CACHE["px"] = df
    return df


def _held_mask(mode):
    """Boolean mask of days the strategy is actually invested."""
    cfg = MODE_REGISTRY[mode]
    px = _load()
    held = pd.Series(px.index.day == 16, index=px.index)
    if cfg["trend_filter"]:
        sma200 = px["GSPC"].rolling(200).mean().shift(1)
        above = px["GSPC"].shift(1) > sma200
        held = held & above.fillna(False)
    return held


def compute_mode_returns(mode):
    """Daily strategy returns for one mode (calendar-time series).

    Held day = the trading day whose calendar date is the 16th of
    the month. Return that day = the index's close-to-close return
    (buy close of the 15th, sell close of the 16th). 0 otherwise.
    Trend-filter mode: hold only if the prior close is above the
    200-day SMA of closes.
    """
    cfg = MODE_REGISTRY[mode]
    px = _load()
    rets = px["GSPC"].pct_change(fill_method=None)
    held = _held_mask(mode)
    daily = pd.Series(0.0, index=px.index)
    daily[held] = rets[held].fillna(0.0)
    daily.attrs["n_trades"] = int(held.sum())
    daily.attrs["n_months"] = int(held.groupby([held.index.year, held.index.month]).sum().gt(0).sum())
    return daily


def _stats(rets):
    r = pd.Series(rets).dropna()
    if len(r) == 0:
        return {
            "n": 0,
            "cagr": np.nan,
            "ann_mean": np.nan,
            "vol": np.nan,
            "sharpe": np.nan,
            "maxdd": np.nan,
            "calmar": np.nan,
        }
    eq = (1 + r).cumprod()
    yrs = len(r) / 252
    cagr = eq.iloc[-1] ** (1 / yrs) - 1 if yrs > 0 else np.nan
    ann_mean = r.mean() * 252
    vol = r.std(ddof=1) * np.sqrt(252)
    sharpe = ann_mean / vol if vol > 0 else np.nan
    maxdd = (eq / eq.cummax() - 1).min()
    calmar = cagr / abs(maxdd) if maxdd < 0 else np.nan
    return {
        "n": int(len(r)),
        "cagr": cagr,
        "ann_mean": ann_mean,
        "vol": vol,
        "sharpe": sharpe,
        "maxdd": maxdd,
        "calmar": calmar,
    }


def _event_stats(rets, mode=None):
    """Per-trade (per held 16th-day) stats: mean, win rate, best/worst.

    Only days actually held are counted (trend-filtered-out 16ths
    are excluded, not scored as zero-return trades)."""
    rets = pd.Series(rets)
    if mode is not None:
        held = _held_mask(mode).reindex(rets.index).fillna(False)
    else:
        held = rets.index.day == 16
    ev = rets[held].dropna()
    if len(ev) == 0:
        return {"n": 0, "mean": np.nan, "win": np.nan, "best": np.nan, "worst": np.nan}
    return {
        "n": int(len(ev)),
        "mean": float(ev.mean()),
        "win": float((ev > 0).mean()),
        "best": float(ev.max()),
        "worst": float(ev.min()),
    }


class PaydayAlgo(Algo):
    """Algo-subclass wrapper (sandbox-only; the runner never sees it)."""

    SELF_LOADING = True

    def __init__(self, mode="payday_16", **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown payday mode: {mode}")
        self.mode = mode

    @staticmethod
    def from_registry(mode, **kwargs):
        return PaydayAlgo(mode=mode, **kwargs)

    def run(self, S=None, n_jobs=1, log_progress=True):
        rets = compute_mode_returns(self.mode)
        out = type("PaydayResult", (), {})()
        out.mode = self.mode
        out.returns = rets
        out.equity = (1 + rets).cumprod()
        out.n_trades = rets.attrs.get("n_trades", 0)
        out.n_months = rets.attrs.get("n_months", 0)
        return out


def run_mode(mode):
    return PaydayAlgo.from_registry(mode).run()


def _fmt(st):
    return (
        f"CAGR {st['cagr'] * 100:6.2f}%  ann.mean {st['ann_mean'] * 100:6.2f}%  "
        f"vol {st['vol'] * 100:5.2f}%  Sharpe {st['sharpe']:5.3f}  "
        f"MaxDD {st['maxdd'] * 100:6.2f}%  Calmar {st['calmar']:5.2f}"
    )


def main():
    print("=" * 76)
    print("PAYDAY ANOMALY — Ma & Pratt (Quantpedia)")
    print("Hold S&P 500 on the 16th calendar day of each month only.")
    print("Published (1980-2010): 2.57% p.a. / vol 4.31% / MaxDD -12.06% /")
    print("  Sharpe 0.6; 16th-day mean return 0.214%/month.")
    print("=" * 76)
    for mode in MODE_REGISTRY:
        res = run_mode(mode)
        assert res.equity.notna().all() and (res.equity > 0).all(), "degenerate equity!"
        pap = res.returns.loc[PAPER_START:PAPER_END]
        st_pap = _stats(pap)
        st_full = _stats(res.returns)
        ev_pap = _event_stats(pap, mode)
        ev_full = _event_stats(res.returns, mode)
        print(f"\n--- {mode} — {MODE_REGISTRY[mode]['label']} ---")
        print(f"  trades {res.n_trades}  months with a 16th trade {res.n_months}")
        print(f"  PAPER window ({PAPER_START} to {PAPER_END}): N={st_pap['n']:5d}d  " + _fmt(st_pap))
        print(
            f"    per-event: n={ev_pap['n']}  mean {ev_pap['mean'] * 100:+.3f}%  "
            f"win {ev_pap['win'] * 100:5.1f}%  best {ev_pap['best'] * 100:+.2f}%  "
            f"worst {ev_pap['worst'] * 100:+.2f}%"
        )
        print(f"  FULL window (to {res.returns.index[-1].date()}):    N={st_full['n']:5d}d  " + _fmt(st_full))
        print(
            f"    per-event: n={ev_full['n']}  mean {ev_full['mean'] * 100:+.3f}%  "
            f"win {ev_full['win'] * 100:5.1f}%  best {ev_full['best'] * 100:+.2f}%  "
            f"worst {ev_full['worst'] * 100:+.2f}%"
        )
        # Decade split (paper's own caveat: effect fades in the 2010s).
        for y0, y1 in [(1980, 1989), (1990, 1999), (2000, 2009), (2010, 2019), (2020, 2026)]:
            sub = res.returns.loc[f"{y0}-01-01" : f"{y1}-12-31"]
            ev = _event_stats(sub, mode)
            if ev["n"]:
                print(
                    f"    {y0}-{y1}: n={ev['n']:3d}  mean {ev['mean'] * 100:+.3f}%  "
                    f"win {ev['win'] * 100:5.1f}%  ann.mean {ev['mean'] * 12 * 100:+.2f}%"
                )
    print("\nDone.")


if __name__ == "__main__":
    main()
