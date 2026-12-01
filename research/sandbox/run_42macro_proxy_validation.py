#!/usr/bin/env python3
"""Historical validation for independent 42 Macro-inspired proxy models.

All signals are calculated at close t and held from t to t+1 using B.shift(1).
Probable Range event studies measure forward five-session returns after breaches.
These are independent proxies, not proprietary 42 Macro implementations.
"""

import argparse
import os
import subprocess
import sys

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

from research.sandbox.run_42macro_kiss_backtest import download_prices
from research.sandbox.sandbox_strategy_42macro_crowding import (
    CrossAssetCrowdingProxy,
)
from research.sandbox.sandbox_strategy_42macro_dispersion import (
    CrossAssetDispersionProxy,
)
from research.sandbox.sandbox_strategy_42macro_drmo import DrMoIndependentProxy
from research.sandbox.sandbox_strategy_42macro_kiss import KISSIndependentProxy
from research.sandbox.sandbox_strategy_42macro_macro_weather import (
    MacroWeatherIndependentProxy,
    build_macro_weather_components,
)
from research.sandbox.sandbox_strategy_42macro_positioning import (
    PositioningIndependentProxy,
    build_positioning_indicators,
)
from research.sandbox.sandbox_strategy_42macro_probable_range import (
    run_probable_range_event_study,
)
from research.sandbox.sandbox_strategy_42macro_risk_matrix import (
    GlobalMacroRiskMatrixProxy,
)
from research.sandbox.sandbox_strategy_42macro_vams import VAMSIndependentProxy

FEE_BPS = 0.0


def summarize(daily, turnover, fee_bps=FEE_BPS):
    """Return standard risk/return, trading-cost, and exposure diagnostics."""
    daily = pd.Series(daily, dtype=float).dropna()
    turnover = pd.Series(turnover, index=daily.index, dtype=float).fillna(0.0)
    net = daily - fee_bps / 10000.0 * turnover
    wealth = (1.0 + net).cumprod()
    years = (net.index[-1] - net.index[0]).days / 365.25
    vol_daily = net.std(ddof=1)
    vol = vol_daily * np.sqrt(252.0)
    downside = net.clip(upper=0.0).pow(2).mean() ** 0.5 * np.sqrt(252.0)
    max_dd = float((wealth / wealth.cummax() - 1.0).min())
    cagr = float(wealth.iloc[-1] ** (1.0 / years) - 1.0) if years > 0 else np.nan
    return {
        "CAGR": cagr,
        "MaxDD": max_dd,
        "Sharpe": float(net.mean() / vol_daily * np.sqrt(252.0)) if vol_daily else np.nan,
        "Sortino": float(net.mean() * 252.0 / downside) if downside else np.nan,
        "Calmar": cagr / abs(max_dd) if max_dd < 0 else np.nan,
        "Volatility": float(vol),
        "AvgDailyTurnover": float(turnover.mean()),
        "TotalTurnover": float(turnover.sum()),
        "FinalWealth": float(wealth.iloc[-1]),
    }


def evaluate(name, algo, prices, risky_assets, cash="USFR"):
    """Run one Algo and evaluate next-session holdings with identical costs."""
    result = algo.run(prices)
    weights = result.B.shift(1).fillna(0.0).reindex(result.X.index)
    returns = result.X.fillna(1.0) - 1.0
    daily = (weights * returns).sum(axis=1)
    turnover = result.B.diff().abs().sum(axis=1).fillna(0.0)
    risky_exposure = result.B[risky_assets].sum(axis=1)
    gross_metrics = summarize(daily, turnover, fee_bps=0.0)
    net_metrics = summarize(daily, turnover, fee_bps=FEE_BPS)
    print(f"MODEL={name}")
    print(f"PERIOD={daily.index[0].date()} to {daily.index[-1].date()}")
    print(f"OBSERVATIONS={len(daily)}")
    print(f"GROSS={gross_metrics}")
    print(f"NET_{FEE_BPS:g}BP={net_metrics}")
    for period_name, mask in (
        ("2018_2022", daily.index <= "2022-12-31"),
        ("2023_2026", daily.index >= "2023-01-01"),
    ):
        period_daily = daily.loc[mask]
        period_turnover = turnover.loc[period_daily.index]
        if len(period_daily) > 1:
            print(f"SUBPERIOD_{period_name}_GROSS={summarize(period_daily, period_turnover, fee_bps=0.0)}")
            print(f"SUBPERIOD_{period_name}_NET={summarize(period_daily, period_turnover, fee_bps=FEE_BPS)}")
    active_days = int((result.B.diff().abs().sum(axis=1) > 1e-10).sum())
    print(
        "EXPOSURE="
        f"mean_risky:{risky_exposure.mean():.4f},"
        f"median_risky:{risky_exposure.median():.4f},"
        f"cash_mean:{result.B[cash].mean():.4f},"
        f"active_days:{active_days}"
    )
    # Same-universe equal-weight risky benchmark and cash benchmark.
    ew_daily = returns[risky_assets].mean(axis=1)
    ew_turnover = pd.Series(0.0, index=ew_daily.index)
    print(f"BENCHMARK_DAILY_REBALANCED_EQUAL_WEIGHT_RISKY_ZERO_COST={summarize(ew_daily, ew_turnover, 0.0)}")
    print(f"BENCHMARK_CASH={summarize(returns[cash], ew_turnover, 0.0)}")
    return net_metrics


def threshold_sensitivity(name, factory, prices, thresholds=(0.25, 0.5, 0.75, 1.0)):
    """Run a predeclared threshold grid without selecting a full-sample winner."""
    print(f"THRESHOLD_GRID={name}; values={list(thresholds)}; fee_bps={FEE_BPS:g}")
    for threshold in thresholds:
        algo = factory(threshold)
        result = algo.run(prices)
        weights = result.B.shift(1).fillna(0.0).reindex(result.X.index)
        returns = result.X.fillna(1.0) - 1.0
        daily = (weights * returns).sum(axis=1)
        turnover = result.B.diff().abs().sum(axis=1).fillna(0.0)
        net = summarize(daily, turnover, fee_bps=FEE_BPS)
        early = daily.index <= "2022-12-31"
        late = daily.index >= "2023-01-01"
        early_metrics = (
            summarize(daily.loc[early], turnover.loc[daily.index[early]], FEE_BPS) if early.sum() > 1 else {}
        )
        late_metrics = summarize(daily.loc[late], turnover.loc[daily.index[late]], FEE_BPS) if late.sum() > 1 else {}
        print(
            f"THRESHOLD_RESULT={name};threshold={threshold:.2f};"
            f"net_cagr={net['CAGR']:.6f};net_maxdd={net['MaxDD']:.6f};"
            f"net_sharpe={net['Sharpe']:.6f};"
            f"2018_2022_cagr={early_metrics.get('CAGR', np.nan):.6f};"
            f"2023_2026_cagr={late_metrics.get('CAGR', np.nan):.6f};"
            f"avg_daily_turnover={net['AvgDailyTurnover']:.6f}"
        )


def confirmation_sensitivity(prices, confirmation_days=(1, 3, 5)):
    """Measure Risk Matrix turnover/performance under state-persistence filters."""
    subset = prices[["VT", "GLDM", "BTC-USD", "USFR", "HYG", "DBC", "TLT", "UUP", "VIXY"]]
    print(f"RISK_MATRIX_CONFIRMATION_GRID={list(confirmation_days)}; fee_bps={FEE_BPS:g}")
    for days in confirmation_days:
        result = GlobalMacroRiskMatrixProxy.from_registry(state_confirmation_days=days).run(subset)
        weights = result.B.shift(1).fillna(0.0).reindex(result.X.index)
        returns = result.X.fillna(1.0) - 1.0
        daily = (weights * returns).sum(axis=1)
        turnover = result.B.diff().abs().sum(axis=1).fillna(0.0)
        metrics = summarize(daily, turnover, fee_bps=FEE_BPS)
        print(
            f"RISK_MATRIX_CONFIRMATION_RESULT=days:{days};"
            f"net_cagr:{metrics['CAGR']:.6f};"
            f"net_maxdd:{metrics['MaxDD']:.6f};"
            f"net_sharpe:{metrics['Sharpe']:.6f};"
            f"avg_daily_turnover:{metrics['AvgDailyTurnover']:.6f};"
            f"total_turnover:{metrics['TotalTurnover']:.4f}"
        )


def kiss_risk_matrix_blend_sensitivity(prices):
    """Test simple KISS / confirmed Risk Matrix portfolio blends at common weights."""
    macro_path = os.path.join(ROOT, "data", "42macro_kiss_macro.csv")
    if not os.path.exists(macro_path):
        subprocess.run(
            [
                sys.executable,
                os.path.join(ROOT, "data", "pull_42macro_kiss_macro.py"),
                "--force",
            ],
            cwd=ROOT,
            check=True,
        )
    macro = pd.read_csv(macro_path, index_col=0, parse_dates=True)
    kiss_prices = prices[["VT", "GLDM", "BTC-USD", "USFR"]]
    matrix_prices = prices[["VT", "GLDM", "BTC-USD", "USFR", "HYG", "DBC", "TLT", "UUP", "VIXY"]]
    kiss_result = KISSIndependentProxy.from_registry("kiss_btc_proxy", macro_data=macro).run(kiss_prices)
    matrix_result = GlobalMacroRiskMatrixProxy.from_registry(state_confirmation_days=3).run(matrix_prices)
    matrix_weights = matrix_result.B.reindex(columns=kiss_result.B.columns).fillna(0.0)
    matrix_weights = matrix_weights.reindex(kiss_result.B.index).fillna(0.0)
    asset_returns = kiss_result.X.fillna(1.0) - 1.0
    print("KISS_RISK_MATRIX_BLEND_GRID=KISS_share[0.25,0.50,0.75];RiskMatrix_confirmation=3d")
    for kiss_share in (0.25, 0.50, 0.75):
        blend_weights = kiss_share * kiss_result.B + (1.0 - kiss_share) * matrix_weights
        held_weights = blend_weights.shift(1).fillna(0.0)
        daily = (held_weights * asset_returns).sum(axis=1)
        turnover = blend_weights.diff().abs().sum(axis=1).fillna(0.0)
        gross = summarize(daily, turnover, fee_bps=0.0)
        net = summarize(daily, turnover, fee_bps=FEE_BPS)
        print(
            f"KISS_RISK_MATRIX_BLEND_RESULT=kiss_share:{kiss_share:.2f};"
            f"gross_cagr:{gross['CAGR']:.6f};net_cagr:{net['CAGR']:.6f};"
            f"net_maxdd:{net['MaxDD']:.6f};net_sharpe:{net['Sharpe']:.6f};"
            f"avg_daily_turnover:{net['AvgDailyTurnover']:.6f};"
            f"total_turnover:{net['TotalTurnover']:.4f}"
        )


def probable_range_event_study(prices):
    """Report causal five-session range-breach event studies."""
    tickers = [
        ticker
        for ticker in (
            "VT",
            "SPY",
            "QQQ",
            "HYG",
            "TLT",
            "GLDM",
            "DBC",
            "UUP",
            "VIXY",
            "BTC-USD",
        )
        if ticker in prices.columns
    ]
    for lower_q, upper_q in ((0.05, 0.95), (0.10, 0.90)):
        _, summary = run_probable_range_event_study(
            prices,
            tickers=tickers,
            lookback=252,
            horizon=5,
            lower_quantile=lower_q,
            upper_quantile=upper_q,
            min_periods=126,
            nonoverlap=True,
        )
        print(f"PROBABLE_RANGE_GRID=lookback:252,horizon:5,lower_q:{lower_q:.2f},upper_q:{upper_q:.2f},nonoverlap:true")
        for row in summary.to_dict(orient="records"):
            print(f"PROBABLE_RANGE_EVENT={row}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--fee-bps",
        type=float,
        default=0.0,
        help="Optional cost in bps per dollar of one-way traded notional (default: 0).",
    )
    args = parser.parse_args()
    if args.fee_bps < 0:
        parser.error("--fee-bps must be non-negative")
    global FEE_BPS
    FEE_BPS = float(args.fee_bps)
    prices = download_prices()
    print("VALIDATION=independent 42 Macro proxy models; close signal / next-session holdings")
    print(f"PRICE_PANEL={prices.index[0].date()} to {prices.index[-1].date()}, n={len(prices)}")
    evaluate(
        "Dr. Mo asset-level risk overlay independent proxy",
        DrMoIndependentProxy.from_registry(),
        prices[["SPY", "QQQ", "HYG", "TLT", "GLDM", "DBC", "UUP", "USFR"]],
        ["SPY", "QQQ", "HYG", "TLT", "GLDM", "DBC", "UUP"],
    )
    aaii_path = os.path.join(ROOT, "data", "aaii_sentiment.csv")
    aaii = pd.read_csv(aaii_path) if os.path.exists(aaii_path) else None
    positioning_indicators = build_positioning_indicators(prices, aaii)
    evaluate(
        "Positioning Model 14-feature public-data independent proxy",
        PositioningIndependentProxy.from_registry(positioning_data=positioning_indicators),
        prices[["SPY", "QQQ", "USFR"]],
        ["SPY", "QQQ"],
    )
    weather_path = os.path.join(ROOT, "data", "42macro_weather_macro.csv")
    if not os.path.exists(weather_path):
        subprocess.run(
            [
                sys.executable,
                os.path.join(ROOT, "data", "pull_42macro_weather_macro.py"),
                "--force",
            ],
            cwd=ROOT,
            check=True,
        )
    weather_macro = pd.read_csv(weather_path, index_col=0, parse_dates=True)
    weather_components = build_macro_weather_components(weather_macro, prices, aaii_sentiment=aaii)
    evaluate(
        "Macro Weather ten-component public-data independent proxy",
        MacroWeatherIndependentProxy.from_registry(macro_weather_components=weather_components),
        prices[["SPY", "TLT", "UUP", "DBC", "BTC-USD", "USFR"]],
        ["SPY", "TLT", "UUP", "DBC", "BTC-USD"],
    )
    evaluate(
        "VAMS independent proxy",
        VAMSIndependentProxy.from_registry(),
        prices[["VT", "GLDM", "BTC-USD", "USFR"]],
        ["VT", "GLDM", "BTC-USD"],
    )
    evaluate(
        "Global Macro Risk Matrix independent proxy",
        GlobalMacroRiskMatrixProxy.from_registry(),
        prices[["VT", "GLDM", "BTC-USD", "USFR", "HYG", "DBC", "TLT", "UUP", "VIXY"]],
        ["VT", "GLDM", "BTC-USD"],
    )
    evaluate(
        "Cross-asset Dispersion independent proxy",
        CrossAssetDispersionProxy.from_registry(),
        prices[["VT", "HYG", "TLT", "GLDM", "DBC", "UUP", "BTC-USD", "USFR"]],
        ["VT", "HYG", "TLT", "GLDM", "DBC", "UUP", "BTC-USD"],
    )
    evaluate(
        "Cross-asset Crowding independent proxy",
        CrossAssetCrowdingProxy.from_registry(),
        prices[["VT", "SPY", "QQQ", "HYG", "TLT", "GLDM", "DBC", "UUP", "USFR"]],
        ["VT", "SPY", "QQQ", "HYG", "TLT", "GLDM", "DBC", "UUP"],
    )

    # Predeclared threshold grid: descriptive robustness only, not an
    # invitation to select the best full-sample parameter.
    threshold_sensitivity(
        "VAMS",
        lambda threshold: VAMSIndependentProxy.from_registry(risk_adjusted_momentum_threshold=threshold),
        prices[["VT", "GLDM", "BTC-USD", "USFR"]],
    )
    threshold_sensitivity(
        "Global Macro Risk Matrix",
        lambda threshold: GlobalMacroRiskMatrixProxy.from_registry(risk_adjusted_momentum_threshold=threshold),
        prices[["VT", "GLDM", "BTC-USD", "USFR", "HYG", "DBC", "TLT", "UUP", "VIXY"]],
    )
    confirmation_sensitivity(prices)
    kiss_risk_matrix_blend_sensitivity(prices)
    probable_range_event_study(prices)


if __name__ == "__main__":
    main()
