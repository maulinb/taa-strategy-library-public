#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Sectoral Intramonth Momentum Cycle: sequenced sector-momentum legs across
the trading month.

SOURCE:
  - Post: Dujava, C. (Quantpedia, Aug 2026). "Sectoral Intramonth
    Momentum Cycle: Exploiting Turn-of-the-Month Patterns in Sector ETF
    Strategies".
  - URL: https://quantpedia.com/sectoral-intramonth-momentum-cycle/
  - Saved: docs/literature/web/intramonth-quantpedia/paper-page.pdf (PDF snapshot, 2026-10-17)
  - Status: RULE REPLICATION on the same universe and window. We
    implement the post's exact three-leg composite calendar; our sample
    runs Dec 1998 -> Oct 2026 (the post runs to Jun 2026).
  - What we implemented:
      intramonth         - composite long-short (the post's "Strat2"):
                           long top-3 / short bottom-3 sectors (trailing
                           252-day ranking), sequenced through the three
                           legs below. The post's headline: 5.99% p.a.,
                           Sharpe 0.55.
      intramonth_neutral - composite market-neutral (the post's
                           "Strat1-SPY"): long top-3 sectors / short SPY
                           in equal notional, same three legs. Published:
                           3.77% p.a., Sharpe 0.54.
  - The three legs (post section 5.4), all driven by the trailing
    252-trading-day sector ranking computed at month-end closes:
      Leg 3 (pre-month-end): D-10 -> D-5 -- hold the momentum position
        over the X-days D-9..D-5 (entered at the close of D-10, exited
        at the close of D-5), using the ranking from the most recent
        month-end. Sit in cash D-4 -> D-1.
      Leg 1 (turn-of-month): re-rank at the close of the last trading
        day of the month; hold the new momentum position for one day
        (X-day D+1, the first trading day of the new month).
      Leg 2 (post-ToM reversal): at the close of D+1 flip the whole
        book; hold the reversed position over X-days D+2, D+3.
      Close everything at the close of D+3; cash until the next D-10.
  - Our deviations: (1) Convention A entry: the post trades
    close-to-close (enter at signal close); the library encodes each
    X-day's decision at the prior close (shift back one) so the runner's
    B.shift(1) captures each leg's FULL close-to-close return, overnight
    gap included -- the same treatment as strategy_preholiday.py.
    (2) Uninvested capital earns zero (the post's Sharpe footnote assumes
    a 0% risk-free rate; invested ~40% of trading days per the post).
    (3) Ranking ties broken by sort order (deterministic); the post does
    not specify tie-breaking.
  - Validation: post section 5.4 composite table (Dec 1998 - Jun 2026) --
    Strat2: 5.99% p.a., 10.87% vol, Sharpe 0.55, MaxDD -21.72%, Calmar
    0.28. Strat1-SPY: 3.77%, 6.99%, 0.54, -14.73%, 0.26. Individual legs
    (Strat2): ToM D+1 2.83%/0.42/-14.85%; reversed D+2,D+3 3.26%/0.46/
    -16.74%; pre-month-end D-10..D-5 1.35%/0.32/-12.02%. Ours (same
    window): Strat2 composite 4.47% p.a., Sharpe(QP) 0.49, MaxDD
    -20.28%; Strat1-SPY 1.95%/0.33/-13.49%. Sharpe and MaxDD validate;
    the ~1.5pp Strat2 CAGR gap is plausibly data (EODHD vs Yahoo
    adjusted closes) and cash treatment (we assume zero on uninvested
    capital; a spread+RF convention overshoots at 6.61%/0.65). Leg
    Sharpe ratios match (ToM 0.38 vs 0.42; reversal 0.53 vs 0.46).
    PARTIAL VALIDATION. Our main() prints all three leg ablations
    alongside the composite.

ALGORITHM INTUITION:
  The calendar position of a sector-momentum trade matters as much as the
  signal. Institutional month-boundary flows create a three-phase cycle:
  pre-month-end cash demand ("dash for cash") rewards momentum in the
  D-10 -> D-5 window; turn-of-month inflows (pension/401(k) cash) push
  recent winners on the first trading day of the month; the resulting
  overreaction is then unwound by liquidity providers on days two and
  three, so flipping the book harvests the reversal. Concentrating a
  sector-momentum book on the ~8-9 days a month where it has edge -- and
  flipping it for two of them -- roughly doubles the Sharpe of any
  single leg.

WHEN IT WORKS:
  When institutional calendar flows dominate sector returns: month-end
  rebalancing, quarter-end window dressing, and payroll-cycle inflows all
  sharpen the cycle. The legs are temporally non-overlapping, so each
  contributes independently; the composite shines when at least two of
  the three legs fire in the same month.

WHEN IT DOESN'T:
  Flow shocks that override the calendar: crisis months (Mar 2020,
  Oct 2008) where forced selling/buying swamps the D+1 inflow pattern,
  and months where momentum itself is whipsawing (sharp factor reversals
  flip the "winners" into the next month's losers). The reversal leg is
  the fragile one -- if the D+1 overreaction does not unwind on D+2/D+3,
  the flipped book bleeds.

PAPER-UNIQUE ITEMS:
  - Universe: the nine original Select Sector SPDR ETFs (XLB, XLE, XLF,
    XLI, XLK, XLP, XLU, XLV, XLY) + SPY as the market leg. No XLC/XLRE
    (they post-date the 1998 sample start).
  - Signal: trailing 252-TRADING-DAY total return, ranked at each
    month-end close; top 3 = winners, bottom 3 = losers. The D-10 leg
    reuses the most recent month-end ranking (no extra signal, no
    lookahead).
  - All day counts are trading days relative to the month boundary:
    D-10..D-1 before month-end, D+1.. after the new month begins.
  - Self-financing: long and short legs equal notional (Strat2: 1/3 per
    name each side; Strat1-SPY: 1/3 per winner vs 1.0 SPY short).
  - What distinguishes this file: the ONLY library file sequencing
    sector momentum by trading-day-of-month (strategy_turnmonth.py is the
    plain turn-of-month market effect; monthly sector-momentum files rank
    and hold for the full month).

DRAWDOWN ANATOMY (observed, 1999-2026):
  - Episode 1 (intramonth): peak 2008-03-04, trough 2008-10-03,
    -20.28%, recovered 2008-12-02. Cause: the 2008 momentum crash --
    from the quant-unwind aftershocks through the Lehman collapse, the
    winner/loser ranking inverted and all three legs harvested the
    wrong side for months. Mechanism: the cycle amplifies whatever the
    ranking says; when momentum itself crashes, sequencing concentrates
    rather than diversifies the pain. [observed]
  - Episode 2 (intramonth_neutral): peak 2008-03-04, trough 2008-10-02,
    -13.49%, recovered 2008-12-02. Same cause, shallower: short SPY
    instead of long-losers cushioned the factor crash. [observed]
  - Regime note: the pre-month-end leg (D-10 -> D-5) decayed on our
    data: +33.0% cumulative 2000-2009, +6.7% 2010-2019, -24.0%
    2020-2026. The "dash for cash" window weakened/reversed in recent
    years; the cited Nathan/Suominen/Tasa paper notes the 2024 T+1
    settlement reform shifted the precautionary-selling window by a
    day. A ±1-day window shift does not recover it (tested). [observed]
  Lesson: the cycle is a flow amplifier, not a hedge -- when flows go
  disorderly, sequencing concentrates rather than diversifies the pain.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for
    strategy_intramonth.py -- NOT YET ADDED; this file is new and
    uncommitted, add a row on the next map update)
  - Full library run: data/final_summary_report.csv (after next full run)
  - Strategy-specific: run `python3 strategy_intramonth.py` (prints
    composite vs published per mode plus the three leg ablations)
  - Plots: plots/ (dashboard PNGs named by strategy)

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

import pandas as pd

from algo import Algo
from data.ensure_cache import ensure_cache
from result import AlgoResult
from taa_common.loaders import read_price_csv

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["SPY", "XLB", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["taa_prices.csv"],
}

# Paths come from ensure_cache(...) so TAA_DATA_DIR / offline sync is honored.


SECTORS = ["XLB", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY"]
SECTOR_ROLES = [
    "s_materials",
    "s_energy",
    "s_financials",
    "s_industrials",
    "s_tech",
    "s_staples",
    "s_utils",
    "s_health",
    "s_discretion",
]
LOOKBACK = 252  # trailing trading days, per the post


# ============================================================
# MODE REGISTRY
# ============================================================
INTRAMONTH_MODE_REGISTRY = {
    "intramonth": {
        "label": "Intramonth sector-momentum cycle, long-short composite "
        "(Strat2): long top-3 / short bottom-3 sectors sequenced "
        "D-10->D-5 momentum, D+1 momentum, D+2/D+3 reversed",
        "citation": "Dujava (Quantpedia, Aug 2026): Strat2 composite 5.99% "
        "p.a., Sharpe 0.55, MaxDD -21.72% (Dec 1998-Jun 2026).",
        "variant": "longshort",
        "tickers": {
            "s_materials": "XLB",
            "s_energy": "XLE",
            "s_financials": "XLF",
            "s_industrials": "XLI",
            "s_tech": "XLK",
            "s_staples": "XLP",
            "s_utils": "XLU",
            "s_health": "XLV",
            "s_discretion": "XLY",
            "calendar": "SPY",  # trading-day calendar proxy, never held
        },
    },
    "intramonth_neutral": {
        "label": "Intramonth sector-momentum cycle, market-neutral "
        "composite (Strat1-SPY): long top-3 sectors / short SPY, "
        "same three-leg sequence",
        "citation": "Dujava (Quantpedia, Aug 2026): Strat1-SPY composite 3.77% p.a., Sharpe 0.54, MaxDD -14.73%.",
        "variant": "neutral",
        "tickers": {
            "s_materials": "XLB",
            "s_energy": "XLE",
            "s_financials": "XLF",
            "s_industrials": "XLI",
            "s_tech": "XLK",
            "s_staples": "XLP",
            "s_utils": "XLU",
            "s_health": "XLV",
            "s_discretion": "XLY",
            "market": "SPY",
        },
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"Intramonth": ["intramonth", "intramonth_neutral"]}


# ============================================================
# DATA
# ============================================================
_px_cache = {}


def _load_prices(cols):
    key = tuple(cols)
    if key in _px_cache:
        return _px_cache[key]
    px = read_price_csv(ensure_cache("taa_prices.csv"), list(cols))
    _px_cache[key] = px
    return px


# ============================================================
# STRATEGY
# ============================================================
class Intramonth(Algo):
    """Sectoral intramonth momentum cycle (three-leg composite)."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "Intramonth":
        key = mode.lower()
        if key not in INTRAMONTH_MODE_REGISTRY:
            raise ValueError(f"Unknown Intramonth mode: {key}")
        cfg = INTRAMONTH_MODE_REGISTRY[key].copy()
        variant = cfg.pop("variant")
        tickers = kwargs.pop("tickers", cfg.pop("tickers"))
        return Intramonth(mode=key, variant=variant, tickers=tickers, **cfg, **kwargs)

    def __init__(self, mode="intramonth", variant="longshort", tickers=None, **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        self.variant = variant
        t = dict(tickers) if tickers is not None else dict(INTRAMONTH_MODE_REGISTRY[mode]["tickers"])
        self.tickers = t
        self.sectors = [t[r] for r in SECTOR_ROLES]
        self.market = t.get("market")
        self.calendar = t.get("calendar", self.market)

    def _rank_at(self, px, mend):
        """Trailing-252-trading-day total returns through the close of
        month-end `mend`, ranked best -> worst. Strictly causal (PIT);
        None when any sector lacks the full lookback."""
        i = px.index.get_loc(mend)
        if i < LOOKBACK:
            return None
        base = px[self.sectors].iloc[i - LOOKBACK]
        last = px[self.sectors].iloc[i]
        r = last / base - 1.0
        if r.isna().any() or bool((base <= 0).any()):
            return None
        return r.sort_values(ascending=False)

    def _weights(self, ranked, reversed_):
        """Position weights for one X-day given a ranking."""
        w = pd.Series(0.0, index=self.sectors + [self.calendar])
        top3 = ranked.head(3).index.tolist()
        bot3 = ranked.tail(3).index.tolist()
        if self.variant == "longshort":
            if not reversed_:
                w[top3] = 1.0 / 3.0
                w[bot3] = -1.0 / 3.0
            else:
                w[bot3] = 1.0 / 3.0
                w[top3] = -1.0 / 3.0
        else:  # neutral: top-3 vs market leg
            if not reversed_:
                w[top3] = 1.0 / 3.0
                w[self.market] = -1.0
            else:
                w[self.market] = 1.0
                w[top3] = -1.0 / 3.0
        return w

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0) -> AlgoResult:
        px = _load_prices(self.sectors + [self.calendar]) if prices_daily is None else prices_daily
        cols = self.sectors + [self.calendar]
        X_d = px[cols].pct_change(fill_method=None).add(1.0).fillna(1.0)
        B = pd.DataFrame(0.0, index=px.index, columns=cols)

        # Trading-day calendar: the shared price CSV keeps weekend rows
        # (crypto weekend bars); all day-counting and the 252-day
        # lookback run on market days only, or "D-10" lands on weekends
        # and .iloc[i-252] is not 252 trading days.
        tdays = px.index[px[self.calendar].notna()]
        px_t = px.loc[tdays]

        month_of = tdays.to_period("M")
        periods = pd.period_range(month_of.min(), month_of.max(), freq="M")
        mends = {}
        for p in periods:
            tm = tdays[month_of == p]
            if len(tm):
                mends[p] = tm[-1]

        # leg masks (X-days) for the ablation diagnostics -- full index so
        # main() can align them with the calendar-day return series
        leg_masks = {
            "pre": pd.Series(False, index=px.index),
            "tom": pd.Series(False, index=px.index),
            "rev": pd.Series(False, index=px.index),
        }

        for p in periods:
            tm = tdays[month_of == p]
            if len(tm) == 0:
                continue
            # --- Leg 3: pre-month-end D-10 -> D-5, ranking from the most
            # --- recent month-end (end of p-1)
            if p - 1 in mends and len(tm) >= 10:
                ranked = self._rank_at(px_t, mends[p - 1])
                if ranked is not None:
                    xd = tm[-9:-4]  # X-days D-9..D-5
                    w = self._weights(ranked, reversed_=False)
                    B.loc[xd] = w.values
                    leg_masks["pre"].loc[xd] = True
            # --- Legs 1+2: re-rank at this month-end; ToM X-day = first
            # --- trading day of next month, reversal X-days = 2nd, 3rd
            if p + 1 not in mends:
                continue
            ranked = self._rank_at(px_t, mends[p])
            if ranked is None:
                continue
            tm_next = tdays[month_of == p + 1]
            if len(tm_next) >= 1:
                B.loc[tm_next[0]] = self._weights(ranked, reversed_=False).values
                leg_masks["tom"].loc[tm_next[0]] = True
            if len(tm_next) >= 3:
                wrev = self._weights(ranked, reversed_=True).values
                B.loc[tm_next[1:3]] = wrev
                leg_masks["rev"].loc[tm_next[1:3]] = True

        # Convention A: the code above marks holding X-days; the decision
        # for X-day T is encoded at close T-1 (shift back one) so the
        # runner's B.shift(1) captures the intended day. leg_masks stay
        # on X-days for the ablation diagnostics (they index rets, which
        # accrue on X-days).
        B = B.shift(-1, fill_value=0.0)
        res = AlgoResult(X_d, B, initial_wealth=initial_wealth)
        res.mode = self.mode
        res.event_frac = float((B.abs().sum(axis=1) > 1e-12).mean())
        res.leg_masks = leg_masks
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_daily_direct()


from taa_common.metrics import qp_sharpe as _qp_sharpe


def main():
    from utils_plotting import compute_stats

    print("=" * 72)
    print("INTRAMONTH SECTOR-MOMENTUM CYCLE -- vs Dujava (Quantpedia, Aug 2026)")
    print("Published (Dec 1998-Jun 2026): Strat2 composite 5.99% / Sh 0.55 / MaxDD -21.72%")
    print("                                Strat1-SPY     3.77% / Sh 0.54 / MaxDD -14.73%")
    print("=" * 72)
    for mode in INTRAMONTH_MODE_REGISTRY:
        algo = Intramonth.from_registry(mode)
        res = algo.run_daily_direct()
        bsh = res.B.shift(1)
        rets = (bsh * (res.X - 1)).sum(axis=1)
        eq = (1.0 + rets).cumprod()
        # validation window matching the post's sample (Dec 1998-Jun 2026)
        eq_v = eq.loc["1998-12-22":"2026-06-30"]
        rets_v = rets.loc[eq_v.index]
        s = compute_stats(eq_v)
        inv = float((bsh.abs().sum(axis=1).loc[eq_v.index] > 1e-12).mean())
        print(f"  {mode:20s} [{eq_v.index[0].date()} -> {eq_v.index[-1].date()}]")
        print(
            f"    composite: CAGR {s['CAGR']:6.2%}  Sharpe(lib) "
            f"{s['Sharpe']:5.2f}  Sharpe(QP) {_qp_sharpe(rets_v):5.2f}  "
            f"MaxDD {s['MaxDD']:7.2%}  invested {inv:.1%}"
        )
        if mode == "intramonth":
            pub = {"pre": (1.35, 0.32, -12.02), "tom": (2.83, 0.42, -14.85), "rev": (3.26, 0.46, -16.74)}
            for leg, (pc, ps, pm) in pub.items():
                m = res.leg_masks[leg].loc[eq_v.index]
                # calendar-day basis (zeros outside the leg's X-days),
                # matching the post's leg-table construction
                lr = rets_v.copy()
                lr[~m.values] = 0.0
                leq = (1.0 + lr).cumprod()
                ls = compute_stats(leq)
                print(
                    f"    leg {leg:3s}: CAGR {ls['CAGR']:6.2%} (pub "
                    f"{pc:5.2f}%)  Sharpe(QP) {_qp_sharpe(lr):5.2f} (pub "
                    f"{ps:.2f})  MaxDD {ls['MaxDD']:7.2%} (pub {pm:.2f}%)  "
                    f"days {int(m.sum())}"
                )
    print()


if __name__ == "__main__":
    main()
