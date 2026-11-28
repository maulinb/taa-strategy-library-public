#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
KRYPTERA DIP-BUY — "The Strategy That Lost the Race but Survived the Crash"
(Kryptera, Medium, 2026-10-20). SPY-only daily dip-buy + mirror-image control.

Buy SPY at the next day's open when it fell at least 0.5% (close-to-close)
AND Wilder's RSI(14) < 35; exit at the open after the next green day
(close > prior close). 0.01% fees + 0.02% slippage per fill (3bp/fill).
Mirror control: buy after a big UP day (+0.5%) with RSI(14) > 65, exit at
the open after the next red day. 192 trades (headline mode).

SOURCE:
  - Article: Kryptera, "The Strategy That Lost the Race but Survived the
    Crash", Medium, 2026-10-20,
    https://medium.com/@Kryptera/the-strategy-that-lost-the-race-but-survived-the-crash-a7f1e18138f5
    (captured 2026-10-27; literature copy at
    docs/literature/web/kryptera-dipbuy/ — source.md + retrieved lead
    text; full text beyond the lead was NOT retrievable in this session:
    Medium serves the remainder behind JS/paywall loading and blocks
    direct fetch (Cloudflare); no full-page PDF could be produced from
    this environment. The rules below are taken from the retrieved text
    and the task brief, and are validated against the article's two hard
    anchors — see Validation).
  - Rules as published (verified verbatim against the retrieved lead):
      "SPY must fall at least 0.5% that day; RSI(14) must be below 35...
      Entries happen at the next day's open to avoid lookahead bias,
      with 0.01% fees and 0.02% slippage on every fill. The exit comes
      after the next green day." Mirror: "buy after a big up day with
      RSI above 65."
  - Published numbers (article): 192 trades; MaxDD 17.7% vs ~55% for
    buy-and-hold; CAGR/Sharpe are in the article's charts, not its text
    (not retrievable); author verdict: the strategy "lost the Sharpe
    race" (lower Sharpe than B&H despite the drawdown cut).
  - Replication status: LABELED RECONSTRUCTION of the article's rules
    (not a replication of the author's code — the article's code/charts
    were not retrievable).
  - What was implemented: Wilder's RSI(14) on daily adjusted closes;
    entry signal at close t (close-to-close return <= -0.5% AND
    RSI(14) < 35), execution at next open; exit at the open after the
    first green day (close > prior close); single position, signals
    ignored while in a trade; 3bp cost per fill (entry + exit).
    Mirror mode is the symmetric rule (+0.5% / RSI > 65 / exit after
    first red day).
  - Deviations / labeled assumptions: (D1) "Fell at least 0.5% that day"
    is read as close-to-close return <= -0.5% (not open-to-close);
    the close-to-close reading reproduces the article's 192 trades
    EXACTLY (open-to-close gives 174), so this reading is validated,
    not merely assumed. (D2) "Green day" is read as close > prior
    close (not close > open); with exit at the open after that green
    day this reproduces MaxDD -17.73% vs the published 17.7%.
    (D3) "Exit after the next green day" is read as exit at the OPEN
    after the green close (symmetric with entry at open); exit at the
    green close instead gives 159 trades and MaxDD -17.19% — the
    open-after reading is the one matching both anchors.
    (D4) Window is 1993-01-29–2026-10-23 (first valid SPY bar in the
    cache through the latest cache date), vs the article's
    "1993 inception through today" (Oct 2026).
  - Validation (this build, SPY 1993-01-29–2026-10-23, daily, rf=0):
      Headline: 192 trades (EXACT match to published 192),
      CAGR 3.31% / Sharpe 0.436 / MaxDD -17.73% (published 17.7% —
      EXACT match). B&H same window: 10.80% / 0.647 / -55.19%
      (published "~55%" — match). Sharpe 0.436 < B&H 0.647 confirms
      the author's "lost the Sharpe race" verdict. Per-trade:
      65.1% win, +0.601% avg trade, profit factor 2.04, avg hold
      2.6 days, invested 5.8% of days. Final equity 2.99x vs B&H
      31.68x.
      Mirror (control): 420 trades, CAGR -1.11% / Sharpe -0.340 /
      MaxDD -35.13%, 41.0% win, -0.086% avg trade, PF 0.77,
      invested 15.0%, final equity 0.69x — buying strength LOSES
      money, so the dip-buy edge is real per-trade; the strategy
      still loses the Sharpe race because it is invested only 5.8%
      of days and its winners are small.
  - DISTINCTION FROM strategy_rsi2.py: that file is Connors-style
    RSI(2) probability-weighted rotation across 5 assets (RSI < 5/10/15
    entry weights, exit above the 5-day MA) — different RSI length,
    no -0.5% down-day filter, no next-green-day exit, multi-asset.
    DISTINCTION FROM sandbox_strategy_connorsrsi.py: Connors RSI(4)
    < 25 with a 200-day SMA guard and RSI-based exit (RSI > 55) —
    different RSI length (4 vs 14), different entry (no down-day
    magnitude filter), different exit (RSI level vs green day).
    DISTINCTION FROM strategy_ibsmeanrev.py: IBS-based (intraday
    close position) on QQQ — different signal entirely.
    No other library/sandbox file buys SPY on a -0.5% day + RSI(14)
    < 35 with a next-green-day exit (verified by grep 2026-10-27).

ALGORITHM INTUITION:
  A sharp one-day selloff that pushes the 14-day RSI under 35 is
  usually fast money de-risking, not a repricing of the trend — the
  next day or two tends to bounce as the selling exhausts itself.
  The -0.5% filter keeps the system out of ordinary red days (SPY
  closes red ~45% of days) and the RSI filter keeps it out of
  shallow pullbacks; the one-green-day exit takes the bounce and
  gets out before the next leg down. The bet is that oversold
  bounces are frequent and reliable enough (65% win, +0.60% per
  trade) to compound — but the mirror control shows the edge is
  directional (buying strength loses), and the low time-in-market
  means the compounding base is small.

WHEN IT WORKS:
  Choppy bull markets and sharp V-shaped selloffs with fast
  recoveries — the 2008 episode recovered in 18 days. Any regime
  where one-day flushes are followed by a green day within a few
  sessions: the system fires, banks ~+0.6%, and steps aside.

WHEN IT DOESN'T:
  Grinding bear markets and crash legs where the dip keeps dipping:
  the system buys the -0.5% day, the next days are red too, and each
  trade bleeds until a green day finally arrives (the COVID crash
  produced the joint-worst -17.73% drawdown and a ~5-year
  recovery). Strong trending markets with no qualifying down days:
  the system sits in cash earning nothing while B&H compounds —
  this is exactly why it loses the Sharpe race despite a 65% win
  rate and a 2.04 profit factor.

PAPER-UNIQUE ITEMS:
  - SPY only, 1993–Oct 2026.
  - Entry: close-to-close return <= -0.5% AND Wilder's RSI(14) < 35.
  - Execution at the NEXT OPEN after the signal close.
  - Exit: at the open after the first green day (close > prior close).
  - Costs: 0.01% fees + 0.02% slippage per fill (3bp/fill, 6bp/round).
  - Mirror control: +0.5% day AND RSI(14) > 65, exit after first red day.
  - Published anchors: 192 trades; MaxDD 17.7% vs ~55% B&H.

DRAWDOWN ANATOMY (this build — observed on SPY 1993-01-29–2026-10-23;
see main() output for figures):
  - Worst -17.73%, peak 2008-09-30 -> trough 2008-10-10 -> recovered
    2008-10-28 (18 days). GFC crash leg: the system kept buying
    -0.5% days into the October waterfall; each trade lost until a
    green day arrived. Fast recovery because the post-crash bounces
    were large and frequent. OBSERVED.
  - Joint-worst -17.73%, peak 2018-10-16 -> trough 2020-03-23 ->
    recovered 2025-04-09 (~6.5 years peak-to-recovery). The equity
    peaked in Oct 2018, then the COVID crash (dip-buying into the
    March 2020 waterfall) took it to the same depth — and because
    the system is invested only 5.8% of days, earning the loss back
    at ~+0.6% per trade took five years. This is the "lost the race"
    mechanism in one episode: shallow drawdowns that take forever
    to recover when time-in-market is tiny. OBSERVED.
  - Third -14.41%, peak 2001-08-31 -> trough 2001-09-21 -> recovered
    2002-06-27. Post-9/11 selloff: same mechanism on a smaller
    scale — buying dips into a grinding decline. OBSERVED.
  Lesson: judge this system on per-trade expectancy and time-in-market,
  not on CAGR alone — the edge is real (PF 2.04) but the compounding
  base is 5.8% of days, so any drawdown is repaid slowly.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (NO row added — sandbox
    only until promotion is approved).
  - Strategy-specific: run `python3 research/sandbox/sandbox_strategy_krypteradip.py`
    (per-mode CAGR/Sharpe/MaxDD + trades / win / avg trade / PF /
    avg hold / invested + B&H comparison).
  - Spec: docs/specs/krypteradip.md.
  - Literature: docs/literature/web/kryptera-dipbuy/ (source.md +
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

# --- Kryptera dip-buy parameters (article) ---
RSI_LEN = 14
DROP_PCT = -0.005  # entry: close-to-close return <= -0.5%
RISE_PCT = 0.005  # mirror entry: close-to-close return >= +0.5%
ENTRY_RSI = 35  # headline: RSI(14) < 35
MIRROR_RSI = 65  # mirror control: RSI(14) > 65
COST_PER_FILL = 0.0003  # 0.01% fees + 0.02% slippage per fill

MODE_REGISTRY = {
    "kryptera_dip": {
        "label": "SPY dip-buy: -0.5% day + RSI(14)<35, exit after next green day",
        "tickers": ["SPY"],
        "mirror": False,
    },
    "kryptera_dip_mirror": {
        "label": "SPY mirror control: +0.5% day + RSI(14)>65, exit after next red day",
        "tickers": ["SPY"],
        "mirror": True,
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


def _rsi_wilder(close, n=RSI_LEN):
    """Wilder's RSI (exponential smoothing, alpha=1/n)."""
    chg = close.diff()
    gain = chg.clip(lower=0)
    loss = (-chg).clip(lower=0)
    ag = gain.ewm(alpha=1.0 / n, adjust=False, min_periods=n).mean()
    al = loss.ewm(alpha=1.0 / n, adjust=False, min_periods=n).mean()
    rs = ag / al
    return 100 - 100 / (1 + rs)


def _sleeve_returns(mirror):
    """Daily strategy returns + trade stats for the SPY dip-buy (or mirror).

    DAILY cadence (deviates from the library's month-end convention):
    signal at close t, execution at next open. Single position; signals
    ignored while in a trade. Exit at the open after the first green
    (headline) / red (mirror) day. Costs 3bp per fill, applied on the
    entry day and the exit day.
    """
    df = _load()
    close, op = df["close"], df["open"]
    n = len(close)
    rsi = _rsi_wilder(close)
    c2c = close / close.shift(1) - 1
    if not mirror:
        sig_entry = (c2c <= DROP_PCT) & (rsi < ENTRY_RSI)
        sig_exit = c2c > 0  # green day: close above prior close
    else:
        sig_entry = (c2c >= RISE_PCT) & (rsi > MIRROR_RSI)
        sig_exit = c2c < 0  # red day
    r = np.zeros(n)
    in_trade = False
    entry_day = None
    trades = []  # (entry day idx, exit day idx)
    for i in range(1, n):
        if not in_trade:
            if bool(sig_entry.iloc[i - 1]):
                in_trade, entry_day = True, i
                # bought at open i: intraday leg, less entry-fill cost
                r[i] = (1 + close.iloc[i] / op.iloc[i] - 1) * (1 - COST_PER_FILL) - 1
        else:
            if bool(sig_exit.iloc[i - 1]):
                # sold at open i: overnight leg only, less exit-fill cost
                r[i] = (1 + op.iloc[i] / close.iloc[i - 1] - 1) * (1 - COST_PER_FILL) - 1
                trades.append((entry_day, i))
                in_trade = False
            else:
                r[i] = close.iloc[i] / close.iloc[i - 1] - 1
    if in_trade:
        trades.append((entry_day, n - 1))
    rets = pd.Series(r, index=close.index)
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
        "invested": float((rets != 0).mean()),
    }
    return rets, stats


def compute_mode_returns(mode):
    """Daily strategy returns for one mode."""
    cfg = MODE_REGISTRY[mode]
    rets, stats = _sleeve_returns(cfg["mirror"])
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


class KrypteradipAlgo(Algo):
    """Algo-subclass wrapper (sandbox-only; the runner never sees it)."""

    SELF_LOADING = True

    def __init__(self, mode="kryptera_dip", **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown krypteradip mode: {mode}")
        self.mode = mode

    @staticmethod
    def from_registry(mode, **kwargs):
        return KrypteradipAlgo(mode=mode, **kwargs)

    def run(self, S=None, n_jobs=1, log_progress=True):
        rets = compute_mode_returns(self.mode)
        out = type("KrypteradipResult", (), {})()
        out.mode = self.mode
        out.returns = rets
        out.equity = (1 + rets).cumprod()
        out.trade_stats = rets.attrs.get("trade_stats", {})
        return out


def run_mode(mode):
    return KrypteradipAlgo.from_registry(mode).run()


def main():
    print("=" * 76)
    print("KRYPTERA DIP-BUY — 'The Strategy That Lost the Race but Survived")
    print("the Crash' (Medium, 2026-10-20). SPY, 1993-01-29–2026-10-23.")
    print("Published: 192 trades; MaxDD 17.7% vs ~55% B&H; 'lost the Sharpe race'.")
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
            f"avg trade {s['avg_trade'] * 100:+5.2f}%  avg hold {s['avg_hold']:4.1f}d  "
            f"PF {s['profit_factor']:4.2f}  invested {s['invested'] * 100:4.1f}%"
        )
    print("\nDone.")


if __name__ == "__main__":
    main()
