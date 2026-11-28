#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
IBS MEAN-REVERSION ON QQQ (Quantitativo, May 2024) — "A Mean Reversion
Strategy with 2.11 Sharpe".

Daily mean-reversion system on the Nasdaq-100 ETF (QQQ): buy when QQQ
closes under a volatility-scaled lower band AND Internal Bar Strength
(IBS) is weak; sell when the close recovers above the previous day's
high. Four modes mirror the author's four experiments (original QQQ
rules, +300-day SMA regime filter, dynamic-stop variant, and the
author's preferred long/short QQQ-in-bull / PSQ-in-bear variant).

SOURCE:
  - Practitioner: Quantitativo (Substack), "A Mean Reversion Strategy
    with 2.11 Sharpe" (2024-05-20):
    https://www.quantitativo.com/p/a-mean-reversion-strategy-with-211
    NOT an academic paper; a practitioner verification post. The author
    replicates "a mean reversion strategy I read in a blog" (the
    original rules) on SPY, then ports and extends it to QQQ.
  - Replication status: LABELED RECONSTRUCTION from the published
    text rules. All four experiments' entry/exit rules are stated in
    prose; their headline statistics live in chart images
    (values transcribed in PAPER-UNIQUE ITEMS below).
  - Saved: docs/literature/web/quantitativo-ibs-meanrev/ (source.md +
    page-text extract, 2026-10-23; full-page PDF capture pending).
  - Validation (2026-10-23, author-window gross backtests, close signals
    -> next-day execution): ibs_original_qqq 14.25% CAGR / 2.02
    invested-day Sharpe / -24.56% MaxDD / 19.9% exposure vs author's
    14.6% / 1.83 / -24.7% / 20.0% — VERIFIED (all four match within
    noise). ibs_dynstop_qqq 10.60% / 2.14 / -21.13% vs 13.0% / 2.11 /
    -20.3% — VALIDATED-STRUCTURAL (Sharpe/MaxDD match; CAGR ~2.4pp
    softer). ibs_regime300_qqq 5.24% / 1.98 / -17.99% / 11.2% exposure
    vs 7.4% / 2.25 / -11.7% / 11.7% — VALIDATED-STRUCTURAL (Sharpe and
    exposure match; MaxDD deeper by ~6pp). ibs_longshort 6.38% / 1.74 /
    -21.67% vs 8.9% / 2.02 / -13.3% — MIXED (PSQ bear leg underperforms
    the author's; regime-flip handling is the labeled assumption A2).
    Overall verdict: VALIDATED-STRUCTURAL. The author's Sharpe is the
    Sharpe of the invested-day return stream (cash days excluded) —
    the library's all-days Sharpe reads ~sqrt(exposure) lower.

ALGORITHM INTUITION:
  The core idea is short-horizon mean reversion after a flush: when QQQ
  closes unusually far below its recent highs (scaled by its own recent
  daily range, so the trigger adapts to volatility) AND the close is in
  the bottom 30% of the day's range (sellers still in control at the
  bell, IBS < 0.3), the next day or two usually bounce. The exit is a
  classic Connors-style "sell the strength" rule: close the trade the
  day the close prints above the prior day's high, capturing the snap
  back and staying out of the choppy middle. The author's extensions
  all attack the same enemy — the occasional grinding bear-market leg
  where mean reversion keeps catching falling knives: (1) a 300-day
  SMA bull/bear filter that refuses entries in bear markets, (2) a
  dynamic stop that exits when price falls back under the 300-day SMA,
  and (3) flipping the bear-market book to long PSQ (the inverse QQQ
  ETF), so the same flush-and-bounce mechanics trade the downside.

WHEN IT WORKS / WHEN IT DOESN'T:
  Works in range-bound and pullback-heavy markets where sharp daily
  selloffs are followed by quick recoveries (the author notes mean
  reversion "tends to bounce back once it drops too low from its recent
  highs"); exposure time is only 12-20%, so it harvests fear episodes
  without living in the market. Does NOT work when a flush is the start
  of a sustained down-leg rather than a snap-back: the post's own
  drawdown anatomy is the 1.5-year, ~25% drawdown of the unfiltered
  rules, and the 300-SMA filter / dynamic stop exist precisely because
  "whenever I used [fixed] stop-losses, they would not only cut losers
  but also cut winners". In a strong steady uptrend the system rarely
  triggers (low exposure = low absolute return, by construction).

PAPER-UNIQUE ITEMS (text rules vs our spec):
  Text rules, verbatim from the post:
    1. Rolling mean of (High - Low) over the last 25 days.
    2. IBS = (Close - Low) / (High - Low).
    3. Lower band = rolling 10-day High - 2.5 x 25-day mean(High - Low).
    4. Go long whenever close < lower band AND IBS < 0.3.
    5. Close the trade whenever the close is higher than yesterday's
       high.
  Four experiments, author's headline stats (image tables, transcribed):
    * SPY original rules, 1993-2024: 1.39 Sharpe, 7.1% annual
      (vs 8.3% buy&hold), invested 18% of the time.
    * QQQ original rules ("much better"): 14.6% ann, 1.83 Sharpe,
      -24.7% MaxDD.
    * QQQ + market-regime filter (trade only when close > 300-SMA;
      100% cash otherwise): 7.4% ann, 2.25 Sharpe, -11.7% MaxDD,
      11.7% exposure.
    * QQQ + dynamic stop (exit also when close < 300-SMA):
      13.0% ann, 2.11 Sharpe, -20.3% MaxDD, drawdown duration 535 ->
      <365 days.
    * QQQ-in-bull / PSQ-in-bear ("Long&Short", author's pick):
      8.9% ann, 2.02 Sharpe, -13.3% MaxDD.
  Our spec choices (labeled): daily OHLC from the repo's
  substack_ohlc.parquet cache (auto_adjusted); signals computed at the
  close and applied from the NEXT trading day (library Convention A,
  post silent on execution timing); the author's "market regime" 300-SMA
  is evaluated on the same instrument's closes; PSQ leg uses PSQ's own
  OHLC (post: "simultaneously traded QQQ in bull markets and PSQ (the
  inverse ETF) in bear markets"); where the regime filter is active but
  PSQ data is unavailable (pre-2006-06-21, first PSQ close in the
  cache), bear markets = cash. Cash leg (labeled): the B frame's RF
  column carries no X return series in this implementation, so
  uninvested weight earns 0% in both standalone (AlgoResult) and
  runner accounting (RF is not in the runner's panel); the RF label
  is repo convention only, and the author's cash convention is
  unstated. Validated numbers use 0% cash.

DRAWDOWN ANATOMY (author's, from post text):
  1. The original QQQ rules' ~-25% drawdown, ~1.5 years long: a
     grinding bear leg where each new flush triggered a fresh long into
     lower prices — mean reversion catching falling knives. Mechanism:
     no trend filter; the lower band keeps re-triggering as the
     10-day high ratchets down. Lesson: regime awareness, not fixed
     stops, is what tames this system (the author reports stop-losses
     "cut winners too").
  2. The 2022-style bear market: implied, not named — the regime
     filter and dynamic stop are the post's answer; the filter cuts
     exposure to 11.7% and MaxDD to -11.7% at the cost of halving
     absolute return.
  3. Ours to verify: whether the PSQ bear-leg (real PSQ only exists
     from 2006) actually earned its keep in 2008/2020/2022 vs simply
     sitting in cash.

WHERE TO FIND RESULTS:
  - Source post: https://www.quantitativo.com/p/a-mean-reversion-strategy-with-211
  - This file's run_validation() prints per-mode CAGR/Sharpe/MaxDD and
    exposure vs the author's headline numbers.
  - Repo data: data/substack_ohlc.parquet (PSQ added 2026-10-23;
    builder data/pull_substack_ohlc.py).

MAINTENANCE NOTE FOR AI AGENTS:
  Modifying logic/thresholds/universe/rebalance/data MUST update the
  matching docstring sections above (SOURCE, ALGORITHM INTUITION,
  WHEN IT WORKS / WHEN IT DOESN'T, PAPER-UNIQUE ITEMS, DRAWDOWN
  ANATOMY, WHERE TO FIND RESULTS); stale docs are worse than no docs.
  Mark "needs review" over wrong. The 7-section standard is
  non-negotiable (AGENTS.md). If the author's backtest window or
  headline stats are ever re-transcribed, re-run run_validation() and
  update the verdict here.
"""

import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from algo import Algo, AlgoResult  # noqa: E402
from data.ensure_cache import ensure_cache  # noqa: E402
from utils_plotting import compute_stats  # noqa: E402

CASH_ANN = "RF"  # French daily risk-free, repo convention (cf. turntuesday)

# Explicit data sources (declare-then-use): the strategy self-loads the
# repo's Substack OHLC parquet (data/substack_ohlc.parquet, builder
# data/pull_substack_ohlc.py, registered in data/ensure_cache.py).
# SELF_LOADING (declare-then-use exempt); the runner's panel is ignored.
DATA_SOURCES = {
    "yahoo": [],
    "fmp": [],
    "fred": [],
    "parquet": ["substack_ohlc.parquet"],
    "csv": [],
}

IBS_MODE_REGISTRY = {
    "ibs_original_qqq": {
        "label": "Quantitativo IBS mean-reversion, original rules on QQQ: "
        "long QQQ when close < (10d high - 2.5 x 25d mean range) "
        "AND IBS < 0.3; exit when close > yesterday's high. Cash "
        "otherwise. Author: 14.6% ann / 1.83 Sharpe / -24.7% "
        "MaxDD (QQQ, ~1999-2024).",
        "tickers": {"qqq": "QQQ", "cash": CASH_ANN},
        "etf": "QQQ",
        "start": "1999-01-01",
        "variant": "original",
        "citation": ("Quantitativo, 'A Mean Reversion Strategy with 2.11 Sharpe' (2024-05-20), experiments 1-2."),
    },
    "ibs_original_spy": {
        "label": "Quantitativo IBS mean-reversion, original rules on SPY: "
        "long SPY when close < (10d high - 2.5 x 25d mean range) "
        "AND IBS < 0.3; exit when close > yesterday's high. Cash "
        "otherwise. Author: 7.1% ann / 1.39 Sharpe / 18% invested "
        "(SPY, 1993-2024).",
        "tickers": {"spy": "SPY", "cash": CASH_ANN},
        "etf": "SPY",
        "start": "1993-01-01",
        "variant": "original",
        "citation": ("Quantitativo, 'A Mean Reversion Strategy with 2.11 Sharpe' (2024-05-20), experiment 1."),
    },
    "ibs_regime300_qqq": {
        "label": "Quantitativo + 300-day SMA market-regime filter: original "
        "QQQ rules, but entries allowed only when close > 300-SMA; "
        "100% cash in bear markets. Author: 7.4% ann / 2.25 Sharpe "
        "/ -11.7% MaxDD, 11.7% exposure.",
        "tickers": {"qqq": "QQQ", "cash": CASH_ANN},
        "etf": "QQQ",
        "start": "1999-01-01",
        "variant": "regime",
        "citation": ("Quantitativo, 'A Mean Reversion Strategy with 2.11 Sharpe' (2024-05-20), experiment 3."),
    },
    "ibs_dynstop_qqq": {
        "label": "Quantitativo + dynamic stop: original QQQ rules; exit "
        "when close > yesterday's high OR close < 300-SMA. "
        "Author: 13.0% ann / 2.11 Sharpe / -20.3% MaxDD.",
        "tickers": {"qqq": "QQQ", "cash": CASH_ANN},
        "etf": "QQQ",
        "start": "1999-01-01",
        "variant": "dynstop",
        "citation": ("Quantitativo, 'A Mean Reversion Strategy with 2.11 Sharpe' (2024-05-20), experiment 4."),
    },
    "ibs_longshort": {
        "label": "Quantitativo Long&Short (author's pick): run the IBS "
        "system on QQQ in bull markets (close > 300-SMA) and on "
        "PSQ in bear markets. Author: 8.9% ann / 2.02 Sharpe / "
        "-13.3% MaxDD.",
        "tickers": {"qqq": "QQQ", "psq": "PSQ", "cash": CASH_ANN},
        "etf": "QQQ",
        "start": "1999-01-01",
        "variant": "longshort",
        "citation": ("Quantitativo, 'A Mean Reversion Strategy with 2.11 Sharpe' (2024-05-20), experiment 5."),
    },
}
MODE_REGISTRY = IBS_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {
    "IbsMeanRev": ["ibs_original_qqq", "ibs_original_spy", "ibs_regime300_qqq", "ibs_dynstop_qqq", "ibs_longshort"],
}


def _load_ohlc():
    # Promotion fix (2026-10-24): at root, the repo root IS this file's
    # directory. The sandbox version went up two levels (research/
    # sandbox/) and would have pointed outside the repo after promotion.
    ensure_cache("substack_ohlc.parquet")
    here = os.path.dirname(os.path.abspath(__file__))
    path = os.path.join(here, "data", "substack_ohlc.parquet")
    df = pd.read_parquet(path)
    df.index = pd.to_datetime(df.index)
    return df


def _signals(hi, lo, cl):
    """Entry/exit signals per the author's rules (computed at close).

    Returns (entry, exit) boolean Series on the trading-day index:
      entry: close < (10d rolling high - 2.5 * 25d rolling mean(hi-lo))
             AND ibs < 0.3, where ibs = (close-low)/(high-low).
      exit:  close > yesterday's high.
    Indicators need 25 trading days of history; signals are False
    before that (no zero-filling through warmup).
    """
    rng = (hi - lo).astype(float)
    mean_range = rng.rolling(25, min_periods=25).mean()
    band = hi.rolling(10, min_periods=10).max() - 2.5 * mean_range
    span = (hi - lo).replace(0.0, np.nan)
    ibs = (cl - lo) / span
    entry = (cl < band) & (ibs < 0.3)
    exit_ = cl > hi.shift(1)
    return entry.fillna(False), exit_.fillna(False)


class IbsMeanRev(Algo):
    """Quantitativo IBS mean-reversion on QQQ (daily signals)."""

    PRICE_TYPE = "absolute"

    # Self-loading: run_daily_direct() ignores the runner's panel and
    # loads its own OHLC parquet via ensure_cache (see DATA_SOURCES).
    SELF_LOADING = True

    def __init__(self, mode="ibs_original_qqq", **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        self.config = IBS_MODE_REGISTRY[mode].copy()
        self.config["tickers"] = dict(self.config["tickers"])
        self.tickers = dict(self.config["tickers"])

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "IbsMeanRev":
        key = mode.lower()
        if key not in IBS_MODE_REGISTRY:
            raise ValueError(f"Unknown ibsmeanrev mode: {mode}")
        cfg = IBS_MODE_REGISTRY[key].copy()
        cfg["tickers"] = dict(cfg["tickers"])  # copy nested dicts too
        kwargs.pop("mode", None)
        return IbsMeanRev(mode=key, **kwargs)

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0) -> AlgoResult:
        cfg = IBS_MODE_REGISTRY[self.mode]
        variant = cfg["variant"]
        etf = cfg.get("etf", "QQQ")
        # Signals need high, low, and close. A close-only runner panel cannot
        # build IBS, so the OHLC cache is the fallback.
        need = [
            f"{leg}_{tk}"
            for tk in ([etf, "PSQ"] if variant == "longshort" else [etf])
            for leg in ("High", "Low", "Close")
        ]
        if prices_daily is not None and all(c in prices_daily.columns for c in need):
            ohlc = prices_daily
        else:
            ohlc = _load_ohlc()
        dates = ohlc.index
        dates = dates[dates >= pd.Timestamp(cfg.get("start", "1999-01-01"))]

        def leg(tk):
            return (ohlc[f"High_{tk}"], ohlc[f"Low_{tk}"], ohlc[f"Close_{tk}"])

        hi_e, lo_e, cl_e = leg(etf)
        px = {"hi": hi_e.loc[dates], "lo": lo_e.loc[dates], "cl": cl_e.loc[dates]}
        td = px["cl"].dropna().index
        for k in px:
            px[k] = px[k].reindex(td)
        entry_e, exit_e = _signals(px["hi"], px["lo"], px["cl"])
        sma300 = px["cl"].rolling(300, min_periods=300).mean()
        bull = (px["cl"] > sma300).fillna(False)

        # X: price relatives on the ETF trading-day calendar.
        X = pd.DataFrame(index=td)
        X[etf] = 1.0 + px["cl"].pct_change(fill_method=None)
        if variant == "longshort":
            hi_p, lo_p, cl_p = leg("PSQ")
            psq = {"hi": hi_p.loc[dates], "lo": lo_p.loc[dates], "cl": cl_p.loc[dates]}
            X["PSQ"] = 1.0 + psq["cl"].pct_change(fill_method=None)
            entry_p, exit_p = _signals(psq["hi"], psq["lo"], psq["cl"])
        else:
            psq = entry_p = exit_p = None

        # B: state machine. Signals evaluated at close of day t set the
        # target weight for day t+1 (library Convention A; the runner
        # shifts B by one trading day).
        risky = [etf] + (["PSQ"] if variant == "longshort" else [])
        B = pd.DataFrame(0.0, index=td, columns=risky + [CASH_ANN])
        B[CASH_ANN] = 1.0

        n = len(td)
        pos_e = np.zeros(n, dtype=bool)  # ETF machine position for t+1
        pos_p = np.zeros(n, dtype=bool)  # PSQ machine position for t+1
        in_e = in_p = False
        e_e = entry_e.values
        x_e = exit_e.values
        bll = bull.values
        clv = px["cl"].values
        smv = sma300.values
        if variant == "longshort":
            e_p = entry_p.reindex(td).fillna(False).values
            x_p = exit_p.reindex(td).fillna(False).values
            psq_ok = psq["cl"].reindex(td).notna().values
        for i in range(n):
            if variant == "regime" and not bll[i]:
                # Bear market: flat, machine stays out (A3).
                in_e = False
            else:
                if in_e and (x_e[i] or (variant == "dynstop" and clv[i] < smv[i])):
                    in_e = False
                elif not in_e and e_e[i] and (variant != "regime" or bll[i]):
                    in_e = True
            pos_e[i] = in_e
            if variant == "longshort":
                # PSQ machine runs the same rules on PSQ OHLC; it is only
                # allowed to be long while the main ETF is in a bear
                # regime (A2).
                if not bll[i] and psq_ok[i]:
                    if in_p and x_p[i]:
                        in_p = False
                    elif not in_p and e_p[i]:
                        in_p = True
                else:
                    in_p = False
                pos_p[i] = in_p

        if variant == "longshort":
            w_e = np.where(bll & pos_e, 1.0, 0.0)
            w_p = np.where((~bll) & pos_p, 1.0, 0.0)
            B[etf] = w_e
            B["PSQ"] = w_p
            B[CASH_ANN] = 1.0 - w_e - w_p
        else:
            w = pos_e.astype(float)
            B[etf] = w
            B[CASH_ANN] = 1.0 - w

        res = AlgoResult(X[[c for c in B.columns if c in X.columns]].copy(), B, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res


__all__ = ["IbsMeanRev", "IBS_MODE_REGISTRY", "MODE_REGISTRY", "run_validation"]


def run_validation():
    print("IbsMeanRev validation vs Quantitativo (2024-05-20) headlines")
    print(
        "author windows: SPY 1993-2024, QQQ ~1999-2024 (gross, close "
        "signals); ours same starts -> 2024-05-31 below, gross, close "
        "signals -> next-day execution (Convention A)"
    )
    print(
        "NOTE: the author's Sharpe is the Sharpe of the INVESTED-day "
        "return stream (cash days excluded); the library's all-days "
        "Sharpe is lower by construction (~sqrt(exposure))."
    )
    targets = {
        "ibs_original_spy": (7.1, 1.39, None, 18.0),
        "ibs_original_qqq": (14.6, 1.83, -24.7, 20.0),
        "ibs_regime300_qqq": (7.4, 2.25, -11.7, 11.7),
        "ibs_dynstop_qqq": (13.0, 2.11, -20.3, None),
        "ibs_longshort": (8.9, 2.02, -13.3, None),
    }
    for mode, (tc, ts, tm, te) in targets.items():
        algo = IbsMeanRev.from_registry(mode)
        res = algo.run_daily_direct()
        eq = res.equity if isinstance(res.equity, pd.Series) else res.equity.iloc[:, 0]
        eqa = eq[eq.index <= "2024-05-31"]
        s = compute_stats(eqa)
        rets = eqa.pct_change().dropna()
        risky = [c for c in res.B.columns if c != CASH_ANN]
        # runner convention: weight applied on day t is B[t-1]
        w = res.B[risky].sum(axis=1).shift(1).fillna(0)
        inpos = w.reindex(rets.index).fillna(0) > 0.5
        r_inv = rets[inpos]
        sh_inv = r_inv.mean() / r_inv.std() * np.sqrt(252) if r_inv.std() > 0 else float("nan")
        expo = inpos.mean()
        tm_s = f"{tm:.1f}%" if tm is not None else "n/a"
        te_s = f"{te:.1f}%" if te is not None else "n/a"
        print(
            f"\n{mode}: ours {s['CAGR']:.2%}/inv-Sharpe {sh_inv:.2f}/"
            f"{s['MaxDD']:.2%} expo {expo:.1%}  |  author "
            f"{tc:.1f}%/{ts:.2f}/{tm_s} expo {te_s}"
        )
    print("\nDone.")


if __name__ == "__main__":
    run_validation()
