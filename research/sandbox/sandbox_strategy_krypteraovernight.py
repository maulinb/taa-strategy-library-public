#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
KRYPTERA OVERNIGHT 10-DAY LOW — "The Strategy That Only Works 7% of the
Time" (Kryptera, Medium, 2026-10-21). SPY-only conditional overnight
dip-buy + N-sweep.

Buy SPY at the close when (1) it closes at a new 10-day closing low AND
(2) it is still above its 200-day moving average; sell at the next
morning's open. No stop, no indicator stack. 1bp fees + 2bp slippage per
fill (3bp/fill). 1993–2025 (article); this build 1993-01-29–2026-10-23
(cache window). In the market ~7% of the time (93% cash).

SOURCE:
  - Article: Kryptera, "The Strategy That Only Works 7% of the Time
    (And Why That's the Point)", Medium, 2026-10-21,
    https://medium.com/@Kryptera/the-strategy-that-only-works-7-of-the-time-and-why-thats-the-point-76a34a956942
    (captured 2026-10-27; literature copy at
    docs/literature/web/kryptera-overnight/ — source.md + retrieved lead
    text; full text and the article's Python code block were NOT
    retrievable in this session: Medium serves the remainder behind
    JS/paywall loading and blocks direct fetch (Cloudflare); no
    full-page PDF could be produced from this environment. The rules
    below are taken from the retrieved text and the task brief, and are
    validated against the article's summary claims — see Validation).
  - Rules as published (verified verbatim against the retrieved lead):
      1. "SPY closes at a new 10-day closing low."
      2. "SPY is still above its 200-day moving average, so the
         long-term trend is intact."
      3. "Buy the close. Sell the next morning's open."
      "There's no stop-loss, no indicator stack and no holding period.
      The position lasts one night, from the 4:00 PM close to the
      9:30 AM open." "The article didn't disclose its lookback window,
      so I picked N = 10 and built a sweep to test the others. I
      assumed 1bp in fees and 2bps in slippage on every fill, entry
      and exit, and ran 1993 to 2025 on SPY."
  - Published numbers (article summary; no per-trade table in the
    retrieved text): "ties Buy & Hold on Sharpe" and "loses badly on
    CAGR"; "in the market 7% of the time (93% cash)".
  - Replication status: LABELED RECONSTRUCTION of the article's stated
    rules (not a replication of the author's code — the code block was
    not retrievable).
  - What was implemented: signal at close t — close_t is the lowest
    close of the trailing 10 closes (incl. t) AND close_t > 200-day
    SMA of closes; buy at close_t, sell at open_{t+1}; 3bp cost per
    fill (entry + exit); one-night holds, no overlap possible; N-sweep
    modes N = 5/10/15/20 (headline N = 10).
  - Deviations / labeled assumptions: (D1) "New 10-day closing low"
    is read as close_t == min(close_{t-9..t}) (lowest close of the
    trailing 10 closes including today). The alternative reading
    (close_t strictly below all prior 9 closes) is identical whenever
    the low is unique, which is the normal case. (D2) The 200-day MA
    is a simple moving average of daily adjusted closes. (D3) Window
    is 1993-01-29–2026-10-23 (cache window) vs the article's
    1993–2025; the extra ~10 months of 2026 data are included and
    flagged. (D4) Costs are applied as (1-3bp)/(1+3bp) on the
    overnight leg — equivalent to 3bp per fill.
  - Validation (this build, SPY 1993-01-29–2026-10-23, daily, rf=0):
      N=10 (headline): 635 trades, invested 7.5% of days (published
      7% — match), CAGR 1.74% / Sharpe 0.692 / MaxDD -6.54%.
      B&H same window: 10.80% / 0.647 / -55.19%. Sharpe 0.692 vs
      B&H 0.647 confirms "ties Buy & Hold on Sharpe"; CAGR 1.74%
      vs 10.80% confirms "loses badly on CAGR". Per-trade: 61.1%
      win, +0.093% avg trade, profit factor 1.59, 1-night holds.
      Final equity 1.79x vs B&H 31.68x.
      N-sweep: N=5: 1192 trades, 14.0% invested, 1.71% / 0.537 /
      -12.21%. N=15: 427 trades, 5.0%, 1.24% / 0.563 / -7.60%.
      N=20: 320 trades, 3.8%, 0.82% / 0.412 / -6.13%. N=10 is the
      best Sharpe of the sweep — the author's pick is not cherry-
      picked upward on Sharpe, but N=5 earns the same CAGR with
      twice the exposure and a much worse drawdown.
  - DISTINCTION FROM strategy_overnight.py: that file is the
    Lou/Polk/Skouras overnight-leg decomposition (unconditional
    overnight holding, Haghani SPY overnight-only mode) and a
    sector-ETF overnight-momentum ranking — it holds the overnight
    leg unconditionally or by momentum rank. This build holds the
    overnight leg ONLY on nights after a 10-day closing low inside
    an uptrend — a conditional dip-buy, not an overnight factor.
    DISTINCTION FROM strategy_nightmom.py: that file is Haghani
    cross-sectional overnight momentum (monthly ranking of S&P 500
    members by overnight return) — stock-level, cross-sectional,
    monthly. This build is single-index, rule-based, daily.
    No other library/sandbox file buys the close on a 10-day closing
    low above the 200-day MA and sells the next open (verified by
    grep 2026-10-27).

ALGORITHM INTUITION:
  The overnight session is where the equity premium disproportionately
  lives (the close-to-open leg), and a fresh 10-day closing low inside
  an intact uptrend is a capitulation print: weak hands sold into the
  close, the trend filter says the regime hasn't broken, and the
  overnight gap tends to mean-revert toward the prior range. The bet
  is that the single most panicked close of the last two weeks, bought
  at that close and sold at the next open, captures the snap-back
  without ever holding the stock through a trading day. The 200-day
  guard is the only regime logic — in a real bear market the same
  10-day low means the trend itself is breaking, and the rule stands
  aside.

WHEN IT WORKS:
  Uptrends with periodic flushes to fresh 10-day lows — the 61% win
  rate comes from exactly this regime. High-volatility tape where
  closes are disorderly and opens gap back. The 7.5% exposure means
  the strategy is nearly always in cash, so it is nearly immune to
  daytime crashes by construction.

WHEN IT DOESN'T:
  Any regime where the overnight gap keeps going the wrong way —
  the rule buys every fresh low, so a grinding decline produces a
  string of small overnight losses (each ~-0.1% after costs) with no
  offsetting daytime gains, because it never holds the day session.
  The CAGR ceiling is structural: 7.5% exposure at +0.093% per
  trade cannot compound like buy-and-hold, however good the Sharpe
  looks — the Sharpe ties B&H only because the volatility is tiny,
  not because the return is competitive. The N-sweep shows the edge
  decays as N grows (N=20: 0.82% CAGR, 0.412 Sharpe): wider lows
  are rarer and less panicked.

PAPER-UNIQUE ITEMS:
  - SPY only, 1993–2025 (article); this build 1993-01-29–2026-10-23.
  - Entry: close is the lowest close of the trailing N closes
    (headline N = 10) AND close > 200-day SMA.
  - Execution: buy the signal close, sell the next morning's open.
  - No stop loss, no indicator stack, one-night hold.
  - Costs: 1bp fees + 2bp slippage per fill (3bp/fill, 6bp/round).
  - Published claims: Sharpe ties B&H; CAGR loses badly; 7% time
    in market (93% cash).

DRAWDOWN ANATOMY (this build — observed on SPY 1993-01-29–2026-10-23;
see main() output for figures):
  - Worst -6.54%, peak 2018-10-05 -> trough 2020-10-28 -> recovered
    2021-12-01 (~3.2 years peak-to-recovery). Shallow but very long:
    the strategy kept buying fresh lows through the 2018 Q4 selloff
    and the COVID crash, losing a little on most nights, and with
    only 7.5% exposure the recovery took three years. The drawdown
    is small in depth but the TIME to recover is the real cost of
    part-time strategies. OBSERVED.
  - Second -4.35%, peak 1997-10-24 -> trough 1997-10-28 -> recovered
    1998-08-05. The October 1997 mini-crash: fresh lows kept coming
    and the overnight gaps kept going down for a few nights.
    OBSERVED.
  - Third -4.22%, peak 2024-08-02 -> trough 2024-09-05 -> recovered
    2026-01-21. The August 2024 yen-carry unwind: same pattern —
    a cluster of fresh lows with adverse overnight gaps. OBSERVED.
  Lesson: the drawdowns are shallow because exposure is tiny, but
  every drawdown is a slow grind (months to years to recover) rather
  than a sharp V — the strategy's risk is time, not depth.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (NO row added — sandbox
    only until promotion is approved).
  - Strategy-specific: run `python3 research/sandbox/sandbox_strategy_krypteraovernight.py`
    (per-mode CAGR/Sharpe/MaxDD + trades / win / avg trade / PF /
    invested + B&H comparison + N-sweep table).
  - Spec: docs/specs/krypteraovernight.md.
  - Literature: docs/literature/web/kryptera-overnight/ (source.md +
    retrieved lead text; NO full-page PDF — Medium blocked direct
    fetch, see SOURCE).
  - Data: data/substack_ohlc.parquet via ensure_cache (SPY daily
    adjusted OHLC 1993-01-29–2026-10-23).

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

# --- Kryptera overnight parameters (article) ---
MA_LEN = 200  # 200-day SMA regime guard
COST_PER_FILL = 0.0003  # 1bp fees + 2bp slippage per fill

MODE_REGISTRY = {
    "kryptera_overnight10": {
        "label": "SPY overnight: new 10-day closing low + above SMA200 (headline)",
        "tickers": ["SPY"],
        "lookback": 10,
    },
    "kryptera_overnight5": {
        "label": "SPY overnight: new 5-day closing low + above SMA200 (sweep)",
        "tickers": ["SPY"],
        "lookback": 5,
    },
    "kryptera_overnight15": {
        "label": "SPY overnight: new 15-day closing low + above SMA200 (sweep)",
        "tickers": ["SPY"],
        "lookback": 15,
    },
    "kryptera_overnight20": {
        "label": "SPY overnight: new 20-day closing low + above SMA200 (sweep)",
        "tickers": ["SPY"],
        "lookback": 20,
    },
}

_CACHE = {}


def _load():
    if "ohlc" in _CACHE:
        return _CACHE["ohlc"]
    raw = pd.read_parquet(ensure_cache("substack_ohlc.parquet"))
    df = pd.DataFrame(
        {
            "open": raw["Open_SPY"],
            "close": raw["Close_SPY"],
        }
    ).dropna()
    _CACHE["ohlc"] = df
    return df


def _sleeve_returns(lookback):
    """Daily strategy returns + trade stats for the conditional overnight buy.

    DAILY cadence (deviates from the library's month-end convention):
    signal at close t (new N-day closing low + above 200-day SMA),
    buy at close t, sell at next open. One-night holds; a signal on
    consecutive nights produces consecutive independent one-night trades.
    Costs 3bp per fill, applied to the overnight leg.
    """
    df = _load()
    close, op = df["close"], df["open"]
    n = len(close)
    sma = close.rolling(MA_LEN).mean()
    low = close.rolling(lookback).min()
    sig = (close == low) & (close > sma)
    r = np.zeros(n)
    trades = []  # exit day idx (return lands on day i)
    for i in range(1, n):
        if bool(sig.iloc[i - 1]):
            # buy close_{i-1}, sell open_i; entry cost grosses up the buy,
            # exit cost nets down the sale
            r[i] = (op.iloc[i] / close.iloc[i - 1]) * (1 - COST_PER_FILL) / (1 + COST_PER_FILL) - 1
            trades.append(i)
    rets = pd.Series(r, index=close.index)
    t_rets = np.array([float(rets.iloc[i]) for i in trades])
    wins = t_rets[t_rets > 0]
    losses = t_rets[t_rets <= 0]
    stats = {
        "n_trades": int(len(t_rets)),
        "win_rate": float((t_rets > 0).mean()) if len(t_rets) else np.nan,
        "avg_trade": float(t_rets.mean()) if len(t_rets) else np.nan,
        "avg_hold": 1.0,
        "profit_factor": float(wins.sum() / -losses.sum()) if len(losses) and losses.sum() != 0 else np.nan,
        "invested": float((rets != 0).mean()),
    }
    return rets, stats


def compute_mode_returns(mode):
    """Daily strategy returns for one mode."""
    cfg = MODE_REGISTRY[mode]
    rets, stats = _sleeve_returns(cfg["lookback"])
    rets.attrs["trade_stats"] = stats
    return rets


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
    return {"n": int(len(r)), "cagr": cagr, "sharpe": sharpe, "maxdd": maxdd, "final_equity": float(eq.iloc[-1])}


def _buy_and_hold():
    df = _load()
    close = df["close"]
    r = (close / close.shift(1) - 1).fillna(0)
    return _stats(r)


class KrypteraovernightAlgo(Algo):
    """Algo-subclass wrapper (sandbox-only; the runner never sees it)."""

    SELF_LOADING = True

    def __init__(self, mode="kryptera_overnight10", **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown krypteraovernight mode: {mode}")
        self.mode = mode

    @staticmethod
    def from_registry(mode, **kwargs):
        return KrypteraovernightAlgo(mode=mode, **kwargs)

    def run(self, S=None, n_jobs=1, log_progress=True):
        rets = compute_mode_returns(self.mode)
        out = type("KrypteraovernightResult", (), {})()
        out.mode = self.mode
        out.returns = rets
        out.equity = (1 + rets).cumprod()
        out.trade_stats = rets.attrs.get("trade_stats", {})
        return out


def run_mode(mode):
    return KrypteraovernightAlgo.from_registry(mode).run()


def main():
    print("=" * 76)
    print("KRYPTERA OVERNIGHT 10-DAY LOW — 'The Strategy That Only Works 7%")
    print("of the Time' (Medium, 2026-10-21). SPY, 1993-01-29–2026-10-23.")
    print("Published: Sharpe ties B&H; CAGR loses badly; 7% time in market.")
    print("=" * 76)
    bh = _buy_and_hold()
    print(
        f"\nB&H SPY same window: CAGR {bh['cagr'] * 100:6.2f}%  "
        f"Sharpe {bh['sharpe']:5.3f}  MaxDD {bh['maxdd'] * 100:6.2f}%  "
        f"final {bh['final_equity']:.2f}x"
    )
    for mode in MODE_REGISTRY:
        res = run_mode(mode)
        st = _stats(res.returns)
        s = res.trade_stats
        assert res.equity.notna().all() and (res.equity > 0).all(), "degenerate equity!"
        print(f"\n--- {mode} — {MODE_REGISTRY[mode]['label']} ---")
        print(
            f"  N={st['n']:5d}d  CAGR {st['cagr'] * 100:6.2f}%  "
            f"Sharpe {st['sharpe']:5.3f}  MaxDD {st['maxdd'] * 100:6.2f}%  "
            f"final {st['final_equity']:.2f}x"
        )
        print(
            f"    trades {s['n_trades']:4d}  win {s['win_rate'] * 100:5.1f}%  "
            f"avg trade {s['avg_trade'] * 100:+5.3f}%  avg hold {s['avg_hold']:4.1f}d  "
            f"PF {s['profit_factor']:4.2f}  invested {s['invested'] * 100:4.1f}%"
        )
    print("\nDone.")


if __name__ == "__main__":
    main()
