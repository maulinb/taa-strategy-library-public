#!/usr/bin/env python3
"""Same-window historical validation for BCZ Wasserstein DRO.

Run from the repository root after:
    python data/pull_wassdro_bcz_prices.py
    python -m research.sandbox.validate_wassdro_bcz

Reports canonical library CAGR / volatility / Sharpe / MaxDD on a common
daily evaluation window, plus RWPI calibration diagnostics. Execution uses
the library's Convention-A single T+1 lag.
"""

from pathlib import Path

import numpy as np
import pandas as pd

from research.sandbox.sandbox_strategy_wassdro_bcz import (
    TAA_PRICES,
    WASSDRO_BCZ_MODE_REGISTRY,
    WassersteinBCZ,
)
from research.sandbox.wassdro_bcz_core import select_top_momentum_assets
from taa_common.metrics import perf_stats


def _equity(result):
    daily_returns = (result.B.shift(1) * (result.X - 1.0)).sum(axis=1)
    return (1.0 + daily_returns.fillna(0.0)).cumprod()


def _trend_cash_overlay(base_curve, prices, sma_window=200):
    """Gate a base strategy with prior-close SPY/SMA and BIL cash returns."""
    base_returns = base_curve.pct_change().fillna(0.0)
    trend_signal = prices["SPY"] > prices["SPY"].rolling(sma_window, min_periods=sma_window).mean()
    risk_on = trend_signal.shift(1).fillna(False).astype(bool)
    cash_returns = prices["BIL"].pct_change(fill_method=None).fillna(0.0)
    overlay_returns = base_returns.where(risk_on, cash_returns)
    curve = (1.0 + overlay_returns).cumprod()
    return curve, risk_on


def _rebalance_turnover(target_weights, asset_returns):
    """Return daily portfolio returns and turnover charged only on trade dates."""
    held_weights = target_weights.shift(1).fillna(0.0)
    gross_returns = (held_weights * asset_returns).sum(axis=1)
    growth = 1.0 + gross_returns
    pretrade_weights = held_weights * (1.0 + asset_returns).div(growth, axis=0)
    pretrade_weights = pretrade_weights.replace([np.inf, -np.inf], 0.0).fillna(0.0)
    pretrade_cash = 1.0 - pretrade_weights.sum(axis=1)
    target_cash = 1.0 - target_weights.sum(axis=1)
    turnover = 0.5 * (
        (target_weights - pretrade_weights).abs().sum(axis=1)
        + (target_cash - pretrade_cash).abs()
    )
    trade_dates = target_weights.ne(target_weights.shift(1)).any(axis=1)
    return gross_returns, turnover.where(trade_dates, 0.0)


def _cost_metrics_from_weights(decision_weights, asset_returns, prices, common_start, common_end, sma_window=None):
    """Estimate costs at actual target-weight changes, not daily drift resets."""
    universe = list(decision_weights.columns)
    target_weights = decision_weights.reindex(prices.index).ffill().fillna(0.0)
    returns = asset_returns.reindex(prices.index).fillna(0.0)

    if sma_window is not None:
        target_weights = target_weights.copy()
        target_weights["BIL"] = 0.0
        trend_signal = prices["SPY"] > prices["SPY"].rolling(sma_window, min_periods=sma_window).mean()
        risk_off = ~trend_signal.fillna(False).astype(bool)
        target_weights.loc[risk_off, universe] = 0.0
        target_weights.loc[risk_off, "BIL"] = 1.0
        returns = returns.copy()
        returns["BIL"] = prices["BIL"].pct_change(fill_method=None).fillna(0.0)

    gross_returns, turnover = _rebalance_turnover(target_weights, returns)
    years = max((common_end - common_start).days / 365.25, 1e-9)
    annual_turnover = float(turnover.loc[common_start:common_end].sum() / years)
    metrics = {"annual_one_way_turnover": annual_turnover}
    for cost_bps in (5, 10, 20):
        net_returns = gross_returns - (cost_bps / 10000.0) * turnover
        net_equity = (1.0 + net_returns).cumprod()
        stats = perf_stats(net_equity.loc[common_start:common_end])
        metrics[f"CAGR_{cost_bps}bp"] = stats["CAGR"]
        metrics[f"MaxDD_{cost_bps}bp"] = stats["MaxDD"]
    return metrics

def _cost_metrics(result, prices, common_start, common_end, sma_window=None):
    return _cost_metrics_from_weights(
        result.B,
        result.X - 1.0,
        prices,
        common_start,
        common_end,
        sma_window=sma_window,
    )


def _stats_row(name, curve, common_start, common_end, **extra):
    aligned = curve.loc[common_start:common_end].dropna()
    stats = perf_stats(aligned)
    return {
        "mode": name,
        "start": str(stats["Start"]),
        "end": str(stats["End"]),
        "CAGR": stats["CAGR"],
        "Vol": stats["Vol"],
        "Sharpe": stats["Sharpe"],
        "MaxDD": stats["MaxDD"],
        "terminal_wealth": float(aligned.iloc[-1] / aligned.iloc[0]),
        "observations": len(aligned),
        **extra,
    }


def _momentum_top4_equalweight(prices, universe, warmup_months=120, top_n=4, momentum_months=6):
    """Monthly equal-weight top-N momentum control with the same warm-up."""
    panel = prices[universe].dropna(how="any")
    monthly_prices = panel.groupby(panel.index.to_period("M")).tail(1).ffill()
    monthly_weights = pd.DataFrame(np.nan, index=monthly_prices.index, columns=universe)
    for i in range(warmup_months, len(monthly_prices)):
        selected = select_top_momentum_assets(monthly_prices, i, top_n, momentum_months)
        if len(selected) < top_n:
            continue
        monthly_weights.iloc[i] = 0.0
        monthly_weights.loc[monthly_weights.index[i], selected] = 1.0 / top_n

    combined_index = monthly_weights.index.union(prices.index).sort_values()
    daily_weights = monthly_weights.reindex(combined_index).ffill().reindex(prices.index)
    daily_returns = prices[universe].pct_change(fill_method=None).fillna(0.0)
    returns = (daily_weights.shift(1) * daily_returns).sum(axis=1).fillna(0.0)
    return (1.0 + returns).cumprod(), daily_weights, daily_returns


def main():
    prices = pd.read_csv(TAA_PRICES, index_col=0, parse_dates=True).sort_index()
    curves = {}
    strategy_starts = {}
    results = {}
    failures = []
    for mode, _config in WASSDRO_BCZ_MODE_REGISTRY.items():
        print(f"Running {mode} ...", flush=True)
        algo = WassersteinBCZ.from_registry(mode)
        try:
            result = algo.run(prices[algo.universe])
            raw_curve = _equity(result)
            strategy_starts[mode] = raw_curve.first_valid_index()
            curves[mode] = raw_curve.reindex(prices.index).ffill().fillna(1.0)
            results[mode] = result
            print(
                f"  invested rows={int(result.B.notna().all(axis=1).sum()):,}; "
                f"calibration failures={int(result.calibration_log.get('error', pd.Series(dtype=object)).notna().sum()) if hasattr(result, 'calibration_log') and 'error' in result.calibration_log else 0}",
                flush=True,
            )
        except Exception as exc:
            failures.append({"mode": mode, "error": repr(exc)})
            print(f"  FAILED: {exc!r}", flush=True)

    # Transparent buy-and-hold and equal-weight controls on the same adjusted
    # price panel. Equal-weight is rebalanced daily at the same close convention.
    px = prices[["SPY", "EFA", "EEM", "VNQ", "GLD", "DBC", "TLT", "IEF"]].dropna(how="any")
    daily_rets = px.pct_change(fill_method=None)
    curves["SPY_buy_hold"] = (1.0 + daily_rets["SPY"].fillna(0.0)).cumprod()
    equal_weights = pd.DataFrame(1.0 / len(px.columns), index=px.index, columns=px.columns)
    monthly_rebalance_dates = px.groupby(px.index.to_period("M")).tail(1).index
    equal_decisions = pd.DataFrame(np.nan, index=px.index, columns=px.columns)
    equal_decisions.loc[monthly_rebalance_dates] = equal_weights.loc[monthly_rebalance_dates]
    equal_decisions = equal_decisions.ffill()
    equal_returns = (equal_decisions.shift(1) * daily_rets).sum(axis=1)
    curves["equal_weight_8_monthly"] = (1.0 + equal_returns.fillna(0.0)).cumprod()
    (
        curves["momentum_top4_equalweight_6m"],
        top4_equal_decisions,
        top4_equal_returns,
    ) = _momentum_top4_equalweight(prices, list(px.columns))

    # Defensive overlays use the previous day's SPY-vs-SMA signal; when
    # risk-off, they hold BIL rather than earning a synthetic zero cash return.
    overlay_signals = {}
    overlay_windows = {}
    for base_mode in (
        "bcz_l2_rwpi_90",
        "bcz_l2_rwpi_95",
        "bcz_l2_rwpi_top4_3m_95",
        "bcz_l2_rwpi_top4_6m_95",
        "bcz_l2_rwpi_top4_9m_95",
        "bcz_l2_rwpi_top3_95",
        "bcz_l2_rwpi_top4_95",
        "bcz_l2_rwpi_top4_6m_95",
        "bcz_l2_rwpi_top5_95",
        "bcz_l2_top4_6m_classical10",
        "bcz_l2_target10_control",
    ):
        if base_mode not in curves:
            continue
        for window in (100, 150, 200, 250):
            name = f"{base_mode}_sma{window}_bil"
            curve, signal = _trend_cash_overlay(curves[base_mode], prices, sma_window=window)
            curves[name] = curve
            overlay_signals[name] = signal
            overlay_windows[name] = window

    if not curves:
        raise RuntimeError("No strategy or benchmark produced an equity curve")
    baseline_modes = [
        "bcz_l2_control",
        "bcz_l2_target10_control",
        "bcz_l2_delta_1e4",
        "bcz_l2_delta_4e4",
        "bcz_l2_rwpi_95",
    ]
    baseline_starts = [strategy_starts[name] for name in baseline_modes if name in strategy_starts]
    if not baseline_starts:
        raise RuntimeError("No baseline BCZ strategy produced a valid allocation")
    # Anchor the evaluation period to the core 10-year-lookback modes. More
    # demanding sensitivity variants stay in cash until their first feasible
    # allocation, rather than shortening the common comparison window.
    common_start = max(baseline_starts)
    common_end = min(curve.last_valid_index() for curve in curves.values())
    evaluation_years = max((common_end - common_start).days / 365.25, 1e-9)
    overlay_diagnostics = {}
    for name, signal in overlay_signals.items():
        evaluation_signal = signal.loc[common_start:common_end].astype(bool)
        overlay_diagnostics[name] = {
            "sma_window": int(overlay_windows[name]),
            "risk_on_pct": float(evaluation_signal.mean() * 100.0),
            "switches_per_year": float(evaluation_signal.astype(int).diff().abs().sum() / evaluation_years),
        }
    rows = []
    for name, curve in curves.items():
        extra = overlay_diagnostics.get(name, {})
        if name in WASSDRO_BCZ_MODE_REGISTRY:
            params = WASSDRO_BCZ_MODE_REGISTRY[name]["params"]
            extra = {
                "delta": params.get("delta", np.nan),
                "alpha_bar": params.get("alpha_bar", np.nan),
                "target_return_annual": params.get("target_return", np.nan),
                "lookback_months": params.get("lookback_months", np.nan),
                "momentum_top_n": params.get("momentum_top_n", np.nan),
                "momentum_lookback_months": params.get("momentum_lookback_months", np.nan),
                "confidence": params.get("confidence", np.nan),
            }
            if name in results:
                log = getattr(results[name], "calibration_log", pd.DataFrame())
                extra["calibration_successes"] = int(log.get("delta", pd.Series(dtype=float)).notna().sum())
                extra["calibration_failures"] = int(log.get("error", pd.Series(dtype=object)).notna().sum())
                if "delta" in log:
                    extra["calibration_delta_median"] = log["delta"].median()
                    extra["calibration_delta_min"] = log["delta"].min()
                    extra["calibration_delta_max"] = log["delta"].max()
                if "alpha_bar" in log:
                    extra["calibration_alpha_median"] = log["alpha_bar"].median()
        if name == "momentum_top4_equalweight_6m":
            extra = {
                "lookback_months": 120,
                "momentum_top_n": 4,
                "momentum_lookback_months": 6,
            }
        row = _stats_row(name, curve, common_start, common_end, **extra)
        if name in results:
            row.update(_cost_metrics(results[name], prices, common_start, common_end))
        elif name == "equal_weight_8_monthly":
            row.update(_cost_metrics_from_weights(equal_decisions, daily_rets, prices, common_start, common_end))
        elif name == "momentum_top4_equalweight_6m":
            row.update(
                _cost_metrics_from_weights(
                    top4_equal_decisions,
                    top4_equal_returns,
                    prices,
                    common_start,
                    common_end,
                )
            )
        elif name in overlay_diagnostics:
            base_mode = next(mode for mode in results if name.startswith(mode + "_sma"))
            row.update(
                _cost_metrics(
                    results[base_mode],
                    prices,
                    common_start,
                    common_end,
                    sma_window=overlay_diagnostics[name]["sma_window"],
                )
            )
        rows.append(row)

    out = Path(TAA_PRICES).with_name("wassdro_bcz_validation.csv")
    report = pd.DataFrame(rows).sort_values("CAGR", ascending=False)
    report.to_csv(out, index=False)
    print("\n=== SAME-WINDOW PERFORMANCE (canonical library metrics) ===")
    print(report.to_string(index=False))
    print(f"\nCommon evaluation window: {common_start.date()} -> {common_end.date()}")
    print(f"Wrote {out}")

    # Temporal stability diagnostic. The 2021+ segment is a later-period
    # holdout relative to the 2016-2020 segment, but not a pristine holdout:
    # the strategy family/parameters were explored on the full sample.
    diagnostic_modes = [
        "SPY_buy_hold",
        "momentum_top4_equalweight_6m",
        "bcz_l2_rwpi_top4_6m_95",
        "bcz_l2_top4_6m_classical10",
        "bcz_l2_rwpi_top4_6m_95_sma250_bil",
    ]
    periods = [
        ("early_2016_2020", common_start, pd.Timestamp("2020-12-31")),
        ("later_2021_plus", pd.Timestamp("2021-01-01"), common_end),
    ]
    split_rows = []
    for period_name, period_start, period_end in periods:
        period_start = max(period_start, common_start)
        period_end = min(period_end, common_end)
        if period_end <= period_start:
            continue
        for mode in diagnostic_modes:
            if mode not in curves:
                continue
            curve = curves[mode].loc[period_start:period_end].dropna()
            if len(curve) < 2:
                continue
            stats = perf_stats(curve)
            split_rows.append(
                {
                    "period": period_name,
                    "mode": mode,
                    "start": str(curve.index[0].date()),
                    "end": str(curve.index[-1].date()),
                    "observations": len(curve),
                    "CAGR": stats["CAGR"],
                    "Vol": stats["Vol"],
                    "Sharpe": stats["Sharpe"],
                    "MaxDD": stats["MaxDD"],
                    "terminal_wealth": float(curve.iloc[-1] / curve.iloc[0]),
                }
            )
    if split_rows:
        split_path = out.with_name("wassdro_bcz_temporal_stability.csv")
        split_report = pd.DataFrame(split_rows).sort_values(["period", "CAGR"], ascending=[True, False])
        split_report.to_csv(split_path, index=False)
        print("\n=== TEMPORAL STABILITY DIAGNOSTIC (not untouched OOS) ===")
        print(split_report.to_string(index=False))
        print(f"Wrote {split_path}")

    calibration_rows = []
    for mode, result in results.items():
        log = getattr(result, "calibration_log", pd.DataFrame())
        if not log.empty:
            log.insert(0, "mode", mode)
            calibration_rows.append(log)
    if calibration_rows:
        calibration_path = out.with_name("wassdro_bcz_calibration.csv")
        pd.concat(calibration_rows, ignore_index=True).to_csv(calibration_path, index=False)
        print(f"Wrote {calibration_path}")

    if failures:
        failures_path = out.with_name("wassdro_bcz_failures.csv")
        pd.DataFrame(failures).to_csv(failures_path, index=False)
        print(f"Wrote {failures_path}")


if __name__ == "__main__":
    main()
