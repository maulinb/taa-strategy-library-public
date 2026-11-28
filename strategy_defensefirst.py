#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Thomas D. Carlson (2025), "Defense First"
  - URL: 14_carlson_defense_first.pdf (codebase)
  - Status: verified replication
  - What we implemented: Rotate TLT/GLD/DBC/UUP 40/30/20/10 by 13612 momentum; sleeve below T-bill momentum → SPY.
  - Our deviations: None material.
  - Validation: Ours 9.40%/0.9282/-24.05% (Defense First, 2008-06-02→2026-10-08) vs SPY B&H 11.85%/0.60/−50.7%, SPY-200D 9.79%/0.78/−24.4% (same window); no paper figure on file
  - 2026-10-13 audit fix: run() returned B_d with an inner .shift(1);
    the library runner's own shift(1) double-lagged every monthly
    signal to t+2. B_d is now Convention-A signal-date weights
    (runner applies the single one-day lag); the standalone check
    uses the runner convention. Re-validate after this change before
    quoting the figures above. (Also consumed by strategy_dfzweig.py,
    whose thrust override was already signal-date — now consistent.)

Defense First Tactical Asset Allocation
Thomas Carlson / AllocateSmartly specification

Verified rules
--------------
At the close of the last trading day of each month:

1. Calculate momentum for:
       TLT
       GLD
       DBC  (intentional PDBC proxy)
       UUP
       BIL

2. Momentum is the equal-weighted average of:
       1-month total return
       3-month total return
       6-month total return
       12-month total return

3. Rank the four defensive assets from highest to lowest momentum.

4. Assign the ranked slots:
       Rank 1 = 40%
       Rank 2 = 30%
       Rank 3 = 20%
       Rank 4 = 10%

5. If a defensive asset's momentum is less than BIL momentum,
   its assigned slot is instead allocated to SPY.

6. Rebalance monthly.

Execution
---------
The signal is determined using the closing price on the final
trading day of the month and becomes effective on the next
trading day.

Therefore the strategy contains exactly one trading-day
execution lag and no look-ahead bias.

Important
---------
DBC is intentionally retained as the historical proxy for PDBC,
as requested. AllocateSmartly itself uses DBC as a stand-in
before PDBC became available.

ALGORITHM INTUITION:
  Bets that the allocation itself should adapt to conditions — shifting between aggressive and defensive sleeves based on volatility, momentum, or other regime signals. A meta-strategy: the allocation rule changes with the environment.

WHEN IT WORKS:
  Volatile regime-switching markets where static allocation would suffer — the adaptation moves to defense before deep drawdowns and re-risks for recoveries.

WHEN IT DOESN'T:
  Whipsaw regimes where the adaptation triggers too often, generating turnover without benefit. Adaptation rules add parameters that can overfit to historical regime patterns that don't repeat.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: None material. Replication status: verified.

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
  - Strategy-specific: none — see paper map and full library run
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
from utils_plotting import plot_standard_dashboard

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "DBC", "GLD", "SPY", "TLT", "UUP"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}


class DefenseFirstExact(Algo):
    """
    Carlson's Defense First Tactical Asset Allocation.

    The portfolio is determined monthly from completed month-end
    information and implemented on the following trading day.

    DBC is intentionally used as the PDBC proxy.
    """

    def __init__(
        self,
        config=None,
        **kwargs,
    ):
        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.defensive_pool = [
            "TLT",
            "GLD",
            "DBC",  # Intentional PDBC proxy
            "UUP",
        ]

        self.fallback = tickers["fallback"]
        self.hurdle = tickers["hurdle"]

        # Rank 1, 2, 3, 4
        self.weights_tier = [
            0.40,
            0.30,
            0.20,
            0.10,
        ]

    # ================================================================
    # REGISTRY CONSTRUCTOR (runner discovery)
    # ================================================================

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "DefenseFirstExact":
        key = mode.lower()
        if key not in MODE_REGISTRY:
            raise ValueError(f"Unknown Defense First registry mode: {mode}")
        cfg = MODE_REGISTRY[key].copy()
        return DefenseFirstExact(
            config=cfg,
            **cfg,
            **kwargs,
        )

    # ================================================================
    # MOMENTUM
    # ================================================================

    @staticmethod
    def _momentum_13612(prices_m):
        """
        Carlson's 1/3/6/12-month momentum.

        Each component is a total-return percentage change and the
        four observations are equally weighted.

        prices_m contains actual month-end observations.
        """

        r1 = prices_m.pct_change(1)
        r3 = prices_m.pct_change(3)
        r6 = prices_m.pct_change(6)
        r12 = prices_m.pct_change(12)

        return (r1 + r3 + r6 + r12) / 4.0

    # ================================================================
    # SIGNAL GENERATION
    # ================================================================

    def get_signals(self, prices):
        """
        Generate month-end portfolio weights.

        Important:
            These are SIGNAL weights dated at the month-end.
            The execution lag is applied exactly once in run().
        """

        if not isinstance(
            prices.index,
            pd.DatetimeIndex,
        ):
            raise TypeError("prices must have a DatetimeIndex.")

        # ------------------------------------------------------------
        # Required assets
        # ------------------------------------------------------------

        required = list(dict.fromkeys(self.defensive_pool + [self.fallback, self.hurdle]))

        missing = [ticker for ticker in required if ticker not in prices.columns]

        if missing:
            raise ValueError("Defense First is missing required price columns: " + ", ".join(missing))

        # ------------------------------------------------------------
        # Clean and sort price data.
        #
        # Do NOT forward-fill here.
        #
        # Month-end momentum should be based on actual observed
        # prices rather than synthesizing a price from an earlier
        # observation.
        # ------------------------------------------------------------

        px = prices[required].copy()

        px = px[~px.index.duplicated(keep="last")]

        px = px.sort_index()

        # ------------------------------------------------------------
        # Last actual trading observation in each calendar month.
        #
        # This correctly handles weekends and exchange holidays.
        # ------------------------------------------------------------

        prices_m = px.groupby(px.index.to_period("M")).tail(1)

        if prices_m.empty:
            raise ValueError("Defense First has no monthly price observations.")

        # ------------------------------------------------------------
        # Momentum
        # ------------------------------------------------------------

        momentum = self._momentum_13612(prices_m)

        # ------------------------------------------------------------
        # Only these assets need valid momentum:
        #
        #   TLT
        #   GLD
        #   DBC
        #   UUP
        #   BIL
        #
        # SPY is only the fallback asset and does not require a
        # momentum score.
        # ------------------------------------------------------------

        momentum_required = self.defensive_pool + [self.hurdle]

        valid_momentum = momentum.dropna(
            subset=momentum_required,
            how="any",
        )

        if valid_momentum.empty:
            raise ValueError("Defense First has insufficient monthly history to calculate 12-month momentum.")

        # ------------------------------------------------------------
        # Signal weights
        # ------------------------------------------------------------

        signals = pd.DataFrame(
            0.0,
            index=valid_momentum.index,
            columns=required,
        )

        for date in valid_momentum.index:
            scores = valid_momentum.loc[date]

            hurdle_score = scores[self.hurdle]

            # --------------------------------------------------------
            # Rank defensive assets.
            #
            # Primary sort:
            #     momentum descending
            #
            # Secondary sort:
            #     ticker ascending
            #
            # The secondary key only matters in an exact tie.
            # --------------------------------------------------------

            ranked_defensives = sorted(
                self.defensive_pool,
                key=lambda ticker: ticker,
            )

            ranked_defensives.sort(
                key=lambda ticker: scores[ticker] if pd.notna(scores[ticker]) else -np.inf,
                reverse=True,
            )

            # --------------------------------------------------------
            # Allocate 40/30/20/10 by rank.
            #
            # If momentum is LESS THAN BIL momentum, the slot goes
            # to SPY.
            #
            # Equality passes the hurdle because the specification
            # says "less than" BIL.
            # --------------------------------------------------------

            for tier_weight, asset in zip(
                self.weights_tier,
                ranked_defensives,
                strict=False,
            ):
                asset_score = scores[asset]

                if pd.notna(asset_score) and pd.notna(hurdle_score) and asset_score < hurdle_score:
                    signals.loc[
                        date,
                        self.fallback,
                    ] += tier_weight
                else:
                    signals.loc[
                        date,
                        asset,
                    ] += tier_weight

            # --------------------------------------------------------
            # Strict 100% allocation check.
            # --------------------------------------------------------

            weight_sum = signals.loc[date].sum()

            if not np.isclose(
                weight_sum,
                1.0,
                atol=1e-10,
            ):
                raise ValueError(f"Defense First weights on {date.date()} sum to {weight_sum:.12f}, not 1.0.")

        return signals

    # ================================================================
    # RUN
    # ================================================================

    def run(
        self,
        prices,
        initial_wealth=1.0,
    ):
        """
        Run Defense First.

        Timing:

            Last trading day of month
                    |
                    v
              calculate signal
                    |
                    v
          B_d[t] = weights decided at close t (Convention A)
                    |
                    v
          the library runner's B.shift(1) executes the portfolio
          on the next trading day
                    |
                    v
              earn daily return

        The execution lag is applied exactly once, by the runner.
        """

        if not isinstance(
            prices.index,
            pd.DatetimeIndex,
        ):
            raise TypeError("prices must have a DatetimeIndex.")

        px = prices.copy()

        px = px[~px.index.duplicated(keep="last")]

        px = px.sort_index()

        # ------------------------------------------------------------
        # Generate month-end signals.
        # ------------------------------------------------------------

        monthly_signals = self.get_signals(px)

        # ------------------------------------------------------------
        # Convert month-end signals to signal-date daily weights
        # (Convention A).
        #
        # Example:
        #
        #   Jan 31: signal calculated
        #   Feb 01: signal becomes active (via the runner's B.shift(1))
        #
        # reindex -> ffill
        #
        # B_d[t] = weights decided at close t; the library runner
        # applies the one-day execution lag via B.shift(1). (The
        # pre-2026-10-13 inner .shift(1) double-lagged signals to t+2
        # in the runner.)
        # ------------------------------------------------------------

        combined_index = monthly_signals.index.union(px.index).sort_values()

        daily_weights = monthly_signals.reindex(combined_index).ffill().reindex(px.index)

        # ------------------------------------------------------------
        # Remove the pre-strategy period before the first executable
        # signal.
        # ------------------------------------------------------------

        active = daily_weights.sum(axis=1).gt(0)

        if not active.any():
            raise ValueError("Defense First produced no executable portfolio.")

        first_active = active.idxmax()

        daily_weights = daily_weights.loc[first_active:]

        px = px.loc[daily_weights.index]

        # ------------------------------------------------------------
        # Validate daily portfolio weights.
        # ------------------------------------------------------------

        weight_sums = daily_weights.sum(axis=1)

        valid = np.isclose(
            weight_sums.values,
            1.0,
            atol=1e-10,
        )

        if not np.all(valid):
            bad = weight_sums.loc[~valid]

            raise ValueError(f"Defense First daily weights do not sum to 1. First invalid rows:\n{bad.head()}")

        # ------------------------------------------------------------
        # Gross asset returns.
        #
        # yfinance auto_adjust=True in the standalone test produces
        # dividend/split-adjusted prices, which is appropriate for
        # total-return momentum.
        # ------------------------------------------------------------

        X = px.pct_change().add(1.0)

        # ------------------------------------------------------------
        # Result
        # ------------------------------------------------------------

        result = AlgoResult(
            B=daily_weights,
            X=X,
            initial_wealth=initial_wealth,
        )

        result.mode = "DefenseFirst"

        return result


# ================================================================
# MODE REGISTRY (runner discovery)
# ================================================================

MODE_REGISTRY = {
    "defensefirst_standard": {
        "tickers": {
            "fallback": "SPY",  # fallback asset when a slot fails the hurdle
            "hurdle": "BIL",  # absolute-momentum hurdle (T-bills)
        },
        "label": "Defense First (Carlson 2025: 40/30/20/10 rank, BIL hurdle, SPY fallback)",
        "citation": (
            "Carlson (2025), 'Defense First: A Multi-Asset Tactical Model "
            "for Adaptive Downside Protection' (SSRN): monthly, rank "
            "TLT/GLD/DBC/UUP on avg(1/3/6/12m) total return, 40/30/20/10 "
            "across ranks; any slot failing the BIL absolute-momentum "
            "hurdle goes to SPY"
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"DefenseFirstExact": ["defensefirst_standard"]}


# ================================================================
# STANDALONE TEST / PERFORMANCE
# ================================================================

if __name__ == "__main__":
    cfg = MODE_REGISTRY["defensefirst_standard"]

    # ------------------------------------------------------------
    # Strategy
    # ------------------------------------------------------------

    algo = DefenseFirstExact.from_registry("defensefirst_standard")

    universe = sorted(set(algo.defensive_pool) | set(cfg["tickers"].values()))

    print(">>> Downloading Daily Data...")

    data = yf.download(
        universe,
        start="2007-01-01",
        auto_adjust=True,
        progress=False,
    )

    # ------------------------------------------------------------
    # Handle yfinance MultiIndex output.
    # ------------------------------------------------------------

    if isinstance(
        data.columns,
        pd.MultiIndex,
    ):
        prices_daily = data["Close"].copy()
    else:
        prices_daily = data.copy()

    prices_daily = prices_daily.sort_index()

    missing = [ticker for ticker in universe if ticker not in prices_daily.columns]

    if missing:
        raise ValueError("Missing downloaded tickers: " + ", ".join(missing))

    # ------------------------------------------------------------
    # Strategy (already constructed above via from_registry)
    # ------------------------------------------------------------

    res = algo.run(
        prices_daily,
        initial_wealth=1.0,
    )

    # ------------------------------------------------------------
    # IMPORTANT:
    #
    # run() returns Convention-A signal-date weights: B_d[t] =
    # weights decided at close t. The one-day execution lag is
    # applied by the consumer via B.shift(1) (the library runner
    # does this; the standalone check below does it too).
    #
    # Therefore:
    #
    #     CORRECT:
    #         (res.B.shift(1) * (res.X - 1.0))
    #
    #     WRONG:
    #         res.B * (res.X - 1.0)   (lets signals earn the signal
    #                                  day's own return = 1-day lookahead)
    #
    # (Pre-2026-10-13 run() applied the lag internally and this
    # comment said the opposite; the internal shift double-lagged
    # signals to t+2 under the runner. Fixed 2026-10-13.)
    # ------------------------------------------------------------

    daily_rets = (res.B.shift(1) * (res.X - 1.0)).sum(axis=1).dropna()

    equity = (1.0 + daily_rets).cumprod()

    # ------------------------------------------------------------
    # Fallback-asset benchmark
    # ------------------------------------------------------------

    benchmark_rets = prices_daily[cfg["tickers"]["fallback"]].pct_change().reindex(equity.index).fillna(0.0)

    benchmark_equity = (1.0 + benchmark_rets).cumprod()

    # ------------------------------------------------------------
    # Performance statistics
    # ------------------------------------------------------------

    total_days = (equity.index[-1] - equity.index[0]).days

    years = total_days / 365.25

    if years <= 0:
        raise ValueError("Insufficient time span to calculate CAGR.")

    cagr_strat = (equity.iloc[-1] ** (1.0 / years) - 1.0) * 100.0

    cagr_bench = (benchmark_equity.iloc[-1] ** (1.0 / years) - 1.0) * 100.0

    dd_strat = (equity / equity.cummax() - 1.0).min() * 100.0

    dd_bench = (benchmark_equity / benchmark_equity.cummax() - 1.0).min() * 100.0

    print("\n" + "=" * 65)
    print("       DEFENSE FIRST — CARLSON / ALLOCATESMARTLY")
    print("=" * 65)

    print(f"Period:           {equity.index[0].date()} to {equity.index[-1].date()}")

    print("-" * 65)
    print(f"Strategy CAGR:    {cagr_strat:.2f}%")
    print(f"Benchmark CAGR:   {cagr_bench:.2f}%")

    print("-" * 65)
    print(f"Max Strategy DD:  {dd_strat:.2f}%")
    print(f"Max Benchmark DD: {dd_bench:.2f}%")

    print("-" * 65)
    print(f"Final Value:      {equity.iloc[-1]:.2f}x")

    print("=" * 65)

    # ------------------------------------------------------------
    # Dashboard
    # ------------------------------------------------------------

    plot_standard_dashboard(
        equity=equity,
        benchmark=benchmark_equity,
        port_rets=daily_rets,
        weights=res.B,
        title=("Defense First: Dynamic BIL Hurdle + Rank-First"),
    )
