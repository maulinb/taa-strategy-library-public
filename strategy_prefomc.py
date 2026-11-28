#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Lucca & Moench (2015) pre-FOMC announcement drift.

SOURCE:
  - Paper: Lucca, D. O. & Moench, E. (2015). "The Pre-FOMC Announcement
    Drift." Journal of Finance 70(1), 329-371.
  - URL: https://doi.org/10.1111/jofi.12196 (NBER draft:
    http://conference.nber.org/confer/2012/APf12/Lucca_Moench.pdf)
  - Status: RULE ADAPTATION (timing). The paper measures the drift on
    intraday data: +49bp on average in the 24h before scheduled FOMC
    announcements (2pm day-before -> 2pm announcement day), t-stat > 4.5,
    131 observations 1994-2011, accounting for ~80% of the equity premium
    in the sample. We do not have intraday data, so we trade the
    close-to-close proxy: hold SPY during the announcement day (buy at
    the prior close, sell at the announcement-day close). This adds the
    post-announcement afternoon (2pm->4pm) and drops the 2pm->4pm slice
    of the day before -- a disclosed deviation, and the standard
    adaptation in the literature (e.g. returnandrisk.com replication).
  - What we implemented:
      prefomc          - hold SPY during scheduled-announcement days
                         only (buy close T-1, sell close T); cash else.
      prefomc_wide     - hold SPY during T-1 AND T (buy close T-2, sell
                         close T); cash else. Captures the full run-up
                         into the announcement at the cost of an extra
                         day of market exposure.
  - Our deviations: (1) close-to-close proxy for the 2pm->2pm window
    (above). (2) SPY instead of the SPX cash index (tracks it).
    (3) Cash accrues the French daily risk-free rate (covers 1994+;
    BIL starts 2007).
  - Validation: paper's 49bp/event (t>4.5) on 1994-2011. We report mean
    event-day return in bps and its t-stat on 1994-2011 (in-sample
    overlap) AND 1994-2026 (extended), plus the fraction of SPY's
    cumulative return accruing on event days. Follow-up literature
    (e.g. Boguth et al. 2019; Hu et al. 2022) finds the drift
    attenuated post-2011 and concentrated in press-conference meetings
    -- we report the post-2011 subwindow straight.

ALGORITHM INTUITION:
  Scheduled FOMC announcements resolve macro-policy uncertainty, and
  investors demand (and earn) a premium for holding equities into that
  resolution. The drift accrues BEFORE the announcement -- by the time
  the statement drops at 2pm, most of the premium is already in the
  price. The strategy rents the market only for the hours when that
  premium is paid, sitting in cash the other ~97% of trading days.

WHEN IT WORKS:
  When the drift regime is intact -- the paper's 1994-2011 sample, and
  any sub-period where pre-announcement buying pressure persists. The
  time-out-of-market construction also mechanically dodges most crash
  days (2008, 2020), since the strategy is invested only ~8 days/year.

WHEN IT DOESN'T:
  If the anomaly has been arbitraged away -- the post-2011 literature
  finds a much weaker drift, and our 2012-2026 subwindow is the honest
  test. Also fails (by construction) in raging bull markets: earning
  the drift on 8 days while missing the other 244 means trailing
  buy-and-hold by roughly the equity premium minus the harvested drift.
  Event-day gap risk: occasionally the announcement-day return is
  sharply negative (e.g. hawkish surprises).

PAPER-UNIQUE ITEMS:
  - Scheduled announcements only (8/year), from data/fomc_dates.csv:
    263 scheduled announcements 1994-02-04 -> 2026-09-16, built from
    the returnandrisk scrape of federalreserve.gov (1994-2015) and the
    MIT-licensed drecompounds/fomc-diff statement dataset (2016-2026);
    the two sources agree exactly on their 2016-2018 overlap.
  - Inter-meeting/unscheduled announcements are EXCLUDED (the paper's
    result is for scheduled meetings).
  - What distinguishes this file: the ONLY library file trading FOMC
    announcement drift (grep 'fomc' across strategy_*.py: no other hits).

DRAWDOWN ANATOMY (observed, 1993-2026):
  - Episode 1 (prefomc): peak 2022-09-20, trough 2022-12-14, -4.19%,
    recovered 2023-12-13. Cause: a cluster of hawkish-surprise FOMC
    days in the 2022 hiking cycle (Sep/Dec 2022 announcements sold
    off). Mechanism: the strategy is always long into the
    announcement -- hawkish surprises hit the full position.
    [observed]
  - Episode 2 (prefomc_wide): peak 2001-12-07, trough 2002-12-09,
    -10.41%, recovered 2004-10-20. Cause: the wider window held
    through the 2002 dot-com unwind's FOMC days; the extra T-1 day of
    exposure doubled the pain vs the narrow mode. [observed]
  Lesson: drawdowns are tiny in absolute terms (invested ~3-6% of
  days) -- the strategy's risk is opportunity cost vs buy-and-hold,
  not capital loss. The 2022 episode shows the one true risk: being
  long into a hawkish surprise.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for
    strategy_prefomc.py -- has our result vs the source's claimed
    result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window; after next full run)
  - Strategy-specific: run `python3 strategy_prefomc.py` (prints
    event-day diagnostics vs the paper's 49bp/event)
  - Event dates: data/fomc_dates.csv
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

import numpy as np
import pandas as pd

from algo import Algo
from data.ensure_cache import ensure_cache
from result import AlgoResult
from taa_common.loaders import spy_with_rf

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["SPY"],
    "fmp": [],
    "fred": [],
    "parquet": ["french_rf_daily.parquet"],
    "csv": ["fomc_dates.csv", "taa_prices.csv"],
}

# Paths come from ensure_cache(...) so TAA_DATA_DIR / offline sync is honored.


CASH_ANN = "RF"


# ============================================================
# MODE REGISTRY
# ============================================================
PREFOMC_MODE_REGISTRY = {
    "prefomc": {
        "label": "Pre-FOMC drift: hold SPY on scheduled announcement days "
        "only (buy close T-1, sell close T), cash otherwise",
        "window": "annc_day",
        "citation": "Lucca & Moench (2015), JF: +49bp in the 24h before scheduled FOMC announcements, 1994-2011.",
        "tickers": {"risky": "SPY", "cash": CASH_ANN},
    },
    "prefomc_wide": {
        "label": "Pre-FOMC drift, wide: hold SPY on T-1 and T (buy close T-2, sell close T), cash otherwise",
        "window": "preday_and_annc",
        "citation": "Wider-window variant: captures the full run-up into the announcement.",
        "tickers": {"risky": "SPY", "cash": CASH_ANN},
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"PreFOMC": ["prefomc", "prefomc_wide"]}


# ============================================================
# DATA
# ============================================================
_px_cache = {}


def _load_prices():
    if "px" in _px_cache:
        return _px_cache["px"]
    px = spy_with_rf(ensure_cache("taa_prices.csv"), ensure_cache("french_rf_daily.parquet"), CASH_ANN)
    _px_cache["px"] = px
    return px


def _load_fomc_dates():
    d = pd.read_csv(ensure_cache("fomc_dates.csv"), parse_dates=["announcement_date"])
    return pd.DatetimeIndex(d["announcement_date"].values)


def _event_day_mask(dates, window):
    """Boolean mask: True on trading days the strategy holds SPY.

    Announcement day T is the scheduled FOMC date. 'annc_day' holds
    during T (entered at close T-1); 'preday_and_annc' holds during
    T-1 and T. Calendar-known in advance -- no lookahead.
    """
    fomc = _load_fomc_dates()
    dates = pd.DatetimeIndex(dates)
    pos = pd.Series(0.0, index=dates)
    loc = dates.get_indexer(fomc)
    loc = loc[loc >= 0]  # announcement dates on trading days
    if window == "annc_day":
        pos.iloc[loc] = 1.0
    else:
        pos.iloc[loc] = 1.0
        prev = loc - 1
        prev = prev[prev >= 0]
        pos.iloc[prev] = 1.0
    return pos


# ============================================================
# STRATEGY
# ============================================================
class PreFOMC(Algo):
    """Pre-FOMC announcement drift (close-to-close adaptation)."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "PreFOMC":
        key = mode.lower()
        if key not in PREFOMC_MODE_REGISTRY:
            raise ValueError(f"Unknown PreFOMC mode: {mode}")
        cfg = PREFOMC_MODE_REGISTRY[key].copy()
        tickers = cfg.pop("tickers")
        return PreFOMC(mode=key, tickers=tickers, **cfg, **kwargs)

    def __init__(self, mode="prefomc", tickers=None, window="annc_day", **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        self.tickers = dict(tickers) if tickers else {}
        self.risky = self.tickers.get("risky", "SPY")
        self.cash = self.tickers.get("cash", CASH_ANN)
        self.window = window

    def run_daily_direct(self, prices_daily, initial_wealth=1.0) -> AlgoResult:
        px = prices_daily[[self.risky]].dropna()
        close = px[self.risky]
        hold = _event_day_mask(close.index, self.window)
        # Convention A (library standard): B[t] is the target decided at
        # close t; the runner holds it from t+1 via B.shift(1). The
        # calendar is known in advance, so the decision to hold during
        # event day T is encoded at close T-1 (hold shifted back one).
        # (Marking the holding days directly would make the runner hold
        #  T+1 and miss the event window.)
        dec = hold.shift(-1).fillna(0.0)
        close.index[0]
        X_d = pd.DataFrame(index=close.index)
        X_d[self.risky] = close.pct_change(fill_method=None).add(1.0).fillna(1.0)
        if CASH_ANN in prices_daily.columns:
            rf = prices_daily[CASH_ANN].reindex(close.index).fillna(0.0)
        else:
            rf = _load_prices()[CASH_ANN].reindex(close.index).fillna(0.0)
        X_d[self.cash] = 1.0 + rf
        B = pd.DataFrame(0.0, index=close.index, columns=[self.risky, self.cash])
        B[self.risky] = dec.values
        B[self.cash] = 1.0 - dec.values
        res = AlgoResult(X_d, B, initial_wealth=initial_wealth)
        res.mode = self.mode
        res.event_frac = float(hold.mean())
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_daily_direct(_load_prices())


def _diagnostics():
    """Paper's test: mean return on scheduled-announcement windows."""
    px = _load_prices()
    close = px["SPY"].dropna()
    r = close.pct_change(fill_method=None)
    out = {}
    for window, name in [("annc_day", "prefomc"), ("preday_and_annc", "prefomc_wide")]:
        hold = _event_day_mask(r.index, window)
        re = r[hold.values == 1].dropna()
        ro = r[hold.values == 0].dropna()
        # t-stat of event mean vs 0 (paper: t > 4.5 on 131 obs)
        t = re.mean() / re.std() * np.sqrt(len(re)) if len(re) > 1 else np.nan
        lr = np.log1p(r.fillna(0))
        frac = lr[hold.values == 1].sum() / lr.sum()
        sub = {}
        for a, b in [("1994-2011", ("1994-01-01", "2011-12-31")), ("2012-2026", ("2012-01-01", "2027-01-01"))]:
            m = (re.index >= b[0]) & (re.index < b[1])
            rs = re[m]
            ts = rs.mean() / rs.std() * np.sqrt(len(rs)) if len(rs) > 1 else np.nan
            sub[a] = {"n": int(m.sum()), "mean_bps": float(rs.mean() * 1e4), "t": float(ts)}
        out[name] = {
            "n": len(re),
            "mean_bps": float(re.mean() * 1e4),
            "t": float(t),
            "frac_days": float(hold.mean()),
            "frac_cumret": float(frac),
            "sub": sub,
            "other_bps": float(ro.mean() * 1e4),
        }
    return out


def main():
    from utils_plotting import compute_stats

    print("=" * 72)
    print("PRE-FOMC ANNOUNCEMENT DRIFT -- vs Lucca & Moench (2015)")
    print("Paper: +49bp/event in 24h pre-announcement (2pm->2pm), t>4.5,")
    print("1994-2011, ~80% of the equity premium. Ours: close-to-close proxy.")
    print("=" * 72)
    diag = _diagnostics()
    for name, d in diag.items():
        print(
            f"  {name}: {d['n']} events, {d['frac_days']:.2%} of days | "
            f"mean event return {d['mean_bps']:.1f}bps (t={d['t']:.2f}) vs "
            f"other days {d['other_bps']:.1f}bps | "
            f"fraction of SPY cum. log-return on event days: "
            f"{d['frac_cumret']:.1%}",
            flush=True,
        )
        for sub, s in d["sub"].items():
            print(f"    {sub}: n={s['n']} mean {s['mean_bps']:.1f}bps (t={s['t']:.2f})", flush=True)
    print()
    px = _load_prices()
    for mode in PREFOMC_MODE_REGISTRY:
        algo = PreFOMC.from_registry(mode)
        res = algo.run_daily_direct(px)
        # Runner-convention equity (B[t] = decision at close t, held from
        # t+1) — captures the event day, matching the documented rule.
        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        s = compute_stats((1.0 + rets).cumprod())
        print(
            f"  {mode:14s} {res.equity.index[0].date()} -> "
            f"{res.equity.index[-1].date()}  CAGR {s['CAGR']:6.2%}  "
            f"Sharpe {s['Sharpe']:5.2f}  MaxDD {s['MaxDD']:7.2%}  "
            f"invested {res.event_frac:.2%}",
            flush=True,
        )


if __name__ == "__main__":
    main()
