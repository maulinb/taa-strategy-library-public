#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
KRYPTERA SPY DIP-BUY — "The Strategy That Lost the Race but Survived
the Crash" (Kryptera, Medium, Oct 20, 2026).

Buy SPY at the next day's open after a down day of at least 0.5% with
RSI(14) below 35; sell at the open after the next green day. A
mirror-image control (buy after a big UP day with RSI(14) above 65,
same exit) is built as a second mode. 192 trades in the headline mode.
An HONEST NEGATIVE on its own terms: the author states the strategy
"lost the Sharpe race" against buy-and-hold, and our replication
agrees — the drawdown cut (17.7% vs ~55%) costs roughly two-thirds of
the CAGR and about one-third of the Sharpe.

SOURCE:
  - Article: Kryptera, "The Strategy That Lost the Race but Survived
    the Crash", Medium, published 2026-10-20,
    https://medium.com/@Kryptera/the-strategy-that-lost-the-race-but-survived-the-crash-a7f1e18138f5
    (fetched 2026-10-28; article text verified in this session).
  - Replication status: LABELED RECONSTRUCTION. The article text
    states the rule, the window (SPY 1993 inception through Oct
    2026), the costs (0.01% fees + 0.02% slippage per fill), the
    trade count (192), and the drawdowns (strategy MaxDD 17.7% vs
    ~55% buy-and-hold). CAGR and Sharpe are in the article's CHARTS,
    not in its text, and were not recoverable from the text fetch —
    they are OURS-ONLY measurements here, never presented as the
    author's numbers.
  - What was implemented: SPY only; daily signals at the close;
    entry at the NEXT OPEN when (a) SPY fell at least 0.5% that day
    (close vs prior close) AND (b) Wilder's RSI(14) < 35; exit at
    the open after the first subsequent close that is green
    (close above prior close); 0.03% cost per fill (entry and exit);
    no stop loss, no pyramiding, one trade at a time; cash while
    flat. Mirror control: entry when SPY rose at least 0.5% that
    day AND RSI(14) > 65, same exit.
  - Deviations / inferences (all labeled): (D1) "Green day" is
    read as close above the PRIOR CLOSE (the article's language is
    "closes down"/"closes red"/"green day", i.e. close-to-close);
    the alternative reading (close above the same day's open) was
    tested and does NOT reproduce the author's anchors (190 trades,
    MaxDD -20.74%). (D2) "Exit after the next green day" is read as
    selling at the OPEN after the green close (parallel to the
    entry, which is explicitly "at the next day's open"); selling
    at the green day's close was tested and gives a higher Sharpe
    (0.541) but still below buy-and-hold, so the verdict is robust
    to this ambiguity. (D3) RSI is Wilder's smoothing (alpha 1/14),
    the standard RSI definition — the article does not specify the
    smoothing. (D4) "Big up day" for the mirror is read as the
    symmetric +0.5% (the article says "a big up day" without a
    number). (D5) Data: SPY daily OHLC from
    data/substack_ohlc.parquet (adjusted) 1993-01-29–2026-10-23;
    the task brief points at data/taa_prices.csv, but that panel is
    close-only and this rule needs opens for next-open execution;
    its SPY closes agree with the OHLC panel to within ~0.3%
    (dividend-adjustment vintage). Window ends 2026-10-23, three
    trading days past the article date. (D6) A trade still open at
    the end of the data is closed at the last close for stats (none
    occurs in this window).
  - Validation (ours vs published, SPY 1993-01-29–2026-10-23):
    dip-buy trades 192 — EXACT match to the author's 192. MaxDD
    -17.74% vs the author's 17.7% — match. Buy-and-hold MaxDD
    -55.19% vs the author's ~55% — match. Both published anchors
    reproduce under exactly one of the four tested
    green-day/exit-timing readings, which pins the interpretation.
    Author's verdict ("lost the Sharpe race") confirmed: dip-buy
    Sharpe 0.402 vs buy-and-hold 0.583 (repo convention,
    Sharpe = CAGR/vol). CAGR/Sharpe are ours-only measurements —
    the article's chart values were not recoverable.

ALGORITHM INTUITION:
  A sharp one-day fall that leaves the market genuinely oversold
  (RSI(14) < 35) is usually fast money de-risking, not a regime
  change — the next day or two tends to bounce. The 0.5% filter
  throws away the noise: SPY closes red on ~45% of days, so the
  unfiltered rule fires thousands of times and fees eat it. The
  RSI filter throws away the shallow dips and keeps only the ones
  that hurt. The exit is deliberately impatient — take the first
  green day and get out — because the edge, if any, is a 1-3 day
  snap-back, not a trend. The bet is that oversold snap-backs are
  real and frequent enough to beat sitting in cash, while dodging
  the long drawdowns of buy-and-hold.

WHEN IT WORKS:
  Sharp V-shaped selloffs with fast snap-backs (e.g. the Mar 23,
  2020 entry: +7.24% in 3 days). Choppy markets with repeated
  isolated down-days: the system is in cash 96% of the time and
  only pays for the bounce. It genuinely does what the title
  promises — it survives crashes: MaxDD -17.74% vs -55.19% for
  buy-and-hold, and it was never more than ~18% underwater in
  33 years including 2008 and 2020.

WHEN IT DOESN'T:
  Grinding bears and waterfall selloffs, where every dip is followed
  by another leg down: the system buys the dip, exits after a brief
  green day at a loss, and re-buys the next dip — a slow bleed
  (the worst drawdown is a 17-month grind, not one crash). Bull
  markets: it sits in cash 96% of days while SPY compounds at
  ~10.8% CAGR, so the opportunity cost dominates — the drawdown
  cut costs ~7.5pp of CAGR. Trend days with no qualifying dip:
  no trades for months. The mirror control shows the edge is
  small and directional: buying strength (mirror) LOSES money
  (-1.51% CAGR, -0.332 Sharpe), so dip-buying beats its control
  but still loses the race to buy-and-hold by a wide margin.

PAPER-UNIQUE ITEMS:
  - SPY only, 1993 inception through Oct 2026.
  - Entry (both filters must hold at the same close): day return
    <= -0.5% AND Wilder's RSI(14) < 35.
  - Entry execution: next day's open (explicit, to avoid lookahead).
  - Exit: after the next green day (close above prior close);
    executed at the following open.
  - Costs: 0.01% fees + 0.02% slippage per fill (0.03% each side).
  - Mirror control: day return >= +0.5% AND RSI(14) > 65, same exit.
  - 192 trades (author). No stop loss, no pyramiding.
  - Published anchors: MaxDD 17.7% vs ~55% B&H; verdict "lost the
    Sharpe race". CAGR/Sharpe in article charts only (not recovered).

DRAWDOWN ANATOMY (this build — OBSERVED on SPY 1993-01-29–2026-10-23;
see main() output for figures):
  - Worst episode: peak 2018-10-16, trough 2020-03-23, -17.74%.
    A 17-month GRIND, not a single crash: losing dip-buys into the
    Dec 2018 selloff (-5.19% on the Dec 18 entry, 7-day hold), then
    a string of small losers in 2019, then the COVID waterfall
    (Mar 12 entry -5.85%, Mar 17 -3.65%). Mechanism: in a falling
    market the "first green day" exit fires after a dead-cat bounce
    and the system re-enters the next dip — each trade small, but
    they chain. Lesson: the exit that protects the strategy in
    V-recoveries is what bleeds it in waterfalls.
  - Second episode (near-tie): peak 2008-09-30, trough 2008-10-10,
    -17.73% in ten days. A cluster of dip-buys into the post-Lehman
    crash leg, each exited after a brief green day at a loss.
    Mechanism (inferred from timing — same chaining as above):
    RSI < 35 stays pinned in a crash, so the filter that is meant
    to select "oversold" fires repeatedly into a falling market.
  - Worst single trade (observed): entry 2001-09-07, -8.26%. Bought
    the Friday before 9/11; the market was closed Sep 11-14 and
    reopened sharply lower. Mechanism: overnight/weekend gap risk —
    the strategy always holds across the close, and its 2.6-day
    average hold is long enough to catch an exogenous gap.
  - The mirror control's MaxDD (-43.12%) is a slow 25-year bleed
    (equity 0.60x), not a crash: buying strength with a 1-3 day
    exit has negative expectancy (-0.14% per trade), so its
    drawdown is just cumulative negative edge.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (NO row added — sandbox
    only until promotion is approved).
  - Strategy-specific: run
    `python3 research/sandbox/sandbox_strategy_krypteradipbuy.py`
    (per-mode CAGR/Vol/Sharpe/MaxDD + trades / win rate / avg trade
    / avg hold / invested fraction, plus SPY buy-and-hold on the
    same window).
  - Spec: docs/specs/krypteradipbuy.md.
  - Literature: docs/literature/ (NO PDF — web source; article text
    verified from the Medium URL, see SOURCE).
  - Data: data/substack_ohlc.parquet via ensure_cache (SPY daily
    OHLC 1993-01-29–2026-10-23).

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
from data.ensure_cache import ensure_cache  # noqa: E402
from utils_plotting import compute_stats  # noqa: E402

RSI_LEN = 14
DIP_DAY_RET = -0.005  # signal day must fall at least 0.5%
DIP_RSI = 35  # ... and RSI(14) must be below 35
MIRROR_DAY_RET = 0.005  # mirror: rise at least 0.5%
MIRROR_RSI = 65  # ... and RSI(14) must be above 65
FEE = 0.0001  # 0.01% fees per fill (article)
SLIPPAGE = 0.0002  # 0.02% slippage per fill (article)
COST = FEE + SLIPPAGE  # 0.03% per fill, entry and exit

MODE_REGISTRY = {
    "dip_buy": {
        "label": "SPY dip-buy: down >=0.5% + RSI(14)<35, exit after next green day",
        "tickers": {"equity": "SPY"},
        "direction": "dip",
    },
    "mirror_control": {
        "label": "SPY mirror control: up >=0.5% + RSI(14)>65, same exit",
        "tickers": {"equity": "SPY"},
        "direction": "mirror",
    },
}

_CACHE = {}


def _load():
    """SPY daily open/close (adjusted) from the repo OHLC cache."""
    if "spy" in _CACHE:
        return _CACHE["spy"]
    raw = pd.read_parquet(ensure_cache("substack_ohlc.parquet"))
    df = pd.DataFrame(
        {
            "open": raw["Open_SPY"],
            "close": raw["Close_SPY"],
        }
    ).dropna()
    _CACHE["spy"] = df
    return df


def _rsi_wilder(close, n=RSI_LEN):
    """Wilder's RSI (exponential smoothing, alpha=1/n)."""
    chg = close.diff()
    gain = chg.clip(lower=0)
    loss = (-chg).clip(lower=0)
    ag = gain.ewm(alpha=1.0 / n, adjust=False, min_periods=n).mean()
    al = loss.ewm(alpha=1.0 / n, adjust=False, min_periods=n).mean()
    rs = ag / al
    return 100 - 100 / (1 + rs)


def _run_direction(direction):
    """Daily strategy returns + trade stats for one direction.

    Signal at close t; entry at open of t+1. While in a trade, the
    first close that is green (close above prior close) triggers an
    exit at the NEXT open. Costs 0.03% per fill, applied on the
    entry day and on the exit day (the exit day also captures the
    overnight gap from the last held close to the exit open).
    Returns (daily return Series, trade-stats dict).
    """
    df = _load()
    close = df["close"]
    op = df["open"]
    rsi = _rsi_wilder(close)
    dret = close.pct_change()
    green = dret > 0
    if direction == "dip":
        sig = (dret <= DIP_DAY_RET) & (rsi < DIP_RSI)
    elif direction == "mirror":
        sig = (dret >= MIRROR_DAY_RET) & (rsi > MIRROR_RSI)
    else:
        raise ValueError(f"Unknown krypteradipbuy direction: {direction}")
    closes = close.to_numpy()
    opens = op.to_numpy()
    sigv = sig.to_numpy()
    greenv = green.to_numpy()
    n = len(close)
    pos = np.zeros(n, dtype=int)  # position held during day i
    trades = []  # (entry open idx, exit open idx or None)
    in_trade = False
    entry_idx = None
    idx = 1
    while idx < n:
        if not in_trade:
            if bool(sigv[idx - 1]):
                in_trade = True
                entry_idx = idx
                pos[idx] = 1
                if bool(greenv[idx]):
                    trades.append((entry_idx, idx + 1 if idx + 1 < n else None))
                    in_trade = False
                    entry_idx = None
            idx += 1
        else:
            pos[idx] = 1
            if bool(greenv[idx]):
                trades.append((entry_idx, idx + 1 if idx + 1 < n else None))
                in_trade = False
                entry_idx = None
            idx += 1
    open_at_end = False
    if in_trade:
        trades.append((entry_idx, None))
        open_at_end = True
    # Daily returns: a held day earns close/prev-close, except the
    # entry day which earns close/entry-open (bought at the open).
    rets = np.zeros(n)
    for i in range(n):
        if pos[i] == 1:
            if i > 0 and pos[i - 1] == 1:
                rets[i] = closes[i] / closes[i - 1] - 1
            else:
                rets[i] = closes[i] / opens[i] - 1
    rets = pd.Series(rets, index=close.index)
    for a, b in trades:
        rets.iloc[a] -= COST  # entry fill
        if b is not None and b < n:
            # exit fill at open b + the overnight gap to that open
            rets.iloc[b] += opens[b] / closes[b - 1] - 1 - COST
    # Trade-level stats (each trade's compounded return incl. costs).
    t_rets = []
    holds = []
    for a, b in trades:
        end = b if (b is not None and b < n) else n - 1
        seg = rets.iloc[a : end + 1]
        t_rets.append(float((1 + seg).prod() - 1))
        holds.append(end - a + 1)
    t_rets = np.array(t_rets)
    holds = np.array(holds)
    wins = t_rets[t_rets > 0]
    losses = t_rets[t_rets <= 0]
    stats = {
        "n_trades": int(len(t_rets)),
        "win_rate": float((t_rets > 0).mean()) if len(t_rets) else np.nan,
        "avg_trade": float(t_rets.mean()) if len(t_rets) else np.nan,
        "median_trade": float(np.median(t_rets)) if len(t_rets) else np.nan,
        "avg_hold": float(holds.mean()) if len(holds) else np.nan,
        "worst_trade": float(t_rets.min()) if len(t_rets) else np.nan,
        "profit_factor": float(wins.sum() / -losses.sum()) if len(losses) and losses.sum() != 0 else np.nan,
        "invested": float((pos > 0).mean()),
        "open_at_end": bool(open_at_end),
    }
    return rets, stats


def compute_mode_returns(mode):
    """Daily strategy returns for one mode."""
    cfg = MODE_REGISTRY[mode]
    rets, stats = _run_direction(cfg["direction"])
    rets.attrs["trade_stats"] = stats
    return rets


class KrypteradipbuyAlgo(Algo):
    """Algo-subclass wrapper (sandbox-only; the runner never sees it)."""

    SELF_LOADING = True

    def __init__(self, mode="dip_buy", **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown krypteradipbuy mode: {mode}")
        self.mode = mode

    @staticmethod
    def from_registry(mode, **kwargs):
        return KrypteradipbuyAlgo(mode=mode, **kwargs)

    def run(self, S=None, n_jobs=1, log_progress=True):
        rets = compute_mode_returns(self.mode)
        out = type("KrypteradipbuyResult", (), {})()
        out.mode = self.mode
        out.returns = rets
        out.equity = (1 + rets).cumprod()
        out.trade_stats = rets.attrs.get("trade_stats", {})
        return out


def run_mode(mode):
    return KrypteradipbuyAlgo.from_registry(mode).run()


def main():
    print("=" * 76)
    print("KRYPTERA SPY DIP-BUY — 'The Strategy That Lost the Race but")
    print("Survived the Crash' (Medium, Oct 20, 2026)")
    print("Published anchors: 192 trades; MaxDD 17.7% vs ~55% B&H; verdict:")
    print("  'lost the Sharpe race'. CAGR/Sharpe are in the article's charts,")
    print("  not its text — ours-only measurements below.")
    print("=" * 76)
    df = _load()
    print(f"Window: {df.index[0].date()} -> {df.index[-1].date()} ({len(df)} trading days, SPY OHLC)")
    for mode in MODE_REGISTRY:
        res = run_mode(mode)
        st = compute_stats(res.equity)
        assert res.equity.notna().all() and (res.equity > 0).all(), "degenerate equity!"
        ts = res.trade_stats
        print(f"\n--- {mode} — {MODE_REGISTRY[mode]['label']} ---")
        print(
            f"  CAGR {st['CAGR'] * 100:6.2f}%  Vol {st['Vol'] * 100:5.2f}%  "
            f"Sharpe {st['Sharpe']:6.3f}  MaxDD {st['MaxDD'] * 100:6.2f}%  "
            f"final equity {res.equity.iloc[-1]:.3f}x"
        )
        print(
            f"  trades {ts['n_trades']:4d}  win {ts['win_rate'] * 100:5.1f}%  "
            f"avg trade {ts['avg_trade'] * 100:+6.3f}%  "
            f"median {ts['median_trade'] * 100:+6.3f}%  "
            f"avg hold {ts['avg_hold']:4.2f}d  PF {ts['profit_factor']:4.2f}  "
            f"invested {ts['invested'] * 100:4.1f}%  "
            f"worst {ts['worst_trade'] * 100:+6.2f}%" + ("  OPEN TRADE AT END" if ts["open_at_end"] else "")
        )
    bh = df["close"] / df["close"].iloc[0]
    st = compute_stats(bh)
    print("\n--- SPY buy-and-hold (same window) ---")
    print(
        f"  CAGR {st['CAGR'] * 100:6.2f}%  Vol {st['Vol'] * 100:5.2f}%  "
        f"Sharpe {st['Sharpe']:6.3f}  MaxDD {st['MaxDD'] * 100:6.2f}%  "
        f"final equity {bh.iloc[-1]:.2f}x"
    )
    print("\nVerdict: HONEST NEGATIVE. Dip-buy cuts MaxDD -55.19% -> -17.74%")
    print("but gives back ~7.5pp CAGR (3.30% vs 10.79%) and ~0.18 Sharpe")
    print("(0.402 vs 0.583) for it. Mirror control loses money outright.")
    print("Done.")


if __name__ == "__main__":
    main()
