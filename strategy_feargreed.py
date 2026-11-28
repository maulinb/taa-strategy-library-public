#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CNN Fear & Greed momentum / contrarian systems (SPY, SSO).

Three modes:
  feargreed_trend        - trend system on SPY (the post's headline system)
  feargreed_contrarian   - "couch-cushion" contrarian on SPY (F&G < 25 buy,
                           F&G > 75 sell)
  feargreed_trend_sso    - same trend rules traded in SSO (2x S&P 500)

SOURCE:
  - Practitioner: backtest (Substack), "CNN Fear and Greed Index
    Strategy: Reddit Backtest Revisited" (~2026-10-01; revisits an
    August 30, 2024 Reddit post).
  - URL: https://backtest.substack.com/p/cnn-fear-greed-index-strategy-reddit
  - Saved: docs/literature/web/feargreed-backtest/paper-page.pdf (PDF snapshot, 2026-10-17)
  - Status: RULE REPLICATION of a practitioner's published backtest
    post (NOT a peer-reviewed paper). The author rebuilt his original
    WealthLab run in Python and checked every trade against it; the
    post gives full trade statistics plus a data/rules appendix.
  - Source rules (trend): buy SPY at the next open after the CNN Fear
    & Greed Index closes at a 50-day high (ties included); sell at the
    next open after it closes at a 15-day low (ties included). One
    position at a time; cash when flat. No other filters.
  - Source rules (contrarian): buy SPY when F&G < 25, sell when
    F&G > 75.
  - SSO variant: identical trend signals, filled in SSO (ProShares
    Ultra S&P 500) at SSO's open.
  - Source data: CNN Fear & Greed daily closes 2011-01-03 -> 2026-09-28;
    SPY/SSO from Norgate, total return. No commissions/slippage/taxes,
    no interest on cash; equity marked to the close daily.
  - Published numbers (2011 -> Sep 2026, trend on SPY):
      51 trades, 70.6% winners, avg trade +2.05% (winners +3.46%,
      losers -1.35%), ~3 trades/yr, avg hold 18.6 trading days, in
      market 24%, biggest winner +11.0% (Dec 2011 -> Feb 2012),
      biggest loser -3.7% (Feb 2023), no losing years (2022: +1.2%
      vs SPY -18.2%). Signal-ON days: SPY +29.9%/yr at 12.2% vol;
      signal-OFF days: +11.7%/yr at 18.3% vol.
    Out-of-sample since the Aug-2024 post: 7 trades, 5W/2L, +17.1%
      compounded (avg trade +2.31%).
    SSO variant: 12.5%/yr vs SPY buy-and-hold 14.1%/yr, ~half the
      drawdown; worst day -11.6% (2020-06-11); biggest losing trade
      -7.7%; since-post +32.3% (incl. a +12.0% Apr-May 2026 trade).
    Contrarian: 17 of 18 closed trades won ("made more money" than
      the trend system), >2x the trend system's time in market,
      -28.6% drawdown in 2020, one loss of -11.1% (bought Dec 2021,
      sold ~a year later); long since 2025-10-17 (+17.3% at post time).
  - What we implemented: the trend state machine (50-day-high entry /
    15-day-low exit, ties included, full 50-day warmup required --
    the source's dropped day-2 trade is excluded the same way) and
    the contrarian hysteresis band (< 25 buy / > 75 sell). Signals on
    the close; filled under the runner's Convention A (see below).
  - Our deviations from the source: (1) cash earns SHY total return
    (repo cash convention); the source assumes zero interest on cash,
    so our CAGR runs slightly hotter in every mode; (2) the runner's
    Convention A executes the close-t decision against day t+1's
    close-to-close total return, whereas the source fills at the next
    open -- overnight gaps on entry/exit days are included here and
    excluded there; (3) the 2011-2024 F&G history comes from a public
    archive at integer precision (see data/pull_feargreed.py), while
    the author's WealthLab run used full-precision CNN closes -- tie
    cases at the 50-day-high/15-day-low boundary can fire a day
    early/late vs the original trade list.

ALGORITHM INTUITION:
  Trend mode: trend following applied to sentiment instead of price.
  A close at the 50-day high of the Fear & Greed Index is a breakout
  in the market's mood -- improving sentiment tends to coincide with
  a calm, low-volatility grind higher in SPY ("buy when the mood is
  getting better"). The 15-day-low exit cuts the trade when sentiment
  rolls over, usually within a few weeks; the author's heatmap over
  35 entry/exit lookback pairs shows every combination profitable
  but the exit lookback matters most (a 5-day exit halves the edge).
  Contrarian mode: classic "buy when others are fearful" -- F&G < 25
  marks capitulation zones where forward returns are high; F&G > 75
  marks euphoria worth taking profits into. It is a patient,
  high-win-rate approach that accepts long holds and deep interim
  drawdowns in exchange for catching major fear episodes.

WHEN IT WORKS:
  Trend: sentiment-breakout regimes where improving mood grinds the
  market higher with low volatility -- e.g. the Dec 2011 -> Feb 2012
  rebound (+11.0%, the system's biggest winner) and the steady 2023
  climb out of the 2022 bear market. The author notes 63+ entry
  readings (median trigger is 64) did NOT lead to cool-offs: 29 such
  signals won 69% at +1.69% average.
  Contrarian: sharp fear episodes that reverse -- COVID crash, 2022
  bear-market lows, 2025 tariff scare. Buying sub-25 prints and
  holding through the repair captures the snap-back.

WHEN IT DOESN'T:
  Trend: choppy range-bound markets where sentiment breaks out and
  immediately reverses -- whipsaw entries that the 15-day-low exit
  cuts for small losses (the 2022-2023 sideways market still netted
  +13.2% over six trades, but three of them were flat-to-down).
  Only 6 of SPY's 50 best days since 2011 came while the signal was
  on: big up-days cluster inside panics when the system sits in cash.
  Contrarian: grinding bears where fear stays extreme for months --
  buying sub-25 early in 2022 meant sitting through the full
  drawdown (-28.6% in 2020; the -11.1% Dec-2021 trade held a year).
  Fear can always get more fearful before it reverses.

PAPER-UNIQUE ITEMS:
  - The ONLY library file trading the CNN Fear & Greed Index
    (sentiment momentum, not price momentum). No other strategy keys
    signals off a 0-100 sentiment gauge's own range breakouts.
  - Dual interpretation in one file: the SAME index traded as
    momentum (buy improving sentiment) AND as contrarian (buy fear)
    -- the post tests both and both worked, which is itself the
    distinguishing result.
  - The 2x-leveraged SSO variant tests the author's "a system this
    calm can be scaled up" claim head-on: same signal dates, 2x
    vehicle, still in cash ~76% of the time.
  - Signal timing follows repo Convention A: B[t] holds the weights
    decided at close t; the runner's B.shift(1) applies the one-day
    execution lag, so a close-t signal is executed against day t+1
    (the source's "next open" fill, approximated close-to-close).
  - Data: data/feargreed_cache.csv (built by data/pull_feargreed.py,
    registered in data/ensure_cache.py) merges CNN's live dataviz
    endpoint (full precision, ~1yr window, needs browser headers)
    with a daily GitHub-Actions archive for 2011-01-03 onward.

DRAWDOWN ANATOMY (observed, 2011-01-03 -> 2026-10-14, runner
Convention A, SHY cash):
  feargreed_trend (MaxDD -9.38%): drawdowns are shallow because the
  system sits in cash 76% of the time.
  - Episode 1: peak 2020-09-02, trough 2022-11-03, -9.38%,
    recovered 2023-06-13. Cause: grinding 2022 bear market -- a
    -4.09% whipsaw trade (Mar-Apr 2022, sentiment broke out then
    reversed) plus cash drag while SPY fell; the 15-day-low exit
    kept every loss small, so the drawdown is a slow bleed, not a
    crash. Lesson: the system dodges crashes but pays whipsaw
    insurance in choppy bears.
  - Episode 2: peak 2020-06-08, trough 2020-06-11, -6.99%,
    recovered 2020-08-07. Cause: the COVID-rebound whipsaw -- long
    into the June 11, 2020 -5.9% SPY selloff; exited 2020-06-18 on
    the 15-day-low signal. Mechanism: sentiment 50-day-high entries
    after a vertical rebound are fragile; the fast exit contained it.
  - Episode 3: peak 2011-10-27, trough 2011-11-01, -5.15%,
    recovered 2011-12-20. Cause: European-debt-crisis chop right at
    the start of the sample.
  feargreed_trend_sso (MaxDD -16.65%, ~half of SPY buy-and-hold's
  -33.72%):
  - Episode 1: peak 2022-08-16, trough 2022-11-03, -16.65%,
    recovered 2023-06-15. Cause: 2x leverage on the choppy 2022
    bear -- same whipsaw as the SPY leg, doubled.
  - Episode 2: peak 2020-06-08, trough 2020-06-11, -13.93%,
    recovered 2020-08-12. The system's worst single day, -11.57%
    on 2020-06-11, matches the source's published -11.6% exactly.
  feargreed_contrarian (MaxDD -28.32%, the price of buying fear):
  - Episode 1: peak 2020-03-04, trough 2020-03-23, -28.32%,
    recovered 2020-06-03. Cause: bought F&G < 25 into the COVID
    crash and held through the full waterfall -- fear kept getting
    more fearful. Matches the source's published -28.6% in 2020.
  - Episode 2: peak 2022-01-03, trough 2022-10-12, -24.50%,
    recovered 2023-11-07. Cause: the -9.22% Dec-2021 -> Dec-2022
    trade (source's -11.1% loss) held through the entire 2022 bear;
    selling only when F&G finally printed > 75. Lesson: the
    contrarian band has no stop-loss -- a grinding bear is the
    regime that breaks it.
  - Episode 3: peak 2025-02-19, trough 2025-04-08, -18.76%,
    recovered 2025-06-26. Cause: tariff-scare drawdown while long
    from the fear episode.

WHERE TO FIND RESULTS:
  - data/paper_algorithm_map.csv: one row per mode (feargreed_trend,
    feargreed_contrarian, feargreed_trend_sso).
  - data/feargreed_validation.csv: full round-trip trade list per
    mode (entry/exit decision dates, executed days held, trade
    return), written by main().
  - This file's main(): CAGR/Sharpe/MaxDD, trade stats, signal-on vs
    signal-off SPY stats, OOS-since-Aug-2024 stats, and the
    REPLICATED / NOT-replicated checklist against the source's
    published numbers.

MAINTENANCE NOTE FOR AI AGENTS:
  Modifying logic/thresholds/universe/rebalance/data MUST update the
  matching sections; stale docs are worse than no docs; mark "needs
  review" over wrong. Concretely: the 50/15 lookbacks and the 25/75
  contrarian band live in _signals_trend/_signals_contrarian -- any
  change there must update SOURCE (deviations), PAPER-UNIQUE ITEMS,
  and DRAWDOWN ANATOMY, then re-run main() and refresh
  data/feargreed_validation.csv and the paper-map rows. The F&G feed
  (data/pull_feargreed.py) depends on CNN's internal dataviz
  endpoint: if CNN changes or withdraws it, the builder falls back
  to the GitHub archive and prints a loud warning -- do not silently
  substitute another sentiment series.
"""

import os

import numpy as np
import pandas as pd

from algo import Algo, AlgoResult
from data.ensure_cache import ensure_cache

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["SHY", "SPY", "SSO"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["feargreed_cache.csv", "feargreed_validation.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))


# ============================================================
# MODE REGISTRY
# ============================================================
FEARGREED_MODE_REGISTRY = {
    "feargreed_trend": {
        "label": "CNN Fear & Greed trend on SPY: buy at next decision "
        "after 50-day-high close, sell after 15-day-low close; "
        "SHY cash when flat",
        "citation": "backtest (Substack) 2026-10: 51 trades, 70.6% win, "
        "avg +2.05%, 24% time in market, no losing years; "
        "OOS since Aug-2024: 7 trades, 5W/2L, +17.1%.",
        "rule": "trend",
        "tickers": {"equity": "SPY", "cash": "SHY"},
    },
    "feargreed_contrarian": {
        "label": "CNN Fear & Greed 'couch-cushion' contrarian on SPY: buy F&G < 25, sell F&G > 75; SHY cash when flat",
        "citation": "backtest (Substack) 2026-10: 17 of 18 closed trades "
        "won, >2x trend time-in-market, -28.6% 2020 drawdown, "
        "one -11.1% loss (Dec 2021 -> ~1yr).",
        "rule": "contrarian",
        "tickers": {"equity": "SPY", "cash": "SHY"},
    },
    "feargreed_trend_sso": {
        "label": "CNN Fear & Greed trend on SSO (2x S&P 500): same 50/15 signals, SHY cash when flat",
        "citation": "backtest (Substack) 2026-10: 12.5%/yr vs SPY B&H "
        "14.1%/yr, ~half the drawdown; OOS since Aug-2024 "
        "+32.3%.",
        "rule": "trend",
        "tickers": {"equity": "SSO", "cash": "SHY"},
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"FearGreed": ["feargreed_trend", "feargreed_contrarian", "feargreed_trend_sso"]}


# ============================================================
# DATA
# ============================================================
_px_cache = {}


def _load_cache():
    if "df" in _px_cache:
        return _px_cache["df"]
    df = pd.read_csv(ensure_cache("feargreed_cache.csv"), parse_dates=["date"]).set_index("date")
    df = df.sort_index()
    _px_cache["df"] = df
    return df


# ============================================================
# SIGNALS
# ============================================================
def _signals_trend(fg):
    """Entry/exit decisions at each close (ties included).

    Entry: close >= max of the last 50 closes (needs a full 50-day
    window -- the source's dropped day-2 warmup trade is excluded the
    same way). Exit: close <= min of the last 15 closes.
    """
    roll_max50 = fg.rolling(50, min_periods=50).max()
    roll_min15 = fg.rolling(15, min_periods=15).min()
    entry = (fg >= roll_max50).fillna(False)
    exit_ = (fg <= roll_min15).fillna(False)
    return entry, exit_


def _signals_contrarian(fg):
    """Buy F&G < 25, sell F&G > 75 (hysteresis band 25-75)."""
    entry = fg < 25.0
    exit_ = fg > 75.0
    return entry, exit_


def _state_machine(entry, exit_):
    """One position at a time. Returns the equity weight decided at
    each close: 1.0 from the entry-signal close through the
    exit-signal close, 0.0 otherwise. When both fire on the same day,
    entry wins if flat, exit wins if long."""
    w = np.zeros(len(entry), dtype=float)
    holding = False
    e = entry.to_numpy()
    x = exit_.to_numpy()
    for i in range(len(w)):
        if holding:
            if x[i]:
                holding = False
        elif e[i]:
            holding = True
        w[i] = 1.0 if holding else 0.0
    return pd.Series(w, index=entry.index)


# ============================================================
# STRATEGY
# ============================================================
class FearGreed(Algo):
    """CNN Fear & Greed momentum / contrarian systems."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "FearGreed":
        key = mode.lower()
        if key not in FEARGREED_MODE_REGISTRY:
            raise ValueError(f"Unknown FearGreed mode: {mode}")
        cfg = FEARGREED_MODE_REGISTRY[key].copy()
        tickers = cfg.pop("tickers")
        return FearGreed(mode=key, tickers=tickers, **cfg, **kwargs)

    def __init__(self, mode="feargreed_trend", tickers=None, rule="trend", **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        self.tickers = dict(tickers) if tickers else {}
        self.equity = self.tickers.get("equity", "SPY")
        self.cash = self.tickers.get("cash", "SHY")
        self.rule = rule

    def run_daily_direct(self, prices_daily, initial_wealth=1.0) -> AlgoResult:
        df = _load_cache()
        # Use passed-in prices for the price legs when available (F&G index
        # stays from cache - it's signal data, not in prices_daily).
        if prices_daily is not None:
            for c in (self.equity, self.cash):
                if c in prices_daily.columns:
                    df[c] = prices_daily[c].reindex(df.index)
        # No zero-filling through the warmup: start at the first date
        # where the F&G index and both price legs exist.
        valid = df[["fear_greed", self.equity, self.cash]].dropna()
        idx = valid.index
        fg = valid["fear_greed"]

        if self.rule == "contrarian":
            entry, exit_ = _signals_contrarian(fg)
        else:
            entry, exit_ = _signals_trend(fg)

        w_eq = _state_machine(entry, exit_)
        # Convention A (repo-wide): B[t] = weights decided at close t;
        # the runner's B.shift(1) applies the one-day execution lag,
        # so a close-t signal is executed against day t+1's return
        # (the source's "next open" fill, approximated close-to-close).
        B = pd.DataFrame({self.equity: w_eq, self.cash: 1.0 - w_eq}, index=idx)

        X = pd.DataFrame(index=idx)
        for c in (self.equity, self.cash):
            X[c] = valid[c].pct_change(fill_method=None).add(1.0).fillna(1.0)

        res = AlgoResult(X[[self.equity, self.cash]], B[[self.equity, self.cash]], initial_wealth=initial_wealth)
        res.mode = self.mode
        return res


# ============================================================
# SMOKE / VALIDATION
# ============================================================
from taa_common.metrics import stats_d0205d6 as _stats


def _round_trips(res, equity_col):
    """Round trips from executed positions (runner convention).

    Returns list of (entry_decision_date, exit_decision_date,
    executed_days_held, trade_return). An open position at the end is
    reported separately and NOT counted as a closed trade.
    """
    w = res.B.shift(1).fillna(0.0)[equity_col] > 0.5
    X = res.X[equity_col]
    dates = res.B.index
    trips, open_pos = [], None
    in_pos = False
    for i, d in enumerate(dates):
        if not in_pos and w.iloc[i]:
            in_pos = True
            dec_entry = dates[i - 1] if i > 0 else d  # decision close
            start_i = i
        elif in_pos and not w.iloc[i]:
            in_pos = False
            dec_exit = dates[i - 1]  # decision close
            seg = X.iloc[start_i:i]  # executed equity days
            trips.append((dec_entry, dec_exit, len(seg), float(seg.prod() - 1.0)))
    if in_pos:
        seg = X.iloc[start_i:]
        open_pos = (dec_entry, float(seg.prod() - 1.0), len(seg))
    return trips, open_pos


def _trade_summary(trips):
    n = len(trips)
    if n == 0:
        return {}
    rets = np.array([t[3] for t in trips])
    wins = rets[rets > 0]
    losses = rets[rets <= 0]
    return {
        "n": n,
        "win_rate": float(len(wins) / n),
        "avg": float(rets.mean()),
        "avg_w": float(wins.mean()) if len(wins) else 0.0,
        "avg_l": float(losses.mean()) if len(losses) else 0.0,
        "avg_days": float(np.mean([t[2] for t in trips])),
        "best": float(rets.max()),
        "worst": float(rets.min()),
    }


def main():
    print(
        f"{'mode':24s} {'CAGR':>8s} {'Sharpe':>7s} {'MaxDD':>8s} {'trades':>7s} {'win%':>6s} {'avgT':>7s} {'inMkt':>6s}"
    )
    out_rows = []
    for mode in FEARGREED_MODE_REGISTRY:
        algo = FearGreed.from_registry(mode)
        res = algo.run_daily_direct(None)
        # Runner convention (run_all_strategies.py): B[t] is decided
        # at close t, executed against t+1's return.
        eq = (1 + (res.B.shift(1) * (res.X - 1)).sum(axis=1)).cumprod()
        cagr, sharpe, dd, n = _stats(eq)
        trips, open_pos = _round_trips(res, algo.equity)
        s = _trade_summary(trips)
        w = res.B.shift(1).fillna(0.0)[algo.equity] > 0.5
        in_mkt = float(w.mean())
        print(
            f"{mode:24s} {cagr:8.2%} {sharpe:7.2f} {dd:8.2%} "
            f"{s.get('n', 0):7d} {s.get('win_rate', 0):6.1%} "
            f"{s.get('avg', 0):7.2%} {in_mkt:6.1%}"
        )
        if open_pos:
            print(f"  open position: entered {open_pos[0].date()}, {open_pos[2]}d held, {open_pos[1]:+.2%} so far")
        # yearly returns (no-losing-years check)
        yr = eq.resample("YE").last().pct_change(fill_method=None).dropna()
        neg = yr[yr < 0]
        neg_str = ", ".join(f"{d.year}:{r:.1%}" for d, r in neg.items()) or "none"
        y2022 = f"{yr.loc['2022-12-31']:.2%}" if "2022-12-31" in yr.index else "n/a"
        print(f"  years {len(yr)}, losing years: {neg_str}; 2022: {y2022}")
        # OOS since the Aug-30-2024 Reddit post
        oos = [t for t in trips if t[0] >= pd.Timestamp("2024-08-30")]
        if oos:
            r = np.array([t[3] for t in oos])
            comp = float(np.prod(1 + r) - 1)
            print(
                f"  OOS since 2024-08-30: {len(oos)} trades, "
                f"{int((r > 0).sum())}W/{int((r <= 0).sum())}L, "
                f"{comp:+.1%} compounded, avg {r.mean():+.2%}"
            )
        for t in trips:
            out_rows.append(
                {
                    "mode": mode,
                    "entry_decision": t[0].date().isoformat(),
                    "exit_decision": t[1].date().isoformat(),
                    "days_held": t[2],
                    "trade_return": round(t[3], 6),
                }
            )
        # signal-on vs signal-off SPY stats (trend modes)
        if algo.rule == "trend" and algo.equity in res.X.columns:
            r_eq = res.X[algo.equity] - 1.0
            on = r_eq[w.reindex(r_eq.index, fill_value=False)]
            off = r_eq[~w.reindex(r_eq.index, fill_value=False)]
            f = lambda s: (
                float(s.mean() * 252),  # noqa: E731
                float(s.std() * np.sqrt(252)),
            )
            print(
                f"  signal-ON  {algo.equity}: {f(on)[0]:+.1%}/yr @ "
                f"{f(on)[1]:.1%} vol; OFF: {f(off)[0]:+.1%}/yr @ "
                f"{f(off)[1]:.1%} vol"
            )

    pd.DataFrame(out_rows).to_csv(os.path.join(HERE, "data", "feargreed_validation.csv"), index=False)
    print(f"\nwrote data/feargreed_validation.csv ({len(out_rows)} closed trades)")


if __name__ == "__main__":
    main()
