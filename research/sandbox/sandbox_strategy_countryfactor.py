#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper: Adam Zaremba (2015), "Country Selection Strategies Based on
    Value, Size and Momentum", Investment Analysts Journal, 44, 171-198.
    (Won the 2015 IAJ best-article award.)
    Methodology details saved at
    docs/literature/zaremba_country_selection_2015_ABSTRACT.md
    (DOI Cloudflare-blocked; no direct PDF obtained).
  - Status: LABELED RECONSTRUCTION with DATA APPROXIMATIONS (see A1-A3).
  - What the paper claims:
    Across 78 countries (1999-2014), monthly quintile sorts: low
    capitalization, low valuation (E/P), and high momentum countries
    outperform. Effects stronger in small/medium markets. Recommended for
    strategic asset allocation.
  - What we implemented (on 15 developed country ETFs, 1996+):
    1. MOMENTUM (real data): 12-1 month total return on month-end closes.
    2. SIZE (APPROXIMATION A1): static country market-cap ranking. We do
       NOT have historical country-level market-cap data. We use a fixed
       ordering by approximate current market cap:
       large: EWJ (Japan), EWU (UK), EWG (Germany), EWQ (France);
       medium: EWC (Canada), EWA (Australia), EWL (Switzerland),
               EWN (Netherlands), EWI (Italy), EWP (Spain), EWH
               (Hong Kong), EWS (Singapore);
       small: EWD (Sweden), EWO (Austria), EWK (Belgium).
       This is a rough, static proxy — it ignores time variation in
       relative country size and the paper's 78-country breadth.
    3. VALUE (NOT IMPLEMENTED): we have no historical country-level E/P
       or valuation data. The value leg is omitted; modes are labeled
       accordingly.
    4. Multi-factor: z-score each available factor cross-sectionally,
       equal-weight the z-scores, long top-3 / short bottom-3,
       dollar-neutral, monthly rebalance, T+1.
    Costs: 0.1%/trade, 1%/yr borrow (our assumptions).
  - Our deviations / choices:
    (a) A1 size proxy as above (static, approximate).
    (b) A2 value omitted entirely (no data).
    (c) A3 15-ETF developed universe vs the paper's 78 countries
        (incl. emerging/frontier and discontinued indexes).
    (d) A4 top-3/bottom-3 vs paper quintiles.
  - CRITICAL CAVEAT: Zaremba's own later work (Zaremba & Konieczka, "Do
    quantitative country selection strategies really work?", Journal of
    Investment Strategies) found: "The country level value and momentum
    strategies work only under selected weighting schemes and are not
    very robust" and "all of the raw and abnormal returns become
    insignificant when we control for the capital market constraints."
    Our replication should be read against that self-rebuttal.
  - Validation: Our numbers: see WHERE TO FIND RESULTS.

ALGORITHM INTUITION:
  Country-level factor premia: small countries (less researched, less
  liquid, higher risk) and cheap countries (distressed, out of favor)
  earn higher returns; past winners persist. Combining them diversifies
  across independent return drivers. The paper's pitch is strategic:
  bake country factors into the asset-allocation step rather than
  treating country selection as an afterthought.

WHEN IT WORKS:
  When country dispersion is high and the size/value/momentum premia are
  simultaneously alive (e.g. early-2000s: small/cheap markets like Korea,
  Brazil, and momentum leaders compounded).

WHEN IT DOESN'T:
  Post-2010 country-momentum decay (confirmed in our countryetf and
  etfmomrobust runs) drags the momentum leg. The size proxy is static and
  cannot capture real shifts. Per Zaremba's own later work, the premia
  are fragile to weighting and capital-market constraints.

PAPER-UNIQUE ITEMS:
  - Country-level (not stock-level) value/size/momentum in one
    framework; 78-country breadth; strategic-allocation framing.
  - The 2015 IAJ best-article award signals peer recognition at the
    time — since partly walked back by the author.

DRAWDOWN ANATOMY:
  - Momentum-only: -68.67% MaxDD (1997-04 -> 2026-10). Grinding decay
    post-2010, same regime as countryetf/etfmomrobust. [observed]
  - Size-only (static proxy): -23.87% MaxDD; weakly positive
    (+0.71%/0.15) but economically trivial. [observed] Lesson: even the
    "best" leg is noise-level on this universe.

WHERE TO FIND RESULTS:
  - Sandbox file: research/sandbox/sandbox_strategy_countryfactor.py
    (this file).
  - Data: repo panel data/taa_prices.csv; size ranks are static (see A1).
  - Source numbers: qualitative (quintile spreads; no numeric targets
    extracted).
  - Our smoke run 2026-10-18:
      countryfactor_mom: CAGR -1.97% / Sharpe -0.21 / MaxDD -68.67%.
      countryfactor_momsize: CAGR -0.40% / Sharpe -0.02 / MaxDD -42.56%.
      countryfactor_size: CAGR +0.71% / Sharpe 0.15 / MaxDD -23.87%.
    VERDICT: NEGATIVE / NOT ROBUST. Momentum leg negative; size proxy
    trivially positive. Consistent with Zaremba's own later finding that
    country-level value/momentum "work only under selected weighting
    schemes and are not very robust."
  - Paper map row: added only if/when promoted.

  - Recalibration 2026-10-22: DOUBLE LAG found and fixed. The exec
    mapping stamped month-end weights on the NEXT trading day
    (idx[j0 + 1]) and then applied Bd.shift(1) -- T+2 in effect,
    contradicting the stated T+1 execution. Fixed: weights are stamped
    at the signal close idx[j0]; the single Bd.shift(1) is the only
    lag. Before -> after (standalone re-run 2026-10-22, CAGR / Sharpe /
    MaxDD): mom -1.97%/-0.21/-68.67% -> -1.85%/-0.20/-67.05%; momsize
    -0.40%/-0.02/-42.56% -> -0.31%/-0.01/-41.71%; size
    +0.70%/0.15/-23.87% -> +0.69%/0.14/-23.87%. Verdict unchanged:
    NEGATIVE / NOT ROBUST.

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

# A1: static approximate country size ranking (1=smallest). Labeled
# approximation — no historical country market-cap data available.
SIZE_RANK = {
    "EWD": 1,
    "EWO": 2,
    "EWK": 3,  # small
    "EWS": 4,
    "EWH": 5,
    "EWP": 6,
    "EWI": 7,
    "EWN": 8,
    "EWL": 9,
    "EWA": 10,
    "EWC": 11,  # medium
    "EWQ": 12,
    "EWG": 13,
    "EWU": 14,
    "EWJ": 15,  # large
}

N_LONG = 3
N_SHORT = 3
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


def _factor_scores(me, k, use_mom, use_size):
    """Cross-sectional z-scores for the selected factors at month k."""
    parts = []
    if use_mom and k - 12 >= 0:
        # 12-1 momentum: skip most recent month
        mom = me.iloc[k - 1] / me.iloc[k - 12] - 1.0
        mom = mom.dropna()
        if len(mom) >= 5:
            parts.append(("mom", (mom - mom.mean()) / mom.std(ddof=0)))
    if use_size:
        # small = high score -> invert rank
        size = pd.Series({c: -SIZE_RANK[c] for c in me.columns})
        size = size[me.columns]
        parts.append(("size", (size - size.mean()) / size.std(ddof=0)))
    if not parts:
        return None
    combo = sum(s for _, s in parts) / len(parts)
    return combo


def _signals(panel, use_mom, use_size):
    me = panel.resample("ME").last()
    rows, sig_dates = [], []
    for k, t in enumerate(me.index):
        # Require price data: at least 8 of 15 ETFs must have valid prices
        # (guards against the 1980-1996 period when country ETFs didn't exist)
        if me.iloc[k].notna().sum() < 8:
            continue
        combo = _factor_scores(me, k, use_mom, use_size)
        if combo is None or combo.isna().any():
            continue
        ranked = combo.sort_values(ascending=False)
        longs = ranked.index[:N_LONG].tolist()
        shorts = ranked.index[-N_SHORT:].tolist()
        w = {c: 0.0 for c in UNIVERSE}
        for c in longs:
            w[c] = 0.5 / N_LONG
        for c in shorts:
            w[c] = -0.5 / N_SHORT
        rows.append(w)
        sig_dates.append(t)
    return pd.DataFrame(rows, index=pd.DatetimeIndex(sig_dates))


COUNTRYFACTOR_MODE_REGISTRY = {
    "countryfactor_mom": {
        "label": "Zaremba (2015): country momentum only (12-1M), top-3/bottom-3 long-short",
        "use_mom": True,
        "use_size": False,
        "tickers": UNIVERSE,
        "citation": ("Zaremba (2015), IAJ. Momentum leg only; value omitted (no data), size omitted in this mode."),
    },
    "countryfactor_momsize": {
        "label": "Zaremba (2015): momentum + size (static proxy), combined z-score, top-3/bottom-3",
        "use_mom": True,
        "use_size": True,
        "tickers": UNIVERSE,
        "citation": (
            "Zaremba (2015), IAJ. Momentum (real) + size (static "
            "approximation A1). Value omitted — no historical country E/P."
        ),
    },
    "countryfactor_size": {
        "label": "Zaremba (2015): size only (static small-country proxy), long small / short large",
        "use_mom": False,
        "use_size": True,
        "tickers": UNIVERSE,
        "citation": ("Zaremba (2015), IAJ. Size leg only via static proxy A1."),
    },
}

MODE_REGISTRY = COUNTRYFACTOR_MODE_REGISTRY


@dataclass
class CountryfactorResults:
    B: pd.DataFrame
    X: pd.DataFrame
    equity: pd.Series


class Countryfactor(Algo):
    """Zaremba (2015) country factor selection (labeled reconstruction)."""

    def __init__(self, use_mom: bool = True, use_size: bool = True, mode: str = "countryfactor_momsize", **kwargs):
        super().__init__(min_history_days=400, **kwargs)
        self.use_mom = use_mom
        self.use_size = use_size
        self.mode = mode

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "Countryfactor":
        key = mode if mode in COUNTRYFACTOR_MODE_REGISTRY else mode.lower()
        if key not in COUNTRYFACTOR_MODE_REGISTRY:
            raise ValueError(f"Unknown countryfactor mode: {mode}")
        cfg = COUNTRYFACTOR_MODE_REGISTRY[key]
        kwargs.pop("mode", None)
        return Countryfactor(use_mom=cfg["use_mom"], use_size=cfg["use_size"], mode=key, **kwargs)

    def run(self, price_df: pd.DataFrame = None) -> CountryfactorResults:
        panel = _load_panel()
        W = _signals(panel, self.use_mom, self.use_size)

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
        return CountryfactorResults(B=Be, X=Xg, equity=equity)


__all__ = ["Countryfactor", "COUNTRYFACTOR_MODE_REGISTRY", "CountryfactorResults", "MODE_REGISTRY"]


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
        "Zaremba (2015): country value/size/momentum. Value omitted (no "
        "data); size is a static proxy (A1). Caveat: author's later work "
        "finds these premia not robust."
    )
    for _smoke_mode in COUNTRYFACTOR_MODE_REGISTRY:
        _algo = Countryfactor.from_registry(_smoke_mode)
        _res = _algo.run()
        _eq = _res.equity
        _c, _v, _s, _d, _a, _b = _stats(_eq)
        print(f"{_smoke_mode}: CAGR={_c:.2%} vol={_v:.2%} Sharpe={_s:.2f} MaxDD={_d:.2%} ({_a} -> {_b})")
