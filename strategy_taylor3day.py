#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
George Douglass Taylor three-day trading cycle ("The Taylor Trading
Technique", 1950).

SOURCE:
  - George Douglass Taylor, "The Taylor Trading Technique" (1950),
    the "Book Method". Taylor was a CBOT grain trader.
  - URL: https://www.smbtraining.com/blog/the-taylor-rhythm (method
    summary); http://tradersmastermind.com/taylor-trading-technique/
    (cycle rules); Linda Raschke's slide deck on the method:
    https://www.slideshare.net/slideshow/linda-bradford-raschke-the-taylor-trading-techniqueppt/262013129
  - Status: LABELED RECONSTRUCTION. Taylor's book is notoriously
    difficult ("one of the most poorly written documents in the
    English language" -- SMB Training) and his method is
    discretionary tape-reading, not a mechanical system. There is no
    published backtest to replicate. We implement the mechanical core
    of the 3-day cycle as described by Raschke and others:
      Buy Day:      after a decline, buy the weakness (low first,
                    rally into the close) -- go long.
      Sell Day:     sell the rally above the Buy Day's high -- take
                    profit.
      Sell Short Day: short the failed rally -- go short, expecting
                    a return to the Buy Day low area.
    Our mechanical triggers:
      Buy Day trigger:  3-day decline (close_t < close_{t-3}) -> long
                        at open_{t+1}, hold 1 day.
      Sell Day:         the session after a Buy Day -> exit at the
                        open (take profit into strength).
      Sell Short trigger: 2-day rally after a Buy Day -- the Buy
                        Day closed up AND the following Sell Day
                        closed up; short at open of the third day
                        (Sell Short Day), cover at close. Fixed Nov
                        2026: the code previously shorted on the Sell
                        Day itself after a 1-day rally (buy day close
                        > trigger-day close), contradicting Raschke's
                        three-consecutive-day-types taxonomy and the
                        docstring; variant B (strict 2-day rally) now
                        implemented. Cost of the correction: longshort
                        3.06% -> 2.30% CAGR (see Validation).
      Borrow costs: NOT modeled. Short leg holds 1 day per trade
                        (~471 1-day shorts on 1993-2026); at
                        general-collateral borrow ~0.3-0.5%/yr the drag
                        is ~0.02pp/yr -- immaterial, labeled here.
  - What we implemented:
      taylor_long       - Buy-Day longs only; flat otherwise.
      taylor_longshort  - full cycle: Buy-Day longs, Sell-Short-Day
                          shorts.
  - Our deviations: (1) mechanical triggers replace Taylor's tape
    reading (disclosed -- the book has no mechanical spec). (2) SPY
    instead of grains. (3) No "penetration"/objective-level
    projections (Taylor's downside/upside objectives from prior
    high/low/close) -- we trade at the open, not at levels.
    (4) Fixed 1-day holds, not Taylor's discretionary exits.
  - Validation: no published figures exist (discretionary method).
    We report trade stats and cycle-day hit rates -- the honest test
    is whether the 3-day rhythm has any predictive content on SPY.
    Ours (1993->2026, runner convention): taylor_long 3.35%/0.46/-15.42%,
    taylor_longshort 2.30%/0.29/-25.70% (1552 longs, 471 shorts).
    FIX Nov 2026: Sell-Short trigger corrected to variant B (strict
    2-day rally, short on day 3) per Raschke's cycle taxonomy; the
    1-day-rally rule it replaced gave 3.06%/0.35/-20.81% -- the
    correction lowers the longshort CAGR by 0.76pp, as the source
    requires (Oct 29 paper-results rule: fix code toward the source
    even when numbers fall).
    FIX Oct 12 2026: B converted to Convention A (decision-date weights;
    was holdings). The holdings B made the runner's blanket B.shift(1)
    misalign the intraday (open-to-close) X by a day — the runner recorded
    0.51%/0.07/-32.21% garbage while main() showed 3.35%. After the fix
    both agree at 3.35%/0.46/-15.42%.

ALGORITHM INTUITION:
  Taylor believed large operators ("smart money") needed 3 days to
  complete their buying and selling: day 1 they drive price down to
  accumulate (Buy Day), day 2 they mark it up and distribute (Sell
  Day), day 3 the rally fails and they press shorts (Sell Short
  Day). The cycle is a footprint of institutional accumulation and
  distribution. Trading with the expected day-type means you're on
  the same side as the smart money instead of being their exit
  liquidity.

WHEN IT WORKS:
  In rhythmic, two-sided markets where 3-5 day swings dominate --
  Taylor's "trading ranges have the most mechanical accumulation and
  distribution rhythm". Range-bound chop with clear 3-day swings is
  the ideal environment.

WHEN IT DOESN'T:
  In strong trends, Taylor himself noted "an extra day or two" gets
  inserted -- the cycle stretches and the mechanical version fights
  the trend (buying every 3-day dip in a waterfall decline, shorting
  every 2-day rally in a melt-up). Also fails when the market's
  rhythm isn't 3 days (it often isn't).

PAPER-UNIQUE ITEMS:
  - The 3-day cycle is the entire organizing principle -- no other
    library file uses Taylor's Buy/Sell/Sell-Short day taxonomy
    (grep 'taylor' across strategy_*.py: no other hits).
  - Buy Day trigger requires a 3-day decline (not 1 day) -- Taylor's
    "after 1-5 days of decline" with 3 as the anchor.
  - Sell Short Day only after a Buy Day + rally (the cycle must
    complete in order -- no naked shorts without the preceding
    buy-day structure).
  - Positions are always 1-day holds: the cycle is a daily rhythm
    method, not a position-trading method.

DRAWDOWN ANATOMY (observed, 1993-2026):
  - Episode 1 (taylor_long): peak 2000-12-14, trough 2001-10-17,
    -15.42%, recovered 2002-10-25. Cause: buying 3-day declines in
    the dot-com waterfall -- every "Buy Day" dip kept falling as
    the bear market ground on. Mechanism: the cycle assumes
    mean-reverting 3-day swings; a trending bear breaks the rhythm
    and every buy signal catches a falling knife. [observed]
  - Episode 2 (taylor_longshort): peak 2016-09-29, trough
    2020-10-30, -25.70%, recovered 2023-02-10. Cause: the short leg
    -- shorting 2-day rallies into the 2017-19 melt-up bled steadily,
    then the 2020 buy days compounded it. The long-short cycle
    loses both ways in a strong trend. [observed]
    (Pre-Nov-2026-correction episode was 1999-03-31 -> 2001-07-24,
    -20.81%; the variant-B short rule shifted the worst episode.)
  Lesson: Taylor's cycle is a range-trading method. In Taylor's own
  words, trends insert "an extra day or two" -- the mechanical
  version can't see that and fights the trend. The short leg adds
  pain without adding return on SPY.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for
    strategy_taylor3day.py)
  - Full library run: data/final_summary_report.csv (after next run)
  - Strategy-specific: run `python3 strategy_taylor3day.py`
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
from taa_common.loaders import read_french_rf

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["SPY"],
    "fmp": [],
    "fred": [],
    "parquet": ["french_rf_daily.parquet", "turtle_etf_ohlc.parquet"],
    "csv": [],
}


CASH_ANN = "RF"
DECLINE_N = 3  # buy-day trigger: close_t < close_{t-3}


# ============================================================
# MODE REGISTRY
# ============================================================
TAYLOR_MODE_REGISTRY = {
    "taylor_long": {
        "label": "Taylor Buy-Day longs: long at open after a 3-day decline, exit at next open; flat otherwise",
        "citation": "G.D. Taylor, The Taylor Trading Technique (1950), Book Method 3-day cycle.",
        "tickers": {"risky": "SPY", "cash": CASH_ANN},
        "long_short": False,
    },
    "taylor_longshort": {
        "label": "Taylor full cycle: Buy-Day longs + Sell-Short-Day shorts (short after Buy Day + 2-day rally)",
        "citation": "Taylor (1950), full 3-day cycle.",
        "tickers": {"risky": "SPY", "cash": CASH_ANN},
        "long_short": True,
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"Taylor3Day": ["taylor_long", "taylor_longshort"]}


# ============================================================
# DATA
# ============================================================
_cache = {}


def _load_ohlc():
    if "ohlc" in _cache:
        return _cache["ohlc"]
    ohlc = pd.read_parquet(ensure_cache("turtle_etf_ohlc.parquet"))
    _cache["ohlc"] = ohlc
    return ohlc


def _load_rf():
    if "rf" in _cache:
        return _cache["rf"]
    rf = read_french_rf(ensure_cache("french_rf_daily.parquet"), CASH_ANN)
    _cache["rf"] = rf
    return rf


# ============================================================
# STRATEGY
# ============================================================
class Taylor3Day(Algo):
    """Taylor 3-day cycle: Buy Day / Sell Day / Sell Short Day."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "Taylor3Day":
        key = mode.lower()
        if key not in TAYLOR_MODE_REGISTRY:
            raise ValueError(f"Unknown Taylor3Day mode: {mode}")
        cfg = TAYLOR_MODE_REGISTRY[key].copy()
        tickers = cfg.pop("tickers")
        return Taylor3Day(mode=key, tickers=tickers, **cfg, **kwargs)

    def __init__(self, mode="taylor_long", tickers=None, long_short=False, **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        self.tickers = dict(tickers) if tickers else {}
        self.risky = self.tickers.get("risky", "SPY")
        self.cash = self.tickers.get("cash", CASH_ANN)
        self.long_short = bool(long_short)

    def run_daily_direct(self, ohlc=None, initial_wealth=1.0) -> AlgoResult:
        o = _load_ohlc() if ohlc is None else ohlc
        t = self.risky
        cl = o[(t, "Close")].dropna()
        idx = cl.index

        # Buy Day trigger: 3-day decline, known at close t ->
        # long from open t+1 (next-open execution).
        buy_trig = (cl < cl.shift(DECLINE_N)).fillna(False)

        # Position state machine (positions indexed by holding day).
        # long_pos[d] = 1 means long during day d (open->close).
        pos = pd.Series(0.0, index=idx)
        i = 0
        n_long = 0
        n_short = 0
        while i < len(idx) - 1:
            idx[i]
            idx[i + 1]
            if buy_trig.iloc[i]:
                # Buy Day tomorrow: long at open
                pos.iloc[i + 1] = 1.0
                n_long += 1
                # Day after Buy Day = Sell Day: exit at open (flat).
                # Sell Short Day = the THIRD day of the cycle (i+3):
                # short only on a strict 2-day rally -- the Buy Day
                # closed up AND the Sell Day closed up (Raschke:
                # Buy Day, Sell Day, Sell Short Day are three
                # consecutive day-types; the short fades the rally
                # that began on the Buy Day). Fixed Nov 2026 per the
                # Taylor cycle taxonomy (was: short on the Sell Day
                # after a 1-day rally -- see docstring SOURCE).
                if i + 3 < len(idx):
                    buy_day_up = cl.iloc[i + 1] > cl.iloc[i]
                    sell_day_up = cl.iloc[i + 2] > cl.iloc[i + 1]
                    if self.long_short and buy_day_up and sell_day_up:
                        pos.iloc[i + 3] = -1.0
                        n_short += 1
                        i += 4  # cycle complete; resume scan after short day
                        continue
                    i += 3  # no short; resume scan after Sell Day
                    continue
                i += 2
                continue
            i += 1

        # Price relatives: close-to-close.
        X_d = pd.DataFrame(index=idx)
        X_d[self.risky] = cl.pct_change(fill_method=None).add(1.0).fillna(1.0)
        rf = _load_rf().reindex(idx).fillna(0.0)
        X_d[self.cash] = 1.0 + rf

        # NOTE: positions are set for the holding day, but execution is
        # at the OPEN. Close-to-close relatives overstate day-trade
        # returns by the overnight gap. We adjust: for days where the
        # position CHANGED (entry day), use open-to-close instead.
        op = o[(t, "Open")].reindex(idx)
        x_oc = (cl / op).fillna(1.0)  # open-to-close
        x_cc = X_d[self.risky]  # close-to-close
        chg = pos.diff().fillna(pos.iloc[0]).abs() > 1e-9
        # Entry days: first day of a new position -> open-to-close.
        # (Exit is at next open, so the holding day's return is
        # fully open-to-close by construction.)
        X_d[self.risky] = x_oc.where(chg | (pos != 0), x_cc)
        # For continuation days there are none (all holds are 1 day),
        # so this is exact: every nonzero position day uses open->close.

        B = pd.DataFrame(0.0, index=idx, columns=[self.risky, self.cash])
        # Convention A (library standard): B[t] is the target DECIDED at
        # close t. pos[d] is the holding during day d, decided at close
        # d-1, so the decision-date series is pos shifted back by one.
        # The runner / main() applies the single B.shift(1) for execution.
        decide = pos.shift(-1).fillna(0.0)
        B[self.risky] = decide.values
        B[self.cash] = 1.0 - decide.abs().values

        res = AlgoResult(X_d, B, initial_wealth=initial_wealth)
        res.mode = self.mode
        res.n_long = n_long
        res.n_short = n_short
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_daily_direct()


def main():
    from utils_plotting import compute_stats

    print("=" * 72)
    print("TAYLOR 3-DAY CYCLE -- Buy Day / Sell Day / Sell Short Day, SPY")
    print("Mechanical reconstruction of Taylor (1950) Book Method.")
    print("No published figures -- cycle hit rates are the test.")
    print("=" * 72)
    for mode in TAYLOR_MODE_REGISTRY:
        algo = Taylor3Day.from_registry(mode)
        res = algo.run_daily_direct()
        # Runner-convention equity: B holds decision-date weights
        # (Convention A); the single B.shift(1) executes at next open.
        # res.equity read standalone is not timing-safe.
        port = (res.B.shift(1).fillna(0.0) * (res.X - 1)).sum(axis=1)
        eq = (1.0 + port).cumprod()
        s = compute_stats(eq)
        print(
            f"  {mode:20s} {eq.index[0].date()} -> "
            f"{eq.index[-1].date()}  CAGR {s['CAGR']:6.2%}  "
            f"Sharpe {s['Sharpe']:5.2f}  MaxDD {s['MaxDD']:7.2%}  "
            f"longs {res.n_long:4d} shorts {res.n_short:4d}  "
            f"days-in {100 * (res.B[algo.risky] != 0).mean():4.1f}%",
            flush=True,
        )


if __name__ == "__main__":
    main()
