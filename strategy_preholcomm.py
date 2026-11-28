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
  - Deviations FIXED 2026-11-14 (forensic audit batch 2; previously
    labeled D5/D6 at promotion, 2026-10-27, and left for a paper-vs-
    code review decision): (D5) Held days were the 4 rows before the
    holiday on the taa_prices.csv calendar index, which carries
    weekend rows from ~2014 (632 Saturdays + 632 Sundays in the
    file) — the code did NOT filter to trading days: 163/668 USO held
    days (24.4%) and 163/604 UGA held days (27.0%) were zero-return
    weekend days, and 90 of the 166 USO windows inside the price data
    held fewer than 4 real trading days (71 held only 2; same 90/150
    for UGA). Held days are now the 4 TRADING days before each
    holiday (index positions on the trading-day index, as
    preelection/prerefund do); every window now holds exactly 4
    trading days and zero weekend days. (D6) The holiday list runs
    to 2030 while prices end 2026-11-10, so the 37 holidays after
    the last price date all mapped to the final 4 index rows and
    contributed zero return; n_events counted them (203 USO / 187
    UGA counted vs 166 / 150 through the data end). Now holidays
    after the last trading day are skipped, so n_events is the
    honest count (166 USO / 150 UGA through 2026-11-10).
  - Validation (2026-10-27; re-measured 2026-11-14 after the trading-day
    held-window fix; ours vs published — NOT POSSIBLE):
    no text numbers exist in the article (performance tables are
    images). This build's own numbers (article window; canonical
    definitions since proposal #34, 2026-11-14):
      prehol_uso (2006-04-10 -> 2024-08-30): CAGR 5.06%,
        ann. mean 4.41%, vol 9.98%, Sharpe 0.507, MaxDD -20.76%;
        per-window mean +0.73%, win 61.9% (n=147 windows).
      prehol_uga (2008-02-26 -> 2024-08-30): CAGR 11.13%,
        ann. mean 8.71%, vol 10.02%, Sharpe 1.111, MaxDD -19.48%;
        per-window mean +1.45%, win 66.4% (n=131 windows).
    Directional cross-checks against the article's prose claims:
    UGA's annualised mean (8.71%) is 1.98x USO's (4.41%) —
    matches "performance almost doubled"; UGA Sharpe 1.111 vs
    USO 0.507 and MaxDD -19.48% vs -20.76% — matches "risk
    metrics improved slightly". The largest MaxDD in our run is now
    the 2022 episode (USO -20.76%, peak 2022-05-27 -> trough
    2022-11-23, recovered 2023-08-31), matching the article's text
    that 2022 holds the most significant drawdown (ours is the
    May–Nov 2022 post-invasion give-back, not the pre-invasion months
    the article describes); the 2009 GFC oil crash is second
    (-20.23%). Before the fix the order was reversed (2009 -20.23%
    worst, 2022 -11.16% second).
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

DRAWDOWN ANATOMY (this build — observed; full window to 2026-11-10,
re-measured 2026-11-14 after the trading-day held-window fix):
  - Worst (prehol_uso, OBSERVED): MaxDD -20.76%, peak 2022-05-27
    -> trough 2022-11-23, recovered 2023-08-31. The post-invasion
    oil give-back: crude fell from its June 2022 peak into year-end
    and the pre-holiday windows kept catching the slide. The article
    calls the 2022 episode its most significant drawdown; in our run
    it is now the worst (before the fix it was second to 2009).
  - Second (prehol_uso, OBSERVED): -20.23%, peak 2009-01-13 ->
    trough 2009-11-24, recovered 2012-07-03. GFC oil crash: crude
    collapsed from $147 to $33 and the pre-holiday windows kept
    catching falling knives through 2009 (worst single window
    -11.34%, Christmas 2008). Lesson: the calendar edge is a few
    percent per year; a secular oil collapse overwhelms it for years.
  - Third (prehol_uso, OBSERVED): -17.82%, peak 2026-01-13 ->
    trough 2026-07-01, not yet recovered as of 2026-11-10.
  - Worst (prehol_uga, OBSERVED): MaxDD -19.48%, peak 2022-05-27
    -> trough 2022-09-01, recovered 2023-01-13 — the same 2022
    post-invasion give-back, sharper and shorter in gasoline.
  - Second (prehol_uga, OBSERVED): -15.19%, peak 2025-07-03 ->
    trough 2026-06-17, not yet recovered as of 2026-11-10.
  - Third (prehol_uga, OBSERVED): -13.11%, peak 2008-11-26 ->
    trough 2008-12-24, recovered 2008-12-31 — a single bad Christmas
    window (-13.11%) in the GFC, recovered within a week by the New
    Year window. Gasoline's drawdowns are sharp but short.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (prehol_uso,
    prehol_uga — key on the name, NOT the row number).
  - Full library run: run_all_strategies.py (FILE_FILTER=
    strategy_preholcomm.py,strategy_gem4.py) — runner validation
    2026-11-14, exit 0, 17 runs (9 planned modes + benchmarks),
    0 omitted (0 unexpected): prehol_uso 4.70% CAGR / 0.48 Sharpe
    / -20.76% MaxDD, prehol_uga 9.81% / 1.01 / -19.48% (full
    window to 2026-11-14; runner Start 2006-05-22 / 2008-05-19 =
    first decision day). Before this fix (Nov 11 run):
    prehol_uso 3.59% / 0.42 / -20.23%, prehol_uga 8.97% / 1.08 /
    -13.11%. On the common window to 2026-11-10 the fix alone
    lifts terminal +24.5% (USO) / +15.2% (UGA); no holiday events
    fall Nov 11-14, so the 3-day tail is 0.0% — the move is
    entirely the fix. MaxDD IDENTICAL to standalone on both modes
    and the runner equity curves are EXACTLY the standalone
    equities (max diff 0.0). NOTE (proposal #34, 2026-11-14;
    figures re-measured 2026-11-15 after the trading-day
    held-window fix): the standalone and runner figures quoted
    above were computed under DIFFERENT conventions at the time —
    the standalone _stats annualised by len/252 on the
    weekend-inclusive price index (26.29y / 24.34y) while the
    runner annualised by calendar years (20.43y / 18.46y) with
    Sharpe = CAGR/vol — so the standalone full-window figures
    then read 2.97%/0.386 and 6.79%/0.834. That gap is now
    CLOSED: both paths use the canonical definitions
    (docs/STATS_VARIANTS.md, procedures §2.7), and the current
    standalone full window (to 2026-11-15) reads 4.67%/0.474
    (uso) and 9.68%/1.001 (uga), vs the runner's Nov 14 figures
    4.70%/0.48 and 9.81%/1.01 — the residual gap is the
    start/end dates only (standalone starts at the first price
    observation; the runner at the first decision day).
  - Strategy-specific: run `python3 strategy_preholcomm.py`
    (per-mode daily-series stats plus per-holiday-window stats
    for the article window and the full window to 2026-10-26).
  - Spec: docs/specs/preholcomm.md.
  - Literature: docs/literature/web/prehol-comm/source.md
    (+ article text capture).
  - Data: data/taa_prices.csv (USO/UGA daily Yahoo adjusted
    closes); data/nyse_scheduled_holidays.csv (holiday dates).

MAINTENANCE NOTE FOR AI AGENTS: This file follows the TAA Strategy Library standard.
If you modify the strategy logic, thresholds, universe, rebalancing rules, or data sources,
you MUST update the SOURCE, PAPER-UNIQUE ITEMS, and WHERE TO FIND RESULTS sections above.
Stale documentation is worse than no documentation. When in doubt, mark a section as
"needs review" rather than leaving it incorrect. See docs/AGENT_PROCEDURES.md for the
full procedural guide.
"""

import os
import sys

import numpy as np
import pandas as pd
from dateutil.easter import easter

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = _HERE
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from algo import Algo  # noqa: E402
from data.ensure_cache import ensure_cache  # noqa: E402
from result import AlgoResult  # noqa: E402
from taa_common.metrics import _fmt
from taa_common.metrics import stats_daily_252 as _stats

# Required data (both registered in data/ensure_cache.py: taa_prices.csv
# has a builder; nyse_scheduled_holidays.csv has a MANUAL_STEPS entry
# and fails loudly naming the rebuild step if missing).
ensure_cache("taa_prices.csv")
ensure_cache("nyse_scheduled_holidays.csv")

# Article windows: USO 2006-04-10 -> 2024-08-30; UGA 2008-02-26 -> 2024-08-30.
ARTICLE_END = "2024-08-30"

# Declare-then-use: this strategy self-loads its own CSVs (SELF_LOADING)
# and ignores the runner's price panel. The "csv" entries are files, not
# Yahoo/FMP tickers, so no tickers are declared for the price loader.
DATA_SOURCES = {"csv": ["taa_prices.csv", "nyse_scheduled_holidays.csv"]}

MODE_REGISTRY = {
    "prehol_uso": {
        "label": "Long USO, D-4 to D-1 before holidays (headline)",
        "tickers": {"etf": "USO"},
        "start": "2006-04-10",
    },
    "prehol_uga": {"label": "Long UGA, D-4 to D-1 before holidays", "tickers": {"etf": "UGA"}, "start": "2008-02-26"},
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"PreholcommAlgo": ["prehol_uso", "prehol_uga"]}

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


def _held_on_index(idx):
    """Boolean mask of held days on a trading index + list of (holiday, held days).

    idx MUST be a trading-day index (no weekend/holiday rows): held days
    are the 4 trading days before each holiday (D-4..D-1). Fixed
    2026-11-14 (forensic audit batch 2): callers used to pass the
    taa_prices.csv calendar index, which carries weekend rows, so 24-27%
    of held days were zero-return weekends and 90 of the 166 USO windows
    inside the price data held fewer than 4 real trading days. Holidays
    after the last trading day are skipped (their window is not
    observable in the data).
    """
    held = pd.Series(False, index=idx)
    events = []
    last = idx[-1]
    for h in _holidays():
        if h > last:
            continue  # holiday beyond the data: window not observable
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


def _held_mask(mode):
    """Boolean mask of held days + list of (holiday, held days).

    Held days are computed on the trading-day index (days with a valid
    price in either ETF) and reindexed to the full calendar index so
    downstream alignment with the price panel is unchanged.
    """
    px = _load()
    tdx = px.index[px.notna().any(axis=1)]
    held, events = _held_on_index(tdx)
    return held.reindex(px.index, fill_value=False), events


def compute_mode_returns(mode):
    """Daily strategy returns for one mode (calendar-time series).

    Standalone validation engine: earns the ETF's return on held days
    (D-4..D-1), 0.0 otherwise. The runner path (run_daily_direct)
    reproduces this series exactly via Convention A accounting —
    see tests/test_preholcomm.py.
    """
    cfg = MODE_REGISTRY[mode]
    px = _load()
    rets = px[cfg["tickers"]["etf"]].pct_change(fill_method=None)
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


def _event_stats(rets, events):
    """Per-holiday-window stats: mean, win rate, best/worst window."""
    r = pd.Series(rets)
    ev_rets = []
    for _h, days in events:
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
    """Pre-holiday effect in commodities (Dujava / Quantpedia, 2024).

    SELF_LOADING: loads USO/UGA prices and NYSE holiday dates from
    the repo's own CSVs and ignores the runner's price panel (which
    carries only an SPY placeholder for this strategy).
    """

    SELF_LOADING = True

    @classmethod
    def from_registry(cls, mode: str, **kwargs) -> "PreholcommAlgo":
        """Construct from registry (copies config; never mutates it)."""
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown preholcomm mode: {mode}")
        cfg = MODE_REGISTRY[mode].copy()
        cfg["tickers"] = cfg["tickers"].copy()
        cfg["mode"] = mode
        for k, v in kwargs.items():
            if k in cfg:
                cfg[k] = v
        return cls(config=cfg)

    def __init__(self, config: dict):
        super().__init__()
        self.config = config
        self.mode = config["mode"]
        self.tickers = config["tickers"]
        self.etf = config["tickers"]["etf"]
        self.start = config["start"]

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0) -> AlgoResult:
        """Return AlgoResult with decision-date-aligned B (Convention A).

        Use prices_daily when it contains this mode's ETF. The runner's
        placeholder panel does not, so the local USO/UGA file is the
        fallback. Held days are D-4..D-1 before each holiday; B = 1.0 on
        the DECISION days D-5..D-2 (the trading day before each held day),
        so the runner's single shift(1) makes the position effective on
        the held days. X is the ETF's price relatives. B/X cover the
        mode's own sample (from its start).
        """
        if prices_daily is not None and self.etf in prices_daily.columns and prices_daily[self.etf].notna().any():
            px = prices_daily.sort_index()
        else:
            px = _load()
        series = px[self.etf].loc[self.start :]
        X = (series / series.shift(1)).to_frame(name=self.etf).astype(float)
        # Trading-day index for this ETF (weekend/holiday rows are NaN);
        # held days are computed on it, then reindexed to the full panel
        # index so B aligns with X (weekend B rows earn nothing: X is NaN
        # there and the runner drops those rows).
        tdx = px.index[px[self.etf].notna()]
        held, _events = _held_on_index(tdx)
        held = held.reindex(px.index, fill_value=False).loc[self.start :]
        # B[t] = 1 iff the NEXT trading day is held (shift(-1) moves
        # each held day's weight to the previous trading day = the
        # close at which the position for that held day is decided).
        B = held.shift(-1, fill_value=False).astype(float).to_frame(name=self.etf)
        return AlgoResult(X, B, initial_wealth=initial_wealth)

    def run(self, S=None, n_jobs=1, log_progress=True):
        """Run end-to-end; S (the runner's price panel) is ignored —
        this strategy self-loads its own data (see run_daily_direct)."""
        return super().run(S, n_jobs=n_jobs, log_progress=log_progress)


def main():
    print("=" * 76)
    print("PRE-HOLIDAY EFFECT IN COMMODITIES — Dujava (Quantpedia, 2024)")
    print("Long USO/UGA, D-4 to D-1 before major U.S. holidays.")
    print("Published numbers are IMAGE-ONLY in the article — no numeric")
    print("validation is possible; this build reports its own numbers.")
    print("=" * 76)
    for mode in MODE_REGISTRY:
        cfg = MODE_REGISTRY[mode]
        daily = compute_mode_returns(mode)
        assert daily.notna().all() and ((1 + daily).cumprod() > 0).all(), "degenerate equity!"
        art = daily.loc[:ARTICLE_END]
        art_events = [ev for ev in daily.attrs["events"] if ev[0] <= pd.Timestamp(ARTICLE_END)]
        st_art = _stats(art)
        st_full = _stats(daily)
        ev_art = _event_stats(art, art_events)
        ev_full = _event_stats(daily, daily.attrs["events"])
        print(f"\n--- {mode} — {MODE_REGISTRY[mode]['label']} ---")
        print(f"  holidays traded {daily.attrs['n_events']}")
        print(f"  ARTICLE window ({cfg['start']} to {ARTICLE_END}): N={st_art['n']:5d}d  " + _fmt(st_art))
        print(
            f"    per-window: n={ev_art['n']}  mean {ev_art['mean'] * 100:+.2f}%  "
            f"win {ev_art['win'] * 100:5.1f}%  best {ev_art['best'] * 100:+.2f}%  "
            f"worst {ev_art['worst'] * 100:+.2f}%"
        )
        print(f"  FULL window (to {daily.index[-1].date()}):    N={st_full['n']:5d}d  " + _fmt(st_full))
        print(
            f"    per-window: n={ev_full['n']}  mean {ev_full['mean'] * 100:+.2f}%  "
            f"win {ev_full['win'] * 100:5.1f}%  best {ev_full['best'] * 100:+.2f}%  "
            f"worst {ev_full['worst'] * 100:+.2f}%"
        )
    print("\nDone.")


if __name__ == "__main__":
    main()
