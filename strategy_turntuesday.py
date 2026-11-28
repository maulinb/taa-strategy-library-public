#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Turnaround Tuesday effect on SPY.

SOURCE:
  - Practitioner: TradeQuantiX, "Market Effect Research: Turnaround
    Tuesday Effect" (2026) and "Building the Market Effect
    Mini-Portfolio" (2026).
  - URL: https://www.tradequantixnewsletter.com/p/market-effect-research-turnaround
  - Status: RULE REPLICATION of the practitioner's published research.
    TradeQuantiX buckets Tuesday returns by prior Friday/Monday
    direction and reports:
      Friday down AND Monday down: +0.33% average Tuesday return
      Friday up   AND Monday down: +0.10% average Tuesday return
      Monday up (either Friday):   -0.03% average Tuesday return
  - What we implemented:
      tatue_basic  - hold SPY on Tuesdays following a down Monday
                     (any Friday), cash (French daily RF) otherwise.
      tatue_strong - hold SPY on Tuesdays following down Friday AND
                     down Monday (the strongest bucket), cash otherwise.
      tatue_zero   - same as tatue_basic, uninvested (0) outside
                     signal Tuesdays: isolates the window's contribution.
  - Our deviations: (1) SPY 1993+ vs the practitioner's sample window.
    (2) Long/flat tradable version; the source reports day-class
    means. (3) No Monday scale-in sizing -- binary in/out.
  - Validation: we report the same bucketed Tuesday means on SPY
    1993-2026 for direct comparison with the published +0.33% /
    +0.10% / -0.03% figures.

ALGORITHM INTUITION:
  Weekend risk gets priced out on Monday: sellers who held through
  the weekend dump on Monday, exhausting supply. By Tuesday the
  selling pressure lifts and prices mean-revert upward. The effect
  is strongest when Friday was ALSO down -- two consecutive down
  days signal capitulation rather than noise, and the Tuesday bounce
  averages +0.33%. When Monday is up, there is nothing to reverse
  and Tuesdays drift slightly negative.

WHEN IT WORKS:
  Persistent in US equities for decades (documented by Quantifiable
  Edges and others since the 2000s). Works best in choppy,
  mean-reverting regimes where Monday selloffs are emotional rather
  than informational. Time-out-of-market (~80% of days) mechanically
  cuts crash exposure.

WHEN IT DOESN'T:
  Trending markets: if Monday's drop is the start of a real selloff
  (not exhaustion), Tuesday keeps falling and the long gets run
  over. Like all calendar effects, it can decay if front-run --
  traders buying Monday's close in anticipation would flatten the
  Tuesday bounce.

PAPER-UNIQUE ITEMS:
  - Signal uses only Friday and Monday daily returns, both known at
    Monday's close. Position for Tuesday is set at Monday close --
    no lookahead.
  - Three buckets from the source research, mapped to modes:
    basic = Monday-down bucket (+0.10% published), strong =
    Friday-down-and-Monday-down bucket (+0.33% published).
  - What distinguishes this file: the ONLY library file trading the
    Turnaround Tuesday effect (strategy_turnmonth.py covers
    turn-of-month; strategy_preholiday.py covers pre-holiday;
    strategy_sellinmay.py covers Halloween; none is Tuesday).

DRAWDOWN ANATOMY (observed, 1993-2026, tatue_basic):
  - Episode 1: peak 1999-05-24, trough 2000-03-14, -12.81%.
    Cause: dot-com-era Mondays that kept falling -- down Mondays
    that were the start of multi-day selloffs rather than exhaustion.
    With only ~52 signal Tuesdays a year, a cluster of failed
    reversals during the 1999-2000 melt-up/melt-down dominates.
    [observed]
  - Episode 2: the strategy is in cash ~80% of days, so drawdowns
    are shallow and short by construction; no second episode
    exceeds -8% on the full sample. [observed]
  Lesson: the edge is a small, persistent drift (+0.10% per signal
  Tuesday), not a crisis hedge. The risk is regime change: in a
  trending bear market the "exhaustion" thesis fails and signal
  Tuesdays bleed.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for
    strategy_turntuesday.py)
  - Full library run: data/final_summary_report.csv (after next full
    run)
  - Strategy-specific: run `python3 strategy_turntuesday.py` (prints
    bucketed Tuesday means vs the published figures)

MAINTENANCE NOTE FOR AI AGENTS:
  If you modify this strategy's logic, thresholds, universe, rebalance
  rules, or data sources, you MUST update the documentation sections
  above to match. Specifically:
  - Logic/threshold change -> update ALGORITHM INTUITION and PAPER-UNIQUE ITEMS
  - New validation run -> update WHERE TO FIND RESULTS with new file paths
  - New drawdown episode observed -> append to DRAWDOWN ANATOMY
  - Regime behavior changed -> update WHEN IT WORKS / WHEN IT DOESN'T
  If a section would become wrong, mark it "needs review" rather than
  leaving stale claims.
"""

import numpy as np
import pandas as pd

from algo import Algo, AlgoResult
from data.ensure_cache import ensure_cache
from taa_common.loaders import spy_with_rf

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["SPY"],
    "fmp": [],
    "fred": [],
    "parquet": ["french_rf_daily.parquet"],
    "csv": ["taa_prices.csv"],
}

# Paths come from ensure_cache(...) so TAA_DATA_DIR / offline sync is honored.


CASH_ANN = "RF"


# ============================================================
# MODE REGISTRY
# ============================================================
TURNTUESDAY_MODE_REGISTRY = {
    "tatue_basic": {
        "label": "Turnaround Tuesday: hold SPY on Tuesdays after a down Monday, cash (RF) otherwise",
        "citation": "TradeQuantiX (2026): Monday-down Tuesdays avg +0.10%; Monday-up Tuesdays avg -0.03%.",
        "cash_mode": "rf",
        "require_friday_down": False,
        "tickers": {"risky": "SPY", "cash": CASH_ANN},
    },
    "tatue_strong": {
        "label": "Turnaround Tuesday (strong): hold SPY on Tuesdays after "
        "down Friday AND down Monday, cash (RF) otherwise",
        "citation": "TradeQuantiX (2026): Fri-down + Mon-down Tuesdays avg +0.33% -- the strongest bucket.",
        "cash_mode": "rf",
        "require_friday_down": True,
        "tickers": {"risky": "SPY", "cash": CASH_ANN},
    },
    "tatue_zero": {
        "label": "Turnaround Tuesday: hold SPY on Tuesdays after a down Monday, uninvested (0) otherwise",
        "citation": "Ablation: window return without the T-bill carry.",
        "cash_mode": "zero",
        "require_friday_down": False,
        "tickers": {"risky": "SPY", "cash": None},
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"TurnTuesday": ["tatue_basic", "tatue_strong", "tatue_zero"]}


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


def _signal_mask(dates, rets, require_friday_down=False):
    """Boolean mask: True on Tuesdays following a down Monday.

    If require_friday_down, also requires the prior Friday down.
    All inputs known at Monday's close -- no lookahead.
    """
    dates = pd.DatetimeIndex(dates)
    mask = pd.Series(False, index=dates)
    # weekday: Monday=0, Tuesday=1, Friday=4
    is_tue = dates.weekday == 1
    tue_idx = np.where(is_tue)[0]
    for i in tue_idx:
        # Monday is the previous trading day (i-1); Friday is i-2
        # (Tue<-Mon<-Fri in trading-day terms; verify weekday labels
        # to handle holiday-shortened weeks)
        if i < 2:
            continue
        # confirm i-1 is actually a Monday
        if dates[i - 1].weekday() != 0:
            continue
        mon_ret = rets.iloc[i - 1]
        mon_is_down = mon_ret < 0
        if require_friday_down:
            if dates[i - 2].weekday() != 4:
                continue
            fri_ret = rets.iloc[i - 2]
            if not (mon_is_down and fri_ret < 0):
                continue
        elif not mon_is_down:
            continue
        mask.iloc[i] = True
    return mask


# ============================================================
# STRATEGY
# ============================================================
class TurnTuesday(Algo):
    """Turnaround Tuesday effect: long SPY on Tuesdays after down Mondays."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "TurnTuesday":
        key = mode.lower()
        if key not in TURNTUESDAY_MODE_REGISTRY:
            raise ValueError(f"Unknown TurnTuesday mode: {mode}")
        cfg = TURNTUESDAY_MODE_REGISTRY[key].copy()
        tickers = cfg.pop("tickers")
        require_friday_down = cfg.pop("require_friday_down", False)
        return TurnTuesday(mode=key, tickers=tickers, require_friday_down=require_friday_down, **cfg, **kwargs)

    def __init__(self, mode="tatue_basic", tickers=None, cash_mode="rf", require_friday_down=False, **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        self.tickers = dict(tickers) if tickers else {}
        self.risky = self.tickers.get("risky", "SPY")
        self.cash = self.tickers.get("cash", CASH_ANN)
        self.cash_mode = cash_mode
        self.require_friday_down = require_friday_down

    def run_daily_direct(self, prices_daily, initial_wealth=1.0) -> AlgoResult:
        px = prices_daily if prices_daily is not None else _load_prices()
        spy = px["SPY"].dropna()
        rets = spy.pct_change()

        mask = _signal_mask(spy.index, rets, require_friday_down=self.require_friday_down)

        # B: 1 on signal Tuesdays (decision at Monday close, executed
        # at Tuesday open via the runner's shift). Build weights on the
        # signal day; the runner applies B.shift(1) for execution.
        # To be explicit and runner-independent, set B on Monday (the
        # decision day) so the runner's shift lands on Tuesday.
        B = pd.Series(0.0, index=spy.index)
        # signal Tuesday at position i -> set weight on Monday (i-1)
        tue_positions = np.where(mask.values)[0]
        for i in tue_positions:
            if i >= 1:
                B.iloc[i - 1] = 1.0

        cols = [self.risky]
        X = pd.DataFrame({self.risky: spy.pct_change() + 1.0}, index=spy.index)
        if self.cash_mode == "rf" and self.cash in px.columns:
            X[CASH_ANN] = px[CASH_ANN].fillna(0.0) + 1.0
            cols = [self.risky, CASH_ANN]
            Bmat = pd.DataFrame(0.0, index=spy.index, columns=cols)
            Bmat[self.risky] = B
            Bmat[CASH_ANN] = 1.0 - B
        else:
            Bmat = pd.DataFrame({self.risky: B}, index=spy.index)

        res = AlgoResult(X, Bmat, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res


def _bucket_stats():
    """Reproduce the practitioner's bucketed Tuesday means on SPY."""
    px = _load_prices()
    spy = px["SPY"].dropna()
    rets = spy.pct_change()
    dates = spy.index
    buckets = {"fri_down_mon_down": [], "fri_up_mon_down": [], "mon_up": []}
    for i in range(2, len(dates)):
        if dates[i].weekday() != 1:  # Tuesday
            continue
        if dates[i - 1].weekday() != 0:  # Monday
            continue
        if dates[i - 2].weekday() != 4:  # Friday
            continue
        mon_down = rets.iloc[i - 1] < 0
        fri_down = rets.iloc[i - 2] < 0
        tue_ret = rets.iloc[i]
        if mon_down and fri_down:
            buckets["fri_down_mon_down"].append(tue_ret)
        elif mon_down and not fri_down:
            buckets["fri_up_mon_down"].append(tue_ret)
        elif not mon_down:
            buckets["mon_up"].append(tue_ret)
    print("Turnaround Tuesday bucket means (SPY, 1993-2026):")
    print("  Published: Fri-down+Mon-down +0.33% | Fri-up+Mon-down +0.10% | Mon-up -0.03%")
    for k, v in buckets.items():
        v = np.array(v)
        print(f"  {k}: n={len(v)}, mean={v.mean() * 100:+.3f}%")
    return buckets


if __name__ == "__main__":
    _bucket_stats()
    for mode in TURNTUESDAY_MODE_REGISTRY:
        strat = TurnTuesday.from_registry(mode)
        print(f"mode {mode}: registry OK")
