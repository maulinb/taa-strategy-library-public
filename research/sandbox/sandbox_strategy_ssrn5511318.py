#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Sharpe Ratio Timing with Stop Loss and Reentry.

SOURCE
------
Han, Liu, Xu & Zhou (2026), "Sharpe Ratio Timing with Stop Loss and Reentry",
SSRN 5511318, November 2026 version.
PDF: docs/literature/ssrn-5511318.pdf
Full extracted text: research/paper_text/ssrn-5511318.txt
Replication status: RULE RECONSTRUCTION of the empirical S&P 500 timing
strategy in Sections 4.1-4.2. The full paper was extracted and read. The
exact S&P 500 daily index and Fama-French daily RF panel used by the paper
is not bundled in this repository. Until that panel is supplied and the
published table is matched, this implementation is not labeled a numerical
replication. The paper's equations attribute returns using the same-day
close-of-day stop/reentry state; main() reports that paper-exact convention
separately from the repository's causal next-session implementation. The
paper-exact series is a replication convention, not a live-executable fill.

ALGORITHM INTUITION
-------------------
At each month-end, estimate the Sharpe ratio from the previous 12 complete
monthly excess returns. If it exceeds a training-selected threshold, hold
the S&P 500. During the month, compare the cumulative daily excess return
with the previous month's daily volatility. If the ratio falls below a
second threshold, move to cash. After a stop, re-enter when the cumulative
recovery since the stop exceeds a third threshold. Stops and re-entries can
repeat within the month.

WHEN IT WORKS
-------------
It can keep the portfolio out of prolonged weak stretches and re-enter after
a rebound, instead of remaining in cash for the rest of a month. The paper's
S&P 500 results report a 0.57 annualized Sharpe and -15% maximum drawdown for
stop-and-reentry, versus 0.20 and -66% for buy-and-hold over 1971-2023.

WHEN IT DOESN'T
---------------
The three thresholds are selected from a 7,220-point grid, so the strategy
is exposed to training-window selection noise. Daily stop/re-entry can churn,
and the paper reports high stop frequency. A proxy price series, an
unmatched risk-free series, or a different execution convention can move
results materially.

PAPER-UNIQUE ITEMS
------------------
- Monthly gate: trailing 12 monthly log excess returns; invest if the
  estimated Sharpe ratio exceeds a.
- Stop: while invested, compare month-to-date cumulative daily log excess
  return divided by the previous month's daily excess-return standard
  deviation with b. Exit when the ratio is below b.
- Re-entry: after a stop, compare cumulative daily log excess return since
  the stop with the same volatility scale; re-enter when the ratio is at
  least c. Repeated stop/re-entry is allowed within the month.
- Grid: a=0.03..0.57 step 0.03 (19 values); b=0..0.95 step 0.05 (20);
  c=0.02..0.38 step 0.02 (19), total 7,220 combinations.
- Every five years, estimate the thresholds on the preceding five-year
  training window using monthly aggregated strategy log-excess returns under
  the paper's same-day return convention; select the three highest-Sharpe
  parameter sets and average their strategy returns over the following
  five-year test window.
- Stop and re-entry decisions remain daily. For Table 2 validation, daily
  strategy log-excess returns are aggregated to monthly totals before
  annualizing mean, volatility, Sharpe, and maximum drawdown.
- The source uses S&P 500 daily returns from 1966-01 through 2023-12 and
  Fama-French daily RF. Thresholds are re-estimated recursively.

DRAWDOWN ANATOMY
----------------
The paper reports maximum drawdown -66% for the S&P 500 market, -38% for
monthly Sharpe timing, -9% for Sharpe timing with stop, and -15% for
stop-and-reentry over the January 1971-December 2023 OOS period. These
published figures are reference targets, not results from the local proxy.

WHERE TO FIND RESULTS
---------------------
- Sandbox module: research/sandbox/sandbox_strategy_ssrn5511318.py
- Tests: tests/test_ssrn5511318_sandbox.py
- Default cache: research/sandbox/data/ssrn_5511318_daily.csv. If absent,
  main() downloads Yahoo Finance ^GSPC daily closes and the Kenneth French
  daily RF series, aligns them, and caches the panel locally (git-ignored).
  The panel includes the December 31, 1964 anchor close and full January-
  December 1965 lookback history for the first January 1966 training signal. An existing data/ssrn_5511318_daily.csv takes
  precedence as a supplied snapshot and must include that January 1965
  warmup. Columns are Date, SP500, RF; RF is a decimal simple return.
- Yahoo ^GSPC is a price-index source proxy, not the paper's original index
  vendor snapshot. Compare the paper's tables before calling this a
  numerical replication. main() is hard-coded and has no CLI prompts.
- No production registry, shared framework, or cache is changed.

MAINTENANCE NOTE
----------------
All B rows are close-of-day decision weights. The base runner applies the
single next-session lag; do not shift returned weights inside the Algo class.
main() also computes a separate paper-exact diagnostic by multiplying the
same-day B weight by the same-day log excess return, as implied by equations
(37)-(40). Keep that diagnostic clearly labeled: it is not a causal execution
series. Keep the source status as a reconstruction until Table 2 is matched
on the original data.
"""

from __future__ import annotations

import os
import sys
from itertools import product

import numpy as np
import pandas as pd

try:
    from numba import njit
except Exception:  # Numba is optional for local environments.

    def njit(*args, **kwargs):
        def decorate(function):
            return function

        return decorate


ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from algo import Algo  # noqa: E402
from result import AlgoResult  # noqa: E402

MODE_REGISTRY = {
    "monthly": {"kind": "monthly", "stop": False, "reentry": False},
    "stop": {"kind": "stop", "stop": True, "reentry": False},
    "stop_reentry": {"kind": "stop_reentry", "stop": True, "reentry": True},
}

A_GRID = np.round(np.arange(0.03, 0.57 + 1e-9, 0.03), 2)
B_GRID = np.round(np.arange(0.00, 0.95 + 1e-9, 0.05), 2)
C_GRID = np.round(np.arange(0.02, 0.38 + 1e-9, 0.02), 2)


def _validate_daily_panel(panel: pd.DataFrame) -> pd.DataFrame:
    required = {"SP500", "RF"}
    missing = required.difference(panel.columns)
    if missing:
        raise ValueError(f"Daily panel missing required columns: {sorted(missing)}")
    out = panel.loc[:, ["SP500", "RF"]].copy().sort_index()
    out.index = pd.to_datetime(out.index).tz_localize(None)
    out["SP500"] = pd.to_numeric(out["SP500"], errors="coerce")
    out["RF"] = pd.to_numeric(out["RF"], errors="coerce")
    out = out.dropna()
    if (out["SP500"] <= 0).any() or (out["RF"] <= -1).any():
        raise ValueError("SP500 levels must be positive and RF simple returns must exceed -100%.")
    return out


def daily_excess_log_returns(panel: pd.DataFrame) -> pd.Series:
    """Daily log excess return from index-level SP500 and aligned daily RF."""
    data = _validate_daily_panel(panel)
    market_log = np.log(data["SP500"] / data["SP500"].shift(1))
    rf_log = np.log1p(data["RF"])
    return (market_log - rf_log).rename("excess_log")


def daily_total_log_returns(panel: pd.DataFrame) -> pd.Series:
    """Daily log total return on the S&P 500 price index."""
    data = _validate_daily_panel(panel)
    return np.log(data["SP500"] / data["SP500"].shift(1)).rename("market_log")


def daily_log_risk_free_returns(panel: pd.DataFrame) -> pd.Series:
    """Daily log return on the risk-free sleeve."""
    data = _validate_daily_panel(panel)
    return np.log1p(data["RF"]).rename("rf_log")


def _monthly_inputs(
    excess_log: pd.Series,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, pd.PeriodIndex]:
    periods = excess_log.index.to_period("M")
    monthly_excess = excess_log.groupby(periods).sum()
    lagged_monthly = monthly_excess.shift(1)
    monthly_sr = lagged_monthly.rolling(12, min_periods=12).mean() / lagged_monthly.rolling(12, min_periods=12).std(
        ddof=1
    )
    daily_sigma = excess_log.groupby(periods).std(ddof=1)
    prior_sigma = daily_sigma.shift(1)
    codes, unique_periods = pd.factorize(periods, sort=True)
    sr_by_code = monthly_sr.reindex(unique_periods).to_numpy(dtype=np.float64)
    sigma_by_code = prior_sigma.reindex(unique_periods).to_numpy(dtype=np.float64)
    return codes.astype(np.int64), sr_by_code, sigma_by_code, unique_periods


@njit(cache=True)
def _state_machine_arrays(
    excess_values: np.ndarray,
    period_codes: np.ndarray,
    sr_by_code: np.ndarray,
    sigma_by_code: np.ndarray,
    a: float,
    b: float,
    c: float,
    stop: bool,
    reentry: bool,
    paper_exact_month_gate: bool = False,
) -> tuple[np.ndarray, np.ndarray]:
    """Run daily stop/re-entry states with an explicit monthly-gate convention.

    In causal mode, the next month's gate is set at the prior month's close so
    the base runner can apply it on the first session of the new month.
    In paper-exact mode, the new gate is activated at the first session of the
    new month, so same-day scoring never applies it to the prior month's last
    return.
    """
    n = len(excess_values)
    w_market = np.full(n, np.nan)
    w_cash = np.full(n, np.nan)
    active = False
    has_month_signal = False
    entered_this_month = False
    stopped = False
    month_cumulative = 0.0
    recovery_cumulative = 0.0
    sigma = np.nan

    for i in range(n):
        code = period_codes[i]
        if i == 0 or (
            paper_exact_month_gate and i > 0 and period_codes[i - 1] != code
        ):
            sr = sr_by_code[code]
            sigma = sigma_by_code[code]
            has_month_signal = np.isfinite(sr)
            entered_this_month = has_month_signal and sr > a
            active = entered_this_month
            stopped = False
            month_cumulative = 0.0
            recovery_cumulative = 0.0

        day_excess = excess_values[i]
        if not np.isfinite(day_excess):
            day_excess = 0.0

        # Month-to-date stop statistic includes market days spent in cash.
        # Recovery is tracked separately from the stop day (inclusive).
        if entered_this_month:
            month_cumulative += day_excess
            if active:
                if stop and np.isfinite(sigma) and sigma > 0.0 and month_cumulative / sigma < b:
                    active = False
                    stopped = True
                    recovery_cumulative = day_excess
            elif stopped and reentry:
                recovery_cumulative += day_excess
                if np.isfinite(sigma) and sigma > 0.0 and recovery_cumulative / sigma >= c:
                    active = True
                    stopped = False

        if (
            not paper_exact_month_gate
            and i + 1 < n
            and period_codes[i + 1] != code
        ):
            next_code = period_codes[i + 1]
            sr = sr_by_code[next_code]
            sigma = sigma_by_code[next_code]
            has_month_signal = np.isfinite(sr)
            entered_this_month = has_month_signal and sr > a
            active = entered_this_month
            stopped = False
            month_cumulative = 0.0
            recovery_cumulative = 0.0

        if has_month_signal:
            w_market[i] = 1.0 if active else 0.0
            w_cash[i] = 0.0 if active else 1.0

    return w_market, w_cash


def _weights_from_inputs(
    excess: pd.Series,
    period_codes: np.ndarray,
    sr_by_code: np.ndarray,
    sigma_by_code: np.ndarray,
    a: float,
    b: float,
    c: float,
    stop: bool,
    reentry: bool,
) -> pd.DataFrame:
    w_market, w_cash = _state_machine_arrays(
        excess.to_numpy(dtype=np.float64),
        period_codes,
        sr_by_code,
        sigma_by_code,
        a,
        b,
        c,
        stop,
        reentry,
    )
    return pd.DataFrame({"SP500": w_market, "CASH": w_cash}, index=excess.index)


def weights_for_thresholds(
    panel: pd.DataFrame,
    a: float,
    b: float = 0.0,
    c: float = 0.0,
    stop: bool = True,
    reentry: bool = True,
) -> pd.DataFrame:
    """Daily close-of-day decision weights for one fixed threshold set."""
    data = _validate_daily_panel(panel)
    excess = daily_excess_log_returns(data)
    period_codes, sr_by_code, sigma_by_code, _unique_periods = _monthly_inputs(excess)
    return _weights_from_inputs(
        excess,
        period_codes,
        sr_by_code,
        sigma_by_code,
        a,
        b,
        c,
        stop,
        reentry,
    )


def _parameter_grid(kind: str):
    if kind == "monthly":
        return [(float(a), 0.0, 0.0) for a in A_GRID]
    if kind == "stop":
        return [(float(a), float(b), 0.0) for a, b in product(A_GRID, B_GRID)]
    if kind == "stop_reentry":
        return [(float(a), float(b), float(c)) for a, b, c in product(A_GRID, B_GRID, C_GRID)]
    raise ValueError(f"Unknown strategy kind: {kind}")


def select_top_parameters(
    panel: pd.DataFrame,
    train_start: pd.Timestamp,
    train_end: pd.Timestamp,
    kind: str = "stop_reentry",
    grid: list[tuple[float, float, float]] | None = None,
    top_n: int = 3,
) -> list[tuple[float, float, float, float]]:
    """Select the top parameter sets by training Sharpe, deterministic on ties."""
    data = _validate_daily_panel(panel)
    search_grid = grid if grid is not None else _parameter_grid(kind)
    excess = daily_excess_log_returns(data)
    period_codes, sr_by_code, sigma_by_code, unique_periods = _monthly_inputs(excess)
    excess_values = excess.to_numpy(dtype=np.float64)
    train_month_mask = (unique_periods >= train_start.to_period("M")) & (unique_periods <= train_end.to_period("M"))
    scored = []
    for a, b, c in search_grid:
        w_market, _ = _state_machine_arrays(
            excess_values,
            period_codes,
            sr_by_code,
            sigma_by_code,
            float(a),
            float(b),
            float(c),
            kind != "monthly",
            kind == "stop_reentry",
            True,
        )
        # The paper's equations (37)-(40) score the same day's return
        # after applying the close-of-day stop/reentry condition.
        earned = w_market * excess_values
        monthly_earned = np.bincount(
            period_codes,
            weights=np.nan_to_num(earned, nan=0.0),
            minlength=len(unique_periods),
        )
        valid_days = np.bincount(
            period_codes,
            weights=np.isfinite(earned).astype(np.float64),
            minlength=len(unique_periods),
        )
        total_days = np.bincount(period_codes, minlength=len(unique_periods))
        complete_months = valid_days == total_days
        selected_months = train_month_mask & complete_months
        if not selected_months[train_month_mask].all():
            missing = unique_periods[train_month_mask & ~complete_months]
            raise ValueError(
                "Training window contains months without a complete signal history: "
                + ", ".join(str(period) for period in missing)
            )
        r = monthly_earned[selected_months]
        score = (
            float(r.mean() / r.std(ddof=1) * np.sqrt(12.0))
            if len(r) >= 12 and r.std(ddof=1) > 0.0
            else float("-inf")
        )
        scored.append((score, float(a), float(b), float(c)))
    scored.sort(key=lambda row: (-row[0], row[1], row[2], row[3]))
    return [(a, b, c, score) for score, a, b, c in scored[:top_n]]


def walk_forward_weights(
    panel: pd.DataFrame,
    kind: str = "stop_reentry",
    train_years: int = 5,
    test_years: int = 5,
    grid: list[tuple[float, float, float]] | None = None,
    first_test_year: int | None = None,
) -> tuple[pd.DataFrame, list[dict]]:
    """Five-year rolling training / five-year test, averaging the top three sets."""
    data = _validate_daily_panel(panel)
    idx = data.index
    output = pd.DataFrame(np.nan, index=idx, columns=["SP500", "CASH"])
    audit = []
    first_oos_year = (
        int(first_test_year) if first_test_year is not None
        else int(idx[0].year) + train_years
    )
    last_year = int(idx[-1].year)

    for test_year in range(first_oos_year, last_year + 1, test_years):
        test_start_calendar = pd.Timestamp(test_year, 1, 1)
        test_start_pos = int(idx.searchsorted(test_start_calendar))
        if test_start_pos >= len(idx):
            break
        test_start = idx[test_start_pos]
        prev_date = idx[test_start_pos - 1] if test_start_pos > 0 else None
        test_end_calendar = pd.Timestamp(test_year + test_years, 1, 1) - pd.Timedelta(days=1)
        test_end_pos = int(idx.searchsorted(test_end_calendar, side="right")) - 1
        if test_end_pos < test_start_pos:
            continue
        test_end = idx[test_end_pos]
        train_start_calendar = test_start_calendar - pd.DateOffset(years=train_years)
        if test_year == first_oos_year:
            required_history_month = train_start_calendar.to_period("M") - 12
            required_history_close = (
                required_history_month.start_time - pd.offsets.BDay(1)
            )
            if idx[0] > required_history_close:
                raise ValueError(
                    f"Need the prior-month close {required_history_close.date()} "
                    f"plus 12 full pre-training return months; panel begins "
                    f"{idx[0].date()}."
                )
        train_start_pos = int(idx.searchsorted(train_start_calendar))
        train_start = idx[train_start_pos]
        train_end = prev_date
        if train_end is None or train_start > train_end:
            continue

        # Retain the 13 months before training so the first training signal
        # has the complete 12-month SR and prior-month daily volatility.
        warm_start_calendar = train_start_calendar - pd.DateOffset(months=13)
        warm_start_pos = int(idx.searchsorted(warm_start_calendar))
        sim_start = idx[warm_start_pos]
        training_panel = data.loc[sim_start:train_end]
        top = select_top_parameters(
            training_panel,
            train_start=train_start,
            train_end=train_end,
            kind=kind,
            grid=grid,
            top_n=3,
        )
        if not top:
            continue

        sim_panel = data.loc[sim_start:test_end]
        candidate_weights = []
        for a, b, c, _score in top:
            candidate_weights.append(
                weights_for_thresholds(
                    sim_panel,
                    a=a,
                    b=b,
                    c=c,
                    stop=kind != "monthly",
                    reentry=kind == "stop_reentry",
                )
            )
        averaged = sum(candidate_weights) / float(len(candidate_weights))
        assign_start = prev_date if prev_date is not None else test_start
        output.loc[assign_start:test_end] = averaged.loc[assign_start:test_end]
        audit.append(
            {
                "train_start": str(train_start.date()),
                "train_end": str(train_end.date()),
                "test_start": str(test_start.date()),
                "test_end": str(test_end.date()),
                "top_parameters": top,
            }
        )
    return output, audit


def performance(
    monthly_excess_log_returns: pd.Series,
    daily_total_log_returns: pd.Series | None = None,
) -> dict[str, float]:
    """Annualized excess moments; maximum drawdown from daily total-return wealth."""
    r = pd.Series(monthly_excess_log_returns).dropna().astype(float)
    if len(r) < 2 or r.std(ddof=1) <= 0:
        return {"mean_ann": np.nan, "vol_ann": np.nan, "sharpe": np.nan, "maxdd": np.nan}
    daily = (
        r
        if daily_total_log_returns is None
        else pd.Series(daily_total_log_returns).dropna().astype(float)
    )
    wealth = np.exp(daily.cumsum())
    peak = wealth.cummax().clip(lower=1.0)
    return {
        "mean_ann": float(r.mean() * 12.0),
        "vol_ann": float(r.std(ddof=1) * np.sqrt(12.0)),
        "sharpe": float(r.mean() / r.std(ddof=1) * np.sqrt(12.0)),
        "maxdd": float((wealth / peak - 1.0).min()),
    }


class SharpeRatioStopReentry(Algo):
    """S&P 500 / cash Sharpe-ratio timing with monthly stop and re-entry."""

    PRICE_TYPE = "absolute"
    SELF_LOADING = False

    def __init__(self, mode: str = "stop_reentry", **kwargs):
        super().__init__()
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown SSRN 5511318 mode: {mode}")
        self.mode = mode
        self.params = dict(MODE_REGISTRY[mode])
        self.params.update(kwargs)

    @classmethod
    def from_registry(cls, mode: str, **kwargs):
        params = dict(MODE_REGISTRY[mode])
        params.update(kwargs)
        return cls(mode=mode, **{k: v for k, v in params.items() if k not in MODE_REGISTRY[mode]})

    def run_daily_direct(self, daily_panel: pd.DataFrame):
        data = _validate_daily_panel(daily_panel)
        weights, self.walk_forward_audit = walk_forward_weights(
            data,
            kind=self.params["kind"],
            first_test_year=self.params.get("first_test_year"),
        )
        cash_index = (1.0 + data["RF"]).cumprod()
        prices = pd.DataFrame({"SP500": data["SP500"], "CASH": cash_index}, index=data.index)
        relatives = prices / prices.shift(1)
        if len(relatives):
            relatives.iloc[0] = 1.0
        return AlgoResult(relatives, weights, initial_wealth=1.0)


def download_daily_panel(path: str) -> pd.DataFrame:
    """Download S&P 500 closes and French RF, including 1965 signal warmup."""
    import yfinance as yf
    from pandas_datareader import data as web

    # 1965 is lookback-only warmup; the paper's return sample starts in 1966.
    start, end = "1964-12-30", "2024-01-01"
    ff_daily = web.DataReader(
        "F-F_Research_Data_Factors_daily",
        "famafrench",
        start=start,
        end=end,
    )[0]
    rf_index = (
        ff_daily.index.to_timestamp().tz_localize(None)
        if isinstance(ff_daily.index, pd.PeriodIndex)
        else pd.to_datetime(ff_daily.index).tz_localize(None)
    )
    rf = pd.Series(
        pd.to_numeric(ff_daily["RF"], errors="coerce").to_numpy(dtype=float) / 100.0,
        index=rf_index,
        name="RF",
    )

    raw = yf.download(
        "^GSPC",
        start=start,
        end=end,
        auto_adjust=False,
        progress=False,
    )
    if raw.empty or "Close" not in raw:
        raise RuntimeError("Yahoo Finance did not return daily ^GSPC Close data.")
    close = raw["Close"]
    if isinstance(close, pd.DataFrame):
        close = close["^GSPC"] if "^GSPC" in close.columns else close.iloc[:, 0]
    close.index = pd.to_datetime(close.index).tz_localize(None)
    close = pd.to_numeric(close, errors="coerce").rename("SP500")

    panel = pd.concat([close, rf], axis=1, join="inner").dropna()
    panel = panel.loc["1964-12-30":"2023-12-31"]
    if panel.empty or panel.index[0] > pd.Timestamp("1964-12-31"):
        raise RuntimeError(
            "Downloaded ^GSPC/French RF panel lacks the 1964-12-31 anchor "
            "close required to form the full January 1965 warmup return."
        )
    os.makedirs(os.path.dirname(path), exist_ok=True)
    panel.to_csv(path, index_label="Date")
    return panel


def load_daily_panel(path: str) -> pd.DataFrame:
    if not os.path.exists(path):
        raise FileNotFoundError(
            f"Missing {path}. Expected Date,SP500,RF columns using S&P 500 levels "
            "and Fama-French daily RF simple returns."
        )
    return pd.read_csv(path, parse_dates=["Date"]).set_index("Date").sort_index()


def main():
    supplied = os.path.join(ROOT, "data", "ssrn_5511318_daily.csv")
    cache = os.path.join(os.path.dirname(__file__), "data", "ssrn_5511318_daily.csv")
    if os.path.exists(supplied):
        panel = load_daily_panel(supplied)
    elif os.path.exists(cache):
        panel = load_daily_panel(cache)
        if panel.empty or panel.index[0] > pd.Timestamp("1964-12-31"):
            panel = download_daily_panel(cache)
    else:
        panel = download_daily_panel(cache)
    if panel.empty or panel.index[0] > pd.Timestamp("1964-12-31"):
        raise RuntimeError(
            "The 1966 training window needs the 1964-12-31 anchor close and "
            "complete January-December 1965 lookback returns."
        )
    oos_start, oos_end = "1971-01-01", "2023-12-31"
    market_daily = daily_excess_log_returns(panel)
    market_total_daily = daily_total_log_returns(panel)
    risk_free_daily = daily_log_risk_free_returns(panel).reindex(market_daily.index)
    market_monthly = market_daily.groupby(market_daily.index.to_period("M")).sum()
    market = market_monthly.loc[oos_start:oos_end]
    market_stats = performance(
        market, market_total_daily.loc[oos_start:oos_end]
    )
    print(
        f"market         mean={market_stats['mean_ann']:.2%} vol={market_stats['vol_ann']:.2%} "
        f"Sharpe={market_stats['sharpe']:.3f} MaxDD={market_stats['maxdd']:.2%}"
    )
    for mode in ("monthly", "stop", "stop_reentry"):
        algo = SharpeRatioStopReentry(mode=mode, first_test_year=1971)
        result = algo.run(panel, log_progress=False)
        weights = result.B
        audit = algo.walk_forward_audit
        # Paper equations score the same day's return after the close-of-day
        # stop/reentry test. This is a replication convention, not executable
        # at that same close; the base Algo runner supplies the causal version.
        paper_exact_daily = weights["SP500"] * market_daily
        causal_daily = weights["SP500"].shift(1) * market_daily
        paper_total_daily = risk_free_daily + paper_exact_daily
        causal_total_daily = risk_free_daily + causal_daily
        paper_monthly = paper_exact_daily.groupby(
            paper_exact_daily.index.to_period("M")
        ).sum()
        causal_monthly = causal_daily.groupby(
            causal_daily.index.to_period("M")
        ).sum()
        paper_window = paper_monthly.loc[oos_start:oos_end]
        causal_window = causal_monthly.loc[oos_start:oos_end]
        paper_stats = performance(
            paper_window, paper_total_daily.loc[oos_start:oos_end]
        )
        causal_stats = performance(
            causal_window, causal_total_daily.loc[oos_start:oos_end]
        )
        print(
            f"{mode:14s} PAPER_EXACT mean={paper_stats['mean_ann']:.2%} "
            f"vol={paper_stats['vol_ann']:.2%} Sharpe={paper_stats['sharpe']:.3f} "
            f"MaxDD={paper_stats['maxdd']:.2%}"
        )
        print(
            f"{'':14s} CAUSAL_NEXT mean={causal_stats['mean_ann']:.2%} "
            f"vol={causal_stats['vol_ann']:.2%} Sharpe={causal_stats['sharpe']:.3f} "
            f"MaxDD={causal_stats['maxdd']:.2%} walk_forward_folds={len(audit)}"
        )
        for fold in audit:
            print(f"  {fold['test_start']}..{fold['test_end']} top={fold['top_parameters']}")
        selected = [params for fold in audit for params in fold["top_parameters"]]
        if selected:
            medians = np.median(np.asarray(selected, dtype=float)[:, 0:3], axis=0)
            print(f"  threshold medians: a={medians[0]:.3f}, b={medians[1]:.3f}, c={medians[2]:.3f}")
        held = weights["SP500"].shift(1).loc[oos_start:oos_end]
        active_months = held.groupby(held.index.to_period("M")).max()
        print(f"  months with any market exposure (causal): {(active_months > 0).sum()}/{len(active_months)}")


if __name__ == "__main__":
    main()
