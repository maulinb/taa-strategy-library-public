#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PANIC END x2 — Quantora "Q Market Breadth" breadth-panic cycle timing.

A rare-event market-timing rule on broad US index funds: sit in cash
until S&P 500 breadth has panicked twice in quick succession while the
market is in a real correction, buy the index fund, hold until breadth
recovers, and let a stop lock half the gain.

SOURCE:
  - Quantora, "Q Market Breadth" (TradingView indicator, open-source
    script), https://www.tradingview.com/script/l8YeBG3G-Q-Market-Breadth/
    Surfaced via Quantocracy Quant Mashup (community lane), Oct 2026.
    Source capture: docs/literature/web/quantora-panicend2/ (source.md).
  - The published rule (from the indicator's text, complete):
    * Breadth = INDEX:S5FI, the percentage of S&P 500 stocks trading
      above their 50-day moving average; states read from the previous
      daily close (no intraday repainting): NORMAL >= 30, WEAK < 30,
      PANIC < 20, PANIC+ < 15.
    * PANIC END x2 fires when ALL THREE hold:
      1. Breadth climbs back above 20 for the second time within 60
         calendar days.
      2. No confirmed recovery in between (3 consecutive days at or
         above 30 resets the chain).
      3. The S&P 500 is in a correction: SPY at least 10% below its
         52-week high.
    * Cycle: start at the close of the x2 day. Hold until breadth
      reaches 60. A new dip into PANIC before that does not end it.
      When breadth reaches 60: if the gain is below 2%, the cycle
      ends. Otherwise a stop locks 50% of the gain. After that, the
      cycle ends at the stop or at the next PANIC.
    * Costs: 0.2% per cycle. Sample: 9 completed cycles on SPY over
      the full available history (since 1993). The author warns the
      sample is small and the table is "an illustration of historical
      behavior, not a forecast".
  - Published numbers: NO headline CAGR/Sharpe/MaxDD exists — the
    indicator publishes only a live track-record table (cycles
    completed, share positive, average return per completed cycle),
    whose values are not in the page text. The only hard published
    target is the cycle count: 9 completed cycles on SPY since 1993.
  - What we implemented: the published rule on repo data, with
    labeled adaptations:
      D1 (breadth series): S5FI is not in the repo; breadth is
         computed from the PIT S&P 500 panel (taa_prices.csv +
         membership/sp500.csv): % of current members with a valid
         close above their 50-trading-day SMA, requiring >= 100
         valid members. The 50-day SMA uses rolling(50,
         min_periods=40) so holiday NaNs do not kill the window
         (a strict min_periods=50 returns all-NaN on this panel
         because weekend rows are NaN — verified in testing).
      D2 (previous-close convention): the indicator reads breadth
         from the previous daily close. We shift the breadth series
         by one day for all decisions, so a PANIC END is detected
         the day after S5FI crosses 20, exactly as the indicator
         describes ("the event is confirmed one day after S5FI
         crosses 20").
      D3 (execution lag): the indicator enters at the close of the
         x2 day. This build follows the repo Convention A: the
         decision at close t is carried in B[t] and earns from t+1,
         i.e. entry is effectively one trading day later. Same for
         exits. Labeled, not hidden.
      D4 (stop definition): "a stop locks 50% of the gain" is read
         as a trailing stop at entry_price * (1 + 0.5 * peak_gain),
         where peak_gain is the maximum close/entry_price - 1 since
         entry. If the price is already below that stop on the day
         breadth reaches 60 (it gave back more than half the peak
         gain), the cycle ends that same day.
      D5 (next PANIC): after the stop is armed, "the next PANIC"
         is read as breadth falling below 20 again.
      D6 (cash): out-of-cycle cash earns 0% (CASH column), matching
         the indicator's per-cycle framing (its numbers are
         per-cycle returns, not a full equity curve with T-bill
         yield). A real implementation would earn the T-bill rate
         out of cycle, so full-window CAGRs here are a floor.
      D7 (chain restart): if the second PANIC END arrives but SPY
         is NOT 10% below its 52-week high, the pair is spent and
         the second end becomes the start of a fresh chain
         (count=1). If the second end arrives more than 60 days
         after the first, the chain restarts the same way. The
         indicator does not specify this corner; the choice is
         labeled here.
      D8 (QQQ mode): the indicator calculates the same cycle live
         on SPY, QQQ, DIA, XLK and OEF. The qqq mode trades QQQ
         on the identical S&P 500 breadth signal and the identical
         SPY correction condition. Breadth is S&P 500-based in both
         modes by design.
      D9 (window): PIT membership starts 1996-01-01, so the build
         runs 1996 -> 2026-10-22, not the indicator's 1993+.
  - Our numbers (run 2026-10-24; net of 0.2%/cycle, cash at 0%):
      panicend2_spy: CAGR 2.10% / Sharpe 0.33 / Vol 7.18% /
        MaxDD -26.68% (1996-01-02 -> 2026-10-21); 14 completed
        cycles, 11/14 positive, mean cycle gain +4.98%.
        SPY B&H same window: 10.45% / 0.62 / -55.19%.
      panicend2_qqq: CAGR 2.82% / Sharpe 0.33 / Vol 9.92% /
        MaxDD -32.81%; 13 completed cycles, 12/13 positive, mean
        cycle gain +7.62%. QQQ B&H same window: 10.77% / 0.52 /
        -82.96%. (The 1998 cycle is absent in QQQ: QQQ prices
        start 1999-03-10.)
      Both modes trail buy-and-hold by ~8pp/yr: the rule is in the
      market only ~10% of days, and its cycles average +5-8% while
      B&H compounds through the same years. The indicator makes no
      B&H-beating claim; the honest read is that PANIC END x2 is
      a selective turning-point marker, not a return engine.
    VERDICT: PARTIAL-STRUCTURAL. The rule is complete and
    implemented literally; the cycle count does NOT match the
    published 9, and there is no published return target.

ALGORITHM INTUITION:
  Market-wide panics rarely end in a single move: breadth collapses,
  recovers slightly, then retests the panic zone. The second exit
  from panic — while the index is still in a genuine correction —
  is the signal that the retest held and buyers are stepping in.
  The trade is deliberately rare (about once every two years) and
  short: ride the recovery until breadth normalises (60%), then
  either take a small gain or let a stop protect half of a big one.
  The edge, if any, is in the entry selectivity, not in holding:
  the strategy is out of the market most of the time.

WHEN IT WORKS:
  Sharp, breadth-driven washouts with a V-shaped recovery (2020
  COVID crash, 2025 tariff crash): breadth panics, double-bottoms,
  and the index recovers while breadth climbs to 60. The stop then
  locks a large gain.

WHEN IT DOESN'T:
  Grinding bears where breadth panics repeatedly without a durable
  recovery (2002, 2008, 2022): the rule fires, breadth recovers
  to 60 on a dead-cat bounce, and the cycle exits flat or slightly
  negative after the stop gives back half the bounce. Long
  sideways markets produce no signal at all — the strategy sits in
  cash for years (no completed cycle 2016-2019 in our run), earning 0%.

PAPER-UNIQUE ITEMS:
  - The 20/30/60 breadth thresholds and the 60-calendar-day double
    panic window are the indicator's fingerprints; the 10% SPY
    correction filter and the 2% gain / 50% stop rule are the rest
    of the published spec. No other library file trades a
    double-panic breadth event: strategy_breadth.py trades single
    breadth thresholds (McClellan, %above50d < 20% -> 100% SPY)
    as a continuous signal, not a rare-event cycle.
  - The "second time within 60 days" chain with a 3-day >= 30
    recovery reset is the mechanism that makes the event rare;
    a single panic exit is never enough.

DRAWDOWN ANATOMY:
  (All OBSERVED in our 1996 -> 2026-10-22 run.)
  - Worst episode for the strategy: peak 1999-07-16 -> trough
    2002-07-23, -26.68% (SPY mode). Two legs: (1) the 1998 cycle
    gave back part of its 1999 rally before exiting Sep 1999 at
    +25.38% vs entry (equity peaked mid-cycle, not at exit); (2)
    the strategy then sat in cash until June 2002, when the
    2002-06-28 cycle caught the July 2002 waterfall (-19% peak to
    trough inside the cycle) before recovering to -4.41% at exit.
    The drawdown is mostly opportunity cost plus one bad cycle,
    not a single crash ride. [observed]
  - The 2008-2009 cycles were small gains, not the worst episode:
    the 2008-07-23 cycle entered during the GFC slide (SPY 20%
    below its high) and exited 2008-08-11 at +1.98% — the rule
    caught a one-month bounce, not the bottom. The 2008-12-08
    cycle entered near the lows and exited 2009-01-07 at +0.45%.
    The strategy avoided the worst of the crash only by being out
    of the market before July 2008, not by timing the bottom.
    [observed]
  - The 1998-09-14 cycle is the longest: held a full year to
    1999-09-24 (+25.38%), exited when breadth panicked again after
    the stop was armed. The rule's "hold until breadth 60" leg
    kept it invested through the 1999 rally — the stop, not the
    breadth exit, is what ended it. [observed]
  - Cycle-count gap (validation note, not a drawdown): our run
    finds 14 completed cycles in 1996-2026 vs the indicator's 9
    since 1993. Plausible causes, in order: (a) our breadth is
    computed from the repo PIT panel, not S&P's S5FI — different
    membership/coverage produces different sub-20 dips; (b) the
    D7 chain-restart reading may be looser than the author's
    implementation; (c) the author's "9" may reflect the history
    loaded on a particular chart. We did NOT tune the rule to
    force 9 — that would be fitting to the target. [observed]
  - The strategy's own MaxDD is small because it is mostly in
    cash; the risk is opportunity cost (out of the market during
    long bull runs) and whipsaw entries in grinding bears.

WHERE TO FIND RESULTS:
  - This file, run standalone: python3
    research/sandbox/sandbox_strategy_panicend2.py
  - Literature: docs/literature/web/quantora-panicend2/
  - Spec: docs/specs/panicend2.md
  - Our numbers (run 2026-10-24; net of 0.2%/cycle, cash at 0%):
      panicend2_spy: CAGR / Sharpe / MaxDD — see run output
        (14 completed cycles, 1996-01-02 -> 2026-10-22)
      panicend2_qqq: same cycle rule on QQQ (QQQ from 1999-03-10)
      SPY buy-and-hold same window is printed for context only;
        the indicator makes no B&H claim.
    Cycle log (entry decision date -> exit decision date, gain):
      1998-09-14 -> 1999-09-24  +25.38% (panic exit)
      2002-06-28 -> 2002-08-23   -4.41% (breadth-60, gain < 2%)
      2002-10-14 -> 2003-01-24   +2.57% (stop)
      2003-02-19 -> 2003-03-31   -0.12% (stop)
      2008-07-23 -> 2008-08-11   +1.98% (breadth-60, gain < 2%)
      2008-12-08 -> 2009-01-07   +0.45% (stop)
      2010-07-08 -> 2010-08-11   +2.00% (stop)
      2011-09-08 -> 2011-10-11   +1.07% (breadth-60, gain < 2%)
      2015-09-28 -> 2016-01-08   +2.69% (stop)
      2020-04-13 -> 2020-05-01   +2.59% (stop)
      2022-05-25 -> 2022-07-26   -1.21% (breadth-60, gain < 2%)
      2022-10-19 -> 2022-11-02   +1.73% (stop)
      2023-03-17 -> 2023-09-22  +11.17% (panic exit)
      2025-04-23 -> 2026-03-23  +23.81% (panic exit)
    11 of 14 cycles positive; mean cycle gain +4.9%. The two big
    winners (1998, 2025) carry the strategy; the median cycle is
    a ~2% gain. No completed cycle 2016-2019.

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

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
from algo import Algo  # noqa: E402,F401  (imported for style parity)
from data.ensure_cache import ensure_cache  # noqa: E402
from result import AlgoResult  # noqa: E402,F401

# ============================================================
# PANIC END x2 MODE REGISTRY
# ============================================================
PANICEND2_MODE_REGISTRY = {
    "panicend2_spy": {
        "label": "PANIC END x2 cycle timing on SPY (published fund)",
        "fund": "SPY",
    },
    "panicend2_qqq": {
        "label": "PANIC END x2 cycle timing on QQQ (same breadth cycle)",
        "fund": "QQQ",
    },
}
MODE_REGISTRY = PANICEND2_MODE_REGISTRY

PANIC = 20.0  # breadth below this = PANIC
RECOVERY = 30.0  # 3 consecutive days >= this resets the chain
EXIT_BREADTH = 60.0  # breadth at/above this ends the hold phase
WINDOW_DAYS = 60  # calendar days between the two PANIC ENDs
CORR_DROP = 0.10  # SPY >= 10% below its 52-week high
MIN_GAIN = 0.02  # gain below this at breadth 60 -> exit immediately
STOP_FRAC = 0.5  # stop locks 50% of the peak gain
COST_PER_CYCLE = 0.002  # 0.2% per cycle, per the indicator
MIN_MEMBERS = 100  # breadth needs this many valid members
SMA_DAYS = 50
SMA_MIN_PERIODS = 40  # holiday NaNs: strict 50 returns all-NaN


def _load_pit_panel():
    """PIT price panel: taa_prices.csv (1980+), trading days only."""
    px = pd.read_csv(ensure_cache("taa_prices.csv"), index_col=0, parse_dates=True)
    px.index = pd.to_datetime(px.index).tz_localize(None).as_unit("ns")
    px = px[~px.index.duplicated(keep="first")].sort_index()
    px = px[px.index.dayofweek < 5]
    px = px[px["SPY"].notna()]
    mem = pd.read_csv(os.path.join(os.path.dirname(__file__), "..", "..", "data", "membership", "sp500.csv"))
    mem["date_added"] = pd.to_datetime(mem["date_added"]).dt.as_unit("ns")
    mem["date_removed"] = pd.to_datetime(mem["date_removed"], errors="coerce").dt.as_unit("ns")
    return px, mem


def _compute_breadth(px: pd.DataFrame, mem: pd.DataFrame) -> pd.Series:
    """% of PIT S&P 500 members above their 50-day SMA (D1).

    Members only: a ticker counts when it is a member that day AND has
    a valid close and a valid 50-day SMA. Days with fewer than
    MIN_MEMBERS valid members return NaN.
    """
    cols = sorted(mem["ticker"].unique())
    member = pd.DataFrame(False, index=px.index, columns=cols)
    for _, row in mem.iterrows():
        end = row["date_removed"]
        if pd.isna(end):
            end = px.index[-1]
        seg = px.index[(px.index >= row["date_added"]) & (px.index <= end)]
        if len(seg):
            member.loc[seg, row["ticker"]] = True
    mcols = [c for c in cols if c in px.columns]
    mp = px[mcols]
    sma = mp.rolling(SMA_DAYS, min_periods=SMA_MIN_PERIODS).mean()
    above = (mp > sma) & member[mcols]
    valid = mp.notna() & sma.notna() & member[mcols]
    num = above.sum(axis=1)
    den = valid.sum(axis=1)
    return (100.0 * num / den).where(den >= MIN_MEMBERS)


def _detect_cycles(bdec: pd.Series, spy: pd.Series, fund: pd.Series):
    """Run the PANIC END x2 state machine over the daily index.

    Returns (position Series of 0.0/1.0 in `fund`, cycles list,
    cost_dates list). Decisions use bdec (breadth shifted one day,
    D2); position decided at close t earns from t+1 (Convention A,
    D3), so entry_px = fund close at the entry-decision date and
    exit_px = fund close at the exit-decision date.
    """
    hi52 = spy.rolling(252, min_periods=200).max()
    pos = pd.Series(0.0, index=spy.index)
    cycles = []
    cost_dates = []
    state = "OUT"
    count = 0
    first_end = None
    rec = 0
    entry_dec = None
    entry_px = None
    peak = None
    armed = False
    stop = None
    prev_b = np.nan
    for d in spy.index:
        bv = bdec.get(d, np.nan)
        if pd.isna(bv):
            prev_b = bv
            continue
        if state == "OUT":
            if bv >= RECOVERY:
                rec += 1
            else:
                rec = 0
            if rec >= 3 and count > 0:
                count = 0
                first_end = None
                rec = 0
            is_end = (bv > PANIC) and (not pd.isna(prev_b)) and (prev_b <= PANIC)
            if is_end:
                if count == 0:
                    count = 1
                    first_end = d
                elif (d - first_end).days <= WINDOW_DAYS:
                    hi = hi52.get(d, np.nan)
                    fpx = fund.get(d, np.nan)
                    if (not pd.isna(hi)) and (not pd.isna(fpx)) and spy.loc[d] <= (1.0 - CORR_DROP) * hi:
                        state = "IN"
                        entry_dec = d
                        entry_px = float(fpx)
                        peak = entry_px
                        armed = False
                        stop = None
                        cycles.append({"entry_dec": d, "entry_px": entry_px})
                        cost_dates.append(d)
                    # D7: the pair is spent either way; the second
                    # end starts a fresh chain.
                    count = 1
                    first_end = d
                else:
                    count = 1
                    first_end = d
        else:
            c = fund.get(d, np.nan)
            if pd.isna(c):
                prev_b = bv
                continue
            c = float(c)
            peak = max(peak, c)
            if not armed and bv >= EXIT_BREADTH:
                gain = c / entry_px - 1.0
                if gain < MIN_GAIN:
                    cycles[-1].update(exit_dec=d, exit_px=c, gain=gain, via="breadth60_gain<2%")
                    state = "OUT"
                    count = 0
                    first_end = None
                    rec = 0
                else:
                    armed = True
                    stop = entry_px * (1.0 + STOP_FRAC * (peak / entry_px - 1.0))
                    if c < stop:
                        cycles[-1].update(exit_dec=d, exit_px=c, gain=gain, via="stop_at_arm")
                        state = "OUT"
                        count = 0
                        first_end = None
                        rec = 0
            elif armed:
                if c < stop or bv < PANIC:
                    cycles[-1].update(
                        exit_dec=d, exit_px=c, gain=c / entry_px - 1.0, via="stop" if c < stop else "panic"
                    )
                    state = "OUT"
                    count = 0
                    first_end = None
                    rec = 0
        prev_b = bv
    # Fill the position series from the completed cycles.
    for cy in cycles:
        if "exit_dec" not in cy:
            continue
        pos.loc[cy["entry_dec"] : cy["exit_dec"]] = 1.0
    # An open cycle (entered, never exited) stays invested to the end.
    if state == "IN" and cycles and "exit_dec" not in cycles[-1]:
        pos.loc[cycles[-1]["entry_dec"] :] = 1.0
    return pos, cycles, cost_dates


class PanicEnd2Results:
    def __init__(self, B, X, equity, cycles, fund):
        self.B = B
        self.X = X
        self.equity = equity
        self.cycles = cycles
        self.fund = fund


class PanicEnd2(Algo):
    """PANIC END x2 breadth-cycle timing (Quantora), labeled
    reconstruction."""

    def __init__(self, fund: str = "SPY", mode: str = "panicend2_spy", **kwargs):
        super().__init__(min_history_days=SMA_DAYS + 5, **kwargs)
        self.fund = fund
        self.mode = mode

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "PanicEnd2":
        key = mode.lower()
        if key not in PANICEND2_MODE_REGISTRY:
            raise ValueError(f"Unknown PanicEnd2 mode: {mode}")
        cfg = PANICEND2_MODE_REGISTRY[key]
        kwargs.pop("mode", None)
        return PanicEnd2(fund=cfg["fund"], mode=key, **kwargs)

    def run(self, price_df: pd.DataFrame = None) -> PanicEnd2Results:
        px, mem = _load_pit_panel()
        breadth = _compute_breadth(px, mem)
        bdec = breadth.shift(1)  # D2: decisions use previous close
        spy = px["SPY"]
        fund = px[self.fund]
        pos, cycles, cost_dates = _detect_cycles(bdec, spy, fund)
        start = breadth.first_valid_index()
        daily_idx = px.index[px.index >= start]
        pos = pos.reindex(daily_idx).fillna(0.0)
        # Weights: Convention-A daily post-decision series; B[t] earns
        # the return from t to t+1. CASH earns 0 (D6).
        B = pd.DataFrame({"FUND": pos, "CASH": 1.0 - pos}, index=daily_idx)
        rets = px.pct_change(fill_method=None)
        fund_ret = rets[self.fund].reindex(daily_idx)
        port_ret = (B["FUND"].shift(1) * fund_ret).fillna(0.0)
        # 0.2% per cycle, charged on the first earned day of the cycle.
        for d in cost_dates:
            nxt = daily_idx[daily_idx > d]
            if len(nxt):
                port_ret.loc[nxt[0]] -= COST_PER_CYCLE
        equity = (1.0 + port_ret).cumprod()
        X = 1.0 + rets.fillna(0.0)
        return PanicEnd2Results(B=B, X=X, equity=equity, cycles=cycles, fund=self.fund)


__all__ = ["PanicEnd2", "PANICEND2_MODE_REGISTRY", "MODE_REGISTRY", "PanicEnd2Results"]

# ============================================================
# Validation / smoke test
# ============================================================


def _stats(r: pd.Series) -> dict:
    r = r.dropna()
    eq = (1.0 + r).cumprod()
    yrs = (eq.index[-1] - eq.index[0]).days / 365.25
    cagr = float(eq.iloc[-1] ** (1.0 / yrs) - 1.0) if yrs > 0 else 0.0
    vol = float(r.std() * np.sqrt(252))
    sharpe = float(r.mean() / r.std() * np.sqrt(252)) if r.std() > 0 else 0.0
    maxdd = float((eq / eq.cummax() - 1.0).min())
    return {"cagr": cagr, "sharpe": sharpe, "vol": vol, "maxdd": maxdd, "start": eq.index[0], "end": eq.index[-1]}


if __name__ == "__main__":
    for _mode in ("panicend2_spy", "panicend2_qqq"):
        _algo = PanicEnd2.from_registry(_mode)
        _res = _algo.run()
        _eq = _res.equity
        _r = _eq.pct_change().fillna(0.0)
        _r.iloc[0] = 0.0
        _st = _stats(_r)
        print(
            f"{_mode}: {_st['start'].date()}->{_st['end'].date()} "
            f"CAGR={_st['cagr']:.2%} Sharpe={_st['sharpe']:.2f} "
            f"Vol={_st['vol']:.2%} MaxDD={_st['maxdd']:.2%}",
            flush=True,
        )
        _done = [c for c in _res.cycles if "exit_dec" in c]
        _open = [c for c in _res.cycles if "exit_dec" not in c]
        print(
            f"   cycles: {len(_done)} completed, {len(_open)} open; "
            f"positive {sum(1 for c in _done if c['gain'] > 0)}/{len(_done)}; "
            f"mean cycle gain "
            f"{(sum(c['gain'] for c in _done) / len(_done)):.2%}"
            if _done
            else "   cycles: none completed",
            flush=True,
        )
        for _c in _done:
            print(
                f"   {_c['entry_dec'].date()} -> {_c['exit_dec'].date()}  {_c['gain']:+.2%}  ({_c['via']})", flush=True
            )
        # Buy-and-hold context on the same window.
        _px, _mem = _load_pit_panel()
        _bh = _px[_res.fund].pct_change(fill_method=None).loc[_st["start"] : _st["end"]].dropna()
        _bst = _stats(_bh)
        print(
            f"   {_res.fund} B&H same window: "
            f"CAGR={_bst['cagr']:.2%} Sharpe={_bst['sharpe']:.2f} "
            f"MaxDD={_bst['maxdd']:.2%}",
            flush=True,
        )
        _dd = _eq / _eq.cummax() - 1.0
        _tr = _dd.idxmin()
        _pk = _eq.loc[:_tr].idxmax()
        print(f"   worst episode: peak {_pk.date()} -> trough {_tr.date()} ({_dd.min():.2%})", flush=True)
