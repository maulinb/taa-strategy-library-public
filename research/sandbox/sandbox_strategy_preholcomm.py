#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PRE-HOLIDAY EFFECT IN COMMODITIES — Dujava (Quantpedia, 2024).

Long crude-oil / gasoline ETFs (USO / UGA) for the four trading
days before major U.S. holidays (D-4 to D-1), flat otherwise.
Holiday travel lifts fuel demand, and professional traders
pre-position for it: the D-4 to D-1 window is the most profitable
stretch in the article's D-5 to D+5 histogram, with D+1 showing a
sell-off / profit-taking reversal that the strategy does not trade.

Published (Quantpedia blog article, Dujava, Oct 2024):
  - Rule in text: enter long at the close of D-5, hold D-4, D-3,
    D-2, exit at the close of D-1 (the day before the holiday).
  - Universe: USO (from 2006-04-10) and UGA (from 2008-02-26);
    sample to 2024-08-30. Yahoo Finance adjusted closes.
  - Holidays: 9 major U.S. holidays — New Year's Day, MLK Day,
    Presidents' Day, Memorial Day, Juneteenth, Independence Day,
    Labor Day, Thanksgiving Day, Christmas Day.
  - Qualitative results (the performance tables are IMAGES in the
    article — no text numbers exist to validate against):
    USO equity curve "steadily rising with acceptable volatility";
    "most significant drawdown in the months leading to the 2022
    Russian invasion of Ukraine, but surged afterwards"; UGA
    "performance almost doubled [USO's], while risk metrics
    improved slightly" (UGA less liquid, wider spreads).

SOURCE:
  - Article: Dujava, Cyril (Quantpedia), "Pre-Holiday Effect in
    Commodities", Oct 2024.
    https://quantpedia.com/pre-holiday-effect-in-commodities/?a=6080
    (read in full 2026-10-27; rule + holiday list in text;
    Figures/Tables are images).
  - Distinct from the EQUITY pre-holiday effect: the library's
    root strategy_preholiday.py implements Ariel (1990) on SPY
    (hold the market on the single pre-holiday day). This build
    is the COMMODITY version (USO/UGA, 4-day window) — different
    universe, different window, different paper.
  - Replication status: LABELED RECONSTRUCTION, UNVALIDATED
    AGAINST PUBLISHED NUMBERS — the article's performance tables
    (CAR, vol, MaxDD, Sharpe, CAR/maxDD for USO and UGA) are
    image-only, so no numeric validation is possible. The rule
    itself is fully specified in text and is implemented exactly
    as written; this build reports its own numbers for the record.
  - What was implemented: for each of the 9 holidays, held days =
    the 4 trading days before the holiday (D-4..D-1); entry at
    the close of D-5, exit at the close of D-1. Holiday dates =
    the repo's data/nyse_scheduled_holidays.csv (actual NYSE
    full-closure dates, 1990-2030) MINUS Good Friday (a NYSE
    closure the article's 9-holiday list omits). Uninvested
    capital earns 0. Modes: USO (headline) and UGA.
  - Deviations: (D1) Yahoo adjusted closes (taa_prices.csv) vs
    the article's Yahoo closes — same source. (D2) Holiday list
    via the repo CSV minus Good Friday, rather than the article's
    own (unpublished) holiday table; the 9 holidays in the
    2006-2024 window coincide (Juneteenth enters with the NYSE's
    first observance in 2022, as in the article's list). (D3) No
    transaction costs (4 round trips a year per holiday x ~9
    holidays; USO spread ~1-2bp, UGA wider). (D4) Full window
    runs to 2026-10-26 (article ends 2024-08-30); article-window
    stats reported separately.
  - Validation (2026-10-27; ours vs published — NOT POSSIBLE):
    no text numbers exist in the article (performance tables are
    images). This build's own numbers (article window):
      prehol_uso (2006-04-10 -> 2024-08-30): CAGR 3.58%,
        ann. mean 3.90%, vol 8.80%, Sharpe 0.443, MaxDD -20.23%;
        per-window mean +0.62%, win 61.2% (n=147 windows).
      prehol_uga (2008-02-26 -> 2024-08-30): CAGR 7.83%,
        ann. mean 7.91%, vol 8.70%, Sharpe 0.909, MaxDD -13.11%;
        per-window mean +1.28%, win 63.4% (n=131 windows).
    Directional cross-checks against the article's prose claims:
    UGA's annualised mean (7.91%) is 2.03x USO's (3.90%) —
    matches "performance almost doubled"; UGA Sharpe 0.909 vs
    USO 0.443 and MaxDD -13.11% vs -20.23% — matches "risk
    metrics improved slightly". A 2022 drawdown episode is
    present (USO -11.16%, peak 2022-06-16 -> trough 2022-12-22),
    though the largest MaxDD in our run is the 2009 GFC oil
    crash (-20.23%), not 2022 as the article's text suggests.
    Verdict: VALIDATED-STRUCTURAL (rule implemented as specified;
    published numbers image-only, validation not possible).

ALGORITHM INTUITION:
  A demand-pull calendar trade: holiday travel (mostly by car)
  raises gasoline consumption, and the futures curve / ETF
  prices it in the days before the holiday as distributors and
  speculators pre-position. The drift is front-running of a
  known, recurring demand spike — the same logic as the equity
  pre-holiday effect, but with a physical-demand driver instead
  of a settlement/psychology driver, and a 4-day window instead
  of 1 day (fuel buying builds over several days).

WHEN IT WORKS:
  Holidays with heavy car travel (Thanksgiving, Christmas,
  Memorial Day, Labor Day, Independence Day) — the demand spike
  is largest and the pre-positioning most crowded. Summer driving
  season amplifies the Memorial/Labor Day windows. The D+1
  sell-off the article notes confirms the demand was real and
  temporary.

WHEN IT DOESN'T:
  Holidays with little driving (MLK, Presidents' Day, Juneteenth)
  — small or no demand spike, so the window is mostly noise.
  Oil-price shocks overwhelm the calendar: the article's worst
  drawdown came in the months before the 2022 Russian invasion
  (a supply shock, not a demand pattern). UGA's thinner liquidity
  means wider spreads eat the edge faster than USO's.

PAPER-UNIQUE ITEMS:
  - Universe: USO (crude oil ETF) and UGA (gasoline ETF).
  - Window: D-4 to D-1 (4 trading days); entry close D-5, exit
    close D-1. (NOT the single D-1 day of the equity version.)
  - Holidays: the 9 listed major U.S. holidays (NOT Good Friday,
    NOT Election Day).
  - Sample: USO 2006-04-10 -> 2024-08-30; UGA 2008-02-26 ->
    2024-08-30.
  - D+1 reversal (sell-off / profit-taking after the holiday) is
    documented but NOT traded.

DRAWDOWN ANATOMY (this build — observed; full window to 2026-10-26):
  - Worst (prehol_uso, OBSERVED): MaxDD -20.23%, peak 2009-01-13
    -> trough 2009-11-24, recovered 2012-07-03. GFC oil crash:
    crude collapsed from $147 to $33 and the pre-holiday windows
    kept catching falling knives through 2009 (worst single
    window -11.34%). Lesson: the calendar edge is a few percent
    per year; a secular oil collapse overwhelms it for years.
  - Second (prehol_uso, OBSERVED): -11.16%, peak 2022-06-16 ->
    trough 2022-12-22 — the post-invasion oil give-back (crude
    fell from its June 2022 peak into year-end). The article
    calls the 2022 episode its most significant drawdown; in our
    run it is second to 2009.
  - Worst (prehol_uga, OBSERVED): MaxDD -13.11%, peak
    2008-11-26 -> trough 2008-12-24, recovered 2008-12-31 — a
    single bad Christmas window (-13.11%) in the GFC, recovered
    within a week by the New Year window. Gasoline's drawdowns
    are sharp but short.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (NO row added — sandbox
    only until promotion is approved).
  - Strategy-specific: run
    `python3 research/sandbox/sandbox_strategy_preholcomm.py`
    (per-mode daily-series stats plus per-holiday-window stats
    for the article window and the full window to 2026-10-26).
  - Spec: docs/specs/preholcomm.md.
  - Literature: docs/literature/web/prehol-comm/source.md
    (+ article text capture).
  - Data: data/taa_prices.csv (USO/UGA daily Yahoo adjusted
    closes); data/nyse_scheduled_holidays.csv (holiday dates).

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
from dateutil.easter import easter

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(os.path.dirname(_HERE))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from algo import Algo  # noqa: E402

# Article windows: USO 2006-04-10 -> 2024-08-30; UGA 2008-02-26 -> 2024-08-30.
ARTICLE_END = "2024-08-30"

MODE_REGISTRY = {
    "prehol_uso": {"label": "Long USO, D-4 to D-1 before holidays (headline)", "etf": "USO", "start": "2006-04-10"},
    "prehol_uga": {"label": "Long UGA, D-4 to D-1 before holidays", "etf": "UGA", "start": "2008-02-26"},
}

_CACHE = {}


def _load():
    if "px" in _CACHE:
        return _CACHE["px"]
    path = os.path.join(_ROOT, "data", "taa_prices.csv")
    if not os.path.exists(path) or os.path.getsize(path) == 0:
        raise RuntimeError(
            "[preholcomm] data/taa_prices.csv is missing or empty.\n"
            "Manual step: rebuild it via python3 data/pull_taa_prices.py, "
            "then re-run this strategy."
        )
    df = pd.read_csv(path, usecols=["Date", "USO", "UGA"], parse_dates=["Date"])
    df = df.set_index("Date").sort_index()
    _CACHE["px"] = df
    return df


def _holidays():
    """The article's 9 holidays = repo NYSE closure dates minus
    Good Friday (the Friday before Easter Sunday)."""
    path = os.path.join(_ROOT, "data", "nyse_scheduled_holidays.csv")
    if not os.path.exists(path):
        raise RuntimeError(
            "[preholcomm] data/nyse_scheduled_holidays.csv is missing.\n"
            "Manual step: restore it from the repo (it is a committed "
            "data file), then re-run this strategy."
        )
    hols = pd.read_csv(path, parse_dates=["date"])["date"]
    good_fridays = set()
    for y in range(1990, 2031):
        gf = pd.Timestamp(easter(y)) - pd.Timedelta(days=2)
        good_fridays.add(gf)
    return sorted(d for d in hols if d not in good_fridays)


def _held_mask(mode):
    """Boolean mask of held days + list of (holiday, held days)."""
    px = _load()
    idx = px.index
    held = pd.Series(False, index=idx)
    events = []
    for h in _holidays():
        # First trading day strictly after the holiday is not needed;
        # D-1 = last trading day strictly before the holiday.
        j = idx.searchsorted(h)
        # Trading days before the holiday: idx[j-4 .. j-1] are D-4..D-1
        # (the holiday itself is a non-trading day, so idx[j] > h).
        if j < 4:
            continue
        days = idx[j - 4 : j]
        # Sanity: all held days must precede the holiday.
        if not (days < h).all():
            continue
        held.loc[days] = True
        events.append((h, list(days)))
    return held, events


def compute_mode_returns(mode):
    """Daily strategy returns for one mode (calendar-time series)."""
    cfg = MODE_REGISTRY[mode]
    px = _load()
    rets = px[cfg["etf"]].pct_change(fill_method=None)
    held, events = _held_mask(mode)
    daily = pd.Series(0.0, index=px.index)
    daily[held] = rets[held].fillna(0.0)
    # Restrict to the ETF's own sample (from its inception).
    daily = daily.loc[cfg["start"] :]
    held = held.loc[cfg["start"] :]
    events = [(h, d) for h, d in events if h >= pd.Timestamp(cfg["start"])]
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
    """Per-holiday-window stats: mean, win rate, best/worst window."""
    r = pd.Series(rets)
    ev_rets = []
    for h, days in events:
        sub = r.loc[[d for d in days if d in r.index]]
        if len(sub) == 0:
            continue
        ev_rets.append(float((1 + sub).prod() - 1))
    ev = pd.Series(ev_rets)
    if len(ev) == 0:
        return {"n": 0, "mean": np.nan, "win": np.nan, "best": np.nan, "worst": np.nan}
    return {
        "n": int(len(ev)),
        "mean": float(ev.mean()),
        "win": float((ev > 0).mean()),
        "best": float(ev.max()),
        "worst": float(ev.min()),
    }


class PreholcommAlgo(Algo):
    """Algo-subclass wrapper (sandbox-only; the runner never sees it)."""

    SELF_LOADING = True

    def __init__(self, mode="prehol_uso", **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown preholcomm mode: {mode}")
        self.mode = mode

    @staticmethod
    def from_registry(mode, **kwargs):
        return PreholcommAlgo(mode=mode, **kwargs)

    def run(self, S=None, n_jobs=1, log_progress=True):
        rets = compute_mode_returns(self.mode)
        out = type("PreholcommResult", (), {})()
        out.mode = self.mode
        out.returns = rets
        out.equity = (1 + rets).cumprod()
        out.n_events = rets.attrs.get("n_events", 0)
        out.events = rets.attrs.get("events", [])
        return out


def run_mode(mode):
    return PreholcommAlgo.from_registry(mode).run()


def _fmt(st):
    return (
        f"CAGR {st['cagr'] * 100:6.2f}%  ann.mean {st['ann_mean'] * 100:6.2f}%  "
        f"vol {st['vol'] * 100:5.2f}%  Sharpe {st['sharpe']:5.3f}  "
        f"MaxDD {st['maxdd'] * 100:6.2f}%  Calmar {st['calmar']:5.2f}"
    )


def main():
    print("=" * 76)
    print("PRE-HOLIDAY EFFECT IN COMMODITIES — Dujava (Quantpedia, 2024)")
    print("Long USO/UGA, D-4 to D-1 before major U.S. holidays.")
    print("Published numbers are IMAGE-ONLY in the article — no numeric")
    print("validation is possible; this build reports its own numbers.")
    print("=" * 76)
    for mode in MODE_REGISTRY:
        cfg = MODE_REGISTRY[mode]
        res = run_mode(mode)
        assert res.equity.notna().all() and (res.equity > 0).all(), "degenerate equity!"
        art = res.returns.loc[:ARTICLE_END]
        art_events = [ev for ev in res.events if ev[0] <= pd.Timestamp(ARTICLE_END)]
        st_art = _stats(art)
        st_full = _stats(res.returns)
        ev_art = _event_stats(art, art_events)
        ev_full = _event_stats(res.returns, res.events)
        print(f"\n--- {mode} — {MODE_REGISTRY[mode]['label']} ---")
        print(f"  holidays traded {res.n_events}")
        print(f"  ARTICLE window ({cfg['start']} to {ARTICLE_END}): N={st_art['n']:5d}d  " + _fmt(st_art))
        print(
            f"    per-window: n={ev_art['n']}  mean {ev_art['mean'] * 100:+.2f}%  "
            f"win {ev_art['win'] * 100:5.1f}%  best {ev_art['best'] * 100:+.2f}%  "
            f"worst {ev_art['worst'] * 100:+.2f}%"
        )
        print(f"  FULL window (to {res.returns.index[-1].date()}):    N={st_full['n']:5d}d  " + _fmt(st_full))
        print(
            f"    per-window: n={ev_full['n']}  mean {ev_full['mean'] * 100:+.2f}%  "
            f"win {ev_full['win'] * 100:5.1f}%  best {ev_full['best'] * 100:+.2f}%  "
            f"worst {ev_full['worst'] * 100:+.2f}%"
        )
    print("\nDone.")


if __name__ == "__main__":
    main()
