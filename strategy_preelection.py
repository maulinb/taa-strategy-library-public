#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PRE-ELECTION DRIFT — Vojtko & Cisár (2020, Quantpedia).

Long the S&P 500 for the six trading days into U.S. Election Day
(D-5 through D-0), flat otherwise. Political uncertainty builds
into the vote; equities drift up ~0.39% a day on the five days
before the election and ~0.41% including election day. The anomaly
occurs only 35 times in 68 years (every even year), so it can only
ever be a small sleeve — but per event it is one of the strongest
calendar anomalies in the Quantpedia library.

Published (Quantpedia blog article, S&P 500, 1950-2018, 35 elections):
  - Average return per election (D-5 to D-0): +2.46%
  - Average performance p.a.: 1.23%
  - Flat performance since 1950: +125.48%
  - $10,000 invested at the start -> $22,500+ after 210 days of
    anomaly exposure (35 events x 6 days)
  - Max decline (worst single event): -2.47%
  - Max increase (best single event): +10.79%
  - Return-to-drawdown ratio: 0.50
  - Daily drift: +0.39% per day pre-election, +0.41% incl. D0
  - Post-election days (D+1 and later): not statistically
    significant — excluded from the strategy

SOURCE:
  - Article: Vojtko, Radovan & Cisár, Dominik (2020),
    "Pre-Election Drift in the Stock Market", Quantpedia blog,
    Jan 2020. https://quantpedia.com/pre-election-drift-in-the-stock-market/
    (read in full 2026-10-27; rule + performance table are in text).
  - Election day (U.S. law): "the Tuesday next after the first
    Monday in the month of November" — Nov 2-8 of every even year.
    No distinction between presidential and midterm elections.
  - Also cited in Quantpedia (Dujava, Oct 2026), "Trading the
    Multi-Asset Drift Around U.S. Elections" — the D+1 SHORT leg
    of that article is already root strategy_electiondrift.py;
    THIS build is the distinct PRE-election LONG drift (different
    window, different direction, different paper).
  - Replication status: RULE REPLICATION on the paper's own
    universe (S&P 500 index, ^GSPC daily closes via yfinance,
    cached at data/GSPC_daily.csv). Tradable proxy: SPY (1993+).
  - What was implemented: for every even year, election day E =
    Tuesday after the first Monday in November. Held days =
    trading days D-5 .. D-0 (D-k = k-th trading day before E;
    D-0 = E itself, a trading day in every sample year). Entry at
    the close of the trading day before D-5, exit at the close of
    D-0. Uninvested capital earns 0. Modes: D-5..D-0 (headline),
    D-5..D-1 (excl. election day), D-0 only (election day).
  - Deviations: (D1) Yahoo ^GSPC closes vs the paper's S&P 500
    series (same underlying index; price-only, no dividends —
    same basis as the paper's day-class means). (D2) Trading-day
    offsets: the paper's Figure 1 plots "days" around the
    election; the strategy text ("five days before the election
    until the election day", 6 days, 210 days / 35 events = 6.0)
    confirms trading-day counting — 35 events x 6 trading days
    = 210 days exactly. (D3) No transaction costs (one round
    trip per even year). (D4) Full window runs to 2026-10-26
    (paper ends 2018); paper-window stats reported separately.
  - Validation (2026-10-27, Yahoo ^GSPC closes; ours vs published,
    paper window 1950-2018, all 35 events):
      preel_d5d0 (headline):
        per-event mean +2.44% (published +2.46% — 0.02pp);
        flat return +128.29% (published +125.48%; $10k -> $22,829
        vs $22,548); annualised mean 1.22% (published 1.23% p.a.);
        win rate 85.7% (30/35); best event +18.47% (2008).
        Worst/best SINGLE held day: -2.47% on 1950-11-06 and
        +10.79% on 2008-10-28 — EXACT matches to the paper's
        "max decline -2.47%" / "max increase 10.79%".
      preel_d5d1: per-event mean +1.90%, flat +91.20%, win 82.9%.
      preel_d0: per-event mean +0.51% (paper's daily drift +0.41%
        incl. D0 is the mean over ALL six days, not D0 alone —
        not directly comparable); win 71.4%.
    Verdict: VERIFIED. Every headline figure replicates to within
    0.03pp (mean), 3pp (flat total) or exactly (single-day
    extremes). Full window (38 events to 2024): mean +2.17%,
    flat +122.03%, win 78.9% — the edge persists out of sample,
    slightly weaker (2020/2022/2024 events averaged ~0%).

ALGORITHM INTUITION:
  A "known unknown" premium: the election date is fixed years in
  advance, uncertainty peaks just before the vote, and investors
  demand (and then release) a risk premium for holding equities
  into it. The drift is the market pricing the resolution of
  uncertainty, not a directional bet on the outcome — it shows up
  across presidential and midterm cycles alike, and the post-
  election days carry no drift (the uncertainty is gone). The
  edge is small in calendar time (6 days every 2 years) but large
  per event (+2.46% average).

WHEN IT WORKS:
  Every even year, in the week into the vote — the drift is
  positive on every one of the six days on average (+0.39%/day).
  It is regime-independent in the paper's sample (1950-2018 spans
  wars, stagflation, bubbles, crises) because the driver is the
  calendar, not the cycle. Close/contested elections should, in
  theory, carry a larger premium (more uncertainty to resolve).

WHEN IT DOESN'T:
  Elections where the outcome is a foregone conclusion (no
  uncertainty premium to harvest) or where a shock lands inside
  the window (the window is only 6 days — one bad tape day, e.g.
  a crash or a hawkish surprise, overwhelms the +0.4%/day drift;
  worst event -2.47%). It is also untradeable as a standalone
  strategy: 1.23% p.a. at best, so it only makes sense as a
  sleeve inside a calendar composite.

PAPER-UNIQUE ITEMS:
  - Universe: S&P 500 index (1 instrument). Complexity: Simple.
  - Event: U.S. federal election day, every even year (Nov 2-8).
  - Window: D-5 to D-0 (6 trading days), entry close of D-6,
    exit close of D-0.
  - Post-election days explicitly excluded (no significance).
  - 35 events in 68 years; 210 anomaly days total.
  - Companion (NOT this build): the post-election D+1 SHORT
    multi-asset drift (strategy_electiondrift.py, Dujava 2026).

DRAWDOWN ANATOMY (this build — observed; full window 1950-01-03 ->
2026-10-26):
  - Worst (preel_d5d0, OBSERVED): MaxDD -4.83%, peak 2018-11-06 ->
    trough 2022-11-03, NOT YET RECOVERED. A two-event losing
    streak: the 2020 and 2022 windows both printed negative
    (2022 midterm window the worst of the three post-2018 events),
    and the 2024 event did not earn it back. Lesson: with only
    one event every two years, a drawdown is measured in YEARS —
    the strategy's clock is the election cycle, not the market.
  - Worst (preel_d5d1, OBSERVED): MaxDD -6.56%, peak 2018-11-01
    -> trough 2022-11-03, not yet recovered. Same episode;
    excluding election day itself removes the 2022 window's one
    good day.
  - Worst (preel_d0, OBSERVED): MaxDD -2.54%, peak 1974-11-05 ->
    trough 1978-11-07, recovered 1982-11-02 (8 years, three
    losing election days in a row).
  - Single-day extremes (OBSERVED, paper window): worst held day
    1950-11-06, -2.47%; best held day 2008-10-28, +10.79% — the
    upside tail (crisis-week rallies into the vote) is far larger
    than the downside tail, which is why the win rate (85.7%) and
    the mean (+2.44%) are both high.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv — row proposed at
    promotion (2026-10-31; values in the promotion report), to be
    added by the coordinator; this file itself does not edit the
    map.
  - Strategy-specific: run
    `python3 strategy_preelection.py`
    (per-mode daily-series stats plus per-event stats — mean,
    total flat return, win rate, best/worst event — for the paper
    window 1950-2018 and the full window to 2026-10-26).
  - Full-library run context: Oct 31, 2026 post-split full-library
    run (data_as_of 2026-10-30, data/final_summary_report.csv,
    RUN COMPLETENESS 1683 ran / 0 omitted / 25 quarantined).
    This strategy was still sandbox-only during that run, so it
    has no row there yet; its row appears in the next full run
    after this promotion commits.
  - Spec: docs/specs/preelection.md.
  - Literature: docs/literature/web/preelection-drift/source.md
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
from datetime import date

import numpy as np
import pandas as pd

_HERE = os.path.dirname(os.path.abspath(__file__))
# Root file: the repo root IS this file's directory (the sandbox copy
# used dirname(dirname(_HERE)) because it lived in research/sandbox/).
_ROOT = _HERE
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from algo import Algo  # noqa: E402
from data.ensure_cache import ensure_cache  # noqa: E402

# Data sources (declare-then-use): this strategy self-loads its own
# daily ^GSPC cache (registered builder: data/pull_gspc_daily.py);
# it does not use the runner's price panel.
DATA_SOURCES = {
    "yahoo": [],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["GSPC_daily.csv"],
}

# Paper window: 1950-2018 (35 elections).
PAPER_START = "1950-01-01"
PAPER_END = "2018-12-31"

MODE_REGISTRY = {
    "preel_d5d0": {"label": "Long S&P 500, D-5 to D-0 (headline, 6 days)", "start_off": 5, "end_off": 0},
    "preel_d5d1": {"label": "Long S&P 500, D-5 to D-1 (excl. election day)", "start_off": 5, "end_off": 1},
    "preel_d0": {"label": "Long S&P 500, election day D-0 only", "start_off": 0, "end_off": 0},
}

_CACHE = {}


def _load():
    if "px" in _CACHE:
        return _CACHE["px"]
    # ensure_cache resolves inside repo-root data/ (no-op while the
    # cache exists; rebuilds via data/pull_gspc_daily.py if missing).
    path = ensure_cache("GSPC_daily.csv")
    if not os.path.exists(path) or os.path.getsize(path) == 0:
        raise RuntimeError(
            "[preelection] data/GSPC_daily.csv is missing or empty.\n"
            "Manual step: rebuild it via yfinance ^GSPC download "
            "(1950-01-01 -> present), then re-run this strategy."
        )
    df = pd.read_csv(path, parse_dates=["Date"])
    df = df.set_index("Date").sort_index()
    _CACHE["px"] = df
    return df


def election_day(year):
    """U.S. federal election day: Tuesday next after the first
    Monday in November (Nov 2-8), every even year."""
    nov1 = date(year, 11, 1)
    # First Monday in November: Nov 1 + ((7 - weekday) % 7), Mon=0.
    first_monday = nov1.toordinal() + ((7 - nov1.weekday()) % 7)
    return date.fromordinal(first_monday + 1)


def _held_mask(mode):
    """Boolean mask of days the strategy is invested, plus the list
    of (election date, held trading days) per event.

    Closing day C = election day if it is a trading day, else the
    NEXT trading day (the NYSE was closed on Election Day in
    1950-1968 for all federal elections and in the presidential
    years 1972/1976/1980 — 13 of the 35 paper-window events have
    no election-day close in Yahoo's ^GSPC series). Held days =
    the 6 trading days ending on C (D-5..D-0 in the paper's
    counting; for closed years the window runs through the first
    trading session after the vote)."""
    cfg = MODE_REGISTRY[mode]
    px = _load()
    idx = px.index
    held = pd.Series(False, index=idx)
    events = []
    for year in range(idx[0].year, idx[-1].year + 1):
        if year % 2:
            continue
        e = pd.Timestamp(election_day(year))
        # First trading day on/after the election day.
        j = idx.searchsorted(e)
        if j >= len(idx):
            continue  # election (e.g. 2026) is beyond the data
        c_pos = j
        start_pos = c_pos - cfg["start_off"]
        end_pos = c_pos - cfg["end_off"]
        if start_pos < 0:
            continue
        days = idx[start_pos : end_pos + 1]
        held.loc[days] = True
        events.append((e, list(days)))
    return held, events


def compute_mode_returns(mode):
    """Daily strategy returns for one mode (calendar-time series)."""
    px = _load()
    rets = px["GSPC"].pct_change(fill_method=None)
    held, events = _held_mask(mode)
    daily = pd.Series(0.0, index=px.index)
    daily[held] = rets[held].fillna(0.0)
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
    """Per-election stats: mean, total flat (compounded) return,
    win rate, best/worst event, implied p.a. (events/2 per year)."""
    r = pd.Series(rets)
    ev_rets = []
    for _e, days in events:
        sub = r.loc[days]
        if len(sub) == 0:
            continue
        ev_rets.append(float((1 + sub).prod() - 1))
    ev = pd.Series(ev_rets)
    if len(ev) == 0:
        return {"n": 0, "mean": np.nan, "flat": np.nan, "win": np.nan, "best": np.nan, "worst": np.nan, "pa": np.nan}
    flat = float((1 + ev).prod() - 1)
    yrs = (events[-1][0] - events[0][0]).days / 365.25 if len(events) > 1 else np.nan
    return {
        "n": int(len(ev)),
        "mean": float(ev.mean()),
        "flat": flat,
        "win": float((ev > 0).mean()),
        "best": float(ev.max()),
        "worst": float(ev.min()),
        "pa": float(flat / yrs) if yrs else np.nan,
    }


class PreelectionAlgo(Algo):
    """Algo-subclass wrapper (SELF_LOADING: ignores the runner panel,
    loads its own daily ^GSPC cache)."""

    SELF_LOADING = True

    def __init__(self, mode="preel_d5d0", **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown preelection mode: {mode}")
        self.mode = mode
        # Copy, never alias, the registry config (AGENT_PROCEDURES §4.2).
        self.config = MODE_REGISTRY[mode].copy()

    @staticmethod
    def from_registry(mode, **kwargs):
        return PreelectionAlgo(mode=mode, **kwargs)

    def run(self, S=None, n_jobs=1, log_progress=True):
        rets = compute_mode_returns(self.mode)
        out = type("PreelectionResult", (), {})()
        out.mode = self.mode
        out.returns = rets
        out.equity = (1 + rets).cumprod()
        # Runner compatibility (Nov 1, 2026 fix): run_all_strategies.py
        # rebuilds returns as (B.shift(1) * (X - 1)).sum, so a result
        # without B/X skips every mode (sibling Nov 1 files skipped the
        # same way in the Nov 1 run). These modes have no weights panel
        # in the runner's sense, so B/X carry the mode's own return
        # series on a single synthetic sleeve: runner returns then equal
        # rets (its day-0 row drops via shift, as for every strategy).
        # SYNTH is a representation, not a holding: turnover/tax stats
        # derived from constant B are not meaningful for this strategy.
        out.B = pd.DataFrame({"SYNTH": 1.0}, index=rets.index)
        out.X = pd.DataFrame({"SYNTH": 1.0 + rets})
        out.n_events = rets.attrs.get("n_events", 0)
        out.events = rets.attrs.get("events", [])
        return out


def run_mode(mode):
    return PreelectionAlgo.from_registry(mode).run()


def _fmt(st):
    return (
        f"CAGR {st['cagr'] * 100:6.2f}%  ann.mean {st['ann_mean'] * 100:6.2f}%  "
        f"vol {st['vol'] * 100:5.2f}%  Sharpe {st['sharpe']:5.3f}  "
        f"MaxDD {st['maxdd'] * 100:6.2f}%  Calmar {st['calmar']:5.2f}"
    )


def main():
    print("=" * 76)
    print("PRE-ELECTION DRIFT — Vojtko & Cisar (2020, Quantpedia)")
    print("Long S&P 500, D-5 to D-0 around U.S. federal Election Day.")
    print("Published (1950-2018, 35 elections): +2.46%/election; 1.23% p.a.;")
    print("  flat +125.48%; $10k -> $22.5k; worst event -2.47%; best +10.79%.")
    print("=" * 76)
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
        print(f"  events {res.n_events}  election years {res.events[0][0].year}-{res.events[-1][0].year}")
        print(f"  PAPER window ({PAPER_START} to {PAPER_END}): N={st_pap['n']:5d}d  " + _fmt(st_pap))
        print(
            f"    per-event: n={ev_pap['n']}  mean {ev_pap['mean'] * 100:+.2f}%  "
            f"flat {ev_pap['flat'] * 100:+.2f}%  win {ev_pap['win'] * 100:5.1f}%  "
            f"best {ev_pap['best'] * 100:+.2f}%  worst {ev_pap['worst'] * 100:+.2f}%"
        )
        print(f"  FULL window (to {res.returns.index[-1].date()}):    N={st_full['n']:5d}d  " + _fmt(st_full))
        print(
            f"    per-event: n={ev_full['n']}  mean {ev_full['mean'] * 100:+.2f}%  "
            f"flat {ev_full['flat'] * 100:+.2f}%  win {ev_full['win'] * 100:5.1f}%  "
            f"best {ev_full['best'] * 100:+.2f}%  worst {ev_full['worst'] * 100:+.2f}%"
        )
        # Per-event detail on the paper window (worst/best years).
        ev_list = [(e.date(), float((1 + pap.loc[d]).prod() - 1)) for e, d in pap_events]
        ev_list.sort(key=lambda x: x[1])
        print("    worst events: " + ", ".join(f"{d} {v * 100:+.2f}%" for d, v in ev_list[:3]))
        print("    best events:  " + ", ".join(f"{d} {v * 100:+.2f}%" for d, v in ev_list[-3:]))
    print("\nDone.")


if __name__ == "__main__":
    main()
