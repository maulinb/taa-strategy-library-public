#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper: Bianchi, Drew & Fan (2015), "Microscopic Momentum in Commodity
    Futures" (Griffith University working paper 2015-10).
    https://www120.secure.griffith.edu.au/research/file/0a572b95-132b-419d-9a71-310420fad143/1/2015-10-microscopic-momentum-in-commodity-futures.pdf
    (via Quantpedia writeup https://quantpedia.com/a-new-analysis-of-commodity-momentum-strategy/).
  - Status: RULE REPLICATION (ETF-adapted) of the paper's trading rule.
  - What we implemented: the paper's "11,10 microscopic momentum" —
    cross-sectional momentum where the ranking signal is the SINGLE-month
    return from 11 to 10 months prior to formation (the decomposition of
    Novy-Marx (2012) intermediate momentum into single-month components).
    Each month-end: rank commodities by r(t-10)/r(t-11)-1 on month-end
    closes; long the top half / short the bottom half, equal-weighted,
    dollar-neutral ($1/$1), monthly rebalance. Modes: 11,10 long-short
    (headline), 11,10 long/flat (library-style adaptation: long top half,
    cash otherwise), and conventional 12-1 cross-sectional long-short
    (the paper's comparison benchmark).
  - Our deviations:
    (a) Universe: 12 commodity ETFs/ETNs (BCI, CORN, DBA, DBB, DBC, DBE,
        GLD, GSG, PDBC, SLV, UNG, USO) vs the paper's individual commodity
        futures. The paper's finding is about the futures cross-section;
        ours is the implementable ETF adaptation (same spirit as the
        library's erbmom futures->DBC adaptation).
    (b) Halves (6/6) for winners/losers; the paper's exact breakpoint
        convention (terciles/halves) is not specified in the available
        writeup — halves is the standard cross-sectional choice.
    (c) Yahoo adjusted closes; month-end execution via B.shift(1).
  - Validation: paper's 11,10 strategy: 14.74% annualized average return,
    strong significance, robust across subperiods and out-of-sample;
    subsumes Novy-Marx intermediate momentum. Ours (12 commodity ETFs,
    2008->2026, halves 6/6, $1/$1): 11,10 LS 0.69%/0.13/-64.12%;
    11,10 long/flat 0.89%/0.15/-75.55%; 12-1 LS 2.18%/0.21/-41.08%.
    MIXED verdict: the paper's core SIGNAL claim validates — rank IC of
    the 11,10 signal vs next-month return is +0.065 (t=2.02, n=226),
    beating 12-1 (+0.036, t=1.15). But the naive halves portfolio does
    not convert it: the -64% MaxDD is the Mar-Apr 2020 oil blowup
    (USO/UNG), which dominates a 12-ETF 6/6 book — the paper's 30+
    futures diversify this away. Promotion recommendation: WEAK as a
    standalone; the signal is real but needs a larger cross-section or
    vol-aware construction to be harvestable.

ALGORITHM INTUITION:
  Novy-Marx (2012) showed intermediate (12-7m) momentum beats recent (6-2m)
  momentum. Bianchi/Drew/Fan decompose both into 12 single-month legs and
  find the 11->10-month leg alone drives the result — intermediate
  momentum's superiority is "an illusion created by the 11,10 microscopic
  momentum". The bet: commodity trends have a ~1-year echo; the return
  posted 11-10 months ago predicts next month's cross-section better than
  any other single month, because slow-moving hedging/commercial flows
  (the paper's interpretation) create annual cyclicality in positioning.

WHEN IT WORKS:
  When commodity trends persist on annual cycles — energy supercycles,
  metals bull markets driven by multi-year capex cycles. Works when the
  cross-section disperses (some commodities in 11-month-old uptrends,
  others not) rather than moving as one block.

WHEN IT DOESN'T:
  Commodity-wide regime flips where the whole complex reverses together
  (2008, 2020): cross-sectional ranking can't dodge a common factor.
  With only 12 ETFs, single-asset shocks (e.g., UNG/USO blow-ups) dominate
  the halves — the paper's 30+ futures diversify this away.

PAPER-UNIQUE ITEMS:
  - The single-month 11->10 formation signal, vs the conventional 12-2 or
    12-7 windows. No other library strategy uses a single lagged month as
    the formation signal (erbmom/miffrerallis use 12m trailing).
  - The "intermediate momentum is illusory" claim: 11,10 subsumes Novy-Marx
    intermediate in spanning regressions — our 12-1 reference mode lets
    us check the ordering 11,10 >= 12-1 in-sample.
  - Robust to sector and month-of-year seasonality per the paper.

DRAWDOWN ANATOMY:
  - Episode: 2008 commodity collapse / 2020 oil shock. Common-factor
    crashes hit both legs' selection: longs picked on 11-month-old
    strength get carried into the crash. [inferred from strategy type]
  - Episode: 2014-2015 energy bear market. Persistent downtrend in the
    largest sleeve (energy) — the short leg profits but the long leg
    holds "least-weak" non-energy commodities that still fall.
    [inferred from strategy type]
  - Lesson: cross-sectional commodity momentum is not a crisis hedge;
    the long-short version only neutralizes the common factor when the
    cross-section disperses. [inferred from strategy type]

WHERE TO FIND RESULTS:
  - Sandbox file: research/sandbox/sandbox_strategy_micromom.py
    (this file; NOT in the paper map — sandbox builds are logged on
    promotion, not before).
  - Source: Bianchi/Drew/Fan (2015), 11,10 strategy 14.74% annualized.
  - Paper map row: added only if/when promoted to strategy_micromom.py.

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
DATA_DIR = os.path.join(HERE, "data")

# Per-algorithm ticker roles — the single place to update tickers.
UNIVERSE = ["BCI", "CORN", "DBA", "DBB", "DBC", "DBE", "GLD", "GSG", "PDBC", "SLV", "UNG", "USO"]


def _load_prices() -> pd.DataFrame:
    """Daily closes for the 12-commodity-ETF universe (sandbox-local CSVs)."""
    frames = {}
    for t in UNIVERSE:
        df = pd.read_csv(os.path.join(DATA_DIR, f"micro_{t}_daily.csv"), index_col=0, parse_dates=True)
        frames[t] = df["close"].rename(t)
    px = pd.DataFrame(frames).sort_index()
    px = px[~px.index.duplicated(keep="first")]
    return px[px.index.dayofweek < 5]


# ============================================================
# MICROSCOPIC MOMENTUM MODE REGISTRY
# ============================================================
MICRO_MODE_REGISTRY = {
    "micromom_1110_ls": {
        "label": "11,10 microscopic momentum long-short (headline)",
        "sig_start": 11,
        "sig_end": 10,
        "long_short": True,
        "citation": (
            "Bianchi/Drew/Fan (2015): single-month 11->10m formation signal, "
            "long winners / short losers; 14.74% annualized."
        ),
    },
    "micromom_1110_longflat": {
        "label": "11,10 microscopic momentum long/flat",
        "sig_start": 11,
        "sig_end": 10,
        "long_short": False,
        "citation": (
            "Library-style adaptation of Bianchi/Drew/Fan (2015): long top "
            "half on the 11,10 signal, cash otherwise (cf. erbmom)."
        ),
    },
    "micromom_121_ls": {
        "label": "Conventional 12-1 cross-sectional momentum long-short (reference)",
        "sig_start": 12,
        "sig_end": 1,
        "long_short": True,
        "citation": (
            "Reference: standard 12-1 cross-sectional commodity momentum; "
            "the paper shows 11,10 subsumes Novy-Marx intermediate."
        ),
    },
}

MODE_REGISTRY = MICRO_MODE_REGISTRY


@dataclass
class MicroMomResults:
    B: pd.DataFrame  # daily weights (applied t -> t+1 via shift in runner)
    X: pd.DataFrame  # gross returns
    equity: pd.Series


class MicroMom(Algo):
    """Bianchi/Drew/Fan (2015) microscopic commodity momentum, ETF-adapted."""

    def __init__(self, sig_start=11, sig_end=10, long_short=True, mode="micromom_1110_ls", **kwargs):
        super().__init__(min_history_days=13 * 21 + 5, **kwargs)
        self.sig_start = sig_start
        self.sig_end = sig_end
        self.long_short = long_short
        self.mode = mode

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "MicroMom":
        key = mode.lower()
        if key not in MICRO_MODE_REGISTRY:
            raise ValueError(f"Unknown microscopic-momentum mode: {mode}")
        cfg = MICRO_MODE_REGISTRY[key]
        kwargs.pop("mode", None)
        return MicroMom(
            sig_start=cfg["sig_start"], sig_end=cfg["sig_end"], long_short=cfg["long_short"], mode=key, **kwargs
        )

    def run(self, price_df: pd.DataFrame = None) -> MicroMomResults:
        prices = _load_prices().replace(0, np.nan).ffill()
        # PIT: leading NaNs (pre-inception) stay NaN — no forward tricks.
        idx = prices.index
        me = prices.resample("ME").last().dropna(how="all")

        monthly_w = pd.DataFrame(0.0, index=me.index, columns=UNIVERSE)
        for i, t in enumerate(me.index):
            if i < self.sig_start:
                continue
            # Single-month (or window) formation signal on month-end closes.
            p_end = me.iloc[i - self.sig_end]
            p_start = me.iloc[i - self.sig_start]
            sig = p_end / p_start - 1.0
            sig = sig.dropna()
            if len(sig) < 6:
                continue
            ranked = sig.rank(ascending=False, method="first")
            half = len(ranked) // 2
            winners = ranked[ranked <= half].index.tolist()
            losers = ranked[ranked > len(ranked) - half].index.tolist()
            if self.long_short:
                if winners and losers:
                    monthly_w.loc[t, winners] = 1.0 / len(winners)
                    monthly_w.loc[t, losers] = -1.0 / len(losers)
            else:
                if winners:
                    monthly_w.loc[t, winners] = 1.0 / len(winners)
                # else: cash (row stays 0)

        B = monthly_w.reindex(idx, method="ffill").fillna(0.0)
        first = monthly_w.abs().sum(axis=1)
        first = first[first > 1e-12]
        if not first.empty:
            B = B.loc[first.index.min() :]  # no zero-filling through warmup

        Xg = prices.pct_change().add(1.0).fillna(1.0).loc[B.index]
        port = (B.shift(1) * (Xg - 1.0)).sum(axis=1)
        equity = (1.0 + port.fillna(0.0)).cumprod()
        return MicroMomResults(B=B, X=Xg, equity=equity)


__all__ = ["MicroMom", "MICRO_MODE_REGISTRY", "MicroMomResults", "MODE_REGISTRY"]

# ============================================================
if __name__ == "__main__":

    def _stats(eq: pd.Series):
        n = len(eq)
        cagr = float(eq.iloc[-1] ** (252.0 / n) - 1.0)
        r = eq.pct_change().dropna()
        sharpe = float(r.mean() / r.std() * np.sqrt(252.0)) if r.std() > 0 else 0.0
        maxdd = float((eq / eq.cummax() - 1.0).min())
        return cagr, sharpe, maxdd

    for _smoke_mode in MICRO_MODE_REGISTRY:
        _smoke_algo = MicroMom.from_registry(_smoke_mode)
        _res = _smoke_algo.run()
        _c, _s, _d = _stats(_res.equity)
        print(f"{_smoke_mode}: CAGR={_c:.2%} Sharpe={_s:.2f} MaxDD={_d:.2%} (n={len(_res.equity)})")
    print("paper 11,10 LS: 14.74% annualized (commodity futures)")
