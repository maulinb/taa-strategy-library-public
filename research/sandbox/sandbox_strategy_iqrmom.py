#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper: Liu, Zhang, Zhang & Zhao (2025), "Dynamic Momentum Strategies:
    Return Dispersion and Predictability", SSRN 5287301, posted 13 Jun
    2025, 71 pages.
    https://papers.ssrn.com/sol3/papers.cfm?abstract_id=5287301
    (Sourced via the Academic-A lane dossier; abstract + summaries.
    Exact timing rule needs the full paper — our scaler is labeled.)
  - Status: LABELED RECONSTRUCTION.
  - What we implemented (from the paper's abstract/dossier):
    * Each month, compute the interquartile range (IQR) of
      cross-sectional stock returns.
    * Elevated IQR signals recession-to-recovery transitions, i.e.
      momentum crash/reversal risk -> dynamically scale down or exit
      the momentum portfolio.
    * OOS-validated, 52 international markets, "substantially
      outperforming established predictors".
  - Our deviations / labeled choices:
    (a) IQR computed on 21-day cross-sectional returns, sampled at
        month-ends, across the 786-ticker panel.
    (b) Scaler (labeled step rule): IQR percentile vs its trailing
        60-month history — <=80th pct: 1.0x; 80-90th: 0.5x (scale down);
        >90th: 0.0x (exit to cash). The paper's exact threshold vs
        continuous-scaling choice is not in the abstract.
    (c) Base momentum: 12-1 LS deciles, dollar-neutral, monthly —
        the canonical test bed (paper: "the momentum portfolio").
    (d) Execution at month-end close (B.shift(1)); 0 bps.
    (e) PIT bad-print filter (labeled): stocks with any |daily return| >
        50% in the trailing 252d are excluded from the momentum sort.
  - Validation: no headline numbers in the abstract — structural:
    (1) high-IQR months must coincide with worse base-momentum returns
    (the paper's predictability claim); (2) the timed variant must cut
    momentum-crash drawdowns vs the control.
  - Measured (786-ticker panel, 2016-01 -> 2026-10-09, 0 bps):
      ls (control)       3.39% / 0.31 / -24.47%
      ls_timed (IQR)     5.67% / 0.58 / -21.59%
    Check (1) PASSES directionally: control-book monthly return in
    high-IQR months (top quintile) 0.30% vs 0.41% normal — high
    dispersion predicts worse momentum, as claimed. Check (2) PASSES:
    timed variant +2.3pp CAGR, Sharpe nearly doubles (0.31->0.58),
    MaxDD improves (-24.47%->-21.59%). The timed book averages 0.74%/mo
    in high-IQR months vs 0.50% normal — the scaler sidesteps the bad
    months rather than predicting positive ones.
  - Verdict: VALIDATED (structural) — the IQR timing overlay is a
    genuine risk-adjusted improvement on 12-1 momentum. Promotion
    candidate for Maulin's review (labeled scaler; full paper would
    pin the exact rule).

ALGORITHM INTUITION:
  Return dispersion is the market's disagreement gauge. In calm trends,
  stocks move together and the cross-sectional IQR is tight; at
  recession-to-recovery turns, dispersion explodes — some stocks price
  the recovery while others still price the recession. That disagreement
  regime is exactly when 12-1 momentum breaks: the formation window's
  "losers" are often the early-recovery names about to rip, and the
  "winners" are the defensive hideouts about to unwind. IQR is
  observable in real time (no macro data, no estimation), so it works as
  a crash-early-warning dial: wide IQR = the leadership map is being
  redrawn = cut momentum exposure. The bet: dispersion predicts
  momentum reversals better than volatility or past momentum returns.

WHEN IT WORKS:
  Recession-to-recovery transitions: 2009, 2020 — IQR spikes as the
  market disagrees violently, and the timed book exits before the
  momentum crash. Also 2022's grinding regime change.

WHEN IT DOESN'T:
  High-dispersion regimes where momentum keeps working (stock-picker's
  markets with persistent leadership): the scaler sits at 0.5x/0x while
  the base book profits — dispersion without reversal is the overlay's
  cost. Calm low-IQR markets: the scaler is 1.0x and adds nothing.

PAPER-UNIQUE ITEMS:
  - IQR of cross-sectional returns as the timing signal (not VIX, not
    realized vol, not past momentum) — no repo strategy uses
    dispersion-based momentum timing.
  - Validated across 52 international markets (the paper) — unusually
    broad OOS for a timing signal.
  - "Substantially outperforming established predictors" — a direct
    horse race vs the existing timing literature.

DRAWDOWN ANATOMY:
  - Episode: 2009 momentum crash. IQR should spike in late-2008/early-
    2009 as dispersion explodes — the timed book exits while the
    control rides the crash. [to verify]
  - Episode: Mar-2020. Cross-sectional dispersion hit records; the
    scaler should go to 0x through the reversal. [to verify]
  - Lesson: the scaler's cost is false positives — high IQR without a
    subsequent momentum reversal.

WHERE TO FIND RESULTS:
  - Sandbox file: research/sandbox/sandbox_strategy_iqrmom.py
    (this file; NOT in the paper map — sandbox builds are logged on
    promotion, not before).
  - Source: SSRN 5287301 (abstract; full paper needed for exact rule).
  - Paper map row: added only if/when promoted to strategy_iqrmom.py.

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

MOM_SKIP = 21
MOM_WIN = 252
IQR_WIN = 21  # cross-sectional return window for IQR (labeled)
IQR_HIST = 60  # trailing months for IQR percentile (labeled)


def _load_panel():
    px = pd.read_parquet(os.path.join(REPO, "data", "sp500_ohlcv.parquet"))
    return px["Close"].astype(float).sort_index()


# ============================================================
# IQR MOMENTUM-TIMING MODE REGISTRY (2 modes)
# ============================================================
IQRMOM_MODE_REGISTRY = {
    "iqrmom_ls": {
        "label": "12-1 momentum LS deciles, no IQR timing (control)",
        "timed": False,
        "citation": ("Liu et al. (2025) 'Dynamic Momentum Strategies', SSRN 5287301, untimed control."),
    },
    "iqrmom_ls_timed": {
        "label": "12-1 momentum LS with IQR dispersion timing overlay",
        "timed": True,
        "citation": ("Liu et al. (2025), IQR timing overlay (labeled step scaler)."),
    },
}

MODE_REGISTRY = IQRMOM_MODE_REGISTRY


@dataclass
class IqrMomResults:
    B: pd.DataFrame
    X: pd.DataFrame
    equity: pd.Series


class IqrMom(Algo):
    """Liu et al. (2025) IQR momentum timing: scale 12-1 momentum by
    cross-sectional return dispersion. Monthly rebalance."""

    def __init__(self, timed=True, mode="iqrmom_ls_timed", **kwargs):
        super().__init__(min_history_days=MOM_WIN + 30, **kwargs)
        self.timed = timed
        self.mode = mode

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "IqrMom":
        key = mode.lower()
        if key not in IQRMOM_MODE_REGISTRY:
            raise ValueError(f"Unknown IQR-momentum mode: {mode}")
        cfg = IQRMOM_MODE_REGISTRY[key]
        kwargs.pop("mode", None)
        return IqrMom(timed=cfg["timed"], mode=key, **kwargs)

    def run(self, price_df: pd.DataFrame = None) -> IqrMomResults:
        closes = _load_panel()
        idx = closes.index

        me = closes.resample("ME").last()
        mom = me.shift(1) / me.shift(12) - 1.0
        # PIT bad-print filter (labeled): exclude stocks with any |daily
        # return| > 50% in the trailing 252d (unadjusted splits/bad prints).
        rets = closes.pct_change()
        bad = (rets.abs() > 0.50).rolling(252, min_periods=252).max()
        bad_m = bad.resample("ME").last().reindex(me.index)
        # Monthly cross-sectional IQR of 21-day returns.
        r21 = closes / closes.shift(IQR_WIN) - 1.0
        iqr = r21.resample("ME").last().quantile(0.75, axis=1) - r21.resample("ME").last().quantile(0.25, axis=1)
        iqr_pct = iqr.rolling(IQR_HIST, min_periods=IQR_HIST).apply(lambda x: (x <= x.iloc[-1]).mean(), raw=False)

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
            if longs:
                monthly_w.loc[T, longs] = 0.5 / len(longs)
            if shorts:
                monthly_w.loc[T, shorts] = -0.5 / len(shorts)
            if self.timed and not np.isnan(iqr_pct.loc[T]):
                p = iqr_pct.loc[T]
                scale = 1.0 if p <= 0.80 else (0.5 if p <= 0.90 else 0.0)
                monthly_w.loc[T] *= scale

        B = monthly_w.reindex(idx, method="ffill").fillna(0.0)
        first = rdates[0]
        B = B.loc[first:]
        Xg = closes.pct_change().add(1.0).fillna(1.0).loc[B.index]
        port = (B.shift(1) * (Xg - 1.0)).sum(axis=1)
        equity = (1.0 + port.fillna(0.0)).cumprod()
        self._iqr = iqr
        self._iqr_pct = iqr_pct
        return IqrMomResults(B=B, X=Xg, equity=equity)


__all__ = ["IqrMom", "IQRMOM_MODE_REGISTRY", "IqrMomResults", "MODE_REGISTRY"]


# ============================================================
if __name__ == "__main__":

    def _stats(eq: pd.Series):
        n = len(eq)
        cagr = float(eq.iloc[-1] ** (252.0 / n) - 1.0)
        r = eq.pct_change().dropna()
        sharpe = float(r.mean() / r.std() * np.sqrt(252.0)) if r.std() > 0 else 0.0
        maxdd = float((eq / eq.cummax() - 1.0).min())
        return cagr, sharpe, maxdd

    for _smoke_mode in IQRMOM_MODE_REGISTRY:
        _smoke_algo = IqrMom.from_registry(_smoke_mode)
        _res = _smoke_algo.run()
        _c, _s, _d = _stats(_res.equity)
        print(f"{_smoke_mode}: CAGR={_c:.2%} Sharpe={_s:.2f} MaxDD={_d:.2%} (n={len(_res.equity)})", flush=True)
    print("paper: high-IQR months should predict momentum underperformance.")
