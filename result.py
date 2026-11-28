#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Results module for portfolio_selection framework.
Contains AlgoResult and ListResult classes for storing and analyzing algorithm results.

Maulin authored, with modifications to fix return capping and weight normalization issues affecting Total Wealth.
"""

import hashlib
import pickle
from typing import Tuple, Union

import numpy as np
import pandas as pd
from numpy.typing import NDArray

from utils import capm, sharpe, sharpe_std, to_rebalance, toolsFreq, ulcer


def _x_not_finite_message(X, xmax) -> str:
    """Explain why AlgoResult rejected its price-relative matrix X."""
    try:
        Xdf = X if isinstance(X, pd.DataFrame) else pd.DataFrame(X)
        n_rows, n_cols = Xdf.shape
        vals = Xdf.to_numpy(dtype=float)
        n_inf = int(np.isinf(vals).sum())
        finite_rows = int(np.isfinite(vals).any(axis=1).sum()) if n_rows else 0
        if n_rows == 0 or n_cols == 0:
            what = f"empty return matrix X (shape {n_rows}x{n_cols})"
        elif n_inf:
            cols = [str(c) for c in Xdf.columns[np.isinf(vals).any(axis=0)]][:10]
            first = Xdf.index[np.isinf(vals).any(axis=1)][0]
            what = f"inf in return matrix X: {n_inf} cell(s), columns {cols}, first at {first}"
        elif finite_rows == 0:
            what = f"no finite price rows after start_date: X is all-NaN (shape {n_rows}x{n_cols})"
        else:
            what = f"X.max().max() = {xmax!r}"
        span = f"{Xdf.index[0]} -> {Xdf.index[-1]}" if n_rows else "n/a"
        return (
            f"AlgoResult: price-relative matrix X is not finite: {what}; "
            f"rows {n_rows}, finite rows {finite_rows}, index {span}, "
            f"columns {[str(c) for c in Xdf.columns[:10]]}"
        )
    except Exception as e:  # never mask the original failure
        return f"AlgoResult: price-relative matrix X is not finite (max={xmax!r}; detail failed: {e})"


class PickleMixin(object):
    def save(self, filename):
        """Save object as a pickle"""
        with open(filename, "wb") as f:
            pickle.dump(self, f, -1)

    @classmethod
    def load(cls, filename):
        """Load pickled object."""
        with open(filename, "rb") as f:
            return pickle.load(f)


class AlgoResult(PickleMixin):
    """Results returned by algo's run method."""

    MAX_WEALTH = 1e100

    def __init__(self, X, B, initial_wealth: float = 1.0):
        """
        :param X: Price relatives.
        :param B: Weights.
        :param initial_wealth: Initial portfolio value (default 1.0).
        """
        self._fee = 0.0
        # Defensive: strategies sometimes pass a Series for single-asset
        # portfolios; coerce to DataFrame so axis=1 ops don't crash (#32).
        if isinstance(B, pd.Series):
            B = B.to_frame()
        if isinstance(X, pd.Series):
            X = X.to_frame()
        self._B = B
        self.rf_rate = 0.0
        self._X = X
        self.initial_wealth = initial_wealth
        self._short_term_tax_rate = 0.51  # Updated short-term tax rate to 51%
        self._long_term_tax_rate = 0.28  # Updated long-term tax rate to 28%

        # FX-RESULT-ASSERT-01: same failure condition and exception type as the
        # old bare assert (AssertionError, so the runner's skip handling is
        # unchanged), but say WHY. An all-NaN X (no finite price rows after
        # start_date, e.g. a price panel truncated by a bad ticker) makes
        # max().max() NaN, and NaN < inf is False.
        _xmax = self.X.max().max()
        if not (_xmax < np.inf):
            raise AssertionError(_x_not_finite_message(self.X, _xmax))

        self._recalculate()

    def count_weight_change_days(self):
        """
        Compute the percentage of days where portfolio weights changed for any asset.
        """
        weights = self.B
        if not isinstance(weights, pd.DataFrame):
            weights = pd.DataFrame(weights, columns=[f"asset_{i}" for i in range(weights.shape[1])])

        weight_change_days = 0
        total_comparisons = len(weights) - 1

        if total_comparisons <= 0:
            return 0.0

        w_array = np.nan_to_num(weights.values, nan=0.0)
        for t in range(1, len(weights)):
            diff = np.abs(w_array[t] - w_array[t - 1])
            if np.any(diff > 1e-8):
                weight_change_days += 1

        percentage = (weight_change_days / total_comparisons) * 100
        return round(percentage, 2)

    def validate_wealth(
        self, tolerance: float = 1e-6, weight_tolerance: float = 1e-5
    ) -> Tuple[bool, float, float, bool, bool, str]:
        """Validate that the cumulative wealth matches the expected wealth, weights sum to approximately 1,
        and weight transitions are feasible based on price changes."""
        computed_wealth = self.total_wealth
        n, m = self._X.shape
        expected_wealth = self.initial_wealth
        wealth_valid = True
        weight_valid = True
        rebalance_valid = True
        weight_message = ""
        rebalance_message = ""

        # Check weights sum to approximately 1
        weight_sums = self._B.sum(axis=1)
        invalid_weights = weight_sums[np.abs(weight_sums - 1.0) > weight_tolerance]
        if not invalid_weights.empty:
            weight_valid = False
            weight_message = f"Invalid weights detected: {len(invalid_weights)} days with weight sums deviating from 1 by more than {weight_tolerance}. Example sums: {invalid_weights[:5].to_list()}"

        # Initialize wealth for rebalancing check
        current_wealth = self.initial_wealth
        invalid_rebalance_days = []

        # Compute expected wealth and check rebalancing feasibility.
        # Convention A (2026-10-15, #102): B[t] decided at close t is held
        # during (t, t+1]. Day 0 has no prior position -> flat (matches
        # _recalculate); the initial purchase of B[0] from cash is always
        # feasible. Warmup/NaN days are skipped, not flagged.
        B_held = self._B.shift(1)
        for t in range(1, n):
            weights_held = B_held.iloc[t].to_numpy()  # == B[t-1]
            weights_target = self._B.iloc[t].to_numpy()  # == B[t]
            price_relatives_t = self._X.iloc[t].to_numpy()
            if not (
                np.all(np.isfinite(weights_held))
                and np.all(np.isfinite(weights_target))
                and np.all(np.isfinite(price_relatives_t))
            ):
                continue

            # Use raw weights, assuming algorithm ensures normalization
            daily_return = np.sum((price_relatives_t - 1) * weights_held) + 1
            fee_cost = 0.0
            if t < n - 1:
                rebalance_diff = self._to_rebalance().iloc[t].abs()
                if isinstance(self.fee, pd.Series):
                    fee_cost = np.sum(rebalance_diff * self.fee)
                else:
                    fee_cost = np.sum(rebalance_diff) * self.fee
            daily_return -= fee_cost
            daily_return = max(daily_return, 1e-10)
            if np.isfinite(daily_return):
                expected_wealth *= daily_return
                expected_wealth = min(expected_wealth, self.MAX_WEALTH)

            # Rebalance feasibility at close t: grown held weights -> target.
            asset_values = current_wealth * weights_held * price_relatives_t
            wealth_after_return = np.sum(asset_values)
            target_values = wealth_after_return * weights_target
            trades = target_values - asset_values
            trade_costs = np.abs(trades) * (self.fee if isinstance(self.fee, float) else self.fee.to_numpy())
            total_trade_cost = np.sum(trade_costs)
            net_cash_flow = np.sum(trades) + total_trade_cost
            wealth_after_rebalance = wealth_after_return - net_cash_flow

            if wealth_after_rebalance < 0 or not np.isfinite(wealth_after_rebalance):
                rebalance_valid = False
                invalid_rebalance_days.append(t)

            current_wealth = wealth_after_rebalance if t < n - 1 else wealth_after_return

        relative_diff = abs(computed_wealth - expected_wealth) / max(abs(expected_wealth), 1e-10)
        wealth_valid = relative_diff <= tolerance

        wealth_message = f"Wealth {'Validated' if wealth_valid else 'Validation Failed'}: Computed={computed_wealth:.6f}, Expected={expected_wealth:.6f}, Relative Diff={relative_diff:.6f} {'within' if wealth_valid else 'exceeds'} tolerance {tolerance}."
        weight_message = f"Weights {'Validated' if weight_valid else 'Validation Failed'}: {weight_message if not weight_valid else f'All weight sums within tolerance {weight_tolerance}.'}"
        rebalance_message = f"Rebalancing {'Validated' if rebalance_valid else 'Validation Failed'}: {'No infeasible rebalancing detected.' if rebalance_valid else f'Infeasible rebalancing on {len(invalid_rebalance_days)} days, e.g., days {invalid_rebalance_days[:5]}.'}"

        message = f"{wealth_message}\n{weight_message}\n{rebalance_message}"

        return (
            wealth_valid and weight_valid and rebalance_valid,
            computed_wealth,
            expected_wealth,
            weight_valid,
            rebalance_valid,
            message,
        )

    def total_wealth_on_day(self, day: Union[int, str]) -> float:
        """
        Compute the total wealth of the portfolio up to a specific day.

        :param day: Either an integer index (0 to len(self.r)-1) or a string matching the index of self.r (e.g., a date).
        :return: Total wealth up to the specified day.
        """
        if isinstance(day, str):
            if day not in self.r.index:
                raise ValueError(f"Day {day} not found in the index of returns.")
            day_index = self.r.index.get_loc(day)
        else:
            day_index = day

        if not (0 <= day_index < len(self.r)):
            raise ValueError(f"Day index {day_index} is out of bounds (0 to {len(self.r) - 1}).")

        wealth = self.initial_wealth
        for t in range(day_index + 1):
            wealth_update = self.r.iloc[t]
            if np.isfinite(wealth_update):
                wealth *= wealth_update
                wealth = min(wealth, self.MAX_WEALTH)
        return wealth

    def set_rf_rate(self, rf_rate):
        if isinstance(rf_rate, float):
            self.rf_rate = rf_rate
        else:
            self.rf_rate = rf_rate.reindex(self.X.index)
            assert self.rf_rate.isnull().sum() == 0, "Some missing risk-free rates"
        self._recalculate()
        return self

    @property
    def short_term_tax_rate(self) -> float:
        return self._short_term_tax_rate

    @short_term_tax_rate.setter
    def short_term_tax_rate(self, value: float):
        if not isinstance(value, (int, float)) or not (0 <= value <= 1):
            raise ValueError("Short-term tax rate must be a number between 0 and 1.")
        self._short_term_tax_rate = value
        self._recalculate()

    @property
    def long_term_tax_rate(self) -> float:
        return self._long_term_tax_rate

    @long_term_tax_rate.setter
    def long_term_tax_rate(self, value: float):
        if not isinstance(value, (int, float)) or not (0 <= value <= 1):
            raise ValueError("Long-term tax rate must be a number between 0 and 1.")
        self._long_term_tax_rate = value
        self._recalculate()

    @property
    def X(self):
        return self._X

    @X.setter
    def X(self, _X):
        self._X = _X
        self._recalculate()

    @property
    def B(self):
        return self._B

    @B.setter
    def B(self, _B):
        self._B = _B
        self._recalculate()

    @property
    def fee(self):
        return self._fee

    @fee.setter
    def fee(self, x):
        if isinstance(x, dict):
            x = pd.Series(x)

        if isinstance(x, pd.Series):
            missing = set(self.X.columns) - set(x.index)
            assert len(missing) == 0, f"Missing fees for {missing}"
        else:
            x = pd.Series(x, index=self.X.columns)

        self._fee = x
        self._recalculate()

    def _recalculate(self):
        """
        Recalculate daily returns and portfolio metrics.

        Convention A (2026-10-15, #102): B[t] holds the weights decided at
        close t. The position earns returns over (t, t+1], so daily returns
        use B.shift(1) -- exactly like the production runner and the algo.py
        base methods (compute_daily_returns / compute_equity). Previously
        this used contemporaneous B[t] with X[t], a 1-period lookahead:
        B[t] was not known during (t-1, t], so every r-derived property
        (equity, sharpe, total_wealth, max_drawdown, summary(), tax calcs)
        carried lookahead bias.

        Day 0 has no prior position, so its return is undefined; it is
        recorded flat (1.0) to preserve index alignment with B/X (the runner
        drops this row via dropna()). Warmup behavior is unchanged: a NaN
        B[0] leaves asset_r[0] NaN and r[0] at 1.0 via the skipna sum, exactly
        as before the fix.
        """
        B_held = self._B.shift(1)  # weights actually held during each period
        r = (self.X - 1) * B_held
        self.asset_r = r + 1
        self.r = r.sum(axis=1) + 1
        self.r[self.r < 0] = 0.0
        self.r -= (B_held.sum(axis=1).fillna(1.0) - 1) * self.rf_rate / self.freq()
        self.fees = self._to_rebalance().abs() * self.fee
        self.asset_r -= self.fees
        self.r -= self.fees.sum(axis=1)

        if len(self.r) > 0 and self._B.iloc[0].notna().all():
            # Mechanical NaN from the shift on valid day-0 weights: flat day.
            # Placed after fee/rf adjustments so NaN fee rows cannot
            # reintroduce it.
            self.r.iloc[0] = 1.0
            self.asset_r.iloc[0] = 1.0

        if "CASH" in self._B.columns and "CASH" in self.X.columns:
            self.r_ex_cash = self.r - (self.X.CASH - 1) * B_held["CASH"].fillna(0.0)
        else:
            self.r_ex_cash = self.r

        self.r = np.maximum(self.r, 1e-10)
        self.r_log = np.log(self.r)

    def _fees(self) -> pd.Series:
        if not isinstance(self._fee, float) or self._fee != 0:
            fees = (self.B.shift(-1).mul(self.r, axis=0) - self.B * self.X).abs()
            fees.iloc[0] = self.B.iloc[0]
            fees.iloc[-1] = 0.0
            fees *= self._fee
            return fees
        else:
            return self.B * 0

    @property
    def weights(self):
        return self.B

    @property
    def equity(self):
        return self.r.cumprod()

    @property
    def equity_decomposed(self):
        return self.asset_r.cumprod()

    @property
    def asset_equity(self):
        # asset_equity is X.cumprod(), representing the "absolute price" if starting at 1
        return self.X.cumprod()

    @property
    def total_wealth(self):
        wealth = self.initial_wealth
        for t in range(len(self.r)):
            wealth_update = self.r.iloc[t]
            if np.isfinite(wealth_update):
                wealth *= wealth_update
                wealth = min(wealth, self.MAX_WEALTH)
        return wealth

    def _calculate_realized_gains_losses(self) -> Tuple[float, float, float, float]:
        """
        Calculate total realized short-term and long-term gains and losses using LIFO.
        This method simulates tracking asset "lots" to determine holding periods and cost bases.
        It uses the `asset_equity` property as the absolute price series.
        It includes a final liquidation step for all remaining holdings.
        """
        total_short_term_gain = 0.0
        total_short_term_loss = 0.0
        total_long_term_gain = 0.0
        total_long_term_loss = 0.0

        n_days = len(self._X)

        # Determine if the index is datetime-based
        is_datetime_index = isinstance(self._X.index, pd.DatetimeIndex)

        # Define the short-term holding period threshold based on trading days
        TRADING_YEAR_DAYS = 252
        SHORT_TERM_THRESHOLD = TRADING_YEAR_DAYS  # Use 252 trading days for short-term

        # asset_lots: Dictionary where keys are asset names, values are lists of lots (for LIFO)
        # Each lot: {'quantity': float, 'cost_basis_per_share': float, 'acquisition_date': index_value}
        asset_lots = {asset: [] for asset in self._X.columns}
        # shares_held: Dictionary to keep track of total shares currently held for each asset
        shares_held = {asset: 0.0 for asset in self._X.columns}

        # Initial holdings (Day 0)
        initial_portfolio_value = self.initial_wealth
        # Use asset_equity.iloc[0] as the initial absolute prices (typically 1.0 for normalized data)
        initial_absolute_prices = self.asset_equity.iloc[0]

        for asset in self._X.columns:
            initial_weight = self._B.iloc[0][asset]
            initial_asset_value = initial_portfolio_value * initial_weight

            price_at_acquisition = initial_absolute_prices[asset]
            if price_at_acquisition < 1e-9:  # Handle very small or zero prices for initial quantity calculation
                initial_quantity = 0.0
            else:
                initial_quantity = initial_asset_value / price_at_acquisition

            if initial_quantity > 1e-9:  # Only add if quantity is significant
                asset_lots[asset].append(
                    {
                        'quantity': initial_quantity,
                        'cost_basis_per_share': price_at_acquisition,
                        'acquisition_date': self._X.index[0],
                    }
                )
                shares_held[asset] += initial_quantity

        # Loop from day 1 to the end of the data
        for t in range(1, n_days):
            current_day_index = self._X.index[t]

            # current_absolute_prices are derived from self.asset_equity (X.cumprod())
            current_absolute_prices = self.asset_equity.iloc[t]

            # Calculate the total portfolio value at the end of the previous day.
            # This is the value that the current day's weights will be applied to.
            # self.equity.iloc[t-1] is the cumulative return up to day t-1.
            # Multiply by initial_wealth to get the absolute portfolio value.
            portfolio_value_end_of_prev_day = self.equity.iloc[t - 1] * self.initial_wealth

            # If the portfolio value is zero (e.g., all assets went to zero), prevent division by zero
            if portfolio_value_end_of_prev_day < 1e-9:
                portfolio_value_end_of_prev_day = 1e-9

            # Target weights for the current day
            target_weights = self._B.iloc[t]

            for asset in self._X.columns:
                # Calculate target market value for the asset based on current portfolio value and new weights
                target_market_value_of_asset = target_weights[asset] * portfolio_value_end_of_prev_day

                # Calculate target quantity based on target market value and current price
                if current_absolute_prices[asset] < 1e-9:  # Handle very small or zero prices
                    target_shares = 0.0
                else:
                    target_shares = target_market_value_of_asset / current_absolute_prices[asset]

                shares_change = target_shares - shares_held[asset]

                # Process Sells (LIFO)
                if shares_change < -1e-9:  # Quantity decreased, implies a sell (using epsilon for floating point)
                    shares_to_sell = abs(shares_change)

                    # Iterate through lots in reverse order (LIFO)
                    while shares_to_sell > 1e-9 and asset_lots[asset]:
                        current_lot = asset_lots[asset][-1]  # Get the last (most recent) lot

                        sell_from_this_lot = min(shares_to_sell, current_lot['quantity'])

                        realized_gain_loss = sell_from_this_lot * (
                            current_absolute_prices[asset] - current_lot['cost_basis_per_share']
                        )

                        # Calculate holding period
                        if is_datetime_index:
                            # Ensure acquisition_date and current_day_index are Timestamp for subtraction
                            acquisition_date_ts = pd.to_datetime(current_lot['acquisition_date'])
                            current_day_index_ts = pd.to_datetime(current_day_index)
                            holding_period_days = (current_day_index_ts - acquisition_date_ts).days
                        else:
                            holding_period_days = current_day_index - current_lot['acquisition_date']

                        if realized_gain_loss > 0:
                            if holding_period_days <= SHORT_TERM_THRESHOLD:
                                total_short_term_gain += realized_gain_loss
                            else:
                                total_long_term_gain += realized_gain_loss
                        else:  # Loss
                            if holding_period_days <= SHORT_TERM_THRESHOLD:
                                total_short_term_loss += abs(realized_gain_loss)
                            else:
                                total_long_term_loss += abs(realized_gain_loss)

                        current_lot['quantity'] -= sell_from_this_lot
                        shares_to_sell -= sell_from_this_lot

                        if current_lot['quantity'] < 1e-9:  # If lot is depleted, remove it
                            asset_lots[asset].pop()

                    shares_held[asset] -= (
                        abs(shares_change) - shares_to_sell
                    )  # Update actual shares held after processing

                # Process Buys
                elif shares_change > 1e-9:  # Quantity increased, implies a buy
                    shares_to_buy = shares_change
                    cost_basis_per_share_new_lot = current_absolute_prices[asset]

                    # Add new lot to the end (LIFO)
                    asset_lots[asset].append(
                        {
                            'quantity': shares_to_buy,
                            'cost_basis_per_share': cost_basis_per_share_new_lot,
                            'acquisition_date': current_day_index,
                        }
                    )
                    shares_held[asset] += shares_to_buy

        # --- End-of-Period Liquidation ---
        # Assume all remaining assets are sold at the prices of the last day
        final_day_index = self._X.index[n_days - 1]
        final_absolute_prices = self.asset_equity.iloc[n_days - 1]

        for asset in self._X.columns:
            while asset_lots[asset]:  # Process all remaining lots for this asset
                current_lot = asset_lots[asset].pop()  # LIFO for remaining lots also

                realized_gain_loss = current_lot['quantity'] * (
                    final_absolute_prices[asset] - current_lot['cost_basis_per_share']
                )

                # Calculate holding period for final liquidation
                if is_datetime_index:
                    acquisition_date_ts = pd.to_datetime(current_lot['acquisition_date'])
                    final_day_index_ts = pd.to_datetime(final_day_index)
                    holding_period_days = (final_day_index_ts - acquisition_date_ts).days
                else:
                    holding_period_days = final_day_index - current_lot['acquisition_date']

                if realized_gain_loss > 0:
                    if holding_period_days <= SHORT_TERM_THRESHOLD:
                        total_short_term_gain += realized_gain_loss
                    else:
                        total_long_term_gain += realized_gain_loss
                else:  # Loss
                    if holding_period_days <= SHORT_TERM_THRESHOLD:
                        total_short_term_loss += abs(realized_gain_loss)
                    else:
                        total_long_term_loss += abs(realized_gain_loss)

        return total_short_term_gain, total_short_term_loss, total_long_term_gain, total_long_term_loss

    @property
    def total_short_term_tax(self) -> float:
        st_gain, st_loss, _, _ = self._calculate_realized_gains_losses()
        net_st_gain = max(0, st_gain - st_loss)
        return net_st_gain * self.short_term_tax_rate

    @property
    def total_long_term_tax(self) -> float:
        _, _, lt_gain, lt_loss = self._calculate_realized_gains_losses()
        net_lt_gain = max(0, lt_gain - lt_loss)
        return net_lt_gain * self.long_term_tax_rate

    @property
    def final_wealth_after_tax(self) -> float:
        return self.total_wealth - self.total_short_term_tax - self.total_long_term_tax

    @property
    def profit_factor(self):
        x = self.r_log
        up = x[x > 0].sum()
        down = -x[x < 0].sum()
        return up / down if down != 0 else np.inf

    @property
    def sharpe(self):
        return sharpe(self.r_ex_cash - 1, rf_rate=self.rf_rate, freq=self.freq())

    @property
    def sharpe_std(self):
        return sharpe_std(self.r - 1, rf_rate=self.rf_rate, freq=self.freq())

    @property
    def benchmark_sharpe_std(self):
        return self._benchmark_result().sharpe_std

    def _capm_benchmark(self):
        y = self.r_ex_cash.cumprod()
        y.name = "r"
        bases = (self.benchmark_r).cumprod().to_frame()
        bases.columns = ["benchmark"]
        return capm(y, bases, rf=self.rf_rate)

    @property
    def appraisal_benchmark(self):
        c = self._capm_benchmark()
        alpha = c["alpha"]
        sd = c["residual"].pct_change().std()
        return alpha / (sd + 1e-3)

    @property
    def appraisal_benchmark_std(self):
        c = self._capm_benchmark()
        sd = c["residual"].pct_change().std()
        if sd <= 1e-8 or not np.isfinite(sd):
            return 0.0
        alpha_std = np.sqrt(c["model"].cov_params().loc["Intercept", "Intercept"]) / sd * np.sqrt(self.freq())
        return alpha_std

    @property
    def appraisal_capm(self):
        y = (self.r_ex_cash).cumprod()
        y.name = "r"
        c = capm(y, self.X.cumprod(), rf=self.rf_rate)
        alpha = c["alpha"]
        sd = c["residual"].pct_change().std()
        return alpha / (sd + 1e-3)

    @property
    def appraisal_capm_std(self):
        y = (self.r_ex_cash).cumprod()
        y.name = "r"
        c = capm(y, self.X.cumprod(), rf=self.rf_rate)
        sd = c["residual"].pct_change().std()
        if sd <= 1e-8 or not np.isfinite(sd):
            return 0.0
        alpha_std = np.sqrt(c["model"].cov_params().loc["Intercept", "Intercept"]) / sd * np.sqrt(self.freq())
        return alpha_std

    @property
    def ulcer(self):
        return ulcer(self.r - 1, rf_rate=self.rf_rate, freq=self.freq())

    @property
    def information(self):
        x = self.r_ex_cash - self.benchmark_r
        mu, sd = x.mean(), x.std()
        freq = self.freq()
        if sd > 1e-8:
            return mu / sd * np.sqrt(freq)
        elif mu > 1e-8:
            return np.inf * np.sign(mu)
        else:
            return 0.0

    @property
    def benchmark_sharpe(self):
        return self._benchmark_result().sharpe

    @property
    def growth_rate(self):
        return self.r_log.mean() * self.freq()

    @property
    def volatility(self):
        return np.sqrt(self.freq()) * self.r_log.std()

    @property
    def annualized_return(self):
        return (self.r.mean() - 1) * self.freq()

    @property
    def initial_wealth(self):
        return self._initial_wealth

    @initial_wealth.setter
    def initial_wealth(self, value):
        if not isinstance(value, (int, float)) or value <= 0:
            raise ValueError("Initial wealth must be a positive number")
        self._initial_wealth = float(value)
        self._recalculate()

    @property
    def final_wealth(self):
        return self.total_wealth

    @property
    def annualized_volatility(self):
        return self.r.std() * np.sqrt(self.freq())

    @property
    def drawdown_period(self):
        x = self.equity
        period = [0.0] * len(x)
        peak = 0
        for i in range(len(x)):
            if x.iloc[i] > peak:
                peak = x.iloc[i]
                period[i] = 0
            else:
                period[i] = period[i - 1] + 1 if i > 0 else 0
        return max(period) * 252.0 / self.freq()

    @property
    def max_drawdown(self):
        x = self.equity
        return max(1.0 - x / x.cummax())

    @property
    def winning_pct(self):
        x = self.r_log
        win = (x > 0).sum()
        all_trades = (x != 0).sum()
        return float(win) / all_trades

    def _to_rebalance(self):
        D = to_rebalance(self.B, self.X)
        for col in D.columns:
            if isinstance(col, str) and (col.endswith("_CO") or col.endswith("_OC")):
                D[col] = 2 * self.B[col]
        return D

    @property
    def turnover(self):
        D = self._to_rebalance()
        return D.abs().sum().sum() / (len(D) / self.freq())

    def freq(self, x=None):
        x = x or self.r
        return toolsFreq(x.index)

    @property
    def benchmark_r(self):
        if hasattr(self, "_benchmark"):
            return self._benchmark
        else:
            return (self.X.drop(columns=["CASH"], errors="ignore") - 1).mean(1) + 1

    @benchmark_r.setter
    def benchmark_r(self, s):
        if (s > 1).any():
            raise ValueError("Benchmark returns should be around zero")
        self._benchmark = s + 1

    @property
    def residual_capm(self):
        y = (self.r).cumprod()
        y.name = "r"
        bases = (self.benchmark_r).cumprod().to_frame()
        bases.columns = ["benchmark"]
        c = capm(y, bases, rf=self.rf_rate)
        return c["residual"].pct_change() + 1

    def alpha_beta(self):
        y = (self.r_ex_cash).cumprod()
        y.name = "r"
        bases = (self.benchmark_r).cumprod().to_frame()
        bases.columns = ["benchmark"]
        c = capm(y, bases, rf=self.rf_rate)
        return c["alpha"], c["betas"]["benchmark"]

    def utility(self, q=1.0):
        r = self.r - 1
        return (np.mean(r) - 1 / q * np.mean(r**2)) * self.freq()

    def summary(self, name=None, capm=False):
        if capm:
            capm_metrics = f"Appraisal ratio (CAPM): {self.appraisal_capm:.2f} ± {self.appraisal_capm_std:.2f}\n    "
        else:
            capm_metrics = ""
        alpha, beta = self.alpha_beta()
        is_valid, computed_wealth, expected_wealth, weight_valid, rebalance_valid, validation_message = (
            self.validate_wealth()
        )

        st_tax = self.total_short_term_tax
        lt_tax = self.total_long_term_tax
        final_wealth_after_tax = self.final_wealth_after_tax

        return (
            f"""Summary{'' if name is None else ' for ' + name}:
    {validation_message}
    Profit factor: {self.profit_factor:.2f}
    Sharpe ratio: {self.sharpe:.2f} ± {self.sharpe_std:.2f}
    Ulcer index: {self.ulcer:.2f}
    Information ratio (wrt benchmark): {self.information:.2f}
    Benchmark sharpe: {self.benchmark_sharpe:.2f} ± {self.benchmark_sharpe_std:.2f}
    Appraisal ratio (wrt benchmark): {self.appraisal_benchmark:.2f} ± {self.appraisal_benchmark_std:.2f}
    """
            + capm_metrics
            + f"""Beta / Alpha: {beta:.2f} / {alpha:.3%}
    Annualized return: {self.annualized_return:.2f}%
    Total Wealth: {self.total_wealth:.2f}
    Short-term tax ({self.short_term_tax_rate:.0%}): {st_tax:.2f}
    Long-term tax ({self.long_term_tax_rate:.0%}): {lt_tax:.2f}
    Final Wealth (after tax): {final_wealth_after_tax:.2f}
    Annualized volatility: {self.annualized_volatility:.2f}%
    Longest drawdown: {self.drawdown_period:.0f} days
    Max drawdown: {self.max_drawdown:.2f}%
    Winning days: {self.winning_pct:.1f}%
    Annual turnover: {self.turnover:.1f}
    Utility (q=0.5): {self.utility(q=0.5):.2f}%
    Utility (q=0.7): {self.utility(q=0.7):.2f}%
    Utility (q=1.0): {self.utility(q=1.0):.2f}%
    Utility (q=2.0): {self.utility(q=2.0):.2f}%
        """
        )

    def plot(
        self,
        weights=True,
        assets=True,
        portfolio_label="PORTFOLIO",
        show_only_important=True,
        color=None,
        max_points=2000,
        **kwargs,
    ):
        res = ListResult([self], [portfolio_label])
        if not weights:
            ax1 = res.plot(assets=assets, color=color, max_points=max_points, **kwargs)
            return [ax1]
        else:
            if show_only_important:
                ix = self.B.abs().sum().nlargest(n=20).index
                B = self.B.loc[:, ix].copy()
                assets = B.columns
                if B.shape[1] > 20:
                    B["_others"] = self.B.drop(columns=ix).sum(1)
            else:
                B = self.B.copy()
            import matplotlib.pyplot as plt  # lazy: SKIP_PLOTS runs never load it (FX-LAZYIMPORT-01)

            figsize = plt.rcParams["figure.figsize"]
            plt.figure(1, figsize=(figsize[0] * 2, figsize[1] * 1.5))
            ax1 = plt.subplot2grid((3, 1), (0, 0), rowspan=2)
            res.plot(assets=assets, ax=ax1, color=color, max_points=max_points, **kwargs)
            ax2 = plt.subplot2grid((3, 1), (2, 0), sharex=ax1)
            if color is None:
                color = _colors_hash(B.columns)
            else:
                color = color[1:]
            B = _max_points(B, max_points)
            if np.nanmin(B.drop(columns=["CASH"], errors="ignore").values) < -0.01:
                B.plot(
                    ax=ax2,
                    ylim=(min(0.0, B.values.min()), max(1.0, B.values.max())),
                    legend=False,
                    color=_colors_hash(B.columns),
                )
            else:
                B = B.drop(columns=["CASH"], errors="ignore")
                if B.values.min() < 0:
                    pB = B - B.values.min()
                else:
                    pB = B
                pB.plot(
                    ax=ax2,
                    ylim=(0.0, max(1.0, pB.sum(1).max())),
                    legend=False,
                    color=color,
                    kind="area",
                    stacked=True,
                )
            plt.ylabel("weights")
            return [ax1, ax2]

    def _benchmark_result(self) -> "AlgoResult":
        from crp import CRP

        result = CRP().run(self.benchmark_r.cumprod().to_frame())
        result.set_rf_rate(self.rf_rate)
        return result

    def hedge(self, result=None):
        if result is None:
            result = self._benchmark_result()
        return AlgoResult(self.X, self.B - result.B, initial_wealth=self.initial_wealth)

    def plot_decomposition(self, **kwargs):
        ax = self.equity_decomposed.plot(**kwargs)
        return ax

    @property
    def importance(self):
        ws = self.weights.sum()
        return (ws / sum(ws)).sort_values(ascending=False)

    def plot_total_weights(self):
        import matplotlib.pyplot as plt  # lazy (FX-LAZYIMPORT-01)

        _, axes = plt.subplots(ncols=2)
        self.B.iloc[-1].sort_values(ascending=False).iloc[:15].plot(kind="bar", title="Latest Weights", ax=axes[1])
        self.B.sum().sort_values(ascending=False).iloc[:15].plot(kind="bar", title="Total Weights", ax=axes[0])

    def subset(self, subset: Union[NDArray, Tuple[str, str]]) -> "AlgoResult":
        if isinstance(subset, tuple):
            subset = (self.B.index >= subset[0]) & (self.B.index <= subset[1])
        sB = self.B[subset].copy()
        sX = self.X[subset].copy()
        if not _is_continuous(subset):
            sB.index = np.arange(len(sB))
            sX.index = np.arange(len(sX))
        result = AlgoResult(sX, sB, initial_wealth=self.initial_wealth)
        result.fee = self.fee
        return result


class ListResult(list, PickleMixin):
    def __init__(self, results=None, names=None):
        results = results if results is not None else []
        names = names if names is not None else []
        super().__init__(results)
        self.names = names

    def append(self, result, name):
        super().append(result)
        self.names.append(name)

    def to_dataframe(self):
        eq = {}
        for result, name in zip(self, self.names, strict=False):
            eq[name] = result.equity
        return pd.DataFrame(eq)

    def save(self, filename, **kwargs):
        with open(filename, "wb") as f:
            pickle.dump(self, f, -1)

    @classmethod
    def load(cls, filename):
        with open(filename, "rb") as f:
            return pickle.load(f)

    @property
    def fee(self):
        return {name: result.fee for result, name in zip(self, self.names, strict=False)}

    @fee.setter
    def fee(self, value):
        for result in self:
            result.fee = value

    def summary(self):
        return "\n".join([result.summary(name) for result, name in zip(self, self.names, strict=False)])

    def plot(
        self,
        ucrp=False,
        bah=False,
        residual=False,
        capm_residual=False,
        assets=False,
        color=None,
        max_points=50,
        **kwargs,
    ):
        d = self.to_dataframe()
        D = d.copy()
        if isinstance(assets, bool):
            if assets:
                assets = self[0].asset_equity.columns
            else:
                assets = []
        if list(assets):
            D = D.join(self[0].asset_equity)
        if color is None:
            color = _colors_hash(D.columns)
        ax = _max_points(D, max_points).plot(color=color, **kwargs)
        kwargs["ax"] = ax
        ax.set_ylabel("Total wealth")
        if residual:
            d["RESIDUAL"] = self[0].residual_r.cumprod()
            _max_points(d["RESIDUAL"], max_points).plot(**kwargs)
        if capm_residual:
            d["CAPM_RESIDUAL"] = self[0].residual_capm.cumprod()
            _max_points(d["CAPM_RESIDUAL"], max_points).plot(**kwargs)
        if ucrp:
            from portfolio_selection.crp import CRP

            crp_algo = CRP().run(self[0].X.cumprod().to_frame())
            crp_algo.fee = self[0].fee
            d["UCRP"] = crp_algo.equity
            d["UCRP"].plot(max_points=max_points, **kwargs)
        if bah:
            from portfolio_selection.bah import BAH

            bah_algo = BAH().run(self[0].X.cumprod().to_frame())
            bah_algo.fee = self[0].fee
            d["BAH"] = bah_algo.equity
            d["BAH"].plot(max_points=max_points, **kwargs)
        return ax


def _colors(n):
    import seaborn as sns  # lazy (FX-LAZYIMPORT-01)

    return sns.color_palette(n_colors=n)


def _hash(s):
    return int(hashlib.sha1(s.encode()).hexdigest(), 16)


def _colors_hash(columns, n=19):
    import seaborn as sns  # lazy (FX-LAZYIMPORT-01)

    palette = sns.color_palette(n_colors=n)
    return ["blue" if c == "PORTFOLIO" else palette[_hash(c) % n] for c in columns]


def _is_continuous(x) -> bool:
    x = np.diff(x.astype(int))
    return tuple(x[x != 0]) in [(1,), (1, -1)]


def _max_points(X: pd.DataFrame, limit: int) -> pd.DataFrame:
    ix = np.linspace(0, len(X) - 1, min(limit, len(X)), dtype=int)
    return X.iloc[ix]
