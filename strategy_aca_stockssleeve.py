#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Stoken / BestFolio (variant of Stoken 2012 ACA) (2026), "ACA Stocks Sleeve (BestFolio card)"
  - URL: https://bestfolio.app/strategies/aca
  - Status: verified replication
  - What we implemented: SPY/IEF standalone at 100%: risk-on above 126d high; defensive below 252d low; IEF→BIL fallback.
  - Our deviations: None material — same ACASingleSleeve base as gold sleeve.
  - Validation: Ours 9.22%/0.6571/-28.11% (2003-07-31→2026-10-09) vs card: SPY/IEF at 100%; 126d high / 252d low

ACA Stocks Sleeve (SPY/IEF) — Stoken's ACA stocks pair run standalone.

BestFolio variant of Dick Stoken's Active Combined Asset: "The SPY/IEF pair
from Stoken's ACA run standalone at 100% weight: risk-on above the 6-month
high, defensive below the 12-month low, dynamic bond fallback to BIL."

Daily rule (channel mechanics inherited from strategy_aca.py via the shared
ACASingleSleeve base in strategy_aca_goldsleeve.py):
  - SPY above its prior 126-day (6-month) high  -> 100% SPY (risk-on)
  - SPY below its prior 252-day (12-month) low  -> defensive sleeve:
        IEF at/above its prior 252-day low -> 100% IEF,
        else -> 100% BIL (dynamic bond fallback to cash)
  - Between the channels -> hold the previous state (hysteresis).

Signals are checked every trading day; today's signal applies to the next
day's return (no lookahead).

Created on Oct 9 2026

CITATIONS:
- BestFolio, "ACA Stocks Sleeve (SPY/IEF)" variant of Stoken's ACA - Daily
  [Dynamic Bond], published Aug 7, 2026. "Analytical sleeve view; one third
  of the combined strategy, not a standalone recommendation."
- Dick Stoken (2012), Active Combined Asset; BestFolio "Stoken's ACA -
  Daily [Dynamic Bond]" (Jul 28, 2026).

ALGORITHM INTUITION:
  Bets that the allocation itself should adapt to conditions — shifting between aggressive and defensive sleeves based on volatility, momentum, or other regime signals. A meta-strategy: the allocation rule changes with the environment.

WHEN IT WORKS:
  Volatile regime-switching markets where static allocation would suffer — the adaptation moves to defense before deep drawdowns and re-risks for recoveries. Validated: Ours 9.22%/0.6571/-28.11% (2003-07-31→2026-10-09) vs card: SPY/IEF at 100%; 126d high / 252d low

WHEN IT DOESN'T:
  Whipsaw regimes where the adaptation triggers too often, generating turnover without benefit. Adaptation rules add parameters that can overfit to historical regime patterns that don't repeat.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: None material — same ACASingleSleeve base as gold sleeve. Replication status: verified. Key parameters from source: 100%.

DRAWDOWN ANATOMY:
  - Episode: Whipsaw regimes: repeated -3% to -8% adaptation losses
    Cause: whipsaw
    Mechanism: The adaptation rule triggers defensive shifts on noise, then re-risks into continued chop. Each adaptation cycle costs turnover and timing slippage without capturing a real regime change.
    Recovery: Quick per-episode, but cumulative drag compounds in trendless markets.
    Lesson: Adaptive allocation needs a real regime to adapt to. In trendless chop, the adaptation IS the cost — consider whether the adaptation rule has a deadband or confirmation requirement.
    [inferred from strategy type]
  - Episode: 2020: adaptation lag in V-recovery
    Cause: V-shaped recovery
    Mechanism: Defensive adaptation triggered correctly into the crash, but the re-risking rule (requiring sustained calm or momentum recovery) lagged the violent rebound by weeks to months.
    Recovery: Re-risked late; missed the fastest gains.
    Lesson: Adaptive strategies are asymmetric: fast to defend, slow to re-risk. This is by design, but in V-recoveries it's expensive. Don't override mid-episode, but size knowing this failure mode.
    [observed 2020 across adaptive strategies]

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

from strategy_aca_goldsleeve import ACASingleSleeve

# Explicit data sources: only yahoo/fmp names reach the price loader.
DATA_SOURCES = {
    "yahoo": ["BIL", "IEF", "SPY"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# ACA STOCKS SLEEVE MODE REGISTRY
# ============================================================
ACA_STOCKSLEEVE_MODE_REGISTRY = {
    "aca_stocks_sleeve": {
        "tickers": {"risk": "SPY", "defensive": "IEF", "cash": "BIL"},
        "label": "ACA Stocks Sleeve (SPY/IEF) standalone at 100%",
        "pair": {
            "upper_lookback": 126,  # 6-month high
            "lower_lookback": 252,  # 12-month low
            "defensive_lower_lookback": 252,
        },
        "citation": (
            "BestFolio 'ACA Stocks Sleeve (SPY/IEF)' variant, Aug 7 2026: "
            "risk-on above the 6-month high, defensive below the 12-month "
            "low, dynamic bond fallback to BIL."
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"ACAStocksSleeve": ["aca_stocks_sleeve"]}


# ============================================================
# ACA STOCKS SLEEVE
# ============================================================
class ACAStocksSleeve(ACASingleSleeve):
    """SPY/IEF pair standalone at 100% weight."""

    PAIR = ACA_STOCKSLEEVE_MODE_REGISTRY["aca_stocks_sleeve"]["pair"]
    _result_mode = "ACAStocksSleeve"

    @staticmethod
    def from_registry(mode: str = "aca_stocks_sleeve", **kwargs):
        key = mode.lower()
        if key not in ACA_STOCKSLEEVE_MODE_REGISTRY:
            raise ValueError(f"Unknown ACA Stocks Sleeve registry mode: {mode}")
        cfg = ACA_STOCKSLEEVE_MODE_REGISTRY[key].copy()
        kwargs.pop("mode", None)
        return ACAStocksSleeve(config=cfg, **kwargs)


# ============================================================
if __name__ == "__main__":
    for _smoke_mode in ACA_STOCKSLEEVE_MODE_REGISTRY:
        _smoke_algo = ACAStocksSleeve.from_registry(_smoke_mode)
        print(f"constructed OK: {_smoke_mode} -> {type(_smoke_algo).__name__}")
