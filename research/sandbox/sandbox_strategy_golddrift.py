#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CULTURAL CALENDARS AND THE GOLD DRIFT — Vojtko & Dujava (Quantpedia, 2025).

Long GLD around major wealth-oriented festivals across four
cultural zones — Christmas (Christian), Eid al-Fitr (Islamic),
Diwali (Hindu), Lunar New Year (East Asian). Gold is a universal
wealth reservoir and status symbol; festival gift-giving and
conspicuous wealth display concentrate buying pressure into a
short window around each holiday, producing a persistent,
globally pervasive drift in GLD.

Published (Quantpedia blog article, Dujava, Jul/Aug 2025; GLD,
Jan 2005 - Jul 2025):
  - Simple strategy: buy GLD at the close of D-2, hold D-1, D0,
    D+1, liquidate at the close of D+2, separately per region.
  - All four regional strategies generate positive average
    returns over the window; Sharpe "outstanding for Christmas";
    maximum drawdowns modest.
  - Final aggregated "Global Holiday Drift" strategy (long GLD
    whenever inside any region's D-1 to D+2 window): Sharpe ratio
    0.71 and "a slightly higher annualized return than the
    regional averages". Annualized return 2.3% (per the
    QuantSeeker weekly recap summary of the article — the
    article's own Table 3 is IMAGE-ONLY, so the 2.3% figure is
    secondary, labelled as such).
  - Alternative (wider D-2 to D+2) window performs worse
    (more noise, higher vol, larger drawdowns) — not built.

SOURCE:
  - Article: Dujava, Cyril (Quantpedia), "Cultural Calendars and
    the Gold Drift: Are Holidays Moving GLD ETF?", Jul 2025.
    https://quantpedia.com/cultural-calendars-and-the-gold-drift-are-holidays-moving-gld-etf/
    (read in full 2026-10-27; rule + window in text; Tables 1/3
    and all equity curves are images).
  - Source paper behind the article: Vojtko & Dujava (per the
    QuantSeeker recap: "Cultural Calendars and the Gold Drift:
    Are Holidays Moving GLD ETF? (Vojtko and Dujava)").
  - Festival dates: Christmas Dec 25 (fixed); Eid al-Fitr,
    Diwali and Lunar New Year from the `holidays` Python package
    v0.107 (Egypt calendar for Eid al-Fitr first day; India for
    Diwali; China Spring Festival first day), generated
    2026-10-27 and frozen as literals below, then verified
    against known dates (Eid 2024-04-10, 2023-04-21, 2019-06-04;
    Diwali 2024-10-31, 2023-11-12, 2019-10-27; CNY 2024-02-10,
    2023-01-22, 2019-02-05 — all match).
  - Replication status: LABELED RECONSTRUCTION. The article's
    Tables 1/3 are image-only, so validation is against the
    secondary 2.3% / 0.71 figures only — not the article's own
    text numbers.
  - What was implemented: for each festival date F, anchor A =
    first trading day on/after F. Held days = A-1, A, A+1, A+2
    (4 trading days); entry at the close of A-2, exit at the
    close of A+2. (For a weekday festival A = F, so the held
    days are exactly the article's D-1, D0, D+1, D+2.) Global
    mode = union of the four regional windows (long GLD whenever
    inside any window). Regional modes hold only that region's
    windows. Uninvested capital earns 0.
  - Deviations: (D1) Yahoo GLD closes (taa_prices.csv) vs the
    article's EODHD GLD data (same underlying ETF; Yahoo is
    adjusted). (D2) Festival dates from the `holidays` package
    rather than the article's own (unpublished) timeanddate.com
    table. Three 1-day moon-sighting/observance ambiguities are
    known: Eid al-Fitr 2022 (package May 1 vs observed May 2),
    Diwali 2015 (Nov 11 vs Nov 10) and Diwali 2025 (Oct 20 vs
    Oct 21 in some sources) — one window shifted by a day in
    each of those three festival-years, immaterial in aggregate.
    (D3) No transaction costs (GLD spread ~1bp; ~16 windows a
    year). (D4) Full window runs to 2026-10-26 (article ends
    Jul 2025); article-window stats reported separately.
  - Validation (2026-10-27, Yahoo GLD closes; ours vs the
    QuantSeeker summary's 2.3% p.a. / Sharpe 0.71 — the article's
    own Table 3 is image-only, so these are SECONDARY figures):
      gold_global (article window Jan 2005 - Jul 2025):
        CAGR 0.90% (summary 2.3%); ann. mean 0.95%; Sharpe 0.292
        (summary 0.71); MaxDD -8.58%; per-window mean +0.29%,
        win 61.0% (n=82 windows).
      Regional per-window means (article window):
        Christmas +0.46% (win 75.0%, Sharpe 0.390) — positive,
          the strongest leg, as the article claims.
        Lunar +0.77% (win 61.9%, Sharpe 0.383) — positive.
        Eid -0.06% (win 61.9%, Sharpe -0.023) — NEGATIVE.
        Diwali -0.02% (win 45.0%, Sharpe -0.005) — ~zero.
      The article claims all four regional strategies generate
      positive average returns; on Yahoo data only Christmas and
      Lunar do. Window sensitivity (diagnostic, article window):
      D-2..D+2 gives 1.42%/0.41; D-3..D+3 gives 2.35%/0.58 —
      the summary's 2.3% is closest to a D-3..D+3 window, NOT
      the article's headline D-1..D+2. Wider windows outperform
      the simple window on our data, the OPPOSITE of the
      article's claim that the wider alternative deteriorates.
    Verdict: MIXED (leans negative). The global strategy is
    positive but earns ~60% less than claimed (0.95% vs 2.3%
    p.a., Sharpe 0.29 vs 0.71); two of four legs fail outright
    (Eid, Diwali); and the window ordering contradicts the
    article. Christmas + Lunar replicate directionally, which
    saves it from an outright NEGATIVE. Do not promote the
    global mode; the Christmas/Lunar legs are the only
    defensible pieces.

ALGORITHM INTUITION:
  A demand-side calendar factor: gold's dual role as a store of
  wealth and a socio-cultural status symbol means festivals that
  ritualise gift-giving and wealth display (Christmas presents,
  Eid gifts, Diwali gold purchases, Lunar New Year red-packet
  gold) pull forward physical and ETF buying into the same few
  days every year. The effect is global — it shows up in a
  single U.S.-listed ETF (GLD) regardless of which region's
  festival is driving it — so diversifying across four cultural
  calendars smooths the single-festival noise and lifts the
  Sharpe above any one region.

WHEN IT WORKS:
  Festival years when the cultural buying is concentrated and
  the gold tape is quiet — the drift is a few tenths of a
  percent per window, so it needs calm markets to show up.
  Christmas is the strongest leg (largest, most globalised
  festival). Years when several festivals cluster (e.g. Eid and
  Diwali near each other) stack the windows.

WHEN IT DOESN'T:
  Gold sell-offs overwhelm the calendar: a -5% gold week erases
  a year's worth of festival windows. Festival dates that fall
  on top of macro events (FOMC, CPI) are noise. The edge is
  ~2%/year at best — it is a diversifier inside a calendar
  composite, not a standalone return engine.

PAPER-UNIQUE ITEMS:
  - Universe: GLD ETF (1 instrument). Complexity: Simple.
  - Festivals: Christmas, Eid al-Fitr, Diwali, Lunar New Year
    (the article's bolded four; Easter, Eid al-Adha, Akshaya
    Tritiya and Mid-Autumn Festival are discussed but NOT in
    the strategy).
  - Window: D-1 to D+2 (4 trading days); entry close D-2, exit
    close D+2. Wider D-2 to D+2 window tested and rejected by
    the article (worse Sharpe, larger drawdowns).
  - Sample: Jan 2005 - Jul 2025 (article); GLD from 2004-11-18.
  - Festival dates from timeanddate.com, validated against
    Wikipedia (article); this build uses the `holidays` package
    lists frozen below.

DRAWDOWN ANATOMY (this build — observed; full window 2004-11-18 ->
2026-10-26):
  - Worst (gold_global, OBSERVED): MaxDD -12.30%, peak 2024-04-11
    -> trough 2026-03-20, NOT YET RECOVERED. A sequence of losing
    festival windows, dominated by the two worst Eid windows on
    record: 2008-10-01 (-7.79%, GFC gold sell-off into Eid) and
    2026-03-20 (-7.05%). Lesson: the edge is ~0.3% a window; one
    -7% festival week erases ~25 windows of edge.
  - Worst (gold_eid, OBSERVED): MaxDD -10.14%, peak 2005-11-02 ->
    trough 2011-08-29, never recovered — the Eid leg's equity
    peaked at its second window and drifted down for the next
    two decades. The Eid drift, as implemented here, does not
    exist on Yahoo data.
  - Worst (gold_diwali, OBSERVED): MaxDD -8.98%, peak 2011-10-28
    -> trough 2025-10-21, not yet recovered; worst window
    2025-10-20, -6.42%.
  - Shallowest (gold_lunar, OBSERVED): MaxDD -3.89%, peak
    2012-01-25 -> trough 2014-01-30, recovered 2026-02-18;
    worst window -1.72% (2013-02-10). The Lunar leg is the most
    consistent: no window worse than -1.72% in 22 years.
  - Shallowest (gold_christmas, OBSERVED): MaxDD -2.50%, peak
    2011-12-23 -> trough 2011-12-28, recovered 2018-12-27 — a
    7-year recovery for a 2.5% drawdown, because the leg trades
    once a year.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (NO row added — sandbox
    only until promotion is approved).
  - Strategy-specific: run
    `python3 research/sandbox/sandbox_strategy_golddrift.py`
    (per-mode daily-series stats plus per-window stats for the
    article window Jan 2005 - Jul 2025 and the full window to
    2026-10-26).
  - Spec: docs/specs/golddrift.md.
  - Literature: docs/literature/web/gold-drift/source.md
    (+ article text capture).
  - Data: data/taa_prices.csv (GLD daily Yahoo adjusted closes).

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

# Article window: Jan 2005 - Jul 2025.
ARTICLE_START = "2005-01-01"
ARTICLE_END = "2025-07-31"

# Festival dates, frozen literals. Christmas = Dec 25 every year.
# Eid al-Fitr / Diwali / Lunar New Year generated 2026-10-27 from
# the `holidays` package v0.107 (Egypt / India / China calendars,
# first day of each holiday span) and verified against known dates.
# Known 1-day ambiguities (moon sighting / regional observance):
# Eid 2022 (May 1 vs observed May 2), Diwali 2015 (Nov 11 vs
# Nov 10), Diwali 2025 (Oct 20 vs Oct 21 in some sources).
EID_AL_FITR = [
    "2005-11-03",
    "2006-10-23",
    "2007-10-13",
    "2008-10-01",
    "2009-09-20",
    "2010-09-10",
    "2011-08-30",
    "2012-08-19",
    "2013-08-08",
    "2014-07-28",
    "2015-07-17",
    "2016-07-06",
    "2017-06-25",
    "2018-06-15",
    "2019-06-04",
    "2020-05-24",
    "2021-05-13",
    "2022-05-01",
    "2023-04-21",
    "2024-04-10",
    "2025-03-30",
    "2026-03-20",
]
DIWALI = [
    "2005-11-01",
    "2006-10-21",
    "2007-11-09",
    "2008-10-28",
    "2009-10-17",
    "2010-11-05",
    "2011-10-26",
    "2012-11-13",
    "2013-11-03",
    "2014-10-23",
    "2015-11-11",
    "2016-10-30",
    "2017-10-19",
    "2018-11-07",
    "2019-10-27",
    "2020-11-14",
    "2021-11-04",
    "2022-10-24",
    "2023-11-12",
    "2024-10-31",
    "2025-10-20",
    "2026-11-08",
]
LUNAR_NEW_YEAR = [
    "2005-02-09",
    "2006-01-29",
    "2007-02-18",
    "2008-02-07",
    "2009-01-26",
    "2010-02-14",
    "2011-02-03",
    "2012-01-23",
    "2013-02-10",
    "2014-01-31",
    "2015-02-19",
    "2016-02-08",
    "2017-01-28",
    "2018-02-16",
    "2019-02-05",
    "2020-01-25",
    "2021-02-12",
    "2022-02-01",
    "2023-01-22",
    "2024-02-10",
    "2025-01-29",
    "2026-02-17",
]

MODE_REGISTRY = {
    "gold_global": {
        "label": "Long GLD, D-1 to D+2 around all 4 festivals (headline)",
        "regions": ["christmas", "eid", "diwali", "lunar"],
    },
    "gold_christmas": {"label": "Long GLD, D-1 to D+2 around Christmas", "regions": ["christmas"]},
    "gold_eid": {"label": "Long GLD, D-1 to D+2 around Eid al-Fitr", "regions": ["eid"]},
    "gold_diwali": {"label": "Long GLD, D-1 to D+2 around Diwali", "regions": ["diwali"]},
    "gold_lunar": {"label": "Long GLD, D-1 to D+2 around Lunar New Year", "regions": ["lunar"]},
}

_CACHE = {}


def _festival_dates(region):
    if region == "christmas":
        return [f"{y}-12-25" for y in range(2005, 2027)]
    if region == "eid":
        return EID_AL_FITR
    if region == "diwali":
        return DIWALI
    if region == "lunar":
        return LUNAR_NEW_YEAR
    raise ValueError(f"Unknown region: {region}")


def _load():
    if "px" in _CACHE:
        return _CACHE["px"]
    path = os.path.join(_ROOT, "data", "taa_prices.csv")
    if not os.path.exists(path) or os.path.getsize(path) == 0:
        raise RuntimeError(
            "[golddrift] data/taa_prices.csv is missing or empty.\n"
            "Manual step: rebuild it via python3 data/pull_taa_prices.py, "
            "then re-run this strategy."
        )
    df = pd.read_csv(path, usecols=["Date", "GLD"], parse_dates=["Date"])
    df = df.set_index("Date").sort_index()
    _CACHE["px"] = df
    return df


def _held_mask(mode):
    """Boolean mask of held days + list of (festival, held days)."""
    cfg = MODE_REGISTRY[mode]
    px = _load()
    idx = px.index
    held = pd.Series(False, index=idx)
    events = []
    for region in cfg["regions"]:
        for f in _festival_dates(region):
            f = pd.Timestamp(f)
            # Anchor A = first trading day on/after the festival date.
            j = idx.searchsorted(f)
            if j >= len(idx) or j < 2:
                continue
            # Held days: A-1, A, A+1, A+2 (4 trading days).
            days = idx[j - 1 : j + 3]
            if len(days) < 4:
                continue
            held.loc[days] = True
            events.append((f, list(days)))
    return held, events


def compute_mode_returns(mode):
    """Daily strategy returns for one mode (calendar-time series)."""
    px = _load()
    rets = px["GLD"].pct_change(fill_method=None)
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
    """Per-window stats: mean, win rate, best/worst window."""
    r = pd.Series(rets)
    ev_rets = []
    for f, days in events:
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


class GolddriftAlgo(Algo):
    """Algo-subclass wrapper (sandbox-only; the runner never sees it)."""

    SELF_LOADING = True

    def __init__(self, mode="gold_global", **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown golddrift mode: {mode}")
        self.mode = mode

    @staticmethod
    def from_registry(mode, **kwargs):
        return GolddriftAlgo(mode=mode, **kwargs)

    def run(self, S=None, n_jobs=1, log_progress=True):
        rets = compute_mode_returns(self.mode)
        out = type("GolddriftResult", (), {})()
        out.mode = self.mode
        out.returns = rets
        out.equity = (1 + rets).cumprod()
        out.n_events = rets.attrs.get("n_events", 0)
        out.events = rets.attrs.get("events", [])
        return out


def run_mode(mode):
    return GolddriftAlgo.from_registry(mode).run()


def _fmt(st):
    return (
        f"CAGR {st['cagr'] * 100:6.2f}%  ann.mean {st['ann_mean'] * 100:6.2f}%  "
        f"vol {st['vol'] * 100:5.2f}%  Sharpe {st['sharpe']:5.3f}  "
        f"MaxDD {st['maxdd'] * 100:6.2f}%  Calmar {st['calmar']:5.2f}"
    )


def main():
    print("=" * 76)
    print("CULTURAL CALENDARS AND THE GOLD DRIFT — Vojtko & Dujava (2025)")
    print("Long GLD, D-1 to D+2 around Christmas / Eid al-Fitr / Diwali /")
    print("Lunar New Year.")
    print("Published (secondary summary; article tables are image-only):")
    print("  Global strategy 2.3% p.a., Sharpe 0.71 (Jan 2005 - Jul 2025).")
    print("=" * 76)
    for mode in MODE_REGISTRY:
        res = run_mode(mode)
        assert res.equity.notna().all() and (res.equity > 0).all(), "degenerate equity!"
        art = res.returns.loc[ARTICLE_START:ARTICLE_END]
        art_events = [ev for ev in res.events if pd.Timestamp(ARTICLE_START) <= ev[0] <= pd.Timestamp(ARTICLE_END)]
        st_art = _stats(art)
        st_full = _stats(res.returns)
        ev_art = _event_stats(art, art_events)
        ev_full = _event_stats(res.returns, res.events)
        print(f"\n--- {mode} — {MODE_REGISTRY[mode]['label']} ---")
        print(f"  windows {res.n_events}")
        print(f"  ARTICLE window ({ARTICLE_START} to {ARTICLE_END}): N={st_art['n']:5d}d  " + _fmt(st_art))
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
