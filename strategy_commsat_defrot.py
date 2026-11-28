#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
COMMSAT + DEFENSIVE ROTATION BLEND — commodity satellite / defensive ballast
(original research)
============================================================================

50/50 fixed-weight blend of two structurally complementary sleeves:

  1. CommoditySat — Stadtmueller, Auer & Schuhmacher (2024) commodity
     momentum satellite: 80/20 core (60/40 SPY/AGG) + satellite sleeve
     that holds the top-2 of DBC/GLD/USO by z(12m momentum) -
     z(36m reversal) + z(36m skewness). Monthly signals.
  2. DefensiveRotation — BestFolio (Oct 2026) defensive ballast sleeve:
     each month-end hold 100% of whichever of IEF/TIP/BIL had the highest
     trailing 12-month total return. No stocks by design.

Each sleeve runs its own logic independently on its own universe and
timing. The blend averages the sleeves' realized daily portfolio returns
at fixed 50/50 weights, rebalanced daily:

    r_blend(t) = 0.5 * r_commsat(t) + 0.5 * r_defrot(t)

No lookahead: each sleeve's signals are computed strictly from data
available at its own decision points; the blend only averages realized
returns. Next-open execution is handled inside each sleeve.

SOURCE:
  - Status: ORIGINAL RESEARCH — ensemble discovered by exhaustive
    weighted-combination search conducted 2026-10-12 (362,100 pair x
    weight combos + 10,000 smart 3-ways over 426 strategies; 5,186
    combos cleared dSharpe > 0.15 and 5y-rolling win rate > 70%).
    Not a replication of any published paper; the two components are
    cited individually below.
  - Component 1: Stadtmueller, Auer & Schuhmacher (2024), "Core-satellite
    investing with commodity futures momentum", Journal of Asset
    Management 25(3). Implemented in strategy_commsat.py
    (CommoditySatellite, mode commsat_8020) — labeled reconstruction
    (ETF adaptation: 80/20 core-satellite, DBC/GLD/USO proxies, z-score
    construction are ours).
  - Component 2: BestFolio Research (Oct 2026), "Defensive Rotation"
    strategy card, https://bestfolio.app/strategies/defensive-rotation
    — ballast sleeve, no stocks; default = best of IEF/TIP/BIL by
    trailing 12m return. Implemented in strategy_defensiverotation.py
    (DefensiveRotation, mode defrot_default) — verified replication
    (3.30%/0.61/-10.40% vs card 7.37%/-12.06% with pre-2007 stand-ins).
  - What was implemented: fixed-weight daily-rebalanced return blend
    of the two sleeves' AlgoResults. One mode: commsat_defrot_5050.
  - Deviations: none — sleeves are imported and run unmodified.
  - 2026-10-13 audit fix (CRITICAL): _run_sleeve now applies the
    runner's shift(1) when extracting sleeve daily returns. Previously
    it used res.r directly, letting each sleeve's month-end signals
    earn the signal day's own return — a 1-day lookahead inside the
    blend (the "sleeve-level quirk" noted below). The quirk is now
    fixed at the blend level; sleeves themselves are untouched.
  - Known sleeve-level quirk (inherited, not introduced here):
    strategy_commsat.py applies each month-end's new weights starting
    on the month-end day itself, so 12 days/year earn one day early
    (signal needs close-d prices, earliest executable open d+1).
    Measured impact on the commsat sleeve standalone: -0.04pp CAGR,
    +0.45pp MaxDD — noise-level. Fixed 2026-10-13 in _run_sleeve
    (shift applied at extraction); sleeve files left unmodified and
    the numbers below were re-validated on the fixed blend.
  - Validation: live backtest gives 7.2% CAGR / 1.25 Sharpe / -9.3%
    MaxDD net of 2bp costs (exhaustive search, pair window
    2010-06-30 -> 2026-10-09). Both sleeves are monthly-rebalanced
    with low turnover, so gross ~= net here — unlike the
    overnight-anomaly blends that topped the gross ranking but
    collapsed under trading costs. This pair was the lowest-drawdown
    (-9.3%) blend in the top net-of-costs tier.
  - Extended-window mode commsat_defrot_5050_ext (Nov 24, 2026):
    identical sleeves, weights and blend formula; each sleeve runs on
    its own panel (prepare_panel returns the full panel; _run_sleeve
    subsets to the sleeve's own universe) so BIL — which never enters
    the commsat sleeve — stops truncating the commsat sleeve's 36m
    indicators. Verified on the runner path: 2009-04-30→2026-11-23,
    7.02%/1.28/-9.09% (attempt-37 original 6.71%/1.25/-9.09%,
    2010-05-31); blend daily returns bit-identical to the original on
    the overlap. No pre-2006 crude-oil proxy exists in-panel (USO
    2006-04-10 is the earliest crude instrument; GSG 2006-07, PDBC
    2014), so Apr 2009 is the honest limit. Original mode unchanged.

ALGORITHM INTUITION:
  The two sleeves make money from structurally different return drivers
  that rarely fail at the same time. CommoditySat harvests commodity
  momentum (commodities zig when stocks and bonds zag — the 2021-22
  inflation shock is the canonical example) wrapped in a conservative
  80/20 core-satellite so the commodity timing never dominates the
  portfolio. DefensiveRotation is pure ballast: it rotates among
  intermediate Treasuries, TIPS and T-bills by 12-month momentum,
  drifting toward cash when duration is punished. One sleeve grows
  differently; the other protects. The 50/50 blend harvests the
  commodity premium while the ballast sleeve damps the drawdowns that
  commodity exposure brings — which is why the pair's MaxDD (-9.3%)
  is shallower than either sleeve's standalone worst.

WHEN IT WORKS / WHEN IT DOESN'T:
  - Works: inflation/rising-rate regimes where commodities rally while
    bonds fall (2021-22) — CommoditySat's satellite earns while
    DefensiveRotation hides in T-bills/TIPS; the sleeves disagree
    usefully instead of falling together. Also works in dispersed,
    choppy markets where no single timing signal dominates.
  - Doesn't work as well: strong synchronized equity bull markets —
    the blend holds no direct equity momentum sleeve, so a pure
    equity trend (2013-2019, 2024) outruns it; the 7.2% CAGR reflects
    that drag. Correlated panics (Mar 2020) hurt both sleeves at once
    — commodities crashed alongside everything and the ballast's
    monthly rotation was too slow to fully hide.
  - The mix is regime-stable for this pair: it cleared a 70%+
    five-year rolling win rate in the exhaustive search, unlike the
    overnight-based blends whose edge was cost-illusory.

PAPER-UNIQUE ITEMS:
  - There is no paper; this is original research. Design choices from
    the exhaustive search (2026-10-12):
    (a) fixed 50/50 weights (the search's grid over 50/50, 60/40,
    70/30, 80/20 found 50/50 best for this pair on the net ranking);
    (b) daily return blending (not weight blending — the sleeves have
    different universes and different rebalance clocks, so
    weight-level blending is undefined);
    (c) gross ~= net: both sleeves rebalance monthly with low turnover,
    so the 2bp cost haircut barely moves the numbers — the reason this
    pair, not a higher-gross overnight blend, is the implementable
    answer.
  - Sleeve modes are pinned: commsat_8020, defrot_default — the modes
    used in the search.

DRAWDOWN ANATOMY:
  - Blend MaxDD -9.3% (2010-06-30 -> 2026-10-09, net of costs) —
    the shallowest drawdown in the search's top net-of-costs tier.
    Shallower than CommoditySat's standalone worst (Mar 2020
    correlation breakdown, -15% to -25% range for rotation
    strategies) and DefensiveRotation's (-10.40% standalone).
    [observed in validation]
  - Component episodes (from sleeve docstrings):
    * CommoditySat worst: Mar 2020 — correlation breakdown; ranking
      cannot help when every candidate falls together; the cash/bond
      filter triggers with a lag.
    * DefensiveRotation worst: 2022 — the ballast sleeve itself held
      falling duration before rotating to T-bills; still only -10.40%.
  - Mechanism of protection: on any given day the blend's loss is the
    average of two weakly-correlated losses, so a bad commodity day is
    typically offset by a flat-to-positive ballast day and vice versa.
    The blend has no drawdown episode of its own beyond the averaged
    component episodes. [inferred from correlation structure;
    observed MaxDD -9.3%]
  - Lesson: the diversification is structural (commodity futures vs
    Treasury ballast are different risk premia), not statistical — it
    does not depend on an estimated correlation holding up.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search
    "strategy_commsat_defrot.py" — original research row).
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    once the post-2026-10-12 re-run includes this file).
  - Exhaustive search: research/exhaustive_combos_20261012.csv (gross)
    and research/exhaustive_combos_net_20261012.csv (net of costs) —
    this pair's full stats and rolling-window record.
  - Strategy-specific: run `python3 strategy_commsat_defrot.py`.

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
  "needs review" rather than leaving it wrong. The sleeve modes are
  pinned to the search (commsat_8020, defrot_default) — changing a
  sleeve mode invalidates the SOURCE validation numbers. The blend
  weights are part of the mode config; changing them creates a new
  mode, do not silently edit in place.
"""

import numpy as np
import pandas as pd

from algo import Algo
from data.ensure_cache import ensure_cache
from result import AlgoResult
from strategy_commsat import CommoditySatellite
from strategy_defensiverotation import DefensiveRotation

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["AGG", "BIL", "DBC", "GLD", "IEF", "SPY", "TIP", "USO"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["taa_prices.csv"],
}

# ============================================================
# MODE REGISTRY
# ============================================================
MODE_REGISTRY = {
    "commsat_defrot_5050": {
        "label": "CommoditySat / DefensiveRotation 50/50 blend",
        "description": (
            "1/2 CommoditySatellite [commsat_8020] + "
            "1/2 DefensiveRotation [defrot_default]. Fixed-weight daily "
            "return blend. Original research (exhaustive combo search "
            "2026-10-12): 7.2% CAGR / 1.25 Sharpe / -9.3% MaxDD net of "
            "costs — lowest drawdown in the top net-of-costs tier."
        ),
        "sleeves": [
            {"class": "CommoditySatellite", "mode": "commsat_8020", "weight": 0.5},
            {"class": "DefensiveRotation", "mode": "defrot_default", "weight": 0.5},
        ],
        # Ticker roles are per-sleeve; the blend holds no direct
        # positions. Documented here for attribution.
        "tickers": {
            "commsat_universe": "SPY/AGG/DBC/GLD/USO",
            "defrot_universe": "IEF/TIP/BIL",
        },
        "citation": (
            "Original research — exhaustive weighted-combination search "
            "2026-10-12. Components: Stadtmueller-Auer-Schuhmacher "
            "(2024) commodity momentum satellite (strategy_commsat.py); "
            "BestFolio (Oct 2026) Defensive Rotation ballast sleeve "
            "(strategy_defensiverotation.py)."
        ),
    },
    # Extended-window mode (defensive-extension program, Nov 24 2026):
    # identical sleeves, weights and blend formula; each sleeve runs on
    # its own panel (prepare_panel returns the full panel; _run_sleeve
    # subsets to the sleeve's own universe) so BIL — which never enters
    # the commsat sleeve — stops truncating the commsat sleeve's 36m
    # indicators. Track record starts 2009-04-30 (USO + 37 month-ends).
    # Original mode untouched. No pre-2006 crude-oil proxy exists
    # in-panel (USO 2006-04-10 is the earliest crude instrument; GSG
    # 2006-07, PDBC 2014), so Apr 2009 is the honest limit.
    "commsat_defrot_5050_ext": {
        "label": "CommoditySat / DefensiveRotation 50/50 blend (extended window)",
        "description": (
            "1/2 CommoditySatellite [commsat_8020] + "
            "1/2 DefensiveRotation [defrot_default]. Fixed-weight daily "
            "return blend. Same sleeves and formula as "
            "commsat_defrot_5050; per-sleeve panels extend the track "
            "record to 2009-04-30."
        ),
        "sleeves": [
            {"class": "CommoditySatellite", "mode": "commsat_8020", "weight": 0.5},
            {"class": "DefensiveRotation", "mode": "defrot_default", "weight": 0.5},
        ],
        "tickers": {
            "commsat_universe": "SPY/AGG/DBC/GLD/USO",
            "defrot_universe": "IEF/TIP/BIL",
        },
        "citation": (
            "Original research — exhaustive weighted-combination search "
            "2026-10-12 (same as commsat_defrot_5050). Per-sleeve panels "
            "only; sleeves, weights and blend formula unchanged."
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"CommSatDefRot": ["commsat_defrot_5050", "commsat_defrot_5050_ext"]}


# Map registry class names to actual classes for sleeve construction.
_SLEEVE_CLASSES = {
    "CommoditySatellite": CommoditySatellite,
    "DefensiveRotation": DefensiveRotation,
}


# ============================================================
# COMMSAT + DEFENSIVE ROTATION BLEND
# ============================================================
class CommSatDefRot(Algo):
    """Fixed-weight daily return blend of CommoditySat / DefensiveRotation."""

    PRICE_TYPE = "absolute"

    def __init__(self, mode="commsat_defrot_5050", **kwargs):
        super().__init__(**kwargs)
        key = mode.lower()
        if key not in MODE_REGISTRY:
            raise ValueError(f"Unknown CommSatDefRot mode: {mode}")
        self.mode = key
        self.cfg = MODE_REGISTRY[key]
        self.sleeve_specs = self.cfg["sleeves"]
        total_w = sum(s["weight"] for s in self.sleeve_specs)
        if not np.isclose(total_w, 1.0):
            raise ValueError(f"Sleeve weights sum to {total_w}, not 1.0")
        # The blend holds no direct positions; investable is the union
        # of sleeve universes (for data provisioning).
        self.tickers = ["SPY", "AGG", "DBC", "GLD", "USO", "IEF", "TIP", "BIL"]
        self.investable = list(self.tickers)
        self.all_assets = list(self.tickers)

    @classmethod
    def from_registry(cls, mode="commsat_defrot_5050", **kwargs):
        return cls(mode=mode, **kwargs)

    def prepare_panel(self, panel: pd.DataFrame) -> pd.DataFrame:
        # Panel contract for the _ext mode (defensive-extension program,
        # Nov 24 2026): return the FULL untrimmed panel so each sleeve can
        # run on its own universe (see _run_sleeve). The default trim binds
        # on BIL (2007-05-30) and destroys the 2006-04 -> 2007-05 USO/DBC
        # history the commsat sleeve's 36m indicators legitimately need.
        # The original mode keeps the default contract (bit-identical).
        if self.mode.endswith("_ext"):
            return panel
        return super().prepare_panel(panel)

    def _run_sleeve(self, spec, prices_daily):
        """Run one sleeve, return its daily price-relative Series.

        Convention A: each sleeve's run_daily_direct returns B_d[t] =
        weights decided at close t, so the one-day execution lag is
        applied here via shift(1) — exactly as the library runner does.
        (Using res.r directly would let sleeve signals earn the signal
        day's own return = 1-day lookahead inside the blend's synthetic
        prices; fixed 2026-10-13.)
        """
        cls = _SLEEVE_CLASSES[spec["class"]]
        sleeve = cls.from_registry(spec["mode"])
        if self.mode.endswith("_ext"):
            # Per-sleeve panel (defensive-extension program, Nov 24 2026):
            # each sleeve sees only its own universe, so the other
            # sleeve's later-incepting tickers cannot truncate it.
            own = [c for c in sleeve.investable if c in prices_daily.columns]
            prices_daily = prices_daily[own]
        res = sleeve.run_daily_direct(prices_daily)
        r = ((res.B.shift(1) * (res.X - 1)).sum(axis=1) + 1.0).astype(float)
        r.index = pd.to_datetime(r.index)
        return r.sort_index()

    def run_daily_direct(self, prices_daily, initial_wealth=1.0):
        # Run each sleeve independently on its own logic/timing.
        sleeve_rets = []
        for spec in self.sleeve_specs:
            r = self._run_sleeve(spec, prices_daily)
            sleeve_rets.append((spec["weight"], r))

        # Align on common dates (inner join). Sleeves have different
        # warmups: CommoditySat needs 37 months of history, Defensive
        # Rotation 13 months — the overlap starts at CommoditySat's
        # inception.
        common_idx = sleeve_rets[0][1].index
        for _, r in sleeve_rets[1:]:
            common_idx = common_idx.intersection(r.index)
        common_idx = common_idx.sort_values()
        if len(common_idx) == 0:
            raise RuntimeError("CommSatDefRot: no common dates across sleeves")

        # Fixed-weight daily return blend (as in the exhaustive search).
        blended = None
        for w, r in sleeve_rets:
            r_aligned = r.reindex(common_idx).fillna(1.0)
            blended = w * r_aligned if blended is None else blended + w * r_aligned

        # Synthetic single-asset AlgoResult: the "asset" is the blended
        # portfolio itself. X = blended price relatives, B = 1.0, so
        # AlgoResult._recalculate reproduces the blended returns exactly.
        X = pd.DataFrame({"COMMSAT_DEFROT_BLEND": blended}, index=common_idx)
        B = pd.DataFrame({"COMMSAT_DEFROT_BLEND": np.ones(len(blended))}, index=common_idx)

        res = AlgoResult(X, B, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        # S is the runner's Close frame. Sleeves strip to their own
        # universes internally via run_daily_direct.
        return self.run_daily_direct(S)


# ============================================================
# MAIN
# ============================================================
def main():
    from utils_plotting import compute_stats

    px = pd.read_csv(ensure_cache("taa_prices.csv"), index_col="Date", parse_dates=True)
    px = px.ffill()

    for mode in MODE_REGISTRY:
        algo = CommSatDefRot.from_registry(mode)
        res = algo.run_daily_direct(px[algo.investable])
        port = (res.B * (res.X - 1)).sum(axis=1)
        equity = (1 + port).cumprod()
        first = (res.B.sum(axis=1) > 1e-12).idxmax()
        equity = equity.loc[first:]
        stats = compute_stats(equity)
        print(
            f"{mode}: {equity.index[0].date()} -> "
            f"{equity.index[-1].date()}  "
            f"CAGR {stats['CAGR']:.2%} / Sharpe {stats['Sharpe']:.2f} / "
            f"MaxDD {stats['MaxDD']:.2%}"
        )


if __name__ == "__main__":
    main()
