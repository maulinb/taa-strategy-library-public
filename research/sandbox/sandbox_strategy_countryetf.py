#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper: Michael Chiao, Hunter M. Holzhauer, Xing Lu, Jun Wang,
    Yang (David) Yang (2024), "Momentum Strategies on Country ETFs",
    Pennsylvania Economic Review (January 2024).
    https://digitalcommons.wcupa.edu/ (West Chester University Digital
    Commons)
  - Status: LABELED RECONSTRUCTION. Full PDF not directly downloadable
    (digitalcommons viewcontent URLs returned HTML); implementation based
    on the published abstract + standard Jegadeesh-Titman country-momentum
    methodology. Abstract saved at
    docs/literature/chiao_country_etf_momentum_2024_ABSTRACT.md.
  - What we implemented:
    Universe: 15 developed-market iShares country ETFs — EWA (Australia),
    EWC (Canada), EWD (Sweden), EWG (Germany), EWH (Hong Kong), EWI
    (Italy), EWJ (Japan), EWK (Belgium), EWL (Switzerland), EWN
    (Netherlands), EWO (Austria), EWP (Spain), EWQ (France), EWS
    (Singapore), EWU (UK). All have repo data from 1996-03-18, matching
    the paper's April 1996 start.
    1. Momentum score = total return over the formation window (6 or 12
       months), measured on month-end closes.
    2. Long leg: top 3 ETFs by score, equal weight. Short leg: bottom 3
       ETFs by score, equal weight (dollar-neutral long-short).
    3. Monthly rebalance; month-end signals, T+1 (next-close) execution.
    4. Costs: 0.1% per trade on turnover; 1%/yr short-borrow cost on the
       short leg, pro-rated daily. Both are OUR assumptions — the paper
       does not state costs.
  - Our deviations / choices:
    (a) A1 formation/holding: the abstract does not specify formation or
        holding periods. We test 6-month and 12-month formation with
        1-month holding (monthly rebalance), the standard JT variants.
        The paper's "some momentum strategies" phrasing suggests they
        tested multiple variants; we report both.
    (b) A2 portfolio construction: "long past winners and short past
        losers" — we use top-3/bottom-3 (quintile-like for 15 assets).
        The paper does not specify the exact cut.
    (c) A3 execution: T+1 next-close per library convention; the paper
        does not state timing.
    (d) A4 risk controls: the paper says results are "robust to excessive
        risks" (likely risk controls); we do not replicate unspecified
        risk adjustments.
  - Validation: Paper claims "statistically and economically significant
    profits for some momentum strategies" (1996-04 -> 2023-09). No numeric
    targets published in the abstract. Our numbers: see WHERE TO FIND
    RESULTS.

ALGORITHM INTUITION:
  Country-level momentum: countries with strong recent equity performance
  keep outperforming, and laggards keep lagging. The mechanism is the
  standard momentum story applied to country indexes — slow diffusion of
  macro news, herding into outperforming markets, and business-cycle
  persistence. Using country ETFs (rather than country indexes) makes it
  tradable: the ETFs are liquid, shortable, and USD-denominated, so the
  long-short book is implementable without FX forwards or local-market
  access.

WHEN IT WORKS:
  Trending macro regimes where country dispersion is high and leadership
  rotates slowly (e.g. 2000s EM/commodity boom, sustained US
  outperformance 2010s): winners keep winning for multi-month stretches
  and the long-short spread compounds. Works best when the formation
  window matches the persistence horizon of the macro regime.

WHEN IT DOESN'T:
  Sharp global reversals (2008-2009, 2020): momentum crashes hit the
  long-short book from both sides as prior winners collapse and prior
  losers snap back. Low-dispersion regimes where all countries move
  together: the spread compresses and turnover costs dominate. The
  Du/Vojtko (2023) finding that country-ETF momentum weakened
  post-2008/2009 is directly relevant — see our etfmomrobust modes.

PAPER-UNIQUE ITEMS:
  - Pure country-ETF universe (15 developed-market iShares), not a
    multi-asset or sector universe.
  - Dollar-neutral long-short (top-3 / bottom-3) as the headline, not
    long-only.
  - 1996 start: one of the longest country-ETF momentum samples (the
    iShares country ETFs launched March 1996).

DRAWDOWN ANATOMY:
  - Worst: 12-month variant, -66.62% MaxDD (1997-04 -> 2026-10). The
    long-short book bled steadily post-2010 as country momentum decayed;
    no single crash episode — a grinding regime change, not an event.
    [observed] Lesson: the strategy's edge (if any) was a pre-2010
    phenomenon; running it through the 2010s-2020s destroys capital.

WHERE TO FIND RESULTS:
  - Sandbox file: research/sandbox/sandbox_strategy_countryetf.py
    (this file).
  - Data: repo panel data/taa_prices.csv (daily adjusted closes;
    1996-03-18 -> present for the 15-ETF universe).
  - Source numbers: none published numerically in the abstract; claim is
    "statistically and economically significant profits for some momentum
    strategies" (1996-04 -> 2023-09).
  - Our smoke run 2026-10-18:
      countryetf_mom6 paper-window (1996-10 -> 2023-09):
        CAGR -0.62% / Sharpe -0.03 / MaxDD -49.46%.
      countryetf_mom12 paper-window:
        CAGR -1.78% / Sharpe -0.18 / MaxDD -64.25%.
      Subperiod split (6-month variant):
        1996-2009: CAGR +1.91% / Sharpe 0.24 (weakly positive).
        2010-2023: CAGR -2.99% / Sharpe -0.42 (clearly negative).
    VERDICT: NEGATIVE. Full-sample returns are negative; the paper's
    significance claim does not replicate. The pre/post-2010 split
    confirms Du & Vojtko (2023): country-ETF momentum decayed after
    ~2009 and the decay dominates the full sample.
  - Paper map row: added only if/when promoted to strategy_countryetf.py.

  - Recalibration 2026-10-22: DOUBLE LAG found and fixed. The exec
    mapping stamped month-end weights on the NEXT trading day
    (idx[j0 + 1]) and then applied Bd.shift(1) -- T+2 in effect,
    contradicting the stated T+1 execution. Fixed: weights are stamped
    at the signal close idx[j0]; the single Bd.shift(1) is the only
    lag. Before -> after (standalone re-run 2026-10-22, CAGR / Sharpe /
    MaxDD): mom6 -0.82%/-0.06/-52.96% -> -1.05%/-0.09/-55.67%; mom12
    -1.71%/-0.18/-66.62% -> -1.58%/-0.16/-64.93%. Verdict unchanged:
    NEGATIVE.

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
REPO_ROOT = os.path.dirname(os.path.dirname(HERE))

# The 15 developed-market iShares country ETFs (paper universe).
UNIVERSE = ["EWA", "EWC", "EWD", "EWG", "EWH", "EWI", "EWJ", "EWK", "EWL", "EWN", "EWO", "EWP", "EWQ", "EWS", "EWU"]
N_LONG = 3  # top-3 winners long
N_SHORT = 3  # bottom-3 losers short
BORROW_RATE = 0.01  # 1%/yr short-borrow cost (our assumption)
COST = 0.001  # 0.1% per trade on turnover (our assumption)


def _load_panel() -> pd.DataFrame:
    """Daily closes for the 15-ETF universe from the repo price panel."""
    df = pd.read_csv(
        os.path.join(REPO_ROOT, "data", "taa_prices.csv"), usecols=["Date"] + UNIVERSE, parse_dates=["Date"]
    )
    df = df.set_index("Date").sort_index()
    df = df[~df.index.duplicated(keep="first")]
    df = df[df.index.dayofweek < 5]
    return df[UNIVERSE].replace(0, np.nan).ffill()


def _momentum_scores(me: pd.DataFrame, j: int, formation: int) -> pd.Series:
    """Total return over the formation window at month-end j."""
    if j - formation < 0:
        return pd.Series(np.nan, index=me.columns)
    tr = me.iloc[j] / me.iloc[j - formation] - 1.0
    return tr


def _signals(panel: pd.DataFrame, formation: int):
    """Monthly target weights (dollar-neutral long-short)."""
    me = panel.resample("ME").last()
    rows, sig_dates = [], []
    me_idx = me.index
    for k, t in enumerate(me_idx):
        score = _momentum_scores(me, k, formation)
        if score.isna().any():
            continue
        ranked = score.sort_values(ascending=False)
        longs = ranked.index[:N_LONG].tolist()
        shorts = ranked.index[-N_SHORT:].tolist()
        w = {c: 0.0 for c in UNIVERSE}
        for c in longs:
            w[c] = 0.5 / N_LONG
        for c in shorts:
            w[c] = -0.5 / N_SHORT
        rows.append(w)
        sig_dates.append(t)
    W = pd.DataFrame(rows, index=pd.DatetimeIndex(sig_dates))
    return W


# ============================================================
# COUNTRYETF MODE REGISTRY
# ============================================================
COUNTRYETF_MODE_REGISTRY = {
    "countryetf_mom6": {
        "label": "Chiao et al. (2024): 15 country ETFs, 6-month momentum, "
        "top-3 long / bottom-3 short, monthly rebalance",
        "formation": 6,
        "tickers": UNIVERSE,
        "citation": (
            "Chiao, Holzhauer, Lu, Wang & Yang (2024), 'Momentum Strategies "
            "on Country ETFs', Pennsylvania Economic Review. 15 developed-"
            "market iShares country ETFs, 1996-04 -> 2023-09. Claim: "
            "statistically and economically significant long-winner / "
            "short-loser profits. Labeled reconstruction (formation period "
            "not specified in abstract; 6-month variant)."
        ),
    },
    "countryetf_mom12": {
        "label": "Chiao et al. (2024): 15 country ETFs, 12-month momentum, "
        "top-3 long / bottom-3 short, monthly rebalance",
        "formation": 12,
        "tickers": UNIVERSE,
        "citation": ("Same as countryetf_mom6 with 12-month formation window."),
    },
}

MODE_REGISTRY = COUNTRYETF_MODE_REGISTRY


@dataclass
class CountryetfResults:
    B: pd.DataFrame
    X: pd.DataFrame
    equity: pd.Series


class Countryetf(Algo):
    """Chiao et al. (2024) country-ETF momentum, long-short."""

    def __init__(self, formation: int = 6, mode: str = "countryetf_mom6", **kwargs):
        super().__init__(min_history_days=formation * 31 + 10, **kwargs)
        self.formation = formation
        self.mode = mode

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "Countryetf":
        key = mode if mode in COUNTRYETF_MODE_REGISTRY else mode.lower()
        if key not in COUNTRYETF_MODE_REGISTRY:
            raise ValueError(f"Unknown countryetf mode: {mode}")
        cfg = COUNTRYETF_MODE_REGISTRY[key]
        kwargs.pop("mode", None)
        return Countryetf(formation=cfg["formation"], mode=key, **kwargs)

    def run(self, price_df: pd.DataFrame = None) -> CountryetfResults:
        panel = _load_panel()
        W = _signals(panel, self.formation)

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
        return CountryetfResults(B=Be, X=Xg, equity=equity)


__all__ = ["Countryetf", "COUNTRYETF_MODE_REGISTRY", "CountryetfResults", "MODE_REGISTRY"]


# ============================================================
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
        "Chiao et al. (2024): 15 country ETFs, 1996-04 -> 2023-09. "
        "Claim: significant long-winner/short-loser profits (no numeric "
        "target in abstract)."
    )
    print("Ours: repo adjusted closes, 1%/yr borrow, 0.1%/trade, T+1.")
    for _smoke_mode in COUNTRYETF_MODE_REGISTRY:
        _smoke_algo = Countryetf.from_registry(_smoke_mode)
        _res = _smoke_algo.run()
        _eq = _res.equity
        _c, _v, _s, _d, _a, _b = _stats(_eq)
        print(f"{_smoke_mode}: CAGR={_c:.2%} vol={_v:.2%} Sharpe={_s:.2f} MaxDD={_d:.2%} ({_a} -> {_b})")
        _pw = _eq[(_eq.index >= "1996-04-01") & (_eq.index <= "2023-09-30")]
        if len(_pw) > 252:
            _pw = _pw / _pw.iloc[0]
            _c2, _v2, _s2, _d2, _a2, _b2 = _stats(_pw)
            print(
                f"  paper-window slice: CAGR={_c2:.2%} vol={_v2:.2%} Sharpe={_s2:.2f} MaxDD={_d2:.2%} ({_a2} -> {_b2})"
            )
