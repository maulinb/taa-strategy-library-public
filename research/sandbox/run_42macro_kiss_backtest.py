#!/usr/bin/env python3
"""Run the KISS public-rule proxy using Bitcoin spot history.

Downloads adjusted closes for VT/GLDM/USFR and BTC-USD spot prices. Macro
inputs can use the current-vintage lagged proxy or ALFRED real-time vintages
(the latter requires FRED_API_KEY). Reports gross and optional transaction-
cost sensitivity. This is not a claim to reproduce 42 Macro's proprietary signals.
"""
import argparse
import os
import subprocess
import sys
import time

import numpy as np
import pandas as pd
import yfinance as yf

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from research.sandbox.sandbox_strategy_42macro_kiss import KISSIndependentProxy


def extract_close_series(raw, ticker):
    """Normalize one yfinance response to a named adjusted-close series."""
    if raw is None or raw.empty:
        raise RuntimeError(f"Yahoo returned no data for {ticker}")
    if isinstance(raw.columns, pd.MultiIndex):
        if "Close" in raw.columns.get_level_values(0):
            close = raw["Close"]
        elif "Close" in raw.columns.get_level_values(1):
            close = raw.xs("Close", axis=1, level=1)
        else:
            raise RuntimeError(f"Yahoo returned no Close column for {ticker}")
    else:
        if "Close" not in raw.columns:
            raise RuntimeError(f"Yahoo returned no Close column for {ticker}")
        close = raw["Close"]
    if isinstance(close, pd.DataFrame):
        if ticker in close.columns:
            close = close[ticker]
        elif len(close.columns) == 1:
            close = close.iloc[:, 0]
        else:
            raise RuntimeError(
                f"Ambiguous Close columns for {ticker}: {list(close.columns)}"
            )
    close = pd.to_numeric(close, errors="coerce").dropna()
    close.name = ticker
    return close


def download_prices():
    """Download sequentially to avoid yfinance's shared SQLite cache lock."""
    tickers = ["VT", "GLDM", "BTC-USD", "USFR", "HYG", "DBC", "TLT", "UUP", "VIXY", "SPY", "QQQ"]
    series = {}
    errors = {}
    for ticker in tickers:
        last_error = None
        for attempt in range(3):
            try:
                raw = yf.download(
                    ticker,
                    start="2018-06-01",
                    auto_adjust=True,
                    progress=False,
                    threads=False,
                    timeout=45,
                )
                close = extract_close_series(raw, ticker)
                if len(close) < 260:
                    raise RuntimeError(f"Only {len(close)} observations for {ticker}")
                series[ticker] = close
                break
            except Exception as exc:
                last_error = exc
                if attempt < 2:
                    delay = 2 ** (attempt + 1)
                    print(
                        f"[prices] {ticker} attempt {attempt + 1} failed: {exc}; "
                        f"retrying in {delay}s",
                        flush=True,
                    )
                    time.sleep(delay)
        else:
            errors[ticker] = str(last_error)
    if errors:
        raise RuntimeError(f"Unable to download required price history: {errors}")
    prices = (
        pd.concat(series.values(), axis=1)
        .reindex(columns=tickers)
        .dropna(how="any")
    )
    prices.index = pd.to_datetime(prices.index).tz_localize(None)
    if prices.empty or len(prices) < 260:
        coverage = {
            k: (v.index.min().date(), v.index.max().date(), len(v))
            for k, v in series.items()
        }
        raise RuntimeError(
            f"Insufficient common ETF history: {prices.shape}; "
            f"individual coverage={coverage}"
        )
    return prices.sort_index()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--fee-bps",
        type=float,
        default=0.0,
        help=(
            "Optional transaction cost in basis points per dollar of one-way "
            "traded notional (default: 0; use 10 for the 10 bp sensitivity)."
        ),
    )
    parser.add_argument(
        "--macro-source",
        choices=("current", "alfred"),
        default="current",
        help="Macro data source: current-vintage proxy or ALFRED real-time vintages.",
    )
    args = parser.parse_args()
    if args.fee_bps < 0:
        parser.error("--fee-bps must be non-negative")
    os.environ["TAA_OFFLINE"] = "0"
    prices = download_prices()
    if args.macro_source == "alfred":
        from data.ensure_cache import ensure_cache
        from data.pull_42macro_alfred_vintages import (
            build_asof_macro_panel,
            conservative_month_end_asof_dates,
        )

        vintage_path = ensure_cache("42macro_alfred_vintages.parquet")
        vintages = pd.read_parquet(vintage_path)
        month_ends = prices.groupby(prices.index.to_period("M")).tail(1).index
        asof_dates = conservative_month_end_asof_dates(month_ends)
        macro = build_asof_macro_panel(vintages, asof_dates)
        macro_path = os.path.join(ROOT, "data", "42macro_kiss_alfred_macro.csv")
        macro.to_csv(macro_path)
        print("MACRO_SOURCE=ALFRED real-time vintages (release-date and revision aware)")
    else:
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
        print("MACRO_SOURCE=current-vintage lagged proxy (not revision point-in-time)")
    algo = KISSIndependentProxy.from_registry("kiss_btc_proxy", macro_data=macro)
    result = algo.run(prices)

    # Convention A: close-t weights are held over the next close-to-close bar.
    weights = result.B.shift(1).fillna(0.0).reindex(result.X.index)
    asset_returns = result.X.fillna(1.0) - 1.0
    gross_daily = (weights * asset_returns).sum(axis=1)
    turnover = result.B.diff().abs().sum(axis=1).fillna(0.0)
    # 10 bp transaction cost per dollar of one-way traded notional.
    fee_rate = args.fee_bps / 10000.0
    net_daily = gross_daily - fee_rate * turnover
    gross_wealth = (1.0 + gross_daily).cumprod()
    net_wealth = (1.0 + net_daily).cumprod()
    years = (gross_daily.index[-1] - gross_daily.index[0]).days / 365.25
    if years <= 0:
        raise RuntimeError("Invalid backtest date span")

    def metrics(daily, wealth):
        peak = wealth.cummax()
        drawdown = wealth / peak - 1.0
        vol = daily.std(ddof=1) * np.sqrt(252.0)
        sharpe = (
            daily.mean() / daily.std(ddof=1) * np.sqrt(252.0)
            if daily.std(ddof=1)
            else np.nan
        )
        return {
            "CAGR": float(wealth.iloc[-1] ** (1.0 / years) - 1.0),
            "MaxDD": float(drawdown.min()),
            "Sharpe": float(sharpe),
            "Volatility": float(vol),
            "FinalWealth": float(wealth.iloc[-1]),
        }

    summary_rows = []
    summary_rows.append(
        {
            "variant": "strategy_gross",
            "macro_source": args.macro_source,
            "fee_bps": 0.0,
            **metrics(gross_daily, gross_wealth),
        }
    )
    summary_rows.append(
        {
            "variant": "strategy_requested_cost",
            "macro_source": args.macro_source,
            "fee_bps": args.fee_bps,
            **metrics(net_daily, net_wealth),
        }
    )
    print(
        "MODEL=42 Macro KISS independent public-rule proxy "
        "(BTC-USD spot substituted for FBTC)"
    )
    print(f"PERIOD={gross_daily.index[0].date()} to {gross_daily.index[-1].date()}")
    print(f"OBSERVATIONS={len(gross_daily)}")
    print(f"COMMON_HISTORY_START={prices.index[0].date()}")
    print("BITCOIN_SERIES=BTC-USD (spot; not FBTC ETF)")
    print(f"AVG_DAILY_TURNOVER={turnover.mean():.6f}")
    print(f"TOTAL_TURNOVER={turnover.sum():.4f}")
    print(f"FEE_BPS={args.fee_bps:g}")
    print(f"GROSS={metrics(gross_daily, gross_wealth)}")
    print(f"NET_{args.fee_bps:g}BP={metrics(net_daily, net_wealth)}")
    # One-pass fee sensitivity: same signals and trades, varying only cost.
    for fee_bps in (0.0, 5.0, 10.0, 25.0, 50.0):
        fee_daily = gross_daily - (fee_bps / 10000.0) * turnover
        fee_wealth = (1.0 + fee_daily).cumprod()
        print(f"FEE_SENSITIVITY_{fee_bps:g}BP={metrics(fee_daily, fee_wealth)}")
        summary_rows.append(
            {
                "variant": f"fee_sensitivity_{fee_bps:g}bp",
                "macro_source": args.macro_source,
                "fee_bps": fee_bps,
                **metrics(fee_daily, fee_wealth),
            }
        )

    # Predeclared parameter robustness grid. Reuse the same downloaded panel and
    # macro vintage; vary only the independent VAMS proxy lookbacks.
    print(
        "ROBUSTNESS_GRID=momentum_months[3,6,9,12] "
        f"x trend_months[6,8,10,12]; fee_bps={args.fee_bps:g}"
    )
    for momentum_months in (3, 6, 9, 12):
        for trend_months in (6, 8, 10, 12):
            variant = KISSIndependentProxy.from_registry(
                "kiss_btc_proxy",
                macro_data=macro,
                momentum_months=momentum_months,
                trend_months=trend_months,
            )
            variant_result = variant.run(prices)
            variant_weights = variant_result.B.shift(1).fillna(0.0).reindex(
                variant_result.X.index
            )
            variant_returns = variant_result.X.fillna(1.0) - 1.0
            variant_gross = (variant_weights * variant_returns).sum(axis=1)
            variant_turnover = variant_result.B.diff().abs().sum(axis=1).fillna(0.0)
            variant_net = variant_gross - (args.fee_bps / 10000.0) * variant_turnover
            variant_wealth = (1.0 + variant_net).cumprod()
            print(
                f"ROBUSTNESS_mom{momentum_months}_trend{trend_months}="
                f"{metrics(variant_net, variant_wealth)} "
                f"avg_turnover={variant_turnover.mean():.6f}"
            )
            summary_rows.append(
                {
                    "variant": f"robustness_mom{momentum_months}_trend{trend_months}",
                    "macro_source": args.macro_source,
                    "fee_bps": args.fee_bps,
                    "avg_daily_turnover": float(variant_turnover.mean()),
                    **metrics(variant_net, variant_wealth),
                }
            )
            # Chronological holdout-style diagnostics. These are descriptive
            # subperiods, not a parameter-training/test protocol: no parameters
            # are selected from either segment for the other.
            for period_name, period_mask in (
                ("2018_2022", variant_net.index <= "2022-12-31"),
                ("2023_2026", variant_net.index >= "2023-01-01"),
            ):
                period_returns = variant_net.loc[period_mask]
                if len(period_returns) < 2:
                    continue
                period_wealth = (1.0 + period_returns).cumprod()
                period_years = (
                    period_returns.index[-1] - period_returns.index[0]
                ).days / 365.25
                period_vol = period_returns.std(ddof=1) * np.sqrt(252.0)
                period_sharpe = (
                    period_returns.mean() / period_returns.std(ddof=1) * np.sqrt(252.0)
                    if period_returns.std(ddof=1) else np.nan
                )
                period_dd = (period_wealth / period_wealth.cummax() - 1.0).min()
                period_cagr = (
                    period_wealth.iloc[-1] ** (1.0 / period_years) - 1.0
                    if period_years > 0 else np.nan
                )
                print(
                    f"SUBPERIOD_{period_name}_mom{momentum_months}_trend{trend_months}="
                    f"CAGR:{period_cagr:.6f},MaxDD:{period_dd:.6f},"
                    f"Sharpe:{period_sharpe:.6f},Vol:{period_vol:.6f},"
                    f"n:{len(period_returns)}"
                )

    # Buy-and-hold benchmarks on the exact same common-history dates.
    aligned_returns = asset_returns.reindex(gross_daily.index).fillna(0.0)
    vt_wealth = (1.0 + aligned_returns["VT"]).cumprod()
    static_mix_wealth = (
        0.60 * (1.0 + aligned_returns["VT"]).cumprod()
        + 0.30 * (1.0 + aligned_returns["GLDM"]).cumprod()
        + 0.10 * (1.0 + aligned_returns["BTC-USD"]).cumprod()
    )
    cash_wealth = (1.0 + aligned_returns["USFR"]).cumprod()
    for name, wealth in (
        ("benchmark_vt_buy_hold", vt_wealth),
        ("benchmark_60_30_10_buy_hold", static_mix_wealth),
        ("benchmark_usfr_buy_hold", cash_wealth),
    ):
        benchmark_returns = wealth.pct_change().fillna(0.0)
        benchmark_metrics = metrics(benchmark_returns, wealth)
        print(f"BENCHMARK_{name.upper()}={benchmark_metrics}")
        summary_rows.append(
            {
                "variant": name,
                "macro_source": args.macro_source,
                "fee_bps": 0.0,
                **benchmark_metrics,
            }
        )
    summary_path = os.path.join(ROOT, "data", "42macro_kiss_backtest_summary.csv")
    pd.DataFrame(summary_rows).to_csv(summary_path, index=False)
    print(f"SUMMARY_CSV={summary_path}")


if __name__ == "__main__":
    main()
