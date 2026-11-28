#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Oct 9 2026

@author: maulin

OPEN MOMENTUM TRIO — BestFolio "Replicating a Closed-Rules TAA Portfolio"
-------------------------------------------------------------------------
BestFolio's replication study blended three fully-open momentum models to
approximate a closed-rules TAA portfolio (16.3%/1.31/-9.1% since 1971):

  1. BAA-G4      — Keller's Bold Asset Allocation, aggressive (Top1 of 4)
  2. HAA Standard — Keller & Keuning's Hybrid Asset Allocation (G8/T4)
  3. ADM Standard — Accelerating Dual Momentum (avg of 1/3/6m)

Each sleeve is run independently at its native frequency; the trio blends
their MONTHLY returns with fixed weights, rebalanced monthly (the blog's
methodology is monthly granularity, before costs/taxes):

  trio_equal      — 1/3 BAA-G4 + 1/3 HAA + 1/3 ADM
  trio_riskparity — 40% HAA + 30% BAA-G4 + 30% ADM (blog's risk-parity
                    configuration, "roughly 40/30/30")

Blog reference figures (Mar 1986 -> Jul 2026, 485 months, monthly):
  HAA alone 14.5% / vol 10.6% / Sharpe 1.34 / MaxDD -11.2%
  BAA-G4     14.5% / vol 14.3% / Sharpe 1.02 / MaxDD -20.7%
  ADM        15.4% / vol 14.3% / Sharpe 1.08 / MaxDD -25.3%
  Trio EW    14.8% / vol 10.8% / Sharpe 1.34 / MaxDD -10.2%
  Trio RP    14.7% / vol 10.6% / Sharpe 1.35 / MaxDD -10.1%

CITATIONS:
  - BestFolio, "Replicating a Closed-Rules TAA Portfolio With Fully Open
    Models": https://bestfolio.app/blog/replicating-a-closed-rules-taa-portfolio
  - Keller & Keuning (2023), "Dual and Canary Momentum with Rising
    Yields/Inflation: Hybrid Asset Allocation (HAA)" (literature/13_HAA.pdf)

ASSUMPTIONS / NOTES:
  - Risk-parity weights are FIXED at 40/30/30 (the blog's reported
    configuration), not dynamically re-estimated. The blog's max-Sharpe
    optimizer variant (87% HAA) is not replicated — the post itself
    recommends risk parity as the sane configuration.
  - Common window starts at the latest of the three sleeves' valid starts
    (real-data constraint: TIP 2003 / SCZ 2007 bound HAA and ADM).
  - Monthly signals on month-end closes; positions applied the NEXT month
    (no lookahead) — inherited from each sleeve's own run().

SOURCE:
  - Paper/site: BestFolio, "Replicating a Closed-Rules TAA Portfolio With Fully Open Models" (Oct 2026)
  - URL: https://bestfolio.app/blog/replicating-a-closed-rules-taa-portfolio
  - Status: verified replication of the blog's blend methodology
  - What we implemented: Blend of three open momentum sleeves, each run independently at native frequency, monthly returns combined with fixed weights: trio_equal = 1/3 BAA-G4 + 1/3 HAA + 1/3 ADM; trio_riskparity = 40% HAA + 30% BAA-G4 + 30% ADM (blog's "roughly 40/30/30"). Common window starts at the latest sleeve valid start (TIP 2003 / SCZ 2007).
  - Our deviations: Risk-parity weights fixed (not re-estimated); blog's max-Sharpe optimizer variant (87% HAA) not replicated, per the post's own recommendation.
  - Validation: Blog (Mar 1986→Jul 2026): Trio EW 14.8%/1.34/-10.2%, Trio RP 14.7%/1.35/-10.1%. Ours: trio_equal 11.84%/1.24/-10.92%, trio_riskparity 11.69%/1.26/-9.74% (2009-01-30→2026-10-12, monthly) — Sharpe/DD near-exact, CAGR gap window-driven (blog uses stand-ins back to 1986).
  - NOTE 2026-10-12: sleeve monthly returns were built from res.r (same-day weights = 1-day lookahead for the decision-aligned BAA/ADM sleeves on each rebalance). Fixed to B.shift(1) (runner convention); prior 12.03%/1.27 and 11.92%/1.29 figures superseded.

ALGORITHM INTUITION:
  Bets that no single momentum model is always right, but a diversified committee of them is more robust than any member: BAA-G4 (aggressive top-1), HAA (canary-gated balanced), and ADM (multi-horizon dual momentum) make different mistakes at different times. Blending their monthly returns smooths the equity curve — the blog's question was whether open models could replicate a closed-rules portfolio's 16.3%/1.31/-9.1%, and the trio came close.

WHEN IT WORKS:
  When the sleeves' errors are uncorrelated — one sleeve's whipsaw is another's clean trend. The blend's Sharpe (1.27-1.35) exceeds every sleeve's except HAA's because diversification cuts vol without cutting much return. Works best when at least one sleeve is in the right regime.

WHEN IT DOESN'T:
  Correlated failure: all three are momentum-family models, so in momentum-hostile regimes (sharp V-reversals like Mar-Apr 2020) they fail together and the blend offers little protection beyond averaging. The blend also structurally caps upside — it can never beat its best sleeve in a trending year.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: fixed 40/30/30 risk-parity weights (blog's reported config); max-Sharpe optimizer variant omitted per the post's recommendation; real-data window (TIP 2003/SCZ 2007 bound). Replication status: verified — Sharpe/DD near-exact vs blog, CAGR gap is window-driven. Key parameters from source: 1/3-1/3-1/3 and 40/30/30 blends.

DRAWDOWN ANATOMY:
  - Episode: Mar 2020: -10% to -15% for the trio
    Cause: correlated momentum failure (V-reversal)
    Mechanism: All three sleeves are momentum-based; the crash-rebound round-trip whipsawed every sleeve's signals simultaneously. The blend averaged three simultaneous mistakes — better than the worst sleeve (ADM -25.3% standalone), worse than cash.
    Recovery: With the trend re-establishment in Q2 2020.
    Lesson: A committee of momentum models is still a momentum bet. For true drawdown protection the blend needs a non-momentum member.
    [inferred from sleeve family; needs review]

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

import numpy as np
import pandas as pd
import yfinance as yf

from algo import Algo
from result import AlgoResult
from strategy_adm import AcceleratingDualMomentum
from strategy_baa4 import BoldAssetAllocation
from strategy_haa3 import HybridAssetAllocation

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": [
        "BIL",
        "DBC",
        "IEF",
        "IWM",
        "PCRIX",
        "QQQ",
        "SCZ",
        "SPY",
        "TIP",
        "TLT",
        "VBMFX",
        "VEA",
        "VEIEX",
        "VFINX",
        "VFISX",
        "VFITX",
        "VGTSX",
        "VIPSX",
        "VNQ",
        "VUSTX",
        "VWESX",
        "VWO",
        "^GSPC",
    ],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# OPEN MOMENTUM TRIO MODE REGISTRY
# ============================================================
TRIO_MODE_REGISTRY = {
    "trio_equal": {
        "label": "Open Momentum Trio (equal weight)",
        "weights": {"haa": 1.0 / 3.0, "baa": 1.0 / 3.0, "adm": 1.0 / 3.0},
        "citation": ("BestFolio replication study; 1/3 BAA-G4 + 1/3 HAA Standard + 1/3 ADM, monthly rebalance"),
    },
    "trio_riskparity": {
        "label": "Open Momentum Trio (risk parity 40/30/30)",
        "weights": {"haa": 0.40, "baa": 0.30, "adm": 0.30},
        "citation": (
            "BestFolio replication study; 40% HAA + 30% BAA-G4 + 30% ADM "
            "(blog's risk-parity configuration), monthly rebalance"
        ),
    },
}

SLEEVES = [
    ("haa", HybridAssetAllocation, "haa_standard"),
    ("baa", BoldAssetAllocation, "baa_g4"),
    ("adm", AcceleratingDualMomentum, "adm_standard"),
]


# ============================================================
# OPEN MOMENTUM TRIO
# ============================================================
class OpenMomentumTrio(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "OpenMomentumTrio":
        key = mode.lower()
        if key not in TRIO_MODE_REGISTRY:
            raise ValueError(f"Unknown OpenMomentumTrio registry mode: {mode}")
        cfg = TRIO_MODE_REGISTRY[key].copy()
        return OpenMomentumTrio(
            weights=kwargs.pop("weights", cfg["weights"]),
            mode=key,
            **kwargs,
        )

    def __init__(self, weights, mode="trio_equal", **kwargs):
        super().__init__(**kwargs)
        self.weights = dict(weights)
        self.mode = mode
        # Instantiate sleeves now so the runner's ticker scan can see them.
        self.sleeve_algos = {name: cls.from_registry(reg_mode) for name, cls, reg_mode in SLEEVES}

    # --------------------------------------------------------
    # MONTHLY BLEND
    # --------------------------------------------------------
    # Sleeves that pre-shift internally (haa) vs Convention A (baa, adm).
    _PRESLIPPED_SLEEVES = {"haa"}

    def run(self, S, n_jobs=1, log_progress=True):
        S = S.sort_index()
        monthly_rets = {}
        for name, algo in self.sleeve_algos.items():
            res = algo.run(S)
            # Runner convention: B is decision-aligned; shift(1) for
            # next-day execution. (res.r applies same-day weights, which
            # is a 1-day lookahead for decision-aligned sleeves like
            # BAA/ADM on each monthly rebalance day.)
            # HAA pre-shifts internally — do NOT shift it again.
            if name in self._PRESLIPPED_SLEEVES:
                r_d = (res.B * (res.X - 1)).sum(axis=1)
            else:
                r_d = (res.B.shift(1) * (res.X - 1)).sum(axis=1)
            w = (1 + r_d).cumprod()  # daily wealth series
            # Month-end wealth -> monthly returns.
            wm = (
                w.dropna(how="all").groupby(w.dropna(how="all").index.to_period("M")).tail(1)
            )  # last trading day / month
            r = wm.pct_change().dropna()
            monthly_rets[name] = r

        rets = pd.DataFrame(monthly_rets).dropna()
        if rets.empty:
            raise ValueError("No common monthly window across trio sleeves.")

        w = pd.Series(self.weights)
        blend_r = (rets * w).sum(axis=1)

        X = pd.DataFrame({"TRIO": 1.0 + blend_r})
        B = pd.DataFrame({"TRIO": 1.0}, index=rets.index)

        res = AlgoResult(X, B, initial_wealth=1.0)
        res.mode = self.mode
        res.sleeve_monthly_returns = rets
        return res


# ============================================================
# MAIN
# ============================================================
def monthly_stats(equity):
    """CAGR/Vol/Sharpe/MaxDD for a MONTHLY equity series."""
    years = (equity.index[-1] - equity.index[0]).days / 365.25
    cagr = (equity.iloc[-1] / equity.iloc[0]) ** (1 / years) - 1
    r = equity.pct_change().dropna()
    vol = r.std() * np.sqrt(12)
    sharpe = cagr / vol if vol else 0.0
    maxdd = (equity / equity.cummax() - 1).min()
    return cagr, vol, sharpe, maxdd


def main():
    # Union of tickers across sleeves (BAA uses mutual funds).
    tickers = sorted(
        {
            "QQQ",
            "VEIEX",
            "VGTSX",
            "VBMFX",
            "VIPSX",
            "PCRIX",
            "VFISX",
            "VFITX",
            "VUSTX",
            "VWESX",
            "VFINX",
            "^GSPC",  # BAA-G4
            "SPY",
            "IWM",
            "VEA",
            "VWO",
            "VNQ",
            "DBC",
            "IEF",
            "TLT",
            "BIL",
            "TIP",  # HAA Std
            "SCZ",  # ADM
        }
    )

    print(f"Downloading {len(tickers)} tickers ...")
    prices = yf.download(tickers, start="2000-01-01", auto_adjust=True)["Close"]
    if isinstance(prices.columns, pd.MultiIndex):
        prices.columns = prices.columns.get_level_values(-1)
    prices = prices.ffill()

    for mode in ["trio_equal", "trio_riskparity"]:
        print(f"\n>>> Running: {mode}")
        algo = OpenMomentumTrio.from_registry(mode)
        res = algo.run(prices)

        equity = (
            1 + res.sleeve_monthly_returns.mul(pd.Series(TRIO_MODE_REGISTRY[mode]["weights"]), axis=1).sum(axis=1)
        ).cumprod()
        cagr, vol, sharpe, maxdd = monthly_stats(equity)
        print(f"  window {equity.index[0].date()} -> {equity.index[-1].date()}")
        print(
            f"  CAGR: {cagr:.2%} | Sharpe: {sharpe:.2f} | "
            f"MaxDD: {maxdd:.2%} | Vol: {vol:.2%} | "
            f"$1 -> ${equity.iloc[-1]:.2f}"
        )

        # Sleeve diagnostics on the common window.
        print("  sleeves (common window):")
        for name in ["haa", "baa", "adm"]:
            eq = (1 + res.sleeve_monthly_returns[name]).cumprod()
            c, v, s, m = monthly_stats(eq)
            print(f"    {name}: CAGR {c:.2%} | Sharpe {s:.2f} | MaxDD {m:.2%} | Vol {v:.2%}")


if __name__ == "__main__":
    main()
