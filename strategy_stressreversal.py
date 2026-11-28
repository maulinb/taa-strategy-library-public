#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Short-Term Correlated Stress Reversal Trading (Quantpedia, Apr 2025).

SOURCE:
  - Saved: docs/literature/web/stressreversal-quantpedia/paper-page.pdf (PDF snapshot, 2026-10-17)
  - Paper/site: Quantpedia original research, "Short-Term Correlated
    Stress Reversal Trading" by Cyril Dujava (Quant Analyst, Quantpedia),
    published April 2025.
    URL: https://quantpedia.com/short-term-correlated-stress-reversal-trading/
  - Status: verified (rules and numbers read directly from the article
    text + performance tables, Oct 2026).
  - What we implemented: daily 1-day reversal. A stress day is a
    simultaneous one-day decline in two risk-on assets, or a one-day
    decline in one risk-on asset paired with a rally in the risk-off
    asset (IEF), beyond a parametric threshold. On the close of a stress
    day, go long SPY; liquidate at the next day's close. The composite
    (paper's final strategy) averages the SPY 1-day returns of the three
    IEF-pair legs (IEF+/GLD-, IEF+/USO-, IEF+/SPY-) at 0% threshold,
    i.e. SPY weight = active_legs / 3.
  - Our deviations: entry at the close of the stress day implemented via
    the runner's convention (weights at date t computed from returns
    through t earn the t->t+1 return). Uninvested cash earns 0%, matching
    the paper's 0% cash rate. Composite weights = active/3 in SPY.
    Individual leg modes included for the paper's published per-leg
    numbers (p.a. returns only; no per-leg Sharpe/MaxDD published).
  - Validation: OURS (Yahoo adjusted closes) vs published (EODHD data).
    Composite 2006-04->2025-12: 5.07% p.a. / 7.66% vol / Sharpe 0.66 /
    MaxDD -20.38% vs paper (2004->2025): 6.48% p.a. / 8.89% vol /
    Sharpe 0.73 / MaxDD -19.56%. Shape matches (Sharpe within 0.07,
    MaxDD within 0.8pp); ~1.4pp CAGR gap likely vendor data + threshold
    edge differences. Individual legs (ours 2006->2025 / paper p.a.):
    IEF+SPY 6.77% / 7.89%, IEF+USO 5.13% / 6.54%, IEF+GLD 3.45% /
    4.68%, GLD+SPY 4.23% / 4.72%, USO+SPY 5.64% / 1.78%,
    USO+GLD(-0.5%) 3.91% / 5.55%.

ALGORITHM INTUITION:
  Buys SPY for exactly one day after a cross-asset stress day (risk-on assets fall together, or fall while Treasuries rally) and exits at the next close; the composite averages three stress detectors so the payoff is less lumpy than any single leg.

WHEN IT WORKS:
  Sharp but temporary risk-off episodes that reverse quickly (flash selloffs, tariff shocks like Apr 2025); frequent correlated stress days generate many profitable 1-day trades.

WHEN IT DOESN'T:
  Slow grinding bear markets where the stress day is followed by more selling (catches the falling knife); calm trending bull markets where it sits in cash earning 0%.

PAPER-UNIQUE ITEMS:
  - Stress defined CROSS-ASSET (not from SPY alone): IEF up + risky
    down, or two riskies down, at a parametric threshold (0% optimal).
  - 1-day holding period: enter at the close of the stress day, exit at
    the next close — no multi-day carry.
  - Final composite = equally weighted average of the three IEF-pair
    SPY strategies (IEFxGLD, IEFxUSO, IEFxSPY); SPY is the best reversal
    asset across all tested pairs (gold/oil/treasuries/USD all worse).

DRAWDOWN ANATOMY:
  Paper: MaxDD -19.56% (composite), needs review for episode detail.
  Mechanism: consecutive stress days into a continuing crash (each new
  1-day long loses), e.g. multi-day selloffs where every day looks like
  a reversal setup but the bounce never comes.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific: none — see paper map and full library run
  - Plots: plots/ (dashboard PNGs named by strategy)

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

from dataclasses import dataclass
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd

from algo import Algo

# Explicit data sources: only yahoo/fmp names reach the price loader.
DATA_SOURCES = {
    "yahoo": ["SPY", "IEF", "GLD", "USO"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# STRESS REVERSAL MODE REGISTRY
# ============================================================
# Each leg: ("pair_kind", role_a, role_b, threshold)
#   riskoff_risky: r[a] > 0 and r[b] < -thr  (a = risk-off, b = risk-on)
#   two_risky:     r[a] < -thr and r[b] < -thr
# Composite holds SPY weight = active_legs / n_legs.
STRESSREV_MODE_REGISTRY: Dict[str, Dict] = {
    "stressrev_composite": {
        "label": "Stress Reversal Composite (IEF-pair x3)",
        "tickers": {"long": "SPY", "riskoff": "IEF", "gold": "GLD", "oil": "USO"},
        "legs": [
            ("riskoff_risky", "riskoff", "gold", 0.0),
            ("riskoff_risky", "riskoff", "oil", 0.0),
            ("riskoff_risky", "riskoff", "long", 0.0),
        ],
    },
    "stressrev_ief_spy": {
        "label": "Stress Reversal IEF+/SPY-",
        "tickers": {"long": "SPY", "riskoff": "IEF", "gold": "GLD", "oil": "USO"},
        "legs": [("riskoff_risky", "riskoff", "long", 0.0)],
    },
    "stressrev_ief_uso": {
        "label": "Stress Reversal IEF+/USO-",
        "tickers": {"long": "SPY", "riskoff": "IEF", "gold": "GLD", "oil": "USO"},
        "legs": [("riskoff_risky", "riskoff", "oil", 0.0)],
    },
    "stressrev_ief_gld": {
        "label": "Stress Reversal IEF+/GLD-",
        "tickers": {"long": "SPY", "riskoff": "IEF", "gold": "GLD", "oil": "USO"},
        "legs": [("riskoff_risky", "riskoff", "gold", 0.0)],
    },
    "stressrev_gld_spy": {
        "label": "Stress Reversal GLD&SPY down",
        "tickers": {"long": "SPY", "riskoff": "IEF", "gold": "GLD", "oil": "USO"},
        "legs": [("two_risky", "gold", "long", 0.0)],
    },
    "stressrev_uso_spy": {
        "label": "Stress Reversal USO&SPY down",
        "tickers": {"long": "SPY", "riskoff": "IEF", "gold": "GLD", "oil": "USO"},
        "legs": [("two_risky", "oil", "long", 0.0)],
    },
    "stressrev_uso_gld": {
        "label": "Stress Reversal USO&GLD down (-0.5%)",
        "tickers": {"long": "SPY", "riskoff": "IEF", "gold": "GLD", "oil": "USO"},
        "legs": [("two_risky", "oil", "gold", 0.005)],
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {
    "StressReversal": [
        "stressrev_composite",
        "stressrev_ief_spy",
        "stressrev_ief_uso",
        "stressrev_ief_gld",
        "stressrev_gld_spy",
        "stressrev_uso_spy",
        "stressrev_uso_gld",
    ],
}


@dataclass
class StressReversalResults:
    B: pd.DataFrame  # daily weights (applied t -> t+1 via shift in runner)
    X: pd.DataFrame  # gross returns
    equity: pd.Series


class StressReversal(Algo):
    """Quantpedia (Dujava 2025) short-term correlated stress reversal."""

    def __init__(self, tickers=None, legs=None, name="StressReversal", **kwargs):
        super().__init__(min_history_days=5, **kwargs)
        cfg = STRESSREV_MODE_REGISTRY["stressrev_composite"]
        self.roles: Dict[str, str] = dict(tickers or cfg["tickers"])
        self.legs: List[Tuple] = list(legs if legs is not None else cfg["legs"])
        self.name = name

    @classmethod
    def from_registry(cls, mode: str, **kwargs) -> "StressReversal":
        key = mode.lower()
        if key not in STRESSREV_MODE_REGISTRY:
            raise ValueError(f"Unknown StressReversal registry mode: {mode}")
        cfg = STRESSREV_MODE_REGISTRY[key].copy()
        label = cfg.pop("label")
        tickers = kwargs.pop("tickers", cfg.pop("tickers"))
        return cls(tickers=tickers, name=label, **cfg, **kwargs)

    def required_tickers(self) -> List[str]:
        return sorted(set(self.roles.values()))

    def _leg_active(self, rets: pd.DataFrame, leg: Tuple) -> pd.Series:
        kind, ra, rb, thr = leg
        a = rets[self.roles[ra]]
        b = rets[self.roles[rb]]
        if kind == "riskoff_risky":
            return (a > 0.0) & (b < -thr)
        if kind == "two_risky":
            return (a < -thr) & (b < -thr)
        raise ValueError(f"Unknown leg kind: {kind}")

    def run(self, price_df: pd.DataFrame) -> StressReversalResults:
        cols = [t for t in self.required_tickers() if t in price_df.columns]
        if self.roles["long"] not in cols:
            raise ValueError(f"Long leg {self.roles['long']} not in price data")
        prices = price_df[cols].sort_index()
        prices = prices[~prices.index.duplicated(keep="first")]
        prices = prices.replace(0, np.nan).ffill()

        rets = prices.pct_change()
        spy = self.roles["long"]

        # --- stress signals (daily, no lookahead: signal at t uses t's return) ---
        active = pd.DataFrame(False, index=rets.index, columns=[f"leg{i}" for i in range(len(self.legs))])
        for i, leg in enumerate(self.legs):
            active.iloc[:, i] = self._leg_active(rets, leg).values

        # --- weights: composite = active_legs / n_legs in SPY; else cash ---
        w = pd.DataFrame(0.0, index=rets.index, columns=cols)
        n_legs = len(self.legs)
        w[spy] = active.sum(axis=1) / n_legs

        # --- never emit weights before all signal inputs have data ---
        sig_cols = sorted(set(self.roles[leg[1]] for leg in self.legs) | set(self.roles[leg[2]] for leg in self.legs))
        valid = rets[sig_cols].notna().all(axis=1)
        if valid.any():
            first = valid.idxmax()
            w = w.loc[first:]
            rets = rets.loc[first:]
        else:
            w = w.iloc[0:0]
            rets = rets.iloc[0:0]
        w = w.where(rets[sig_cols].notna().all(axis=1), 0.0)  # gaps -> cash

        X = prices.loc[w.index].pct_change().add(1.0).fillna(1.0)
        port = (w.shift(1) * (X - 1.0)).sum(axis=1)
        equity = (1.0 + port.fillna(0.0)).cumprod()
        return StressReversalResults(B=w, X=X, equity=equity)


__all__ = ["StressReversal", "STRESSREV_MODE_REGISTRY", "StressReversalResults"]

# ============================================================
if __name__ == "__main__":
    for _smoke_mode in STRESSREV_MODE_REGISTRY:
        _smoke_algo = StressReversal.from_registry(_smoke_mode)
        print(f"constructed OK: {_smoke_mode} -> {type(_smoke_algo).__name__}")
