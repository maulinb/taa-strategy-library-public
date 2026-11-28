#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Stoken / BestFolio (variant of Stoken 2012 ACA) (2026), "ACA Gold Sleeve (BestFolio card)"
  - URL: https://bestfolio.app/strategies/aca
  - Status: verified replication
  - What we implemented: GLD/TLT standalone at 100%: risk-on above 252d high; defensive below 126d low; TLT→BIL dynamic bond fallback.
  - Our deviations: None material — subclasses StokenACADaily; card fully specifies (inverted lookbacks).
  - Validation: Ours 9.27%/0.5407/-42.30% (2005-11-18→2026-10-09) vs card: GLD/TLT at 100%; 252d high / 126d low (inverted)

ACA Gold Sleeve (GLD/TLT) — Stoken's ACA gold pair run standalone.

BestFolio variant of Dick Stoken's Active Combined Asset: "The GLD/TLT pair
from Stoken's ACA run standalone at 100% weight: risk-on above the 12-month
high, defensive below the 6-month low (gold's inverted lookbacks), dynamic
bond fallback to BIL."

Daily rule (inherited channel mechanics from strategy_aca.py):
  - GLD above its prior 252-day (12-month) high  -> 100% GLD (risk-on)
  - GLD below its prior 126-day (6-month) low    -> defensive sleeve:
        TLT at/above its prior 126-day low -> 100% TLT,
        else -> 100% BIL (dynamic bond fallback to cash)
  - Between the channels -> hold the previous state (hysteresis).

Signals are checked every trading day; today's signal applies to the next
day's return (no lookahead).

Implementation: subclasses StokenACADaily (strategy_aca.py) and reuses its
channel/momentum helpers; the signal loop is generalized to the configured
pair(s) at equal weight (here a single pair at 100%).

Created on Oct 9 2026

CITATIONS:
- BestFolio, "ACA Gold Sleeve (GLD/TLT)" variant of Stoken's ACA - Daily
  [Dynamic Bond], published Aug 7, 2026. "Analytical sleeve view; one third
  of the combined strategy, not a standalone recommendation."
- Dick Stoken (2012), Active Combined Asset; BestFolio "Stoken's ACA -
  Daily [Dynamic Bond]" (Jul 28, 2026).

ALGORITHM INTUITION:
  Bets that the allocation itself should adapt to conditions — shifting between aggressive and defensive sleeves based on volatility, momentum, or other regime signals. A meta-strategy: the allocation rule changes with the environment.

WHEN IT WORKS:
  Volatile regime-switching markets where static allocation would suffer — the adaptation moves to defense before deep drawdowns and re-risks for recoveries. Validated: Ours 9.27%/0.5407/-42.30% (2005-11-18→2026-10-09) vs card: GLD/TLT at 100%; 252d high / 126d low (inverted)

WHEN IT DOESN'T:
  Whipsaw regimes where the adaptation triggers too often, generating turnover without benefit. Adaptation rules add parameters that can overfit to historical regime patterns that don't repeat.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: None material — subclasses StokenACADaily; card fully specifies (inverted lookbacks). Replication status: verified. Key parameters from source: 100%.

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

import numpy as np
import pandas as pd

from algo import Algo  # noqa: F401  (imported for style parity)
from result import AlgoResult
from strategy_aca import StokenACADaily

# Explicit data sources: only yahoo/fmp names reach the price loader.
DATA_SOURCES = {
    "yahoo": ["BIL", "GLD", "TLT"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# ACA GOLD SLEEVE MODE REGISTRY
# ============================================================
ACA_GOLDSLEEVE_MODE_REGISTRY = {
    "aca_gold_sleeve": {
        "tickers": {"risk": "GLD", "defensive": "TLT", "cash": "BIL"},
        "label": "ACA Gold Sleeve (GLD/TLT) standalone at 100%",
        "pair": {
            "upper_lookback": 252,  # 12-month high (gold's inverted lookback)
            "lower_lookback": 126,  # 6-month low
            "defensive_lower_lookback": 126,
        },
        "citation": (
            "BestFolio 'ACA Gold Sleeve (GLD/TLT)' variant, Aug 7 2026: "
            "risk-on above the 12-month high, defensive below the 6-month "
            "low (gold's inverted lookbacks), dynamic bond fallback to BIL."
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"ACAGoldSleeve": ["aca_gold_sleeve"]}


# ============================================================
# ACA SINGLE SLEEVE BASE (generalized pair loop)
# ============================================================
class ACASingleSleeve(StokenACADaily):
    """StokenACADaily generalized to an arbitrary pair list at equal weight."""

    PAIR = None  # overridden by subclasses

    def __init__(self, config=None, **kwargs):
        kwargs.pop("mode", None)
        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        super().__init__(
            mode="baseline",
            cash=tickers["cash"],
            config=self.config,
            **kwargs,
        )
        # Pair tickers come from the registry "tickers" roles; PAIR carries
        # only the lookback parameters.
        pair = dict(self.PAIR)
        pair["risk"] = tickers["risk"]
        pair["defensive"] = tickers["defensive"]
        self.pairs = [pair]

    def get_signals(self, prices):
        required = []
        for pair in self.pairs:
            required.extend([pair["risk"], pair["defensive"]])
        required.append(self.cash)
        required = list(dict.fromkeys(required))

        missing = [t for t in required if t not in prices.columns]
        if missing:
            raise ValueError("Missing required ticker(s): " + ", ".join(missing))

        px = prices[required].copy()
        px = px[~px.index.duplicated(keep="last")].sort_index()

        # Channels (reuses StokenACADaily's prior-day high/low helpers).
        channel_data = {}
        for pair in self.pairs:
            risk, defensive = pair["risk"], pair["defensive"]
            channel_data[risk] = {
                "upper": self._previous_high(px[risk], pair["upper_lookback"]),
                "lower": self._previous_low(px[risk], pair["lower_lookback"]),
            }
            channel_data[defensive] = {
                "lower": self._previous_low(px[defensive], pair["defensive_lower_lookback"]),
            }

        valid_signal = pd.Series(True, index=px.index, dtype=bool)
        for pair in self.pairs:
            risk, defensive = pair["risk"], pair["defensive"]
            valid_signal &= channel_data[risk]["upper"].notna()
            valid_signal &= channel_data[risk]["lower"].notna()
            valid_signal &= channel_data[defensive]["lower"].notna()
            valid_signal &= px[risk].notna()
            valid_signal &= px[defensive].notna()

        w_each = 1.0 / len(self.pairs)
        signals = pd.DataFrame(0.0, index=px.index, columns=required)
        state = {pair["risk"]: True for pair in self.pairs}

        for date in px.index:
            if not valid_signal.loc[date]:
                continue

            for pair in self.pairs:
                risk, defensive = pair["risk"], pair["defensive"]

                risk_price = px.loc[date, risk]
                upper = channel_data[risk]["upper"].loc[date]
                lower = channel_data[risk]["lower"].loc[date]

                if risk_price > upper:
                    risk_on = True
                elif risk_price < lower:
                    risk_on = False
                else:
                    risk_on = state[risk]
                state[risk] = risk_on

                if risk_on:
                    signals.loc[date, risk] += w_each
                else:
                    def_lower = channel_data[defensive]["lower"].loc[date]
                    def_price = px.loc[date, defensive]
                    if pd.notna(def_lower) and pd.notna(def_price) and def_price >= def_lower:
                        signals.loc[date, defensive] += w_each
                    else:
                        # Dynamic bond fallback to cash.
                        signals.loc[date, self.cash] += w_each

            wsum = signals.loc[date].sum()
            if not np.isclose(wsum, 1.0, atol=1e-10):
                raise ValueError(f"Weights on {date.date()} sum to {wsum:.12f}, not 1.0.")

        return signals

    def run(self, prices, initial_wealth=1.0):
        px = prices.copy().sort_index()
        signals = self.get_signals(px)

        # Convention A (2026-10-15 #161 fix): B[t] = signals DECIDED at
        # close t. The runner's B.shift(1) applies the one trading-day
        # execution lag. (The inner .shift(1) used to bake the lag into the
        # returned B, so the runner double-lagged by two days.)
        daily_weights = signals.reindex(px.index)
        active = daily_weights.sum(axis=1).gt(0)
        if not active.any():
            raise ValueError("No active strategy date was found.")
        first_active = active.idxmax()

        daily_weights = daily_weights.loc[first_active:]
        px = px.loc[daily_weights.index]
        X = px.pct_change().add(1.0)

        result = AlgoResult(B=daily_weights, X=X, initial_wealth=initial_wealth)
        result.mode = self._result_mode
        return result


# ============================================================
# ACA GOLD SLEEVE
# ============================================================
class ACAGoldSleeve(ACASingleSleeve):
    """GLD/TLT pair standalone at 100% weight."""

    PAIR = ACA_GOLDSLEEVE_MODE_REGISTRY["aca_gold_sleeve"]["pair"]
    _result_mode = "ACAGoldSleeve"

    @staticmethod
    def from_registry(mode: str = "aca_gold_sleeve", **kwargs):
        key = mode.lower()
        if key not in ACA_GOLDSLEEVE_MODE_REGISTRY:
            raise ValueError(f"Unknown ACA Gold Sleeve registry mode: {mode}")
        cfg = ACA_GOLDSLEEVE_MODE_REGISTRY[key].copy()
        kwargs.pop("mode", None)
        return ACAGoldSleeve(config=cfg, **kwargs)


# ============================================================
if __name__ == "__main__":
    for _smoke_mode in ACA_GOLDSLEEVE_MODE_REGISTRY:
        _smoke_algo = ACAGoldSleeve.from_registry(_smoke_mode)
        print(f"constructed OK: {_smoke_mode} -> {type(_smoke_algo).__name__}")
