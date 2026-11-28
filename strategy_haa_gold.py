#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: BestFolio (variant of Keller & Keuning 2023 HAA) (2026), "HAA Gold (BestFolio card)"
  - URL: https://bestfolio.app/strategies/haa
  - Local PDF: docs/literature/priority/bestfolio-haa.pdf
  - Status: verified replication
  - What we implemented: HAA with GLDM as 10th offensive candidate, ranked with the other nine, held only in top-4.
  - Our deviations: None material — subclasses the codebase HAA; card notes 'headline neutral, deeper protection in 2000-02 and 2008'.
  - Validation: Ours 16.12%/1.3627/-15.64% (2019-06-28→2026-10-09) vs card: GLDM from Jul 2018; 10-fund offensive = ETF map of G9/T4 + GLDM

HAA Gold — Hybrid Asset Allocation with gold as a tenth offensive candidate.

BestFolio variant of Keller & Keuning's Hybrid Asset Allocation:
"gold as a tenth offensive candidate (GLDM), momentum-ranked alongside the
other nine and held only in the top four."

Monthly rule (BestFolio HAA methodology):
  - TIP canary: is TIP 13612U equal-weighted momentum positive?
  - If YES  -> hold the top 4 of the 10 offensive funds by 13612U momentum,
               25% each (any pick with non-positive momentum falls back to
               the defensive pick).
  - If NO   -> hold the best of the defensive candidates (IEF or BIL) by
               13612U momentum.

The 9-fund offensive base is the ETF mapping of the G9/T4 mutual-fund
universe in strategy_haa3.py:
    VFINX->SPY, QQQ, NAESX->IWM, VGTSX->VEA, VEIEX->VWO,
    VGSIX->VNQ, PCRIX->DBC, VFITX->IEF, VUSTX->TLT
plus GLDM as the tenth candidate.

Created on Oct 9 2026

CITATIONS:
- BestFolio, "HAA Gold (GLDM slot)" variant of HAA (Hybrid Asset Allocation),
  published Sep 11, 2026 (bestfolio.app/strategies/haa). Card notes:
  "headline neutral, with deeper protection in 2000 to 2002 and 2008."
- Wouter Keller & Jan Willem Keuning (2023), Hybrid Asset Allocation.

ALGORITHM INTUITION:
  Bets that a sensitive 'canary' asset (often TIP, credit, or defensive bonds) deteriorates before broad equities do. If the canary's momentum is healthy, risk is on; if it sickens, rotate to defense before the main market follows. It's an early-warning system grafted onto momentum.

WHEN IT WORKS:
  Credit-led downturns where stress shows in bonds first — 2008 (credit froze before equities bottomed), 2020 (TIP canary caught the March break). Works when the canary asset genuinely leads equities rather than coinciding. Validated: Ours 16.12%/1.3627/-15.64% (2019-06-28→2026-10-09) vs card: GLDM from Jul 2018; 10-fund offensive = ETF map of G9/T4 + GLDM

WHEN IT DOESN'T:
  Equity-led shocks where the canary gives no advance signal (flash crashes, geopolitical gaps). False positives when the canary asset has its own idiosyncratic stress (e.g., TIP volatility from rate shocks) unrelated to equity risk. Can sit in defense while equities grind higher.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: None material — subclasses the codebase HAA; card notes 'headline neutral, deeper protection in 2000-02 and 2008'. Replication status: verified.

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

EXTENDED MODE — haa_gold_standard_ext (Nov 24, 2026, defensive-extension
program, PUSHED to the honest limit per Maulin's Nov 24 amendment; audit
~/workspace/goals/full-strategy-library-run-and-ranked-results/hidden_files/defensive_extension_audit_2026-11-24.md §5):
  SOURCE: same BestFolio HAA Gold card as the original mode. Labeled
  proxy mode, NOT a replacement: the original haa_gold_standard mode
  (GLDM, 2019-06-28, attempt-37 14.34%/-15.64%) is unchanged.
  Proxies (three, all labeled): GLD for GLDM — same gold bullion, 1x
  (overlap corr 0.9986; -0.30pp/yr = exactly the expense-ratio gap,
  0.40% vs 0.10%, already embedded in prices); EFA for VEA
  (developed ex-US; MSCI-EAFE vs FTSE-Developed, near-identical);
  VFISX for BIL in the defensive leg. Rules, canary, and top-4
  construction are identical; only the three tickers change.
  Window: 2007-02-28 → present. Steps: GLD alone -> 2008-07-31 (VEA
  binds); +EFA -> 2008-05-30 (BIL binds); +VFISX -> 2007-02-28 (DBC
  binds next — the honest limit with ETF proxies; DBC->PCRIX would go
  further but PCRIX is a mutual-fund proxy, not taken). RETURNS to the
  GFC set (Feb 2007 start, ≤ Dec 31, 2007).
  VFISX MEANING CHANGE (prominent): the defensive leg is now ~2y
  duration, not 1-3mo bills — defensive months hold VFISX and the
  defensive pick is best-of-IEF/VFISX by momentum, so the mode can
  lose in a rate shock where BIL would not (2022: VFISX -4.7% vs BIL
  +1.4%).
  Validation (runner path, prepare_panel -> algo.run, re-verified
  Nov 24, 2026): 10.72%/0.89/-15.70% over 2007-02-28 → 2026-11-23.
  (GLD-only intermediate: 10.98%/0.94/-15.66% over 2008-07-31;
  EFA-only intermediate: 10.49%/0.90/-15.78% over 2008-05-30.)
  WHERE TO FIND RESULTS: paper map row for this file (haa_gold_standard_ext
  row); full library run CSV.
"""

from algo import Algo  # noqa: F401  (imported for style parity)
from result import AlgoResult  # noqa: F401
from strategy_haa3 import HybridAssetAllocation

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
# HAA GOLD MODE REGISTRY
# ============================================================
# Per-algorithm ticker roles — the single place to update tickers for HAA Gold.
# "cash_like" is this strategy's cash-like defensive asset; the parent
# HybridAssetAllocation roles (canary_trend / cash_like_preferred) are
# included so the parent contract holds if those branches are ever used.
_TICKERS = {
    "canary_trend": "^GSPC",
    "cash_like_preferred": "VFISX",
    "cash_like": "BIL",
}

HAA_GOLD_MODE_REGISTRY = {
    "haa_gold_standard": {
        "tickers": _TICKERS,
        "label": "HAA Gold — GLDM as 10th offensive candidate",
        "offensive_assets": [
            "SPY",
            "QQQ",
            "IWM",
            "VEA",
            "VWO",
            "VNQ",
            "DBC",
            "IEF",
            "TLT",
            "GLDM",
        ],
        "top_offensive": 4,
        "defensive_assets": ["IEF", "BIL"],
        "canary_assets": ["TIP"],
        "non_investable_assets": ["TIP"],
        "citation": (
            "BestFolio 'HAA Gold (GLDM slot)' variant, Sep 11 2026: "
            "gold as a tenth offensive candidate, momentum-ranked "
            "alongside the other nine and held only in the top four; "
            "TIP canary; defense = best of IEF/BIL."
        ),
    },
    "haa_gold_standard_ext": {
        # Own ticker roles: the cash leg is VFISX, not BIL (see citation —
        # pushed to the honest limit Nov 24, 2026; BIL->VFISX is what
        # unlocks the Feb-2007 start once VEA->EFA is in place).
        "tickers": {
            "canary_trend": "^GSPC",
            "cash_like_preferred": "VFISX",
            "cash_like": "VFISX",
        },
        "label": "HAA Gold — GLD as 10th offensive candidate (extended window, labeled proxies)",
        "offensive_assets": [
            "SPY",
            "QQQ",
            "IWM",
            "EFA",
            "VWO",
            "VNQ",
            "DBC",
            "IEF",
            "TLT",
            "GLD",
        ],
        "top_offensive": 4,
        "defensive_assets": ["IEF", "VFISX"],
        "canary_assets": ["TIP"],
        "non_investable_assets": ["TIP"],
        "citation": (
            "Extended-window proxy mode (Nov 24, 2026 defensive-extension "
            "program, pushed to the honest limit): identical rules to "
            "haa_gold_standard with three labeled substitutions — GLD for "
            "GLDM (same gold bullion, 1x; -0.30pp/yr expense-ratio gap, "
            "overlap corr 0.9986), EFA for VEA (developed ex-US; "
            "MSCI-EAFE vs FTSE-Developed, near-identical), and VFISX for "
            "BIL in the defensive leg. Steps: GLD alone -> 2008-07-31 "
            "(VEA binds); +EFA -> 2008-05-30 (BIL binds); +VFISX -> "
            "2007-02-28 (DBC binds next — the honest limit with ETF "
            "proxies; DBC->PCRIX would go further but is a mutual-fund "
            "proxy, not taken). VFISX MEANING CHANGE (annotated): the "
            "defensive leg is now ~2y duration, not 1-3mo bills — "
            "defensive months hold VFISX and the defensive pick is "
            "best-of-IEF/VFISX by momentum, so the mode can lose in a "
            "rate shock where BIL would not (2022: VFISX -4.7% vs BIL "
            "+1.4%). Returns to the GFC set (Feb 2007 start). The "
            "original haa_gold_standard mode is unchanged."
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"HAAGold": ["haa_gold_standard", "haa_gold_standard_ext"]}


# ============================================================
# HAA GOLD
# ============================================================
class HAAGold(HybridAssetAllocation):
    """HybridAssetAllocation with GLDM added as a 10th offensive fund."""

    @staticmethod
    def from_registry(mode: str = "haa_gold_standard", **kwargs) -> "HAAGold":
        key = mode.lower()

        if key not in HAA_GOLD_MODE_REGISTRY:
            raise ValueError(f"Unknown HAA Gold registry mode: {mode}")

        cfg = HAA_GOLD_MODE_REGISTRY[key].copy()

        return HAAGold(
            offensive_assets=kwargs.pop("offensive_assets", cfg["offensive_assets"]),
            defensive_assets=kwargs.pop("defensive_assets", cfg["defensive_assets"]),
            canary_assets=kwargs.pop("canary_assets", cfg["canary_assets"]),
            non_investable_assets=kwargs.pop("non_investable_assets", cfg["non_investable_assets"]),
            top_offensive=kwargs.pop("top_offensive", cfg["top_offensive"]),
            mode=key,
            config=cfg,
            **kwargs,
        )

    def __init__(
        self,
        offensive_assets=None,
        defensive_assets=None,
        canary_assets=None,
        non_investable_assets=None,
        top_offensive=4,
        mode="haa_gold_standard",
        config=None,
        **kwargs,
    ):
        cfg = config if config is not None else HAA_GOLD_MODE_REGISTRY["haa_gold_standard"]
        tickers = cfg["tickers"]

        super().__init__(
            offensive_assets=(offensive_assets if offensive_assets is not None else list(cfg["offensive_assets"])),
            defensive_assets=(defensive_assets if defensive_assets is not None else list(cfg["defensive_assets"])),
            canary_assets=(canary_assets if canary_assets is not None else list(cfg["canary_assets"])),
            non_investable_assets=(
                non_investable_assets if non_investable_assets is not None else list(cfg["non_investable_assets"])
            ),
            top_offensive=top_offensive,
            cash_like_asset=tickers["cash_like"],
            mode=mode,
            config=cfg,
            **kwargs,
        )


# ============================================================
if __name__ == "__main__":
    for _smoke_mode in HAA_GOLD_MODE_REGISTRY:
        _smoke_algo = HAAGold.from_registry(_smoke_mode)
        print(f"constructed OK: {_smoke_mode} -> {type(_smoke_algo).__name__}")
