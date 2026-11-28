#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
KRYPTERA IBS SHORT FXI — "The Short That Almost Broke Me: Betting
Against China's ETF with a Single Candle Ratio" (Kryptera, Medium,
2026-10-23). Short FXI when it closes near the top of its daily range;
cover when it closes near the bottom.

Short FXI at the next open when IBS > 0.9 at the close; cover at the
next open when IBS <= 0.25. IBS = (Close - Low) / (High - Low).
0.01% fees + 0.02% slippage per fill (3bp/fill, Kryptera's house
convention — the article's cost line is not visible in the retrieved
text; see SOURCE). Oct 2004–Oct 2026, FXI adjusted OHLC.

SOURCE:
  - Article: Kryptera, "The Short That Almost Broke Me: Betting
    Against China's ETF with a Single Candle Ratio", Medium,
    2026-10-23,
    https://medium.com/@Kryptera/the-short-that-almost-broke-me-betting-against-chinas-etf-with-a-single-candle-ratio-82ead07282b9
    (captured 2026-10-27; literature copy at
    docs/literature/web/kryptera-ibsshort-fxi/ — source.md + retrieved
    lead text; full text beyond the lead was NOT retrievable in this
    session: Medium serves the remainder behind JS/paywall loading;
    no full-page PDF could be produced from this environment).
  - Rules as published (verified verbatim against the retrieved lead):
      "Short FXI (the iShares China Large-Cap ETF) when IBS > 0.9"
      "Cover when IBS <= 0.25"
      "I ran it from October 2004 to October 2026 in vectorbt, on
      adjusted prices so dividends are accounted for."
      "The signal appears at the close of day t, but I don't pretend
      I can trade at that [close]" — sentence truncated in the fetch;
      the author's other October 2026 articles all fill at the NEXT
      OPEN, so next-open execution is used here and labeled (D1).
  - Published numbers (article subtitle/summary; no per-trade table
    in the retrieved text): "it lost to buy & hold, tied on Sharpe,
    and survived a 54% drawdown." No exact CAGR/Sharpe/trade-count
    anchors were retrievable — validation below is qualitative
    against those three claims.
  - Replication status: LABELED RECONSTRUCTION of the article's
    stated rules (not a replication of the author's code — the code
    block was not retrievable).
  - What was implemented: IBS on daily adjusted OHLC; signal at
    close t (IBS > THRESH), short at open t+1; cover signal at close
    t (IBS <= 0.25), cover at open t+1; single position; 3bp cost
    per fill. Short-leg daily P&L is the negative of the long leg.
    Modes are a threshold sensitivity sweep around the published 0.9.
  - Deviations / labeled assumptions: (D1) Next-open fills (see
    above); a close-fill variant was NOT run because the author's
    house convention is explicit in his other articles. (D2) Costs
    3bp/fill (1bp fees + 2bp slippage), the author's house convention;
    stock-borrow costs are NOT modeled (the article does not mention
    them) — real-world shorting would earn less than shown here.
    (D3) Window is 2004-10-08–2026-10-27 (first FXI bar through the
    latest cache date) vs the article's Oct 2004–Oct 2026.
  - Validation (this build, FXI 2004-10-08–2026-10-27, daily, rf=0):
      Headline IBS>0.90: 498 trades, CAGR 4.24% / Sharpe 0.321 /
      MaxDD -53.25%, 55.0% win, +0.23% avg trade, PF 1.23, avg hold
      5.1d, invested 45.4%, final 2.49x. B&H same window: 4.96% /
      0.311 / -72.68%, final 2.91x. All three published claims
      CONFIRM: lost to B&H on CAGR (4.24% < 4.96%); tied on Sharpe
      (0.321 vs 0.311); "survived a 54% drawdown" — the strategy's
      own MaxDD is -53.25%, i.e. the 54% figure is the strategy's
      worst drawdown, matched to within 0.75pp. The near-exact MaxDD
      match also corroborates the next-open execution reading (D1).
      Threshold sweep: IBS>0.80 gives -0.65% / 0.077 / -67.58%
      (707 trades, invested 66.2% — the extra trades are all
      low-quality fades); IBS>0.95 gives 2.76% / 0.264 / -46.16%
      (308 trades). The published 0.90 is the best CAGR of the
      sweep and near-best Sharpe — the author's pick is not
      cherry-picked upward.
      VERDICT: MIXED — the rule is real (PF 1.23, 55% win, Sharpe
      tied with B&H while cutting MaxDD from -72.68% to -53.25%)
      but it does not beat buy-and-hold, it spends 45% of days
      short (borrow costs unmodeled, D2), and its worst drawdown
      is a 2.4-year bleed through the 2005-2007 bull run.
  - DISTINCTION FROM sandbox_strategy_ibsmeanrev.py: that file is
    LONG QQQ (buy IBS < 0.25, sell when close above yesterday's
    high) — the opposite side, different asset, different exit.
    DISTINCTION FROM strategy_ibs.py / strategy_ibsmom.py (if any):
    no other library/sandbox file shorts an ETF on IBS > 0.9 with an
    IBS <= 0.25 cover (verified by grep 2026-10-27). This is the
    first SHORT-side IBS system in the library.

ALGORITHM INTUITION:
  A day that closes in the top 10% of its own range has been bought
  aggressively all day — the buyers who chased it are the marginal
  holders, and a little of the move tends to be given back over the
  next few sessions as the buying exhausts itself. Shorting that
  exhaustion and covering once the close sinks back into the bottom
  quartile of the range is a pure mean-reversion fade of intraday
  over-extension. The bet is that extreme closes mean-revert faster
  than the trend carries them — and that FXI, a volatile single-
  country ETF, over-extends often enough to make the fade pay.

WHEN IT WORKS:
  Choppy, range-bound FXI regimes where strong closes are followed
  by give-backs within days; sharp one-day spikes into resistance
  that fail. Any regime where the close-to-range signal is noise
  rather than the start of a new leg.

WHEN IT DOESN'T:
  Sustained uptrends where strong closes keep compounding — the
  short bleeds a little on every strong day and the cover trigger
  (IBS <= 0.25) may not fire for weeks while the trend runs. FXI's
  2007 bubble and 2020-21 rally are the archetypes: a short that
  "survives" them does so by sitting out in cash after covering,
  not by profiting. Borrow costs and short squeezes on single
  names are unmodeled headwinds on top.

PAPER-UNIQUE ITEMS:
  - FXI only, Oct 2004–Oct 2026.
  - IBS = (Close - Low) / (High - Low), daily adjusted OHLC.
  - Short at IBS > 0.9; cover at IBS <= 0.25.
  - Signal at close t, execution at next open (labeled, D1).
  - Costs 3bp/fill; borrow costs NOT modeled (labeled, D2).
  - Published anchors (qualitative only): lost to B&H, tied on
    Sharpe, survived a 54% drawdown.

DRAWDOWN ANATOMY (this build — observed on FXI 2004-10-08–2026-10-27;
see main() output for figures):
  - Worst -53.25%, peak 2005-05-25 -> trough 2007-10-17 -> recovered
    2008-10-02 (~3.4 years peak-to-recovery). The 2005-2007 FXI bull
    run: the short kept firing on strong closes into a multi-year
    uptrend, each trade bleeding until a weak close finally allowed
    a cover. This IS the article's "54% drawdown" — matched to
    within 0.75pp. OBSERVED.
  - Second (IBS>0.80 mode) -67.58%, peak 2004-10-28 -> trough
    2007-10-17, never recovered in-window. The looser threshold
    fires into ordinary strong days and stays short through the
    whole bubble — threshold choice is the difference between
    survival and ruin on this system. OBSERVED (sensitivity mode).
  - B&H FXI worst -72.68%, peak 2007-10-31 -> trough 2008-10-27 ->
    recovered 2021-02-11 (~13.3 years). The short system avoided
    the GFC leg entirely by construction (it is flat or short into
    falling closes), which is where its MaxDD advantage over B&H
    comes from. OBSERVED.
  Lesson: on a short-side fade the drawdown is not a crash — it is
  a slow bleed through a bull market, repaid only when the trend
  breaks. Judge it on per-trade expectancy (PF 1.23) and on the
  threshold: 0.90 survives, 0.80 does not.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (NO row added — sandbox
    only until promotion is approved).
  - Strategy-specific: run `python3 research/sandbox/
    sandbox_strategy_krypteraibsshort.py` (per-mode CAGR/Sharpe/
    MaxDD + trades / win / avg trade / PF / avg hold / invested +
    B&H FXI comparison).
  - Spec: docs/specs/krypteraibsshort.md.
  - Literature: docs/literature/web/kryptera-ibsshort-fxi/
    (source.md + retrieved lead text; NO full-page PDF — Medium
    blocked direct fetch, see SOURCE).
  - Data: data/scoutd_oct2026_daily.parquet via ensure_cache
    (FXI daily adjusted OHLC 2004-10-08–2026-10-27).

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

COST_PER_FILL = 0.0003  # 0.01% fees + 0.02% slippage per fill
COVER_IBS = 0.25  # cover when IBS <= 0.25 (article)

MODE_REGISTRY = {
    "kryptera_ibsshort_090": {
        "label": "Short FXI at IBS>0.90, cover at IBS<=0.25 (article rule)",
        "tickers": ["FXI"],
        "entry_ibs": 0.90,
    },
    "kryptera_ibsshort_080": {
        "label": "Short FXI at IBS>0.80, cover at IBS<=0.25 (sensitivity)",
        "tickers": ["FXI"],
        "entry_ibs": 0.80,
    },
    "kryptera_ibsshort_095": {
        "label": "Short FXI at IBS>0.95, cover at IBS<=0.25 (sensitivity)",
        "tickers": ["FXI"],
        "entry_ibs": 0.95,
    },
}

_CACHE = {}


def _load():
    if "ohlc" in _CACHE:
        return _CACHE["ohlc"]
    raw = pd.read_parquet(ensure_cache("scoutd_oct2026_daily.parquet"))
    df = pd.DataFrame(
        {
            "open": raw["Open_FXI"],
            "high": raw["High_FXI"],
            "low": raw["Low_FXI"],
            "close": raw["Close_FXI"],
        }
    ).dropna()
    _CACHE["ohlc"] = df
    return df


def _sleeve_returns(entry_ibs):
    """Daily strategy returns + trade stats for the FXI IBS short.

    DAILY cadence: signal at close t, execution at next open. Short
    position; signals ignored while short. Cover at the open after
    the first close with IBS <= 0.25. Costs 3bp per fill.
    """
    df = _load()
    op, hi, lo, close = df["open"], df["high"], df["low"], df["close"]
    n = len(close)
    rng = (hi - lo).replace(0.0, np.nan)
    ibs = (close - lo) / rng
    sig_entry = ibs > entry_ibs
    sig_cover = ibs <= COVER_IBS
    r = np.zeros(n)
    in_short = False
    entry_day = None
    trades = []
    for i in range(1, n):
        if not in_short:
            if bool(sig_entry.iloc[i - 1]):
                in_short, entry_day = True, i
                # shorted at open i: intraday leg (negative), less cost
                r[i] = -(close.iloc[i] / op.iloc[i] - 1) - COST_PER_FILL
        else:
            if bool(sig_cover.iloc[i - 1]):
                # covered at open i: overnight leg only, less cost
                r[i] = -(op.iloc[i] / close.iloc[i - 1] - 1) - COST_PER_FILL
                trades.append((entry_day, i))
                in_short = False
            else:
                r[i] = -(close.iloc[i] / close.iloc[i - 1] - 1)
    if in_short:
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
    rets, stats = _sleeve_returns(cfg["entry_ibs"])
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
    # worst drawdown episode dates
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


class KrypteraIbsShortAlgo(Algo):
    """Algo-subclass wrapper (sandbox-only; the runner never sees it)."""

    SELF_LOADING = True

    def __init__(self, mode="kryptera_ibsshort_090", **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown krypteraibsshort mode: {mode}")
        self.mode = mode

    @staticmethod
    def from_registry(mode, **kwargs):
        return KrypteraIbsShortAlgo(mode=mode, **kwargs)

    def run(self, S=None, n_jobs=1, log_progress=True):
        rets = compute_mode_returns(self.mode)
        out = type("KrypteraIbsShortResult", (), {})()
        out.mode = self.mode
        out.returns = rets
        out.equity = (1 + rets).cumprod()
        out.trade_stats = rets.attrs.get("trade_stats", {})
        return out


def run_mode(mode):
    return KrypteraIbsShortAlgo.from_registry(mode).run()


def main():
    print("=" * 76)
    print("KRYPTERA IBS SHORT FXI — 'The Short That Almost Broke Me'")
    print("(Medium, 2026-10-23). FXI, 2004-10-08–2026-10-27.")
    print("Published: lost to B&H, tied on Sharpe, survived a 54% drawdown.")
    print("=" * 76)
    bh = _buy_and_hold()
    print(
        f"\nB&H FXI same window: CAGR {bh['cagr'] * 100:6.2f}%  "
        f"Sharpe {bh['sharpe']:5.3f}  MaxDD {bh['maxdd'] * 100:6.2f}%  "
        f"final {bh['final_equity']:.2f}x  "
        f"(worst DD peak {bh['dd_peak'].date()} trough "
        f"{bh['dd_trough'].date()} recover {bh['dd_recover']})"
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
