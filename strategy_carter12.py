#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
David Alan Carter, "The 12% Solution" (CreateSpace, Sep 2017).

A monthly two-sleeve ETF rotation: 60% of capital in the best 3-month
momentum equity ETF (picked from SPY/QQQ/IWM/MDY), 40% in the best 3-month
momentum bond ETF (picked from TLT/JNK). A cash trigger parks the 60%
equity leg in SHY whenever all four equity ETFs are negative on 3-month
momentum. Signals on the last tradable day of each month, positions held
until the next month's signal, executed the next trading day.

SOURCE:
  - Book: David Alan Carter, "The 12% Solution" (CreateSpace, Sep 2017).
    Rules reconstructed from secondary summaries: Jason Kelly's
    shepherd.com review and the DividendGrowthForum thread. No copy of the
    book's text was used; the algorithm below restates the rules in the
    implementer's own words.
  - Replication status: LABELED RECONSTRUCTION (rules from secondary
    summaries, never verified against the book itself).
  - What was implemented:
    - Universe: SPY, QQQ, IWM, MDY (equity sleeve); TLT, JNK (bond sleeve);
      SHY (cash parking). All prices are Yahoo adjusted closes (total
      return), loaded from data/taa_prices.csv.
    - Signals on the last tradable day of each month M: 3-month momentum
      = P[M]/P[M-3]-1 on month-end closes (calendar months, PIT only).
    - Equity leg (60%): top-1 of the four equity ETFs by 3m momentum.
      Cash trigger: if all four have negative 3m momentum, the 60% goes
      to SHY instead.
    - Bond leg (40%): top-1 of TLT/JNK by 3m momentum. No cash trigger on
      the bond leg.
    - Execution: weights decided at month-end close apply from the next
      trading day (single B_d.shift(1)); no double-shifting.
    - No weights before the first month-end with full 3m momentum for all
      six ranked ETFs (no zero-filling through warmup).
  - Our deviations / assumptions:
    - 3-month momentum on calendar-month month-end closes (mc/mc.shift(3)).
      A 63-trading-day lookback is materially identical; we use the
      monthly cadence to match the book's monthly rebalance.
    - The cash-trigger phrasing varies between summaries: the implementable
      spec used here is "all four equity ETFs negative on 3m momentum".
      One secondary summary instead phrases it relative ("none of the four
      outperform SHY's 3m momentum"). __main__ prints a diagnostic counting
      months where the two phrasings disagree (see PAPER-UNIQUE ITEMS).
    - JNK price history starts Dec 2007 (Yahoo adjusted), so the first
      tradeable signal is Mar 31, 2008 (positions effective Apr 1, 2008).
      The book's 10-year window (likely ~2007-2017) therefore starts a few
      months earlier than ours.
    - 2 bps costs on turnover (our assumption; the book's numbers are
      gross). Negligible at ~1-2 rebalance trades per month.
    - "Next-day-open execution" is modeled with exactly one shift, applied
      in the returns (Convention A): res.B holds the weights decided at
      each month-end close (unshifted); portfolio returns use
      B_d.shift(1), so positions earn returns from the next trading day.
      This matches run_all_strategies.py's own `(B.shift(1) * (X-1))`
      formula, so full-library numbers carry the same single-day lag —
      no double-shift anywhere. No intraday open-price modeling.
    - All-NaN panel rows (US market holidays when the market was fully
      closed, plus stub weekend/future rows) are dropped before return
      math. Without this, pct_change(fill_method=None) zeroes the
      multi-day return spanning each holiday (e.g. Wed->Fri over
      Thanksgiving records 0%), which flattered this backtest by ~1pp
      CAGR and ~4pp MaxDD in testing. Most library strategies do not do
      this; their raw-panel numbers are not directly comparable.
  - Validation: ours (2008-03-31 signals -> 2026-10-09, 2 bps costs,
    single B_d.shift(1) in returns, holiday rows dropped):
    CAGR 12.06% / Sharpe 1.03 / MaxDD -20.48% (full window); book-window
    CAGR to 2017-09-30: 14.13% (book claims ~12%/yr over 10 years);
    2008 (Mar 31 -> Dec 31): +9.13% vs SPY -30.32% over the same window
    (book: +10.9% vs -36.8% full-calendar); Great Recession MaxDD -11.39%
    (independent backtest: 11.7%); 2020: +36.93% (independent backtest:
    +40.6%). See data/carter12_validation.csv. Windows differ from the
    published claims (ours is forced to start Mar 2008 by JNK's Dec-2007
    inception); strategy-side figures match the published claims closely.
    Without the holiday-row drop (raw panel, as most library strategies
    use), the same code prints 13.11% / 1.17 / -16.59% — the ~1pp gap is
    the zeroed holiday-spanning returns, documented above.
  - Execution accounting / cost policy (fixed 2026-11-14, #177 pattern):
    the 2 bps cost on turnover was ALREADY in the honest engine
    (run_daily_direct's port returns subtract turnover*COST_BPS; main()
    reads those same costed returns) — it was never validation-only.
    What the runner saw was different: it recomputed returns from plain
    close-to-close X and never saw the cost, so it printed 11.92% vs the
    honest 11.81% (2008-03-31 -> 2026-11-10). DECISION (stated, not
    silent): keep the 2 bps cost assumption — the book's numbers are
    gross, the cost is ours — and now apply it to the runner too, by
    encoding the exact costed honest daily return into X (fill-aware X).
    Runner-after equals the honest costed figures; see PAPER-UNIQUE
    ITEMS. If the cost assumption is ever dropped, remove COST_BPS
    from the honest engine, not from the encoding.

ALGORITHM INTUITION:
  A 60/40 portfolio whose sleeves both chase recent strength. The equity
  leg rides whichever broad market segment is leading (large-cap SPY,
  Nasdaq-100 QQQ, small-cap IWM, mid-cap MDY) on a 3-month clock — fast
  enough to rotate into leadership, slow enough to ignore noise. The bond
  leg does the same between duration (TLT) and credit (JNK): risk-on months
  favor JNK, risk-off months favor TLT. The cash trigger is the drawdown
  guard: when every equity sleeve is falling, parking the equity leg in
  SHY converts a grinding bear market into a flat line, while the 40% bond
  leg still earns the crisis bid (usually TLT). The bet is that 3-month
  relative strength persists one more month, and that breadth collapse
  (all four negative) marks the months where equity exposure has negative
  expected value.

WHEN IT WORKS:
  Persistent leadership regimes: one equity style leads for several
  months (e.g. QQQ through 2020, small-caps in 2013) — the 3m ranker
  latches on and compounds. Falling-rate bears: the cash trigger sidesteps
  the equity leg while TLT's crisis bid pays the bond leg (2008).
  Range-bound chop with a clear leader: rotation harvests the dispersion.
WHEN IT DOESN'T:
  Whipsaw leadership: the 3m ranker buys last month's winner just as it
  reverses (2015-2016 style chop) — rotation drag vs buy-and-hold. Rising-
  rate bears (2022): the cash trigger parks equities in SHY, but both bond
  candidates fall too (TLT -31%), and the 40% bond leg has no cash option.
  V-shaped crashes (2020): the monthly cadence is mid-crash before the
  trigger fires, then slow to re-enter. Concentration: holding ONE equity
  ETF at 60% (often QQQ) can underperform a diversified 60% in regime
  transitions.

PAPER-UNIQUE ITEMS:
  - Asymmetric two-sleeve momentum: 60% equity / 40% bond, each sleeve
    independently ranks its own universe by 3m momentum — not a single
    cross-asset rank.
  - Winner-take-all within sleeves: the full 60% goes to ONE equity ETF,
    the full 40% to ONE bond ETF (no equal-weighting, no risk parity).
  - Cash trigger ONLY on the equity leg and only on an absolute-momentum
    breadth condition (all four negative), never relative to each other.
  - The bond leg always stays invested (TLT or JNK) — per the summaries,
    "no cash trigger is needed for the hedge trade".
  - Monthly rebalance, 2-4 trades a month by construction.
  - Execution accounting (#177 pattern, 2026-11-14): the honest
    portfolio return is (B.shift(1) * (X-1)).sum() MINUS 2 bps on
    turnover; the runner recomputes the same expression WITHOUT the
    cost from plain X, so it overstated returns by ~2 bps per
    rebalance. The EXACT costed honest daily return is now encoded
    uniformly into X (fill-aware X) and res.equity_net carries the
    honest costed equity, so runner and honest agree to machine
    precision. Cost policy (explicit): 2 bps on traded value, our
    assumption, book numbers gross — kept, and now applied to the
    runner too.
  - Trigger-phrasing diagnostic: in __main__ we also compute the alternate
    relative phrasing (all four 3m momentums < SHY's 3m momentum) and report
    how many signal months disagree. If disagreement is rare, the
    reconstruction is robust to the phrasing ambiguity.

DRAWDOWN ANATOMY (all [observed], signals 2008-03-31 -> 2026-10-09,
holiday rows dropped, single shift in returns):
  - Nov 2021 - Mar 2023: -20.48% (peak 2021-11-19, trough 2023-03-17; the
    worst episode). Cause: 2022 inflation/rate-shock bear. Mechanism:
    entered 2022 in 60% QQQ / 40% TLT (Nov-Dec 2021 signals); the cash
    trigger fired at the Jan 31, 2022 signal -> 60% SHY + 40% JNK from
    February, but the 40% bond leg has no cash option and JNK fell ~14%
    into the credit selloff. Brief re-risk whipsaws (IWM 60% at the Jul
    2022 signal, MDY 60% at Nov-Dec 2022) extended the episode into early
    2023. Calendar 2022: -16.86%. Lesson: the strategy's one-sided cash
    trigger leaves the bond sleeve fully exposed to rising-rate regimes.
  - Feb 2020 - Mar 2020: -15.13% (peak 2020-02-19, trough 2020-03-18).
    Cause: COVID flash crash. Mechanism: monthly cadence — the Feb 28
    signal held 60% QQQ / 40% TLT through the March crash; the trigger
    fired at the Mar 31 signal (60% SHY / 40% TLT through April, missing
    part of the rebound), re-entering 60% QQQ at the Apr 30 signal. The
    strategy still finished 2020 at +36.93% on the QQQ/JNK rally.
  - Jun 2008 - Jul 2008: -11.39% (peak 2008-06-05, trough 2008-07-15; the
    Great Recession episode). Cause: GFC grinding bear, pre-Lehman.
    Mechanism: Apr-Jul 2008 signals held 60% equity (MDY/QQQ/IWM rotation)
    + 40% JNK; the cash trigger first fired at the Aug 29 signal (60% SHY
    + 40% TLT from Sep 1), sidestepping the Sep-Dec crash and riding TLT's
    crisis bid through Feb 2009. Re-entered 60% QQQ / 40% JNK at the Mar
    31, 2009 signal, catching the rebound (+45.27% in 2009). 2008
    (Mar 31 -> Dec 31): +9.13% vs SPY -30.32% over the same window.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (add a "carter12" row — not
    done here; integration is the parent's)
  - Full library run: data/final_summary_report.csv (after the next
    full-library run picks this file up)
  - Strategy-specific: data/carter12_validation.csv (written by __main__:
    full-window stats, 2008/2020 calendar returns, Great Recession MaxDD,
    trigger-phrasing diagnostic)
  - Plots: plots/strategy_carter12_carter12.png (dashboard)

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

import numpy as np
import pandas as pd

from algo import Algo
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["IWM", "JNK", "MDY", "QQQ", "SHY", "SPY", "TLT"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["carter12_validation.csv", "taa_prices.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
TAA_PRICES = os.path.join(DATA, "taa_prices.csv")

MOM_MONTHS = 3  # 3-month momentum lookback (calendar months, month-end)
EQ_W = 0.60  # equity-sleeve weight
BOND_W = 0.40  # bond-sleeve weight
COST_BPS = 0.0002  # 2 bps on traded value (our assumption)

# Per-algorithm ticker roles (roles are per-algorithm, not global).
_TICKERS = {
    "equity1": "SPY",  # large-cap equity candidate
    "equity2": "QQQ",  # Nasdaq-100 equity candidate
    "equity3": "IWM",  # small-cap equity candidate
    "equity4": "MDY",  # mid-cap equity candidate
    "bond1": "TLT",  # long-Treasury bond candidate
    "bond2": "JNK",  # high-yield bond candidate
    "cash": "SHY",  # cash parking for the equity leg's trigger
}
EQUITY_ROLES = ["equity1", "equity2", "equity3", "equity4"]
BOND_ROLES = ["bond1", "bond2"]
CASH_ROLE = "cash"

CARTER12_MODE_REGISTRY = {
    "carter12": {
        "tickers": _TICKERS,
        "label": (
            'Carter "The 12% Solution" (2017): 60% top-1-of-4 equity '
            'by 3m momentum, 40% top-1-of-2 bond by 3m momentum; '
            'all-four-negative cash trigger -> SHY'
        ),
        "citation": (
            "Labeled reconstruction from secondary summaries "
            "(Jason Kelly shepherd.com; DividendGrowthForum). "
            "Book claims ~12%/yr over 10 years; 2008 +10.9% vs "
            "SPY -36.8%."
        ),
    },
}

MODE_REGISTRY = CARTER12_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"Carter12": ["carter12"]}


class Carter12(Algo):
    """David Alan Carter "The 12% Solution" (2017), labeled reconstruction."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode="carter12", **kwargs):
        key = mode.lower()
        if key not in CARTER12_MODE_REGISTRY:
            raise ValueError(f"Unknown Carter12 mode: {mode}")
        cfg = CARTER12_MODE_REGISTRY[key].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return Carter12(tickers=tickers, mode=key, **kwargs)

    def __init__(self, tickers, mode="carter12", **kwargs):
        super().__init__(min_history_months=6, **kwargs)
        self.tickers = dict(tickers)
        self.mode = mode
        self.equity_tickers = [self.tickers[r] for r in EQUITY_ROLES]
        self.bond_tickers = [self.tickers[r] for r in BOND_ROLES]
        self.cash_ticker = self.tickers[CASH_ROLE]
        self.universe = self.equity_tickers + self.bond_tickers + [self.cash_ticker]

    def required_tickers(self):
        return list(self.universe)

    def _load_prices(self):
        px = pd.read_csv(TAA_PRICES, index_col=0, parse_dates=True)
        px = px.sort_index().astype(float)
        px = px[px.index.dayofweek < 5]  # trading days only
        missing = [t for t in self.universe if t not in px.columns]
        if missing:
            raise ValueError(f"taa_prices.csv missing columns: {missing}")
        px = px[self.universe]
        # Drop stub rows (weekends/holidays/future dates) where the whole
        # universe is NaN — they would otherwise become phantom month-ends.
        px = px.dropna(how="all")
        if px[self.universe].isna().all().any():
            empty = [t for t in self.universe if px[t].isna().all()]
            raise ValueError(f"taa_prices.csv has no data for: {empty}")
        return px

    def _compute_monthly_weights(self, px):
        # Last tradable day of each month = signal dates (no lookahead).
        months = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).index
        mc = px.loc[months]
        mom = mc / mc.shift(MOM_MONTHS) - 1.0  # 3m momentum, PIT

        cols = list(self.universe)
        B = pd.DataFrame(0.0, index=months, columns=cols)
        trig_diag = []  # (date, abs_trigger, rel_trigger) for the phrasing diagnostic

        for rdate in months:
            mrow = mom.loc[rdate]
            eq = mrow[self.equity_tickers]
            bd = mrow[self.bond_tickers]
            if eq.isna().any() or bd.isna().any():
                continue  # insufficient history: no weights (no zero-fill)
            if not np.isfinite(px.loc[rdate, self.cash_ticker]):
                continue

            # Cash trigger (spec phrasing): all four equity 3m momentums < 0.
            abs_trigger = bool((eq < 0).all())
            # Alternate phrasing from a secondary summary: none of the four
            # outperform SHY's 3m momentum. Diagnostic only.
            rel_trigger = bool((eq < mrow[self.cash_ticker]).all())
            trig_diag.append((rdate, abs_trigger, rel_trigger))

            if abs_trigger:
                eq_pick = self.cash_ticker
            else:
                eq_pick = eq.idxmax()
            bd_pick = bd.idxmax()

            B.loc[rdate, eq_pick] = EQ_W
            B.loc[rdate, bd_pick] = BOND_W

        trig_diag = pd.DataFrame(trig_diag, columns=["date", "abs_trigger", "rel_trigger"])
        if not trig_diag.empty:
            trig_diag = trig_diag.set_index("date")

        # Trim pre-history: no weights before the first valid signal.
        active = B.sum(axis=1) > 1e-12
        if not active.any():
            return B, trig_diag
        first_r = B.index[active][0]
        B = B.loc[first_r:].reindex(months).ffill().fillna(0.0)

        sums = B.sum(axis=1)
        bad = (sums > 1e-12) & ~np.isclose(sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"Carter12 weights do not sum to 1.0. First bad: {B.index[bad][0]}")
        return B, trig_diag

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0) -> AlgoResult:
        px = prices_daily if prices_daily is not None else self._load_prices()
        B_m, trig_diag = self._compute_monthly_weights(px)
        self._trig_diag = trig_diag
        start = B_m[B_m.sum(axis=1) > 1e-12].index.min()
        px = px.loc[start:].sort_index()
        cols = list(self.universe)
        X_d = px[cols].pct_change(fill_method=None).add(1.0).fillna(1.0)
        # Convention A: B_d[t] holds the weights DECIDED at close t
        # (unshifted). The single execution lag is applied once, in the
        # returns: positions decided at month-end close earn returns from
        # the next trading day. NOT double-shifted.
        B_d = B_m.reindex(px.index).ffill().fillna(0.0)
        B_s = B_d.shift(1).fillna(0.0)
        turnover = B_s.diff().abs().sum(axis=1).fillna(0.0) / 2.0
        port = (B_s * (X_d - 1.0)).sum(axis=1) - turnover * COST_BPS
        # Fill-aware X (#177 pattern, fixed 2026-11-14): the runner
        # recomputes (B.shift(1)*(X-1)) from plain close-to-close X and
        # never sees the 2 bps turnover cost that the honest `port`
        # return above subtracts. Encode the EXACT costed honest daily
        # return R[d] uniformly into X_d[d] so the runner's
        # (B.shift(1)*(X-1)) reproduces the honest costed equity to
        # machine precision. (B sums to 1.0 on every row here, so w_sum
        # is 1.0 except day 0, where R is 0 by construction — no
        # cash-mismatch days expected.)
        equity = (1.0 + port).cumprod() * initial_wealth
        equity_net = equity / equity.iloc[0] * initial_wealth
        honest_rets = equity_net.pct_change().fillna(0.0)
        B_shifted = B_d.shift(1)
        n_cash_mismatch = 0
        for day in X_d.index:
            R = honest_rets.loc[day]
            w_sum = float(B_shifted.loc[day].sum())
            if w_sum > 1e-12:
                X_d.loc[day] = 1.0 + R / w_sum
            elif abs(R) > 1e-12:
                # B=0 so the runner records 0, but the honest return is
                # non-zero. Cannot be encoded with zero weights; the
                # runner will miss it. (Rare.)
                n_cash_mismatch += 1
        res = AlgoResult(X_d.loc[equity.index], B_d.loc[equity.index], initial_wealth=initial_wealth)
        res.mode = self.mode
        res.execution = "open"
        res.equity_net = equity_net
        res.n_cash_mismatch_days = n_cash_mismatch
        res.turnover_ = turnover
        res.port_rets_ = port
        return res

    def run(self, S=None, n_jobs=1, log_progress=True):
        return self.run_daily_direct(S)


__all__ = ["Carter12", "CARTER12_MODE_REGISTRY", "MODE_REGISTRY"]


def _maxdd_window(equity, start, end):
    eq = equity.loc[start:end]
    dd = eq / eq.cummax() - 1.0
    trough = dd.idxmin()
    peak = eq.loc[:trough].idxmax()
    return float(dd.min()), peak.date(), trough.date()


def main():
    import warnings

    warnings.filterwarnings("ignore")
    from utils_plotting import compute_stats, plot_standard_dashboard

    rows = []
    for mode in CARTER12_MODE_REGISTRY:
        print(f"\n--- {mode}: {CARTER12_MODE_REGISTRY[mode]['label']} ---", flush=True)
        algo = Carter12.from_registry(mode)
        res = algo.run(None)
        port = res.port_rets_.dropna()
        eq = (1.0 + port).cumprod()
        eq.index = pd.to_datetime(eq.index)

        s = compute_stats(eq)
        spy = algo._load_prices()["SPY"]
        spy_eq = (1.0 + spy.pct_change(fill_method=None).fillna(0.0)).cumprod().loc[eq.index]
        spy_s = compute_stats(spy_eq / spy_eq.iloc[0])

        r2008 = float(eq.loc["2008"].iloc[-1] / eq.loc["2008"].iloc[0] - 1)
        r2008_spy = float(spy_eq.loc["2008"].iloc[-1] / spy_eq.loc["2008"].iloc[0] - 1)
        r2020 = float(eq.loc["2020"].iloc[-1] / eq.loc["2020"].iloc[0] - 1)
        r2020_spy = float(spy_eq.loc["2020"].iloc[-1] / spy_eq.loc["2020"].iloc[0] - 1)
        gfc_dd, gfc_peak, gfc_trough = _maxdd_window(eq, "2008-01-01", "2009-12-31")
        gfc_dd_spy, _, _ = _maxdd_window(spy_eq, "2008-01-01", "2009-12-31")
        s10 = compute_stats(eq.loc[:"2017-09-30"])  # approx book window end

        # Cash-trigger phrasing diagnostic.
        td = getattr(algo, "_trig_diag", pd.DataFrame())
        n_sig = len(td)
        n_dis = int((td["abs_trigger"] != td["rel_trigger"]).sum()) if n_sig else 0

        # Current holdings snapshot.
        last_sig = res.B[res.B.sum(axis=1) > 1e-12].index.max()
        hold = res.B.loc[last_sig]
        hold = hold[hold > 1e-9].to_dict()

        print(f"  window        {eq.index[0].date()} -> {eq.index[-1].date()} (first signal {(eq.index[0]).date()})")
        print(f"  full window   CAGR {s['CAGR']:7.2%}  Sharpe {s['Sharpe']:5.2f}  MaxDD {s['MaxDD']:7.2%}")
        print(f"  SPY same win. CAGR {spy_s['CAGR']:7.2%}  Sharpe {spy_s['Sharpe']:5.2f}  MaxDD {spy_s['MaxDD']:7.2%}")
        print(f"  book-window   CAGR {s10['CAGR']:7.2%} ({s10['Start']} -> {s10['End']})  [book claims ~12%/yr]")
        print(
            f"  2008 (from first signal 03-31) strategy {r2008:7.2%}  "
            f"vs SPY {r2008_spy:7.2%}  "
            f"[book: +10.9% vs -36.8% full-calendar 2008]"
        )
        print(f"  calendar 2020 strategy {r2020:7.2%}  vs SPY {r2020_spy:7.2%}  [indep. backtest: +40.6%]")
        print(
            f"  GFC MaxDD     strategy {gfc_dd:7.2%} (peak {gfc_peak}, "
            f"trough {gfc_trough})  vs SPY {gfc_dd_spy:7.2%}  "
            f"[indep. backtest: 11.7% vs ~47.6%]"
        )
        print(f"  trigger phrasing: {n_dis}/{n_sig} signal months disagree (absolute-negative vs SHY-relative)")
        print(f"  latest signal ({last_sig.date()}): " + ", ".join(f"{k} {v:.0%}" for k, v in hold.items()))

        rows.append(
            {
                "mode": mode,
                "start": str(eq.index[0].date()),
                "end": str(eq.index[-1].date()),
                "CAGR": round(float(s["CAGR"]), 6),
                "Sharpe": round(float(s["Sharpe"]), 4),
                "MaxDD": round(float(s["MaxDD"]), 6),
                "CAGR_SPY_same_window": round(float(spy_s["CAGR"]), 6),
                "MaxDD_SPY_same_window": round(float(spy_s["MaxDD"]), 6),
                "CAGR_to_2017-09-30": round(float(s10["CAGR"]), 6),
                "ret_2008": round(r2008, 6),
                "ret_2008_SPY": round(r2008_spy, 6),
                "ret_2020": round(r2020, 6),
                "ret_2020_SPY": round(r2020_spy, 6),
                "GFC_MaxDD": round(gfc_dd, 6),
                "GFC_MaxDD_SPY": round(gfc_dd_spy, 6),
                "GFC_peak": str(gfc_peak),
                "GFC_trough": str(gfc_trough),
                "trigger_phrasing_disagreements": n_dis,
                "trigger_signal_months": n_sig,
                "notes": (
                    "labeled reconstruction; 2bps costs; signals last "
                    "tradable day, next-day execution (1 shift); JNK "
                    "history starts Dec 2007 so first signal 2008-03-31; "
                    "ret_2008 is 2008-03-31 -> 2008-12-31, not full "
                    "calendar 2008"
                ),
            }
        )

        out = os.path.join(HERE, "plots", f"strategy_carter12_{mode}.png")
        os.makedirs(os.path.dirname(out), exist_ok=True)
        try:
            plot_standard_dashboard(eq, spy_eq, port_rets=port, weights=res.B, title=f'Carter "12% Solution" — {mode}')
            import matplotlib

            matplotlib.use("Agg")
            import matplotlib.pyplot as plt

            plt.savefig(out, dpi=110, bbox_inches="tight")
            plt.close()
            print(f"  plot: {out}")
        except Exception as e:
            print(f"  plot skipped: {e}")

    out_path = os.path.join(DATA, "carter12_validation.csv")
    pd.DataFrame(rows).to_csv(out_path, index=False)
    print(f"\nWrote {out_path}")


if __name__ == "__main__":
    main()
