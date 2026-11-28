#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: u/Separate-Ad-9633 (r/LETFs) (2026), "AWEA — All Weather Experimental Adventure (BestFolio card)"
  - URL: https://bestfolio.app/strategies/awea
  - Status: labeled reconstruction
  - What we implemented: Leveraged all-weather book; per-sleeve trend gates; off-gate sleeves cascade EDV→GLD→IEF→BIL.
  - Our deviations: Slow gate 8m assumed (card text truncated); ladder one-rung-per-month mechanics assumed; EURL slow gate assumed.
  - Validation: Ours 18.75%/0.7088/-28.68% (2019-01-31→2026-10-08) vs Blog card 26.10%/1.0/-47.60% (from 1972); long-window 18.52%/0.73/−39.5% (2001-04→2026)
  - 2026-10-12: execution timing standardized to Convention A (t+1; this file was missed by the earlier batches). Post-fix: standard 18.87%/0.72/-30.20%, europe 16.31%/0.67/-28.65% (2019-01-31→2026-10-12).

Created on Thu Oct  8 21:35:00 2026

@author: maulin

AWEA — ALL WEATHER EXPERIMENTAL ADVENTURE — BestFolio October 2026 batch
------------------------------------------------------------------------
Leveraged all-weather portfolio posted by u/Separate-Ad-9633 (r/LETFs) as a
post-mortem of RPEA (which fell >70% in 2022). The author's diagnosis: every
risk-off sleeve went into the same leveraged long-Treasury fund, so a sell
signal on stocks became a leveraged bet on bonds at the worst moment.

AWEA keeps the leveraged all-weather book; each sleeve has its own trend
rule, and a sleeve that switches off goes down a shared defensive ladder
(long Treasuries -> gold -> intermediate Treasuries -> cash) instead of a
single fixed defensive asset.

Rules (from the BestFolio strategy card, verified Oct 8 2026):
  Strategic book (Standard):
    TQQQ 30%, MIDU 15%, EDC 15%, UTSL 15%, UGL 10%, SDCI 15%.
    No bonds by default.
  Trend gates, evaluated on month-end closes:
    Fast gate (MIDU, EDC, SDCI): hold only if the month-end close is above
      the 4-month average of month-end closes.
    Slow gate (TQQQ, UTSL, UGL): hold only if the month-end close is above
      the 8-month average of month-end closes (ASSUMPTION — the card text is
      truncated after "hold only if the"; 8 months is the natural slow/fast
      pairing with the 4-month fast gate).
  Defensive ladder (ASSUMPTION on mechanics): a sleeve whose gate is off
    sends its book weight down a shared ladder, one rung per consecutive
    month off: EDV (long Treasuries) -> GLD (gold) -> IEF (intermediate
    Treasuries) -> BIL (cash). When the gate turns back on the sleeve
    re-enters at its full book weight and the ladder counter resets.
  Europe variant (author's second variant): moves 10 points of the TQQQ
    sleeve into 3x Europe (EURL): TQQQ 20%, EURL 10%, rest unchanged.
    EURL uses the slow gate (ASSUMPTION).

CITATIONS:
  - u/Separate-Ad-9633 (r/LETFs), 2026: AWEA (All Weather Experimental
    Adventure). BestFolio strategy card:
    https://bestfolio.app/strategies/awea
  - Batch post: https://bestfolio.app/blog/five-new-strategies-october-2026

ASSUMPTIONS / NOTES:
  - Slow-gate length (8 months) and ladder mechanics (time-based cascade,
    one rung per month off) are documented assumptions — the public card
    does not spell them out.
  - Uses REAL LETF price history only (no simulated pre-inception proxies);
    the honest window starts when all sleeves exist (SDCI: May 2018).
  - Monthly signals on month-end closes; positions applied to the NEXT month
    (no lookahead).

ALGORITHM INTUITION:
  Bets that applying leverage (2-3x ETFs) to a sound tactical signal magnifies returns more than volatility decay erodes them. Works only if the underlying signal avoids the big down days — leverage is unforgiving of mistimed exposure.

WHEN IT WORKS:
  Strong trending markets where the signal stays correctly positioned — leveraged trend-following in 2019-2021 compounded spectacularly. Volatility decay is minimal in smooth trends. Validated: Ours 18.75%/0.7088/-28.68% (2019-01-31→2026-10-08) vs Blog card 26.10%/1.0/-47.60% (from 1972); long-window 18.52%/0.73/−39.5% (2001-04→2026)

WHEN IT DOESN'T:
  Choppy markets destroy leveraged strategies through volatility decay — whipsaws that cost 2% unlevered cost 6% at 3x. 2022 and 2018 were brutal. Single mistimed crash exposure can cause permanent impairment (60%+ drawdowns).

PAPER-UNIQUE ITEMS:
  Documented deviations from source: Slow gate 8m assumed (card text truncated); ladder one-rung-per-month mechanics assumed; EURL slow gate assumed. Replication status: assumed.

DRAWDOWN ANATOMY:
  - Episode: 2022: -60% to -80% for 3x equity strategies
    Cause: volatility decay + grinding bear
    Mechanism: Daily-reset leverage in a choppy downtrend: down 2% one day (-6% at 3x), up 2% the next (+6% on the smaller base) = permanent decay. The grinding bear maximized decay while the trend signal whipsawed.
    Recovery: Requires 300-400% gains from the bottom — effectively permanent impairment for buy-and-hold leveraged.
    Lesson: Leveraged strategies are only viable with a timing signal that avoids the worst days AND the chop. In sideways/high-vol regimes, turn OFF — decay will eat the strategy alive.
    [observed 2022; volatility decay is mathematical]
  - Episode: Mar 2020: -50% to -70% in weeks for mistimed 3x exposure
    Cause: flash crash
    Mechanism: Full leveraged exposure into a 35% drawdown = 70%+ loss before any signal can react. Daily leverage has no circuit breaker.
    Recovery: Mathematically near-impossible from buy-and-hold; requires the timing signal to have exited first.
    Lesson: The timing signal is the entire strategy — leverage without a proven crash-avoidance signal is speculation, not investing.
    [observed Mar 2020]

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
import yfinance as yf

from algo import Algo
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": [
        "BIL",
        "EDC",
        "EDV",
        "EURL",
        "GLD",
        "IEF",
        "MIDU",
        "SDCI",
        "TQQQ",
        "UGL",
        "UTSL",
    ],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# AWEA MODE REGISTRY
# ============================================================
AWEA_MODE_REGISTRY = {
    "awea_standard": {
        "label": "AWEA Standard (primary variant)",
        "book": {
            "TQQQ": 0.30,
            "MIDU": 0.15,
            "EDC": 0.15,
            "UTSL": 0.15,
            "UGL": 0.10,
            "SDCI": 0.15,
        },
        "fast_gate": ["MIDU", "EDC", "SDCI"],
        "slow_gate": ["TQQQ", "UTSL", "UGL"],
        "ladder": ["EDV", "GLD", "IEF", "BIL"],
        "citation": (
            "u/Separate-Ad-9633 (2026), AWEA Standard; 6-sleeve leveraged "
            "all-weather book with per-sleeve trend gates and a shared "
            "defensive ladder"
        ),
    },
    "awea_europe": {
        "label": "AWEA Europe (author's 2nd variant, 10pts to 3x Europe)",
        "book": {
            "TQQQ": 0.20,
            "EURL": 0.10,
            "MIDU": 0.15,
            "EDC": 0.15,
            "UTSL": 0.15,
            "UGL": 0.10,
            "SDCI": 0.15,
        },
        "fast_gate": ["MIDU", "EDC", "SDCI"],
        "slow_gate": ["TQQQ", "EURL", "UTSL", "UGL"],
        "ladder": ["EDV", "GLD", "IEF", "BIL"],
        "citation": (
            "u/Separate-Ad-9633 (2026), AWEA author's second variant; "
            "~2pts less CAGR for the same Sharpe per the author"
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"AWEA": ["awea_standard", "awea_europe"]}

# "4-month average" / "8-month average" of month-end closes.
FAST_MONTHS = 4
SLOW_MONTHS = 8  # ASSUMPTION — see module docstring


# ============================================================
# AWEA
# ============================================================
class AWEA(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "AWEA":
        key = mode.lower()

        if key not in AWEA_MODE_REGISTRY:
            raise ValueError(f"Unknown AWEA registry mode: {mode}")

        cfg = AWEA_MODE_REGISTRY[key].copy()

        book = kwargs.pop("book", cfg["book"])
        fast = kwargs.pop("fast_gate", cfg["fast_gate"])
        slow = kwargs.pop("slow_gate", cfg["slow_gate"])
        ladder = kwargs.pop("ladder", cfg["ladder"])

        return AWEA(
            book=book,
            fast_gate=fast,
            slow_gate=slow,
            ladder=ladder,
            mode=key,
            **kwargs,
        )

    def __init__(
        self,
        book,
        fast_gate,
        slow_gate,
        ladder,
        mode="awea_standard",
        **kwargs,
    ):
        super().__init__(min_history_months=SLOW_MONTHS + 1, **kwargs)

        self.book = dict(book)
        self.fast_gate = list(fast_gate)
        self.slow_gate = list(slow_gate)
        self.ladder = list(ladder)
        self.mode = mode

        sleeves = set(self.book) | set(self.fast_gate) | set(self.slow_gate)
        self.investable = sorted(sleeves | set(self.ladder))
        self._start_date = None

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        required = list(self.book.keys())
        missing = [a for a in required if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required sleeve assets: {missing}")

        prices_m = prices_daily[required].groupby(prices_daily.index.to_period("M")).tail(1)

        valid_dates = []
        for asset in required:
            s = prices_m[asset].dropna()
            need = SLOW_MONTHS + 1
            if len(s) < need:
                raise ValueError(
                    f"{asset} has only {len(s)} monthly observations; at least {need} required for the slow gate."
                )
            valid_dates.append(s.index[need - 1])

        return max(valid_dates)

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        universe = sorted(set(self.book) | set(self.ladder))
        prices_m = prices_daily[universe].groupby(prices_daily.index.to_period("M")).tail(1)

        fast_avg = prices_m.rolling(FAST_MONTHS).mean()
        slow_avg = prices_m.rolling(SLOW_MONTHS).mean()

        B = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)

        # Consecutive months each sleeve's gate has been off.
        off_count = {s: 0 for s in self.book}

        for date in prices_m.index:
            row = pd.Series(0.0, index=self.investable)

            for sleeve, w in self.book.items():
                if sleeve in self.fast_gate:
                    gate_on = prices_m.loc[date, sleeve] > fast_avg.loc[date, sleeve]
                else:
                    gate_on = prices_m.loc[date, sleeve] > slow_avg.loc[date, sleeve]

                if gate_on or pd.isna(gate_on):
                    off_count[sleeve] = 0
                    row[sleeve] += w
                else:
                    off_count[sleeve] += 1
                    rung = min(off_count[sleeve], len(self.ladder)) - 1
                    row[self.ladder[rung]] += w

            B.loc[date] = row

        weight_sums = B.sum(axis=1)
        bad = ~np.isclose(weight_sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"Monthly AWEA weights do not sum to 1.0. First bad date: {B.index[bad][0]}")

        return B

    # --------------------------------------------------------
    # DAILY EXECUTION
    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily: pd.DataFrame, initial_wealth: float = 1.0) -> AlgoResult:

        monthly_weights = self._compute_monthly_weights(prices_daily)

        start_date = self.compute_valid_start_date(prices_daily)
        self._start_date = start_date

        px = prices_daily[self.investable].loc[start_date:].sort_index()
        X_d = px.pct_change().add(1.0).fillna(1.0)

        combined_index = monthly_weights.index.union(px.index).sort_values()

        # Convention A (standardized 2026-10-12): B_d[t] = weights decided at
        # close t; the runner's B.shift(1) applies the one-day execution lag.
        # (This file was missed by the Oct-12 timing-standardization batches
        # and still carried the old .ffill().shift(1) double-shift.)
        B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)

        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(f"Daily AWEA weights do not sum to 1.0. First bad date: {bad_dates[0]}")

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)


# ============================================================
# MAIN
# ============================================================
def main():
    from utils_plotting import compute_stats

    for mode in ["awea_standard", "awea_europe"]:
        cfg = AWEA_MODE_REGISTRY[mode]
        tickers = sorted(set(cfg["book"]) | set(cfg["ladder"]))

        print(f"\n>>> Running: {mode}")
        prices = yf.download(tickers, start="2008-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        algo = AWEA.from_registry(mode)
        res = algo.run(prices)

        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        print(f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | MaxDD: {stats['MaxDD']:.2%}")


if __name__ == "__main__":
    main()
