#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SECTOR-CAPPED MOMENTUM — "What Happens When You Cap a Momentum Portfolio"
(Ney Torres, WhatWorksInTrading, Upgrading Momentum Part 1 of 8).

Volatility-adjusted 12-1 momentum, top 20 equal weight, rebalanced every
21 trading days — with one twist under test: no Morningstar sector may
contribute more than 4 names, so the 20 picks always span at least 5
sectors. The headline mode applies the cap; the uncapped mode is the
author's live system on the SAME universe and signal, so the cap's
effect is measurable rather than asserted.

SOURCE:
  - Article: Ney Torres, "What Happens When You Cap a Momentum
    Portfolio" (Upgrading Momentum, Part 1 of 8), WhatWorksInTrading
    (Substack), published 2026-10-26,
    https://whatworksintrading.substack.com/p/what-happens-when-you-cap-a-momentum
    (rule text verified from the article itself, 2026-10-29).
  - Replication status: LABELED RECONSTRUCTION of a fully specified
    rule. The rule is unambiguous; the author's own numbers do NOT
    exist yet — Part 1 posts NO results by design (it is a
    pre-registered test: the capped version replaces the live
    uncapped system only if its Sharpe beats uncapped with the 95%
    confidence interval of the improvement entirely above zero AND
    it wins in at least 2 of the 3 periods 2000-2009 / 2010-2019 /
    2020-2026). Every figure below is an OURS-ONLY measurement on a
    DIFFERENT universe (see deviations), never presented as the
    author's numbers.
  - What was implemented: universe = repo price panel (see D1);
    signal = 12-1 momentum (return from 252 trading days ago to 21
    trading days ago) divided by the standard deviation of daily
    returns over the 126 trading days ending 21 trading days ago;
    rank descending, buy top 20 equal weight; capped mode skips a
    stock whose sector already holds 4 names; rebalance every 21
    trading days; sell whatever dropped off; no stops, no market
    timing; costs = $0.005/share commission + $0.005/share slippage
    per share traded (see D5).
  - Deviations / inferences (all labeled):
    (D1) UNIVERSE. Author: 500 most-traded US stocks, ETFs excluded,
    delisted stocks INCLUDED, Jan 3, 2000 – Jul 24, 2026. Ours: the
    repo's data/sp500_prices.parquet — 503 CURRENT S&P 500
    constituents (Yahoo auto-adjusted closes, 1995-01-03–
    2026-10-09), with NO delisted names and NO volume data, so the
    "most-traded" ranking cannot be reproduced. This is the material
    deviation: current-constituent membership is known only in
    hindsight (a stock that joined the index in 2020 is tradable
    here in 2000), and missing bankruptcies flatter every momentum
    result (the losers that went to zero are absent, so they can
    neither be picked nor drag the book). Direction: almost
    certainly UPWARD-biased vs the author's delisted-inclusive
    frame. The repo's point-in-time panel
    (data/sp500_ohlcv.parquet, 786 tickers incl. former members)
    starts only 2015-01-02, so it cannot supply the author's
    2000-2026 frame or the 2008 anchor at all; the long panel was
    chosen over the PIT panel deliberately, and the bias is
    disclosed here rather than hidden.
    (D2) SECTORS. Author: Morningstar sectors, presumably as of
    each rebalance date. Ours: data/sp500_sectors.csv, a CURRENT
    sector map (11 Morningstar-style sectors: Technology,
    Industrials, Financial Services, Healthcare, Consumer Cyclical,
    Consumer Defensive, Utilities, Real Estate, Basic Materials,
    Energy, Communication Services) applied retrospectively to all
    dates. Sector drift (e.g. a stock reclassified since 2008) is
    not captured. The sector NAMES match Morningstar's taxonomy,
    which is why this stand-in is acceptable; the TIMING is not.
    One ticker, DWDP, has a MISSING sector in the file and is
    treated as sectorless: it can be picked but never counts
    toward any sector cap (it cannot break the cap, and it cannot
    be blocked by it).
    (D3) CADENCE / EXECUTION. Author: rebalance every 21 trading
    days, trades 60 minutes after the open. Ours: signal computed
    at the CLOSE of each 21-trading-day rebalance date, position
    held from the NEXT trading day's close-to-close returns for
    the following 21 trading days (close-only panel — no intraday
    opens exist for the 2000-2026 window, so the 60-minutes-after-
    open execution cannot be reproduced). The 1-day implementation
    lag removes any same-day lookahead; it is a small, disclosed
    drag vs the author's timing, not a leak.
    (D4) SIGNAL ALIGNMENT. The article says "return over the last
    12 months excluding the most recent month, divided by its
    volatility over the last 6 months" without stating whether the
    6-month vol window ends at the formation end (t-21) or at t.
    Ours aligns vol with formation: daily-return std over the 126
    trading days ending at t-21, so no part of the skipped month
    enters either leg. The alternative (vol through t) was not
    tested; it would mix the skipped month into the denominator.
    (D5) COSTS. Author: $0.005/share commission + $0.005/share
    slippage, i.e. $0.01 per share traded one-way. Ours applies
    this LITERALLY: at each rebalance, cost fraction =
    sum_i 0.01 * |w_new_i - w_old_i| / P_i, with P_i the close on
    the first holding day (trade-price proxy; the author's
    60-min-after-open price is unavailable). BUT the panel's
    prices are SPLIT-ADJUSTED, while per-share costs are a
    NOMINAL-share concept — and the two do not mix: a stock like
    MNST shows split-adjusted closes near $0.02 in the late
    1990s, so $0.01/share on that price is a ~48% charge on the
    shares traded, vs ~0.4% on its real ~$2.50 nominal price then.
    Measured consequence: total cost drag 34.8% (capped) / 34.0%
    (uncapped) over 369 rebalances, mean 9.4bp/rebalance but
    median only 4.2bp — the mean is dragged by a few
    split-artifact rebalances (worst single rebalance 2.38%,
    driven by MNST at $0.021). The literal model therefore
    OVERSTATES true costs, i.e. the reported net figures are
    conservative; main() also prints a gross-of-cost (cost = 0)
    pass so the reader can see the gap (gross CAGR exceeds net
    by ~1.4pp in both modes: capped 25.68% vs 24.27%, uncapped
    27.72% vs 26.32%). A nominal-price panel would be needed to
    cost this exactly; none exists in the repo for 2000-2026.
    (D6) ELIGIBILITY. A stock is rankable at a rebalance date only
    if it has closes at t-252 and t-21 and at least 100 valid
    daily returns in the 126-day vol window. No zero-filling: a
    name with insufficient history simply is not ranked (this is
    also why the book starts only once 252 trading days exist).
    Names held across a rebalance whose daily return is missing
    mid-hold contribute via the mean over names with valid
    returns that day; a day with no valid held return earns 0.
  - Validation (ours vs published): NO published numbers exist
    (Part 1 is a pre-registration). The only author context figure
    is the uncapped live system's 2008 loss of -57.67% vs SPY
    -36.82% — a DELISTED-INCLUSIVE figure our universe cannot
    reproduce (see D1). Our 2008 anchor is reported in main() for
    both modes precisely so the gap is visible, not hidden. The
    author's pre-registered test is replicated in structure here:
    capped-vs-uncapped Sharpe comparison overall and in each of
    2000-2009 / 2010-2019 / 2020-2026 — but on OUR universe, so a
    pass here is evidence about the cap on large-cap survivors,
    NOT a pass of the author's test.

ALGORITHM INTUITION:
  Raw momentum concentrates: winners cluster in whatever sector is
  hot, so a "diversified" top-20 momentum book is often a single
  sector bet wearing a trench coat — and when that sector turns,
  the whole book turns with it (the author's 2008 experience: an
  uncapped momentum book lost 57.67% while SPY lost 36.82%). Dividing
  by 6-month volatility first tilts the ranking toward smooth
  risers over lottery tickets; the sector cap then forces the
  book to spread across at least 5 sectors, so no single sector
  shock can dominate. The bet is that momentum's edge lives in
  stock-specific continuation, not in sector continuation — cap
  the sector, keep the stock edge, cut the crash correlation.

WHEN IT WORKS:
  Sector-driven momentum episodes where one sector runs away and
  then reverses: the cap keeps the book from loading 10+ names
  into the hot sector, so the reversal costs a sleeve, not the
  book. Broad, multi-sector uptrends: the cap barely binds (the
  top 20 already span sectors) and the book keeps full momentum
  exposure. Vol-adjusted ranking helps in choppy markets where
  raw-return sorts load up on high-beta rebound names that
  whipsaw.

WHEN IT DOESN'T:
  Genuine single-sector regimes (e.g. a tech-led bull market
  where tech momentum IS the market): the cap forces 16+ names
  outside the leading sector, diluting the very signal being
  harvested, and the capped book lags the uncapped book for years.
  Crash legs where ALL sectors fall together (2008, 2020): the
  cap diversifies across sectors that are all correlated at 1 in
  a panic, so it softens nothing — the book still falls with the
  market, just from a broader base. Momentum winter / reversal
  regimes: no ranking tweak saves a momentum book when winners
  become losers en masse; the cap changes which losers you hold,
  not whether you hold losers.

PAPER-UNIQUE ITEMS:
  - Universe: 500 most-traded US stocks, ETFs excluded (ours:
    503 current S&P 500 constituents — see D1).
  - Signal: 12-1 momentum / 6-month volatility (ours: formation
    return P[t-21]/P[t-252]-1 over std of daily returns in the
    126 trading days ending t-21 — see D4).
  - Selection: top 20, equal weight; capped mode skips a stock
    whose Morningstar sector already has 4 names (ours: current
    sector map — see D2).
  - Rebalance every 21 trading days; sell whatever dropped off.
  - No stops, no market timing, always fully invested (cash
    earns 0 only on degenerate no-valid-return days).
  - Costs: $0.005/share commission + $0.005/share slippage
    (applied literally — see D5).
  - Pre-registered success test: capped Sharpe beats uncapped
    with 95% CI of improvement entirely above zero AND wins in
    at least 2 of 3 periods (2000-2009 / 2010-2019 / 2020-2026).
  - Author frame: Jan 3, 2000 – Jul 24, 2026, delisted included.
    Ours: first holding ~1996 (panel warmup), reported 2000+
    alongside full-window figures; panel ends 2026-10-09.

DRAWDOWN ANATOMY (this build — OBSERVED on the S&P 500
current-constituent panel, net of literal costs, full window
1996-01-03–2026-10-09; the survivorship bias in D1 means every
depth below is likely SHALLOWER than the author's
delisted-inclusive equivalent):
  - Worst episode, CAPPED: peak 2007-12-26 -> trough 2009-03-09,
    -55.02%. The GFC: the book held pre-crash winners into a
    15-month grind and rotated too slowly (21-day cadence) to
    dodge it. Note the capped peak predates the uncapped peak
    (2008-06-17) — the capped book was already underwater before
    the crisis intensified, so its worst episode is LONGER as
    well as marginally DEEPER than uncapped's -54.04%.
  - Worst episode, UNCAPPED: peak 2008-06-17 -> trough
    2009-03-09, -54.04%. Same crisis, same trough. The cap did
    NOT shallow the worst drawdown on this universe — capped
    -55.02% vs uncapped -54.04% — and 2008 calendar returns agree
    (capped -41.85% vs uncapped -40.13%, both far shallower than
    the author's delisted-inclusive -57.67%, exactly as D1's
    survivorship bias predicts).
  - Second episode, both modes: peak 2020-02-19 -> trough
    2020-03-23, capped -37.82% / uncapped -36.86%. The COVID
    crash: a one-month vertical drop that no 21-day rebalance
    can dodge; the cap again fails to help (marginally worse).
  - Third episode, CAPPED: peak 2018-09-04 -> trough 2018-12-24,
    -27.81% (Q4 2018 selloff). UNCAPPED third: peak 2000-03-06 ->
    trough 2000-05-23, -32.65% (dot-com unwind onset — the
    classic momentum failure, winners reversing within weeks).
  - Mechanism lesson: a 21-trading-day rebalance with a 1-day
    lag cannot dodge a crash leg — it can only limit how
    concentrated the book is when the leg starts. On this
    universe the cap's Sharpe edge comes from VOL reduction
    (22.65% vs 25.11% full-window), NOT from drawdown protection
    or return (CAGR trails: 24.27% vs 26.32% net). A cap that
    fails to shallow the worst episode has failed its main job
    even though its Sharpe is higher — that is the honest
    reading of these numbers.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (NO row added — sandbox
    only until promotion is approved).
  - Strategy-specific: run
    `python3 research/sandbox/sandbox_strategy_sectorcapmom.py`
    (per-mode CAGR/Vol/Sharpe/MaxDD, 2008 calendar return, the
    author's three subperiods, turnover, cost drag, and top
    drawdown episodes for capped vs uncapped).
  - Spec: docs/specs/sectorcapmom.md (NOT written — sandbox only;
    write on promotion).
  - Literature: docs/literature/ (NO PDF — web source, Substack
    article; rule text verified from the URL, see SOURCE).
  - Data: data/sp500_prices.parquet (Yahoo auto-adjusted closes,
    1995-01-03–2026-10-09, 503 current constituents) +
    data/sp500_sectors.csv (current sector map, 11 sectors).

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

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(os.path.dirname(_HERE))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from algo import Algo  # noqa: E402
from utils_plotting import compute_stats  # noqa: E402

N_PICKS = 20
SECTOR_CAP = 4
REBALANCE_DAYS = 21
MOM_LONG = 252  # 12 months of trading days
MOM_SKIP = 21  # skip most recent month
VOL_WINDOW = 126  # 6 months of trading days
MIN_VOL_RETURNS = 100
COST_PER_SHARE = 0.01  # $0.005 commission + $0.005 slippage, one-way

MODE_REGISTRY = {
    "capped": {
        "label": "HEADLINE (Torres rule): top 20 vol-adjusted 12-1 momentum, max 4 names per sector",
        "tickers": {"benchmark": "SPY", "cash": "CASH"},
        "universe": "data/sp500_prices.parquet (503 current S&P 500 constituents)",
        "sector_map": "data/sp500_sectors.csv (11 Morningstar-style sectors, current map)",
        "cap": SECTOR_CAP,
    },
    "uncapped": {
        "label": "CONTROL (author's live system): same signal and universe, top 20 with NO sector cap",
        "tickers": {"benchmark": "SPY", "cash": "CASH"},
        "universe": "data/sp500_prices.parquet (503 current S&P 500 constituents)",
        "sector_map": "data/sp500_sectors.csv (11 Morningstar-style sectors, current map)",
        "cap": None,
    },
}

_CACHE = {}


def _load():
    """Price panel + sector map. Index datetime64[ns], columns tickers."""
    if "panel" in _CACHE:
        return _CACHE["panel"], _CACHE["sectors"]
    px = pd.read_parquet(os.path.join(_ROOT, "data", "sp500_prices.parquet")).sort_index()
    px.index = pd.to_datetime(px.index).tz_localize(None)
    px.index = px.index.astype("datetime64[ns]")
    px = px[~px.index.duplicated(keep="first")]
    sec = pd.read_csv(os.path.join(_ROOT, "data", "sp500_sectors.csv"))
    # Drop unmapped tickers (DWDP: sector NaN) rather than letting a
    # NaN float act as a phantom 12th sector in cap accounting.
    sec = sec[sec["sector"].notna()]
    sectors = dict(zip(sec["ticker"], sec["sector"], strict=False))
    _CACHE["panel"] = px
    _CACHE["sectors"] = sectors
    return px, sectors


def _signals(px):
    """Vol-adjusted 12-1 momentum matrix (days x tickers), NaN where
    the stock lacks the required history. Signal at row t uses prices
    through t-21 only (formation ends at the skip boundary)."""
    mom = px.shift(MOM_SKIP) / px.shift(MOM_LONG) - 1.0
    rets = px.pct_change(fill_method=None)
    vol = rets.rolling(VOL_WINDOW).std(ddof=1).shift(MOM_SKIP)
    n_valid = rets.rolling(VOL_WINDOW).count().shift(MOM_SKIP)
    score = mom / vol
    score = score.where(n_valid >= MIN_VOL_RETURNS)
    score = score.where(mom.notna() & vol.notna() & (vol > 0))
    return score


def _pick(score_row, sectors, cap):
    """Top-20 names from one signal row (descending score, NaN dropped).
    With a cap, iterate in rank order and skip a name whose sector
    already holds `cap` names."""
    ranked = score_row.dropna().sort_values(ascending=False)
    if cap is None:
        return list(ranked.index[:N_PICKS])
    picked, counts = [], {}
    for t in ranked.index:
        s = sectors.get(t)
        if s is not None and counts.get(s, 0) >= cap:
            continue
        picked.append(t)
        if s is not None:
            counts[s] = counts.get(s, 0) + 1
        if len(picked) >= N_PICKS:
            break
    return picked


def _run_mode(mode, cost_per_share=COST_PER_SHARE):
    """Daily strategy returns + diagnostics for one mode.

    Rebalance dates: every 21 trading days starting at the first row
    with a computable signal (index 252). Signal at close t; the
    picked book is held over trading days t+1 .. t+21; the next
    signal fires at close t+21. Costs (D5) are applied as a wealth
    drag at the start of each holding period.
    """
    cfg = MODE_REGISTRY[mode]
    px, sectors = _load()
    score = _signals(px)
    first = MOM_LONG  # first row with formation + vol history
    reb_idx = list(range(first, len(px), REBALANCE_DAYS))
    # Daily returns panel (close-to-close; no fill across gaps).
    rets = px.pct_change(fill_method=None)
    n = len(px)
    wealth = np.ones(n)
    w_old = {}
    turnover_sum = 0.0
    cost_sum = 0.0
    n_reb = 0
    n_held_hist = []
    sector_span_hist = []
    holdings = {}  # ticker -> weight, active for current holding block
    for _ri, t in enumerate(reb_idx):
        picks = _pick(score.iloc[t], sectors, cfg["cap"])
        if not picks:
            continue
        w_new = {p: 1.0 / len(picks) for p in picks}
        # Cost drag at trade: 0.01 * |dw| / price(first holding day).
        trade_day = t + 1
        if trade_day < n:
            c = 0.0
            for tk in set(w_old) | set(w_new):
                dw = abs(w_new.get(tk, 0.0) - w_old.get(tk, 0.0))
                p = px.iloc[trade_day][tk]
                if dw > 0 and np.isfinite(p) and p > 0:
                    c += cost_per_share * dw / p
            cost_sum += c
        else:
            c = 0.0
        # One-way turnover: half the sum of absolute weight changes.
        to = sum(abs(w_new.get(k, 0.0) - w_old.get(k, 0.0)) for k in set(w_old) | set(w_new)) / 2.0
        turnover_sum += to
        n_reb += 1
        n_held_hist.append(len(picks))
        sector_span_hist.append(len({sectors.get(p) for p in picks if sectors.get(p)}))
        # Holding days t+1 .. t+21 (or to panel end). The cost drag
        # is applied multiplicatively to the FIRST holding day's
        # wealth step (applying it to wealth[trade_day] before this
        # loop would be overwritten by the assignment below).
        end = min(t + 1 + REBALANCE_DAYS, n)
        holdings = w_new
        for d in range(t + 1, end):
            day_rets = rets.iloc[d]
            vals = [day_rets[p] for p in holdings if p in day_rets and np.isfinite(day_rets[p])]
            wts = [holdings[p] for p in holdings if p in day_rets and np.isfinite(day_rets[p])]
            if vals and sum(wts) > 0:
                r = float(np.dot(wts, vals) / sum(wts))
            else:
                r = 0.0
            step = (1.0 + r) * (1.0 - c) if d == trade_day else (1.0 + r)
            wealth[d] = wealth[d - 1] * step if d > 0 else 1.0
        w_old = w_new
    # Rebuild a clean daily-return series from the wealth path: wealth
    # was only written on holding days, so forward-fill then diff.
    # (Pre-first-holding days stay at 1.0 and are trimmed below.)
    eq = pd.Series(wealth, index=px.index)
    # Days inside a holding block were set sequentially from the
    # previous day's wealth; days never written (gaps between blocks
    # cannot occur by construction) keep prior wealth via ffill.
    eq = eq.replace(0, np.nan).ffill()
    first_day = reb_idx[0] + 1
    eq = eq.iloc[first_day:]
    eq = eq / eq.iloc[0]
    diag = {
        "n_rebalances": n_reb,
        "mean_held": float(np.mean(n_held_hist)) if n_held_hist else 0.0,
        "mean_sectors": float(np.mean(sector_span_hist)) if sector_span_hist else 0.0,
        "mean_oneway_turnover": turnover_sum / n_reb if n_reb else 0.0,
        "total_cost_drag": cost_sum,
        "start": eq.index[0],
        "end": eq.index[-1],
        "n_days": int(len(eq)),
    }
    return eq, diag


def _drawdown_episodes(equity, top=3):
    """Top DISTINCT drawdown episodes as (peak date, trough date, depth)."""
    work = equity.copy()
    out = []
    for _ in range(top):
        peak = work.cummax()
        dd = work / peak - 1
        trough = dd.idxmin()
        depth = float(dd.loc[trough])
        if depth >= 0:
            break
        peak_date = work.loc[:trough].idxmax()
        out.append((peak_date, trough, depth))
        peak_val = work.loc[peak_date]
        after = work.loc[trough:]
        rec = after[after >= peak_val]
        end = rec.index[0] if len(rec) else work.index[-1]
        work.loc[peak_date:end] = np.nan
        work = work.ffill()
    return out


def _period_stats(equity, start, end):
    """CAGR/Sharpe/MaxDD of an equity slice, or None if too short."""
    sl = equity.loc[start:end]
    if len(sl) < 50:
        return None
    sl = sl / sl.iloc[0]
    st = compute_stats(sl)
    return st


def _sharpe_ci_note():
    return (
        "Author pre-registered test (structure replicated here, "
        "OUR universe): capped Sharpe > uncapped Sharpe with "
        "95% CI of improvement entirely above zero AND capped "
        "wins in >= 2 of 3 periods 2000-09 / 2010-19 / 2020-26. "
        "No CI is computed in this smoke test; the period "
        "win-count below is the checkable half."
    )


class SectorcapmomAlgo(Algo):
    """Algo-subclass wrapper (sandbox-only; the runner never sees it)."""

    SELF_LOADING = True

    def __init__(self, mode="capped", **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown sectorcapmom mode: {mode}")
        self.mode = mode

    @staticmethod
    def from_registry(mode, **kwargs):
        return SectorcapmomAlgo(mode=mode, **kwargs)

    def run(self, S=None, n_jobs=1, log_progress=True):
        eq, diag = _run_mode(self.mode, cost_per_share=COST_PER_SHARE)
        out = type("SectorcapmomResult", (), {})()
        out.mode = self.mode
        out.returns = eq.pct_change().fillna(0.0)
        out.equity = eq
        out.diag = diag
        return out


def run_mode(mode):
    return SectorcapmomAlgo.from_registry(mode).run()


def main():
    print("=" * 76)
    print("SECTOR-CAPPED MOMENTUM — Torres, WhatWorksInTrading, Oct 26, 2026")
    print("Vol-adjusted 12-1 momentum, top 20, 21-day rebalance; capped mode")
    print("max 4 names/sector vs uncapped control. NO author numbers exist")
    print("yet (Part 1 is a pre-registration) — every figure is OURS-ONLY")
    print("on current S&P 500 constituents (see D1 survivorship caveat).")
    print("=" * 76)
    px, sectors = _load()
    print(
        f"Panel: {px.index[0].date()} -> {px.index[-1].date()} "
        f"({len(px)} days, {px.shape[1]} tickers, "
        f"{len(set(sectors.values()))} sectors)"
    )
    results = {}
    for mode in MODE_REGISTRY:
        res = run_mode(mode)
        results[mode] = res
        st = compute_stats(res.equity)
        assert res.equity.notna().all() and (res.equity > 0).all(), "degenerate equity!"
        d = res.diag
        print(f"\n--- {mode} — {MODE_REGISTRY[mode]['label']} ---")
        print(f"  window {d['start'].date()} -> {d['end'].date()} ({d['n_days']} days)")
        print(
            f"  FULL  CAGR {st['CAGR'] * 100:6.2f}%  Vol {st['Vol'] * 100:5.2f}%  "
            f"Sharpe {st['Sharpe']:6.3f}  MaxDD {st['MaxDD'] * 100:6.2f}%  "
            f"final {res.equity.iloc[-1]:.2f}x"
        )
        eq00 = res.equity.loc["2000-01-03":] / res.equity.loc["2000-01-03":].iloc[0]
        st00 = compute_stats(eq00)
        print(
            f"  2000+ CAGR {st00['CAGR'] * 100:6.2f}%  Vol {st00['Vol'] * 100:5.2f}%  "
            f"Sharpe {st00['Sharpe']:6.3f}  MaxDD {st00['MaxDD'] * 100:6.2f}%  "
            f"final {eq00.iloc[-1]:.2f}x"
        )
        # 2008 anchor vs author's uncapped -57.67% (delisted-inclusive).
        y08 = res.equity.loc["2008"]
        r08 = float(y08.iloc[-1] / y08.iloc[0] - 1) if len(y08) > 1 else np.nan
        print(f"  2008 calendar return {r08 * 100:6.2f}%  (author uncapped live, delisted-inclusive: -57.67%)")
        for label, s, e in [
            ("2000-2009", "2000-01-01", "2009-12-31"),
            ("2010-2019", "2010-01-01", "2019-12-31"),
            ("2020-2026", "2020-01-01", "2026-10-09"),
        ]:
            pst = _period_stats(res.equity, s, e)
            if pst is not None:
                print(
                    f"  {label}: CAGR {pst['CAGR'] * 100:6.2f}%  "
                    f"Sharpe {pst['Sharpe']:6.3f}  "
                    f"MaxDD {pst['MaxDD'] * 100:6.2f}%"
                )
        print(
            f"  rebalances {d['n_rebalances']}  mean held "
            f"{d['mean_held']:.1f} names spanning {d['mean_sectors']:.1f} "
            f"sectors  mean one-way turnover/rebalance "
            f"{d['mean_oneway_turnover'] * 100:.1f}%  total cost drag "
            f"{d['total_cost_drag'] * 100:.3f}%"
        )
        for pk, tr, dep in _drawdown_episodes(res.equity):
            print(f"  DD episode: peak {pk.date()} -> trough {tr.date()}  {dep * 100:6.2f}%")
        # Gross-of-cost pass: same picks, no cost drag (D5 shows the
        # literal $/share model overstates costs on split-adjusted
        # prices, so net figures are conservative).
        geq, _gdiag = _run_mode(mode, cost_per_share=0.0)
        gst = compute_stats(geq)
        print(
            f"  GROSS (cost=0) CAGR {gst['CAGR'] * 100:6.2f}%  "
            f"Sharpe {gst['Sharpe']:6.3f}  MaxDD {gst['MaxDD'] * 100:6.2f}%"
        )
    # Head-to-head: capped vs uncapped on the author's three periods.
    print("\n--- CAPPED vs UNCAPPED (author's pre-registered structure) ---")
    wins = 0
    for label, s, e in [
        ("2000-2009", "2000-01-01", "2009-12-31"),
        ("2010-2019", "2010-01-01", "2019-12-31"),
        ("2020-2026", "2020-01-01", "2026-10-09"),
    ]:
        pc = _period_stats(results["capped"].equity, s, e)
        pu = _period_stats(results["uncapped"].equity, s, e)
        if pc and pu:
            w = "capped wins" if pc["Sharpe"] > pu["Sharpe"] else "uncapped wins"
            if pc["Sharpe"] > pu["Sharpe"]:
                wins += 1
            print(f"  {label}: capped Sharpe {pc['Sharpe']:6.3f} vs uncapped {pu['Sharpe']:6.3f} — {w}")
    print(
        f"  Period win-count: capped {wins}/3 "
        f"(author test needs >= 2/3 AND a 95% CI above zero — "
        f"CI not computed in this smoke test)."
    )
    print("  " + _sharpe_ci_note())
    print("\nDone.")


if __name__ == "__main__":
    main()
