#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: BestFolio (variant of Momentum-Correlation Triplet) (2026), "Triplet SmartLeverage 1.5x (BestFolio card)"
  - URL: https://bestfolio.app/strategies/momentum-correlation-triplet
  - Status: labeled reconstruction
  - What we implemented: Triplet selection on 1x ETFs; execution swaps into 2x/3x LETFs at 0.50/k weight + BIL remainder (100% notional).
  - Our deviations: LETF mapping prefers 3x assumed; pre-inception sleeves fall back to 1x at 1/3 weight assumed.
  - Validation: Ours 16.59%/0.9922/-21.16% (2008-12-31→2026-10-09) vs card: 1.5x = 50% exposure/sleeve via LETF; 1x at 1/3 where no LETF; pre-inception LETF falls back to 1x

Triplet SmartLeverage 1.5x — leveraged execution of the Momentum-Correlation
Triplet selection.

BestFolio variant: "The Standard triplet with a 1.5x exposure target.
Selection is unchanged and is still computed on the regular 1x ETFs: top 5
by composite momentum, then the 3 with the lowest pairwise correlation.
Execution swaps the chosen sleeve into 2x or 3x leveraged ETFs at reduced
weight, so the portfolio stays at 100% notional with no margin. Months
holding assets without a leveraged ETF (European, Japanese and small-cap
equity, commodities, TIPS, global bonds and ex-US real estate) run below
the 1.5x target."

Execution mechanics (per sleeve, 3 sleeves -> 50% exposure each for the
1.5x portfolio target):
  - chosen 1x fund WITH a leveraged equivalent: hold the LETF at
    0.50 / k weight (k = leverage factor), the rest of the sleeve's
    notional in BIL. No margin: total notional never exceeds 100%.
  - chosen 1x fund WITHOUT a leveraged equivalent (SCZ, VGK, EWJ, DBC,
    TIP, BWX, RWX): hold the 1x fund at the standard 1/3 weight, so those
    months run below the 1.5x exposure target.

ASSUMPTIONS (card does not specify):
  1. LETF mapping prefers 3x where a liquid 3x exists (UPRO, TQQQ, EDC,
     DRN, TMF, TYD); 2x UGL for gold (the 3x gold ETN was delisted).
  2. Before a mapped LETF's inception, the sleeve falls back to the 1x
     fund at the standard 1/3 weight (runs below target), so the backtest
     can use the full 1x window instead of starting at the latest LETF
     inception.

Card context: "+~4pp CAGR over Standard at deeper drawdown (~-25% vs
-17.5% on daily prices since 1987, simulated history)". This replication
uses real ETF/LETF data only.

Implementation: subclasses MomentumCorrelationTriplet
(strategy_mctriplet.py) and reuses its 1x selection wholesale; only the
execution step is overridden.

Created on Oct 9 2026

CITATIONS:
- BestFolio, "Triplet SmartLeverage 1.5x" variant of Momentum-Correlation
  Triplet, published Aug 26, 2026 (bestfolio.app/strategies/
  momentum-correlation-triplet). "A return dial, not a Sharpe improvement."
- BestFolio Research (2024), Momentum-Correlation Triplet methodology
  (avg 3/6/12m score, absolute filter vs BIL, lowest-correlation triplet).

ALGORITHM INTUITION:
  The momentum-correlation triplet selection run on 1x ETFs, executed with 2x/3x LETFs at half weight each plus a BIL remainder — 1.5x notional exposure to the same momentum/correlation picks.

WHEN IT WORKS:
  Sustained momentum regimes where the triplet's picks trend — leverage compounds the winners; smooth trends keep volatility decay small.

WHEN IT DOESN'T:
  Choppy markets — 1.5x leverage turns the triplet's whipsaws into real losses via volatility decay; a mistimed crash exposure is 50% worse than the 1x version.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: LETF mapping prefers 3x assumed; pre-inception sleeves fall back to 1x at 1/3 weight assumed. Replication status: assumed. Key parameters from source: 100%.

DRAWDOWN ANATOMY:
  - Episode: 2015-2016, 2018: repeated -5% to -10% whipsaws
    Cause: whipsaw (sideways chop around the average)
    Mechanism: Price oscillates around the long moving average, generating false exit signals followed by re-entry at higher prices. Each round-trip costs 3-8%.
    Recovery: Quick (weeks) but cumulative drag compounds.
    Lesson: In trendless, high-chop regimes, consider widening the band or requiring confirmation. The MA is a trend filter — it has no edge when there's no trend.
    [well-documented in literature; observed 2015-16, 2018]
  - Episode: Apr-Jun 2020: missed 30%+ of the rebound
    Cause: V-shaped recovery
    Mechanism: Exited on the way down (correct), but the slow MA kept the strategy defensive for 2-3 months into the fastest recovery in history. Re-entered well above the bottom.
    Recovery: Permanent opportunity cost vs buy-hold for that episode.
    Lesson: After a crash exit, the re-entry lag is the cost of trend-following. Don't override it mid-episode — but size the strategy knowing V-recoveries are its worst case.
    [observed 2020]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific:
      data/bestfolio_october_replication.csv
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

  Oct 13, 2026 (lookahead audit): the LETF sleeve weight now reads the
  MODE_REGISTRY "exposure_target" (split across group_n sleeves, divided by
  the LETF factor k) instead of the hardcoded SLEEVE_EXPOSURE constant.
  Numerically identical for the shipped registry (1.5/3/k). No logic change.
"""

import itertools  # noqa: F401  (imported for style parity)

import numpy as np
import pandas as pd

from algo import Algo  # noqa: F401
from result import AlgoResult  # noqa: F401
from strategy_mctriplet import MomentumCorrelationTriplet

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": [
        "BIL",
        "BWX",
        "DBC",
        "DRN",
        "EDC",
        "EEM",
        "EWJ",
        "GLD",
        "IEF",
        "QQQ",
        "RWX",
        "SCZ",
        "SPY",
        "TIP",
        "TLT",
        "TMF",
        "TQQQ",
        "TYD",
        "UGL",
        "UPRO",
        "VGK",
        "VNQ",
    ],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# TRIPLET SMARTLEVERAGE 1.5X MODE REGISTRY
# ============================================================
TRIPLET15X_MODE_REGISTRY = {
    "triplet_smartleverage_15x": {
        "tickers": {"cash": "BIL"},
        "label": "Triplet SmartLeverage 1.5x",
        "funds": ["SPY", "QQQ", "SCZ", "EEM", "VGK", "EWJ", "VNQ", "RWX", "TLT", "IEF", "TIP", "BWX", "GLD", "DBC"],
        # 1x fund -> (leveraged ETF, leverage factor)
        "leverage_map": {
            "SPY": ("UPRO", 3),
            "QQQ": ("TQQQ", 3),
            "EEM": ("EDC", 3),
            "VNQ": ("DRN", 3),
            "TLT": ("TMF", 3),
            "IEF": ("TYD", 3),
            "GLD": ("UGL", 2),
        },
        "exposure_target": 1.5,
        "citation": (
            "BestFolio 'Triplet SmartLeverage 1.5x' variant, Aug 26 2026: "
            "1x selection (top 5 by composite momentum -> lowest-correlation "
            "triplet), execution via 2x/3x LETFs at reduced weight for a "
            "1.5x exposure target, 100% notional, no margin."
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"TripletSmartLeverage15x": ["triplet_smartleverage_15x"]}


# ============================================================
# TRIPLET SMARTLEVERAGE 1.5X
# ============================================================
class TripletSmartLeverage15x(MomentumCorrelationTriplet):
    """Momentum-Correlation Triplet selection, 1.5x leveraged execution."""

    @staticmethod
    def from_registry(mode: str = "triplet_smartleverage_15x", **kwargs) -> "TripletSmartLeverage15x":
        key = mode.lower()

        if key not in TRIPLET15X_MODE_REGISTRY:
            raise ValueError(f"Unknown Triplet 1.5x registry mode: {mode}")

        cfg = TRIPLET15X_MODE_REGISTRY[key].copy()
        kwargs.pop("mode", None)

        return TripletSmartLeverage15x(
            config=cfg,
            funds=kwargs.pop("funds", cfg["funds"]),
            cash=kwargs.pop("cash", cfg["tickers"]["cash"]),
            leverage_map=kwargs.pop("leverage_map", cfg["leverage_map"]),
            mode=key,
            **kwargs,
        )

    def __init__(
        self,
        funds=None,
        cash="BIL",
        leverage_map=None,
        mode="triplet_smartleverage_15x",
        config=None,
        **kwargs,
    ):
        cfg = TRIPLET15X_MODE_REGISTRY["triplet_smartleverage_15x"]
        self.config = config if config is not None else {}

        super().__init__(
            funds=list(funds) if funds is not None else list(cfg["funds"]),
            cash=cash,
            mode=mode,
            config=self.config,
            **kwargs,
        )

        self.leverage_map = dict(leverage_map if leverage_map is not None else cfg["leverage_map"])
        self.letfs = sorted({t for t, _k in self.leverage_map.values()})
        self.exposure_target = float(cfg["exposure_target"])

        # Execution universe: 1x funds + LETFs + cash.
        self.investable = sorted(set(self.investable) | set(self.letfs))

    # --------------------------------------------------------
    # MONTHLY WEIGHTS — 1x selection, leveraged execution
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        # 1x selection, reused wholesale from the Standard triplet.
        B_1x = super()._compute_monthly_weights(prices_daily)

        avail_cols = self.funds + [self.cash] + [t for t in self.letfs if t in prices_daily.columns]
        prices_m = prices_daily[avail_cols].groupby(prices_daily.index.to_period("M")).tail(1)

        exec_cols = sorted(set(self.funds) | set(self.letfs) | {self.cash})
        B = pd.DataFrame(0.0, index=B_1x.index, columns=exec_cols)

        for date in B_1x.index:
            row = B_1x.loc[date]
            if row.isna().all():
                # Base model undecided (warm-up): stay undecided. NaN <= 0 is
                # False, so the loop below used to place LETFs on these rows.
                B.loc[date] = np.nan
                continue
            row = row.fillna(0.0)

            if row.get(self.cash, 0.0) > 0:
                # Absolute-momentum filter failed: all cash.
                B.loc[date, self.cash] = 1.0
                continue

            for fund in self.funds:
                if row.get(fund, 0.0) <= 0:
                    continue

                mapped = self.leverage_map.get(fund)
                placed = False
                if mapped is not None:
                    letf, k = mapped
                    # Use the LETF only once it has real history;
                    # before inception fall back to the 1x fund.
                    if letf in prices_m.columns and date in prices_m.index and pd.notna(prices_m.loc[date, letf]):
                        # Registry exposure_target split across group_n sleeves,
                        # divided by the LETF's leverage factor k.
                        B.loc[date, letf] = (self.exposure_target / self.group_n) / k
                        placed = True

                if not placed:
                    # No leveraged equivalent (or pre-inception):
                    # hold the 1x fund at the standard weight, so the
                    # month runs below the 1.5x exposure target.
                    B.loc[date, fund] = row[fund]

            # Cash absorbs the notional remainder (no margin by construction).
            B.loc[date, self.cash] = max(0.0, 1.0 - B.loc[date].sum())

        # Weight sanity check.
        decided = B.notna().any(axis=1)
        sums = B.loc[decided].sum(axis=1)
        bad = ~np.isclose(sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"Triplet 1.5x monthly weights do not sum to 1.0. First bad date: {sums.index[bad][0]}")

        return B

    # --------------------------------------------------------
    # RUN — strip only on the 1x universe + cash (LETFS may start later)
    # --------------------------------------------------------
    def run(self, S, n_jobs=1, log_progress=True):
        req = self.funds + [self.cash]
        S_base, _ = self.strip_until_all_tickers_valid(S[req])
        start = S_base.index[0]

        keep = req + [t for t in self.letfs if t in S.columns]
        S_full = S[keep].loc[start:]

        return self.run_daily_direct(S_full)


# ============================================================
if __name__ == "__main__":
    for _smoke_mode in TRIPLET15X_MODE_REGISTRY:
        _smoke_algo = TripletSmartLeverage15x.from_registry(_smoke_mode)
        print(f"constructed OK: {_smoke_mode} -> {type(_smoke_algo).__name__}")
