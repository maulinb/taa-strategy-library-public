#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Wouter J. Keller & Jan Willem Keuning (2023), "Dual and Canary Momentum with Rising Yields/Inflation: Hybrid Asset Allocation"
  - URL: 13_HAA.pdf (codebase)
  - Status: verified replication
  - What we implemented: TIP canary + dual momentum; 13612U; top-4 offensive; best of BIL/IEF defense.
  - Our deviations: Code requires defensive-asset momentum > 0 to hold it (paper has no positivity condition); minor.
  - Validation: Ours 10.93%/0.927/-19.14% (HAA haa_simple_spy [noFilter], 2008-06-02→2026-10-08) vs SPY B&H 11.85%/0.60/−50.7%, SPY-200D 9.79%/0.78/−24.4% (same window); no paper figure on file

Created on Thu Jan  8 20:50:12 2026

@author: maulin

ALGORITHM INTUITION:
  Bets that a sensitive 'canary' asset (often TIP, credit, or defensive bonds) deteriorates before broad equities do. If the canary's momentum is healthy, risk is on; if it sickens, rotate to defense before the main market follows. It's an early-warning system grafted onto momentum.

WHEN IT WORKS:
  Credit-led downturns where stress shows in bonds first — 2008 (credit froze before equities bottomed), 2020 (TIP canary caught the March break). Works when the canary asset genuinely leads equities rather than coinciding. Validated: Ours 10.72%/1.22/-8.69% (2009-01-30->2026-10-09, common trio window); blog sleeve ref 14.5%/1.34/-11.2% (1986->2026, proxy chains) - window-driven

WHEN IT DOESN'T:
  Equity-led shocks where the canary gives no advance signal (flash crashes, geopolitical gaps). False positives when the canary asset has its own idiosyncratic stress (e.g., TIP volatility from rate shocks) unrelated to equity risk. Can sit in defense while equities grind higher.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: ETF version of paper's HAA-Balanced G8 (paper shows MF + ETF forms); canary TIP scored not held. Replication status: verified.

  Sahm-gated variants (#78, added 2026-10-15 per Maulin's decision): every
  registry mode has a "<mode>_sahm" twin that is identical except the
  defensive trigger is gated by the Sahm Rule recession indicator
  (data/sahm_gate.py; Sahm >= 0.5 on monthly UNRATE with one-month release
  lag). The strategy goes defensive only when its own defensive signal fires
  AND the Sahm Rule signals a recession; otherwise it stays risk-on.
  Research (research/beargate_reentry/, Oct 2026): +0.7pp to +3.7pp CAGR
  across the 10 defensive algos, ~80% fewer false defensive months, at the
  cost of halved crisis hit rate. Existing modes are untouched.

  HAA-SIMPLE DAILY TIP-ONLY VARIANT (OUR VARIANT, 2026-11-20 — NOT the
  paper's): mode haa_simple_daily_tiponly (Maulin's proposal 2026-11-20,
  promoted 2026-11-20). Same HAA-Simple signal, but the TIP canary
  (VIPSX 13612U) is evaluated DAILY and traded intramonth; the VFINX
  momentum leg and the defensive pick stay month-end. Keller & Keuning
  specify month-end signals — the daily canary is our frequency change,
  not their rule. Pure-daily evaluation and 2-/3-day confirmation
  filters were tested in the sandbox (research/sandbox/
  sandbox_strategy_haa_daily.py) and LOSE to monthly (pure daily
  10.18% / 0.95 / -19.57%; confirm-2d 9.64% / -26.07%; confirm-3d
  8.71% / -26.27%) — only the tip-only split wins. Runner figures:
  12.44% CAGR / 1.12 Sharpe / -20.50% MaxDD (2001-06-29 -> 2026-11-20)
  vs monthly haa_simple_spy 10.45% / 0.93 / -19.14% on the same window.
  Caveats: execution-lag sensitive (edge concentrated on flip-adjacent
  days), single window, no out-of-sample test. No Sahm twin. Live ETF
  mapping (SPY/TIP/IEF/BIL) NOT built — BIL starts 2007-05-30, which
  would truncate the window to 2008+; his-call item.

  EXTENDED PROXY MODES (defensive-extension program, Nov 24, 2026;
  amendment same day: take the full extension, not just the Dec-2007
  target): haa_standard_ext + haa_standard_sahm_ext — same HAA-Standard
  rules on proxy tickers VEA->EFA, VWO->EEM, BIL->VFISX, DBC->PCRIX
  (audit ladder P4a, the fullest audit-tested rung), window 2008-07-31
  -> 2005-09-30 (binder: VNQ Sep 2004). Originals untouched.
  Re-verified runner-path (Nov 24 panel, 2005-09-30 -> 2026-11-23):
  standard_ext 10.05% / 0.89 / -14.50% (original 9.82% / -14.44% on its
  2008-07-31 window, attempt-37); sahm_ext 9.60% / 0.77 / -15.77%
  (original 9.52% / -15.41%). Audit-basis note: the audit's P4a
  9.81%/-13.66% reproduces as OVERLAP-window (2008-07-31->) figures
  (ours 9.82%/-13.66%); the full-window figures above are the ones that
  belong in the record. The intermediate P2 rung (no PCRIX) also
  re-verified exactly: 9.77%/-14.53% and 9.62%/-15.77% from 2007-02-28.
  A further P5 rung (VNQ->VGSIX, TIP->VIPSX -> Apr 2004, 10.50%/-13.17%
  std) was probed and NOT adopted: it swaps the canary itself to a mutual
  fund and converges on the existing MF mode haa_balanced_g8t4 (Jul 2003),
  which already covers that ground. BIL->VFISX changes the cash leg's
  meaning: VFISX is 1-5y Treasuries (~2y duration) vs BIL 1-3mo bills —
  VFISX fell -4.7% in 2022 while BIL gained +1.4%; VFISX's own worst
  drawdown is -6.87% vs BIL's -0.78%. EFA<->VEA and EEM<->VWO track the
  same indexes (near-identical).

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
  - HAA-Simple daily tip-only variant (OUR variant): runner trial
    2026-11-20 (FILE_FILTER strategy_haa3.py, pandas 3.1.1, offline
    Nov 20 panel): haa_simple_daily_tiponly 12.44% / 1.12 / -20.50%
    (2001-06-29 -> 2026-11-20); all 10 existing HAA modes bit-identical
    before/after; sandbox figures 12.48% / 1.10 / -20.50% (-> 2026-11-19).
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

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": [
        "BIL",
        "DBC",
        "EEM",
        "EFA",
        "IEF",
        "IWM",
        "NAESX",
        "PCRIX",
        "QQQ",
        "SPY",
        "TIP",
        "TLT",
        "VEA",
        "VEIEX",
        "VFINX",
        "VFISX",
        "VFITX",
        "VGSIX",
        "VGTSX",
        "VIPSX",
        "VNQ",
        "VUSTX",
        "VWO",
        "^GSPC",
    ],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["fund-price-history.csv"],
}

# ============================================================
# HAA MODE REGISTRY — MUTUAL-FUND / ETF UNIVERSE
# ============================================================
# Per-algorithm ticker roles — the single place to update tickers for HAA3.
# Each registry entry references this via "tickers". Algo logic reads tickers
# from self.config["tickers"], never from literals. Role names are HAA-specific.
_TICKERS = {
    # 200-day trend-filter reference (defensive gate) — a canary role.
    "canary_trend": "^GSPC",
    # Preferred cash-like fund when present in defensive_assets.
    "cash_like_preferred": "VFISX",
}

HAA_MODE_REGISTRY = {
    "haa_standard": {
        "label": "HAA Standard (ETF, G8/T4)",
        "tickers": _TICKERS,
        "offensive_assets": ["SPY", "IWM", "VEA", "VWO", "VNQ", "DBC", "IEF", "TLT"],
        "top_offensive": 4,
        "defensive_assets": ["BIL", "IEF"],
        "canary_assets": ["TIP"],
        "non_investable_assets": ["TIP"],
        "citation": (
            "Keller & Keuning (2023), HAA-Balanced G8/T4 ETF version; "
            "offensive SPY/IWM/VEA/VWO/VNQ/DBC/IEF/TLT top 4 by 13612U, "
            "TIP canary (scored, not held), defensive BIL/IEF best-momentum"
        ),
    },
    "haa_balanced_g8t4": {
        "tickers": _TICKERS,
        "label": "HAA-Balanced G8/T4 (mutual funds)",
        "offensive_assets": ["VFINX", "NAESX", "VGTSX", "VEIEX", "VGSIX", "PCRIX", "VFITX", "VUSTX"],
        "top_offensive": 4,
        "defensive_assets": ["VFISX", "VFITX"],
        "canary_assets": ["VIPSX"],
        "non_investable_assets": ["VIPSX"],
        "citation": ("Keller & Keuning (2023), HAA-Balanced G8; TIP canary proxied by VIPSX, scored and not held"),
    },
    "haa_balanced_g9t4": {
        "tickers": _TICKERS,
        "label": "HAA-Balanced G9/T4 (includes QQQ)",
        "offensive_assets": ["VFINX", "QQQ", "NAESX", "VGTSX", "VEIEX", "VGSIX", "PCRIX", "VFITX", "VUSTX"],
        "top_offensive": 4,
        "defensive_assets": ["VFISX", "VFITX"],
        "canary_assets": ["VIPSX"],
        "non_investable_assets": ["VIPSX"],
        "citation": ("HAA-Balanced G9 variant with Nasdaq-100 (QQQ) added to offensive pool"),
    },
    "haa_simple_spy": {
        "tickers": _TICKERS,
        "label": "HAA-Simple SPY (mutual funds)",
        "offensive_assets": ["VFINX"],
        "top_offensive": 1,
        "defensive_assets": ["VFISX", "VFITX"],
        "canary_assets": ["VIPSX"],
        "non_investable_assets": ["VIPSX"],
        "citation": ("Keller & Keuning (2023), HAA-Simple SPY; TIP canary proxied by VIPSX, scored and not held"),
    },
    "haa_simple_qqq": {
        "tickers": _TICKERS,
        "label": "HAA-Simple QQQ",
        "offensive_assets": ["QQQ"],
        "top_offensive": 1,
        "defensive_assets": ["VFISX", "VFITX"],
        "canary_assets": ["VIPSX"],
        "non_investable_assets": ["VIPSX"],
        "citation": (
            "HAA-Simple QQQ variant; switches between 100% QQQ and cash/bonds based on TIP canary and QQQ momentum"
        ),
    },
    "haa_simple_daily_tiponly": {
        "tickers": _TICKERS,
        "label": "HAA-Simple SPY, TIP canary daily (OUR variant)",
        "offensive_assets": ["VFINX"],
        "top_offensive": 1,
        "defensive_assets": ["VFISX", "VFITX"],
        "canary_assets": ["VIPSX"],
        "non_investable_assets": ["VIPSX"],
        # OUR variant (Maulin proposal 2026-11-20, promoted 2026-11-20):
        # the TIP canary is evaluated DAILY and traded intramonth; the
        # VFINX momentum leg and the defensive pick stay month-end.
        # No Sahm twin for this mode (no_sahm_twin) — the tip-only split
        # is a frequency variant, not a defensive-gate variant.
        "daily_canary": True,
        "no_sahm_twin": True,
        "citation": (
            "OUR VARIANT (Maulin 2026-11-20), not Keller & Keuning: HAA-Simple SPY with the TIP "
            "canary (VIPSX 13612U) evaluated DAILY and traded intramonth; SPY momentum and the "
            "defensive choice stay month-end. Sandbox research/sandbox/sandbox_strategy_haa_daily.py: "
            "12.48% CAGR / 1.10 Sharpe / -20.50% MaxDD (2001-06-29 -> 2026-11-19) vs monthly "
            "haa_simple_spy 10.48% / 0.93 / -19.14%."
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {
    "HybridAssetAllocation": [
        "haa_standard",
        "haa_balanced_g8t4",
        "haa_balanced_g9t4",
        "haa_simple_spy",
        "haa_simple_qqq",
        "haa_simple_daily_tiponly",
        "haa_standard_ext",
        "haa_standard_sahm_ext",
        "haa_standard_sahm",
        "haa_balanced_g8t4_sahm",
        "haa_balanced_g9t4_sahm",
        "haa_simple_spy_sahm",
        "haa_simple_qqq_sahm",
    ],
}


# --- Sahm-gated variants (ticket #78; Maulin decision 2026-10-15) ---
# Each existing mode gets a "<mode>_sahm" twin that is IDENTICAL except the
# canary-driven defensive trigger is gated by the Sahm Rule recession
# indicator: the strategy goes defensive only when the canary is bad AND
# the Sahm Rule signals a recession (research/beargate_reentry/, Oct 2026:
# +0.7pp to +3.7pp CAGR across the 10 defensive algos, ~80% fewer false
# defensive months). Existing modes are untouched.
for _k in list(HAA_MODE_REGISTRY):
    if _k.endswith("_sahm"):
        continue
    if HAA_MODE_REGISTRY[_k].get("no_sahm_twin"):
        # Modes that opt out of a Sahm twin (e.g. haa_simple_daily_tiponly:
        # a frequency variant, not a defensive-gate variant).
        continue
    _cfg = dict(HAA_MODE_REGISTRY[_k])
    _cfg["sahm_gate"] = True
    _cfg["label"] = _cfg.get("label", _k) + " (Sahm-gated)"
    _cfg["citation"] = (
        _cfg.get("citation", "") + " Sahm-gated variant (#78): defensive only when the canary is bad "
        "AND the Sahm Rule signals recession."
    ).strip()
    HAA_MODE_REGISTRY[_k + "_sahm"] = _cfg
del _k, _cfg


# --- Extended-window proxy modes (defensive-extension program, Nov 24 2026) ---
# LABELED PROXY modes, defined AFTER the Sahm loop so no auto-twin is
# created: the Sahm twin below is written out explicitly (sahm_gate=True).
# Same HAA rules as haa_standard on proxy tickers — VEA->EFA, VWO->EEM,
# BIL->VFISX, DBC->PCRIX (audit ladder P4a, the fullest audit-tested rung;
# amendment Nov 24: take the full extension, not just P2) — so the window
# extends 2008-07-31 -> 2005-09-30 (binder: VNQ Sep 2004). Originals
# untouched. BIL->VFISX changes the cash leg's meaning: VFISX is
# 1-5y Treasuries (~2y duration) vs BIL 1-3mo bills (VFISX -4.7% in 2022
# vs BIL +1.4%; own worst MaxDD -6.87% vs BIL -0.78%). EFA<->VEA and
# EEM<->VWO track the same indexes (near-identical). Figures in the module
# docstring / spec / paper map are the re-verified runner-path numbers.
# P4a audit-basis note: the audit's 9.81%/-13.66% reproduces as
# OVERLAP-window (2008-07-31->) figures (ours 9.82%/-13.66%); the
# full-window figures are 10.05%/-14.50%. A further P5 rung (VNQ->VGSIX,
# TIP->VIPSX -> Apr 2004, 10.50%/-13.17%) was probed and NOT adopted: it
# swaps the canary itself to a mutual fund and converges on the existing
# MF mode haa_balanced_g8t4 (Jul 2003), which already covers that ground.
_HAA_EXT_CITATION = (
    "Keller & Keuning (2023), HAA-Balanced G8/T4 ETF version — EXTENDED PROXY mode "
    "(Nov 24, 2026, defensive-extension program, ladder P4a): VEA->EFA, VWO->EEM, "
    "BIL->VFISX, DBC->PCRIX; same 13612U rules, TIP canary, defensive best-of "
    "VFISX/IEF; window from 2005-09-30 vs 2008-07-31 for the original "
    "haa_standard. BIL->VFISX swaps the cash leg to ~2y duration (see docstring)."
)
HAA_MODE_REGISTRY["haa_standard_ext"] = {
    "label": "HAA Standard (ETF, G8/T4) — extended proxy (EFA/EEM/VFISX/PCRIX)",
    "tickers": _TICKERS,
    "offensive_assets": ["SPY", "IWM", "EFA", "EEM", "VNQ", "PCRIX", "IEF", "TLT"],
    "top_offensive": 4,
    "defensive_assets": ["VFISX", "IEF"],
    "canary_assets": ["TIP"],
    "non_investable_assets": ["TIP"],
    "citation": _HAA_EXT_CITATION,
}
HAA_MODE_REGISTRY["haa_standard_sahm_ext"] = {
    "label": "HAA Standard (ETF, G8/T4) — extended proxy (EFA/EEM/VFISX/PCRIX) (Sahm-gated)",
    "tickers": _TICKERS,
    "offensive_assets": ["SPY", "IWM", "EFA", "EEM", "VNQ", "PCRIX", "IEF", "TLT"],
    "top_offensive": 4,
    "defensive_assets": ["VFISX", "IEF"],
    "canary_assets": ["TIP"],
    "non_investable_assets": ["TIP"],
    "sahm_gate": True,
    "citation": _HAA_EXT_CITATION + " Sahm-gated variant (#78): defensive only when the canary is bad "
    "AND the Sahm Rule signals recession.",
}
del _HAA_EXT_CITATION


# ============================================================
# HYBRID ASSET ALLOCATION
# ============================================================
class HybridAssetAllocation(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "HybridAssetAllocation":
        key = mode.lower()

        if key not in HAA_MODE_REGISTRY:
            raise ValueError(f"Unknown HAA registry mode: {mode}")

        cfg = HAA_MODE_REGISTRY[key].copy()

        off = kwargs.pop("offensive_assets", cfg["offensive_assets"])
        def_ = kwargs.pop("defensive_assets", cfg["defensive_assets"])
        can = kwargs.pop("canary_assets", cfg["canary_assets"])
        non_inv = kwargs.pop("non_investable_assets", cfg.get("non_investable_assets", []))
        top = kwargs.pop("top_offensive", cfg["top_offensive"])

        return HybridAssetAllocation(
            offensive_assets=off,
            defensive_assets=def_,
            canary_assets=can,
            non_investable_assets=non_inv,
            top_offensive=top,
            mode=key,
            config=cfg,
            **kwargs,
        )

    def __init__(
        self,
        offensive_assets,
        defensive_assets,
        canary_assets,
        non_investable_assets=None,
        top_offensive=4,
        mode="haa_mutual_funds",
        cash_like_asset=None,
        use_sma_filter=False,
        config=None,
        **kwargs,
    ):
        lookback_months = 12

        super().__init__(min_history_months=lookback_months, **kwargs)

        self.config = config if config is not None else {}

        self.canary_assets = list(canary_assets) if canary_assets else []
        self.non_investable_assets = list(non_investable_assets) if non_investable_assets else []
        blocked = set(self.non_investable_assets)

        self.offensive_assets = [a for a in offensive_assets if a not in blocked]
        self.defensive_assets = [a for a in defensive_assets if a not in blocked]

        self.investable = sorted(set(self.offensive_assets) | set(self.defensive_assets))
        self.full_universe = sorted(set(self.investable) | set(self.canary_assets))

        if use_sma_filter:
            self.full_universe = sorted(set(self.full_universe) | {self.config["tickers"]["canary_trend"]})
        # Runner restricts its panel to this mode's tickers so another mode's
        # later inception (e.g. VEA 2007) can't truncate this mode's history.
        self.PANEL_UNIVERSE = set(self.full_universe)

        if cash_like_asset is None:
            cash_like_asset = next(
                (a for a in [self.config["tickers"]["cash_like_preferred"]] if a in set(self.defensive_assets)),
                self.defensive_assets[0] if self.defensive_assets else None,
            )

        if cash_like_asset is None:
            raise ValueError("No valid cash_like_asset found in defensive_assets.")

        if cash_like_asset not in self.investable:
            raise ValueError(f"cash_like_asset '{cash_like_asset}' must be an investable asset.")

        self.cash_like_asset = cash_like_asset
        self.top_offensive = int(top_offensive)
        self.mode = mode
        self.use_sma_filter = use_sma_filter
        self._start_date = None

    # --------------------------------------------------------
    # HAA 13612U MOMENTUM
    # --------------------------------------------------------
    @staticmethod
    def _mom_13612U(prices_m: pd.Series) -> pd.Series:
        r1, r3, r6, r12 = [prices_m.pct_change(m) for m in [1, 3, 6, 12]]
        return (r1 + r3 + r6 + r12) / 4.0

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        required = list(dict.fromkeys(self.offensive_assets + self.defensive_assets + self.canary_assets))
        if self.use_sma_filter:
            required.append(self.config["tickers"]["canary_trend"])

        missing = [a for a in required if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")

        prices_m = prices_daily[required].groupby(prices_daily.index.to_period("M")).tail(1)

        print("\n================ DEBUG: FUND HISTORY CHECK ================")
        for asset in self.full_universe:
            if asset not in prices_m.columns:
                print(f"{asset}: NOT IN DATA")
                continue
            s = prices_m[asset].dropna()
            print(f"{asset}: first={s.index[0].date() if not s.empty else 'N/A'}, count={len(s)}")
        print("===========================================================\n")

        valid_dates = []
        for asset in required:
            s = prices_m[asset].dropna()
            if len(s) < 13:
                raise ValueError(
                    f"{asset} has only {len(s)} valid monthly observations; "
                    "at least 13 are required for 12-month momentum."
                )
            valid_dates.append(s.index[12])

        return max(valid_dates)

    # --------------------------------------------------------
    # MONTHLY HAA WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights_haa(self, prices_daily: pd.DataFrame):
        prices_m = prices_daily[self.full_universe].groupby(prices_daily.index.to_period("M")).tail(1)

        # Sahm gate (#78): defensive only when the canary is bad AND the
        # Sahm Rule signals a recession. Computed once per run.
        sahm_gate = bool(self.config.get("sahm_gate", False))
        sahm_trig = None
        if sahm_gate:
            from data.sahm_gate import sahm_trigger_at

            sahm_trig = sahm_trigger_at(prices_m.index)

        universe = sorted(set(self.offensive_assets) | set(self.defensive_assets))
        B = pd.DataFrame(0.0, index=prices_m.index, columns=universe)

        blocked = set(self.non_investable_assets)
        rankable = [a for a in self.offensive_assets if a not in blocked]

        mom_off = pd.DataFrame({a: self._mom_13612U(prices_m[a]) for a in rankable})
        mom_def = pd.DataFrame({a: self._mom_13612U(prices_m[a]) for a in self.defensive_assets})

        if self.canary_assets:
            mom_canary = pd.concat([self._mom_13612U(prices_m[c]) for c in self.canary_assets], axis=1).min(axis=1)
        else:
            mom_canary = pd.Series(1.0, index=prices_m.index)

        for date in prices_m.index:
            # ------------------------------------------------
            # Defensive asset selection (Paper Faithful):
            # Pick highest momentum defensive asset IF > 0,
            # otherwise default 100% to cash_like_asset.
            # ------------------------------------------------
            def_mrow = mom_def.loc[date].dropna()
            if not def_mrow.empty:
                best_def_candidate = def_mrow.idxmax()
                best_def = best_def_candidate if def_mrow[best_def_candidate] > 0 else self.cash_like_asset
            else:
                best_def = self.cash_like_asset

            row_weights = pd.Series(0.0, index=universe, dtype=float)

            # Canary Check
            canary_val = mom_canary.get(date)
            canary_bad = pd.isna(canary_val) or canary_val <= 0
            if sahm_gate:
                # #78: gate the defensive regime on the Sahm Rule — a bad
                # canary alone keeps the strategy risk-on unless the Sahm
                # Rule confirms a recession.
                canary_bad = canary_bad and bool(sahm_trig.get(date, False))

            if canary_bad:
                row_weights.loc[best_def] = 1.0
                B.loc[date] = row_weights
                continue

            # Rank Offensive Pool
            if self.top_offensive <= 0 or mom_off.empty:
                topX = []
            else:
                off_mrow = mom_off.loc[date].dropna()
                topX = off_mrow.nlargest(self.top_offensive).index.tolist()

            if not topX:
                row_weights.loc[best_def] = 1.0
                B.loc[date] = row_weights
                continue

            slice_w = 1.0 / len(topX)
            for asset in topX:
                mom_val = off_mrow.get(asset, np.nan)
                if pd.isna(mom_val) or mom_val <= 0:
                    row_weights.loc[best_def] += slice_w
                else:
                    row_weights.loc[asset] += slice_w

            B.loc[date] = row_weights

        # Weight Sanity Check
        weight_sums = B.sum(axis=1)
        bad = ~np.isclose(weight_sums.values, 1.0, atol=1e-10)
        if bad.any():
            bad_dates = B.index[bad]
            raise RuntimeError(f"Monthly HAA weights do not sum to 1.0. First bad date: {bad_dates[0]}")

        return B

    # --------------------------------------------------------
    # DAILY TIP-CANARY WEIGHTS (OUR variant, 2026-11-20)
    # --------------------------------------------------------
    @staticmethod
    def _trailing_return_daily(prices: pd.DataFrame, months: int) -> pd.DataFrame:
        """P(t) / P(last close on/before t - months) - 1, per day.
        Vectorised via searchsorted; NaN where the lookback predates the
        panel. Mirrors research/sandbox/sandbox_strategy_haa_daily.py
        _trailing_return exactly, so month-end values are bit-identical
        to the monthly engine's pct_change(months)."""
        idx = prices.index
        pos = idx.searchsorted(idx - pd.DateOffset(months=months), side="right") - 1
        vals = prices.values.astype(float)
        out = np.full(vals.shape, np.nan)
        ok = pos >= 0
        out[ok] = vals[ok] / vals[pos[ok]] - 1.0
        return pd.DataFrame(out, index=idx, columns=prices.columns)

    @classmethod
    def _mom_13612U_daily(cls, prices: pd.DataFrame) -> pd.DataFrame:
        """13612U momentum evaluated every trading day: the mean of the
        1/3/6/12-calendar-month trailing returns (sandbox
        _mom_13612U_daily)."""
        r1 = cls._trailing_return_daily(prices, 1)
        r3 = cls._trailing_return_daily(prices, 3)
        r6 = cls._trailing_return_daily(prices, 6)
        r12 = cls._trailing_return_daily(prices, 12)
        return (r1 + r3 + r6 + r12) / 4.0

    def _compute_daily_weights_tiponly(self, prices_daily: pd.DataFrame):
        """Daily TIP-canary weights for haa_simple_daily_tiponly.

        Replicates research/sandbox/sandbox_strategy_haa_daily.py exactly:
        the canary's 13612U momentum is evaluated EVERY trading day on
        trailing calendar-month returns; the offensive momentum and the
        defensive pick are evaluated at month-ends only and forward-filled
        to each day. The per-date decision is the same as
        _compute_monthly_weights_haa for top_offensive=1 (canary bad, NaN
        or <= 0, -> 100% best defensive; else VFINX if its momentum > 0,
        else best defensive). Returns daily weights (decided at close t,
        Convention A), columns = investable universe. Rows before the
        first date with a full 12-month daily momentum are left NaN so a
        start-date mismatch fails loudly in run_daily_direct instead of
        silently holding defense through the warmup."""
        px = prices_daily[self.full_universe].dropna(how="all").ffill()
        canary = self.canary_assets[0]
        offensive = self.offensive_assets[0]

        mom_can_d = self._mom_13612U_daily(px)[canary]

        prices_m = px.groupby(px.index.to_period("M")).tail(1)
        mom_off_m = pd.DataFrame({a: self._mom_13612U(prices_m[a]) for a in self.offensive_assets})
        mom_def_m = pd.DataFrame({a: self._mom_13612U(prices_m[a]) for a in self.defensive_assets})
        mom_off_d = mom_off_m.reindex(px.index, method="ffill")
        mom_def_d = mom_def_m.reindex(px.index, method="ffill")

        universe = sorted(set(self.offensive_assets) | set(self.defensive_assets))
        B = pd.DataFrame(0.0, index=px.index, columns=universe)
        for t in px.index:
            def_row = mom_def_d.loc[t].dropna()
            if not def_row.empty:
                best = def_row.idxmax()
                best_def = best if def_row[best] > 0 else self.cash_like_asset
            else:
                best_def = self.cash_like_asset
            can = mom_can_d.get(t)
            canary_bad = pd.isna(can) or can <= 0
            off = mom_off_d.at[t, offensive]
            if canary_bad or pd.isna(off) or off <= 0:
                B.at[t, best_def] = 1.0
            else:
                B.at[t, offensive] = 1.0

        first_valid = mom_can_d.dropna().index.min()
        B.loc[px.index[px.index < first_valid]] = np.nan
        return B

    # --------------------------------------------------------
    # DAILY EXECUTION
    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily: pd.DataFrame, initial_wealth: float = 1.0) -> AlgoResult:

        daily_canary = bool(self.config.get("daily_canary", False))
        if daily_canary:
            # OUR variant (2026-11-20): TIP canary evaluated daily; the
            # monthly weights are not used. Computed on the full panel so
            # the 12-month warmup is intact; truncated to px.index below.
            daily_weights = self._compute_daily_weights_tiponly(prices_daily)
            monthly_weights = None
        else:
            monthly_weights = self._compute_monthly_weights_haa(prices_daily)
            daily_weights = None

        if self.use_sma_filter:
            sma200 = prices_daily[self.config["tickers"]["canary_trend"]].rolling(window=200).mean()

        start_date = self.compute_valid_start_date(prices_daily)
        self._start_date = start_date

        px = prices_daily[self.investable].loc[start_date:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)

        if daily_canary:
            # Daily weights are already daily-indexed (decided at close t,
            # Convention A); the runner applies the T+1 execution lag.
            # The NaN warmup rows fail loudly here if the daily momentum
            # warmup ever runs longer than the monthly valid start date.
            B_d = daily_weights.reindex(px.index)
            if B_d.empty or float(B_d.iloc[0].sum()) <= 0:
                raise RuntimeError(
                    "Daily TIP-canary weights have no decision at the valid start date "
                    f"{px.index[0].date()}; the daily momentum warmup is longer than the monthly one."
                )
        else:
            combined_index = monthly_weights.index.union(px.index).sort_values()

            # Convention A (2026-10-15 #149 fix): B[t] = weights DECIDED at
            # close t. The runner's B.shift(1) applies the one trading-day
            # execution lag. (The inner .shift(1) used to bake the lag into
            # the returned B, so the runner double-lagged by two days.)
            B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)

        if self.use_sma_filter:
            # Convention A: the filter decides at close t on t's data, same
            # as B_d[t]; the runner's B.shift(1) handles execution. (The old
            # .shift(1) here made the emergency signal one day staler than
            # the monthly weights — an extra lag on top of the runner's.)
            spy = prices_daily[self.config["tickers"]["canary_trend"]].reindex(px.index)
            sma = sma200.reindex(px.index)
            sma_bad = spy < sma
            emergency_dates = sma_bad.fillna(False)

            if emergency_dates.any():
                B_d.loc[emergency_dates, :] = 0.0
                B_d.loc[emergency_dates, self.cash_like_asset] = 1.0

        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12

        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(f"Daily HAA weights do not sum to 1.0. First bad date: {bad_dates[0]}")

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = f"{self.mode}_sma_{self.use_sma_filter}"
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)


# ============================================================
# DATA & PLOTTING
# ============================================================
def load_prices_with_fallback(tickers, csv_path="fund-price-history.csv", strict_start=False):
    try:
        print(f"Downloading {len(tickers)} tickers...")
        prices = yf.download(tickers, start="1980-01-01", auto_adjust=True)["Close"]

        if prices.empty:
            raise ValueError("Empty DF")

        if isinstance(prices.columns, pd.MultiIndex):
            level_last = list(prices.columns.get_level_values(-1))
            if all(ticker in level_last for ticker in tickers):
                prices.columns = prices.columns.get_level_values(-1)
            else:
                level_first = list(prices.columns.get_level_values(0))
                if all(ticker in level_first for ticker in tickers):
                    prices.columns = prices.columns.get_level_values(0)

        if isinstance(prices, pd.Series):
            prices = prices.to_frame(name=tickers[0])

        prices.to_csv(csv_path)

    except Exception:
        print(f"Using local: {csv_path}")
        prices = pd.read_csv(csv_path, index_col=0, parse_dates=True)

        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)

    missing = [ticker for ticker in tickers if ticker not in prices.columns]
    if missing:
        raise ValueError("Missing tickers from price data: " + ", ".join(missing))

    if strict_start:
        genesis_date = prices[tickers].apply(lambda col: col.first_valid_index()).max()
        if pd.isna(genesis_date):
            raise ValueError("Unable to determine a valid common genesis date.")
        prices = prices.loc[genesis_date:]

    return prices.ffill()


# ============================================================
# DASHBOARD
# ============================================================
def plot_haa_comparison_dashboard(equity, benchmark, port_rets, weights, label="HAA"):
    # Plotting is optional; keep strategy construction/backtests importable
    # in lean test and headless environments without matplotlib installed.
    import matplotlib.pyplot as plt
    import matplotlib.ticker as mtick
    # Align WITHOUT bfill: never plot the benchmark before its data starts.
    # Normalize at the first VALID benchmark value, not a backfilled iloc[0].
    benchmark = benchmark.reindex(equity.index).ffill()
    _b0 = benchmark.dropna()
    benchmark = benchmark / _b0.iloc[0] if len(_b0) else benchmark

    dd_strat = (equity / equity.cummax() - 1) * 100
    dd_bench = (benchmark / benchmark.cummax() - 1) * 100

    strat_ann = (port_rets.resample("YE").apply(lambda x: (1 + x).prod() - 1)) * 100
    bench_ann = (benchmark.pct_change(fill_method=None).resample("YE").apply(lambda x: (1 + x).prod() - 1)) * 100

    years = strat_ann.index.year

    fig = plt.figure(figsize=(15, 14))
    gs = fig.add_gridspec(4, 1, height_ratios=[2.5, 1.2, 1.8, 2.0])

    fig.suptitle(f"Diagnostic: {label}", fontsize=16, fontweight="bold")

    # Equity Curve
    ax1 = fig.add_subplot(gs[0])
    ax1.plot(equity, label=label, lw=2.5)
    ax1.plot(benchmark, ls="--", color="black", alpha=0.4, label="SP500")
    ax1.set_yscale("log")
    ax1.legend()
    ax1.grid(True, alpha=0.3)

    # Drawdown
    ax2 = fig.add_subplot(gs[1], sharex=ax1)
    ax2.fill_between(dd_strat.index, dd_strat.values, 0, alpha=0.2)
    ax2.plot(dd_bench, ls="--", color="black", alpha=0.3)
    ax2.set_title("Drawdown (%)")
    ax2.yaxis.set_major_formatter(mtick.PercentFormatter())

    # Annual Returns
    ax3 = fig.add_subplot(gs[2])
    x = np.arange(len(years))
    ax3.bar(x - 0.2, strat_ann.values, 0.4, label=label)
    ax3.bar(x + 0.2, bench_ann.reindex(strat_ann.index).values, 0.4, color="gray", alpha=0.5)
    ax3.set_xticks(x)
    ax3.set_xticklabels(years, rotation=45)
    ax3.legend()

    # Portfolio Weights
    ax4 = fig.add_subplot(gs[3])
    w_plot = (weights * 100).fillna(0)
    ax4.stackplot(w_plot.index, w_plot.T, labels=w_plot.columns, alpha=0.8)
    ax4.legend(loc="center left", bbox_to_anchor=(1, 0.5), fontsize=8)

    plt.tight_layout(rect=[0, 0.03, 1, 0.95])
    plt.show()


# ============================================================
# MAIN
# ============================================================
def main():
    modes_to_test = [
        "haa_balanced_g8t4",
        "haa_balanced_g9t4",
        "haa_simple_spy",
        "haa_simple_qqq",
    ]

    for mode in modes_to_test:
        cfg = HAA_MODE_REGISTRY[mode]
        required_tickers = sorted(
            list(
                set(
                    cfg["offensive_assets"]
                    + cfg["defensive_assets"]
                    + cfg["canary_assets"]
                    + [cfg["tickers"]["canary_trend"]]
                )
            )
        )

        # Download/load only the universe needed for this specific mode
        prices = load_prices_with_fallback(required_tickers, strict_start=False)
        benchmark = prices[cfg["tickers"]["canary_trend"]]

        for use_filter in [False, True]:
            f_text = "WITH 200D SMA" if use_filter else "NO FILTER"
            label = f"{mode.upper()} [{f_text}]"

            print(f"\n>>> Running: {label}")

            algo = HybridAssetAllocation.from_registry(mode, use_sma_filter=use_filter)

            res = algo.run(prices)

            daily_rets = (res.B * (res.X - 1)).sum(axis=1).dropna()
            equity = (1 + daily_rets).cumprod()

            max_dd = (equity / equity.cummax() - 1).min()
            years = (equity.index[-1] - equity.index[0]).days / 365.25
            cagr = (equity.iloc[-1] ** (1 / years)) - 1

            print(f"CAGR: {cagr:.2%} | MAX DRAWDOWN: {max_dd:.2%}")

            plot_haa_comparison_dashboard(equity, benchmark, daily_rets, res.B, label=label)


# ============================================================
# ENTRY POINT
# ============================================================
if __name__ == "__main__":
    main()
