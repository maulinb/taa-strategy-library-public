#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: White & Haghani (Elm Wealth) (2024), "Excess Earnings Yield Dynamic (via AllocateSmartly)"
  - URL: https://allocatesmartly.com/excess-earnings-yield-dynamic-valuation-strategy/
  - Status: verified replication
  - What we implemented: Monthly Merton SPY/TIP split: EEY=(1/CAPE - 10Y TIPS real yield)/(2x0.182), clamped 0-100%.
  - Our deviations: CAPE = quarter-end value >=3m old (Shiller file thru 2023-09, so window ends Mar 2024); FRED DFII10 + CPI.
  - Validation: Ours 2.79%/0.60/-13.25% (2004-01-02->2024-03-28), avg SPY 6.1%; AS 1973-> chart-only

Created on Fri Oct  9 2026

@author: maulin

EXCESS EARNINGS YIELD DYNAMIC (EEY) — Elm Wealth (White & Haghani) /
AllocateSmartly replication
----------------------------------------------------------------------------
Monthly valuation-driven stock/TIPS split based on "excess earnings yield"
= cyclically-adjusted earnings yield (1 / CAPE) minus the real yield on
10-year TIPS.

Rules (AllocateSmartly's public specification — FULLY SPECIFIED):
  On the final trading day of each month M:
  1. CAPE: most recent QUARTER-END CAPE value from at least 3 months
     prior (3+ month lag to prevent lookahead; AS's own addition).
     Earnings yield = 1 / CAPE.
  2. Real TIPS yield = 10Y TIPS real yield (FRED DFII10) at month-end.
  3. Excess earnings yield = earnings yield - real TIPS yield.
  4. MOMENTUM VARIATION ONLY: take the most recent 12 dividend-adjusted
     month-end stock closes (SPY total return), each discounted for
     inflation (CPI) and a constant 4%/yr risk premium. If the most
     recent discounted value exceeds the 12-month average of the
     discounted series, ADD 2% to the excess earnings yield, else
     SUBTRACT 2%.
  5. Stock allocation = Excess Earnings Yield / (2 * 0.182), clamped to
     0%-100%. Remainder to TIPS (TIP). Rebalance monthly at the close.
  6. No cash/T-bill third option — when both stocks and TIPS fall (e.g.
     2022) the strategy suffers.

CITATIONS:
  - AllocateSmartly, "Excess Earnings Yield Dynamic Valuation Strategy":
    https://allocatesmartly.com/excess-earnings-yield-dynamic-valuation-strategy/
    (based on White & Haghani, "Man Doth Not Invest by Earnings Yield
    Alone"; CAPE data via Professor Shiller: shillerdata.com)
  - CAPE series: Robert Shiller's ie_data.xls, P/E10 column
    (http://www.econ.yale.edu/~shiller/data/ie_data.xls)

NOTES:
  - Month-end signals apply to the following month (no lookahead).
  - No weights are emitted before 12 months of SPY/CPI history (momentum
    mode) or before CAPE + TIPS-yield history (valuation mode) exist.
  - CAPE file vintage: Shiller ie_data through 2023-09; refresh by
    re-downloading ie_data.xls and rebuilding data/shiller_cape_monthly.csv.
  - TIPS data quality (from source): US TIPS index data does not exist
    prior to 1997 — pre-1997 TIPS returns AND real yields are simulated
    ("extra-large grain of salt"). Our test uses real FRED DFII10
    (from 2003) and real TIP (from 2002), so the window starts ~2003.

ASSUMPTIONS (flagged):
  - A1: CAPE timing — at month-end T use the latest quarter-end (Mar/Jun/
    Sep/Dec) with quarter-month <= T_month - 3 (e.g. end-Jan -> prior
    Sep; end-Apr -> prior Dec). Implements "quarter-end, >=3 months old".
  - A2: real TIPS yield = FRED DFII10 (10Y TIPS, constant maturity),
    month-end value, forward-filled.
  - A3: momentum discount — D_i = TR_{T-i} / (CPI_T / CPI_{T-i}) /
    1.04^(i/12) for i = 0..11; compare D_0 vs mean(D_0..D_11).
  - A4: Merton divisor uses the constant 0.182 (0.18 in the paper's
    footnote; AS uses 0.182 in the formula) — implemented exactly as
    published: EEY / (2 * 0.182).
  - A5: SPY auto-adjusted closes = dividend-adjusted prices; CPI =
    FRED CPIAUCSL month-end, forward-filled.

ALGORITHM INTUITION:
  A valuation-driven stock/bond split: the excess earnings yield (1/CAPE minus the 10-year TIPS real yield) sets the SPY weight via a Merton rule — EEY/(2×0.182), clamped 0–100%, remainder in TIP. Owns more stocks when equities are cheap relative to bonds.

WHEN IT WORKS:
  Valuation extremes — high equity weights into cheap markets (2009), low weights into expensive ones (1999, 2021); the TIP remainder cushions when stocks are richly priced.

WHEN IT DOESN'T:
  Long stretches where expensive gets more expensive — the rule underweights equities through multi-year momentum runs; CAPE moves slowly so it can't dodge fast crashes.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: Same data notes as eey_valuation. Replication status: verified. Key parameters from source: 2%, 4%.

DRAWDOWN ANATOMY:
  - Episode: 2021-2022: inflation regime surprise
    Cause: regime change (misidentified)
    Mechanism: Models positioned for continued disinflation were wrong-footed by the fastest inflation spike in 40 years. Regime dating in real time lagged the market by months.
    Recovery: After regime reclassification, typically 6-12 months.
    Lesson: Macro-regime models are only as good as their real-time regime identification — which is the hard part. Be skeptical of backtests with clean regime labels; real-time dating is noisy and lagged.
    [observed 2021-2022; lookahead risk in regime dating is well-documented]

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

import os

import numpy as np
import pandas as pd
import yfinance as yf

from algo import Algo
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["SPY", "TIP"],
    "fmp": [],
    "fred": ["CPIAUCSL", "DFII10"],
    "parquet": [],
    "csv": ["shiller_cape_monthly.csv"],
}

# ============================================================
# EEY MODE REGISTRY
# ============================================================
EEY_MODE_REGISTRY = {
    "eey_valuation": {
        "label": "Excess Earnings Yield Dynamic (valuation only)",
        "tickers": {"stocks": "SPY", "tips": "TIP"},
        "with_momentum": False,
        "citation": (
            "Elm Wealth (White & Haghani) via AllocateSmartly: monthly "
            "Merton-rule SPY/TIP split on excess earnings yield "
            "(1/CAPE - 10Y TIPS real yield); valuation only"
        ),
    },
    "eey_momentum": {
        "label": "Excess Earnings Yield Dynamic (with momentum)",
        "tickers": {"stocks": "SPY", "tips": "TIP"},
        "with_momentum": True,
        "citation": (
            "Elm Wealth (White & Haghani) via AllocateSmartly: EEY "
            "Merton-rule SPY/TIP split with +/-2% momentum overlay on "
            "inflation- and risk-premium-discounted 12m SPY closes"
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"ExcessEarningsYieldDynamic": ["eey_valuation", "eey_momentum"]}

SIGMA_STOCK = 0.182  # constant stock volatility in the Merton rule
MOMENTUM_BUMP = 0.02  # +/-2% momentum overlay on the excess earnings yield
RISK_PREMIUM = 0.04  # 4%/yr constant risk premium in the momentum discount


# ============================================================
# EXCESS EARNINGS YIELD DYNAMIC
# ============================================================
class ExcessEarningsYieldDynamic(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def _load_cape_series():
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "shiller_cape_monthly.csv")
        s = pd.read_csv(path, index_col=0, parse_dates=True).iloc[:, 0]
        s.index = pd.to_datetime(s.index)
        return s.sort_index().ffill()

    @staticmethod
    def from_registry(mode: str, cape_series=None, fred_data=None, **kwargs) -> "ExcessEarningsYieldDynamic":
        key = mode.lower()

        if key not in EEY_MODE_REGISTRY:
            raise ValueError(f"Unknown EEY registry mode: {mode}")

        cfg = EEY_MODE_REGISTRY[key].copy()

        if cape_series is None:
            try:
                cape_series = ExcessEarningsYieldDynamic._load_cape_series()
            except Exception as e:
                raise ValueError(f"EEY needs CAPE data: {e}") from e

        if fred_data is None:
            try:
                from data_loader import load_fred_with_fallback

                fred_data = {}
                for sid in ("DFII10", "CPIAUCSL"):
                    s = load_fred_with_fallback(sid)
                    if s is None or s.dropna().empty:
                        raise ValueError(f"FRED {sid} unavailable")
                    fred_data[sid] = s
            except Exception as e:
                raise ValueError(f"EEY needs FRED data: {e}") from e

        return ExcessEarningsYieldDynamic(
            with_momentum=kwargs.pop("with_momentum", cfg["with_momentum"]),
            mode=key,
            config=cfg,
            cape_series=cape_series,
            fred_data=fred_data,
            **kwargs,
        )

    def __init__(
        self, with_momentum=False, mode="eey_valuation", config=None, cape_series=None, fred_data=None, **kwargs
    ):
        super().__init__(min_history_months=13, **kwargs)

        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.stocks = tickers["stocks"]
        self.tips = tickers["tips"]
        self.with_momentum = with_momentum
        self.mode = mode
        self.cape_series = cape_series
        self.fred_data = fred_data or {}

        self.all_assets = [self.stocks, self.tips]
        self.investable = list(self.all_assets)
        self._start_date = None

    # --------------------------------------------------------
    # HELPERS
    # --------------------------------------------------------
    @staticmethod
    def _quarter_end_cape(cape: pd.Series, date: pd.Timestamp) -> float:
        """Latest quarter-end CAPE with quarter-month <= date_month - 3 (A1)."""
        tm = date.month + 12 * date.year
        target = tm - 3
        qm = ((target - 1) % 12) + 1
        qy = (target - qm) // 12
        # latest quarter-end month <= qm
        cand = [m for m in (12, 9, 6, 3) if m <= qm]
        if not cand:
            qy -= 1
            q_end_month_val = 12
        else:
            q_end_month_val = cand[0]
        q_date = pd.Timestamp(qy, q_end_month_val, 1) + pd.offsets.MonthEnd(0)
        # Require the exact quarter-end value to exist (no stale-data reuse
        # past the end of the CAPE file).
        if q_date not in cape.index:
            return np.nan
        return float(cape.loc[q_date])

    def _monthly_inputs(self, prices_daily: pd.DataFrame):
        px = prices_daily[self.all_assets]
        prices_m = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1)

        cape = self.cape_series.sort_index()
        tips_y = self.fred_data["DFII10"].sort_index().resample("ME").last().ffill() / 100.0
        cpi = self.fred_data["CPIAUCSL"].sort_index().resample("ME").last().ffill()

        return prices_m, cape, tips_y, cpi

    def _momentum_adjustment(self, prices_m, cpi, date) -> float:
        """+/-2% momentum overlay (A3). Returns +0.02, -0.02, or nan."""
        try:
            ts = pd.Timestamp(date)
            tr = prices_m[self.stocks].loc[:ts].iloc[-12:]
            cp = cpi.reindex(tr.index).ffill()
            if len(tr) < 12 or cp.isna().any():
                return np.nan
            cpi_t = cp.iloc[-1]
            disc = []
            for i in range(12):
                d = tr.iloc[-(i + 1)] / (cpi_t / cp.iloc[-(i + 1)]) / (1.0 + RISK_PREMIUM) ** (i / 12.0)
                disc.append(d)
            disc = np.array(disc)  # disc[0] = most recent
            return MOMENTUM_BUMP if disc[0] > disc.mean() else -MOMENTUM_BUMP
        except (KeyError, IndexError):
            return np.nan

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.all_assets if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")
        if self.cape_series is None:
            raise ValueError("EEY missing CAPE data")
        for k in ("DFII10", "CPIAUCSL"):
            if k not in self.fred_data or self.fred_data[k] is None:
                raise ValueError(f"EEY missing FRED: {k}")

        prices_m, cape, tips_y, cpi = self._monthly_inputs(prices_daily)
        need = 12 if self.with_momentum else 1
        first_px = prices_m[self.stocks].dropna().index[need - 1]
        # first month with both CAPE-quarter and TIPS yield available
        ok_dates = []
        for date in prices_m.index:
            qv = self._quarter_end_cape(cape, pd.Timestamp(date))
            if pd.isna(qv):
                continue
            ty = tips_y.reindex([pd.Timestamp(date)]).ffill()
            if ty.isna().iloc[0]:
                continue
            ok_dates.append(pd.Timestamp(date))
        if not ok_dates:
            raise ValueError("No month with CAPE + TIPS yield available.")
        return max(pd.Timestamp(first_px), ok_dates[0])

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        prices_m, cape, tips_y, cpi = self._monthly_inputs(prices_daily)

        # Initialize with NaN (not 0.0): missing signals should forward-fill
        # the last valid allocation, not drop to 0% (which creates blank
        # white space in plots). The ffill in run_daily_direct handles this.
        B = pd.DataFrame(np.nan, index=prices_m.index, columns=self.investable)

        for date in prices_m.index:
            ts = pd.Timestamp(date)
            cape_q = self._quarter_end_cape(cape, ts)
            if pd.isna(cape_q) or cape_q <= 0:
                continue
            ty = tips_y.reindex([ts]).ffill()
            if ty.isna().iloc[0]:
                continue
            eey = 1.0 / cape_q - float(ty.iloc[0])

            if self.with_momentum:
                bump = self._momentum_adjustment(prices_m, cpi, date)
                if pd.isna(bump):
                    continue
                eey = eey + bump

            w_stock = float(np.clip(eey / (2.0 * SIGMA_STOCK), 0.0, 1.0))

            row = pd.Series(0.0, index=self.investable)
            row[self.stocks] = w_stock
            row[self.tips] = 1.0 - w_stock
            B.loc[date] = row

        return B

    # --------------------------------------------------------
    # DAILY EXECUTION
    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily: pd.DataFrame, initial_wealth: float = 1.0) -> AlgoResult:

        monthly_weights = self._compute_monthly_weights(prices_daily)

        # Trailing stale-data guard: CAPE file ends 2023-09, so signals stop
        # ~Feb 2024. Do not ffill the last allocation past its holding month.
        sig_nonzero = monthly_weights.sum(axis=1) > 1e-12
        if not sig_nonzero.any():
            raise ValueError("EEY produced no valid monthly signals.")
        last_sig = pd.Timestamp(sig_nonzero[sig_nonzero].index[-1])
        # signal at month-end T applies to month T+1
        valid_end = last_sig + pd.offsets.MonthEnd(1)
        monthly_weights = monthly_weights.loc[:last_sig]

        start_date = self.compute_valid_start_date(prices_daily)
        self._start_date = start_date

        px = prices_daily[self.investable].loc[start_date:valid_end].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)

        combined_index = monthly_weights.index.union(px.index).sort_values()

        B_d = (
            monthly_weights.reindex(combined_index).ffill().reindex(px.index)
        )  # Convention A: B_d[t] holds decision-date weights; the runner applies the single execution lag (2026-10-15, #170)

        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-6)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(f"Daily EEY weights do not sum to 1.0. First bad date: {bad_dates[0]}")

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

    for mode in ("eey_valuation", "eey_momentum"):
        cfg = EEY_MODE_REGISTRY[mode]
        universe = list(cfg["tickers"].values())

        print(f"\n>>> Running: {mode}")
        prices = yf.download(universe, start="2000-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        algo = ExcessEarningsYieldDynamic.from_registry(mode)
        res = algo.run(prices)

        active = res.B.sum(axis=1) > 1e-12
        first_active = active[active].index[0]
        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).loc[first_active:]
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        print(
            f"Window: {equity.index[0].date()} -> {equity.index[-1].date()} | "
            f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
            f"MaxDD: {stats['MaxDD']:.2%} | Vol: {stats['Vol']:.2%}"
        )
        w = res.B.loc[first_active:]
        print(f"Avg SPY weight: {w['SPY'].mean():.1%}")


if __name__ == "__main__":
    main()
