#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
KRYPTERA QUIET RSI DIP — "The Quiet Strategy: What Happens When You
Only Buy the S&P 500's Worst Days" (Kryptera, Medium, 2026-10-13).
SPY-only RSI(2) dip-buy inside an uptrend.

Buy SPY when RSI(2) < 15 while the close is above its 200-day moving
average; exit at the first close back above the 5-day moving average.
1993–2026, SPY adjusted closes. 0.01% fees + 0.02% slippage per fill
(3bp/fill, Kryptera's house convention — the article's cost line is
not visible in the retrieved text; see SOURCE).

SOURCE:
  - Article: Kryptera, "The Quiet Strategy: What Happens When You
    Only Buy the S&P 500's Worst Days", Medium, 2026-10-13,
    https://medium.com/@Kryptera/the-quiet-strategy-what-happens-when-you-only-buy-the-s-p-500s-worst-days-d575512d9ecf
    (captured 2026-10-27; literature copy at
    docs/literature/web/kryptera-quietrsi/ — source.md + retrieved
    lead text; the article is MEMBER-ONLY and the full text beyond
    the lead was NOT retrievable in this session: Medium serves the
    remainder behind JS/paywall loading; no full-page PDF could be
    produced from this environment).
  - Rules as published (verified verbatim against the retrieved lead):
      1. "Structural filter — only trade when price is above its
         200-day moving average."
      2. "Entry trigger — a 2-period RSI dropping below 15."
      3. (exit, paraphrased from the lead) "steps back out the
         moment price reclaims its short-term average."
  - Published numbers (article subtitle/summary): "a rule-based
    backtest of a 2-period RSI dip buyer on SPY, 1993–2026 — and why
    633 trades and a 70% drawdown cut matter more than the CAGR gap."
    Anchors: 633 trades; MaxDD cut ~70% vs B&H.
  - Replication status: LABELED RECONSTRUCTION of the article's
    stated rules (not a replication of the author's code — the code
    block was not retrievable).
  - What was implemented: Wilder's RSI(2) on daily adjusted closes;
    entry signal at close t (RSI(2) < 15 AND close > 200-day SMA),
    execution at next open (headline) or at the signal close
    (variant); exit at the open after the first close above the
    5-day SMA (headline) or at that close (variant); single
    position; 3bp cost per fill.
  - Deviations / labeled assumptions: (D1) "Reclaims its short-term
    average" is read as close above the 5-day SMA — the standard
    Connors exit, and the same exit the QuanterLab RSI(2) study
    (sandbox_strategy_qlrsi2dips.py) uses. The 633-trade anchor is
    the test of this reading (see Validation). (D2) Execution at the
    next open, the author's house convention in his other October
    2026 articles; a close-fill variant is run alongside to show
    the sensitivity. (D3) Costs 3bp/fill (house convention; not
    visible in the retrieved text). (D4) Window is
    1993-01-29–2026-10-23 (first valid SPY bar in the cache through
    the latest cache date) vs the article's 1993–Oct 2026.
  - Validation (this build, SPY 1993-01-29–2026-10-23, daily, rf=0):
      Headline (next-open fills): 392 trades, CAGR 5.03% / Sharpe
      0.713 / MaxDD -14.59%, 73.5% win, +0.43% avg trade, PF 2.32,
      avg hold 4.3d, invested 20.0%, final 5.22x. B&H same window:
      10.80% / 0.647 / -55.19%, final 31.68x. Close-fill variant:
      392 trades, 5.21% / 0.736 / -14.30% — execution is not the
      difference. MaxDD cut: -14.59% vs -55.19% = 73.6% cut,
      CONFIRMS the published "~70% drawdown cut". BUT the trade
      count does NOT match: 392 vs the published 633. Twelve
      rule-reading variants were tested against the 633 anchor
      (2026-10-27): Wilder vs SMA-based RSI(2); 200-day SMA vs EMA
      vs no filter; exits at close > 5/10/20-day MA, RSI > 50/55/60/
      65/70, close > prior high — the closest were SMA-RSI(2) with
      the 200-day filter and a 5-day-MA exit (738) and Wilder RSI(2)
      with NO 200-day filter and an RSI>50 exit (584). No faithful
      reading of the retrieved rules reproduces 633. The member-only
      remainder of the article likely holds a different exit or an
      additional entry detail (or the author counts trades
      differently, e.g. overlapping/scale-in entries). The 633
      anchor is therefore reported as UNMATCHED, not fudged.
      VERDICT: PARTIAL — the drawdown-cut claim confirms and the
      per-trade edge is strong (PF 2.32, 73.5% win, Sharpe 0.713 >
      B&H 0.647), but the trade-count anchor fails, so the build is
      a labeled reconstruction of the retrieved rules, not a
      verified replication. Do NOT promote until the 633 gap is
      resolved against the full article text.
  - DISTINCTION FROM sandbox_strategy_qlrsi2dips.py: that file is
    the same dip rule applied to the PIT S&P 500 stock cross-section
    with a 1/10-of-book sizing engine and VIX/quiet/Hurst arms —
    a stock-picker. This build is the SINGLE-ASSET SPY version the
    Kryptera article tests, with next-open fills. DISTINCTION FROM
    strategy_rsi2.py: Connors-style RSI(2) probability-weighted
    rotation across 5 assets — different construction, no 200-day
    filter, no 5-day-MA exit. DISTINCTION FROM
    sandbox_strategy_connorsrsi.py: Connors RSI(4) < 25 with an
    RSI-based exit — different RSI length and exit.
    No other library/sandbox file runs RSI(2) < 15 + 200-day SMA
    with a 5-day-MA exit on SPY alone (verified by grep 2026-10-27).

ALGORITHM INTUITION:
  A two-day washout inside a confirmed uptrend is usually liquidity,
  not information: the 200-day filter keeps the system out of
  genuine bear markets, the RSI(2) < 15 trigger fires only on the
  sharpest selloffs, and the first close back above the 5-day
  average banks the bounce and steps aside. The bet is the classic
  Connors mean-reversion bet, restricted to the asset and the regime
  where it is most reliable — SPY in an uptrend.

WHEN IT WORKS:
  Choppy bull markets with frequent sharp 1-2 day selloffs that
  bounce within days; V-shaped pullbacks inside a rising 200-day
  average. The system fires often (hundreds of trades) and banks
  small, frequent bounces.

WHEN IT DOESN'T:
  Grinding bear markets where the 200-day filter fails late (the
  filter lags the turn, so early-crash dips are still bought);
  strong trending markets with no qualifying washouts (sits in cash
  earning nothing while B&H compounds); and the specific failure
  the QuanterLab study documents for this exact rule — after costs
  the edge is thin and concentrated in stressed years.

PAPER-UNIQUE ITEMS:
  - SPY only, 1993–Oct 2026.
  - Entry: Wilder's RSI(2) < 15 AND close > 200-day SMA.
  - Exit: first close back above the 5-day SMA.
  - Execution at the next open (headline) / signal close (variant).
  - Costs: 3bp/fill (labeled, D3).
  - Published anchors: 633 trades; MaxDD cut ~70% vs B&H.

DRAWDOWN ANATOMY (this build — observed on SPY 1993-01-29–2026-10-23;
see main() output for figures):
  - Worst -14.59%, peak 2011-07-13 -> trough 2011-08-08 -> recovered
    2013-01-02 (~1.5 years peak-to-recovery). The 2011 debt-ceiling
    selloff: the system bought washouts into a falling market while
    the 200-day filter was still (barely) passed, then sat in cash
    earning nothing while the equity slowly re-earned the loss at
    ~+0.43% per trade. OBSERVED.
  - The MaxDD story is the strategy's point: -14.59% vs B&H
    -55.19% is a 73.6% cut, matching the article's "~70%
    drawdown cut" claim. The cost is CAGR: 5.03% vs 10.80%, invested
    only 20.0% of days. OBSERVED.
  Lesson: the edge is real per-trade (PF 2.32) and the drawdown cut
  is real, but the system forfeits most of the market's drift by
  design — the same "lost the race" mechanism as the Kryptera
  dip-buy, with a better Sharpe (0.713 vs B&H 0.647) because it is
  invested four times as often.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (NO row added — sandbox
    only until promotion is approved).
  - Strategy-specific: run `python3 research/sandbox/
    sandbox_strategy_krypteraquietrsi.py` (per-mode CAGR/Sharpe/
    MaxDD + trades / win / avg trade / PF / avg hold / invested +
    B&H SPY comparison).
  - Spec: docs/specs/krypteraquietrsi.md.
  - Literature: docs/literature/web/kryptera-quietrsi/ (source.md +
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
RSI_THRESH = 15.0
MA_LONG = 200
MA_SHORT = 5
COST_PER_FILL = 0.0003  # 0.01% fees + 0.02% slippage per fill

MODE_REGISTRY = {
    "kryptera_quietrsi": {
        "label": "SPY RSI(2)<15 + close>200d SMA, exit close>5d SMA, next-open fills",
        "tickers": ["SPY"],
        "fill": "open",
    },
    "kryptera_quietrsi_closefill": {
        "label": "Same rule, fills at the signal close (execution sensitivity)",
        "tickers": ["SPY"],
        "fill": "close",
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


def _sleeve_returns(fill):
    """Daily strategy returns + trade stats for the SPY RSI(2) dip-buy.

    DAILY cadence: signal at close t; headline execution at next open,
    variant at the signal close. Exit at the open after (headline) or
    at (variant) the first close above the 5-day SMA. Single position;
    signals ignored while in a trade. Costs 3bp per fill.
    """
    df = _load()
    close, op = df["close"], df["open"]
    n = len(close)
    rsi = _rsi_wilder(close)
    sma200 = close.rolling(MA_LONG).mean()
    sma5 = close.rolling(MA_SHORT).mean()
    sig_entry = (rsi < RSI_THRESH) & (close > sma200)
    sig_exit = close > sma5
    r = np.zeros(n)
    in_trade = False
    entry_day = None
    trades = []
    if fill == "open":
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
    else:  # close fills: trade at the signal close itself
        for i in range(n):
            if not in_trade:
                if bool(sig_entry.iloc[i]):
                    in_trade, entry_day = True, i
                    r[i] = -COST_PER_FILL
            else:
                if bool(sig_exit.iloc[i]):
                    r[i] = close.iloc[i] / close.iloc[i - 1] - 1 - COST_PER_FILL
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
    rets, stats = _sleeve_returns(cfg["fill"])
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


class KrypteraQuietRsiAlgo(Algo):
    """Algo-subclass wrapper (sandbox-only; the runner never sees it)."""

    SELF_LOADING = True

    def __init__(self, mode="kryptera_quietrsi", **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown krypteraquietrsi mode: {mode}")
        self.mode = mode

    @staticmethod
    def from_registry(mode, **kwargs):
        return KrypteraQuietRsiAlgo(mode=mode, **kwargs)

    def run(self, S=None, n_jobs=1, log_progress=True):
        rets = compute_mode_returns(self.mode)
        out = type("KrypteraQuietRsiResult", (), {})()
        out.mode = self.mode
        out.returns = rets
        out.equity = (1 + rets).cumprod()
        out.trade_stats = rets.attrs.get("trade_stats", {})
        return out


def run_mode(mode):
    return KrypteraQuietRsiAlgo.from_registry(mode).run()


def main():
    print("=" * 76)
    print("KRYPTERA QUIET RSI DIP — 'The Quiet Strategy'")
    print("(Medium, 2026-10-13). SPY, 1993-01-29–2026-10-23.")
    print("Published: 633 trades; MaxDD cut ~70% vs B&H.")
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
