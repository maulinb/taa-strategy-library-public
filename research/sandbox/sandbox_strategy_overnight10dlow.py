#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
OVERNIGHT 10-DAY LOW DIP-BUY — Kryptera, "The Strategy That Only Works
7% of the Time (And Why That's the Point)", Medium, 21 Oct 2026.

Buy SPY at the close when it prints a new 10-day closing low while still
above its 200-day moving average; sell the next morning's open. One
night per trade, no stop, no indicator stack. The position is in the
market ~7% of the time and flat (cash, 0% return) the other ~93%.

Published (article headline claims; no performance table with exact
figures is given in the article — the claims are qualitative):
ties buy-and-hold on Sharpe, loses badly on CAGR, in the market 7%
of the time (93% cash). Costs: 1bp fees + 2bp slippage per fill
(entry and exit), 1993-2025, SPY.

SOURCE:
  - Blog: Kryptera, "The Strategy That Only Works 7% of the Time (And
    Why That's the Point)", Medium, 2026-10-21.
    https://medium.com/@Kryptera/the-strategy-that-only-works-7-of-the-time-and-why-thats-the-point-76a34a956942
    (read 2026-10-28; the article's full Python code block is truncated
    in the fetched text — the rule itself is stated completely in prose
    and is reproduced verbatim below, so the code truncation does not
    block the build.)
  - Replication status: LABELED RECONSTRUCTION of the article's stated
    rule. Two items the article leaves implicit and this build pins
    down: (a) "new 10-day closing low" is read as close_t strictly
    below every close of the prior 9 trading days (a tie is NOT a new
    low); (b) the "200-day moving average" is the simple moving average
    of daily closes. Both are the standard readings; neither is stated
    in the article.
  - What was implemented: daily signals on SPY; buy the signal-day
    close, sell the next trading day's open; flat otherwise. Net leg
    return = Open_{t+1}/Close_t - 1 - 0.0006 (3bp per fill x 2 fills
    = 6bp per round trip, per the article). Equity compounds the
    daily return series in calendar time (0% on flat days).
  - Deviations: (D1) Data is the repo's adjusted SPY OHLC
    (data/donchian_ohlc_SPY.csv) vs the article's yfinance pull; both
    are Yahoo adjusted prices, so the basis matches. (D2) Sample runs
    through the panel end (2026-10-27) while the article ends 2025;
    validation stats are reported for the article window (through
    2025-12-31) separately from the full window. (D3) The article
    swept other lookbacks N but publishes no sweep table, so the N=5
    and N=20 modes here are this build's own sensitivity check, not
    the author's numbers — do not quote them as published.
  - Validation (this build, run 2026-10-28, repo stats convention —
    compute_stats: CAGR annualised by calendar years, Sharpe =
    CAGR/vol; article window = first signal 1993-11-11 to
    2025-12-31, 8,089 trading days; full window to 2026-10-27,
    8,295 days):
    headline overnight10dlow, ARTICLE window: CAGR 1.64% / ann. mean
    1.66% / vol 2.53% / Sharpe 0.648 / MaxDD -6.35%; 601 trades, win
    rate 60.6%, avg trade +0.089% net (+0.149% gross), avg win
    +0.406%, avg loss -0.398%, time in market 7.4%. SPY B&H on the
    same window: CAGR 10.69% / vol 18.80% / Sharpe 0.569 / MaxDD
    -55.19%. Full window: CAGR 1.79% / Sharpe 0.702 / MaxDD -6.35%;
    626 trades, 7.5% in market, win rate 61.2%; B&H 10.85% / 0.581 /
    -55.19%.
    The article's three qualitative claims all REPRODUCE: (1) time in
    market 7.4% vs published 7%; (2) Sharpe 0.648 vs B&H 0.569 —
    same ballpark, a tie within noise (our Sharpe is slightly ABOVE
    B&H, not exactly equal); (3) CAGR 1.64% vs B&H 10.69% — loses
    badly, as claimed. Costs are decisive: gross of the 6bp/trade
    the headline mode is CAGR 2.78% / Sharpe 1.080 / MaxDD -4.41%,
    so costs cut ~1.1pp of CAGR and ~0.43 of Sharpe (601 trades x
    6bp = 36pp cumulative drag). N-sensitivity (this build's own
    check, NOT the author's sweep): N=5 gives 1.69% / 0.519 /
    -11.93% (1,138 trades, 14.1% in market); N=20 gives 0.75% /
    0.369 / -6.13% (306 trades, 3.8% in market). N=10 is the best
    Sharpe of the three, but no grid-search was run to find a
    winner — these are the only two alternates tested.

ALGORITHM INTUITION:
  Overnight returns carry most of the equity premium while intraday
  returns carry most of the noise and most of the crash risk, so a
  trade that is long only from close to open harvests the drift leg
  and dodges the day session. The new-10-day-low trigger adds a
  mean-reversion bet on top: after a short slide that has NOT broken
  the long-term uptrend (still above the 200-day MA), sellers are
  exhausted into the close and the overnight gap tends to bounce.
  The 200-day filter is the regime gate — it keeps the trade out of
  genuine downtrends, where dip-buying bleeds. The bet is that a
  shallow pullback inside an intact uptrend mean-reverts overnight,
  and that doing it ~7% of the time is enough to match buy-and-hold's
  risk-adjusted return while sidestepping 93% of market exposure.

WHEN IT WORKS:
  Shallow pullbacks inside an intact uptrend — the textbook case is a
  3-9 day slide that stops above the 200-day MA and gaps back up the
  next morning. Low-volatility grind-up regimes, where overnight gaps
  are small but consistently positive and the 200-day filter almost
  never binds. As a diversifier: the return stream is a sparse
  sequence of ~1-night bets, nearly uncorrelated with buy-and-hold by
  construction, so its Sharpe can rival B&H even at a fraction of
  the return.

WHEN IT DOESN'T:
  Any regime where the 200-day filter binds — a real bear market
  (2008, 2022) switches the strategy off for months at a time, so
  it earns nothing while B&H (eventually) recovers. Gap-down
  mornings after the signal: the trade is long into the open by
  construction, so a bad overnight news event is taken in full with
  no stop and no way out before the open. High-volatility regimes
  where overnight gaps are large in both directions — the mean
  reversion washes out and the 6bp round-trip cost eats the edge.
  And structurally: being flat 93% of the time caps the CAGR far
  below B&H no matter how good the hit rate is — the article's own
  verdict is that it "loses badly on CAGR", and this build confirms
  it (see validation).

PAPER-UNIQUE ITEMS:
  - Universe: SPY only (single index ETF, no rotation, no second leg).
  - Trigger: close_t strictly below the minimum close of the prior
    N-1 trading days (N=10 headline; N=5 / N=20 sensitivity modes).
  - Regime filter: close_t above the 200-day simple moving average
    of closes (computed on the same adjusted closes).
  - Holding period: exactly one night — buy the signal close, sell
    the next trading day's open. No stop-loss, no profit target, no
    indicator stack, no holding-period extension.
  - Costs: 1bp fees + 2bp slippage per fill, entry and exit
    (6bp per round trip).
  - Sample: 1993-2025 (article); ~7% time in market (93% cash).
  - Article's own framing: ties B&H on Sharpe, loses badly on CAGR.

DRAWDOWN ANATOMY (this build — OBSERVED; article window to 2025-12-31):
  - Worst (headline overnight10dlow, OBSERVED): peak 4 Oct 2018 ->
    trough 27 Oct 2020, -6.35% (full window: same). A slow GRIND, not
    a crash: the 2018-2020 stretch averaged -0.03%/trade (2018),
    -0.23%/trade (2019) and the strategy bled a few basis points at
    a time across ~60 trades — the overnight bounce stopped working
    while the 200-day filter stayed passed, so the trade kept firing
    into a flat-to-choppy tape. Recovered 30 Nov 2021 (~3.1 years
    peak-to-recovery). Lesson: the MaxDD here is death by a thousand
    6bp costs and small losses, not one bad gap — the edge decays
    gradually and the drawdown is correspondingly slow to heal.
  - Second (OBSERVED): peak 17 Oct 1997 -> trough 27 Oct 1997,
    -4.36%, recovered 29 Jul 1998 (~9 months). A genuine crash leg:
    the worst trade in the whole sample, -3.29% realised 27 Oct 1997
    (the -7% circuit-breaker day), plus the -4.05% worst trade
    realised 2 Aug 2024 (weak-jobs gap-down; bought the 1 Aug close,
    sold into the collapse). Mechanism: the trade is long into the
    open by construction with no stop — a bad overnight news event
    is taken in full. Single-trade losses of -3% to -4% are ~2x the
    average annual return, so two bad mornings can erase a year.
  - Best trade (OBSERVED): +4.03% realised 7 May 2010 — bought the
    6 May flash-crash close, sold the next morning's bounce. The
    strategy's best days are crash rebounds, its worst days are
    crash continuations; it cannot tell them apart at the close.
  - The 200-day filter switches the strategy OFF for whole years:
    zero trades in 2001 and 2008 (equity flat 1.3617 through all of
    2008), and only 8 trades in 2022. That is the intended regime
    gate working — it dodged the GFC entirely — but it is also why
    the CAGR can never catch B&H: the strategy sits out the
    recoveries too, earning 0% while B&H rebounds.
  - Edge decay (OBSERVED): win rate / avg trade by decade — 1990s
    63.9% / +0.14%, 2000s 68.6% / +0.12%, 2010s 52.7% / +0.04%,
    2020s 62.2% / +0.07%. The 2010s are the weak decade; the edge
    has not vanished but it is thinner than in the 1990s-2000s.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (NO row added — sandbox
    only until promotion is approved).
  - Strategy-specific: run
    `python3 research/sandbox/sandbox_strategy_overnight10dlow.py`
    (per-mode CAGR / vol / Sharpe / MaxDD, trade count, win rate,
    avg trade, time-in-market %, and SPY buy-and-hold on the same
    window, for the article window to 2025-12-31 and the full window).
  - Spec: docs/specs/overnight10dlow.md.
  - Literature: NO paper-page.pdf — the source is a Medium blog post,
    not a paper; the URL and read date are in SOURCE above.
  - Data: data/donchian_ohlc_SPY.csv (daily Yahoo adjusted OHLC,
    1993-01-29 to 2026-10-27, no nulls). True opens from the same
    adjusted pull as the closes, so overnight legs are on one
    consistent basis (no raw-Open / adjusted-Close mixing). The
    repo's other SPY OHLC file, data/spy_ohlc_daily.parquet
    (1999-01-04 onward), is UNADJUSTED (its closes diverge from
    taa_prices.csv SPY adjusted closes by up to ~62% cumulatively
    through splits/dividends) and is NOT used here.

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

TICKERS = ["SPY"]
# Article sample ends 2025 (last trading day of the year).
ARTICLE_END = "2025-12-31"
# 1bp fees + 2bp slippage per fill, entry and exit = 6bp per round trip.
COST_PER_TRADE = 0.0006
MA_WINDOW = 200

MODE_REGISTRY = {
    "overnight10dlow": {
        "label": "New 10-day closing low + above 200DMA, buy close / sell next open (headline)",
        "n": 10,
    },
    "overnight05dlow": {
        "label": "New 5-day closing low + above 200DMA, buy close / sell next open (sensitivity)",
        "n": 5,
    },
    "overnight20dlow": {
        "label": "New 20-day closing low + above 200DMA, buy close / sell next open (sensitivity)",
        "n": 20,
    },
}

_CACHE = {}


def _load():
    """Adjusted SPY OHLC from data/donchian_ohlc_SPY.csv (1993+)."""
    if "ohlc" in _CACHE:
        return _CACHE["ohlc"]
    path = os.path.join(_ROOT, "data", "donchian_ohlc_SPY.csv")
    if not os.path.exists(path) or os.path.getsize(path) == 0:
        raise RuntimeError(
            "[overnight10dlow] data/donchian_ohlc_SPY.csv is missing or empty.\n"
            "Manual step: rebuild it from the repo's SPY OHLC builder "
            "(data/pull_spy_ohlc_daily.py / Donchian OHLC pull), then re-run "
            "this strategy."
        )
    df = pd.read_csv(path, parse_dates=["Date"]).set_index("Date").sort_index()
    df.index = pd.to_datetime(df.index).tz_localize(None)
    df = df[~df.index.duplicated(keep="first")]
    if df[["Open", "Close"]].isna().any().any():
        raise RuntimeError(
            "[overnight10dlow] NaNs in SPY Open/Close — data issue, not a signal; refusing to run on a broken panel."
        )
    _CACHE["ohlc"] = df
    return df


def compute_mode_returns(mode):
    """Daily strategy returns for one mode (calendar-time series).

    Signal on day t: close_t < min(close_{t-N+1..t-1}) (strict new
    N-day closing low) AND close_t > 200-day SMA of closes. Trade:
    buy close_t, sell open_{t+1}; the net leg return lands on day
    t+1 (the realisation day). All other days return 0.0 (flat).
    No lookahead: the signal uses closes known at t's close, and the
    leg uses the next trading day's open, which is the first price
    available after the signal.
    """
    cfg = MODE_REGISTRY[mode]
    n = cfg["n"]
    ohlc = _load()
    close = ohlc["Close"].astype(float)
    open_ = ohlc["Open"].astype(float)
    # Strict new N-day closing low: below every close of the prior N-1 days.
    prior_min = close.shift(1).rolling(n - 1, min_periods=n - 1).min()
    new_low = close < prior_min
    sma200 = close.rolling(MA_WINDOW, min_periods=MA_WINDOW).mean()
    above_ma = close > sma200
    signal = new_low & above_ma
    # Overnight leg realised on day t+1: Open_{t+1} / Close_t - 1, net of costs.
    leg = open_.shift(-1) / close - 1.0 - COST_PER_TRADE
    daily = pd.Series(0.0, index=close.index)
    traded = signal & leg.notna()
    daily[traded] = leg[traded]
    # Sample starts at the first date the 200-day MA exists.
    start = sma200.dropna().index.min()
    daily = daily.loc[start:]
    leg = leg.loc[start:]
    traded = traded.loc[start:]
    signal = signal.loc[start:]
    legs = leg[traded]
    daily.attrs["start"] = str(start.date())
    daily.attrs["end"] = str(daily.index.max().date())
    daily.attrs["n_trades"] = int(traded.sum())
    daily.attrs["time_in_market"] = float(traded.mean())
    daily.attrs["win_rate"] = float((legs > 0).mean()) if len(legs) else np.nan
    daily.attrs["avg_trade"] = float(legs.mean()) if len(legs) else np.nan
    daily.attrs["avg_win"] = float(legs[legs > 0].mean()) if (legs > 0).any() else np.nan
    daily.attrs["avg_loss"] = float(legs[legs <= 0].mean()) if (legs <= 0).any() else np.nan
    daily.attrs["worst_trade"] = float(legs.min()) if len(legs) else np.nan
    daily.attrs["worst_trade_date"] = str(legs.idxmin().date()) if len(legs) else ""
    daily.attrs["best_trade"] = float(legs.max()) if len(legs) else np.nan
    daily.attrs["best_trade_date"] = str(legs.idxmax().date()) if len(legs) else ""
    daily.attrs["gross_avg_trade"] = float((legs + COST_PER_TRADE).mean()) if len(legs) else np.nan
    return daily


def buy_and_hold_returns():
    """SPY close-to-close B&H daily returns on the same sample window."""
    ohlc = _load()
    close = ohlc["Close"].astype(float)
    sma200 = close.rolling(MA_WINDOW, min_periods=MA_WINDOW).mean()
    start = sma200.dropna().index.min()
    return close.pct_change(fill_method=None).loc[start:].fillna(0.0)


def _dd_anatomy(equity):
    """(peak, trough, maxdd, recovery-or-None) for the worst drawdown."""
    eq = pd.Series(equity).dropna()
    dd = eq / eq.cummax() - 1.0
    trough = dd.idxmin()
    peak = eq.loc[:trough].idxmax()
    maxdd = float(dd.min())
    post = eq.loc[trough:]
    rec = post[post >= eq.loc[peak]]
    recovery = str(rec.index.min().date()) if len(rec) else None
    return str(peak.date()), str(trough.date()), maxdd, recovery


class Overnight10dlowAlgo(Algo):
    """Algo-subclass wrapper (sandbox-only; the runner never sees it)."""

    SELF_LOADING = True

    def __init__(self, mode="overnight10dlow", **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown overnight10dlow mode: {mode}")
        self.mode = mode

    @staticmethod
    def from_registry(mode, **kwargs):
        return Overnight10dlowAlgo(mode=mode, **kwargs)

    def run(self, S=None, n_jobs=1, log_progress=True):
        rets = compute_mode_returns(self.mode)
        out = type("Overnight10dlowResult", (), {})()
        out.mode = self.mode
        out.returns = rets
        out.equity = (1 + rets).cumprod()
        for k in (
            "start",
            "end",
            "n_trades",
            "time_in_market",
            "win_rate",
            "avg_trade",
            "avg_win",
            "avg_loss",
            "worst_trade",
            "worst_trade_date",
            "best_trade",
            "best_trade_date",
            "gross_avg_trade",
        ):
            setattr(out, k, rets.attrs.get(k))
        return out


def run_mode(mode):
    return Overnight10dlowAlgo.from_registry(mode).run()


def _fmt_stats(equity):
    st = compute_stats(equity)
    r = pd.Series(equity).pct_change(fill_method=None).dropna()
    ann_mean = r.mean() * 252 if len(r) else np.nan
    return (
        f"CAGR {st['CAGR'] * 100:6.2f}%  ann.mean {ann_mean * 100:6.2f}%  "
        f"vol {st['Vol'] * 100:5.2f}%  Sharpe {st['Sharpe']:5.3f}  "
        f"MaxDD {st['MaxDD'] * 100:6.2f}%"
    )


def main():
    print("=" * 76)
    print("OVERNIGHT 10-DAY LOW DIP-BUY — Kryptera, Medium, 21 Oct 2026")
    print("Published: ties B&H on Sharpe, loses badly on CAGR, in market 7%")
    print("  of the time. Costs 1bp fees + 2bp slippage per fill (6bp/trade).")
    print("  Data: data/donchian_ohlc_SPY.csv (adjusted OHLC, true opens).")
    print("=" * 76)
    bh = buy_and_hold_returns()
    bh_eq = (1 + bh).cumprod()
    for window, end in (("ARTICLE window (to " + ARTICLE_END + ")", ARTICLE_END), ("FULL window (to panel end)", None)):
        print(f"\n### {window} ###")
        print(
            f"  SPY B&H:      N={len(bh.loc[:end]) if end else len(bh):5d}d  "
            + _fmt_stats(bh_eq.loc[:end] if end else bh_eq)
        )
        for mode in MODE_REGISTRY:
            res = run_mode(mode)
            assert res.equity.notna().all() and (res.equity > 0).all(), "degenerate equity!"
            rets = res.returns.loc[:end] if end else res.returns
            eq = (1 + rets).cumprod()
            pk, tr, dd, rec = _dd_anatomy(eq)
            trd = rets[rets != 0.0]
            print(f"\n--- {mode} — {MODE_REGISTRY[mode]['label']} ---")
            print(
                f"  start {res.start}  trades {len(trd)}  "
                f"time-in-market {len(trd) / len(rets) * 100:4.1f}%  "
                f"win rate {(trd > 0).mean() * 100:5.1f}%"
            )
            print(
                f"  avg trade {trd.mean() * 100:+.3f}% (gross "
                f"{(trd.mean() + COST_PER_TRADE) * 100:+.3f}%)  avg win "
                f"{trd[trd > 0].mean() * 100:+.3f}%  avg loss "
                f"{trd[trd <= 0].mean() * 100:+.3f}%"
            )
            print(
                f"  worst trade {trd.min() * 100:+.2f}% on "
                f"{trd.idxmin().date()}  best {trd.max() * 100:+.2f}% on "
                f"{trd.idxmax().date()}"
            )
            print(f"  N={len(rets):5d}d  " + _fmt_stats(eq))
            print(
                f"  MaxDD episode: peak {pk} -> trough {tr} ({dd * 100:.2f}%), recovered {rec or 'NOT within window'}"
            )
    print("\nDone.")


if __name__ == "__main__":
    main()
