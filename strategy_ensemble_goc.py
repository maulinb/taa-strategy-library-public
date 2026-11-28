#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
GOC ENSEMBLE — GGCE / Overnight / CDaR-Optimizer blend (original research)
=========================================================================

Equal-weight (and 50/50 pair) ensemble of three structurally orthogonal
TAA return streams:

  1. GGCE — Global Growth Cycle Enhanced (Grzegorz Link): monthly
     dual-momentum (SPY/VXUS vs IEF/BIL) wrapped in an OECD CLI
     diffusion-index risk-on/off regime.
  2. Overnight — overnight-anomaly momentum (top-3 sector ETFs by
     21-day overnight momentum, holding the overnight leg only).
  3. CDaROpt — conditional-drawdown-at-risk optimizer (Chekhlov,
     Uryasev & Zabarankin): monthly LP that minimizes 90% CDaR
     subject to a 6% annual return target over SPY/IEF/GLD/BIL.

Each sleeve runs its own logic independently on its own universe and
timing. The ensemble blends the sleeves' realized daily portfolio
returns at fixed weights, rebalanced daily:

    r_ensemble(t) = w_ggce * r_ggce(t) + w_on * r_on(t) + w_cdar * r_cdar(t)

No lookahead: each sleeve's signals are computed strictly from data
available at its own decision points; the blend only averages realized
returns. Execution: all three sleeves follow the library's Convention A
(signal at close t earns from t+1), so the ensemble re-pairs each
sleeve's decision-date weights with next-day returns in _run_sleeve --
the blend bypasses the runner's B.shift(1), and without this a sleeve
would earn its own signal month-end's return (1-day lookahead, fixed
2026-10-12 for CDaR; note: shifting the return series itself would
only relabel dates, not remove the lookahead). The ggce sleeve was
"pre_shifted" until the 2026-11-14 Pattern-B fix (it shifted B inside
run_daily_direct, double-lagging res.r); it is Convention-A now.

SOURCE:
  - Status: ORIGINAL RESEARCH — ensemble study conducted 2026-10-12.
    Not a replication of any published paper; the three components are
    cited individually below.
  - Component 1: Grzegorz Link, "Momentum Enhanced"
    (grzegorz.link/momentum-enhanced); OECD Composite Leading
    Indicators diffusion index. Implemented in strategy_ggce.py
    (GlobalGrowthCycleEnhanced, mode ggce_standard) — verified spec
    from Link's public page.
  - Component 2: overnight-anomaly leg decomposition; sector overnight
    momentum sleeve implemented in strategy_overnight.py
    (OvernightStrategy, mode overnight_momentum) — 21-day overnight
    momentum, top-3 sectors, earns the overnight (close-to-open) leg.
  - Component 3: Chekhlov, Uryasev & Zabarankin (2005),
    "Drawdown Measure in Portfolio Optimization"; implemented in
    strategy_cdaropt.py (CDaROptimizer, mode cdar_90) — minimizes 90%
    CDaR subject to 6% annual target return.
  - What was implemented: fixed-weight daily-rebalanced return blend
    of the three sleeves' AlgoResults. Two modes: goc_equal (1/3 each)
    and goc_ggce50_overnight50 (1/2 GGCE + 1/2 Overnight, no CDaR).
  - Deviations: none — sleeves are imported and run unmodified.
  - Validation: goc_equal live backtest 2012-01-31 → 2026-10-12
    gives 9.40% CAGR / 1.64 Sharpe / -11.47% MaxDD (CDaR-sleeve
    execution-shift fix 2026-10-12, corrected by audit the same day:
    the first attempted fix shifted the return series (date relabeling
    only -- each signal day's own return stayed paired with signal-day
    knowledge, so the lookahead survived); the actual fix re-pairs
    decision-date weights with next-day returns, i.e. the runner's
    (B.shift(1) * (X - 1)) convention. Audit-measured impact on
    goc_equal: 10.4445%/1.7904/-10.4498% -> 10.4419%/1.7897/-10.5347%
    (2012-02-01->2026-10-12 window) -- the lookahead flattered the
    blend by ~0.00pp CAGR; MaxDD deepens 0.08pp without the signal-day
    cushion. The 151 affected days are exactly the monthly signal
    dates.) The ensemble
    study's return-blend computation from stored equity curves gave
    9.99% / 1.70 / -10.21% over 2012-02 → 2026-10. The gap reflects
    data-vintage differences in the sleeve inputs (live GGCE
    9.81%/0.92 vs study curve 12.86%/1.27; live CDaR 3.05%/0.92 vs
    study curve 5.08%/1.24), not a method difference — the blending
    method is identical (fixed-weight daily return blend, inner-join
    date alignment). Critically, the diversification benefit is
    preserved and stronger live: blend Sharpe 1.64 vs best live
    sleeve 1.16 (dSharpe +0.48), clearing the study's +0.43.
  - Fix 2026-11-14 (Pattern-B double-lag, cf. #81/PR #83): the ggce
    sleeve was tagged "pre_shifted" and its B re-paired inside the
    ensemble; strategy_ggce.py pre-shifted its own B_d, so the ggce
    sleeve double-lagged (decision first held t+2). ggce's B_d is now
    decision-date aligned (Convention A) and the sleeve is retagged
    "convention_a"; the ensemble's own timing was already correct.
    Runner trial (data asof 2026-11-13, runner trimmed window
    2019-06-28 -> 2026-11-13): goc_equal 11.11% / 1.67 / -9.54% (was
    11.25% / 1.70 / -9.29%), goc_ggce50_overnight50 14.16% / 1.55 /
    -14.08% (was 14.37% / 1.58 / -14.08%). The live-backtest figures
    in the Validation paragraph above (9.40% / 1.64 / -11.47% for
    goc_equal, full 2012-01-31 -> 2026-10-12 window) were measured
    pre-fix and need re-measurement post-fix. The forensic-audit MAJOR
    finding is resolved by this fix; the audit verdict flips MAJOR ->
    CLEAN when data/library_ranking_prelim.csv (gitignored, not in the
    repo) is updated at the next site-data rebuild.

ALGORITHM INTUITION:
  The three sleeves make money from structurally different return
  drivers that rarely fail at the same time. GGCE rides monthly
  dual-momentum gated by the global growth cycle (it wins in
  synchronized trends). The overnight sleeve harvests the persistent
  overnight-vs-intraday return anomaly (it wins from a market
  microstructure effect unrelated to momentum). CDaROpt is a
  low-volatility drawdown optimizer (it wins by simply losing less).
  Daily return correlation between GGCE and Overnight is only 0.16;
  their worst drawdowns hit in completely different periods (GGCE
  Feb–Apr 2025, Overnight Jan–Apr 2020, CDaROpt Dec 2021–Oct 2022).
  Blending them at fixed weights harvests all three premia while the
  diversification cuts portfolio volatility roughly in half versus
  any single sleeve — which is why the blend's Sharpe (1.70) exceeds
  every component's standalone Sharpe.

WHEN IT WORKS / WHEN IT DOESN'T:
  - Works: most regimes — the point of the blend is that at least one
    sleeve is usually earning. 9 of 10 rolling five-year windows beat
    the best single sleeve on Sharpe (ensemble study, 2026-10-12).
  - Works especially well: choppy trendless markets where no single
    timing signal dominates; the low correlation does the heavy
    lifting.
  - Doesn't work as well: strongly trending equity markets where a
    pure momentum sleeve (GGCE standalone, 12.86% CAGR) outruns the
    diversified blend (9.99% CAGR). Diversification is a drag when one
    driver dominates — the blend trades ~3pp of CAGR for +0.43 Sharpe
    and roughly half the drawdown.
  - Regime dependence of the mix: the study found no single optimal
    weight that is stable across periods (15 windows → 9 different
    winners), but the equal-weight 3-way was the most robust — it never
    underperformed the best single sleeve by more than 0.004 Sharpe in
    any window.

PAPER-UNIQUE ITEMS:
  - There is no paper; this is original research. Design choices from
    the ensemble study (2026-10-12):
    (a) fixed weights (not adaptive — trailing-Sharpe adaptive
    weighting underperformed static 1.05 vs 1.44 Sharpe in the pilot);
    (b) daily return blending (not weight blending — sleeves have
    disjoint universes, so weight-level blending is undefined);
    (c) equal weights for the 3-way (the study's grid search over
    50/50, 60/40, 70/30, 80/20 found no stable optimum, and
    equal-weight was the most robust across windows);
    (d) 50/50 GGCE/Overnight as the pair runner-up (12.43% / 1.58 /
    -14.53%, dSharpe +0.31, wins 9/10 windows).
  - Sleeve modes are pinned: ggce_standard, overnight_momentum,
    cdar_90 — the modes used in the study.

DRAWDOWN ANATOMY:
  - Ensemble MaxDD -9.54% on the post-fix runner trial window
    (2019-06-28 -> 2026-11-13, goc_equal; peak 2020-01-17 -> trough
    2020-03-19, recovered 2020-05-28). The full live-window figure
    (-11.47%, 2012-01-31 -> 2026-10-12) was measured pre-fix and needs
    re-measurement post-fix. Either way far shallower than any sleeve's
    standalone worst (GGCE -18.76% post-fix, Overnight -27.94% /
    -28.08%, CDaR -12.46% / -12.15%) because the sleeves' drawdowns
    do not coincide. [observed in validation]
  - Component episodes (from sleeve docstrings / study):
    * GGCE worst: Feb–Apr 2025 — growth-cycle regime whipsaw.
    * Overnight worst: Jan–Apr 2020 — COVID crash crushed the
      overnight anomaly as correlations spiked to 1.
    * CDaROpt worst: Dec 2021–Oct 2022 — vol-targeted low-vol bled
      through the grinding 2022 bear alongside everything else.
  - Mechanism of protection: on any given day the blend's loss is
    the average of three weakly-correlated losses, so a -2% day in
    one sleeve is typically offset by flat-to-positive days in the
    others. The ensemble has no drawdown episode of its own beyond
    the averaged component episodes. [inferred from correlation
    structure; observed MaxDD -10.21%]
  - Lesson: the diversification is structural (different return
    drivers), not statistical (estimated correlations) — it does not
    depend on a correlation estimate holding up.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search
    "strategy_ensemble_goc.py" — original research row).
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    once the post-2026-10-12 re-run includes this file).
  - Ensemble study: research/ensemble_study_20261012.md (pilot, 8
    strategies) and /tmp/full_library_blend_results.csv (full-library
    pair grid, 26 pairs x 3 weights).

MAINTENANCE NOTE FOR AI AGENTS:
  Modifying logic/thresholds/universe/rebalance/data MUST update the
  matching sections; stale docs are worse than no docs; mark "needs
  review" over wrong. The sleeve modes are pinned to the study
  (ggce_standard, overnight_momentum, cdar_90) — changing a sleeve
  mode invalidates the SOURCE validation numbers. The blend weights
  are part of the mode config; changing them creates a new mode, do
  not silently edit in place.
"""

import numpy as np
import pandas as pd

from algo import Algo
from result import AlgoResult
from strategy_cdaropt import CDaROptimizer
from strategy_ggce import GlobalGrowthCycleEnhanced
from strategy_overnight import OvernightStrategy

# Explicit data sources: only yahoo/fmp names reach the price loader.
# The ensemble holds no direct positions; these are the union of the
# component sleeve universes (GGCE, overnight sector, CDaR) documented
# in the per-mode "tickers" roles. Sleeves run against the runner-supplied
# panel; this file reads no data files itself.
DATA_SOURCES = {
    "yahoo": [
        "SPY",
        "VXUS",
        "IEF",
        "BIL",
        "GLD",
        "XLB",
        "XLC",
        "XLE",
        "XLF",
        "XLI",
        "XLK",
        "XLP",
        "XLRE",
        "XLU",
        "XLV",
        "XLY",
    ],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# MODE REGISTRY
# ============================================================
MODE_REGISTRY = {
    "goc_equal": {
        "label": "GOC Ensemble — equal weight (GGCE / Overnight / CDaR)",
        "description": (
            "1/3 GlobalGrowthCycleEnhanced [ggce_standard] + "
            "1/3 OvernightStrategy [overnight_momentum] + "
            "1/3 CDaROptimizer [cdar_90]. Fixed-weight daily "
            "return blend. Original research (ensemble study 2026-10-12)."
        ),
        "sleeves": [
            {
                "class": "GlobalGrowthCycleEnhanced",
                "mode": "ggce_standard",
                "weight": 1.0 / 3.0,
                # ggce follows Convention A since the 2026-11-14 Pattern-B
                # fix (was "pre_shifted": run_daily_direct shifted B
                # inside, double-lagging res.r through
                # AlgoResult._recalculate). Re-paired below like the
                # other sleeves.
                "exec": "convention_a",
            },
            {
                "class": "OvernightStrategy",
                "mode": "overnight_momentum",
                "weight": 1.0 / 3.0,
                # overnight_momentum follows Convention A since 2026-10-13
                # (B[t] = decision at close t); re-paired below like cdaropt.
                "exec": "convention_a",
            },
            {
                "class": "CDaROptimizer",
                "mode": "cdar_90",
                "weight": 1.0 / 3.0,
                # cdaropt follows Convention A: B_d[t] = weights decided at
                # close t, and the RUNNER applies the execution shift. But
                # this ensemble blends res.r directly (bypassing the runner),
                # so the shift must be applied here -- otherwise the sleeve
                # earns its own signal month-end's return (1-day lookahead).
                "exec": "convention_a",
            },
        ],
        # Ticker roles are per-sleeve; the ensemble holds no direct
        # positions. Documented here for attribution.
        "tickers": {
            "ggce_universe": "SPY/VXUS/IEF/BIL",
            "overnight_universe": "sector ETFs (XLB/XLC/XLE/XLF/XLI/XLK/XLP/XLRE/XLU/XLV/XLY)",
            "cdar_universe": "SPY/IEF/GLD/BIL",
        },
        "citation": (
            "Original research — ensemble study 2026-10-12. Components: "
            "Grzegorz Link (grzegorz.link/momentum-enhanced); "
            "overnight anomaly (strategy_overnight.py); "
            "Chekhlov-Uryasev-Zabarankin (2005) CDaR optimization."
        ),
    },
    "goc_ggce50_overnight50": {
        "label": "GOC Ensemble — GGCE/Overnight 50/50 (no CDaR)",
        "description": (
            "1/2 GlobalGrowthCycleEnhanced [ggce_standard] + "
            "1/2 OvernightStrategy [overnight_momentum]. Pair runner-up "
            "from the ensemble study (12.43% / 1.58 / -14.53%)."
        ),
        "sleeves": [
            {"class": "GlobalGrowthCycleEnhanced", "mode": "ggce_standard", "weight": 0.5, "exec": "convention_a"},
            {"class": "OvernightStrategy", "mode": "overnight_momentum", "weight": 0.5, "exec": "convention_a"},
        ],
        "tickers": {
            "ggce_universe": "SPY/VXUS/IEF/BIL",
            "overnight_universe": "sector ETFs (XLB/XLC/XLE/XLF/XLI/XLK/XLP/XLRE/XLU/XLV/XLY)",
        },
        "citation": (
            "Original research — ensemble study 2026-10-12 (pair "
            "runner-up). Components: Grzegorz Link "
            "(grzegorz.link/momentum-enhanced); overnight anomaly "
            "(strategy_overnight.py)."
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"GOCEnsemble": ["goc_equal", "goc_ggce50_overnight50"]}


# Map registry class names to actual classes for sleeve construction.
_SLEEVE_CLASSES = {
    "GlobalGrowthCycleEnhanced": GlobalGrowthCycleEnhanced,
    "OvernightStrategy": OvernightStrategy,
    "CDaROptimizer": CDaROptimizer,
}


# ============================================================
# GOC ENSEMBLE
# ============================================================
class GOCEnsemble(Algo):
    """Fixed-weight daily return blend of GGCE / Overnight / CDaROpt."""

    PRICE_TYPE = "absolute"

    def __init__(self, mode="goc_equal", **kwargs):
        super().__init__(**kwargs)
        key = mode.lower()
        if key not in MODE_REGISTRY:
            raise ValueError(f"Unknown GOCEnsemble mode: {mode}")
        self.mode = key
        self.cfg = MODE_REGISTRY[key]
        self.sleeve_specs = self.cfg["sleeves"]
        total_w = sum(s["weight"] for s in self.sleeve_specs)
        if not np.isclose(total_w, 1.0):
            raise ValueError(f"Sleeve weights sum to {total_w}, not 1.0")
        # The ensemble holds no direct positions; investable is the
        # union of sleeve universes (for data provisioning).
        self.tickers = [
            "SPY",
            "VXUS",
            "IEF",
            "BIL",
            "GLD",
            "XLB",
            "XLC",
            "XLE",
            "XLF",
            "XLI",
            "XLK",
            "XLP",
            "XLRE",
            "XLU",
            "XLV",
            "XLY",
        ]
        self.investable = list(self.tickers)
        self.all_assets = list(self.tickers)

    @classmethod
    def from_registry(cls, mode="goc_equal", **kwargs):
        return cls(mode=mode, **kwargs)

    def _run_sleeve(self, spec, prices_daily, ohlcv=None):
        """Run one sleeve, return its daily price-relative Series.

        Execution honesty: every sleeve is Convention-A (B[t] = weights
        DECIDED at close t). The ensemble blends realized returns
        directly and never passes through the runner's B.shift(1), so
        decision-date weights are re-paired with next-day returns here
        for every sleeve. (The ggce sleeve was "pre_shifted" until the
        2026-11-14 Pattern-B fix: it shifted B inside run_daily_direct,
        so res.r was double-lagged through AlgoResult._recalculate and
        every ggce rebalance applied a trading day late. It now returns
        decision-date B like the other sleeves.)
        """
        cls = _SLEEVE_CLASSES[spec["class"]]
        sleeve = cls.from_registry(spec["mode"])
        if spec["class"] == "OvernightStrategy":
            res = sleeve.run_daily_direct(prices_daily=prices_daily, ohlcv=ohlcv)
        else:
            res = sleeve.run_daily_direct(prices_daily)
        r = pd.Series(res.r, index=res.r.index).astype(float)
        if spec.get("exec") == "convention_a":
            # Convention-A sleeve (all sleeves since the 2026-11-14
            # Pattern-B fix): B_d[t] holds the weights
            # DECIDED at close t. Honest execution pairs those weights
            # with the NEXT day's returns -- exactly the runner's
            # (B.shift(1) * (X - 1)) convention. Merely shifting res.r
            # would only relabel dates while keeping each signal day's
            # own return paired with signal-day knowledge (the lookahead
            # would survive); the re-pairing below is the actual fix
            # (audit 2026-10-12: supersedes the r.shift(1) relabeling).
            r = (res.B.shift(1) * (res.X - 1)).sum(axis=1) + 1.0
            r = r.fillna(1.0)
        r.index = pd.to_datetime(r.index)
        return r.sort_index()

    def run_daily_direct(self, prices_daily, ohlcv=None, initial_wealth=1.0):
        # Run each sleeve independently on its own logic/timing.
        sleeve_rets = []
        for spec in self.sleeve_specs:
            r = self._run_sleeve(spec, prices_daily, ohlcv=ohlcv)
            sleeve_rets.append((spec["weight"], r))

        # Align on common dates (inner join). Sleeves have different
        # warmups: GGCE starts 2012-02 (VXUS + 13m), Overnight 2005,
        # CDaR 2009 — the overlap starts at GGCE's inception.
        common_idx = sleeve_rets[0][1].index
        for _, r in sleeve_rets[1:]:
            common_idx = common_idx.intersection(r.index)
        common_idx = common_idx.sort_values()
        if len(common_idx) == 0:
            raise RuntimeError("GOCEnsemble: no common dates across sleeves")

        # Fixed-weight daily return blend (as in the ensemble study).
        blended = None
        for w, r in sleeve_rets:
            r_aligned = r.reindex(common_idx).fillna(1.0)
            blended = w * r_aligned if blended is None else blended + w * r_aligned

        # Synthetic single-asset AlgoResult: the "asset" is the blended
        # portfolio itself. X = blended price relatives, B = 1.0, so
        # AlgoResult._recalculate reproduces the blended returns exactly.
        X = pd.DataFrame({"GOC_BLEND": blended})
        B = pd.DataFrame({"GOC_BLEND": np.ones(len(blended))}, index=common_idx)
        X.index = common_idx

        res = AlgoResult(X, B, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True, ohlcv=None):
        # S is the runner's Close frame. Sleeves strip to their own
        # universes internally; ohlcv (if provided) is passed to the
        # overnight sleeve, which otherwise fetches it internally.
        return self.run_daily_direct(S, ohlcv=ohlcv)


# ============================================================
# MAIN
# ============================================================
def main():
    import sys

    sys.path.insert(0, "data")
    from data.ensure_cache import ensure_cache  # noqa

    print("GOCEnsemble modes:")
    for k, v in MODE_REGISTRY.items():
        print(f"  {k}: {v['label']}")


if __name__ == "__main__":
    main()
