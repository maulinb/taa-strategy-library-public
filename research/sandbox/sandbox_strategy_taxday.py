#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TAX DAY TRADE — Moffitt (2017), via Quantpedia.

Buy the S&P 500 at the close on the U.S. federal income-tax filing
deadline (Tax Day) and sell at the close of the next trading day —
one trade a year. Taxpayers procrastinate on IRA contributions to
the last day; brokers, flooded with orders, place many of them the
next day, bidding the market up ~0.5% on average. The edge exists
only since 1980: the 1974 ERISA and 1981 Kemp-Roth acts made IRAs
broadly available, creating the last-minute contribution rush.

Published (Moffitt 2017; secondary summaries — the Quantpedia
strategy page is login-gated, so the numbers below are from the
paper's summaries, labelled as such):
  - Average gain per trade ~0.5% since 1980 (Moffitt).
  - Wyatt Investment Research (2017): average daily gain 0.66%
    over 20 years, 0.30% over 10 years, 0.23% over the past 5
    years; probability of an up day 70%, 70%, 80% respectively.
  - April 14-16 window also tends to be bullish (buy close the day
    before tax day, sell close the day after).

SOURCE:
  - Source paper: Moffitt, Steven, "The Tax Day Trade: An
    Efficient Market Anomaly" (February 2, 2017). SSRN.
    Abstract (EconBiz): "We present the 'Tax Day Trade,' a one
    day trade that gains an average of 1/2%."
  - Quantpedia strategy page "Tax Day Trade" exists but is
    login-gated (Premium); the rule and numbers above are from
    Moffitt's paper as summarised by QuantInsti (Marwood),
    Wyatt Investment Research (2017) and MarketCheese (1980-2021
    study). The Quantpedia composite article ("Combining Calendar
    Strategies", Mesicek, Feb 2026) confirms the component:
    "The Tax Day Trade is among the most selective strategies,
    activating only once per year. Its annual contribution is
    therefore small and frequently close to zero."
  - Replication status: RULE REPLICATION on the paper's universe
    (S&P 500 index, ^GSPC daily closes via yfinance, cached at
    data/GSPC_daily.csv). Tradable proxy: SPY (from 1993-01-29).
  - What was implemented: one trade a year. Tax Day (federal
    filing deadline) computed by rule (see TAX_DAY below):
    Apr 15, shifted for weekends and the D.C. Emancipation Day
    holiday, with the documented exceptions 2005 (IRS forgot the
    Emancipation shift — deadline stayed Apr 15), 2020 (Jul 15,
    COVID) and 2021 (May 17, COVID). Held day = the first trading
    day strictly after Tax Day; return = that day's close-to-
    close return (buy at Tax Day's close, sell at the next
    trading close). If Tax Day is not a trading day (Good Friday
    closure), the entry is the next trading close — same rule.
  - Deviations: (D1) Yahoo ^GSPC closes vs the paper's S&P 500
    futures/index (same underlying; price-only). (D2) Tax-day
    dates computed from the Wikipedia/legal rule rather than a
    published IRS table; the three exceptions are documented
    above. (D3) No transaction costs (one round trip a year).
    (D4) Full window runs to 2026-10-26 (paper 1980-2017);
    paper-window stats reported separately.
  - Validation (2026-10-27, Yahoo ^GSPC closes; ours vs published,
    paper window 1980-2017):
      taxday (headline, GSPC):
        per-trade mean +0.44% (published ~+0.5% — within 0.06pp);
        win rate 65.8% (Wyatt: 70%); best +2.87%, worst -1.61%;
        annualised mean 0.44%, Sharpe 0.41, MaxDD -1.61%.
        Wyatt splits (ours vs Wyatt): 20y to 2017 +0.52% vs
        +0.66%; 10y +0.45% vs +0.30%; 5y +0.36% vs +0.23% —
        ours is lower on the 20y and higher on the 10y/5y, i.e.
        the splits bracket Wyatt's numbers (n = 21/11/6 trades,
        so the splits are noise-dominated either way).
      taxday_spy (SPY, 1993-2017, n=25): per-trade mean +0.40%,
        win 60.0% — consistent with the index version.
    Verdict: PARTIAL. The headline mean replicates (+0.44% vs
    ~+0.5%) and the win rate is close (66% vs 70%), but the
    published figures are SECONDARY summaries (the Quantpedia
    strategy page is login-gated; Moffitt's paper itself was not
    directly read), the splits are noisy, and — like Payday — the
    edge is dead post-2017: 2018-2026 mean -0.18%/trade, win
    44.4% (full-window mean +0.32%). One trade a year at ~0.4%
    is not a strategy; it is a curiosity for a calendar composite.

ALGORITHM INTUITION:
  A behavioural deadline effect: the tax code's hard deadline
  concentrates IRA-contribution flows on a single day, and the
  plumbing (brokers batching and placing orders the next morning)
  delays the buying by one session. The trade rents the market
  for exactly the session that absorbs the delayed flow. It is
  the purest calendar trade in the library — one day a year, no
  signal, no universe, no parameters.

WHEN IT WORKS:
  Years when the IRA-contribution rush is large relative to the
  day's flow — historically the 1990s-2000s (the edge was
  strongest in the 20 years to 2017: +0.66%/trade). Bull-market
  Aprils, when the flow lands on a rising tape.

WHEN IT DOESN'T:
  The edge has decayed hard: +0.23%/trade over the 5 years to
  2017, and the composite article notes the annual contribution
  is "frequently close to zero". One bad tape day (a -2% session)
  erases four years of edge. COVID years (2020/2021) broke the
  calendar itself (deadlines moved to Jul 15 / May 17), so those
  trades are not the same anomaly.

PAPER-UNIQUE ITEMS:
  - Universe: S&P 500 index (1 instrument). Complexity: Simple.
  - Signal: the federal tax filing deadline (calendar only).
  - Holding period: exactly one trading day per year.
  - Sample: 1980-2017 (paper); the edge does not exist before
    1980 (no broad IRA availability).
  - The trade is the day AFTER tax day, not tax day itself.

DRAWDOWN ANATOMY (this build — observed; full window 1980-01-01 ->
2026-10-26):
  - Worst (taxday, OBSERVED): MaxDD -2.45%, peak 2022-04-19 ->
    trough 2025-04-16, NOT YET RECOVERED. Three consecutive
    losing Tax Days (2023, 2024, 2025) grind the equity down;
    worst single trade 2025-04-16, -2.24% (tariff-volatility
    tape). Lesson: at one trade a year, a drawdown is a
    three-year losing streak, and there is no frequency with
    which to earn it back.
  - Best trades (OBSERVED): 2000-04-18, +2.87% (post-dotcom
    relief rally); 2002-04-16, +2.34%.
  - The paper-window MaxDD is -1.61% (worst trade 2010-04-16,
    -1.61%) — the strategy's risk is one bad April session, not
    a market crash.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (NO row added — sandbox
    only until promotion is approved).
  - Strategy-specific: run
    `python3 research/sandbox/sandbox_strategy_taxday.py`
    (per-mode daily-series stats plus per-trade stats — mean,
    win rate, best/worst trade — for the paper window 1980-2017
    and the full window to 2026-10-26, with 20y/10y/5y splits
    to 2017 matching Wyatt's summary).
  - Spec: docs/specs/taxday.md.
  - Literature: docs/literature/web/taxday-trade/source.md
    (+ article text capture).
  - Data: data/GSPC_daily.csv (yfinance ^GSPC, 1950-01-03 ->
    2026-10-26); data/taa_prices.csv (SPY).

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
from datetime import date, timedelta

import numpy as np
import pandas as pd

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(os.path.dirname(_HERE))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from algo import Algo  # noqa: E402

# Paper window: 1980-2017 (Moffitt 2017).
PAPER_START = "1980-01-01"
PAPER_END = "2017-12-31"

# Documented exceptions to the rule below (federal deadline):
#  2005: the IRS "forgot" the Emancipation Day shift — deadline
#        stayed Apr 15 although the rule would give Apr 18.
#  2020: Jul 15 (COVID-19 pandemic extension).
#  2021: May 17 (COVID-19 relief-package extension).
TAX_DAY_EXCEPTIONS = {2005: date(2005, 4, 15), 2020: date(2020, 7, 15), 2021: date(2021, 5, 17)}


def tax_day(year):
    """Federal individual income-tax filing deadline (Tax Day).

    Rule (Wikipedia, "Tax Day"; legalclarity.org): Apr 15, moved
    to the next business day when it falls on a weekend or a D.C.
    legal holiday (Emancipation Day, Apr 16, observed since 2005).
    In practice: Apr 15 Mon-Thu -> Apr 15; Apr 15 Sunday -> Tue
    Apr 17; Apr 15 Friday -> Mon Apr 18; Apr 15 Saturday -> Tue
    Apr 18. Before 2005 there was no Emancipation Day shift, so
    weekend Apr 15s simply move to the next Monday (Sat -> Mon
    Apr 17, Sun -> Mon Apr 16)."""
    if year in TAX_DAY_EXCEPTIONS:
        return TAX_DAY_EXCEPTIONS[year]
    d = date(year, 4, 15)
    wd = d.weekday()  # Mon=0 .. Sun=6
    if year < 2005:
        if wd == 5:  # Saturday
            return d + timedelta(days=2)  # Monday Apr 17
        if wd == 6:  # Sunday
            return d + timedelta(days=1)  # Monday Apr 16
        return d
    if wd <= 3:  # Mon-Thu
        return d
    if wd == 6:  # Sunday -> Tue Apr 17 (Mon is Emancipation Day)
        return d + timedelta(days=2)
    if wd == 4:  # Friday -> Mon Apr 18 (Fri is Emancipation Day)
        return d + timedelta(days=3)
    return d + timedelta(days=3)  # Saturday -> Tue Apr 18


MODE_REGISTRY = {
    "taxday": {"label": "Long S&P 500 the day after Tax Day (headline)", "series": "GSPC"},
    "taxday_spy": {"label": "Long SPY the day after Tax Day (tradable)", "series": "SPY"},
}

_CACHE = {}


def _load_gspc():
    if "gspc" in _CACHE:
        return _CACHE["gspc"]
    path = os.path.join(_ROOT, "data", "GSPC_daily.csv")
    if not os.path.exists(path) or os.path.getsize(path) == 0:
        raise RuntimeError(
            "[taxday] data/GSPC_daily.csv is missing or empty.\n"
            "Manual step: rebuild it via yfinance ^GSPC download "
            "(1950-01-01 -> present), then re-run this strategy."
        )
    df = pd.read_csv(path, parse_dates=["Date"])
    df = df.set_index("Date").sort_index()
    _CACHE["gspc"] = df
    return df


def _load_spy():
    if "spy" in _CACHE:
        return _CACHE["spy"]
    path = os.path.join(_ROOT, "data", "taa_prices.csv")
    if not os.path.exists(path) or os.path.getsize(path) == 0:
        raise RuntimeError(
            "[taxday] data/taa_prices.csv is missing or empty.\n"
            "Manual step: rebuild it via python3 data/pull_taa_prices.py, "
            "then re-run this strategy."
        )
    df = pd.read_csv(path, usecols=["Date", "SPY"], parse_dates=["Date"])
    df = df.set_index("Date").sort_index()
    _CACHE["spy"] = df
    return df


def _held_mask(mode):
    """Boolean mask of held days + list of (tax day, held day)."""
    cfg = MODE_REGISTRY[mode]
    px = _load_gspc() if cfg["series"] == "GSPC" else _load_spy()
    col = cfg["series"]
    idx = px[col].dropna().index
    held = pd.Series(False, index=px.index)
    events = []
    for year in range(1980, idx[-1].year + 1):
        td = pd.Timestamp(tax_day(year))
        if td < idx[0]:
            continue  # tax day precedes this series (e.g. pre-1993 SPY)
        j = idx.searchsorted(td, side="right")  # first trading day AFTER tax day
        if j >= len(idx):
            continue
        day = idx[j]
        held.loc[day] = True
        events.append((td, day))
    return held, events


def compute_mode_returns(mode):
    """Daily strategy returns for one mode (calendar-time series)."""
    cfg = MODE_REGISTRY[mode]
    px = _load_gspc() if cfg["series"] == "GSPC" else _load_spy()
    col = cfg["series"]
    rets = px[col].pct_change(fill_method=None)
    held, events = _held_mask(mode)
    daily = pd.Series(0.0, index=px.index)
    daily[held] = rets[held].fillna(0.0)
    if cfg["series"] == "SPY":
        # SPY starts 1993-01-29; do not dilute the series with
        # pre-inception zero years.
        daily = daily.loc["1993-01-29":]
    daily.attrs["n_events"] = len(events)
    daily.attrs["events"] = events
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


def _event_stats(rets, events):
    """Per-trade stats: mean, win rate, best/worst trade.

    Trades before the series starts (e.g. pre-1993 SPY) are NaN
    and are dropped, not scored as losses."""
    r = pd.Series(rets)
    ev = pd.Series([float(r.loc[d]) for _, d in events if d in r.index])
    ev = ev.dropna()
    if len(ev) == 0:
        return {"n": 0, "mean": np.nan, "win": np.nan, "best": np.nan, "worst": np.nan}
    return {
        "n": int(len(ev)),
        "mean": float(ev.mean()),
        "win": float((ev > 0).mean()),
        "best": float(ev.max()),
        "worst": float(ev.min()),
    }


class TaxdayAlgo(Algo):
    """Algo-subclass wrapper (sandbox-only; the runner never sees it)."""

    SELF_LOADING = True

    def __init__(self, mode="taxday", **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown taxday mode: {mode}")
        self.mode = mode

    @staticmethod
    def from_registry(mode, **kwargs):
        return TaxdayAlgo(mode=mode, **kwargs)

    def run(self, S=None, n_jobs=1, log_progress=True):
        rets = compute_mode_returns(self.mode)
        out = type("TaxdayResult", (), {})()
        out.mode = self.mode
        out.returns = rets
        out.equity = (1 + rets).cumprod()
        out.n_events = rets.attrs.get("n_events", 0)
        out.events = rets.attrs.get("events", [])
        return out


def run_mode(mode):
    return TaxdayAlgo.from_registry(mode).run()


def _fmt(st):
    return (
        f"CAGR {st['cagr'] * 100:6.2f}%  ann.mean {st['ann_mean'] * 100:6.2f}%  "
        f"vol {st['vol'] * 100:5.2f}%  Sharpe {st['sharpe']:5.3f}  "
        f"MaxDD {st['maxdd'] * 100:6.2f}%  Calmar {st['calmar']:5.2f}"
    )


def main():
    print("=" * 76)
    print("TAX DAY TRADE — Moffitt (2017)")
    print("Long S&P 500 the trading day after the federal Tax Day, once a year.")
    print("Published: ~+0.5%/trade since 1980; Wyatt (2017): +0.66% (20y),")
    print("  +0.30% (10y), +0.23% (5y); win prob 70% / 70% / 80%.")
    print("=" * 76)
    # Sanity-print the computed Tax Day calendar for spot-checking.
    print(
        "Tax Day calendar (sample): "
        + ", ".join(
            f"{y}:{tax_day(y).strftime('%b %d')}"
            for y in [1980, 1995, 2005, 2007, 2011, 2016, 2017, 2018, 2020, 2021, 2022, 2023, 2026]
        )
    )
    for mode in MODE_REGISTRY:
        res = run_mode(mode)
        assert res.equity.notna().all() and (res.equity > 0).all(), "degenerate equity!"
        pap = res.returns.loc[PAPER_START:PAPER_END]
        pap_events = [ev for ev in res.events if ev[0] <= pd.Timestamp(PAPER_END)]
        st_pap = _stats(pap)
        st_full = _stats(res.returns)
        ev_pap = _event_stats(pap, pap_events)
        ev_full = _event_stats(res.returns, res.events)
        print(f"\n--- {mode} — {MODE_REGISTRY[mode]['label']} ---")
        print(f"  trades {res.n_events}")
        print(f"  PAPER window ({PAPER_START} to {PAPER_END}): N={st_pap['n']:5d}d  " + _fmt(st_pap))
        print(
            f"    per-trade: n={ev_pap['n']}  mean {ev_pap['mean'] * 100:+.2f}%  "
            f"win {ev_pap['win'] * 100:5.1f}%  best {ev_pap['best'] * 100:+.2f}%  "
            f"worst {ev_pap['worst'] * 100:+.2f}%"
        )
        print(f"  FULL window (to {res.returns.index[-1].date()}):    N={st_full['n']:5d}d  " + _fmt(st_full))
        print(
            f"    per-trade: n={ev_full['n']}  mean {ev_full['mean'] * 100:+.2f}%  "
            f"win {ev_full['win'] * 100:5.1f}%  best {ev_full['best'] * 100:+.2f}%  "
            f"worst {ev_full['worst'] * 100:+.2f}%"
        )
        # Wyatt splits to 2017: last 20y / 10y / 5y.
        for y0, y1, lbl in [
            (1997, 2017, "20y to 2017"),
            (2007, 2017, "10y to 2017"),
            (2012, 2017, "5y to 2017"),
            (2018, 2026, "post-2017"),
        ]:
            sub_ev = [ev for ev in res.events if y0 <= ev[0].year <= y1]
            ev = _event_stats(res.returns, sub_ev)
            if ev["n"]:
                print(f"    {lbl}: n={ev['n']:2d}  mean {ev['mean'] * 100:+.2f}%  win {ev['win'] * 100:5.1f}%")
    print("\nDone.")


if __name__ == "__main__":
    main()
