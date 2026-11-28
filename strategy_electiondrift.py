#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Election Drift: short the multi-asset basket on D+1 after U.S. federal elections.

SOURCE:
  - Post: Dujava, C. (Quantpedia, Oct 7, 2026). "Trading the Multi-Asset
    Drift Around U.S. Elections".
  - URL: https://quantpedia.com/trading-the-multi-asset-drift-around-u-s-elections/
  - Saved: docs/literature/web/electiondrift-quantpedia/paper-page.pdf (PDF snapshot, 2026-10-17)
  - Status: RULE REPLICATION on the same event set. We implement the
    post's exact 7-leg basket and D+1 short rule; our sample runs through
    Oct 2026 (the post runs to 2024; no federal election has occurred
    since, so the event set is identical: 13 elections, 9 with full
    7-leg coverage).
  - What we implemented:
      electiondrift        - equal-weight SHORT of the 7-leg basket on
                             D+1 (first trading day after the election),
                             flat (0) otherwise. The post's headline trade.
      electiondrift_d0long - equal-weight LONG of the same basket on D0
                             (election day). Documented in the post as the
                             control arm (1.03% p.a., Sharpe 0.19); the
                             post does not trade it.
      electiondrift_ief    - IEF duration rotation from the same post:
                             short IEF D-4 -> D-1, long IEF D0 -> D+2
                             (0.43% p.a., Sharpe 0.48).
  - The 7 legs (post section 4.1 / 5): three spread legs XLK-SPY, EEM-SPY,
    IYR-SPY (isolate idiosyncratic election beta) plus four outright legs
    HYG, GLD, USO, UDN. Shorting a spread leg = short the sector leg and
    long SPY. Each leg carries 1/7 of the basket notional.
  - Our deviations: (1) Convention A entry: the post trades close-to-close
    (enter D0 close, exit D+1 close); the library encodes the decision at
    the prior close (shift back one) so the runner's B.shift(1) captures
    each leg's FULL close-to-close return, overnight gap included.
    (2) Partial-coverage elections (2000-2006, before HYG/USO/UDN existed)
    are traded with equal weight over the legs that have data, vs the
    post's full-basket table which is 2008-2024 only. (3) Uninvested capital
    earns zero (the post's Sharpe footnote assumes a 0% risk-free rate).
  - Validation: post Table 1 (2008-2024) -- D+1 short (EW): 1.86% p.a.,
    6.08% vol, Sharpe 0.31, MaxDD -4.16%, Calmar 0.45. D0 long (EW):
    1.03%, 5.48%, 0.19, -5.83%. IEF rotation (2002-2024): 0.43%, 0.91%,
    0.48, -2.87%. Per-trade D+1 shorts run +0.13% (tech spread) to
    +1.81% (EM spread). 13 trading days over 26 years; the next event is
    2026-11-03. Ours (same 2008-2024 window, same rule): D+1 short
    0.47% p.a., Sharpe(QP) 0.37, MaxDD -0.59%; D0 long 0.08%/-0.31/
    -0.49%; IEF 0.32%/0.34/-3.29%. Rule, dates and legs are verified to
    the basis point -- our per-leg per-trade means match the post's
    +0.13% tech / +1.81% EM exactly -- but the headline 1.86% p.a. does
    not reproduce under standard annualization (the post's annualization
    is unclear; its -4.16% MaxDD is reproduced exactly only at 7x
    per-leg notional, which overshoots CAGR/vol at 3.11%/6.99%, so we
    keep the standard equal-weight 1/7 reading). PARTIAL VALIDATION:
    rule/dates/legs exact, headline figures not reproduced.

ALGORITHM INTUITION:
  Political uncertainty is bought in advance (VIX rises into the vote) and
  the premium expires the morning after: risk assets sell off together on
  D+1 as the uncertainty premium collapses, while duration recovers. No
  partisan forecast is needed -- the calendar is statutory and the trade
  is a one-day premium-decay harvest every two years. The rest of the
  time capital sits in cash.

WHEN IT WORKS:
  High-uncertainty cycles where the pre-vote premium was large -- the post
  attributes most of the cumulative P&L to 2008, 2016 and 2024. When
  investors overpay for "political flood insurance" into the vote, the D+1
  give-back is systematic across all seven legs.

WHEN IT DOESN'T:
  Low-uncertainty elections where little premium was embedded (the D+1
  move is then noise around zero), and elections whose resolution is
  delayed or contested (the premium does not collapse on schedule). With
  ~1 event every two years, a single contrary print dominates years of
  results -- the strategy is a diversifier sleeve, not a compounder.

PAPER-UNIQUE ITEMS:
  - Event set: all 13 U.S. federal elections 2000-2024 (presidential and
    midterm), verified date-by-date against the post; other even years use
    the statutory rule (Tuesday after the first Monday in November).
    Election dates are known years in advance -- no lookahead.
  - D+1 = first trading day after election day; D0 = election day itself
    (always a Tuesday, always a trading day).
  - Basket legs and inception cutoffs per the post: XLK (1998-12-16), IYR
    (2000-06-12), EEM (2003-04-07), GLD (2004-11-18), USO (2006-04-10),
    UDN (2007-02-20), HYG (2007-04-04); full 7-leg basket live from the
    2008-11-04 election.
  - What distinguishes this file: the ONLY library file trading the
    post-election D+1 drift (strategy_preholiday.py covers the generic
    pre-holiday effect; this is election-specific and multi-asset).

DRAWDOWN ANATOMY (observed, 1998-2026):
  - Episode 1 (electiondrift): peak 2018-11-07, trough 2020-11-04,
    -0.59%, recovered 2022-11-09. Cause: the 2020 D+1 session printed
    -0.59% against the short (contested-election relief rally: the
    tech/EM spread legs and USO all rose on D+1). Mechanism: with one
    trading day every two years, a single contrary print IS the
    drawdown. [observed]
  - Episode 2 (electiondrift_ief): peak 2014-11-05, trough 2016-11-10,
    -3.29%, recovered 2022-11-09. Cause: term premia compressed rather
    than expanded into the 2016 vote, hurting the short-IEF D-4 -> D-1
    leg two cycles running. [observed]
  - Episode 3 (electiondrift_d0long): peak 2000-11-07, trough
    2006-11-07, -1.88%, recovered 2008-11-04. Cause: the thin D0 carry
    bled through the low-uncertainty 2002-2006 cycles (the documented
    control arm, not traded). [observed]
  Lesson: event-driven strategies with ~0.5 events/year have no
  meaningful drawdown "shape" -- risk is single-print binary, and even
  the published -4.16% MaxDD is one bad day, not a regime. Size
  accordingly.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for
    strategy_electiondrift.py -- NOT YET ADDED; this file is new and
    uncommitted, add a row on the next map update)
  - Full library run: data/final_summary_report.csv (after next full run)
  - Strategy-specific: run `python3 strategy_electiondrift.py` (prints
    measured vs published per mode plus per-event D+1 diagnostics)
  - Election dates: module-level ELECTION_DATES below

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

from datetime import date, timedelta

import pandas as pd

from algo import Algo
from data.ensure_cache import ensure_cache
from result import AlgoResult
from taa_common.loaders import read_price_csv

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["EEM", "GLD", "HYG", "IEF", "IYR", "SPY", "UDN", "USO", "XLK"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["taa_prices.csv"],
}

# Paths come from ensure_cache(...) so TAA_DATA_DIR / offline sync is honored.


# ============================================================
# MODE REGISTRY
# ============================================================
ELECTIONDRIFT_MODE_REGISTRY = {
    "electiondrift": {
        "label": "Election D+1 drift: equal-weight SHORT of the 7-leg "
        "multi-asset basket on the first trading day after each "
        "U.S. federal election; flat otherwise",
        "citation": "Dujava (Quantpedia, Oct 2026): D+1 short (EW) 1.86% p.a., Sharpe 0.31, MaxDD -4.16% (2008-2024).",
        "direction": "short",
        "window": "d1",
        "tickers": {
            "tech": "XLK",
            "tech_bench": "SPY",
            "em": "EEM",
            "em_bench": "SPY",
            "re": "IYR",
            "re_bench": "SPY",
            "hy": "HYG",
            "gold": "GLD",
            "oil": "USO",
            "fx": "UDN",
        },
    },
    "electiondrift_d0long": {
        "label": "Election D0 control arm: equal-weight LONG of the 7-leg "
        "basket on election day itself; flat otherwise "
        "(documented, not traded, in the post)",
        "citation": "Dujava (Quantpedia, Oct 2026): D0 long (EW) 1.03% p.a., Sharpe 0.19, MaxDD -5.83% (2008-2024).",
        "direction": "long",
        "window": "d0",
        "tickers": {
            "tech": "XLK",
            "tech_bench": "SPY",
            "em": "EEM",
            "em_bench": "SPY",
            "re": "IYR",
            "re_bench": "SPY",
            "hy": "HYG",
            "gold": "GLD",
            "oil": "USO",
            "fx": "UDN",
        },
    },
    "electiondrift_ief": {
        "label": "Election IEF duration rotation: short IEF D-4 -> D-1, "
        "long IEF D0 -> D+2 around each U.S. federal election; "
        "flat otherwise",
        "citation": "Dujava (Quantpedia, Oct 2026): IEF rotation 0.43% p.a., Sharpe 0.48, MaxDD -2.87% (2002-2024).",
        "direction": "ief_rotation",
        "window": "ief",
        "tickers": {"duration": "IEF", "calendar": "SPY"},  # SPY: trading-day calendar proxy, never held
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"ElectionDrift": ["electiondrift", "electiondrift_d0long", "electiondrift_ief"]}


# ============================================================
# ELECTION CALENDAR
# ============================================================
# The 13 federal elections analyzed in the post, verified date-by-date.
_VERIFIED_ELECTIONS = [
    date(2000, 11, 7),
    date(2002, 11, 5),
    date(2004, 11, 2),
    date(2006, 11, 7),
    date(2008, 11, 4),
    date(2010, 11, 2),
    date(2012, 11, 6),
    date(2014, 11, 4),
    date(2016, 11, 8),
    date(2018, 11, 6),
    date(2020, 11, 3),
    date(2022, 11, 8),
    date(2024, 11, 5),
]

# 7-leg basket: 3 spread legs (long leg / short bench when the basket is
# bought) + 4 outright legs. Leg definitions live in the per-mode
# "tickers" dicts (roles tech/em/re + benches, hy/gold/oil/fx).


def _election_date(year: int) -> date:
    """Statutory U.S. federal election date: Tuesday after the first
    Monday in November."""
    d = date(year, 11, 1)
    first_monday = d + timedelta(days=(7 - d.weekday()) % 7)
    return first_monday + timedelta(days=1)


def election_dates(first_year: int = 1998, last_year: int = 2032):
    """All federal-election dates in range. Verified dates are asserted
    against the statutory rule; the rule covers years outside 2000-2024
    (e.g. the post's next event, 2026-11-03)."""
    for v in _VERIFIED_ELECTIONS:
        assert _election_date(v.year) == v, f"rule mismatch on {v}"
    return [_election_date(y) for y in range(first_year, last_year + 1) if y % 2 == 0]


ELECTION_DATES = [pd.Timestamp(d) for d in election_dates()]


# ============================================================
# DATA
# ============================================================
_px_cache = {}


def _load_prices(cols):
    key = tuple(sorted(cols))
    if key in _px_cache:
        return _px_cache[key]
    px = read_price_csv(ensure_cache("taa_prices.csv"), list(cols))
    _px_cache[key] = px
    return px


# ============================================================
# STRATEGY
# ============================================================
class ElectionDrift(Algo):
    """Post-election D+1 drift: short the multi-asset basket on the first
    trading day after each U.S. federal election."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "ElectionDrift":
        key = mode.lower()
        if key not in ELECTIONDRIFT_MODE_REGISTRY:
            raise ValueError(f"Unknown ElectionDrift mode: {key}")
        cfg = ELECTIONDRIFT_MODE_REGISTRY[key].copy()
        tickers = kwargs.pop("tickers", cfg.pop("tickers"))
        return ElectionDrift(mode=key, tickers=tickers, **cfg, **kwargs)

    def __init__(self, mode="electiondrift", direction="short", window="d1", tickers=None, **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        self.direction = direction
        self.window = window
        t = dict(tickers) if tickers is not None else dict(ELECTIONDRIFT_MODE_REGISTRY[mode]["tickers"])
        self.tickers = t
        # Spread legs: (long leg, benchmark) pairs, from the roles.
        self.spread_legs = (
            [(t["tech"], t["tech_bench"]), (t["em"], t["em_bench"]), (t["re"], t["re_bench"])] if "tech" in t else []
        )
        self.outright_legs = [t[k] for k in ("hy", "gold", "oil", "fx") if k in t]
        self.duration = t.get("duration")
        self.calendar = t.get("calendar", t.get("tech_bench"))

    def _needed_tickers(self):
        if self.window == "ief":
            return sorted({self.duration, self.calendar})
        out = {self.calendar}
        for a, b in self.spread_legs:
            out |= {a, b}
        out |= set(self.outright_legs)
        return sorted(out)

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0) -> AlgoResult:
        cols = self._needed_tickers()
        px = _load_prices(cols) if prices_daily is None else prices_daily[cols]
        tdays = px.index[px[self.calendar].notna()]
        tset = set(tdays)

        X_d = px[cols].pct_change(fill_method=None).add(1.0).fillna(1.0)
        B = pd.DataFrame(0.0, index=px.index, columns=cols)

        n_events = 0
        for D0 in ELECTION_DATES:
            if D0 not in tset:
                continue
            pos = tdays.get_loc(D0)
            if self.window == "d1":
                # D+1 short: basket earns the close-to-close D0 -> D+1
                # return, i.e. the X row of the first trading day after D0.
                if pos + 1 >= len(tdays):
                    continue
                d1 = tdays[pos + 1]
                self._apply_basket(B, px, D0, d1, sign=-1.0 if self.direction == "short" else 1.0)
                n_events += 1
            elif self.window == "d0":
                self._apply_basket(B, px, tdays[pos - 1], D0, sign=1.0)
                n_events += 1
            elif self.window == "ief":
                if pos - 4 < 0 or pos + 2 >= len(tdays):
                    continue
                # short duration leg over X-days D-4..D-1
                for k in range(1, 5):
                    B.loc[tdays[pos - k], self.duration] = -1.0
                # long duration leg over X-days D0..D+2
                for k in range(0, 3):
                    B.loc[tdays[pos + k], self.duration] = 1.0
                n_events += 1

        # Convention A (library standard): B[t] is the target decided at
        # close t; the runner holds it from t+1 via B.shift(1). The code
        # above marks the holding X-days directly, so shift back one: the
        # decision for X-day T is encoded at close T-1. (Same pattern as
        # strategy_preholiday.py: marking holding days directly without
        # this shift would make the runner hold T+1 and miss the window.)
        B = B.shift(-1, fill_value=0.0)
        res = AlgoResult(X_d, B, initial_wealth=initial_wealth)
        res.mode = self.mode
        res.n_events = n_events
        res.event_frac = float((B.abs().sum(axis=1) > 1e-12).mean())
        return res

    def _apply_basket(self, B, px, d_prev, d_day, sign):
        """Write one event's basket weights onto the X-day d_day.

        sign=+1 buys each leg (spread leg = long sector / short bench);
        sign=-1 shorts each leg. Legs without valid prices on both
        d_prev and d_day are skipped (PIT); the basket notional is
        split equally over the available legs."""
        legs = []
        for a, b in self.spread_legs:
            if (
                pd.notna(px.loc[d_day, a])
                and pd.notna(px.loc[d_prev, a])
                and pd.notna(px.loc[d_day, b])
                and pd.notna(px.loc[d_prev, b])
            ):
                legs.append(("spread", a, b))
        for t in self.outright_legs:
            if pd.notna(px.loc[d_day, t]) and pd.notna(px.loc[d_prev, t]):
                legs.append(("outright", t, None))
        if not legs:
            return
        w = 1.0 / len(legs)
        for kind, a, b in legs:
            if kind == "spread":
                B.loc[d_day, a] += sign * w
                B.loc[d_day, b] -= sign * w
            else:
                # outright leg: short the ETF when the basket is short
                B.loc[d_day, a] += sign * w

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_daily_direct()


from taa_common.metrics import qp_sharpe as _qp_sharpe


def main():
    from utils_plotting import compute_stats

    print("=" * 72)
    print("ELECTION DRIFT -- vs Dujava (Quantpedia, Oct 2026)")
    print("Published (2008-2024): D+1 short 1.86% / Sharpe 0.31 / MaxDD -4.16%")
    print("                     D0 long  1.03% / Sharpe 0.19 / MaxDD -5.83%")
    print("                     IEF rot  0.43% / Sharpe 0.48 / MaxDD -2.87%")
    print("=" * 72)
    for mode in ELECTIONDRIFT_MODE_REGISTRY:
        algo = ElectionDrift.from_registry(mode)
        res = algo.run_daily_direct()
        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1)
        eq = (1.0 + rets).cumprod()
        # validation window matching the post's Table 1
        eq_v = eq.loc["2008-11-04":"2024-12-31"]
        rets_v = rets.loc[eq_v.index]
        s = compute_stats(eq_v)
        ev_days = int((res.B.shift(1).abs().sum(axis=1).loc[eq_v.index] > 1e-12).sum())
        print(f"  {mode:22s} [{eq_v.index[0].date()} -> {eq_v.index[-1].date()}]")
        print(
            f"    measured: CAGR {s['CAGR']:6.2%}  Sharpe(lib) "
            f"{s['Sharpe']:5.2f}  Sharpe(QP) {_qp_sharpe(rets_v):5.2f}  "
            f"MaxDD {s['MaxDD']:7.2%}  events {res.n_events}  "
            f"event-days {ev_days}"
        )
        if mode == "electiondrift":
            # per-event D+1 basket returns (post: +0.13% tech .. +1.81% EM
            # per leg per trade)
            ev = rets[(res.B.shift(1).abs().sum(axis=1) > 1e-12)]
            ev = ev.loc["2008-11-04":"2024-12-31"]
            print(f"    per-event D+1 basket returns (n={len(ev)}): " + ", ".join(f"{x:+.2%}" for x in ev.values))
    print()


if __name__ == "__main__":
    main()
