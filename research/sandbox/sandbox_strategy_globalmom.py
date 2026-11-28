#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper: Alain Wouassom, Gulnur Muradoglu & Nicholas Tsitsianis (2022),
    "Global Momentum: The Optimal Trading Approach", Journal of Behavioral
    and Experimental Finance, vol. 36, 100756.
    DOI: 10.1016/j.jbef.2022.100756
    PDF: docs/literature/wouassom_global_momentum_2022.pdf (author
    post-print via Coventry University repository, CC BY-NC-ND 4.0).
  - Status: RULE REPLICATION. Full PDF obtained and read.
  - What we implemented:
    The paper's optimal strategy: 9-month formation / 3-month holding
    (J=9, K=3), selected after testing J,K in {3,6,9,12} on 47 global
    equity markets (1969-2020). At the end of each J-month formation
    period, buy the winner portfolio and sell the loser portfolio,
    holding for K months. Overlapping portfolios (Jegadeesh-Titman):
    each month a new cohort is formed; 3 cohorts are active at any time,
    each 1/3 of capital.
    Universe: we use 15 developed country ETFs + 10 emerging-market
    country ETFs available in the repo (EWZ, EZA, EWY, EWT, EIS, ENZL,
    ECH, EIRL, EWW, EDEN), 1996+. This is narrower than the paper's 47
    MSCI markets (1969+) — labeled A1.
    Winner/loser: top-3 / bottom-3 by 9M total return (the paper uses
    deciles on 47 markets; top-3/bottom-3 is the closest integer proxy
    for our smaller universe — labeled A2).
    Dollar-neutral long-short, monthly signals, T+1 execution.
    Costs: 0.1%/trade, 1%/yr borrow (our assumptions; paper silent).
  - Our deviations / choices:
    (a) A1 universe: 25 ETFs (1996+) vs 47 MSCI markets (1969+).
    (b) A2 cut: top-3/bottom-3 vs deciles.
    (c) A3 execution/costs: T+1, 0.1%/trade, 1%/yr borrow (ours).
  - Validation: Paper claims >2.53%/month (~35%/yr) for the optimal
    9M/3M strategy; 2.41%/month for EM. Our numbers: see WHERE TO FIND
    RESULTS.

ALGORITHM INTUITION:
  Global country rotation with a medium formation (9M) and short holding
  (3M): catch the countries in sustained multi-quarter trends, rotate
  quickly when leadership changes. The overlapping 3-cohort structure
  smooths the signal — each month only a third of the book turns over,
  reducing whipsaw vs a single-cohort 3M-hold. The economic bet: macro
  trends (industrial production, business cycles) persist across
  quarters and diffuse slowly across countries.

WHEN IT WORKS:
  Sustained global macro trends with clear country leadership (2000s
  commodity/EM boom, 2010s US exceptionalism): 9M formation identifies
  the trend, 3M holding rides it while rotating out as it fades.

WHEN IT DOESN'T:
  Global synchronized shocks (2008, 2020): all countries fall together,
  the long-short spread collapses. Sharp V-reversals: the 9M formation
  is slow to recognize the turn and the 3M holding keeps the stale bet.

PAPER-UNIQUE ITEMS:
  - 9M/3M identified as OPTIMAL after grid-searching J,K — most
    momentum literature uses 12M/1M or 6M/6M.
  - Overlapping portfolios with K=3 (3 active cohorts).
  - EM sub-sample: 2.41%/month — momentum stronger in emerging markets.
  - Links profits to world macro factors (world industrial production).

DRAWDOWN ANATOMY:
  - Global 9M/3M: -56.08% MaxDD (1997-01 -> 2026-10). Grinding decay,
    not a crash — the long-short spread bled as country momentum
    evaporated post-2010. [observed] Lesson: the paper's 1969-2020
    sample includes the strong pre-2010 era; on 1996+ ETF data the
    edge is gone.

WHERE TO FIND RESULTS:
  - Sandbox file: research/sandbox/sandbox_strategy_globalmom.py
    (this file).
  - Data: repo panel data/taa_prices.csv.
  - Source numbers: 2.53%/month (~35%/yr) for 9M/3M; 2.41%/month EM.
  - Our smoke run 2026-10-18:
      globalmom_9m3m: CAGR -0.32% (-0.03%/mo) / Sharpe 0.01 /
        MaxDD -56.08%.
      globalmom_9m3m_dev: CAGR -0.43% / Sharpe -0.02.
      globalmom_9m3m_em: CAGR +2.07% (+0.17%/mo) / Sharpe 0.31 /
        MaxDD -32.02% (EM data from 2011).
    VERDICT: NEGATIVE. The 2.53%/month claim does not replicate on
    1996+ ETF data — we get -0.03%/mo (global) and +0.17%/mo (EM),
    14-80x below the paper. Consistent with post-2010 country-momentum
    decay seen across our other replications.
  - Paper map row: added only if/when promoted.

MAINTENANCE NOTE FOR AI AGENTS:
  If you modify this strategy's logic, thresholds, universe, rebalance
  rules, or data sources, you MUST update the documentation sections
  above to match. Do not leave stale documentation. When in doubt, mark
  a section "needs review" rather than leaving it wrong.
"""

import os
from dataclasses import dataclass

import numpy as np
import pandas as pd

from algo import Algo  # noqa: F401
from result import AlgoResult  # noqa: F401

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(os.path.dirname(HERE))

DEV_UNIVERSE = ["EWA", "EWC", "EWD", "EWG", "EWH", "EWI", "EWJ", "EWK", "EWL", "EWN", "EWO", "EWP", "EWQ", "EWS", "EWU"]
EM_UNIVERSE = ["EWZ", "EZA", "EWY", "EWT", "EIS", "ENZL", "ECH", "EIRL", "EWW", "EDEN"]
GLOBAL_UNIVERSE = DEV_UNIVERSE + EM_UNIVERSE

FORMATION = 9  # J: 9-month formation (paper optimal)
HOLDING = 3  # K: 3-month holding (paper optimal)
N_LONG = 3
N_SHORT = 3
BORROW_RATE = 0.01
COST = 0.001


def _load_panel(universe):
    df = pd.read_csv(
        os.path.join(REPO_ROOT, "data", "taa_prices.csv"), usecols=["Date"] + universe, parse_dates=["Date"]
    )
    df = df.set_index("Date").sort_index()
    df = df[~df.index.duplicated(keep="first")]
    df = df[df.index.dayofweek < 5]
    return df[universe].replace(0, np.nan).ffill()


def _cohort_signals(panel, universe):
    """For each month-end, the top-3/bottom-3 cohort weights (9M sort)."""
    me = panel.resample("ME").last()
    cohorts = {}  # month-end -> weight dict
    for k, t in enumerate(me.index):
        if k - FORMATION < 0:
            continue
        score = me.iloc[k] / me.iloc[k - FORMATION] - 1.0
        score = score.dropna()
        if len(score) < 8:
            continue
        ranked = score.sort_values(ascending=False)
        longs = ranked.index[:N_LONG].tolist()
        shorts = ranked.index[-N_SHORT:].tolist()
        w = {c: 0.0 for c in universe}
        for c in longs:
            w[c] = 0.5 / len(longs)
        for c in shorts:
            w[c] = -0.5 / len(shorts)
        cohorts[t] = w
    return cohorts, me.index


def _overlapping_weights(panel, universe):
    """Combine HOLDING active cohorts (each 1/HOLDING of capital)."""
    cohorts, me_idx = _cohort_signals(panel, universe)
    rows, sig_dates = [], []
    for i, t in enumerate(me_idx):
        # Active cohorts: formed at t, t-1, ..., t-(HOLDING-1)
        active = []
        for lag in range(HOLDING):
            j = i - lag
            if j >= 0 and me_idx[j] in cohorts:
                active.append(cohorts[me_idx[j]])
        if not active:
            continue
        w = {c: 0.0 for c in universe}
        for cw in active:
            for c, v in cw.items():
                w[c] += v / len(active)
        rows.append(w)
        sig_dates.append(t)
    return pd.DataFrame(rows, index=pd.DatetimeIndex(sig_dates))


GLOBALMOM_MODE_REGISTRY = {
    "globalmom_9m3m": {
        "label": "Wouassom et al. (2022): 25 country ETFs (dev+EM), 9M "
        "formation / 3M holding, overlapping, top-3/bottom-3",
        "universe": GLOBAL_UNIVERSE,
        "tickers": GLOBAL_UNIVERSE,
        "citation": (
            "Wouassom, Muradoglu & Tsitsianis (2022), JBEF. Optimal 9M/3M. "
            "Paper claims 2.53%/mo (~35%/yr); EM 2.41%/mo."
        ),
    },
    "globalmom_9m3m_dev": {
        "label": "Wouassom (2022): 15 developed country ETFs only, 9M/3M",
        "universe": DEV_UNIVERSE,
        "tickers": DEV_UNIVERSE,
        "citation": "Developed-markets sub-sample.",
    },
    "globalmom_9m3m_em": {
        "label": "Wouassom (2022): 10 EM country ETFs only, 9M/3M",
        "universe": EM_UNIVERSE,
        "tickers": EM_UNIVERSE,
        "citation": "Emerging-markets sub-sample (paper: 2.41%/mo).",
    },
}

MODE_REGISTRY = GLOBALMOM_MODE_REGISTRY


@dataclass
class GlobalmomResults:
    B: pd.DataFrame
    X: pd.DataFrame
    equity: pd.Series


class Globalmom(Algo):
    """Wouassom et al. (2022) global momentum, 9M/3M overlapping."""

    def __init__(self, universe=None, mode: str = "globalmom_9m3m", **kwargs):
        super().__init__(min_history_days=FORMATION * 31 + 10, **kwargs)
        self.universe = universe or GLOBAL_UNIVERSE
        self.mode = mode

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "Globalmom":
        key = mode if mode in GLOBALMOM_MODE_REGISTRY else mode.lower()
        if key not in GLOBALMOM_MODE_REGISTRY:
            raise ValueError(f"Unknown globalmom mode: {mode}")
        cfg = GLOBALMOM_MODE_REGISTRY[key]
        kwargs.pop("mode", None)
        return Globalmom(universe=cfg["universe"], mode=key, **kwargs)

    def run(self, price_df: pd.DataFrame = None) -> GlobalmomResults:
        panel = _load_panel(self.universe)
        W = _overlapping_weights(panel, self.universe)

        idx = panel.index
        exec_dates, exec_w = [], []
        for m in W.index:
            j0 = idx.searchsorted(m, side="right") - 1
            if j0 + 1 >= len(idx):
                continue
            exec_dates.append(idx[j0 + 1])
            exec_w.append(W.loc[m])
        E = pd.DataFrame(exec_w, index=pd.DatetimeIndex(exec_dates))

        Bd = E.reindex(idx, method="ffill").fillna(0.0)
        if (Bd.abs().sum(axis=1) > 1e-12).any():
            first = Bd[Bd.abs().sum(axis=1) > 1e-12].index.min()
            Bd = Bd.loc[first:]

        Xg = panel.pct_change().add(1.0).fillna(1.0).loc[Bd.index]
        Be = Bd.shift(1).fillna(0.0)
        turnover = (Bd - Bd.shift(1).fillna(0.0)).abs().sum(axis=1)
        short_notional = (-Be.clip(upper=0.0)).sum(axis=1)
        borrow = short_notional * BORROW_RATE / 252.0
        port = (Be * (Xg - 1.0)).sum(axis=1) - turnover * COST - borrow
        equity = (1.0 + port.fillna(0.0)).cumprod()
        return GlobalmomResults(B=Be, X=Xg, equity=equity)


__all__ = ["Globalmom", "GLOBALMOM_MODE_REGISTRY", "GlobalmomResults", "MODE_REGISTRY"]


if __name__ == "__main__":

    def _stats(eq: pd.Series):
        n = len(eq)
        yrs = n / 252.0
        cagr = float(eq.iloc[-1] ** (1.0 / yrs) - 1.0)
        r = eq.pct_change().dropna()
        vol = float(r.std() * np.sqrt(252.0)) if r.std() > 0 else 0.0
        sharpe = float(r.mean() / r.std() * np.sqrt(252.0)) if r.std() > 0 else 0.0
        maxdd = float((eq / eq.cummax() - 1.0).min())
        monthly = float((eq.iloc[-1] / eq.iloc[0]) ** (21.0 / n) - 1.0)
        return cagr, vol, sharpe, maxdd, monthly, eq.index.min().date(), eq.index.max().date()

    print(
        "Wouassom et al. (2022): 9M/3M global momentum. Paper claims "
        "2.53%/mo (~35%/yr); EM 2.41%/mo. Ours: 25 ETFs from 1996, "
        "1%/yr borrow, 0.1%/trade, T+1."
    )
    for _smoke_mode in GLOBALMOM_MODE_REGISTRY:
        _algo = Globalmom.from_registry(_smoke_mode)
        _res = _algo.run()
        _eq = _res.equity
        _c, _v, _s, _d, _m, _a, _b = _stats(_eq)
        print(f"{_smoke_mode}: CAGR={_c:.2%} ({_m:.2%}/mo) Sharpe={_s:.2f} MaxDD={_d:.2%} ({_a} -> {_b})")
