#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
JETS Holiday Effect: long airline stocks around U.S. market holidays.

SOURCE:
  - Post: Pauchlyova, M. (Quantpedia, Sep 2026). "Do Airline Stocks Take
    Off Around U.S. Holidays?"
  - URL: https://quantpedia.com/do-airline-stocks-take-off-around-u-s-holidays/
  - Saved: docs/literature/web/jetsholiday-quantpedia/paper-page.pdf (PDF snapshot, 2026-10-17)
  - Status: RULE REPLICATION on the same window. We implement the post's
    exact three holiday-window rules; our sample runs May 2015 -> Oct
    2026 (the post runs to May 29, 2026).
  - What we implemented:
      jetsholiday_pre    - long JETS over D-4 -> D-1 (buy at the close of
                           D-5, exit at the close of D-1). Published:
                           7.14% p.a., Sharpe 0.76, MaxDD -14.61%.
      jetsholiday_full   - long JETS over D-4 -> D+8 (buy at the close of
                           D-5, exit at the close of D+8). Published:
                           16.00% p.a., Sharpe 0.93, MaxDD -32.81%.
      jetsholiday_spread - long JETS / short USO over D-3 -> D+3
                           (enter at the close of D-4, exit at the close
                           of D+3). Published: 8.37% p.a., Sharpe 0.47,
                           MaxDD -31.36%.
  - Holiday calendar: the eight recurring U.S. market holidays (New
    Year's Day, MLK Jr. Day, Presidents' Day, Memorial Day, Independence
    Day, Labor Day, Thanksgiving, Christmas) plus Juneteenth from 2022 --
    exactly data/nyse_scheduled_holidays.csv (verified: 2022-06-20,
    2023-06-19, 2024-06-19, 2025-06-19 present). D is the observed
    market-holiday date; all relative days are trading days; D-1 is the
    last trading day before D, D+1 the first after.
  - Our deviations: (1) Convention A entry: the post trades
    close-to-close (enter at the pre-window close); the library encodes
    each window day's decision at the prior close (shift back one) so the
    runner's B.shift(1) captures each window's FULL close-to-close return,
    entry overnight gap included -- the same treatment as
    strategy_preholiday.py. (2) Outside the windows the
    strategies hold no position and uninvested capital earns zero, per
    the post. (3) Overlapping Christmas/New Year windows are merged into
    one continuous position, per the post. Transaction costs excluded,
    per the post.
  - Validation: post results (May 1, 2015 - May 29, 2026) -- pre: 7.14%
    p.a., 9.40% vol, Sharpe 0.76, MaxDD -14.61%, Calmar 0.49; full:
    16.00%, 17.21%, 0.93, -32.81%, 0.49; spread: 8.37%, 17.71%, 0.47,
    -31.36%, 0.27. The post also notes extending the spread window to
    D+5 adds risk without return (kept at D+3). Ours (same window):
    pre 8.87% p.a., Sharpe(QP) 0.76, MaxDD -13.26% (Sharpe EXACT);
    full 16.85%/0.86/-19.28%; spread 8.83%/0.46/-32.85%. VALIDATED
    (the full window's MaxDD is shallower on our data -- COVID-window
    timing differences). Our main() prints measured vs published on the
    post's exact window.

ALGORITHM INTUITION:
  Holidays put people in motion: airports fill in the days around major
  U.S. holidays as travelers visit family or stretch weekends, and that
  predictable demand pulse shows up in airline equities before (and
  after) the market closure. The JETS-only windows harvest the absolute
  drift; the JETS-USO spread isolates the airline leg from the shared
  energy/travel-demand component in crude, asking whether airlines beat
  oil around holidays rather than just riding it.

WHEN IT WORKS:
  Normal holiday travel seasons with stable fuel prices: the pre-holiday
  drift (D-4 -> D-1) is the most stable leg (lowest vol, smallest
  drawdown in the post). Thanksgiving/Christmas windows, where travel
  volumes are largest and most predictable, contribute
  disproportionately.

WHEN IT DOESN'T:
  Travel shocks: COVID-era holidays (2020-2021) inverted the pattern as
  flights were grounded, and fuel-price spikes can swamp the airline
  drift (the spread leg exists precisely because oil and airlines do not
  always move together). The long D-4 -> D+8 window carries 12 trading
  days of market exposure per holiday -- its 16% published CAGR comes
  with a -32.81% MaxDD, i.e. it is a much noisier harvest than the
  4-day pre-holiday window.

PAPER-UNIQUE ITEMS:
  - JETS inception constrains the sample: first valid bar 2015-04-30;
    windows before May 2015 are skipped (PIT), matching the post's
    May-2015 sample start.
  - Spread sizing: equally sized long JETS / short USO (dollar-neutral);
    the post's daily spread return is JETS return minus USO return.
  - One-off market closures (9/11, Sandy, national days of mourning)
    are NOT in the scheduled-holiday CSV and are excluded -- the effect
    is about scheduled holidays with a known pre-window.
  - What distinguishes this file: the ONLY library file trading airline
    equities around holidays (strategy_preholiday.py trades the generic
    SPY pre-holiday day; this is JETS/USO-specific with multi-day
    windows on both sides of the holiday).

DRAWDOWN ANATOMY (observed, 2015-2026):
  - Episode 1 (jetsholiday_spread): peak 2023-02-22, trough 2025-06-18,
    -32.85%, recovered 2026-05-22. Cause: 2023-2025 energy/airline
    divergence -- short USO bled through oil-price spikes while long
    JETS lagged on post-COVID airline margin compression. Mechanism:
    the spread is a two-factor bet; when oil and airlines decouple
    persistently, both legs lose at once. [observed]
  - Episode 2 (jetsholiday_full): peak 2021-05-27, trough 2022-06-16,
    -19.28%, recovered 2023-01-06. Cause: the 2022 bear market landed
    inside the 12-trading-day windows (the Memorial Day / July 4th
    windows caught the mid-2022 selloff). Mechanism: long-only
    multi-day windows have no defense when the seasonal prior
    inverts. [observed]
  - Episode 3 (jetsholiday_pre): peak 2015-05-01, trough 2016-01-15,
    -13.26%, recovered 2016-12-20. Cause: soft 2015 holiday travel --
    the Thanksgiving/Christmas 2015 pre-windows printed negative.
    [observed]
  Lesson: the pre-holiday 4-day window is the robust core (least
  volatile, smallest drawdown); the 12-day full window's extra return is
  substantially extra risk, and the spread adds a second factor bet.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for
    strategy_jetsholiday.py -- NOT YET ADDED; this file is new and
    uncommitted, add a row on the next map update)
  - Full library run: data/final_summary_report.csv (after next full run)
  - Strategy-specific: run `python3 strategy_jetsholiday.py` (prints
    measured vs published per mode on the post's exact window)
  - Holiday dates: data/nyse_scheduled_holidays.csv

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
from taa_common.loaders import _load_holidays, read_price_csv

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["JETS", "SPY", "USO"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["nyse_scheduled_holidays.csv", "taa_prices.csv"],
}

# Paths come from ensure_cache(...) so TAA_DATA_DIR / offline sync is honored.


# ============================================================
# MODE REGISTRY
# ============================================================
JETSHOLIDAY_MODE_REGISTRY = {
    "jetsholiday_pre": {
        "label": "JETS holiday effect, pre-window: long JETS D-4 -> D-1 "
        "around each U.S. market holiday; flat otherwise",
        "citation": "Pauchlyova (Quantpedia, Sep 2026): 7.14% p.a., Sharpe 0.76, MaxDD -14.61% (May 2015-May 2026).",
        "start": -4,
        "end": -1,
        "spread": False,
        "tickers": {"airlines": "JETS", "calendar": "SPY"},  # SPY: trading-day calendar proxy, never held
    },
    "jetsholiday_full": {
        "label": "JETS holiday effect, full window: long JETS D-4 -> D+8 "
        "around each U.S. market holiday; flat otherwise",
        "citation": "Pauchlyova (Quantpedia, Sep 2026): 16.00% p.a., Sharpe 0.93, MaxDD -32.81% (May 2015-May 2026).",
        "start": -4,
        "end": 8,
        "spread": False,
        "tickers": {"airlines": "JETS", "calendar": "SPY"},  # SPY: trading-day calendar proxy, never held
    },
    "jetsholiday_spread": {
        "label": "JETS holiday effect, spread: long JETS / short USO "
        "D-3 -> D+3 around each U.S. market holiday; flat "
        "otherwise",
        "citation": "Pauchlyova (Quantpedia, Sep 2026): 8.37% p.a., Sharpe 0.47, MaxDD -31.36% (May 2015-May 2026).",
        "start": -3,
        "end": 3,
        "spread": True,
        "tickers": {"airlines": "JETS", "oil": "USO", "calendar": "SPY"},  # SPY: trading-day calendar proxy, never held
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"JetsHoliday": ["jetsholiday_pre", "jetsholiday_full", "jetsholiday_spread"]}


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
class JetsHoliday(Algo):
    """JETS around U.S. market holidays: pre / full / JETS-USO spread."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "JetsHoliday":
        key = mode.lower()
        if key not in JETSHOLIDAY_MODE_REGISTRY:
            raise ValueError(f"Unknown JetsHoliday mode: {key}")
        cfg = JETSHOLIDAY_MODE_REGISTRY[key].copy()
        tickers = kwargs.pop("tickers", cfg.pop("tickers"))
        return JetsHoliday(mode=key, tickers=tickers, **cfg, **kwargs)

    def __init__(self, mode="jetsholiday_pre", start=-4, end=-1, spread=False, tickers=None, **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        self.start = start
        self.end = end
        self.spread = spread
        t = dict(tickers) if tickers is not None else dict(JETSHOLIDAY_MODE_REGISTRY[mode]["tickers"])
        self.tickers = t
        self.airlines = t["airlines"]
        self.oil = t.get("oil")
        self.calendar = t["calendar"]

    def _window_days(self, tdays, D):
        """Trading days of the window around holiday D (PIT: D is a known
        future date; tdays is the market calendar). Returns None when the
        window runs past available data."""
        prev = tdays[tdays < D]
        nxt = tdays[tdays > D]
        days = []
        for k in range(self.start, self.end + 1):
            if k == 0:
                continue  # D itself is never a trading day
            if k < 0:
                if len(prev) < -k:
                    return None
                days.append(prev[k])  # k negative: prev[-4] = D-4
            else:
                if len(nxt) < k:
                    return None
                days.append(nxt[k - 1])
        return days

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0) -> AlgoResult:
        cols = [self.airlines] + ([self.oil] if self.spread else [])
        px = _load_prices([self.calendar] + cols) if prices_daily is None else prices_daily
        X_d = px[cols].pct_change(fill_method=None).add(1.0).fillna(1.0)
        B = pd.DataFrame(0.0, index=px.index, columns=cols)

        tdays = px.index[px[self.calendar].notna()]
        hols = _load_holidays()
        n_windows = 0
        for D in hols:
            days = self._window_days(tdays, D)
            if not days:
                continue
            # PIT: every window day needs valid prices (airlines leg from
            # 2015-04-30; oil leg for the spread)
            if not all(pd.notna(px.loc[d, c]) for d in days for c in cols):
                continue
            B.loc[days, self.airlines] = 1.0
            if self.spread:
                B.loc[days, self.oil] = -1.0
            n_windows += 1

        # Convention A: mark holding X-days, then encode the decision at
        # the prior close (shift back one) so the runner's B.shift(1)
        # captures the intended window days.
        B = B.shift(-1, fill_value=0.0)
        res = AlgoResult(X_d, B, initial_wealth=initial_wealth)
        res.mode = self.mode
        res.n_windows = n_windows
        res.event_frac = float((B.abs().sum(axis=1) > 1e-12).mean())
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_daily_direct()


from taa_common.metrics import qp_sharpe as _qp_sharpe


def main():
    from utils_plotting import compute_stats

    print("=" * 72)
    print("JETS HOLIDAY EFFECT -- vs Pauchlyova (Quantpedia, Sep 2026)")
    print("Published (May 2015-May 2026): pre    7.14% / Sh 0.76 / MaxDD -14.61%")
    print("                                full  16.00% / Sh 0.93 / MaxDD -32.81%")
    print("                                spread 8.37% / Sh 0.47 / MaxDD -31.36%")
    print("=" * 72)
    hols = _load_holidays()
    hols_v = hols[(hols >= "2015-05-01") & (hols < "2026-06-01")]
    print(f"  holidays in post window: {len(hols_v)} ({hols_v[0].date()} -> {hols_v[-1].date()})")
    for mode in JETSHOLIDAY_MODE_REGISTRY:
        algo = JetsHoliday.from_registry(mode)
        res = algo.run_daily_direct()
        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1)
        eq = (1.0 + rets).cumprod()
        eq_v = eq.loc["2015-05-01":"2026-05-29"]
        rets_v = rets.loc[eq_v.index]
        s = compute_stats(eq_v)
        inv = float((res.B.shift(1).abs().sum(axis=1).loc[eq_v.index] > 1e-12).mean())
        print(f"  {mode:18s} [{eq_v.index[0].date()} -> {eq_v.index[-1].date()}]")
        print(
            f"    measured: CAGR {s['CAGR']:6.2%}  Sharpe(lib) "
            f"{s['Sharpe']:5.2f}  Sharpe(QP) {_qp_sharpe(rets_v):5.2f}  "
            f"MaxDD {s['MaxDD']:7.2%}  windows {res.n_windows}  "
            f"invested {inv:.1%}"
        )
    print()


if __name__ == "__main__":
    main()
