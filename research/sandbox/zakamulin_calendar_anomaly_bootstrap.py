"""Zakamulin (2026), SSRN 6125726 / DOI 10.1016/j.najef.2026.102653.

LABELED RECONSTRUCTION of the paper's within-family data-mining-adjusted
calendar-anomaly tests. The publisher abstract confirms four families:
day-of-week, week-of-month, month-of-year (January), and Sell-in-May.
The paper's exact alternative-rule universe, bootstrap block scheme, and
author data are not public in the article's data statement (available on
request), so this module makes those choices explicit rather than claiming
exact numerical replication.

Reconstruction choices:
- candidate families: 5 weekdays, 5 sequential trading-week-of-month bins,
  12 calendar months, and 12 rolling six-month seasons;
- statistic: studentized difference in mean return between a candidate
  calendar bucket and its complement;
- null: demeaned daily returns resampled with the stationary bootstrap;
- family adjustment: bootstrap distribution of the maximum absolute t
  statistic across all candidate definitions in that family;
- sample splits: full history, pre-1990, and 1990 onward.

The engine is useful for checking calendar-rule discoveries without treating
the best rule in a family as if it had been pre-specified.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import t as student_t


FAMILIES = ("day_of_week", "week_of_month", "month_of_year", "sell_in_may")


def stationary_bootstrap_indices(
    n: int,
    mean_block_length: float,
    rng: np.random.Generator,
) -> np.ndarray:
    """Politis-Romano stationary-bootstrap indices with circular wrapping."""
    if n < 1:
        raise ValueError("n must be positive.")
    if mean_block_length < 1.0:
        raise ValueError("mean_block_length must be at least one.")
    restart_probability = 1.0 / float(mean_block_length)
    indices = np.empty(n, dtype=np.int64)
    current = int(rng.integers(0, n))
    for i in range(n):
        indices[i] = current
        if rng.random() < restart_probability:
            current = int(rng.integers(0, n))
        else:
            current = (current + 1) % n
    return indices


def calendar_rule_masks(index: pd.DatetimeIndex, family: str) -> pd.DataFrame:
    """Build explicit within-family candidate masks on a trading-date index."""
    dates = pd.DatetimeIndex(index)
    if dates.has_duplicates or not dates.is_monotonic_increasing:
        raise ValueError("index must be unique and sorted.")
    if family == "day_of_week":
        names = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]
        values = dates.weekday
        return pd.DataFrame(
            {name: values == day for day, name in enumerate(names)}, index=dates
        )
    if family == "week_of_month":
        ordinal = (
            pd.Series(np.arange(len(dates)), index=dates)
            .groupby(dates.to_period("M"))
            .cumcount()
        )
        week = (ordinal // 5 + 1).to_numpy()
        return pd.DataFrame(
            {f"trading_week_{k}": week == k for k in range(1, 6)}, index=dates
        )
    if family == "month_of_year":
        return pd.DataFrame(
            {pd.Timestamp(2000, month, 1).strftime("%B"): dates.month == month
             for month in range(1, 13)},
            index=dates,
        )
    if family == "sell_in_may":
        months = dates.month
        masks = {}
        for start in range(1, 13):
            season = [((start - 1 + offset) % 12) + 1 for offset in range(6)]
            label = pd.Timestamp(2000, start, 1).strftime("%b")
            masks[f"six_month_window_start_{label}"] = np.isin(months, season)
        return pd.DataFrame(masks, index=dates)
    raise ValueError(f"Unknown calendar family: {family!r}")


def _studentized_bucket_stats(
    values: np.ndarray,
    masks: np.ndarray,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Vectorized Welch t-statistics for each mask against its complement."""
    x = np.asarray(values, dtype=float)
    m = np.asarray(masks, dtype=bool)
    if m.ndim != 2 or m.shape[0] != len(x):
        raise ValueError("masks must be a 2-D array with one row per return.")
    n = len(x)
    n1 = m.sum(axis=0).astype(float)
    n0 = n - n1
    sum1 = m.T @ x
    sumsq1 = m.T @ (x * x)
    total_sum = float(x.sum())
    total_sumsq = float(np.dot(x, x))
    sum0 = total_sum - sum1
    sumsq0 = total_sumsq - sumsq1
    mean1 = sum1 / n1
    mean0 = sum0 / n0
    var1 = np.maximum((sumsq1 - sum1 * sum1 / n1) / np.maximum(n1 - 1.0, 1.0), 0.0)
    var0 = np.maximum((sumsq0 - sum0 * sum0 / n0) / np.maximum(n0 - 1.0, 1.0), 0.0)
    difference = mean1 - mean0
    standard_error = np.sqrt(var1 / n1 + var0 / n0)
    t_stat = np.divide(
        difference,
        standard_error,
        out=np.full_like(difference, np.nan),
        where=standard_error > 0.0,
    )
    return t_stat, difference, mean1, mean0, n1


def bootstrap_calendar_family_test(
    returns: pd.Series,
    family: str,
    bootstrap_reps: int = 999,
    mean_block_length: float = 10.0,
    seed: int = 42,
) -> pd.DataFrame:
    """Test a calendar family with a stationary-bootstrap max-|t| adjustment."""
    if bootstrap_reps < 99:
        raise ValueError("Use at least 99 bootstrap replications.")
    series = pd.to_numeric(returns, errors="coerce").dropna().sort_index()
    if not isinstance(series.index, pd.DatetimeIndex):
        raise TypeError("returns must have a DatetimeIndex.")
    if series.index.has_duplicates:
        raise ValueError("returns index must be unique.")
    masks_frame = calendar_rule_masks(series.index, family)
    masks = masks_frame.to_numpy(dtype=bool)
    values = series.to_numpy(dtype=float)
    if len(values) < 250:
        raise ValueError("At least 250 daily observations are required.")
    n_in = masks.sum(axis=0)
    n_out = len(values) - n_in
    valid = (n_in >= 20) & (n_out >= 20)
    if not valid.any():
        raise ValueError(f"No adequately populated candidate rules for {family}.")
    masks = masks[:, valid]
    names = masks_frame.columns.to_numpy()[valid]
    observed_t, difference, mean_in, mean_out, n_in = _studentized_bucket_stats(
        values, masks
    )
    observed_max = float(np.nanmax(np.abs(observed_t)))

    rng = np.random.default_rng(seed)
    centered = values - values.mean()
    bootstrap_max = np.empty(bootstrap_reps, dtype=float)
    for b in range(bootstrap_reps):
        sample = centered[stationary_bootstrap_indices(
            len(centered), mean_block_length, rng
        )]
        boot_t, *_ = _studentized_bucket_stats(sample, masks)
        bootstrap_max[b] = float(np.nanmax(np.abs(boot_t)))

    family_p = float(
        (1 + np.count_nonzero(bootstrap_max >= observed_max))
        / (bootstrap_reps + 1)
    )
    adjusted_p = np.array(
        [
            (1 + np.count_nonzero(bootstrap_max >= abs(value)))
            / (bootstrap_reps + 1)
            for value in observed_t
        ],
        dtype=float,
    )
    raw_p = 2.0 * student_t.sf(np.abs(observed_t), df=max(len(values) - 2, 1))
    return pd.DataFrame(
        {
            "family": family,
            "rule": names,
            "observations": len(values),
            "n_in": n_in.astype(int),
            "n_out": (len(values) - n_in).astype(int),
            "mean_in": mean_in,
            "mean_out": mean_out,
            "mean_difference": difference,
            "t_statistic": observed_t,
            "raw_two_sided_p": raw_p,
            "family_adjusted_p": adjusted_p,
            "family_max_abs_t": observed_max,
            "family_adjusted_p_value": family_p,
            "bootstrap_reps": bootstrap_reps,
            "mean_block_length": mean_block_length,
            "seed": seed,
        }
    ).sort_values("family_adjusted_p", ignore_index=True)


def analyze_calendar_anomalies(
    returns: pd.Series,
    bootstrap_reps: int = 999,
    mean_block_length: float = 10.0,
    seed: int = 42,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Run all four anomaly families over full, pre-1990, and post-1990 samples."""
    series = pd.to_numeric(returns, errors="coerce").dropna().sort_index()
    if not isinstance(series.index, pd.DatetimeIndex):
        raise TypeError("returns must have a DatetimeIndex.")
    periods = {
        "full": series,
        "pre_1990": series.loc[series.index < "1990-01-01"],
        "post_1990": series.loc[series.index >= "1990-01-01"],
    }
    outputs = []
    for period_name, sample in periods.items():
        for family_index, family in enumerate(FAMILIES):
            result = bootstrap_calendar_family_test(
                sample,
                family,
                bootstrap_reps=bootstrap_reps,
                mean_block_length=mean_block_length,
                seed=seed + 100 * family_index + len(outputs),
            )
            result.insert(0, "period", period_name)
            outputs.append(result)
    detail = pd.concat(outputs, ignore_index=True)
    summary = (
        detail.groupby(["period", "family"], as_index=False)
        .agg(
            candidate_count=("rule", "count"),
            best_rule=("rule", lambda x: x.iloc[0]),
            best_abs_t=("t_statistic", lambda x: float(np.max(np.abs(x)))),
            family_adjusted_p=("family_adjusted_p_value", "first"),
            minimum_candidate_adjusted_p=("family_adjusted_p", "min"),
            mean_difference_of_best_rule=("mean_difference", lambda x: float(
                x.iloc[np.argmax(np.abs(detail.loc[x.index, "t_statistic"].to_numpy()))]
            )),
        )
    )
    return detail, summary


def load_french_daily_market_returns(data_dir: Path) -> pd.Series:
    """Load French daily Mkt-RF + RF (percent source files) as total returns."""
    market_path = data_dir / "french_mkt_rf_daily.parquet"
    rf_path = data_dir / "french_rf_daily.parquet"
    if not market_path.exists() or not rf_path.exists():
        raise FileNotFoundError(
            "French daily market/RF parquet files are missing; run "
            "data/pull_french_industry_daily.py first."
        )
    market = pd.read_parquet(market_path)
    risk_free = pd.read_parquet(rf_path)
    mkt_col = "Mkt-RF" if "Mkt-RF" in market.columns else market.columns[0]
    rf_col = "RF" if "RF" in risk_free.columns else risk_free.columns[0]
    excess = pd.to_numeric(market[mkt_col], errors="coerce").replace(
        [-99.99, -999.0, -99.9], np.nan
    ) / 100.0
    rf = pd.to_numeric(risk_free[rf_col], errors="coerce").replace(
        [-99.99, -999.0, -99.9], np.nan
    ) / 100.0
    total = excess.add(rf, fill_value=np.nan).dropna()
    total.index = pd.to_datetime(total.index)
    return total.rename("US_market_total_return")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", type=Path, default=Path(__file__).resolve().parents[2] / "data")
    parser.add_argument("--bootstrap-reps", type=int, default=999)
    parser.add_argument("--mean-block-length", type=float, default=10.0)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    returns = load_french_daily_market_returns(args.data_dir)
    detail, summary = analyze_calendar_anomalies(
        returns,
        bootstrap_reps=args.bootstrap_reps,
        mean_block_length=args.mean_block_length,
        seed=args.seed,
    )
    results_dir = Path(__file__).resolve().parent / "results"
    results_dir.mkdir(parents=True, exist_ok=True)
    detail.to_csv(results_dir / "zakamulin_6125726_calendar_anomaly_bootstrap.csv", index=False)
    summary.to_csv(results_dir / "zakamulin_6125726_calendar_anomaly_summary.csv", index=False)
    print("Zakamulin (2026) calendar-anomaly within-family bootstrap reconstruction")
    print(summary.to_string(index=False, float_format=lambda x: f"{x:.6f}"))
    print(
        "RECONSTRUCTION CAVEAT: exact paper rule universe/bootstrap and author data "
        "are not public; this is an explicit stationary-bootstrap max-|t| implementation."
    )


if __name__ == "__main__":
    main()
