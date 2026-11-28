#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper: Haim Mozes (2026), "Volatility Spikes and Momentum", *The
    Journal of Beta Investment Strategies*, Spring 2026. (Sourced via
    the Academic-A lane dossier; journal summaries.)
  - Status: LABELED RECONSTRUCTION. The paper's finding: months in which
    the price moves driving momentum signals coincide with VIX spikes
    drive momentum underperformance; the recommendation is a
    signal-discounting overlay, not abandoning momentum. Exact damping
    rule needs the full paper — our overlay parameters are labeled.
  - What we implemented:
    * Base: standard cross-sectional momentum on the 786-ticker panel —
      12-1 total return, long top decile / short bottom decile,
      dollar-neutral (50/50), monthly rebalance.
    * VIX spike = VIX close > 1.5 x its 63-day moving average (paper's
      range is 1.25x-2x; labeled 1.5x/63d). A rebalance month counts as
      a spike month if >= 5 of the trailing 63 trading days were spike
      days (labeled; month-end sampling alone misses intra-month spikes
      — only 2/130 months trigger on the point definition).
    * Discount mode: on spike months, scale the momentum book to 50%
      (50% cash at 0%). Flat mode: 100% cash on spike months.
  - Our deviations / labeled choices:
    (a) Spike definition 1.5x/63d MA (labeled; paper's range 1.25-2x).
    (b) Discount factor 0.5x (labeled "dampen").
    (c) Long-short dollar-neutral deciles; a long-only top-decile
        variant is included as a mode (paper discusses standard CS
        momentum; LS is the canonical test).
    (d) Execution at month-end close (B.shift(1)); 0 bps.
    (e) PIT bad-print filter (labeled data cleaning): stocks with any
        |daily return| > 50% in the trailing 252d are excluded from the
        momentum sort (the panel contains unadjusted-split/bad prints,
        e.g. MCIC +299900% — without the filter the top decile is
        dominated by bad prints).
  - Data: 786-ticker panel (data/sp500_ohlcv.parquet); VIX daily
    (research/sandbox/data/ve_VIX_daily.csv, 1990+).
  - Validation: the paper gives no headline numbers — structural:
    (1) spike months must show worse base-momentum returns than
    non-spike months (the paper's core finding); (2) the filtered
    variants must improve risk-adjusted terms, concentrated in fewer/
    shallower spike-month losses.
  - Measured (786-ticker panel, 2016-01 -> 2026-10-09, 0 bps):
      ls (control)          3.39% / 0.31 / -24.47%
      ls_discount (0.5x)    3.54% / 0.34 / -21.59%
      ls_flat (cash)        3.61% / 0.35 / -21.59%
      longonly_discount    24.58% / 1.09 / -28.81%
    Check (1) MIXED: contemporaneous spike months average +0.83%/mo vs
    +0.32% calm for the control — the paper's "spike months drive
    underperformance" does NOT replicate on contemporaneous months in
    this sample/definition; the paper's precise claim is about
    FORMATION-coincidence (spike during the 12m run-up), which needs
    the full text to test exactly. Check (2) PASSES modestly: both
    filtered variants improve Sharpe (0.31->0.35) and MaxDD
    (-24.47%->-21.59%) — cutting exposure in spike months trims the
    left tail even without the return-predictability leg.
  - Verdict: PARTIAL — the overlay is a mild risk improvement, not the
    return enhancement the paper implies. Held in sandbox; needs the
    full paper for the formation-coincidence test.

ALGORITHM INTUITION:
  Momentum's worst episodes (2009, 2020) share a signature: the
  formation-period winners were bid up in panics, and when the panic
  breaks, those "winners" violently reverse — the momentum crash is
  really a reversal of panic-driven leadership. A VIX spike marks the
  panic contemporaneously: if the 12-1 run-up happened while VIX was
  spiking, the signal is measuring fear-rotation, not fundamental
  leadership, and it deserves a discount. The bet: VIX spikes identify
  the formation windows most likely to reverse, so cutting exposure
  exactly then removes momentum's left tail without giving up the
  premium in calm markets.

WHEN IT WORKS:
  Panic-then-reversal episodes: Mar-2009 (momentum crash), Mar-Apr 2020
  (COVID reversal). The filter cuts or halves exposure right when the
  classic book would be maximally wrong-footed.

WHEN IT DOESN'T:
  Spikes that resolve into continued trends (e.g., VIX spikes early in
  2008 while momentum kept working into the fall): the filter sits in
  cash/discounted while the base book profits — the overlay's
  opportunity cost. Frequent small spikes in choppy regimes cause
  under-exposure drag.

PAPER-UNIQUE ITEMS:
  - VIX-spike-conditioned signal DISCOUNTING (not a binary on/off
    regime filter on the portfolio — the discount applies to the
    momentum signal itself).
  - The 1.25x-2x spike band as the operative threshold (vs absolute
    VIX levels).
  - Post-2014 finding: spikes more frequent and faster-reversing —
    the overlay matters more in recent data.

DRAWDOWN ANATOMY:
  - Episode: Mar-Jun 2009 momentum crash. Classic 12-1 LS lost ~-40%
    in months; the spike filter should have cut exposure through the
    spike window — expect the filtered variants' MaxDD to concentrate
    elsewhere. [to verify]
  - Episode: Mar-2020. VIX spiked to 80+; momentum reversed violently
    into the rebound — the filter's designed moment. [to verify]
  - Lesson: the overlay converts crash risk into whipsaw risk — it
    will sometimes discount a signal that would have paid.

WHERE TO FIND RESULTS:
  - Sandbox file: research/sandbox/sandbox_strategy_vixspikemom.py
    (this file; NOT in the paper map — sandbox builds are logged on
    promotion, not before).
  - Source: Mozes (2026), J. Beta Investment Strategies, Spring 2026.
  - Paper map row: added only if/when promoted to
    strategy_vixspikemom.py.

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
from dataclasses import dataclass

import numpy as np
import pandas as pd

from algo import Algo  # noqa: F401  (imported for style parity)
from result import AlgoResult  # noqa: F401

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
DATA_DIR = os.path.join(HERE, "data")

SPIKE_MULT = 1.5  # VIX > 1.5x its MA = spike (labeled; paper: 1.25-2x)
SPIKE_MA = 63  # MA window for the spike threshold (labeled)
MOM_SKIP = 21
MOM_WIN = 252


def _load_panel():
    px = pd.read_parquet(os.path.join(REPO, "data", "sp500_ohlcv.parquet"))
    closes = px["Close"].astype(float).sort_index()
    return closes


def _load_vix():
    df = pd.read_csv(os.path.join(DATA_DIR, "ve_VIX_daily.csv"), index_col=0, parse_dates=True)
    s = df.iloc[:, 0].astype(float)
    s = s[~s.index.duplicated(keep="first")].sort_index()
    return s


# ============================================================
# VIX-SPIKE MOMENTUM MODE REGISTRY (4 modes)
# ============================================================
VIXSPIKE_MODE_REGISTRY = {
    "vixspikemom_ls": {
        "label": "12-1 momentum LS deciles, no VIX filter (control)",
        "style": "ls",
        "filter": "none",
        "citation": ("Mozes (2026) 'Volatility Spikes and Momentum', unfiltered control."),
    },
    "vixspikemom_ls_discount": {
        "label": "12-1 momentum LS, 50% discount on VIX-spike months",
        "style": "ls",
        "filter": "discount",
        "citation": ("Mozes (2026), signal-discounting overlay, labeled 0.5x."),
    },
    "vixspikemom_ls_flat": {
        "label": "12-1 momentum LS, flat on VIX-spike months",
        "style": "ls",
        "filter": "flat",
        "citation": ("Mozes (2026), binary spike filter ablation."),
    },
    "vixspikemom_longonly_discount": {
        "label": "12-1 momentum long-only top decile, 50% VIX-spike discount",
        "style": "longonly",
        "filter": "discount",
        "citation": ("Mozes (2026), long-only variant with discount overlay."),
    },
}

MODE_REGISTRY = VIXSPIKE_MODE_REGISTRY


@dataclass
class VixSpikeMomResults:
    B: pd.DataFrame
    X: pd.DataFrame
    equity: pd.Series


class VixSpikeMom(Algo):
    """Mozes (2026) VIX-spike momentum filter: discount 12-1 momentum
    signals when VIX spikes. Monthly rebalance."""

    def __init__(self, style="ls", filter="discount", mode="vixspikemom_ls_discount", **kwargs):
        super().__init__(min_history_days=MOM_WIN + SPIKE_MA + 5, **kwargs)
        self.style = style
        self.filter = filter
        self.mode = mode

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "VixSpikeMom":
        key = mode.lower()
        if key not in VIXSPIKE_MODE_REGISTRY:
            raise ValueError(f"Unknown VIX-spike mode: {mode}")
        cfg = VIXSPIKE_MODE_REGISTRY[key]
        kwargs.pop("mode", None)
        return VixSpikeMom(style=cfg["style"], filter=cfg["filter"], mode=key, **kwargs)

    def run(self, price_df: pd.DataFrame = None) -> VixSpikeMomResults:
        closes = _load_panel()
        vix = _load_vix()
        idx = closes.index.intersection(vix.index)
        closes, vix = closes.loc[idx], vix.loc[idx]

        me = closes.resample("ME").last()
        mom = me.shift(1) / me.shift(12) - 1.0  # 12-1 on month-ends
        # PIT bad-print filter: drop stocks with any |daily return| > 50%
        # in the trailing 252d (unadjusted splits/bad prints, e.g. MCIC
        # +299900% in the panel). Labeled data-cleaning choice.
        rets = closes.pct_change()
        bad = (rets.abs() > 0.50).rolling(252, min_periods=252).max()
        bad_m = bad.resample("ME").last().reindex(me.index)
        # VIX spike month: >=5 spike-days (VIX > 1.5x 63d MA) in trailing 63d.
        spike_day = vix > SPIKE_MULT * vix.rolling(SPIKE_MA, min_periods=SPIKE_MA).mean()
        spike_m = spike_day.astype(int).rolling(63, min_periods=63).sum().resample("ME").last().reindex(me.index) >= 5

        rdates = me.index[me.index >= "2016-01-31"]
        tickers = list(closes.columns)
        monthly_w = pd.DataFrame(0.0, index=rdates, columns=tickers)

        for T in rdates:
            m = mom.loc[T].dropna()
            ok = bad_m.loc[T].fillna(0) < 0.5
            m = m[ok.reindex(m.index).fillna(True)]
            if len(m) < 50:
                continue
            lo, hi = m.quantile(0.1), m.quantile(0.9)
            longs = m[m >= hi].index.tolist()
            shorts = m[m <= lo].index.tolist()
            if self.style == "ls":
                if longs:
                    monthly_w.loc[T, longs] = 0.5 / len(longs)
                if shorts:
                    monthly_w.loc[T, shorts] = -0.5 / len(shorts)
            else:
                if longs:
                    monthly_w.loc[T, longs] = 1.0 / len(longs)
            # VIX-spike overlay
            if self.filter != "none" and bool(spike_m.loc[T]):
                if self.filter == "discount":
                    monthly_w.loc[T] *= 0.5
                else:  # flat
                    monthly_w.loc[T] = 0.0

        B = monthly_w.reindex(idx, method="ffill").fillna(0.0)
        first = rdates[0]
        B = B.loc[first:]
        Xg = closes.pct_change().add(1.0).fillna(1.0).loc[B.index]
        port = (B.shift(1) * (Xg - 1.0)).sum(axis=1)
        equity = (1.0 + port.fillna(0.0)).cumprod()
        return VixSpikeMomResults(B=B, X=Xg, equity=equity)


__all__ = ["VixSpikeMom", "VIXSPIKE_MODE_REGISTRY", "VixSpikeMomResults", "MODE_REGISTRY"]


# ============================================================
if __name__ == "__main__":

    def _stats(eq: pd.Series):
        n = len(eq)
        cagr = float(eq.iloc[-1] ** (252.0 / n) - 1.0)
        r = eq.pct_change().dropna()
        sharpe = float(r.mean() / r.std() * np.sqrt(252.0)) if r.std() > 0 else 0.0
        maxdd = float((eq / eq.cummax() - 1.0).min())
        return cagr, sharpe, maxdd

    for _smoke_mode in VIXSPIKE_MODE_REGISTRY:
        _smoke_algo = VixSpikeMom.from_registry(_smoke_mode)
        _res = _smoke_algo.run()
        _c, _s, _d = _stats(_res.equity)
        print(f"{_smoke_mode}: CAGR={_c:.2%} Sharpe={_s:.2f} MaxDD={_d:.2%} (n={len(_res.equity)})", flush=True)
    print("paper: spike months should drive the base book's underperformance.")
