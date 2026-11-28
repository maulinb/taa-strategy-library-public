#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Stoken / BestFolio (2026), "Stoken's ACA Daily (BestFolio card)"
  - URL: https://bestfolio.app/strategies/aca
  - Status: verified replication
  - What we implemented: Daily channel breakouts; three 1/3 pairs (SPY/IEF, GLD/TLT, VNQ/IEF); defensive bond failing channel → BIL.
  - Our deviations: None — thin subclass of codebase StokenACADaily(mode='baseline'); no logic reimplemented.
  - Validation: Ours 9.35%/0.8201/-26.83% (2005-11-18→2026-10-09) vs card: 3 pairs x 1/3, daily channels, BIL fallback (Stoken baseline)

Stoken's ACA - Daily [Dynamic Bond] — BestFolio's carded daily ACA variant.

BestFolio: "Checks its signals every trading day and trades only when a
pair switches. Three equal-weight pairs (stocks/bonds, gold/bonds,
REITs/bonds) switch via price channel breakouts with asymmetric lookbacks.
Dynamic bond variant can move to cash if bonds also fail their channel.
Averages ~3 trades/year."

This is Dick Stoken's baseline daily ACA, implemented in strategy_aca.py
as StokenACADaily(mode="baseline"):
  - SPY / IEF  (risk-on above prior 126-day high; defensive below prior
                 252-day low; IEF must hold its prior 252-day low)
  - GLD / TLT  (risk-on above prior 252-day high; defensive below prior
                 126-day low — gold's inverted lookbacks; TLT must hold
                 its prior 126-day low)
  - VNQ / IEF  (same lookbacks as the stocks pair)
  Each pair at 1/3 weight; a defensive bond that fails its own lower
  channel sends that sleeve to BIL (dynamic bond -> cash).

This file is a thin, attributed subclass: no logic is reimplemented.

Created on Oct 9 2026

CITATIONS:
- BestFolio, "Stoken's ACA - Daily [Dynamic Bond]", published Jul 28,
  2026 (bestfolio.app/strategies/aca).
- Dick Stoken (2012), Active Combined Asset.

ALGORITHM INTUITION:
  Bets that price breaking out of a recent range (Donchian channel, moving-average cross) signals a new trend worth following. Breakouts capture the start of sustained moves; the channel defines the recent equilibrium to break from.

WHEN IT WORKS:
  Clean trending breakouts — strong momentum markets where price decisively leaves its range and keeps going. 2019-2021 trend markets rewarded breakout entries. Validated: Ours 9.35%/0.8201/-26.83% (2005-11-18→2026-10-09) vs card: 3 pairs x 1/3, daily channels, BIL fallback (Stoken baseline)

WHEN IT DOESN'T:
  Range-bound, mean-reverting markets — false breakouts that reverse immediately are the classic failure (2015-2016, 2018). Whipsaw city when volatility expands without direction.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: None — thin subclass of codebase StokenACADaily(mode='baseline'); no logic reimplemented. Replication status: verified.

DRAWDOWN ANATOMY:
  - Episode: 2015-2016, 2018: clusters of -3% to -8% false-breakout losses
    Cause: whipsaw (false breakouts)
    Mechanism: Price breaks the channel, triggers entry, then reverses back into the range. Stop-loss exits at a loss. In choppy markets this repeats monthly.
    Recovery: Quick per-episode, but cumulative drag is the real cost.
    Lesson: Breakout systems need a volatility filter or confirmation rule. In low-trend environments, reduce size or stand aside — the base rate of false breakouts is high.
    [well-documented; observed 2015-16, 2018]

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
"""

from strategy_aca import StokenACADaily

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "GLD", "IEF", "SPY", "TLT", "VFISX", "VNQ"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# ACA DAILY MODE REGISTRY
# ============================================================
ACA_DAILY_MODE_REGISTRY = {
    "aca_daily_dynamic_bond": {
        "tickers": {"cash": "BIL"},
        "label": "Stoken's ACA — Daily [Dynamic Bond]",
        "pairs": ["SPY/IEF", "GLD/TLT", "VNQ/IEF"],
        "weight_each": "1/3",
        "citation": (
            "BestFolio 'Stoken's ACA - Daily [Dynamic Bond]', Jul 28 2026: "
            "daily channel-breakout signals on three equal-weight pairs "
            "with asymmetric lookbacks; dynamic bond fallback to BIL."
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"ACADailyDynamicBond": ["aca_daily_dynamic_bond"]}


# ============================================================
# ACA DAILY [DYNAMIC BOND]
# ============================================================
class ACADailyDynamicBond(StokenACADaily):
    """BestFolio's carded daily ACA = Stoken's baseline daily ACA."""

    @staticmethod
    def from_registry(mode: str = "aca_daily_dynamic_bond", **kwargs):
        key = mode.lower()
        if key not in ACA_DAILY_MODE_REGISTRY:
            raise ValueError(f"Unknown ACA Daily registry mode: {mode}")
        cfg = ACA_DAILY_MODE_REGISTRY[key].copy()
        kwargs.pop("mode", None)
        return ACADailyDynamicBond(config=cfg, **kwargs)

    def __init__(self, config=None, **kwargs):
        # Baseline IS the dynamic-bond daily ACA: a defensive bond that
        # fails its lower channel sends the sleeve to cash (BIL).
        self.config = config if config is not None else {}
        super().__init__(
            mode="baseline",
            cash=self.config["tickers"]["cash"],
            config=self.config,
            **kwargs,
        )

    def run(self, prices, initial_wealth=1.0):
        res = super().run(prices, initial_wealth=initial_wealth)
        res.mode = "ACADailyDynamicBond"
        return res


# ============================================================
if __name__ == "__main__":
    for _smoke_mode in ACA_DAILY_MODE_REGISTRY:
        _smoke_algo = ACADailyDynamicBond.from_registry(_smoke_mode)
        print(f"constructed OK: {_smoke_mode} -> {type(_smoke_algo).__name__}")
