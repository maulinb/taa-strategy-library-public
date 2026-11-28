#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
KRYPTERA BOLLINGER RSI DIP — "I Added a Bollinger Band Filter to My
RSI Strategy. Removing It Made the Strategy Better" (Kryptera,
Medium, 2026-10-16). SPY dip-buy: Bollinger + double-RSI + 200-day
filter, RSI-based exit — run with and without the Bollinger filter.

Buy SPY at the next open when (1) the close is below the lower
Bollinger Band, (2) RSI(2) < 15 AND lower than the day before, and
(3) the close is above the 200-day moving average; sell at the next
open when RSI(2) climbs back to 70. The article's finding is that
the Bollinger filter HURT — the RSI-only version did better — so
both versions are built as modes. 1993–2026, SPY adjusted closes.

SOURCE:
  - Article: Kryptera, "I Added a Bollinger Band Filter to My RSI
    Strategy. Removing It Made the Strategy Better", Medium,
    2026-10-16,
    https://medium.com/@Kryptera/i-added-a-bollinger-band-filter-to-my-rsi-strategy-removing-it-made-the-strategy-better-3b1c42843a8d
    (captured 2026-10-27; literature copy at
    docs/literature/web/kryptera-bollrsi/ — source.md + retrieved
    lead text; the article is MEMBER-ONLY and the full text beyond
    the lead was NOT retrievable in this session: Medium serves the
    remainder behind JS/paywall loading; no full-page PDF could be
    produced from this environment).
  - Rules as published (verified verbatim against the retrieved lead):
      1. "A tweaked Bollinger filter: the close must be below the
         lower band."
      2. "RSI applied twice: RSI is below 15 and lower than the day
         before."
      3. "A market regime filter: only trade when the close is above
         the 200-day moving average."
      4. "An indicator-based exit: sell when RSI climbs back to 70."
      "The article claimed an 86% win rate. It didn't say what RSI
      length to use, so I assumed RSI(2)..."
      "I coded it in Python with vectorbt, added fees and slippage,
      and filled trades at the next day's open..."
  - Published numbers (article summary): an 86% win rate claimed
    for the original recipe (the article the author is rebuilding);
    the author's own finding is that REMOVING the Bollinger filter
    made the strategy better. No CAGR/Sharpe/MaxDD/trade-count
    anchors were retrievable — validation below is against the 86%
    win-rate claim and the with-vs-without-filter ordering.
  - Replication status: LABELED RECONSTRUCTION of the article's
    stated rules (not a replication of the author's code — the code
    block was not retrievable).
  - What was implemented: Wilder's RSI(2) on daily adjusted closes;
    Bollinger Bands (20-day SMA +/- 2 standard deviations — the
    standard parameters; the article calls the filter "tweaked"
    without saying how, see D1); entry signal at close t (close <
    lower band AND RSI(2) < 15 AND RSI(2) < RSI(2) yesterday AND
    close > 200-day SMA), execution at next open; exit at the open
    after the first close with RSI(2) >= 70; single position;
    3bp cost per fill. The no-filter mode drops condition (1).
  - Deviations / labeled assumptions: (D1) Bollinger Bands are
    20-period, 2 standard deviations (the textbook default). The
    article says "tweaked" but does not say how; no tweak variant
    was tested because the tweak is unspecified. (D2) RSI length
    is RSI(2), the author's own stated assumption. (D3) Costs
    3bp/fill (1bp fees + 2bp slippage), the author's house
    convention; the amounts are not visible in the retrieved text.
    (D4) Window is 1993-01-29–2026-10-23 (first valid SPY bar in
    the cache through the latest cache date) vs the article's
    1993–Oct 2026.
  - Validation (this build, SPY 1993-01-29–2026-10-23, daily, rf=0):
      With Bollinger filter: 99 trades, CAGR 3.29% / Sharpe 0.692 /
      MaxDD -7.20%, 77.8% win, +1.12% avg trade, PF 5.28, avg hold
      5.8d, invested 6.8%, final 2.97x. Without filter: 365 trades,
      6.21% / 0.791 / -14.07%, 75.6% win, +0.57% avg trade, PF 2.68,
      avg hold 5.6d, invested 23.8%, final 7.62x. B&H same window:
      10.80% / 0.647 / -55.19%, final 31.68x. The author's central
      finding CONFIRMS: removing the filter roughly doubles CAGR
      (3.29% -> 6.21%) and lifts Sharpe (0.692 -> 0.791), at the
      cost of a larger MaxDD (-7.20% -> -14.07%). The 86% win-rate
      claim is NOT matched: the with-filter version wins 77.8% of
      99 trades (the claim was for "the original recipe" the author
      was rebuilding, on an undisclosed window — directionally high
      but 8.2pp below the claim; the no-filter version wins 75.6%).
      The filter's value is per-trade quality (PF 5.28 vs 2.68,
      avg trade +1.12% vs +0.57%); its cost is idleness (invested
      6.8% vs 23.8%). VERDICT: MIXED — the with-vs-without ordering
      (the article's actual finding) validates exactly, the win-rate
      anchor does not. Honest negative on the headline recipe as a
      return engine (3.29% CAGR), and the no-filter version is
      itself just the Quiet-RSI family with an RSI-based exit.
  - DISTINCTION FROM sandbox_strategy_krypteraquietrsi.py: that
    file is RSI(2) < 15 + 200-day SMA with a 5-day-MA exit — no
    Bollinger filter, no falling-RSI condition, different exit
    (price-based vs RSI-based). DISTINCTION FROM
    sandbox_strategy_qlrsi2dips.py: stock-level PIT S&P 500
    RSI(2)-dip rule — different universe and construction.
    No other library/sandbox file combines a Bollinger lower-band
    filter with a double RSI(2) condition on SPY (verified by grep
    2026-10-27).

ALGORITHM INTUITION:
  Two independent oversold readings should agree before buying a
  panic: price must be outside its own recent volatility envelope
  (below the lower Bollinger Band) AND momentum must be both deeply
  oversold and still falling (RSI(2) < 15 and lower than yesterday),
  all inside a confirmed uptrend (above the 200-day average). The
  exit at RSI(2) 70 takes the trade off once the bounce has fully
  retraced. The bet is that stacked oversold filters raise the win
  rate — the article's 86% claim — but the author's finding is that
  the extra filter mostly filters out good trades, so the simpler
  version wins on total return.

WHEN IT WORKS:
  Sharp V-shaped selloffs inside a rising 200-day average, where
  price pierces the lower band and RSI(2) craters together, then
  snaps back to RSI 70 within days. The with-filter version fires
  rarely and (if the 86% claim holds) wins most of those.

WHEN IT DOESN'T:
  Slow grinds where price hugs the lower band without RSI(2)
  cratering (filter blocks entries that would have paid); bear
  markets where the 200-day filter fails late; and calm bull
  markets where the system sits in cash. The with-filter version's
  failure mode is idleness — it can go months without a trade —
  while the no-filter version's failure mode is catching falling
  knives on RSI(2) whipsaws.

PAPER-UNIQUE ITEMS:
  - SPY only, 1993–Oct 2026.
  - Entry: close < lower Bollinger Band (20, 2σ — labeled, D1)
    AND RSI(2) < 15 AND RSI(2) falling day-over-day AND close >
    200-day SMA.
  - Exit: RSI(2) >= 70.
  - Execution at the next day's open; costs 3bp/fill (labeled, D3).
  - Published anchors: 86% win rate (original recipe); removing
    the Bollinger filter made the strategy better (author's finding).

DRAWDOWN ANATOMY (this build — observed on SPY 1993-01-29–2026-10-23;
see main() output for figures):
  - With-filter worst -7.20%, peak 2025-02-28 -> trough 2025-03-13
    -> recovered 2026-02-06 (~11 months peak-to-recovery). The
    Feb-Mar 2025 tariff selloff: a rare with-filter entry caught a
    leg that kept falling, and the system then sat in cash for
    almost a year earning nothing while the loss was re-earned at
    +1.12% per trade. OBSERVED.
  - No-filter worst -14.07%, peak 2011-07-20 -> trough 2011-08-08
    -> recovered 2012-07-13 (~1 year). The 2011 debt-ceiling
    selloff, same mechanism as the Quiet-RSI build — repeated
    washout buys into a falling market while the 200-day filter
    still passed. OBSERVED.
  Lesson: on a filter-stacked dip-buy the drawdown is small in
  absolute terms but long in calendar time, because the system is
  invested only 7-24% of days and re-earns losses slowly. The
  filter trades return for drawdown protection, one-for-one.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (NO row added — sandbox
    only until promotion is approved).
  - Strategy-specific: run `python3 research/sandbox/
    sandbox_strategy_krypterabollrsi.py` (per-mode CAGR/Sharpe/
    MaxDD + trades / win / avg trade / PF / avg hold / invested +
    B&H SPY comparison).
  - Spec: docs/specs/krypterabollrsi.md.
  - Literature: docs/literature/web/kryptera-bollrsi/ (source.md +
    retrieved lead text; NO full-page PDF — Medium member-only,
    see SOURCE).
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

RSI_LEN = 2
RSI_ENTRY = 15.0
RSI_EXIT = 70.0
BB_LEN = 20
BB_SIGMA = 2.0
MA_LONG = 200
COST_PER_FILL = 0.0003  # 0.01% fees + 0.02% slippage per fill

MODE_REGISTRY = {
    "kryptera_bollrsi": {
        "label": "SPY Bollinger(20,2) + RSI(2)<15 falling + >200d SMA, exit RSI(2)>=70",
        "tickers": ["SPY"],
        "bollinger": True,
    },
    "kryptera_bollrsi_nofilter": {
        "label": "Same rule WITHOUT the Bollinger filter (author's better version)",
        "tickers": ["SPY"],
        "bollinger": False,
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
    chg = close.diff()
    gain = chg.clip(lower=0)
    loss = (-chg).clip(lower=0)
    ag = gain.ewm(alpha=1.0 / n, adjust=False, min_periods=n).mean()
    al = loss.ewm(alpha=1.0 / n, adjust=False, min_periods=n).mean()
    rs = ag / al
    return 100 - 100 / (1 + rs)


def _sleeve_returns(bollinger):
    """Daily strategy returns + trade stats for the Bollinger+RSI dip-buy.

    DAILY cadence: signal at close t, execution at next open. Exit at
    the open after the first close with RSI(2) >= 70. Single position;
    signals ignored while in a trade. Costs 3bp per fill.
    """
    df = _load()
    close, op = df["close"], df["open"]
    n = len(close)
    rsi = _rsi_wilder(close)
    sma200 = close.rolling(MA_LONG).mean()
    bb_mid = close.rolling(BB_LEN).mean()
    bb_sd = close.rolling(BB_LEN).std(ddof=1)
    bb_low = bb_mid - BB_SIGMA * bb_sd
    sig_rsi = (rsi < RSI_ENTRY) & (rsi < rsi.shift(1))
    sig_entry = sig_rsi & (close > sma200)
    if bollinger:
        sig_entry = sig_entry & (close < bb_low)
    sig_exit = rsi >= RSI_EXIT
    r = np.zeros(n)
    in_trade = False
    entry_day = None
    trades = []
    for i in range(1, n):
        if not in_trade:
            if bool(sig_entry.iloc[i - 1]):
                in_trade, entry_day = True, i
                r[i] = close.iloc[i] / op.iloc[i] - 1 - COST_PER_FILL
        else:
            if bool(sig_exit.iloc[i - 1]):
                r[i] = op.iloc[i] / close.iloc[i - 1] - 1 - COST_PER_FILL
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
    cfg = MODE_REGISTRY[mode]
    rets, stats = _sleeve_returns(cfg["bollinger"])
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
    dd = eq / eq.cummax() - 1
    trough = dd.idxmin()
    peak = eq.loc[:trough].idxmax()
    rec = eq.loc[trough:]
    rec = rec[rec >= eq.loc[peak]]
    rec_date = rec.index[0] if len(rec) else pd.NaT
    return {
        "n": int(len(r)),
        "cagr": cagr,
        "sharpe": sharpe,
        "maxdd": maxdd,
        "final_equity": float(eq.iloc[-1]),
        "dd_peak": peak,
        "dd_trough": trough,
        "dd_recover": rec_date,
    }


def _buy_and_hold():
    df = _load()
    close = df["close"]
    r = (close / close.shift(1) - 1).fillna(0)
    return _stats(r)


class KrypteraBollRsiAlgo(Algo):
    """Algo-subclass wrapper (sandbox-only; the runner never sees it)."""

    SELF_LOADING = True

    def __init__(self, mode="kryptera_bollrsi", **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown krypterabollrsi mode: {mode}")
        self.mode = mode

    @staticmethod
    def from_registry(mode, **kwargs):
        return KrypteraBollRsiAlgo(mode=mode, **kwargs)

    def run(self, S=None, n_jobs=1, log_progress=True):
        rets = compute_mode_returns(self.mode)
        out = type("KrypteraBollRsiResult", (), {})()
        out.mode = self.mode
        out.returns = rets
        out.equity = (1 + rets).cumprod()
        out.trade_stats = rets.attrs.get("trade_stats", {})
        return out


def run_mode(mode):
    return KrypteraBollRsiAlgo.from_registry(mode).run()


def main():
    print("=" * 76)
    print("KRYPTERA BOLLINGER RSI DIP — 'Removing It Made the Strategy Better'")
    print("(Medium, 2026-10-16). SPY, 1993-01-29–2026-10-23.")
    print("Published: 86% win rate claimed (original recipe); removing the")
    print("Bollinger filter made the strategy better (author's finding).")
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
        print(f"    worst DD peak {st['dd_peak'].date()} trough {st['dd_trough'].date()} recover {st['dd_recover']}")
        print(
            f"    trades {s['n_trades']:4d}  win {s['win_rate'] * 100:5.1f}%  "
            f"avg trade {s['avg_trade'] * 100:+5.2f}%  avg hold {s['avg_hold']:4.1f}d  "
            f"PF {s['profit_factor']:4.2f}  invested {s['invested'] * 100:4.1f}%"
        )
    print("\nDone.")


if __name__ == "__main__":
    main()
