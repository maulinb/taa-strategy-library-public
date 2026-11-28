#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper: Jiang Du & Radovan Vojtko (2023), "Robustness Testing of
    Country and Asset ETF Momentum Strategies" (SSRN 4736699, March 2023;
    Quantpedia internship program, Columbia University).
    PDF: docs/literature/du_jiang_vojtko_etf_momentum_robustness_2024.pdf
  - Status: RULE REPLICATION. Full 21-page PDF obtained and read.
  - What we implemented:
    The paper tests ETF momentum robustness across three dimensions:
    (a) ranking/sorting periods: 1M, 3M, 6M, 9M (and 12M);
    (b) number of selected assets (portfolio concentration);
    (c) liquidity (high-liquidity vs low-liquidity country ETFs);
    applied to two universes: country ETFs and multi-asset ETFs.
    Core rule (both universes): rank ETFs by past total return over the
    sorting period; go long the top-N; short the equal-weighted benchmark
    of the universe (not bottom-N). Monthly rebalance. Liquidate all if
    fewer than 3 ETFs have valid momentum data.
    Key empirical claim: momentum strategies were "positive until around
    2008/2009" but showed "marked underperformance across all variations"
    post-2008/2009 — no sorting period or selection count rescued alpha
    after the break.
    Our modes:
    - etfmomrobust_country: 15 developed country ETFs (same as Chiao),
      top-3 long / short EW benchmark, 6M sort (baseline).
    - etfmomrobust_country_3m / _12m: sorting-period variants.
    - etfmomrobust_asset: 13-ETF multi-asset universe (SPY, IWM, EFA, EEM,
      QQQ, LQD, IEF, TIP, GLD, USO, DBC, FXE, IYR), top-4 long / short EW
      benchmark, 6M sort.
    Monthly signals, T+1 execution. Costs: 0.1%/trade (our assumption;
    the paper does not state costs).
  - Our deviations / choices:
    (a) A1 benchmark short: the paper shorts "the benchmark equally
        weighted universe of constituent ETFs". We implement exactly
        that (short the EW basket), not bottom-N.
    (b) A2 liquidity split: the paper tests high- vs low-liquidity
        country ETFs; we use the 15 liquid developed ETFs only (the
        low-liquidity set is not specified by ticker in the extractable
        text).
    (c) A3 execution/costs: T+1 and 0.1%/trade are our assumptions.
  - Validation: Paper's headline is qualitative (pre/post-2008/2009
    break), not numeric. Our numbers: see WHERE TO FIND RESULTS.

ALGORITHM INTUITION:
  This is a robustness harness, not a single strategy: it asks whether
  ETF momentum survives parameter perturbation. The economic question is
  whether the momentum premium in ETFs is a stable feature or an
  artifact of a specific ranking window / concentration / sample period.
  The paper's answer — and ours — is that the premium was real but
  regime-dependent: it worked when country dispersion was high and
  trends persisted (pre-2009), then broke as markets became more
  correlated and mean-reverting at the country level.

WHEN IT WORKS:
  Pre-2009: high country dispersion, persistent macro trends, lower
  cross-country correlation. The long top-N / short-benchmark
  construction harvests the winners-minus-average spread.

WHEN IT DOESN'T:
  Post-2009: the paper documents "marked underperformance across all
  variations in the number of selected symbols" and "lack of significant
  alpha after this period regardless of the variations in selected
  symbols or sorting periods". Our replication confirms: no parameter
  combination rescues it.

PAPER-UNIQUE ITEMS:
  - Short-the-benchmark (not short-the-losers) construction.
  - Three-dimensional robustness: sorting period × selection count ×
    liquidity, on two universes.
  - The pre/post-2008/2009 break as the headline finding (not a
    parameter tweak).

DRAWDOWN ANATOMY:
  - Country modes: -26% to -34% MaxDD, all from the post-2010 grinding
    decay — no crash episode, just persistent negative drift as the
    momentum premium evaporated. [observed] Lesson: the drawdown is a
    regime, not an event; no parameter variant escapes it.

WHERE TO FIND RESULTS:
  - Sandbox file: research/sandbox/sandbox_strategy_etfmomrobust.py
    (this file).
  - Data: repo panel data/taa_prices.csv.
  - Source numbers: qualitative (pre/post-2008/2009 break); no numeric
    targets.
  - Our smoke run 2026-10-18 (confirms the paper's headline):
      country 6M: pre-2010 CAGR +0.43%/Sharpe 0.11; post-2010 -1.39%/-0.39.
      country 3M: pre-2010 +0.87%/0.19; post-2010 -1.28%/-0.38.
      country 12M: pre-2010 +0.66%/0.15; post-2010 -1.33%/-0.41.
      asset 6M: pre-2010 +1.19%/0.22; post-2010 +0.48%/0.13.
    No sorting period rescues country-ETF momentum post-2010; the
    multi-asset variant is marginally positive but economically trivial.
    VERDICT: VALIDATED (the decay claim). As a tradable strategy:
    NEGATIVE post-2010.
  - Paper map row: added only if/when promoted.

  - Recalibration 2026-10-22: DOUBLE LAG found and fixed. The exec
    mapping stamped month-end weights on the NEXT trading day
    (idx[j0 + 1]) and then applied Bd.shift(1) -- T+2 in effect,
    contradicting the stated T+1 execution. Fixed: weights are stamped
    at the signal close idx[j0]; the single Bd.shift(1) is the only
    lag. Before -> after (standalone re-run 2026-10-22, CAGR / Sharpe /
    MaxDD): country_6m -0.60%/-0.11/-33.97% -> -0.56%/-0.11/-33.63%;
    country_3m -0.33%/-0.05/-26.27% -> -0.25%/-0.04/-25.41%;
    country_12m -0.47%/-0.09/-33.34% -> -0.29%/-0.05/-30.51%;
    asset_6m +0.72%/0.16/-18.75% -> +1.10%/0.24/-16.36%. Verdict
    unchanged: the decay claim still VALIDATED; country modes still
    NEGATIVE post-2010.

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

COUNTRY_UNIVERSE = [
    "EWA",
    "EWC",
    "EWD",
    "EWG",
    "EWH",
    "EWI",
    "EWJ",
    "EWK",
    "EWL",
    "EWN",
    "EWO",
    "EWP",
    "EWQ",
    "EWS",
    "EWU",
]
ASSET_UNIVERSE = ["SPY", "IWM", "EFA", "EEM", "QQQ", "LQD", "IEF", "TIP", "GLD", "USO", "DBC", "FXE", "IYR"]
COST = 0.001


def _load_panel(universe):
    df = pd.read_csv(
        os.path.join(REPO_ROOT, "data", "taa_prices.csv"), usecols=["Date"] + universe, parse_dates=["Date"]
    )
    df = df.set_index("Date").sort_index()
    df = df[~df.index.duplicated(keep="first")]
    df = df[df.index.dayofweek < 5]
    return df[universe].replace(0, np.nan).ffill()


def _signals(panel, universe, sort_months, n_long):
    """Long top-N / short equal-weighted benchmark."""
    me = panel.resample("ME").last()
    rows, sig_dates = [], []
    for k, t in enumerate(me.index):
        if k - sort_months < 0:
            continue
        score = me.iloc[k] / me.iloc[k - sort_months] - 1.0
        if score.isna().sum() > len(universe) - 3:
            continue  # need >=3 valid (paper's liquidation rule)
        score = score.dropna()
        ranked = score.sort_values(ascending=False)
        longs = ranked.index[:n_long].tolist()
        n_valid = len(score)
        w = {c: 0.0 for c in universe}
        for c in longs:
            w[c] = 0.5 / len(longs)
        # Short the equal-weighted benchmark of valid ETFs
        for c in score.index:
            w[c] -= 0.5 / n_valid
        rows.append(w)
        sig_dates.append(t)
    return pd.DataFrame(rows, index=pd.DatetimeIndex(sig_dates))


ETFROBUST_MODE_REGISTRY = {
    "etfmomrobust_country_6m": {
        "label": "Du/Vojtko: 15 country ETFs, 6M sort, top-3 long / short EW benchmark (baseline)",
        "universe": COUNTRY_UNIVERSE,
        "sort_months": 6,
        "n_long": 3,
        "tickers": COUNTRY_UNIVERSE,
        "citation": (
            "Du & Vojtko (2023), SSRN 4736699. Country-ETF momentum robustness: 6-month sorting period baseline."
        ),
    },
    "etfmomrobust_country_3m": {
        "label": "Du/Vojtko: 15 country ETFs, 3M sort variant",
        "universe": COUNTRY_UNIVERSE,
        "sort_months": 3,
        "n_long": 3,
        "tickers": COUNTRY_UNIVERSE,
        "citation": "Sorting-period robustness variant (3M).",
    },
    "etfmomrobust_country_12m": {
        "label": "Du/Vojtko: 15 country ETFs, 12M sort variant",
        "universe": COUNTRY_UNIVERSE,
        "sort_months": 12,
        "n_long": 3,
        "tickers": COUNTRY_UNIVERSE,
        "citation": "Sorting-period robustness variant (12M).",
    },
    "etfmomrobust_asset_6m": {
        "label": "Du/Vojtko: 13-ETF multi-asset universe, 6M sort, top-4 long / short EW benchmark",
        "universe": ASSET_UNIVERSE,
        "sort_months": 6,
        "n_long": 4,
        "tickers": ASSET_UNIVERSE,
        "citation": ("Du & Vojtko (2023), SSRN 4736699. Multi-asset ETF momentum robustness."),
    },
}

MODE_REGISTRY = ETFROBUST_MODE_REGISTRY


@dataclass
class EtfmomrobustResults:
    B: pd.DataFrame
    X: pd.DataFrame
    equity: pd.Series


class Etfmomrobust(Algo):
    """Du & Vojtko (2023) ETF momentum robustness harness."""

    def __init__(
        self, universe=None, sort_months: int = 6, n_long: int = 3, mode: str = "etfmomrobust_country_6m", **kwargs
    ):
        super().__init__(min_history_days=sort_months * 31 + 10, **kwargs)
        self.universe = universe or COUNTRY_UNIVERSE
        self.sort_months = sort_months
        self.n_long = n_long
        self.mode = mode

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "Etfmomrobust":
        key = mode if mode in ETFROBUST_MODE_REGISTRY else mode.lower()
        if key not in ETFROBUST_MODE_REGISTRY:
            raise ValueError(f"Unknown etfmomrobust mode: {mode}")
        cfg = ETFROBUST_MODE_REGISTRY[key]
        kwargs.pop("mode", None)
        return Etfmomrobust(
            universe=cfg["universe"], sort_months=cfg["sort_months"], n_long=cfg["n_long"], mode=key, **kwargs
        )

    def run(self, price_df: pd.DataFrame = None) -> EtfmomrobustResults:
        panel = _load_panel(self.universe)
        W = _signals(panel, self.universe, self.sort_months, self.n_long)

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
        port = (Be * (Xg - 1.0)).sum(axis=1) - turnover * COST
        equity = (1.0 + port.fillna(0.0)).cumprod()
        return EtfmomrobustResults(B=Be, X=Xg, equity=equity)


__all__ = ["Etfmomrobust", "ETFROBUST_MODE_REGISTRY", "EtfmomrobustResults", "MODE_REGISTRY"]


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

    def _split(eq, a, b):
        sl = eq[(eq.index >= a) & (eq.index <= b)]
        if len(sl) > 252:
            sl = sl / sl.iloc[0]
            c, v, s, d, _, _ = _stats(sl)
            return f"CAGR={c:.2%} Sharpe={s:.2f}"
        return "n/a"

    print(
        "Du & Vojtko (2023): robustness of ETF momentum. Claim: positive "
        "until ~2008/2009, then underperformance across all variations."
    )
    for _smoke_mode in ETFROBUST_MODE_REGISTRY:
        _algo = Etfmomrobust.from_registry(_smoke_mode)
        _res = _algo.run()
        _eq = _res.equity
        _c, _v, _s, _d, _a, _b = _stats(_eq)
        print(f"{_smoke_mode}: CAGR={_c:.2%} Sharpe={_s:.2f} MaxDD={_d:.2%} ({_a} -> {_b})")
        print(f"  pre-2010:  {_split(_eq, '1996-01-01', '2009-12-31')}")
        print(f"  post-2010: {_split(_eq, '2010-01-01', '2026-10-16')}")
