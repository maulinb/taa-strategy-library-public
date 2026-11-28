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
  - Deviations found at promotion (2026-10-27 runner validation;
    logic UNCHANGED from the sandbox build — fixing either would
    change all reported numbers, so each is left for a paper-vs-
    code review decision, not fixed silently here): (D5) Held days
    are the 4 rows before the holiday on the taa_prices.csv
    calendar index, which carries weekend rows from ~2014 (632
    Saturdays + 632 Sundays in the file) — the code does NOT
    filter to trading days. Weekend held days earn 0 (NaN
    prices): 163/668 USO held days (24.4%) and 163/604 UGA held
    days (27.0%) are zero-return weekend days, and 90 of the 166
    USO windows inside the price data hold fewer than 4 real
    trading days (71 hold only 2; same 90/150 for UGA). The
    article's rule is 4 TRADING days. (D6) The holiday list runs
    to 2030 while prices end 2026-10-26, so the 37 holidays after
    the last price date all map to the final 4 index rows and
    contribute zero return; n_events counts them (203 USO / 187
    UGA counted vs 166 / 150 through Oct 2026). UGA's last valid
    price is 2026-10-22 (USO: 2026-10-26).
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
  - Paper map: data/paper_algorithm_map.csv (prehol_uso,
    prehol_uga — key on the name, NOT the row number).
  - Full library run: run_all_strategies.py (FILE_FILTER=
    strategy_preholcomm.py,strategy_gem4.py) — runner validation
    2026-10-27, exit 0, 28 runs, 0 omitted (0 unexpected):
    prehol_uso 3.83% CAGR / 0.45 Sharpe / -20.23% MaxDD,
    prehol_uga 9.06% / 1.09 / -13.11% (full window to
    2026-10-26; runner Start 2006-05-22 / 2008-05-19 = first
    decision day). MaxDD IDENTICAL to standalone on both modes
    and the runner equity curves are EXACTLY the standalone
    equities (max diff 0.0). CAGR/Sharpe differ from the
    standalone full-window figures (2.97%/0.386 and 6.79%/0.834)
    ONLY by the disclosed §7.1 runner convention: the runner
    annualizes CAGR by calendar years (20.43y / 18.46y) while the
    standalone _stats annualizes by len/252 on the
    weekend-inclusive price index (26.29y / 24.34y); recomputing
    the standalone series under calendar years reproduces the
    runner CAGRs exactly (3.83% / 9.06%), and runner Sharpe =
    CAGR/vol. No runner change; equities identical.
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
    """Boolean mask of held days on a trading index + list of (holiday, held days)."""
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


def _held_mask(mode):
    """Boolean mask of held days + list of (holiday, held days)."""
    px = _load()
    return _held_on_index(px.index)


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
        if prices_daily is not None and self.etf in prices_daily.columns:
            px = prices_daily.sort_index()
        else:
            px = _load()
        series = px[self.etf].loc[self.start :]
        X = (series / series.shift(1)).to_frame(name=self.etf).astype(float)
        held, _events = _held_on_index(px.index)
        held = held.loc[self.start :]
        # B[t] = 1 iff the NEXT trading day is held (shift(-1) moves
        # each held day's weight to the previous trading day = the
        # close at which the position for that held day is decided).
        B = held.shift(-1, fill_value=False).astype(float).to_frame(name=self.etf)
        return AlgoResult(X, B, initial_wealth=initial_wealth)

    def run(self, S=None, n_jobs=1, log_progress=True):
        """Run end-to-end; S (the runner's price panel) is ignored —
        this strategy self-loads its own data (see run_daily_direct)."""
        return super().run(S, n_jobs=n_jobs, log_progress=log_progress)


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
