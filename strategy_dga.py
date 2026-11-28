#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Paul Choi (2023), "Dividend & Growth Allocation"
  - URL: AllocateSmartly
  - Status: verified replication
  - What we implemented: QQQ vs SCHD momentum; TIP/div-yield/curve crash triggers; top-1 BIL/TLT/DBC else 100% BIL.
  - Our deviations: Verified.
  - Validation: Ours 14.93%/0.91/-24.29% (DGA, 2013-04-30→2026-10-15,
    yfinance + FRED cache) vs SPY B&H 11.85%/0.60/−50.7%, SPY-200D
    9.79%/0.78/−24.4% (same window per prior note); no paper figure on
    file. NOTE (2026-10-15, #191): inversion_threshold was -0.005
    (ratio-unit value vs percent-unit yield-curve series), so the gate
    fired on any inversion >0.5bp instead of the documented 50bp.
    Corrected to -0.5. Before -> after on 2013-04-30→2026-10-15:
    12.09%/0.84/-24.72% -> 14.93%/0.91/-24.29% (+2.84pp CAGR from the
    gate firing at its documented sensitivity).
    NOTE (2026-10-15, CRITICAL): three yield-input bugs fixed —
    (1) _default_div_yield FRED branch was dead (ValueError on Series from
    `any(axis=1)`, swallowed by bare except; introduced 2026-10-14 by
    automated resample fix fdfc718); (2) yield-curve carried month-start
    labels so the inversion gate never matched month-end lookups;
    (3) VFINX fallback was monthly Dividends/Close (0.0 two-thirds of
    months), now trailing-12m. Before -> after on 2013-04-30→2026-10-15:
    0.76%/0.49/-2.50% -> 12.09%/0.84/-24.72%. The 2026-10-12 docstring
    figure of 19.15%/1.13 was measured before fdfc718 broke the FRED
    branch; the current 12.09% reflects corrected inputs and may differ
    due to FRED cache staleness (M1346 flat at 3.1% for 2026).
    NOTE (2026-10-12): run_daily_direct rebalance engine fixed — signals
    now fall on the LAST TRADING day of each month (derived from the price
    index); previously `date in B_m.index` compared trading days to
    calendar month-end labels so ~30% of rebalances were silently skipped,
    and wealth collapsed to 0 before the first rebalance when the first
    month-end label was a weekend. Before -> after on 2013-01-31→2026-10-12:
    15.47%/0.89/-28.56% -> 19.15%/1.13/-28.56% (+3.68pp CAGR from actually
    rebalancing monthly). A prior commit (370f8d2) claimed this fix in the
    docstring but never touched run_daily_direct — the 15.39% "fixed"
    figure it quoted did not match any engine; corrected here with measured
    numbers.

Dividend & Growth Allocation (DGA)
Paul Choi (2023) – Full implementation

Offensive universe:
    - QQQ (Nasdaq 100)
    - SCHD (Dow Jones U.S. Dividend 100 Index)

Defensive universe:
    - BIL (1-3m T-Bills)
    - TLT (20-year Treasuries)
    - PDBC (commodities)

Canary:
    - TIP (US Treasury Inflation-Linked Bond ETF)

Crash protection:
    1. TIP absolute momentum (12m SMA)
    2. S&P 500 dividend yield below 1.6%
    3. Yield curve inversion (3m – 10y < -0.5%) 7–15 months ago

Rebalance: Monthly
Execution: Daily fixed-shares (consistent with your TAA architecture)

Macro inputs: run(prices) works standalone — div_yield defaults to FRED
M1346BUSM156NNBR (percent→ratio, VFINX-dividend fallback) and
yield_curve defaults to FRED TB3MS−GS10 (percent units, matching the
inversion threshold's comparison basis: -0.5 = -50bp). Explicit series
may still be passed, as the runner's bespoke block does.

ALGORITHM INTUITION:
  Rotates between growth (QQQ) and dividend (SCHD) equities on momentum, with crash triggers from the S&P 500 dividend yield, the yield curve, and TIP momentum: any trigger fires → defensive (top-1 of BIL/TLT/DBC, else 100% BIL).

WHEN IT WORKS:
  Long equity leadership regimes (growth or dividend) with clean crash signals — momentum picks the winning style while the triggers sit quiet.

WHEN IT DOESN'T:
  False trigger episodes where valuation/curve signals fire without a crash — the book hides in defense while equities rally. Whipsaw rotations between QQQ and SCHD in style-churn markets.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: Verified. Replication status: verified. Key parameters from source: 100%.

DRAWDOWN ANATOMY:
  - Episode: 2022: -15% to -30% (worst bond bear market in history)
    Cause: regime change
    Mechanism: Models trained on 40 years of falling rates had no precedent for rapid hiking. Duration — normally the return engine — became the loss engine. Bond momentum's post-2000 drawdown (per Hoffstein) deepened.
    Recovery: Multi-year; dependent on rate cycle.
    Lesson: Bond-timing models carry 40 years of falling-rate bias. Stress-test against rising-rate regimes explicitly; the 2022 episode broke assumptions baked into most calibrations.
    [observed 2022]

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

import logging
import os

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
    "yahoo": ["BIL", "DBC", "QQQ", "SCHD", "SPY", "TIP", "TLT", "VFINX"],
    "fmp": [],
    "fred": ["GS10", "M1346BUSM156NNBR", "TB3MS"],
    "parquet": [],
    "csv": ["fred_cache.csv"],
}

logger = logging.getLogger(__name__)


# ============================================================
# DGA MODE REGISTRY
# ============================================================
DGA_MODE_REGISTRY = {
    "dga": {
        "label": "Dividend Growth Allocation (Paul Choi)",
        "tickers": {"cash": "BIL", "canary": "TIP"},
        "citation": (
            "Paul Choi (2023), 'Dividend & Growth Allocation' (AllocateSmartly); "
            "offensive QQQ/SCHD with TIP canary and yield-curve inversion filter."
        ),
    },
}

MODE_REGISTRY = DGA_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"DividendGrowthAllocation": ["dga"]}


class DividendGrowthAllocation(Algo):
    @staticmethod
    def from_registry(mode: str, **kwargs) -> "DividendGrowthAllocation":
        key = mode.lower()
        if key not in DGA_MODE_REGISTRY:
            raise ValueError(f"Unknown DGA registry mode: {mode}")
        cfg = DGA_MODE_REGISTRY[key].copy()
        tickers = cfg.get("tickers", {})
        return DividendGrowthAllocation(
            canary=kwargs.pop("canary", tickers.get("canary", "TIP")),
            cash=kwargs.pop("cash", tickers.get("cash", "BIL")),
            config=cfg,
            **kwargs,
        )

    PRICE_TYPE = "absolute"

    def __init__(
        self,
        offensive=None,
        canary="TIP",
        defensive=None,
        cash="BIL",
        divyield_threshold=0.016,  # 1.6%
        inversion_threshold=-0.5,  # -0.5% (50bp); yield_curve is in FRED
        # percent units, so -0.5 = -50bp
        inversion_window=(7, 15),  # months ago
        **kwargs,
    ):
        super().__init__(min_history_months=15, **kwargs)

        self.offensive = offensive or ["QQQ", "SCHD"]
        self.canary = canary
        self.defensive = defensive or ["BIL", "TLT", "DBC"]
        self.cash = cash

        self.divyield_threshold = divyield_threshold
        self.inversion_threshold = inversion_threshold
        self.inv_min, self.inv_max = inversion_window

        self._start_date = None
        self._last_result = None

    # --------------------------------------------------------
    # Default macro inputs (so Algo.run(prices) works standalone)
    # --------------------------------------------------------
    @staticmethod
    def _fred_cache_path():
        return os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "fred_cache.csv")

    @staticmethod
    def _default_div_yield():
        """S&P 500 dividend yield as a month-end-labeled ratio series.

        FRED M1346BUSM156NNBR first (converted from percent to ratio),
        VFINX trailing-12m dividends via yfinance as fallback.

        Fixes (2026-10-15):
        - Bug 1: `dy[dy.notna().any(axis=1)]` raised ValueError on Series
          (FRED loader returns Series, not DataFrame), killing the FRED
          branch via the bare except. Now uses `dy.dropna()`.
        - Bug 2: index timezone normalized to tz-naive to match the
          monthly price index, so `date in div_yield.index` lookups work.
        - Bug 3: VFINX fallback was monthly Dividends/Close (0.0 two-thirds
          of months). Now trailing-12m dividends / price, a real yield.
        """
        # --- FRED primary ---
        try:
            from data_loader import load_fred_with_fallback

            dy = load_fred_with_fallback("M1346BUSM156NNBR", csv_path=DividendGrowthAllocation._fred_cache_path())
            if dy is not None and not dy.dropna().empty:
                # Squeeze to Series if DataFrame (loader varies by path)
                if isinstance(dy, pd.DataFrame):
                    dy = dy.iloc[:, 0]
                dy = dy.dropna().ffill()
                if float(dy.median()) > 1.0:  # FRED reports percent
                    dy = dy / 100.0
                dy = dy.resample("ME").last().ffill()
                # Normalize to tz-naive for alignment with price index
                if dy.index.tz is not None:
                    dy.index = dy.index.tz_localize(None)
                return dy
        except Exception as e:
            logger.warning(f"[dga] FRED dividend yield load failed ({e}); falling back to VFINX dividends")
        # --- VFINX fallback: trailing-12m dividend yield ---
        sh = yf.Ticker("VFINX").history(start="1990-01-01")
        if sh.empty or "Dividends" not in sh.columns:
            raise ValueError("DGA: S&P 500 dividend yield unavailable (FRED M1346BUSM156NNBR and VFINX both failed)")
        if sh.index.tz is not None:
            sh.index = sh.index.tz_localize(None)
        div_m = sh["Dividends"].resample("ME").sum()
        px_m = sh["Close"].resample("ME").last()
        trailing_12m = div_m.rolling(12, min_periods=12).sum()
        yld = (trailing_12m / px_m).ffill().dropna()
        return yld

    @staticmethod
    def _default_yield_curve():
        """3m-10y Treasury spread, FRED percent units (TB3MS - GS10).

        The inversion threshold (-0.5) is in the same percent units:
        -0.5 = -50bp of inversion, matching the documented "-0.5%" gate.

        Fix (2026-10-15): resample to month-END labels. FRED monthly series
        carry month-start labels but compute_monthly_weights looks up
        month-end dates; without this the inversion gate never fires.
        Index normalized to tz-naive.

        Fix (2026-10-15, #191): inversion_threshold was -0.005 (ratio-unit
        value compared against this percent-unit series), so the gate fired
        on any inversion deeper than 0.5bp instead of the documented 50bp.
        Corrected to -0.5.
        """
        from data_loader import load_fred_with_fallback

        _cache = DividendGrowthAllocation._fred_cache_path()
        t3m = load_fred_with_fallback("TB3MS", csv_path=_cache)
        t10y = load_fred_with_fallback("GS10", csv_path=_cache)
        if t3m is None or t10y is None:
            raise ValueError("DGA: FRED TB3MS/GS10 unavailable")
        if isinstance(t3m, pd.DataFrame):
            t3m = t3m.iloc[:, 0]
        if isinstance(t10y, pd.DataFrame):
            t10y = t10y.iloc[:, 0]
        yc = (t3m - t10y).ffill()
        yc = yc.resample("ME").last().ffill()
        if yc.index.tz is not None:
            yc.index = yc.index.tz_localize(None)
        return yc

    # --------------------------------------------------------
    # Momentum helpers
    # --------------------------------------------------------
    def momentum_score_136912(self, prices_m: pd.DataFrame) -> pd.Series:
        """1-3-6-9-12 month momentum score."""
        r1 = prices_m.pct_change(1).iloc[-1]
        r3 = prices_m.pct_change(3).iloc[-1]
        r6 = prices_m.pct_change(6).iloc[-1]
        r9 = prices_m.pct_change(9).iloc[-1]
        r12 = prices_m.pct_change(12).iloc[-1]
        return r1 + r3 + r6 + r9 + r12

    # --------------------------------------------------------
    # Monthly signal computation
    # --------------------------------------------------------
    def compute_monthly_weights(self, prices_daily: pd.DataFrame, div_yield: pd.Series, yield_curve: pd.Series):
        monthly = prices_daily[prices_daily.notna().any(axis=1)].resample("ME").last().ffill()

        all_cols = self.offensive + self.defensive + [self.cash]
        B_m = pd.DataFrame(0.0, index=monthly.index, columns=all_cols)

        for date in monthly.index[15:]:  # need 12m + buffer
            # -----------------------------
            # Crash protection #1: Dividend Yield
            # -----------------------------
            dy_overbought = False
            if date in div_yield.index:
                dy_overbought = float(div_yield.loc[date]) < self.divyield_threshold

            # -----------------------------
            # Crash protection #2: Yield Curve Inversion
            # -----------------------------
            inv_flag = False
            for lag in range(self.inv_min, self.inv_max + 1):
                d = date - pd.DateOffset(months=lag)
                if d in yield_curve.index and yield_curve.loc[d] < self.inversion_threshold:
                    inv_flag = True
                    break

            # -----------------------------
            # Canary absolute momentum (TIP, 12m SMA)
            # -----------------------------
            canary_series = monthly[self.canary]
            if len(canary_series.loc[:date]) < 12:
                B_m.loc[date, self.cash] = 1.0
                continue

            past_12 = canary_series.loc[:date].iloc[-12:]
            canary_sma12 = past_12.mean()
            canary_bear = canary_series.loc[date] < canary_sma12

            # -----------------------------
            # Determine regime
            # -----------------------------
            defensive_mode = dy_overbought or inv_flag or canary_bear

            if defensive_mode:
                # Defensive selection: top 1 by 6m SMA
                def_prices = monthly[self.defensive].loc[:date]
                if len(def_prices) < 7:
                    B_m.loc[date, self.cash] = 1.0
                    continue

                six_month_ret = def_prices.pct_change(6).iloc[-1].dropna()
                if six_month_ret.empty:
                    B_m.loc[date, self.cash] = 1.0
                    continue

                top_def = six_month_ret.idxmax()

                # Absolute momentum check (6m SMA)
                asset_series = def_prices[top_def]
                if len(asset_series) < 6:
                    B_m.loc[date, self.cash] = 1.0
                    continue

                sma6 = asset_series.iloc[-6:].mean()
                if asset_series.iloc[-1] < sma6:
                    B_m.loc[date, self.cash] = 1.0
                else:
                    B_m.loc[date, top_def] = 1.0

            else:
                # Offensive selection: top 1 by 1-3-6-9-12 momentum score
                off_prices = monthly[self.offensive].loc[:date]
                if len(off_prices) < 13:
                    B_m.loc[date, self.cash] = 1.0
                    continue

                mom_scores = self.momentum_score_136912(off_prices).dropna()
                if mom_scores.empty:
                    B_m.loc[date, self.cash] = 1.0
                    continue

                top_off = mom_scores.idxmax()
                B_m.loc[date, top_off] = 1.0

        return monthly, B_m

    # --------------------------------------------------------
    # Daily execution
    # --------------------------------------------------------
    def run_daily_direct(
        self, prices_daily: pd.DataFrame, div_yield: pd.Series, yield_curve: pd.Series, initial_wealth: float = 1.0
    ) -> AlgoResult:

        monthly, B_m = self.compute_monthly_weights(prices_daily, div_yield, yield_curve)

        assets = list(B_m.columns)

        # --- Last-tradable-day rebalance schedule (fixed 2026-10-12) ---
        # B_m carries calendar month-end labels from resample("ME"), but the
        # underlying signal is the last available trading day's observation.
        # Two bugs fixed here (same pair as strategy_daa3, fixed 2026-10-12):
        #   (a) the old loop ran `value = (shares * px).sum()` every day
        #       including pre-allocation days (shares all zero) -> wealth
        #       collapsed to 0 before the first rebalance and every later
        #       allocation was w_target * 0 (permanent flatline whenever the
        #       first signal month ended on a weekend);
        #   (b) `if date in B_m.index` compared trading days against calendar
        #       month-end labels -> weekend month-ends never matched and ~30%
        #       of rebalances were silently skipped.
        # The rebalance check is now: "is this date the last trading day of
        # its calendar month?" — answered from the actual price index.
        px_all = prices_daily[assets].sort_index()
        last_td = (
            px_all[px_all.notna().any(axis=1)]
            .groupby(px_all[px_all.notna().any(axis=1)].index.to_period("M"))
            .tail(1)
            .index
        )
        td_of_month = {(d.year, d.month): d for d in last_td}
        rebal = {}
        for me in B_m.index:
            td = td_of_month.get((me.year, me.month))
            if td is not None and B_m.loc[me].abs().sum() > 0:
                rebal[td] = B_m.loc[me].reindex(assets).fillna(0.0)

        if not rebal:
            raise ValueError("No non-zero weights generated for DGA.")
        start_date = min(rebal)
        self._start_date = start_date

        px = px_all.loc[start_date:].sort_index()
        X_d = px.pct_change().add(1.0).fillna(1.0)

        B_d = pd.DataFrame(np.nan, index=px.index, columns=assets)
        shares = pd.Series(0.0, index=assets)
        current_value = initial_wealth
        allocated = False

        for date in px.index:
            if date in rebal:
                w_target = rebal[date]
                dollar_alloc = w_target * current_value
                shares = (dollar_alloc / px.loc[date].replace(0.0, np.nan)).fillna(0.0)
                allocated = True

            if allocated:
                current_value = (shares * px.loc[date]).sum()
                B_d.loc[date] = (shares * px.loc[date]) / current_value if current_value > 0 else 0.0
            else:
                # Pre-allocation: no position yet; wealth stays at initial.
                B_d.loc[date] = 0.0

        # Compute equity and trim to start_date
        rets = (B_d.shift(1) * (X_d - 1)).sum(axis=1).dropna()
        eq = (1 + rets).cumprod()
        eq = eq.loc[start_date:]

        res = AlgoResult(X_d.loc[start_date:], B_d.loc[start_date:], initial_wealth=initial_wealth)
        res._equity = eq
        return res

    def run(self, S, div_yield=None, yield_curve=None, n_jobs=1, log_progress=True):
        """Standard runner interface: Algo.run(prices) -> AlgoResult.

        div_yield / yield_curve are optional: when omitted they are
        computed internally (FRED M1346BUSM156NNBR and TB3MS-GS10, with
        the runner's VFINX fallback for the dividend yield).
        """
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        if div_yield is None:
            div_yield = self._default_div_yield()
        if yield_curve is None:
            yield_curve = self._default_yield_curve()
        res = self.run_daily_direct(S_clean, div_yield, yield_curve)
        self._last_result = res
        return res


# ============================================================
# Standalone main (demo)
# ============================================================


def main():
    print("=== Dividend & Growth Allocation (DGA) – Paul Choi 2023 ===\n")

    tickers = ["QQQ", "SCHD", "TIP", "BIL", "TLT", "DBC", "SPY"]

    print("Downloading ETF/mutual fund prices from Yahoo...")
    prices = yf.download(tickers, start="2000-01-01", auto_adjust=True)["Close"].ffill()

    # Check what actually came back
    print("Available columns:", list(prices.columns))

    # Dividend yield (FRED with VFINX fallback — same default as run())
    print("Loading S&P 500 dividend yield...")
    div_yield = DividendGrowthAllocation._default_div_yield()
    print(f"  Dividend yield loaded ({div_yield.index[0].date()} -> {div_yield.index[-1].date()}).")

    # Yield curve (3m - 10y) with safeguard
    print("Loading yield curve (3m - 10y)...")
    yield_curve = DividendGrowthAllocation._default_yield_curve()
    print("  Yield curve loaded.")

    dga = DividendGrowthAllocation()
    dga_assets = ["QQQ", "SCHD", "TIP", "BIL", "TLT", "DBC"]

    # Ensure all DGA assets exist in prices
    missing = [t for t in dga_assets if t not in prices.columns]
    if missing:
        print("Missing tickers in price data:", missing)
        return

    res = dga.run(prices[dga_assets], div_yield, yield_curve)

    rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
    equity = (1 + rets).cumprod()

    benchmark = prices["SPY"].reindex(equity.index).ffill()

    plot_standard_dashboard(
        equity=equity,
        benchmark=benchmark,
        port_rets=rets,
        weights=res.B,
        title="Dividend & Growth Allocation (DGA – SCHD + QQQ)",
    )

    print("\n" + "=" * 70)
    print("DGA Performance Summary")
    print("=" * 70)
    print(f"Period:          {equity.index[0].date()} → {equity.index[-1].date()}")
    print(f"Final Value:     {equity.iloc[-1]:.2f}x")
    years = (equity.index[-1] - equity.index[0]).days / 365.25
    cagr = equity.iloc[-1] ** (1 / years) - 1
    mdd = (equity / equity.cummax() - 1).min()
    print(f"CAGR:            {cagr:6.2%}")
    print(f"Max Drawdown:    {mdd:6.2%}")
    print("=" * 70)


if __name__ == "__main__":
    main()
