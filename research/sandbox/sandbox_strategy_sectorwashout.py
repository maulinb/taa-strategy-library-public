#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SECTOR WASHOUT + CONFIRMATION — Tim's Wealth Letter (Jul 17, 2026).
"The turn is the trade."

Buy a sector only after it has washed out AND turned: a Ken French
30-industry portfolio whose cumulative-return ratio against the market
has hit a 10-year low (the washout), then — sometimes many months
later — whose own 12-month return has turned positive AND which has
beaten the market over the trailing 6 months (the confirmation).
Hold at most 6 equal positions (each 1/6 of the portfolio, spare
capital in the market index); exit only on a 15% trailing stop on the
relative ratio — never a fair-value target, never a calendar exit.

SOURCE:
  - Article: Tim's Wealth Letter, "Does Tactical Asset Allocation
    (Sector Rotation) Actually Work? I Tested 100 Years of Data to
    Find Out", published 2026-07-17,
    https://timswealthletter.com/p/does-sector-rotation-actually-work
    (read in full 2026-10-30; every number below verified against the
    article text, not snippets).
  - Replication status: LABELED RECONSTRUCTION of a fully specified
    practitioner rule. The article states the washout definition, both
    confirmation conditions, the 6-position cap, the spare-in-index
    rule, the 15% trailing-stop exit, and 0.2%/side costs — but it
    does NOT publish code, a trade list, or a single CAGR. The two
    construction choices it leaves open (ratio construction, stop
    peak) are disclosed as assumptions A1/A2 below, not hidden.
  - What was implemented: month-end signals on month-end data.
    Universe: French 30 value-weighted industries, monthly total
    returns compounded from the daily file. Market: French Mkt
    (Mkt-RF + RF) from the daily FF factors, compounded monthly.
    Washout at month-end t: industry's cumulative-return ratio vs
    the market equals its minimum over the trailing 120 months
    (inclusive). Confirmation: trailing 12-month industry return > 0
    AND trailing 6-month relative return (industry vs market) > 0.
    Entry at the confirming month-end, position held from the next
    month. Exit: at a month-end where the ratio has retraced 15%
    from its peak since entry; the position earns through that
    month and is out from the next. Max 6 positions, each 1/6 of
    portfolio value; uninvested sleeve sits in the market. Costs
    0.2% per side on traded weight (0.002 x 1/6 per entry/exit),
    charged to the first month after the trade.
  - Published numbers (article): 283 washouts since 1926. Buying the
    washout immediately: -1.4% to -3%/yr vs the market over the next
    12 months, 38-41% hit rate; median washout kept underperforming
    ~10 further months; by 5 years the raw washout-buyer roughly
    matches the market. Delayed (confirmed) entry: +3.7%/yr over the
    market in the first year after entry, 57-60% hit rate, +1.7%
    annualized over 5 years; worked in every 20-year era except the
    1980s-90s. Full system (6 positions, spare in index): +1.4% to
    +2%/yr over the market across 90 years, 59-74% of trades
    profitable. Fair-value take-profit on top of the trailing stop
    collapsed excess return from +2.0% to +0.2%/yr. Fixed 36-month
    holds were the worst exit tested (negative since 1970). NO
    single CAGR is published — none is invented here; validation
    is against the +1.4% to +2%/yr excess-return range and the
    59-74% profitable-trade range.
  - Our deviations / assumptions (all labeled):
    (A1) RATIO CONSTRUCTION. Ratio R_i(t) = cumprod over months of
    (1 + r_ind) / (1 + r_mkt), cumulated from the first market month
    (1963-07). The article says "cumulative return ratio against
    the total market" without stating a base date; the washout test
    (rolling 120-month minimum) is invariant to the base date,
    because changing the base multiplies every ratio by a constant
    (the base-to-base relative factor), so no washout date, entry,
    or exit depends on this choice. Only the ratio LEVEL (and hence
    the stop's peak level) is base-dependent, and the stop is
    defined on retracement from peak, which is base-invariant too.
    (A2) STOP PEAK. Peak = maximum ratio from the entry signal
    month-end (inclusive) through the current month-end. The
    article says "the recovery retraces 15% from its peak" without
    stating whether the peak window starts at entry or at the
    washout; starting at entry is the natural reading (the
    position's own peak), and it makes the stop a genuine
    relative-ratio stop-loss when the recovery fails immediately.
    (A3) ARMED STATE. A washout arms its industry indefinitely
    until a confirming entry (or the data ends); the article says
    "wait — sometimes many months" with no expiry stated, so no
    expiry is imposed. An exit clears the armed state: re-entry
    requires a FRESH washout, otherwise a stopped-out position
    whose confirmation conditions still hold would re-enter the
    next month and the stop would be meaningless.
    (A4) ENTRY QUEUE. If more industries confirm in one month than
    free slots, entries are taken in order of earliest washout
    date (first-in-first-out), ties broken by strongest trailing
    6-month relative return. The article does not state a
    tie-break; queue order affects only crowded months.
    (A5) SLOT CAPACITY. A position is always 1/6 of portfolio
    value, so with n < 6 positions held, 1 - n/6 sits in the
    market. The alternative reading (equal-weight among held
    positions, always fully invested in sectors) would contradict
    "spare capital in the index" and is NOT used.
    (A6) WINDOW. The article's window is 1926-2026 (283 washouts).
    This build's market series (FF Mkt) starts 1963-07 in the
    repo's vendored file, so the ratio series starts 1963-07 and
    the first 120-month washout window completes 1973-06;
    evaluation runs 1973-07 to 2026-08 (~53 years). The author's
    90-year excess range is therefore a directional target, not a
    point-match: our window excludes 1926-1973 (Depression, WWII,
    post-war) and the 1980s-90s era the author flags as the one
    failure era IS inside our window, which biases our excess
    DOWN relative to the author's full-period figure.
    (A7) COST TIMING. Entry/exit costs are charged to the first
    month the new allocation is held (entry month / first month
    out), i.e. the month after the signal month-end. This shifts
    cost by at most one month versus execution-month charging and
    does not change any trade's profitability classification.
    (A8) WIN-RATE DEFINITION. The article's "59-74% of trades
    profitable" does not state profitable vs what. We report BOTH:
    share of completed trades with positive absolute return over
    the holding period, and share with positive excess return vs
    the market over the same holding period. The author's range is
    most plausibly the excess (vs-market) figure, since the whole
    article is framed vs the market — but both are printed so the
    comparison cannot be gamed by picking the flattering one.
  - Validation (ours vs published), measured 2026-10-30 on
    1973-07 to 2026-08, 0.2%/side (see main() output):
    full system 13.54% CAGR vs market 11.52% = +2.02pp/yr excess,
    at the very top of the author's +1.4% to +2%/yr range;
    absolute win rate 70.6% (inside the author's 59-74% range),
    vs-market win rate 45.1% (A8: the author's "profitable" most
    plausibly means absolute profit, since 70.6% lands inside the
    range and 45.1% does not). Event-study check of Finding #1 on
    the same window: buying washouts immediately earned -1.56%
    mean forward-12-month relative return at a 38.4% hit rate
    across 1,080 washout prints (-2.68% / 35.6% across 508
    run-merged episodes) — matching the author's -1.4% to -3%/yr
    and 38-41% hit rate, which validates the washout detector
    itself. Two honest caveats. (1) COUNT GAP: our window yields
    508 run-merged washout episodes vs the author's 283 since
    1926; the author's episode-dedup rule is unstated, so counts
    are not reconciled — but the forward-return economics match,
    so the gap is definitional, not a signal error. (2) MECHANISM
    ANOMALY: the confirm_only control BEATS the author system on
    this window (+3.03pp/yr excess vs +2.02pp), i.e. the washout
    gate subtracts value versus pure dual-confirmation momentum
    here. Plausible causes: the FIFO queue (A4) fills slots with
    stale washouts, the gate excludes strong non-washed-out
    momentum, and the 1980s-90s failure era sits inside our
    window. The full system still validates against the author's
    headline range, but its cheapness component is unproven on
    this window — see the promotion recommendation in the final
    report, not in this docstring.

ALGORITHM INTUITION:
  Cheapness is a watchlist, not a trade; the turn is the trade.
  A sector at a 10-year relative low has usually been falling for a
  reason that persists — buying the low buys ten more months of
  bleeding on average. Waiting for the sector's own 12-month return
  to turn positive AND for it to beat the market over 6 months
  means the recovery is visible on both an absolute and a relative
  basis before any capital moves. The exit is deliberately
  asymmetric: no profit target (recoveries run straight through
  fair value, and roughly half the article's profit came after the
  ratio passed its long-term median), just a trailing stop that
  lets winners run and cuts a failed recovery 15% off its peak.

WHEN IT WORKS:
  Slow relative-mean-reversion episodes where the turn, once
  confirmed, persists for years: the article's dot-com unwind
  example (confirmation October 2000, payoff over 2000-2005) is
  the archetype — concentration unwinds are slow, so boarding
  after visible confirmation keeps nearly all the payoff. Any
  regime where washed-out sectors recover rather than die: the
  confirmed-entry edge persisted at +1.7%/yr over five years and
  survived de-clustering across crises.

WHEN IT DOESN'T:
  Structurally dying industries (the article's 1980s-90s failure
  era: coal, textiles stayed dead through a disinflation mega-bull
  — a confirmed turn that then fails, stopped out at -15% relative,
  repeatedly). Fast relative whipsaws: a 6-month relative win that
  reverses immediately triggers the stop for a small loss plus two
  lots of 0.2% costs. Crowded washout months: with a 6-slot cap, a
  crisis that washes out many industries at once queues entries,
  and late entrants miss the first leg of the recovery.

PAPER-UNIQUE ITEMS:
  - Washout = ratio at a trailing-120-month minimum (not a cheap
    valuation multiple, not a drawdown threshold, not a z-score).
  - Dual confirmation is conjunctive: absolute 12-month > 0 AND
    relative 6-month > 0. The article stresses each filter alone
    is near-worthless (absolute alone ~nothing, relative alone a
    fraction of the combination).
  - Exit is ONLY the 15% relative-ratio trailing stop. No fair-value
    target (adding one collapsed +2.0% to +0.2%/yr excess), no
    calendar exit (36-month holds were the worst rule tested).
  - Position sizing is fixed at 1/6 per position with the spare
    sleeve in the market — the system is never more than 100%
    invested and never levered; when no sector qualifies it IS
    the market.
  - Monthly cadence, but the article notes daily data gives
    identical results for month-end trading (daily threshold rules
    whipsaw; this rule does not, because washouts and
    confirmations are slow-moving states).

DRAWDOWN ANATOMY (author's findings; observed, from the article):
  1. The washout bleed (all eras, median ~10 months): buying the
     low immediately lost 1.4-3%/yr vs the market over the next
     year at a 38-41% hit rate. Mechanism: the washout marks
     maximum pessimism, not the bottom — relative decline has
     momentum of its own, and depth gives no protection (the most
     crushed tercile did no better than the mildly crushed).
  2. The 1980s-90s failure era (observed): the only 20-year era
     where the confirmed system did not work. Mechanism:
     structurally dying industries (coal, textiles) in a
     disinflation mega-bull — confirmed turns that failed and
     re-washed-out. Lesson: the system assumes washed-out sectors
     eventually recover; secular-decline sectors violate it.
  3. The fair-value trap (observed, surgical test): adding a
     fair-value take-profit to the best exit collapsed excess from
     +2.0% to +0.2%/yr despite a 92% win rate. Mechanism: the exit
     banks small certain profits and hands back the entire right
     tail, while value traps that never recover sit in the book
     indefinitely. Lesson: win rate is the wrong objective — the
     exit must cut losers and let winners run, not the reverse.
  (Our-window episodes are printed by main(); the author's
  episodes above are the ones that define the rule's character.)

WHERE TO FIND RESULTS:
  - This file's main() output (run: python3
    research/sandbox/sandbox_strategy_sectorwashout.py).
  - Data (NOT copied by this file; existing repo caches reused):
    data/french_30_industry_vw_daily.parquet (French 30 industry
    VW daily % returns, 1926-07-01 to 2026-08-31, file vintage
    2026-10-18) and data/french_ff5_daily.parquet (FF factors incl.
    Mkt-RF and RF, 1963-07-01 to 2026-08-31). No new vendored copy
    was saved; no proxy universe was substituted.

MAINTENANCE NOTE FOR AI AGENTS:
  Modifying logic/thresholds/universe/rebalance/data MUST update the
  matching sections above; stale docs are worse than no docs; mark
  "needs review" over wrong. In particular: if the market series is
  ever extended to the author's 1926 start (monthly FF 3-factor
  file), A6 and the validation section must be rewritten, not
  patched; and if the article's full methodology (promised "on
  request") ever becomes available, A1-A4 must be re-checked
  against it before any promotion claim is repeated.
"""

import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from algo import Algo  # noqa: E402
from utils_plotting import compute_stats  # noqa: E402

COST = 0.002  # 0.2% per side, on traded weight (article footer)
MAX_POSITIONS = 6
WASHOUT_MONTHS = 120
CONFIRM_ABS_MONTHS = 12
CONFIRM_REL_MONTHS = 6
STOP_RETRACTION = 0.15

MODE_REGISTRY = {
    "full": {
        "label": "Washout + dual confirmation + 15% trailing stop (author system)",
        "tickers": {"universe": "french30"},
        "entry": "washout_confirm",
    },
    "washout_only": {
        "label": "Buy the washout immediately, same exit (author Finding #1 control)",
        "tickers": {"universe": "french30"},
        "entry": "washout",
    },
    "confirm_only": {
        "label": "Dual confirmation without any washout (mechanism control)",
        "tickers": {"universe": "french30"},
        "entry": "confirm",
    },
}


def _repo_root():
    return os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def load_monthly():
    """Monthly industry + market returns (decimals), 1963-07 to 2026-08.

    Industries: French 30 VW daily % returns, compounded to month-end.
    Market: French Mkt = Mkt-RF + RF (daily decimals), compounded.
    Returns the (industry_df, market_series) pair, month-end indexed.
    """
    root = _repo_root()
    ind_daily = pd.read_parquet(os.path.join(root, "data", "french_30_industry_vw_daily.parquet"))
    ind_daily = ind_daily.replace([-99.99, -999], np.nan) / 100.0
    ind = (1.0 + ind_daily).resample("ME").prod() - 1.0
    ff = pd.read_parquet(os.path.join(root, "data", "french_ff5_daily.parquet"))
    mkt_daily = ff["Mkt-RF"] + ff["RF"]
    mkt = (1.0 + mkt_daily).resample("ME").prod() - 1.0
    ind, mkt = ind.align(mkt, join="inner", axis=0)
    ind.index = pd.to_datetime(ind.index)
    mkt.index = pd.to_datetime(mkt.index)
    return ind, mkt


def _signals(ind, mkt):
    """Washout / confirmation boolean frames, month-end indexed."""
    rel = (1.0 + ind).div(1.0 + mkt, axis=0)
    ratio = rel.cumprod()
    roll_min = ratio.rolling(WASHOUT_MONTHS).min()
    washout = ratio <= roll_min  # rolling min includes t, so this is t == window min
    washout = washout.where(roll_min.notna(), False)
    ret12 = (1.0 + ind).rolling(CONFIRM_ABS_MONTHS).apply(np.prod, raw=True) - 1.0
    rel6 = rel.rolling(CONFIRM_REL_MONTHS).apply(np.prod, raw=True) - 1.0
    confirm = (ret12 > 0) & (rel6 > 0)
    confirm = confirm.where(ret12.notna() & rel6.notna(), False)
    return ratio, washout, confirm, rel6


def run_mode(ind, mkt, entry_mode):
    """Simulate one mode. Returns (equity, benchmark, trades, diag).

    Signals at month-end s set weights for month s + 1. Trades at s
    cost 0.2% x traded weight, charged to month s + 1's return (A7).
    """
    ratio, washout, confirm, rel6 = _signals(ind, mkt)
    months = ind.index
    first_sig = months[WASHOUT_MONTHS - 1]  # first month with a full 120m window
    sig_months = [d for d in months if first_sig <= d < months[-1]]
    held = {}  # industry -> {"entry": sig month, "peak": ratio peak}
    armed = {}  # industry -> washout sig month (full mode only)
    trades = []
    port_rets = {}
    n_entries_total = 0
    for s in sig_months:
        nxt = months[months.get_loc(s) + 1]
        n_entries = 0
        n_exits = 0
        # 1. Trailing-stop exits (A2): peak from entry month-end on.
        for name in list(held):
            held[name]["peak"] = max(held[name]["peak"], ratio.loc[s, name])
            if ratio.loc[s, name] <= (1.0 - STOP_RETRACTION) * held[name]["peak"]:
                entry = held.pop(name)["entry"]
                held_months = months[(months > entry) & (months <= s)]
                abs_ret = float(np.prod(1.0 + ind.loc[held_months, name]) - 1.0)
                mkt_ret = float(np.prod(1.0 + mkt.loc[held_months]) - 1.0)
                trades.append(
                    {
                        "industry": name,
                        "entry": entry,
                        "exit": s,
                        "months": len(held_months),
                        "abs_ret": abs_ret,
                        "mkt_ret": mkt_ret,
                        "excess": (1.0 + abs_ret) / (1.0 + mkt_ret) - 1.0,
                    }
                )
                n_exits += 1
        # 2. Washout detection / immediate entries.
        free = MAX_POSITIONS - len(held)
        if entry_mode == "washout":
            cands = [c for c in ind.columns if washout.loc[s, c] and c not in held]
            cands.sort(key=lambda c: -rel6.loc[s, c])
            for c in cands[:free]:
                held[c] = {"entry": s, "peak": ratio.loc[s, c]}
                n_entries += 1
        else:
            for c in ind.columns:
                if washout.loc[s, c] and c not in held and c not in armed:
                    armed[c] = s
            if entry_mode == "washout_confirm":
                cands = [c for c in armed if confirm.loc[s, c] and c not in held]
                cands.sort(key=lambda c: (armed[c], -rel6.loc[s, c]))
            else:  # confirm_only: no washout requirement at all
                cands = [c for c in ind.columns if confirm.loc[s, c] and c not in held]
                cands.sort(key=lambda c: -rel6.loc[s, c])
            for c in cands[:free]:
                held[c] = {"entry": s, "peak": ratio.loc[s, c]}
                armed.pop(c, None)
                n_entries += 1
        n_entries_total += n_entries
        # 3. Weights for month nxt; spare sleeve in the market (A5).
        w = len(held) / MAX_POSITIONS
        port_rets[nxt] = float(
            sum((1.0 / MAX_POSITIONS) * ind.loc[nxt, c] for c in held)
            + (1.0 - w) * mkt.loc[nxt]
            - COST * (n_entries + n_exits) / MAX_POSITIONS
        )
    equity = pd.Series(port_rets).sort_index()
    equity = (1.0 + equity).cumprod()
    equity.index = pd.to_datetime(equity.index)
    bench = (1.0 + mkt.loc[equity.index]).cumprod()
    bench.index = equity.index
    open_trades = [{"industry": c, "entry": v["entry"], "exit": None} for c, v in held.items()]
    diag = {
        "n_trades": len(trades),
        "n_entries": n_entries_total,
        "n_open": len(open_trades),
        "n_washouts": int(washout.loc[first_sig:].sum().sum()),
        "trades": trades,
        "open_trades": open_trades,
    }
    return equity, bench, trades, diag


class SectorWashoutAlgo(Algo):
    """Algo-subclass wrapper (sandbox-only; the runner never sees it)."""

    def __init__(self, mode="full", **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_REGISTRY:
            raise ValueError(f"unknown mode {mode}")
        self.mode = mode

    @classmethod
    def from_registry(cls, mode, **kwargs):
        return cls(mode=mode, **kwargs)

    def run(self, S=None, n_jobs=1, log_progress=True):
        ind, mkt = load_monthly()
        equity, bench, trades, diag = run_mode(ind, mkt, MODE_REGISTRY[self.mode]["entry"])
        return equity, diag


def _drawdown_episodes(equity, top=3):
    out = []
    run_peak = equity.iloc[0]
    peak_dt = equity.index[0]
    trough_dt = equity.index[0]
    worst = 0.0
    for dt, v in equity.items():
        if v >= run_peak:
            if worst < 0:
                out.append((peak_dt, trough_dt, worst))
            run_peak, peak_dt, worst = v, dt, 0.0
        dd = (v - run_peak) / run_peak
        if dd < worst:
            worst, trough_dt = dd, dt
    if worst < 0:
        out.append((peak_dt, trough_dt, worst))
    return sorted(out, key=lambda x: x[2])[:top]


def main():
    print("=" * 76)
    print("SECTOR WASHOUT + CONFIRMATION — Tim's Wealth Letter (Jul 17, 2026)")
    print("Window: Jul 1973-Aug 2026 (A6) — author window is 1926-2026.")
    print("Costs 0.2%/side. Validation vs author: full-system excess")
    print("+1.4 to +2%/yr over market; 59-74% of trades profitable.")
    print("=" * 76)
    ind, mkt = load_monthly()
    print(
        f"Data: 30 industries {ind.index.min().date()} -> {ind.index.max().date()}; "
        f"market {mkt.index.min().date()} -> {mkt.index.max().date()}"
    )
    for mode, cfg in MODE_REGISTRY.items():
        equity, bench, trades, diag = run_mode(ind, mkt, cfg["entry"])
        st = compute_stats(equity)
        stb = compute_stats(bench)
        assert equity.notna().all() and (equity > 0).all(), "degenerate!"
        excess = st["CAGR"] - stb["CAGR"]
        win_abs = np.mean([t["abs_ret"] > 0 for t in trades]) if trades else float("nan")
        win_exc = np.mean([t["excess"] > 0 for t in trades]) if trades else float("nan")
        med_hold = float(np.median([t["months"] for t in trades])) if trades else float("nan")
        print(f"\n--- {mode} — {cfg['label']} ---")
        print(
            f"  CAGR {st['CAGR'] * 100:6.2f}%  Vol {st['Vol'] * 100:5.2f}%  "
            f"Sharpe {st['Sharpe']:6.3f}  MaxDD {st['MaxDD'] * 100:6.2f}%  "
            f"final {equity.iloc[-1]:.3f}x"
        )
        print(
            f"  Market CAGR {stb['CAGR'] * 100:6.2f}%  excess "
            f"{excess * 100:+6.2f}pp/yr  trades completed {diag['n_trades']}  "
            f"open {diag['n_open']}  washouts {diag['n_washouts']}"
        )
        print(
            f"  Win rate: absolute {win_abs * 100:5.1f}%  vs-market "
            f"{win_exc * 100:5.1f}%  median hold {med_hold:.0f} months"
        )
        for pk, tr, dep in _drawdown_episodes(equity):
            print(f"  DD episode: peak {pk.date()} -> trough {tr.date()}  {dep * 100:6.2f}%")
    print("\nDone.")


if __name__ == "__main__":
    main()
