#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CONNORS RSI(4) — Larry Connors (2009), High Probability ETF Trading (RSI25).

Long-only ETF mean reversion on short-term pullbacks inside a long-term
uptrend. The book's RSI25 system:

  - Enter when the ETF's close is above its 200-day moving average and
    its 4-period RSI closes below 25.
  - Exit when the 4-period RSI closes above 55 (the Quantified
    Strategies 2025 recap favours 55; Connors' original exit was 75).
  - No stop loss (the book: stops hurt short-term systems).
  - Aggressive variant: add a second unit if RSI(4) falls below 20
    while in the trade.

SOURCE:
  - Book: Larry Connors & Cesar Alvarez, "High Probability ETF
    Trading: 7 Professional Strategies to Improve Your ETF Trading"
    (Connors Research, 2009). RSI25 chapter. The book's backtest on
    20 of the most liquid ETFs (each since inception, up to ~15 years
    at publication): 77% of 786 buy signals were winners, average
    gain +1.06% per trade, average holding period just over 6 days,
    trades closed when RSI(4) ended the day above 55
    (verified via TradingMarkets/TradingTips summaries of the book).
  - Recap: Quantified Strategies 2025 recap of the RSI25 system
    (headlines quoted in the task brief: 76% win rate; 5-position
    portfolio 8.5% CAGR since 2000, 16.2% MaxDD, profit factor 1.76).
    The recap page itself could not be re-located verbatim in this
    session — the 76%/8.5%/16.2%/1.76 figures are taken from the
    brief and are flagged UNVERIFIED here; the book's own figures
    (77% / +1.06% / ~6 days / 786 signals) ARE verified from the
    secondary summaries above.
  - Replication status: LABELED RECONSTRUCTION of the book's RSI25
    rules (not a replication of the 20-ETF backtest).
  - What was implemented: Wilder's RSI(4) on daily adjusted closes;
    200-day SMA regime guard; entry RSI(4) < 25; exit RSI(4) > 55
    (base) or > 75 (original-exit variant); aggressive variant adds
    a second unit when RSI(4) < 20 while in a trade (position 2x
    until exit); SPY and QQQ sleeves, plus an equal-weight two-ETF
    portfolio mode. Daily signals.
  - Deviations: (D1) Universe is SPY/QQQ only (book: 20 liquid
    ETFs; the brief's "5-position portfolio" cannot be matched with
    2 ETFs — the 5-ETF portfolio headline is NOT a validation
    target for this build). (D2) Execution at the NEXT OPEN after
    the signal close (repo daily convention); the book/recap trade
    the signal close — this costs roughly one open's move per trade
    and is labeled. (D3) Adjusted (total-return) closes; the book
    used unadjusted closes with dividends handled separately — the
    difference is small for 6-day holds. (D4) No transaction costs.
    (D5) RSI uses Wilder's smoothing, as in the book.
  - Validation (book, 20 ETFs): 77% win rate, +1.06% average
    trade, ~6-day average hold, 786 signals, exit RSI(4) > 55.
  - DISTINCTION FROM strategy_rsi2.py: that file is Connors' RSI(2)
    system (2-period RSI, probability-weighted entry at RSI < 5/10/15,
    exit above the 5-day MA). This build is the RSI(4) system from a
    different book (High Probability ETF Trading): different RSI
    length (4 vs 2), fixed thresholds (25/55 vs probability weights),
    and a different exit (RSI-based vs price-based). Different
    strategy, same author family.

ALGORITHM INTUITION:
  In a durable uptrend, a sharp 4-day selloff is usually fast money
  de-risking, not a change in the trend — the ETF snaps back within
  days. The 200-day guard keeps the system out of bear markets where
  the same oversold reading means the trend itself is breaking; the
  4-period RSI (not 14) reacts fast enough to catch a 2-3 day flush.
  The bet is that short-term panic inside a long-term uptrend
  mean-reverts in under a week, and that the high win rate (small
  gains, small losses) compounds.

WHEN IT WORKS:
  Choppy bull markets with repeated shallow pullbacks — the system's
  home turf (the book's 77% win rate comes from exactly this regime).
  High-volatility flushes inside uptrends (RSI(4) < 25 fires most
  when fear spikes).

WHEN IT DOESN'T:
  Bear markets (the 200-day guard helps but lags — SPY can fall a
  long way while still above its 200-day MA early in a bear). Strong
  trending markets with no pullbacks: the system sits in cash and
  earns nothing. The no-stop-loss rule means a trade that keeps
  falling (RSI pinned low) can lose far more than the average +1.06%
  gain — the win rate flatters a fat left tail.

PAPER-UNIQUE ITEMS:
  - RSI(4) — Wilder's RSI with a 4-period lookback (not the
    standard 14).
  - Entry: close > 200-day SMA AND RSI(4) < 25.
  - Exit: RSI(4) > 55 (recap's favoured level; book's backtest exit)
    or > 75 (Connors' original).
  - Aggressive: add a unit if RSI(4) < 20 while in the trade.
  - No stop loss. Average hold just over 6 days (book).
  - Book backtest: 20 liquid ETFs, 786 signals, 77% winners,
    +1.06% average gain.

DRAWDOWN ANATOMY (this build — observed on SPY/QQQ 1993-2026;
see main() output for figures):
  - The system is in cash most of the time (invested only 12–14% of
    days in the base modes), so its drawdowns are shallow relative to
    buy-and-hold — SPY exit-55 MaxDD -12.65%, EW -13.00% — but they
    cluster in bear-market onsets, when the 200-day guard is still
    green and pullbacks keep failing. The aggressive (add-a-unit)
    variants earn more (SPY 2.71%, QQQ 3.67% CAGR) at a much worse
    MaxDD (-23.43% / -29.65%): the second unit doubles exposure
    exactly when the selloff is deepening. The original exit-75 mode
    is strictly worse (SPY 0.69% CAGR, -30.55% MaxDD, 15.8-day avg
    hold): holding for the higher exit lets winners run but lets
    losers run longer too — confirming the recap's preference for 55.
  Lesson: judge RSI25 on win rate / average trade / profit factor
  (the book's metrics), not on CAGR alone — it is a part-time
  system whose edge is per-trade expectancy, and the CAGR depends
  mostly on how often signals fire. Our per-trade edge is ~1/3 of
  the book's (+0.30% vs +1.06% avg trade), consistent with
  next-open execution plus a 2-ETF universe vs the book's 20.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (NO row added — sandbox
    only until promotion is approved).
  - Strategy-specific: run `python3 research/sandbox/sandbox_strategy_connorsrsi.py`
    (per-mode CAGR/Sharpe/MaxDD + win rate / avg trade / profit
    factor / trades / avg hold).
  - Spec: docs/specs/connorsrsi.md.
  - Literature: docs/literature/connors_rsi25_2009/ (source.md;
    NO PDF — the book is commercial; rule verified from the
    TradingMarkets/TradingTips summaries, see SOURCE).
  - Data: data/substack_ohlc.parquet via ensure_cache (SPY/QQQ
    daily adjusted closes 1993-01-04–2026-10-23).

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

RSI_LEN = 4
MA_LEN = 200
ENTRY_RSI = 25
ADD_RSI = 20
EXIT_RSI = 55
EXIT_RSI_ORIG = 75

MODE_REGISTRY = {
    "spy_exit55": {
        "label": "SPY, RSI(4)<25 in, RSI(4)>55 out",
        "tickers": ["SPY"],
        "exit": EXIT_RSI,
        "aggressive": False,
    },
    "qqq_exit55": {
        "label": "QQQ, RSI(4)<25 in, RSI(4)>55 out",
        "tickers": ["QQQ"],
        "exit": EXIT_RSI,
        "aggressive": False,
    },
    "ew_exit55": {
        "label": "SPY+QQQ EW sleeves, RSI(4)>55 out",
        "tickers": ["SPY", "QQQ"],
        "exit": EXIT_RSI,
        "aggressive": False,
    },
    "spy_aggr": {
        "label": "SPY aggressive: add unit if RSI(4)<20",
        "tickers": ["SPY"],
        "exit": EXIT_RSI,
        "aggressive": True,
    },
    "qqq_aggr": {
        "label": "QQQ aggressive: add unit if RSI(4)<20",
        "tickers": ["QQQ"],
        "exit": EXIT_RSI,
        "aggressive": True,
    },
    "spy_exit75": {
        "label": "SPY, Connors original exit RSI(4)>75",
        "tickers": ["SPY"],
        "exit": EXIT_RSI_ORIG,
        "aggressive": False,
    },
}

_CACHE = {}


def _load():
    if "ohlc" in _CACHE:
        return _CACHE["ohlc"]
    raw = pd.read_parquet(ensure_cache("substack_ohlc.parquet"))
    out = {}
    for t in ("SPY", "QQQ"):
        df = pd.DataFrame(
            {
                "open": raw[f"Open_{t}"],
                "close": raw[f"Close_{t}"],
            }
        ).dropna()
        out[t] = df
    _CACHE["ohlc"] = out
    return out


def _rsi_wilder(close, n=RSI_LEN):
    """Wilder's RSI (exponential smoothing, alpha=1/n)."""
    chg = close.diff()
    gain = chg.clip(lower=0)
    loss = (-chg).clip(lower=0)
    ag = gain.ewm(alpha=1.0 / n, adjust=False, min_periods=n).mean()
    al = loss.ewm(alpha=1.0 / n, adjust=False, min_periods=n).mean()
    rs = ag / al
    return 100 - 100 / (1 + rs)


def _sleeve_returns(ticker, exit_rsi, aggressive):
    """Daily strategy returns for one ETF sleeve + trade stats.

    Signal at close t; execution at next open (repo daily convention).
    Position: 0 or 1 unit (2 units while RSI<20 in aggressive mode).
    Exit when RSI(4) > exit_rsi at close; exit executes at next open.
    Returns (daily return Series, trade-stats dict).
    """
    df = _load()[ticker]
    close = df["close"]
    op = df["open"]
    rsi = _rsi_wilder(close)
    sma = close.rolling(MA_LEN).mean()
    # day return: bought at open, held to close of the same day
    day_ret = close / op - 1
    # signal known at close t applies to day t+1
    sig_entry = (close > sma) & (rsi < ENTRY_RSI)
    sig_add = rsi < ADD_RSI
    sig_exit = rsi > exit_rsi
    n = len(close)
    pos = np.zeros(n)  # position held during day i (set at open of i)
    in_trade = False
    units = 0
    entry_idx = None
    trades = []  # (entry day idx, exit day idx, return)
    for i in range(n):
        # state at open of day i reflects signals through close i-1
        if i == 0:
            continue
        if not in_trade:
            if bool(sig_entry.iloc[i - 1]):
                in_trade = True
                units = 1
                entry_idx = i
                pos[i] = 1
        else:
            if bool(sig_exit.iloc[i - 1]):
                in_trade = False
                trades.append((entry_idx, i - 1))
                units = 0
                pos[i] = 0
            else:
                if aggressive and bool(sig_add.iloc[i - 1]):
                    units = 2
                pos[i] = units
    if in_trade:
        trades.append((entry_idx, n - 1))
    rets = pd.Series(pos * day_ret.fillna(0).to_numpy(), index=close.index)
    # trade stats: trade return = sum of daily sleeve returns over the trade
    t_rets = []
    for a, b in trades:
        seg = rets.iloc[a : b + 1]
        t_rets.append(float((1 + seg).prod() - 1) if len(seg) else 0.0)
    t_rets = np.array(t_rets)
    wins = t_rets[t_rets > 0]
    losses = t_rets[t_rets <= 0]
    holds = np.array([b - a + 1 for (a, b) in trades])
    stats = {
        "n_trades": int(len(t_rets)),
        "win_rate": float((t_rets > 0).mean()) if len(t_rets) else np.nan,
        "avg_trade": float(t_rets.mean()) if len(t_rets) else np.nan,
        "avg_hold": float(holds.mean()) if len(holds) else np.nan,
        "profit_factor": float(wins.sum() / -losses.sum()) if len(losses) and losses.sum() != 0 else np.nan,
        "invested": float((pos > 0).mean()),
    }
    return rets, stats


def compute_mode_returns(mode):
    """Daily strategy returns for one mode (equal-weight sleeves)."""
    cfg = MODE_REGISTRY[mode]
    sleeves = []
    stats = {}
    for t in cfg["tickers"]:
        r, st = _sleeve_returns(t, cfg["exit"], cfg["aggressive"])
        sleeves.append(r)
        stats[t] = st
    port = pd.concat(sleeves, axis=1).mean(axis=1)
    port.attrs["sleeve_stats"] = stats
    return port


def _stats(rets):
    r = pd.Series(rets).dropna()
    if len(r) == 0:
        return {"n": 0, "cagr": np.nan, "sharpe": np.nan, "maxdd": np.nan}
    eq = (1 + r).cumprod()
    yrs = len(r) / 252
    cagr = eq.iloc[-1] ** (1 / yrs) - 1 if yrs > 0 else np.nan
    vol = r.std(ddof=1) * np.sqrt(252)
    sharpe = (r.mean() * 252) / vol if vol > 0 else np.nan
    maxdd = (eq / eq.cummax() - 1).min()
    return {"n": int(len(r)), "cagr": cagr, "sharpe": sharpe, "maxdd": maxdd}


class ConnorsrsiAlgo(Algo):
    """Algo-subclass wrapper (sandbox-only; the runner never sees it)."""

    SELF_LOADING = True

    def __init__(self, mode="spy_exit55", **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown connorsrsi mode: {mode}")
        self.mode = mode

    @staticmethod
    def from_registry(mode, **kwargs):
        return ConnorsrsiAlgo(mode=mode, **kwargs)

    def run(self, S=None, n_jobs=1, log_progress=True):
        rets = compute_mode_returns(self.mode)
        out = type("ConnorsrsiResult", (), {})()
        out.mode = self.mode
        out.returns = rets
        out.equity = (1 + rets).cumprod()
        out.sleeve_stats = rets.attrs.get("sleeve_stats", {})
        return out


def run_mode(mode):
    return ConnorsrsiAlgo.from_registry(mode).run()


def main():
    print("=" * 76)
    print("CONNORS RSI(4) — Connors & Alvarez (2009), High Probability ETF Trading")
    print("Book (20 ETFs): 77% winners, +1.06% avg trade, ~6-day avg hold, 786 signals;")
    print("  exit RSI(4)>55. Recap 5-ETF figures (76%/8.5%/16.2%/PF 1.76) UNVERIFIED —")
    print("  see SOURCE; not a validation target for this 2-ETF build.")
    print("=" * 76)
    for mode in MODE_REGISTRY:
        res = run_mode(mode)
        st = _stats(res.returns)
        assert res.equity.notna().all() and (res.equity > 0).all(), "degenerate equity!"
        print(f"\n--- {mode} — {MODE_REGISTRY[mode]['label']} ---")
        print(
            f"  N={st['n']:5d}d  CAGR {st['cagr'] * 100:6.2f}%  "
            f"Sharpe {st['sharpe']:5.3f}  MaxDD {st['maxdd'] * 100:6.2f}%"
        )
        for t, s in res.sleeve_stats.items():
            print(
                f"    {t}: trades {s['n_trades']:4d}  win {s['win_rate'] * 100:5.1f}%  "
                f"avg trade {s['avg_trade'] * 100:+5.2f}%  avg hold {s['avg_hold']:4.1f}d  "
                f"PF {s['profit_factor']:4.2f}  invested {s['invested'] * 100:4.1f}%"
            )
    print("\nDone.")


if __name__ == "__main__":
    main()
