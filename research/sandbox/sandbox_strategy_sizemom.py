#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper: Peter S. Schmidt, Urs von Arx, Andreas Schrimpf, Alexander F.
    Wagner & Andreas Ziegler (2015/2017), "Size and Momentum
    Profitability in International Stock Markets" (SSRN 2642185;
    published version 2017).
    PDF: docs/literature/schmidt_size_momentum_international_2015.pdf
    (41 pages).
  - Status: LABELED RECONSTRUCTION with SIZE PROXY (see A1).
  - What the paper claims (14 international stock markets, stock-level):
    "International momentum profitability is markedly higher in
    medium-size than in big stocks." Small-stock momentum exists but "is
    hardly feasible" after trading costs. "Momentum premia especially for
    medium-sized stocks still remain economically and statistically
    significant in most equity markets worldwide after adjusting for
    trading costs."
  - What we implemented:
    We do NOT have stock-level size data for 14 markets. Proxy (A1): use
    the 15 developed country ETFs grouped by approximate country market
    cap (static SIZE_RANK from our countryfactor work):
      small: EWD, EWO, EWK, EWS, EWH
      medium: EWP, EWI, EWN, EWL, EWA
      large: EWC, EWQ, EWG, EWU, EWJ
    Within each size group: 12-1 month momentum, long top-2 / short
    bottom-2, dollar-neutral, monthly rebalance, T+1.
    Costs: 0.1%/trade, 1%/yr borrow (our assumptions; the paper models
    turnover-based costs explicitly — we approximate with a flat rate).
  - Our deviations / choices:
    (a) A1 countries-not-stocks: country size groups proxy for firm size
        groups. The economic mechanism differs (country risk vs firm
        size), so this tests the PATTERN (momentum × size interaction),
        not the paper's exact claim.
    (b) A2 static size ranks (no time variation).
    (c) A3 top-2/bottom-2 within groups of 5 (paper uses quintiles on
        hundreds of stocks).
    (d) A4 flat 0.1%/trade vs the paper's turnover-calibrated costs.
  - Validation: Paper predicts momentum strongest in medium-size. Our
    numbers: see WHERE TO FIND RESULTS.

ALGORITHM INTUITION:
  The paper's mechanism: momentum is driven by slow information
  diffusion, which is slowest in medium-size stocks (small stocks are
  too illiquid to trade; large stocks are too well-covered for
  mispricing to persist). Our country proxy tests whether the same
  pattern appears across country size groups — medium countries (less
  covered than large, more liquid than small) should show the strongest
  momentum.

WHEN IT WORKS:
  If the size-momentum interaction is real at the country level:
  medium-country momentum should outperform large-country momentum,
  both before and after costs.

WHEN IT DOESN'T:
  Country momentum has decayed post-2010 (our other replications); the
  size interaction may not survive in a universe where momentum itself
  is negative. The static size proxy may misclassify.

PAPER-UNIQUE ITEMS:
  - Size × momentum DOUBLE SORT (not just momentum, not just size).
  - Explicit after-cost analysis with turnover modeling.
  - The "medium > big" ranking as the headline (not "small > big").

DRAWDOWN ANATOMY:
  - All modes: -36% to -62% MaxDD from grinding post-2010 decay.
    Medium group (-36.18%) held up best; small (-61.86%) worst.
    [observed]

WHERE TO FIND RESULTS:
  - Sandbox file: research/sandbox/sandbox_strategy_sizemom.py
    (this file).
  - Data: repo panel data/taa_prices.csv; static size groups (A1).
  - Source numbers: qualitative ("markedly higher in medium-size";
    "significant after costs in most markets").
  - Our smoke run 2026-10-18:
      sizemom_medium: CAGR -0.53% / Sharpe -0.03 / MaxDD -36.18%.
      sizemom_large: CAGR -1.50% / Sharpe -0.19 / MaxDD -54.08%.
      sizemom_small: CAGR -1.62% / Sharpe -0.12 / MaxDD -61.86%.
      sizemom_all: CAGR -1.02% / Sharpe -0.17.
    VERDICT: PARTIAL. The RELATIVE ranking matches the paper
    (medium > large > small), but ALL are negative in absolute terms —
    the "economically significant after costs" claim does NOT replicate
    on country data. The size interaction pattern survives even as
    momentum itself decayed.
  - Paper map row: added only if/when promoted.

  - Recalibration 2026-10-22: DOUBLE LAG found and fixed. The exec
    mapping stamped month-end weights on the NEXT trading day
    (idx[j0 + 1]) and then applied Bd.shift(1) -- T+2 in effect,
    contradicting the stated T+1 execution. Fixed: weights are stamped
    at the signal close idx[j0]; the single Bd.shift(1) is the only
    lag. Before -> after (standalone re-run 2026-10-22, CAGR / Sharpe /
    MaxDD): all -1.02%/-0.17/-46.30% -> -0.96%/-0.16/-44.74%; medium
    -0.53%/-0.03/-36.18% -> -0.82%/-0.07/-40.85%; large
    -1.49%/-0.19/-54.08% -> -1.11%/-0.13/-50.31%; small
    -1.62%/-0.12/-61.86% -> -1.54%/-0.11/-59.31%. Verdict unchanged:
    PARTIAL (medium still the best of the three groups; all negative).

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

# A1: static country size groups (proxy for firm size groups)
SMALL = ["EWD", "EWO", "EWK", "EWS", "EWH"]
MEDIUM = ["EWP", "EWI", "EWN", "EWL", "EWA"]
LARGE = ["EWC", "EWQ", "EWG", "EWU", "EWJ"]
UNIVERSE = SMALL + MEDIUM + LARGE

N_LONG = 2  # within each group of 5
N_SHORT = 2
BORROW_RATE = 0.01
COST = 0.001


def _load_panel():
    df = pd.read_csv(
        os.path.join(REPO_ROOT, "data", "taa_prices.csv"), usecols=["Date"] + UNIVERSE, parse_dates=["Date"]
    )
    df = df.set_index("Date").sort_index()
    df = df[~df.index.duplicated(keep="first")]
    df = df[df.index.dayofweek < 5]
    return df[UNIVERSE].replace(0, np.nan).ffill()


def _signals(panel, groups):
    """Momentum long-short within each size group."""
    me = panel.resample("ME").last()
    rows, sig_dates = [], []
    for k, t in enumerate(me.index):
        if k - 12 < 0:
            continue
        # 12-1 momentum
        mom = me.iloc[k - 1] / me.iloc[k - 12] - 1.0
        if mom.isna().sum() > 0:
            continue
        w = {c: 0.0 for c in UNIVERSE}
        for grp in groups:
            g = mom[grp].sort_values(ascending=False)
            longs = g.index[:N_LONG].tolist()
            shorts = g.index[-N_SHORT:].tolist()
            # Each group gets 1/3 of capital; dollar-neutral within group
            for c in longs:
                w[c] += (0.5 / N_LONG) / len(groups)
            for c in shorts:
                w[c] -= (0.5 / N_SHORT) / len(groups)
        rows.append(w)
        sig_dates.append(t)
    return pd.DataFrame(rows, index=pd.DatetimeIndex(sig_dates))


SIZEMOM_MODE_REGISTRY = {
    "sizemom_all": {
        "label": "Schmidt et al. (2015): momentum within small/medium/large country groups (all three)",
        "groups": [SMALL, MEDIUM, LARGE],
        "tickers": UNIVERSE,
        "citation": ("Schmidt et al. (2015), SSRN 2642185. Size x momentum double sort via country-size proxy (A1)."),
    },
    "sizemom_medium": {
        "label": "Schmidt et al. (2015): momentum within MEDIUM countries only (paper's predicted best)",
        "groups": [MEDIUM],
        "tickers": UNIVERSE,
        "citation": "Medium-size group only.",
    },
    "sizemom_large": {
        "label": "Schmidt et al. (2015): momentum within LARGE countries only (paper's predicted worst)",
        "groups": [LARGE],
        "tickers": UNIVERSE,
        "citation": "Large-size group only.",
    },
    "sizemom_small": {
        "label": "Schmidt et al. (2015): momentum within SMALL countries only",
        "groups": [SMALL],
        "tickers": UNIVERSE,
        "citation": "Small-size group only.",
    },
}

MODE_REGISTRY = SIZEMOM_MODE_REGISTRY


@dataclass
class SizemomResults:
    B: pd.DataFrame
    X: pd.DataFrame
    equity: pd.Series


class Sizemom(Algo):
    """Schmidt et al. (2015) size-conditioned momentum (country proxy)."""

    def __init__(self, groups=None, mode: str = "sizemom_all", **kwargs):
        super().__init__(min_history_days=400, **kwargs)
        self.groups = groups or [SMALL, MEDIUM, LARGE]
        self.mode = mode

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "Sizemom":
        key = mode if mode in SIZEMOM_MODE_REGISTRY else mode.lower()
        if key not in SIZEMOM_MODE_REGISTRY:
            raise ValueError(f"Unknown sizemom mode: {mode}")
        cfg = SIZEMOM_MODE_REGISTRY[key]
        kwargs.pop("mode", None)
        return Sizemom(groups=cfg["groups"], mode=key, **kwargs)

    def run(self, price_df: pd.DataFrame = None) -> SizemomResults:
        panel = _load_panel()
        W = _signals(panel, self.groups)

        idx = panel.index
        exec_dates, exec_w = [], []
        for m in W.index:
            j0 = idx.searchsorted(m, side="right") - 1
            if j0 + 1 >= len(idx):
                continue
            # Single-lag execution: stamp the weights at the signal
            # close idx[j0] (last trading day at-or-before month-end m);
            # the Bd.shift(1) below is the one T+1 lag, so the new
            # weights first earn the return from idx[j0] to the next
            # trading day.
            exec_dates.append(idx[j0])
            exec_w.append(W.loc[m])
        E = pd.DataFrame(exec_w, index=pd.DatetimeIndex(exec_dates))
        E = E[~E.index.duplicated(keep="last")]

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
        return SizemomResults(B=Be, X=Xg, equity=equity)


__all__ = ["Sizemom", "SIZEMOM_MODE_REGISTRY", "SizemomResults", "MODE_REGISTRY"]


if __name__ == "__main__":

    def _stats(eq: pd.Series):
        n = len(eq)
        yrs = n / 252.0
        cagr = float(eq.iloc[-1] ** (1.0 / yrs) - 1.0)
        r = eq.pct_change().dropna()
        vol = float(r.std() * np.sqrt(252.0)) if r.std() > 0 else 0.0
        sharpe = float(r.mean() / r.std() * np.sqrt(252.0)) if r.std() > 0 else 0.0
        maxdd = float((eq / eq.cummax() - 1.0).min())
        return cagr, vol, sharpe, maxdd, eq.index.min().date(), eq.index.max().date()

    print(
        "Schmidt et al. (2015): momentum within size groups. Paper "
        "predicts medium > large. Ours: country-size proxy (A1)."
    )
    for _smoke_mode in SIZEMOM_MODE_REGISTRY:
        _algo = Sizemom.from_registry(_smoke_mode)
        _res = _algo.run()
        _eq = _res.equity
        _c, _v, _s, _d, _a, _b = _stats(_eq)
        print(f"{_smoke_mode}: CAGR={_c:.2%} Sharpe={_s:.2f} MaxDD={_d:.2%} ({_a} -> {_b})")
