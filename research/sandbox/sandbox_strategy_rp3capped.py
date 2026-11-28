#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper/site: Beyond Passive (2026), "Long Volatility Is the Wrong
    Hedge for a Risk-Parity Portfolio"
  - URL: https://beyondpassive.substack.com/p/long-volatility-is-the-wrong-hedge
  - Status: cap experiment on OUR rp3 — NOT a replication of the
    author's claim (see VERIFICATION below)
  - What we implemented: root strategy_rp3.py's RP3 Trend-Tilted Core
    (SPY/TLT/GLD inv-60d-vol risk-parity core, per-asset trend tilt
    w*(0.5+0.5*signal), remainder in BIL, monthly) PLUS the article's
    exposure cap applied literally: total exposure <= 1.5x capital,
    single-ETF exposure <= 0.7x, at the article's 8% vol target.
  - Our deviations: none to the rp3 core; the cap is applied as
    stated. The cap CANNOT be a replication of the author's
    14.3% -> 12.4% drawdown claim because our rp3 is not the
    author's base (see VERIFICATION).
  - Validation: capped == uncapped on every month, both modes
    (2008-06-02 -> 2026-10-27 riskadj; 2008-03-03 -> 2026-10-27
    smaband): the cap never binds on our unlevered rp3, so
    CAGR/Sharpe/MaxDD are identical to root rp3 on the same window.
    riskadj 7.31%/1.02/-12.51%; smaband 7.52%/0.93/-14.28%.

Created on Oct 27 2026

@author: maulin

RP3 CAPPED — Beyond Passive exposure cap applied to OUR RP3
------------------------------------------------------------
Sandbox cap experiment, NOT a standalone strategy and NOT a
replication of the author's 14.3% -> 12.4% claim.

VERIFICATION (Oct 27, 2026 — read the article in full first):
  1. The article's base portfolio — the author's "poor man's trend"
     portfolio — follows FIVE rules that are IMAGE-ONLY in the
     article (an embedded PNG; no readable text). The readable text
     confirms only: SPY/TLT/GLD risk parity + trend tilt, an 8%
     vol target ("Rule three scales up after calm spells"), daily
     check with full rebalance only when an ETF drifts >20% from
     target or portfolio vol >0.5pp from 8% (~70x/yr), cash earns
     Fed funds, borrowing costs Fed funds + 1.5%, 2 bp/trade,
     signals from the close before the trade. The trend-signal
     definition and the vol-targeting implementation are NOT in
     the readable text. The base's published numbers: 10.1% CAGR /
     14.3% MaxDD / 1.24 Sharpe since 1970; on ETF prices since
     2004: 7.5% / 14.3% / 0.94.
  2. Root strategy_rp3.py does NOT match that base. The decisive
     difference: the author's base is LEVERED by its 8% vol target
     — it held MORE than its capital on 35% of days since 2004
     (2.27x at the start of the week of 24 Feb 2020; above 1.5x
     on 8% of days). Our rp3 has NO vol-targeting layer and is
     UNLEVERED: weights sum to <= 1.0 with the remainder parked
     in BIL. Root strategy_riskparitytf.py matches even less
     (different universe, no vol targeting, unlevered, 10m SMA
     gate instead of a tilt).
  3. Therefore the author's 14.3% -> 12.4% drawdown claim CANNOT
     be replicated from our rp3, and this file does not claim to.
     Revisit only if the base's five rules are published in text.

THE CAP, AS STATED, AND HOW IT IS INTERPRETED HERE:
  Article: "at the 8% target, never more than 1.5 times capital in
  total and never more than 0.7 in one ETF", scaled with the target
  ("At 6% that is 1.12 times, at 10% 1.88 times"). I.e.
  total_cap = 1.5 * (target_vol / 8%), per_etf_cap = 0.7 *
  (target_vol / 8%). Our rp3 has NO vol target, so the literal
  reading used here sets target_vol = 8% (the author's stated
  target): caps 1.5x total / 0.7x per ETF. Sensitivity: rp3's
  realised portfolio vol is 7.18% (riskadj) / 8.05% (smaband);
  scaling the caps to realised vol gives 1.35x/0.63x and
  1.51x/0.70x — still never binding (max single-ETF weight
  0.5566 < 0.63; max total 1.0 < 1.35). The finding is robust
  to the interpretation: on an unlevered base the cap has
  nothing to bite on.

MEASURED RESULT (this file's __main__ smoke test, yfinance
through 2026-10-27):
  - riskadj:  max total exposure 1.0000, max single-ETF 0.5566
    (Nov 2008, TLT) — total cap bound in 0/222 months, per-ETF
    cap bound in 0/222 months. Capped == uncapped:
    7.31% / 1.02 / -12.51%.
  - smaband: max total exposure 1.0000, max single-ETF 0.5566 —
    total cap bound in 0/84 active months, per-ETF cap bound in
    0/84. Capped == uncapped: 7.52% / 0.93 / -14.28%.
  Verdict: honest NEGATIVE as a cap experiment — the cap is a
  no-op on our rp3. The author's cap only matters on a LEVERED
  vol-targeted base, which we do not have in text form.

CITATIONS:
  - Beyond Passive, "Long Volatility Is the Wrong Hedge for a
    Risk-Parity Portfolio" (2026-10-24):
    https://beyondpassive.substack.com/p/long-volatility-is-the-wrong-hedge
  - Root base: strategy_rp3.py (BestFolio RP3 Trend-Tilted Core,
    adapted reconstruction; exact trend formula withheld).

ALGORITHM INTUITION:
  Identical to root rp3: allocate by risk contribution (inverse
  trailing vol), tilt each sleeve by its own trend. The cap adds
  one idea from the article: leverage taken on in calm markets is
  what breaks a vol-targeted risk-parity book, so limit exposure
  in proportion to the risk target. On our unlevered rp3 that
  limit never engages — the experiment measures exactly that.

WHEN IT WORKS:
  The cap works when the base is levered: it clips the extremes
  the author shows (exposure >1.5x on 8% of days, 27% of worst
  days) and, per the article, cuts the worst drawdown 14.3% ->
  12.4% for ~0.1pp/yr on the author's base. On our rp3 it
  works trivially — it changes nothing, because exposure never
  reaches the cap.

WHEN IT DOESN'T:
  The cap does nothing for drawdowns that arrive unlevered: the
  article itself notes it does not help the worst week (9-13 Mar
  2020, began at 1.3x) or the Aug 2020-Oct 2022 slide (bonds and
  gold fell together at 0.68x), and from 1990-2004 it did
  slightly worse than no cap. On our rp3 it does nothing at all,
  ever — there is no leverage for it to restrain.

PAPER-UNIQUE ITEMS:
  - Cap: total <= 1.5x, single ETF <= 0.7x, both scaled linearly
    with target vol / 8% (article's scaling rule).
  - Cap application order: per-ETF clip first, then proportional
    scale-down of the core to the total cap; the freed weight goes
    to BIL (never to the other ETFs).
  - This file inherits every rp3 assumption (A1-A5 in
    strategy_rp3.py): 60d vol lookback assumed, exact trend
    formula withheld/adapted, real-ETF window only.
  - Replication status: cap experiment on our rp3, NOT a
    replication of the author's claim.

DRAWDOWN ANATOMY:
  - Episode: inherited from rp3 (see strategy_rp3.py) — the cap
    changes no drawdown on our base because it never binds.
    The author's capped-base drawdown episodes (2018 most
    improved per the article) are NOT reproduced here: our base
    never levered into them.
    [observed on our rp3: cap binds 0 months in both modes]

WHERE TO FIND RESULTS:
  - Paper map: NOT added (sandbox cap experiment; no root change,
    no promotion — see research/sandbox/REJECTED.md row for the
    Beyond Passive cap experiment, 2026-10-27).
  - Full library run: n/a — sandbox file, invisible to the runner.
  - Strategy-specific: this file's __main__ smoke test output
    (capped vs uncapped, both modes, same window) and
    docs/specs/rp3capped.md.
  - Plots: none.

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
import sys

import numpy as np
import pandas as pd
import yfinance as yf

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from algo import Algo  # noqa: E402,F401  (imported for style parity)
from result import AlgoResult  # noqa: E402,F401
from strategy_rp3 import RP3_MODE_REGISTRY, RP3TrendTilted  # noqa: E402

# Data sources: identical to root rp3 (tools/gen_data_sources.py,
# Oct 15 2026; AGENT_PROCEDURES §8.11).
DATA_SOURCES = {
    "yahoo": ["BIL", "GLD", "SPY", "TLT"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# RP3-CAPPED MODE REGISTRY
# ============================================================
# Same two rp3 trend modes, same tickers; only the exposure cap
# differs. Each registry entry references this via "tickers".
RP3CAPPED_MODE_REGISTRY = {
    "rp3capped_riskadj": {
        "label": "RP3 Trend-Tilted Core + Beyond Passive exposure cap (risk-adjusted momentum)",
        "trend": "riskadj",
        "base_mode": "rp3_riskadj",
        "citation": (
            "Beyond Passive (2026-10-24): total <= 1.5x, single ETF <= 0.7x "
            "at 8% target vol, applied to root rp3 core; cap never binds"
        ),
        "tickers": RP3_MODE_REGISTRY["rp3_riskadj"]["tickers"],
    },
    "rp3capped_smaband": {
        "label": "RP3 Trend-Tilted Core + Beyond Passive exposure cap (10m SMA band)",
        "trend": "smaband",
        "base_mode": "rp3_smaband",
        "citation": (
            "Beyond Passive (2026-10-24): total <= 1.5x, single ETF <= 0.7x "
            "at 8% target vol, applied to root rp3 core; cap never binds"
        ),
        "tickers": RP3_MODE_REGISTRY["rp3_smaband"]["tickers"],
    },
}


# ============================================================
# RP3 CAPPED
# ============================================================
class RP3Capped(RP3TrendTilted):
    """Root RP3TrendTilted plus the Beyond Passive exposure cap.

    Cap (article, at 8% target vol): total exposure <= 1.5x capital,
    single-ETF exposure <= 0.7x, both scaled linearly with
    target_vol / 8%. Applied per month after the rp3 tilt:
    per-ETF clip first, then proportional scale-down of the core
    to the total cap; freed weight goes to BIL.
    """

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "RP3Capped":
        key = mode.lower()
        if key not in RP3CAPPED_MODE_REGISTRY:
            raise ValueError(f"Unknown RP3Capped registry mode: {mode}")
        cfg = RP3CAPPED_MODE_REGISTRY[key].copy()
        return RP3Capped(
            trend=kwargs.pop("trend", cfg["trend"]),
            mode=key,
            config=cfg,
            **kwargs,
        )

    def __init__(self, target_vol=0.08, mode="rp3capped_riskadj", **kwargs):
        super().__init__(mode=mode, **kwargs)
        self.target_vol = float(target_vol)
        # Article scaling: caps are stated per 8% of target vol.
        self.total_cap = 1.5 * (self.target_vol / 0.08)
        self.per_etf_cap = 0.7 * (self.target_vol / 0.08)
        # Bind diagnostics, populated by _compute_monthly_weights.
        self.n_months = 0
        self.n_total_cap_binds = 0
        self.n_per_etf_cap_binds = 0
        self.max_total_exposure = 0.0
        self.max_single_exposure = 0.0

    # --------------------------------------------------------
    # MONTHLY WEIGHTS (rp3 core + exposure cap)
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        tickers = self.config["tickers"]
        _CORE = [tickers["equity"], tickers["bond_long"], tickers["gold"]]
        _CASH = tickers["cash"]
        B = super()._compute_monthly_weights(prices_daily)

        self.n_months = 0
        self.n_total_cap_binds = 0
        self.n_per_etf_cap_binds = 0
        self.max_total_exposure = 0.0
        self.max_single_exposure = 0.0

        for date in B.index:
            row = B.loc[date]
            if row.isna().any():
                continue  # warmup month (inherited rp3 behaviour)
            self.n_months += 1
            core = row[_CORE].fillna(0.0).astype(float)
            self.max_total_exposure = max(self.max_total_exposure, float(core.sum()))
            self.max_single_exposure = max(self.max_single_exposure, float(core.max()))

            # 1) Per-ETF clip.
            clipped = core.clip(upper=self.per_etf_cap)
            if (clipped < core - 1e-12).any():
                self.n_per_etf_cap_binds += 1
            # 2) Total cap: proportional scale-down of the core.
            total = float(clipped.sum())
            if total > self.total_cap + 1e-12:
                self.n_total_cap_binds += 1
                clipped = clipped * (self.total_cap / total)
                total = self.total_cap
            B.loc[date, _CORE] = clipped
            B.loc[date, _CASH] = max(0.0, 1.0 - total)

        return B


# ============================================================
# MAIN
# ============================================================
def main():
    from utils_plotting import compute_stats

    tickers = list(RP3_MODE_REGISTRY["rp3_riskadj"]["tickers"].values())
    prices = yf.download(tickers, start="2003-01-01", auto_adjust=True)["Close"]
    if isinstance(prices.columns, pd.MultiIndex):
        prices.columns = prices.columns.get_level_values(-1)
    prices = prices.ffill()
    print(f"data through {prices.index[-1].date()}")

    for capped_mode, base_mode in [
        ("rp3capped_riskadj", "rp3_riskadj"),
        ("rp3capped_smaband", "rp3_smaband"),
    ]:
        # Uncapped baseline (root rp3, same data).
        base = RP3TrendTilted.from_registry(base_mode)
        res_b = base.run(prices)
        rets_b = (res_b.B * (res_b.X - 1)).sum(axis=1)
        eq_b = (1 + rets_b).cumprod()
        first_b = (res_b.B.sum(axis=1) > 1e-12).idxmax()
        eq_b = eq_b.loc[first_b:]
        st_b = compute_stats(eq_b)

        # Capped variant.
        algo = RP3Capped.from_registry(capped_mode)
        res = algo.run(prices)
        rets = (res.B * (res.X - 1)).sum(axis=1)
        equity = (1 + rets).cumprod()
        first = (res.B.sum(axis=1) > 1e-12).idxmax()
        equity = equity.loc[first:]
        stats = compute_stats(equity)
        identical = np.allclose(equity.values, eq_b.reindex(equity.index).values)

        print(f"\n>>> {capped_mode} (caps total {algo.total_cap:.2f}x / per-ETF {algo.per_etf_cap:.2f}x)")
        print(
            f"  months={algo.n_months} max total={algo.max_total_exposure:.4f} "
            f"max single={algo.max_single_exposure:.4f} "
            f"total-cap binds={algo.n_total_cap_binds} per-ETF-cap binds={algo.n_per_etf_cap_binds}"
        )
        print(f"  window {equity.index[0].date()} -> {equity.index[-1].date()}")
        print(f"  UNCAPPED rp3: CAGR {st_b['CAGR']:.2%} Sharpe {st_b['Sharpe']:.2f} MaxDD {st_b['MaxDD']:.2%}")
        print(f"  CAPPED:       CAGR {stats['CAGR']:.2%} Sharpe {stats['Sharpe']:.2f} MaxDD {stats['MaxDD']:.2%}")
        print(f"  equity identical to uncapped: {identical}")


if __name__ == "__main__":
    main()
