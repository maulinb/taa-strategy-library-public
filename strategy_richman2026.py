#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Richman (2026) Regime-Aware Market-Cap Rotation within HAA.

SOURCE:
  - Paper/site: Peter Richman (2026), "A Regime-Aware Market Capitalization
    Rotation Strategy Using Hybrid Asset Allocation Momentum",
    SSRN abstract 6096427 (https://papers.ssrn.com/sol3/papers.cfm?abstract_id=6096427).
    Date written Jan 18, 2026; posted Feb 2, 2026; revised Mar 6, 2026.
  - Replication status: VERIFIED RULES — the implementation follows the paper's
    abstract and methodology description verbatim (regime rule, universe,
    momentum definition). Full-text parameter details (exact rebalance timing,
    net-cost assumptions) were not independently visible; deviations below.
  - What we implemented: universe SPY (large-cap) / MDY (mid-cap) / IJR
    (small-cap). Regime governed by TIP absolute momentum = unweighted average
    of trailing 1-, 3-, 6- and 12-month total returns ("13612"). If the regime
    signal is non-positive -> 100% SHY (short-duration Treasuries). In
    favorable regimes, hold the cap segment with the best 13612 score.
    Monthly month-end signals; position held for the following month.
  - Our deviations: (1) paper evaluates Jan 2005-Dec 2025; our data window is
    data-dependent (TIP history). (2) "Net" figures in the paper reflect
    unstated cost assumptions — our backtest is gross of costs. (3) Exact
    signal/rebalance-day convention unstated; we use month-end close signals
    applied to the next trading month (no lookahead).
  - Validation (re-measured 2026-10-15): ours 10.16%/0.72/-25.79%
    (2004-12-31->2026-10-15); 10.20% on paper's exact 2005-2025 window.
    Paper: 12.08% gross / 10.88% net CAGR, 0.84 net Sharpe, -20.01% MaxDD
    (2005-2025, vs VTI B&H -50.84% MaxDD).
  - REPLICATION GAP (documented honestly): 1.88pp short of paper's gross on
    the identical window. Implementation verified rule-by-rule against the
    paper text (universe SPY/MDY/IJR/TIP/SHY; 13612 = unweighted mean of
    1/3/6/12m total returns; TIP<=0 -> SHY; winner-take-all best 13612;
    month-end signal, next-month execution; dividend-adjusted prices).
    Sub-periods: we BEAT the paper in 2008-2010 (18.38% vs 16.34%) but trail
    badly in 2022-2025 (2.48% vs 10.41%). Likely drivers: data vendor
    (StockAnalysis.com vs yfinance) and unstated paper implementation
    details. A critical MDY data gap (missing after 2019-12-26 in our
    file) was found and fixed 2026-10-15, recovering ~0.5pp. The residual
    gap is genuine — the paper's 12.08% is not achievable with the stated
    rules on our data. Do NOT chase it with lookahead (see haacap).

ALGORITHM INTUITION:
  Intra-equity cap segments have distinct cycles: small caps lead early-cycle
  recoveries, large caps dominate late-cycle/mature expansions. TIP's
  momentum is a canary for the credit/liquidity regime — when inflation-
  protected bonds deteriorate, risk assets usually follow, so the strategy
  parks in short Treasuries. When the canary is healthy, momentum across cap
  segments picks whichever segment is currently leading. It's HAA's canary
  logic applied to intra-equity segmentation instead of cross-asset.

WHEN IT WORKS:
  Credit/liquidity-led drawdowns where TIP deteriorates before equities
  bottom (2008, 2020) — the defensive leg avoids the worst. Cap-rotation
  works when one segment sustains leadership for months (e.g., prolonged
  large-cap dominance or small-cap catch-ups), because the 12-month leg of
  the composite smooths whipsaw.
  [inferred from strategy type + paper results]

WHEN IT DOESN'T:
  TIP false positives: TIP can fall on pure rate shocks while equities rally
  (e.g., 2013 taper tantrum), sitting the strategy in SHY during equity
  gains. Rapid cap-leadership flips (choppy rotations) whipsaw the 13612
  selector. V-shaped crashes with instant recoveries (Mar 2020) spend time
  defensive while the rebound happens in the "wrong" segment.
  [inferred from strategy type]

PAPER-UNIQUE ITEMS:
  - Regime asset is TIP (inflation-protected bonds), scored but never held —
    same canary-not-holding pattern as Keller & Keuning HAA.
  - 13612 = UNWEIGHTED average of 1/3/6/12-month total returns (paper states
    this explicitly), not Keller's weighted 13612U variant.
  - Defensive asset is SHY specifically (short-duration Treasuries), not
    BIL/cash — a paper-explicit choice.
  - Benchmark is VTI buy-and-hold (paper), not SPY.
  - Single-winner selection among cap segments (paper), not top-N.

DRAWDOWN ANATOMY:
  - Episode: 2008 GFC. Paper reports portfolio MaxDD -20.01% vs VTI -50.84%.
    Cause: credit-led bear (regime the canary was built for).
    Mechanism: TIP momentum turned non-positive early in the stress,
    shifting to SHY and sidestepping the equity collapse.
    Recovery: re-entered cap segments as TIP recovered.
    Lesson: the canary works when the shock is credit/liquidity-led.
    [from paper results]
  - Episode: rate-shock false positives (e.g., 2022-style episodes where TIP
    fell on real-yield spikes while equities also fell — worked; vs 2013
    taper tantrum where TIP fell but equities rallied — opportunity cost).
    Cause: TIP's own duration sensitivity.
    Mechanism: non-positive TIP score forces SHY even when the equity
    drawdown never materializes.
    Recovery: N/A (relative underperformance, not absolute loss).
    Lesson: TIP is a rates asset too, not a pure credit canary.
    [inferred from strategy type]
  - Episode: cap-rotation whipsaw (observed in our validation; see results).
    [observed — update after validation run]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "richman2026")
  - Full library run: data/final_summary_report.csv
  - Strategy-specific: data/richman2026_validation.csv (written by __main__)
  - Plots: plots/ (dashboard PNGs)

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

import numpy as np
import pandas as pd

from algo import Algo
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["IJR", "MDY", "SHY", "SPY", "TIP"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["richman2026_validation.csv", "taa_prices.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
TAA_PRICES = os.path.join(DATA, "taa_prices.csv")

# ============================================================
# RICHMAN 2026 MODE REGISTRY
# ============================================================
# Per-algorithm ticker roles — the single place to update tickers.
# Algo logic reads tickers from self.config["tickers"], never literals.
RICHMAN_MODE_REGISTRY = {
    "richman_base": {
        "label": "Richman 2026 HAA cap rotation (SPY/MDY/IJR, TIP regime, SHY defense)",
        "tickers": {
            "large": "SPY",
            "mid": "MDY",
            "small": "IJR",
            "regime": "TIP",
            "defensive": "SHY",
        },
        "citation": (
            "Richman (2026), SSRN 6096427: 13612 TIP regime (unweighted avg of "
            "1/3/6/12m returns); non-positive -> 100% SHY; else best 13612 "
            "among SPY/MDY/IJR."
        ),
    },
}

# Alias expected by the runner's discovery convention
MODE_REGISTRY = RICHMAN_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"Richman2026": ["richman_base"]}


class Richman2026(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "Richman2026":
        key = mode.lower()
        if key not in RICHMAN_MODE_REGISTRY:
            raise ValueError(f"Unknown Richman2026 mode: {mode}")
        cfg = RICHMAN_MODE_REGISTRY[key].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return Richman2026(tickers=tickers, mode=key, **kwargs)

    def __init__(self, tickers, mode="richman_base", **kwargs):
        super().__init__(min_history_months=13, **kwargs)
        self.tickers = dict(tickers)
        self.mode = mode
        self.large = self.tickers["large"]
        self.mid = self.tickers["mid"]
        self.small = self.tickers["small"]
        self.regime = self.tickers["regime"]
        self.defensive = self.tickers["defensive"]
        self.universe = [self.large, self.mid, self.small, self.regime, self.defensive]
        self.investable = sorted(set(self.universe))

    # --------------------------------------------------------
    def _m13612(self, prices_m: pd.DataFrame) -> pd.DataFrame:
        """Unweighted average of trailing 1/3/6/12-month total returns."""
        r1 = prices_m.pct_change(1, fill_method=None)
        r3 = prices_m.pct_change(3, fill_method=None)
        r6 = prices_m.pct_change(6, fill_method=None)
        r12 = prices_m.pct_change(12, fill_method=None)
        return (r1 + r3 + r6 + r12) / 4.0

    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        px = prices_daily[self.universe]
        prices_m = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).ffill()
        score = self._m13612(prices_m)

        cols = self.investable
        B = pd.DataFrame(0.0, index=prices_m.index, columns=cols)
        caps = [self.large, self.mid, self.small]

        for date in prices_m.index:
            srow = score.loc[date]
            if srow.isna().any():
                continue  # warmup: no position
            row = pd.Series(0.0, index=cols)
            if srow[self.regime] <= 0:
                row[self.defensive] = 1.0
            else:
                row[srow[caps].idxmax()] = 1.0
            B.loc[date] = row

        sums = B.sum(axis=1)
        active = sums > 1e-12
        bad = active & ~np.isclose(sums.values, 1.0, atol=1e-6)
        if bad.any():
            raise RuntimeError(f"Richman monthly weights do not sum to 1.0 at {B.index[bad][0]}")
        return B

    def run_daily_direct(self, prices_daily, initial_wealth=1.0) -> AlgoResult:
        monthly_weights = self._compute_monthly_weights(prices_daily)
        first_sig = monthly_weights.index[monthly_weights.sum(axis=1) > 1e-12]
        if len(first_sig) == 0:
            raise ValueError("No valid signals — insufficient history")
        start_date = first_sig[0]
        px = prices_daily[self.investable].loc[start_date:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        combined = monthly_weights.index.union(px.index).sort_values()
        B_d = monthly_weights.reindex(combined).ffill().reindex(px.index).fillna(0.0).reindex(columns=self.investable)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)


def load_taa_prices(tickers):
    px = pd.read_csv(TAA_PRICES, index_col=0, parse_dates=True).sort_index()
    missing = [t for t in tickers if t not in px.columns]
    if missing:
        raise ValueError(f"Missing tickers in taa_prices.csv: {missing}")
    return px[tickers]


def main():
    import warnings

    warnings.filterwarnings("ignore")
    from utils_plotting import compute_stats

    cfg = RICHMAN_MODE_REGISTRY["richman_base"]
    universe = [
        cfg["tickers"]["large"],
        cfg["tickers"]["mid"],
        cfg["tickers"]["small"],
        cfg["tickers"]["regime"],
        cfg["tickers"]["defensive"],
    ]
    print("Loading TAA prices for", universe, flush=True)
    prices = load_taa_prices(universe)

    algo = Richman2026.from_registry("richman_base")
    res = algo.run(prices)
    s = compute_stats(res.equity)
    print(
        f"\nrichman_base: CAGR {s['CAGR']:.2%}  Sharpe {s['Sharpe']:.2f}  "
        f"MaxDD {s['MaxDD']:.2%}  ({s['Start']} -> {s['End']})"
    )
    print("Paper (2005-2025): 12.08% gross / 10.88% net CAGR, 0.84 net Sharpe, -20.01% MaxDD, 12.77% vol")

    out = pd.DataFrame(
        [
            {
                "mode": "richman_base",
                "CAGR": s["CAGR"],
                "Sharpe": s["Sharpe"],
                "MaxDD": s["MaxDD"],
                "start": str(s["Start"]),
                "end": str(s["End"]),
            }
        ]
    )
    out_path = os.path.join(DATA, "richman2026_validation.csv")
    out.to_csv(out_path, index=False)
    print(f"Wrote {out_path}")


if __name__ == "__main__":
    main()
