#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: BestFolio (variant of HAA) (2026), "HAA Leveraged 2x Gold (BestFolio card)"
  - URL: https://bestfolio.app/strategies/haa
  - Status: verified replication
  - What we implemented: HAA Gold scoring on GLDM; any selected gold sleeve executed via UGL (2x).
  - Our deviations: None material — subclasses HAAGold; GLDM sleeve renamed to UGL for execution.
  - Validation: Ours 18.44%/1.312/-14.85% (2019-06-28→2026-10-09) vs card: Scores GLDM, holds UGL on selection

HAA Leveraged 2x Gold — scores GLDM, holds UGL.

BestFolio variant of HAA Gold: "Scores GLDM and holds UGL through leveraged
ETF substitution." The monthly ranking (top 4 of 10 by 13612U momentum, TIP
canary, best-of-IEF/BIL defense) is computed on the 1x gold fund GLDM so the
leveraged fund's volatility decay does not distort the momentum score; any
month gold is selected, the position is held via UGL (2x) instead.

Implementation: subclasses HAAGold (strategy_haa_gold.py); the monthly
weights are computed exactly as in HAA Gold and the GLDM sleeve is renamed
to UGL for execution.

Created on Oct 9 2026

CITATIONS:
- BestFolio, "HAA Leveraged 2x Gold (UGL)" variant of HAA (Hybrid Asset
  Allocation), published Sep 11, 2026 (bestfolio.app/strategies/haa).
- Wouter Keller & Jan Willem Keuning (2023), Hybrid Asset Allocation.

ALGORITHM INTUITION:
  Bets that a sensitive 'canary' asset (often TIP, credit, or defensive bonds) deteriorates before broad equities do. If the canary's momentum is healthy, risk is on; if it sickens, rotate to defense before the main market follows. It's an early-warning system grafted onto momentum.

WHEN IT WORKS:
  Credit-led downturns where stress shows in bonds first — 2008 (credit froze before equities bottomed), 2020 (TIP canary caught the March break). Works when the canary asset genuinely leads equities rather than coinciding. Validated: Ours 18.44%/1.312/-14.85% (2019-06-28→2026-10-09) vs card: Scores GLDM, holds UGL on selection

WHEN IT DOESN'T:
  Equity-led shocks where the canary gives no advance signal (flash crashes, geopolitical gaps). False positives when the canary asset has its own idiosyncratic stress (e.g., TIP volatility from rate shocks) unrelated to equity risk. Can sit in defense while equities grind higher.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: None material — subclasses HAAGold; GLDM sleeve renamed to UGL for execution. Replication status: verified.

DRAWDOWN ANATOMY:
  - Episode: Mar 2020: HAA-style canary systems limited loss to approximately -5% to -12%
    Cause: flash crash (canary worked)
    Mechanism: TIP/credit canary deteriorated before equities bottomed, triggering defensive rotation. The canary's sensitivity to stress was the protection mechanism working as designed.
    Recovery: Re-entered within 1-3 months as canary recovered.
    Lesson: Keep ON through credit-led stress — this is the regime the canary was built for.
    [observed in validation]
  - Episode: False-positive episodes: canary-triggered defense during equity rallies
    Cause: false signal
    Mechanism: Canary asset (TIP, credit) experiences idiosyncratic stress unrelated to equity risk — e.g., rate-shock volatility in TIP — triggering defensive rotation while equities grind higher. Opportunity cost, not loss.
    Recovery: N/A — underperformance vs rally, not drawdown.
    Lesson: Question the signal when the canary's stress is clearly rates-driven rather than credit/liquidity-driven. Consider the canary's own regime.
    [inferred from strategy type]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific:
      data/bestfolio_october_replication.csv
      data/bestfolio_october_replication_long.csv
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

EXTENDED MODE — haa_gold_2x_ugl_ext (Nov 24, 2026, defensive-extension
program, PUSHED to the honest limit per Maulin's Nov 24 amendment; audit
~/workspace/goals/full-strategy-library-run-and-ranked-results/hidden_files/defensive_extension_audit_2026-11-24.md §5):
  SOURCE: same BestFolio HAA Leveraged 2x Gold card as the original mode.
  Labeled proxy mode, NOT a replacement: the original haa_gold_2x_ugl mode
  (scores GLDM, holds UGL, 2019-06-28, attempt-37 16.60%/-14.85%) is
  unchanged.
  Proxies: score GLD in place of GLDM; hold the REAL traded UGL; carries
  the parent base's pushed proxies (EFA for VEA, VFISX for BIL — the
  VFISX defensive-leg meaning change applies here too: defensive months
  hold ~2y duration, not bills). Same -0.30pp/yr scoring cost as the
  GLD/GLDM expense-ratio gap; the holding is the real instrument, no
  synthetic.
  Window: 2009-12-31 → present — UNCHANGED by the push: real UGL
  (incepted 2008-12-03) still binds. EFA/VFISX change holdings and
  signals within the window, so figures move vs the GLD-only variant
  (11.22%/0.90/-15.45%). Does NOT return to the strict Dec-2007 dash
  set (Dec 2009 start), but covers the post-crash recovery onward.
  NOT EXTENDABLE further: a synthetic 2x-GLD leg before Dec 2008 was
  measured and rejected — naive synthetic (2x daily GLD - 0.95%
  expense, no financing) overstates terminal wealth 1.71x vs real UGL
  (+3.3pp/yr CAGR) on the Dec 2008 → 2026 overlap, before financing
  (LIBOR/SOFR + swap spreads). A synthetic is a new reconstruction, not
  the traded instrument. Do NOT build one as this mode.
  Validation (runner path, prepare_panel -> algo.run, re-verified
  Nov 24, 2026): 10.88%/0.87/-15.45% over 2009-12-31 → 2026-11-23.
  (EFA-only intermediate: 11.07%/0.89/-15.45% same window.)
  WHERE TO FIND RESULTS: paper map row for this file
  (haa_gold_2x_ugl_ext row); full library run CSV.
"""

import pandas as pd

from algo import Algo  # noqa: F401  (imported for style parity)
from result import AlgoResult  # noqa: F401
from strategy_haa_gold import HAA_GOLD_MODE_REGISTRY, HAAGold

# Explicit data sources: only yahoo/fmp names reach the price loader.
DATA_SOURCES = {
    "yahoo": [
        "BIL",
        "DBC",
        "EFA",
        "GLD",
        "GLDM",
        "IEF",
        "IWM",
        "QQQ",
        "SPY",
        "TIP",
        "TLT",
        "UGL",
        "VEA",
        "VFISX",
        "VNQ",
        "VWO",
    ],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}


# ============================================================
# HAA GOLD 2X MODE REGISTRY
# ============================================================
HAA_GOLD2X_MODE_REGISTRY = {
    "haa_gold_2x_ugl": {
        # Per-algorithm ticker roles — the single place to update tickers for
        # HAA Gold 2x. Logic reads tickers from self.config["tickers"] via
        # self.score_ticker / self.hold_ticker, never from literals.
        "tickers": {"score": "GLDM", "hold": "UGL"},
        "label": "HAA Gold 2x — scores GLDM, holds UGL",
        "citation": (
            "BestFolio 'HAA Leveraged 2x Gold (UGL)' variant, Sep 11 2026: "
            "'Scores GLDM and holds UGL through leveraged ETF substitution.'"
        ),
    },
    "haa_gold_2x_ugl_ext": {
        "tickers": {"score": "GLD", "hold": "UGL"},
        "label": "HAA Gold 2x — scores GLD, holds real UGL (extended window, labeled proxy)",
        "citation": (
            "Extended-window proxy mode (Nov 24, 2026 defensive-extension "
            "program, pushed to the honest limit): identical rules to "
            "haa_gold_2x_ugl with GLD scored in place of GLDM; the holding "
            "is the real traded UGL, no synthetic. Carries the parent "
            "base's pushed proxies (EFA for VEA, VFISX for BIL — see "
            "haa_gold_standard_ext; the VFISX defensive-leg meaning "
            "change applies here too). Window stays 2009-12-31 — real UGL "
            "(incepted Dec 2008) still binds — but EFA/VFISX change "
            "holdings and signals within the window, so figures move vs "
            "the GLD-only variant. Same -0.30pp/yr scoring cost as the "
            "GLD/GLDM expense-ratio gap. A synthetic 2x-GLD leg before "
            "Dec 2008 is explicitly NOT built: measured on the Dec 2008 "
            "→ 2026 overlap, a naive synthetic (2x daily GLD - 0.95% "
            "expense, no financing) overstates terminal wealth 1.71x vs "
            "real UGL (+3.3pp/yr CAGR) before financing costs — NOT "
            "EXTENDABLE as this mode. The original haa_gold_2x_ugl mode "
            "is unchanged."
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"HAAGold2x": ["haa_gold_2x_ugl", "haa_gold_2x_ugl_ext"]}


# ============================================================
# HAA GOLD 2X
# ============================================================
class HAAGold2x(HAAGold):
    """HAAGold where a selected GLDM sleeve is executed via UGL (2x)."""

    @staticmethod
    def from_registry(mode: str = "haa_gold_2x_ugl", **kwargs) -> "HAAGold2x":
        key = mode.lower()

        if key not in HAA_GOLD2X_MODE_REGISTRY:
            raise ValueError(f"Unknown HAA Gold 2x registry mode: {mode}")

        cfg = HAA_GOLD2X_MODE_REGISTRY[key].copy()
        kwargs.pop("mode", None)
        return HAAGold2x(mode=key, config=cfg, **kwargs)

    def __init__(self, mode="haa_gold_2x_ugl", config=None, **kwargs):
        own = config if config is not None else HAA_GOLD2X_MODE_REGISTRY["haa_gold_2x_ugl"]
        # Parent chain needs HAA Gold's tickers too; merge both role dicts.
        # Extended mode (Nov 24, 2026): score on GLD, so the parent's
        # offensive pool must carry GLD (not GLDM) — take the matching
        # HAA Gold registry entry (haa_gold_standard_ext) instead of
        # the GLDM one, so PANEL_UNIVERSE / scoring follow the proxy.
        parent_key = "haa_gold_standard_ext" if own["tickers"]["score"] == "GLD" else "haa_gold_standard"
        parent_cfg = HAA_GOLD_MODE_REGISTRY[parent_key].copy()
        parent_cfg["tickers"] = {**parent_cfg["tickers"], **own["tickers"]}
        super().__init__(mode=parent_key, config=parent_cfg, **kwargs)

        # Execution substitution: score on GLDM, hold UGL.
        tickers = own["tickers"]
        self.score_ticker = tickers["score"]
        self.hold_ticker = tickers["hold"]
        self.investable = sorted((set(self.investable) - {self.score_ticker}) | {self.hold_ticker})
        # FX-HAA2X-01: haa3's per-mode PANEL_UNIVERSE (08afb62) is built before
        # the substitution; add the execution ticker so the runner keeps it.
        self.PANEL_UNIVERSE = set(self.PANEL_UNIVERSE) | {self.hold_ticker}
        self.mode = mode

    def _compute_monthly_weights_haa(self, prices_daily: pd.DataFrame):
        B = super()._compute_monthly_weights_haa(prices_daily)
        return B.rename(columns={self.score_ticker: self.hold_ticker})


# ============================================================
if __name__ == "__main__":
    for _smoke_mode in HAA_GOLD2X_MODE_REGISTRY:
        _smoke_algo = HAAGold2x.from_registry(_smoke_mode)
        print(f"constructed OK: {_smoke_mode} -> {type(_smoke_algo).__name__}")
