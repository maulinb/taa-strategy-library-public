#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper: Adam Zaremba (2018), "The Momentum Effect in Country-Level
    Stock Market Anomalies", Economic Research-Ekonomska Istraživanja,
    31(1).
    Abstract saved at
    docs/literature/zaremba_country_anomaly_momentum_2018_abstract.html
    (hrcak.srce.hr bot-blocked; key numbers from CXO Advisory summary).
  - Status: LABELED RECONSTRUCTION.
  - What the paper claims (78 countries, 1995-2015, 40 anomalies tested):
    16 anomalies are reliable. Momentum exists IN the anomalies
    themselves: past top-performing country strategies continue to
    outperform. 6-12 month lookbacks. Top-third strategies: Sharpe
    0.80-0.99; bottom-third: 0.22-0.42. "Weakly correlated returns make
    multi-strategy portfolios attractive."
  - What we implemented:
    Strategy momentum (anomaly momentum) on 4 base country strategies:
      1. CTY_MOM: 12-1M country momentum, top-3/bottom-3 (from our
         countryetf work).
      2. CTY_SIZE: long small countries / short large (static proxy).
      3. CTY_REV: 1-month reversal, top-3/bottom-3 (short-term).
      4. CTY_LOWVOL: long low-vol / short high-vol countries (12M vol).
    Each month: compute each base strategy's trailing 12M return;
    select the top-2 strategies by trailing return; allocate 50% to
    each selected strategy's current portfolio (dollar-neutral within
    each). Monthly rebalance, T+1.
    Also includes an equal-weight multi-strategy mode (no momentum
    timing) to test the diversification claim directly.
    Costs: 0.1%/trade, 1%/yr borrow (our assumptions).
  - Our deviations / choices:
    (a) A1 4 base strategies vs paper's 16 reliable anomalies (we lack
        the stock-level data for the full 40-anomaly test).
    (b) A2 15-ETF universe vs 78 countries.
    (c) A3 top-2 of 4 vs paper's terciles.
    (d) A4 12M lookback for strategy selection (paper: 6-12M).
  - Validation: Paper: top-third Sharpe 0.80-0.99. Our numbers: see
    WHERE TO FIND RESULTS.

ALGORITHM INTUITION:
  Anomalies themselves have momentum: a country-value strategy that
  worked over the past year keeps working, while a faltering one keeps
  faltering. The mechanism is the same slow diffusion, one level up —
  instead of picking winning countries, pick winning STRATEGIES. The
  diversification claim: because anomaly returns are weakly correlated,
  a multi-strategy portfolio should have a better Sharpe than any single
  anomaly.

WHEN IT WORKS:
  When anomaly performance is persistent (trending factor regimes):
  the selector rides the hot strategies and avoids the cold ones.

WHEN IT DOESN'T:
  When anomalies mean-revert quickly or when all anomalies fail
  together (e.g. post-2010 country momentum decay drags the CTY_MOM
  base strategy, and the selector cannot avoid it if all 4 are weak).

PAPER-UNIQUE ITEMS:
  - Momentum applied to STRATEGIES, not assets — second-order momentum.
  - The multi-strategy diversification claim (weak correlations →
    attractive combined Sharpe).
  - 6-12M lookback specifically for strategy selection.

DRAWDOWN ANATOMY:
  - Select: -42.93% MaxDD; Equal: -32.77% MaxDD. Both from grinding
    decay — the base strategies (esp. CTY_MOM) bled post-2010, and
    strategy momentum could not rotate away because all 4 were weak.
    [observed] Lesson: second-order momentum fails when first-order
    momentum is dead.

WHERE TO FIND RESULTS:
  - Sandbox file: research/sandbox/sandbox_strategy_anomalymom.py
    (this file).
  - Data: repo panel data/taa_prices.csv.
  - Source numbers: top-third Sharpe 0.80-0.99; bottom-third 0.22-0.42.
  - Our smoke run 2026-10-18:
      anomalymom_select: CAGR -0.55% / Sharpe -0.07 / MaxDD -42.93%.
      anomalymom_equal: CAGR -0.63% / Sharpe -0.16 / MaxDD -32.77%.
    VERDICT: NEGATIVE. Strategy momentum does not beat equal-weight
    (both negative); the 0.80-0.99 Sharpe claim does not replicate on
    15 ETFs. The multi-strategy diversification claim fails when the
    underlying anomalies are all decaying.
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

UNIVERSE = ["EWA", "EWC", "EWD", "EWG", "EWH", "EWI", "EWJ", "EWK", "EWL", "EWN", "EWO", "EWP", "EWQ", "EWS", "EWU"]
SIZE_RANK = {
    "EWD": 1,
    "EWO": 2,
    "EWK": 3,
    "EWS": 4,
    "EWH": 5,
    "EWP": 6,
    "EWI": 7,
    "EWN": 8,
    "EWL": 9,
    "EWA": 10,
    "EWC": 11,
    "EWQ": 12,
    "EWG": 13,
    "EWU": 14,
    "EWJ": 15,
}

N_LONG = 3
N_SHORT = 3
BORROW_RATE = 0.01
COST = 0.001
STRAT_LOOKBACK = 12  # months for strategy momentum


def _load_panel():
    df = pd.read_csv(
        os.path.join(REPO_ROOT, "data", "taa_prices.csv"), usecols=["Date"] + UNIVERSE, parse_dates=["Date"]
    )
    df = df.set_index("Date").sort_index()
    df = df[~df.index.duplicated(keep="first")]
    df = df[df.index.dayofweek < 5]
    return df[UNIVERSE].replace(0, np.nan).ffill()


def _base_strategy_weights(me, k, strat):
    """Month-k target weights for each base strategy."""
    w = {c: 0.0 for c in UNIVERSE}
    if strat == "CTY_MOM":
        if k - 12 < 0:
            return None
        mom = me.iloc[k - 1] / me.iloc[k - 12] - 1.0
        if mom.isna().any():
            return None
        r = mom.sort_values(ascending=False)
        for c in r.index[:N_LONG]:
            w[c] = 0.5 / N_LONG
        for c in r.index[-N_SHORT:]:
            w[c] = -0.5 / N_SHORT
    elif strat == "CTY_SIZE":
        # Long small, short large (static)
        small = sorted(SIZE_RANK, key=SIZE_RANK.get)[:N_LONG]
        large = sorted(SIZE_RANK, key=SIZE_RANK.get)[-N_SHORT:]
        for c in small:
            w[c] = 0.5 / N_LONG
        for c in large:
            w[c] = -0.5 / N_SHORT
    elif strat == "CTY_REV":
        if k - 1 < 0:
            return None
        rev = me.iloc[k] / me.iloc[k - 1] - 1.0  # 1M return
        if rev.isna().any():
            return None
        r = rev.sort_values(ascending=True)  # long losers (reversal)
        for c in r.index[:N_LONG]:
            w[c] = 0.5 / N_LONG
        for c in r.index[-N_SHORT:]:
            w[c] = -0.5 / N_SHORT
    elif strat == "CTY_LOWVOL":
        if k - 12 < 0:
            return None
        vol = me.pct_change().iloc[k - 12 : k].std()
        if vol.isna().any():
            return None
        r = vol.sort_values(ascending=True)  # long low-vol
        for c in r.index[:N_LONG]:
            w[c] = 0.5 / N_LONG
        for c in r.index[-N_SHORT:]:
            w[c] = -0.5 / N_SHORT
    return w


BASE_STRATS = ["CTY_MOM", "CTY_SIZE", "CTY_REV", "CTY_LOWVOL"]


def _strategy_returns(panel):
    """Monthly returns for each base strategy (for momentum selection)."""
    me = panel.resample("ME").last()
    rets = {}
    for strat in BASE_STRATS:
        weights, dates = [], []
        for k, t in enumerate(me.index):
            w = _base_strategy_weights(me, k, strat)
            if w is None:
                continue
            weights.append(w)
            dates.append(t)
        W = pd.DataFrame(weights, index=pd.DatetimeIndex(dates))
        # Compute strategy returns: T+1 execution
        idx = panel.index
        port_rets = []
        for m in W.index:
            j0 = idx.searchsorted(m, side="right") - 1
            if j0 + 1 >= len(idx):
                continue
            # Return from j0+1 to next month-end
            w = W.loc[m]
            r = panel.pct_change().loc[idx[j0 + 1] :]
            # Find next month-end
            me_after = me.index[me.index > m]
            if len(me_after) == 0:
                continue
            end = me_after[0]
            j1 = idx.searchsorted(end, side="right") - 1
            seg = r.iloc[1 : j1 - j0 + 1] if j1 > j0 else r.iloc[0:0]
            if len(seg) == 0:
                continue
            # Strategy return over the holding month
            gross = (1 + seg.fillna(0)).prod() - 1
            pr = sum(w[c] * gross[c] for c in UNIVERSE if c in gross)
            port_rets.append((end, pr))
        if port_rets:
            s = pd.Series(dict(port_rets)).sort_index()
            rets[strat] = s
    return rets


def _signals(panel, use_momentum_select=True):
    """Select top-2 strategies by trailing 12M return (or equal-weight)."""
    me = panel.resample("ME").last()
    strat_rets = _strategy_returns(panel)
    # Align to month-ends
    rows, sig_dates = [], []
    for k, t in enumerate(me.index):
        # Require price data (guard against pre-1996)
        if me.iloc[k].notna().sum() < 8:
            continue
        if use_momentum_select:
            # Need 12M of strategy returns
            scores = {}
            for strat, s in strat_rets.items():
                hist = s[s.index < t].tail(STRAT_LOOKBACK)
                if len(hist) >= 6:  # need at least 6 months
                    scores[strat] = (1 + hist).prod() - 1
            if len(scores) < 2:
                continue
            ranked = sorted(scores, key=scores.get, reverse=True)
            selected = ranked[:2]
        else:
            selected = BASE_STRATS
        # Combine selected strategies' current weights
        w = {c: 0.0 for c in UNIVERSE}
        for strat in selected:
            sw = _base_strategy_weights(me, k, strat)
            if sw is None:
                continue
            for c, v in sw.items():
                w[c] += v / len(selected)
        rows.append(w)
        sig_dates.append(t)
    return pd.DataFrame(rows, index=pd.DatetimeIndex(sig_dates))


ANOMALYMOM_MODE_REGISTRY = {
    "anomalymom_select": {
        "label": "Zaremba (2018): top-2 strategies by trailing 12M return (strategy momentum)",
        "use_momentum_select": True,
        "tickers": UNIVERSE,
        "citation": (
            "Zaremba (2018), Economic Research. Momentum in country-level "
            "anomalies: past top-performing strategies continue to "
            "outperform."
        ),
    },
    "anomalymom_equal": {
        "label": "Zaremba (2018): equal-weight multi-strategy (no timing) — diversification claim",
        "use_momentum_select": False,
        "tickers": UNIVERSE,
        "citation": (
            "Multi-strategy diversification: weakly correlated anomalies make combined portfolios attractive."
        ),
    },
}

MODE_REGISTRY = ANOMALYMOM_MODE_REGISTRY


@dataclass
class AnomalymomResults:
    B: pd.DataFrame
    X: pd.DataFrame
    equity: pd.Series


class Anomalymom(Algo):
    """Zaremba (2018) anomaly momentum (strategy momentum)."""

    def __init__(self, use_momentum_select: bool = True, mode: str = "anomalymom_select", **kwargs):
        super().__init__(min_history_days=800, **kwargs)
        self.use_momentum_select = use_momentum_select
        self.mode = mode

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "Anomalymom":
        key = mode if mode in ANOMALYMOM_MODE_REGISTRY else mode.lower()
        if key not in ANOMALYMOM_MODE_REGISTRY:
            raise ValueError(f"Unknown anomalymom mode: {mode}")
        cfg = ANOMALYMOM_MODE_REGISTRY[key]
        kwargs.pop("mode", None)
        return Anomalymom(use_momentum_select=cfg["use_momentum_select"], mode=key, **kwargs)

    def run(self, price_df: pd.DataFrame = None) -> AnomalymomResults:
        panel = _load_panel()
        W = _signals(panel, self.use_momentum_select)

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
        return AnomalymomResults(B=Be, X=Xg, equity=equity)


__all__ = ["Anomalymom", "ANOMALYMOM_MODE_REGISTRY", "AnomalymomResults", "MODE_REGISTRY"]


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
        "Zaremba (2018): momentum in country-level anomalies. Paper: "
        "top-third Sharpe 0.80-0.99. Ours: 4 base strategies on 15 ETFs."
    )
    for _smoke_mode in ANOMALYMOM_MODE_REGISTRY:
        _algo = Anomalymom.from_registry(_smoke_mode)
        _res = _algo.run()
        _eq = _res.equity
        _c, _v, _s, _d, _a, _b = _stats(_eq)
        print(f"{_smoke_mode}: CAGR={_c:.2%} Sharpe={_s:.2f} MaxDD={_d:.2%} ({_a} -> {_b})")
