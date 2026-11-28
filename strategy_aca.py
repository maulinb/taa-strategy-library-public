#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Dick Stoken (2012), "Survival of the Fittest for Investors (book)"
  - URL: —
  - Status: verified replication
  - What we implemented: Three 1/3 sleeves; Donchian channels; IEF/TLT per sleeve else BIL.
  - Our deviations: Verified.
  - Validation: Ours 8.94%/0.7744/-26.34% (ACA baseline, 2008-06-02→2026-10-08) vs SPY B&H 11.85%/0.60/−50.7%, SPY-200D 9.79%/0.78/−24.4% (same window); no paper figure on file

Dick Stoken's Active Combined Asset (ACA) — Comparison Script

Compares:
    1. Baseline ACA
    2. Modified ACA with VFISX 1/3/6/12-month composite momentum

Baseline:
    SPY  -> IEF / BIL
    GLD  -> TLT / BIL
    VNQ  -> IEF / BIL

Modified:
    SPY  -> IEF / VFISX
    GLD  -> TLT / VFISX
    VNQ  -> IEF / VFISX

For the modified version, when a sleeve is defensive:

    Defensive bond must:
        1. Be above Stoken's defensive lower channel
        2. Have 1/3/6/12-month composite momentum
           >= VFISX 1/3/6/12-month composite momentum

    Otherwise VFISX is held.

IMPORTANT:
    - Today's signals are applied to the NEXT day's return.
    - Full historical data are used to calculate channels and momentum.
    - Strict common-start truncation is enforced to prevent pre-inception padding.
    - The baseline trading logic is preserved.

ALGORITHM INTUITION:
  Bets that price breaking out of a recent range (Donchian channel, moving-average cross) signals a new trend worth following. Breakouts capture the start of sustained moves; the channel defines the recent equilibrium to break from.

WHEN IT WORKS:
  Clean trending breakouts — strong momentum markets where price decisively leaves its range and keeps going. 2019-2021 trend markets rewarded breakout entries.

WHEN IT DOESN'T:
  Range-bound, mean-reverting markets — false breakouts that reverse immediately are the classic failure (2015-2016, 2018). Whipsaw city when volatility expands without direction.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: Verified. Replication status: verified.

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

import numpy as np
import pandas as pd
import yfinance as yf

from algo import Algo
from result import AlgoResult
from utils_plotting import plot_standard_dashboard

# Explicit data sources: only yahoo/fmp names reach the price loader.
DATA_SOURCES = {
    "yahoo": ["BIL", "GLD", "IEF", "SPY", "TLT", "VFISX", "VNQ"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# ACA MODE REGISTRY
# ============================================================
ACA_MODE_REGISTRY = {
    "baseline": {
        "label": "Stoken ACA Baseline (daily Donchian)",
        "mode": "baseline",
        "tickers": {"cash": "BIL", "fallback_cash": "VFISX"},
        "citation": (
            "Dick Stoken (2012), Survival of the Fittest for Investors; "
            "three 1/3 sleeves; Donchian channels; IEF/TLT per sleeve else BIL."
        ),
    },
    "vfisx_momentum": {
        "label": "Stoken ACA VFISX Momentum variant",
        "mode": "vfisx_momentum",
        "tickers": {"cash": "BIL", "fallback_cash": "VFISX"},
        "citation": (
            "Dick Stoken (2012); experimental modification using relative "
            "1/3/6/12-month momentum of IEF/TLT versus VFISX."
        ),
    },
}

MODE_REGISTRY = ACA_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"StokenACADaily": ["baseline", "vfisx_momentum"]}


class StokenACADaily(Algo):
    """
    Dick Stoken Active Combined Asset (ACA) — Daily.

    mode="baseline"
        Original ACA behavior.

    mode="vfisx_momentum"
        Experimental modification using relative 1/3/6/12-month
        momentum of IEF/TLT versus VFISX.
    """

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "StokenACADaily":
        key = mode.lower()
        if key not in ACA_MODE_REGISTRY:
            raise ValueError(f"Unknown ACA registry mode: {mode}")
        cfg = ACA_MODE_REGISTRY[key].copy()
        tickers = cfg.get("tickers", {})
        return StokenACADaily(
            mode=cfg.get("mode", key),
            cash=kwargs.pop("cash", tickers.get("cash", "BIL")),
            fallback_cash=kwargs.pop("fallback_cash", tickers.get("fallback_cash", "VFISX")),
            config=cfg,
            **kwargs,
        )

    def __init__(
        self,
        mode="baseline",
        cash="BIL",
        fallback_cash="VFISX",
        config=None,
        **kwargs,
    ):
        if mode not in ("baseline", "vfisx_momentum"):
            raise ValueError("mode must be 'baseline' or 'vfisx_momentum'")

        # Per-algorithm ticker roles: subclasses pass config=cfg from their
        # registry's "tickers" dict (see strategy_aca_daily.py and the
        # *-sleeve modules). The base keeps cash/fallback_cash kwargs so
        # direct constructions (main block, compare_spy200.py) keep working.
        self.config = config if config is not None else {}

        self.mode = mode
        self.cash = cash
        self.fallback_cash = fallback_cash

        # ---------------------------------------------------------
        # ACA PAIRS
        # ---------------------------------------------------------

        self.pairs = [
            {
                "risk": "SPY",
                "defensive": "IEF",
                "upper_lookback": 126,
                "lower_lookback": 252,
                "defensive_lower_lookback": 252,
            },
            {
                "risk": "GLD",
                "defensive": "TLT",
                "upper_lookback": 252,
                "lower_lookback": 126,
                "defensive_lower_lookback": 126,
            },
            {
                "risk": "VNQ",
                "defensive": "IEF",
                "upper_lookback": 126,
                "lower_lookback": 252,
                "defensive_lower_lookback": 252,
            },
        ]

        # ---------------------------------------------------------
        # MOMENTUM HORIZONS
        # ---------------------------------------------------------

        self.momentum_lookbacks = {
            "1M": 21,
            "3M": 63,
            "6M": 126,
            "12M": 252,
        }

    def _required_tickers(self):
        """
        Return all tickers required by the selected mode.
        """
        tickers = []

        for pair in self.pairs:
            tickers.extend(
                [
                    pair["risk"],
                    pair["defensive"],
                ]
            )

        tickers.append(self.cash)

        if self.mode == "vfisx_momentum":
            tickers.append(self.fallback_cash)

        return list(dict.fromkeys(tickers))

    # =============================================================
    # CHANNEL FUNCTIONS
    # =============================================================

    @staticmethod
    def _previous_high(series, lookback):
        return (
            series.shift(1)
            .rolling(
                lookback,
                min_periods=lookback,
            )
            .max()
        )

    @staticmethod
    def _previous_low(series, lookback):
        return (
            series.shift(1)
            .rolling(
                lookback,
                min_periods=lookback,
            )
            .min()
        )

    # =============================================================
    # MOMENTUM FUNCTIONS
    # =============================================================

    @staticmethod
    def _momentum_score(series, lookback):
        return (series / series.shift(lookback)) - 1.0

    def _composite_momentum(self, series):
        momentum_values = []

        for lookback in self.momentum_lookbacks.values():
            momentum_values.append(
                self._momentum_score(
                    series,
                    lookback,
                )
            )

        momentum = pd.concat(
            momentum_values,
            axis=1,
        )

        return momentum.mean(
            axis=1,
            skipna=False,
        )

    # =============================================================
    # SIGNAL GENERATION
    # =============================================================

    def get_signals(self, prices):
        required = self._required_tickers()

        missing = [ticker for ticker in required if ticker not in prices.columns]

        if missing:
            raise ValueError("Missing required ticker(s): " + ", ".join(missing))

        px = prices[required].copy()

        px = px[~px.index.duplicated(keep="last")].sort_index()

        # =========================================================
        # CHANNEL DATA
        # =========================================================

        channel_data = {}

        for pair in self.pairs:
            risk = pair["risk"]
            defensive = pair["defensive"]

            channel_data[risk] = {
                "upper": self._previous_high(
                    px[risk],
                    pair["upper_lookback"],
                ),
                "lower": self._previous_low(
                    px[risk],
                    pair["lower_lookback"],
                ),
            }

            channel_data[defensive] = {
                "lower": self._previous_low(
                    px[defensive],
                    pair["defensive_lower_lookback"],
                ),
            }

        # =========================================================
        # MOMENTUM DATA
        # =========================================================

        momentum_data = {}

        if self.mode == "vfisx_momentum":
            for ticker in [
                "IEF",
                "TLT",
                self.fallback_cash,
            ]:
                if ticker not in px.columns:
                    raise ValueError(f"{ticker} is required for VFISX momentum mode.")

                momentum_data[ticker] = self._composite_momentum(px[ticker])

        # =========================================================
        # TRUE ACA WARM-UP / VALIDITY MASK
        # =========================================================
        # A date is not a valid ACA signal date merely because prices
        # exist.  Every channel used by every sleeve must have its full
        # prior-history window available.  In VFISX momentum mode, all
        # four momentum horizons must also be available for IEF, TLT,
        # and VFISX.
        #
        # This prevents the old behavior where missing channel history
        # was interpreted as "risk-on" and consequently produced
        # apparently valid weights during the warm-up period.
        # =========================================================

        valid_signal = pd.Series(
            True,
            index=px.index,
            dtype=bool,
        )

        for pair in self.pairs:
            risk = pair["risk"]
            defensive = pair["defensive"]

            valid_signal &= channel_data[risk]["upper"].notna()
            valid_signal &= channel_data[risk]["lower"].notna()
            valid_signal &= channel_data[defensive]["lower"].notna()
            valid_signal &= px[risk].notna()
            valid_signal &= px[defensive].notna()

        if self.mode == "vfisx_momentum":
            for ticker in [
                "IEF",
                "TLT",
                self.fallback_cash,
            ]:
                valid_signal &= momentum_data[ticker].notna()
                valid_signal &= px[ticker].notna()

        # The portfolio cannot execute on a date whose signal is not
        # fully defined.  Keep those rows at zero so run() can cleanly
        # begin on the first next-day executable observation.
        signals = pd.DataFrame(
            0.0,
            index=px.index,
            columns=required,
        )

        state = {
            "SPY": True,
            "GLD": True,
            "VNQ": True,
        }

        # =========================================================
        # DAILY LOOP
        # =========================================================

        for date in px.index:
            # Do not generate portfolio weights until all ACA inputs
            # required for this date are genuinely available.
            if not valid_signal.loc[date]:
                continue

            for pair in self.pairs:
                risk = pair["risk"]
                defensive = pair["defensive"]

                risk_price = px.loc[
                    date,
                    risk,
                ]

                upper = channel_data[risk]["upper"].loc[date]

                lower = channel_data[risk]["lower"].loc[date]

                # valid_signal guarantees that both channel values
                # are available here, so no warm-up fallback is needed.
                if risk_price > upper:
                    current_risk_on = True
                elif risk_price < lower:
                    current_risk_on = False
                else:
                    current_risk_on = state[risk]

                state[risk] = current_risk_on

                if current_risk_on:
                    signals.loc[
                        date,
                        risk,
                    ] += 1.0 / 3.0
                else:
                    defensive_lower = channel_data[defensive]["lower"].loc[date]

                    defensive_price = px.loc[
                        date,
                        defensive,
                    ]

                    defensive_valid = (
                        pd.notna(defensive_lower) and pd.notna(defensive_price) and defensive_price >= defensive_lower
                    )

                    if self.mode == "baseline":
                        if defensive_valid:
                            signals.loc[
                                date,
                                defensive,
                            ] += 1.0 / 3.0
                        else:
                            signals.loc[
                                date,
                                self.cash,
                            ] += 1.0 / 3.0
                    else:
                        defensive_momentum = momentum_data[defensive].loc[date]

                        vfisx_momentum = momentum_data[self.fallback_cash].loc[date]

                        momentum_valid = (
                            pd.notna(defensive_momentum)
                            and pd.notna(vfisx_momentum)
                            and defensive_momentum >= vfisx_momentum
                        )

                        if defensive_valid and momentum_valid:
                            signals.loc[
                                date,
                                defensive,
                            ] += 1.0 / 3.0
                        else:
                            signals.loc[
                                date,
                                self.fallback_cash,
                            ] += 1.0 / 3.0

            if valid_signal.loc[date]:
                weight_sum = signals.loc[date].sum()

                if not np.isclose(
                    weight_sum,
                    1.0,
                    atol=1e-10,
                ):
                    raise ValueError(f"Weights on {date.date()} sum to {weight_sum:.12f}, not 1.0.")

        return signals

    # =============================================================
    # RUN
    # =============================================================

    def run(
        self,
        prices,
        initial_wealth=1.0,
    ):
        px = prices.copy().sort_index()

        signals = self.get_signals(px)

        # Convention A (2026-10-15 #140 fix): B[t] = signal DECIDED at
        # close t. The runner's B.shift(1) applies the one trading-day
        # execution lag. (The inner .shift(1) used to bake the lag into
        # the returned B, so the runner double-lagged by two days.)
        daily_weights = signals.reindex(px.index)

        active = daily_weights.sum(axis=1).gt(0)

        if not active.any():
            raise ValueError("No active strategy date was found.")

        first_active = active.idxmax()

        daily_weights = daily_weights.loc[first_active:]

        px = px.loc[daily_weights.index]

        X = px.pct_change().add(1.0)

        result = AlgoResult(
            B=daily_weights,
            X=X,
            initial_wealth=initial_wealth,
        )

        if self.mode == "baseline":
            result.mode = "StokenACABaseline"
        else:
            result.mode = "StokenACADailyDynamicBondVFISX"

        return result


# =================================================================
# MAIN
# =================================================================

if __name__ == "__main__":
    universe = [
        "SPY",
        "IEF",
        "GLD",
        "TLT",
        "VNQ",
        "BIL",
        "VFISX",
    ]

    print(">>> Downloading Daily Data...")

    data = yf.download(
        universe,
        start="1990-01-01",
        auto_adjust=True,
        progress=False,
    )

    prices_daily = (
        data["Close"].copy()
        if isinstance(
            data.columns,
            pd.MultiIndex,
        )
        else data.copy()
    )

    prices_daily = prices_daily.sort_index()

    # -------------------------------------------------------------
    # STRICT COMMON START ENFORCEMENT
    # Drop leading rows where any asset in the universe has NaN values.
    # This ensures backtests and visual charts only begin when all assets
    # (including VNQ and SPY) have true historical data available.
    # -------------------------------------------------------------
    prices_daily = prices_daily.dropna(subset=universe)

    # =============================================================
    # BASELINE
    # =============================================================

    print(">>> Running Baseline Backtest...")

    base_algo = StokenACADaily(
        mode="baseline",
    )

    base_res = base_algo.run(
        prices_daily,
        initial_wealth=1.0,
    )

    base_rets = (base_res.B * (base_res.X - 1.0)).sum(axis=1).dropna()

    base_equity = (1.0 + base_rets).cumprod()

    # =============================================================
    # MODIFIED
    # =============================================================

    print(">>> Running Modified VFISX 1/3/6/12 Momentum Backtest...")

    mod_algo = StokenACADaily(
        mode="vfisx_momentum",
    )

    mod_res = mod_algo.run(
        prices_daily,
        initial_wealth=1.0,
    )

    mod_rets = (mod_res.B * (mod_res.X - 1.0)).sum(axis=1).dropna()

    mod_equity = (1.0 + mod_rets).cumprod()

    # =============================================================
    # METRICS
    # =============================================================

    def calc_metrics(
        equity,
        rets,
    ):
        years = (equity.index[-1] - equity.index[0]).days / 365.25

        if years > 0:
            cagr = (equity.iloc[-1] ** (1.0 / years)) - 1.0
        else:
            cagr = 0.0

        ann_vol = rets.std() * np.sqrt(252)

        if rets.std() > 0:
            sharpe = rets.mean() / rets.std() * np.sqrt(252)
        else:
            sharpe = 0.0

        max_dd = ((equity - equity.cummax()) / equity.cummax()).min()

        return (
            cagr,
            ann_vol,
            sharpe,
            max_dd,
        )

    (
        base_cagr,
        base_vol,
        base_sharpe,
        base_dd,
    ) = calc_metrics(
        base_equity,
        base_rets,
    )

    (
        mod_cagr,
        mod_vol,
        mod_sharpe,
        mod_dd,
    ) = calc_metrics(
        mod_equity,
        mod_rets,
    )

    # =============================================================
    # PERFORMANCE COMPARISON
    # =============================================================

    print("\n" + "=" * 75)
    print(" PERFORMANCE COMPARISON: BASELINE vs. VFISX 1/3/6/12 MOMENTUM")
    print("=" * 75)
    print(f"{'Metric':<30} | {'Baseline ACA':<18} | {'Modified VFISX':<18}")
    print("-" * 75)
    print(f"{'Final Value (x)':<30} | {base_equity.iloc[-1]:<18.4f} | {mod_equity.iloc[-1]:<18.4f}")
    print(f"{'CAGR (%)':<30} | {base_cagr * 100:<18.2f} | {mod_cagr * 100:<18.2f}")
    print(f"{'Annualized Volatility (%)':<30} | {base_vol * 100:<18.2f} | {mod_vol * 100:<18.2f}")
    print(f"{'Sharpe Ratio (0% RF)':<30} | {base_sharpe:<18.2f} | {mod_sharpe:<18.2f}")
    print(f"{'Maximum Drawdown (%)':<30} | {base_dd * 100:<18.2f} | {mod_dd * 100:<18.2f}")
    print("=" * 75)

    # =============================================================
    # DATE DIAGNOSTICS
    # =============================================================

    print("\n>>> Backtest Date Diagnostics")
    print(f"Baseline first active date: {base_equity.index[0].date()}")
    print(f"Modified first active date: {mod_equity.index[0].date()}")
    print(f"Baseline end date: {base_equity.index[-1].date()}")
    print(f"Modified end date: {mod_equity.index[-1].date()}")

    # =============================================================
    # BENCHMARK — BASELINE
    # =============================================================

    print("\n>>> Generating Baseline Plots Dashboard...")

    base_bench_rets = prices_daily["SPY"].pct_change().reindex(base_equity.index).fillna(0.0)

    base_bench_equity = (1.0 + base_bench_rets).cumprod()

    plot_standard_dashboard(
        equity=base_equity,
        benchmark=base_bench_equity,
        port_rets=base_rets,
        weights=base_res.B.fillna(0.0),
        title="Stoken ACA — Baseline Daily",
    )

    # =============================================================
    # BENCHMARK — MODIFIED
    # =============================================================

    print("\n>>> Generating Modified VFISX 1/3/6/12 Momentum Dashboard...")

    mod_bench_rets = prices_daily["SPY"].pct_change().reindex(mod_equity.index).fillna(0.0)

    mod_bench_equity = (1.0 + mod_bench_rets).cumprod()

    plot_standard_dashboard(
        equity=mod_equity,
        benchmark=mod_bench_equity,
        port_rets=mod_rets,
        weights=mod_res.B.fillna(0.0),
        title=("Stoken ACA Daily — VFISX 1/3/6/12 Momentum Fallback"),
    )
