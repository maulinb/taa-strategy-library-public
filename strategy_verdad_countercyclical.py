#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper/site: Verdad Capital (Dan Rasmussen et al.), "Designing a
    Countercyclical Strategy," Verdad Capital research archive, 2021.
  - URL: https://verdadcap.com/archive/designing-a-countercyclical-strategy
  - Status: labeled reconstruction (Verdad publishes the framework and
    indicator logic; exact portfolio weights per sleeve are our
    implementation of their described sub-portfolios).
  - What we implemented: Verdad's two-stage business-cycle tree. Stage 1:
    HY credit spread (FRED BAMLH0A0HYM2) vs trailing 10-year median --
    wide spread (risk-off sentiment) -> overweight risky assets
    counter-cyclically (small value + broad equities). Stage 2 (spread
    tight): yield-curve slope (DGS10 - DGS1) vs trailing 10-year median --
    flat curve (below median, rising inflation) -> commodities/gold;
    steep curve (above median, falling inflation) -> investment-grade
    fixed income. Plus Verdad's 200-day trend overlay: any risky sleeve
    whose price sits below its 200-day SMA for 5 consecutive days is
    rotated into 10Y Treasuries (IEF proxy).
  - Our deviations: Verdad's original uses their own small-value
    composites; we use VBR (small-cap value ETF) + SPY. Inflation sleeve:
    GLD + DBC. Slowdown sleeve: IEF + LQD. Weights within sleeves are
    equal-weight (our spec; Verdad does not publish exact sleeve weights).
  - Validation: not yet validated vs Verdad's published figures (their
    1970-2020 backtest uses data predating our ETF universe).
  - [Nov 11, 2026 fix] fred_cache.csv is a DAILY panel since the Nov 10
    rebuild: monthly FRED series are sparse on it (values only on the 1st
    of each month). _load_fred_panel() drops to the valid monthly
    observations before the 120-month trailing medians; without this the
    medians are all-NaN ("No valid FRED median history") and both modes
    omit from the run, as in the Nov 10 full-library run. The drop is a
    no-op on a monthly cache.

ALGORITHM INTUITION:
  The bet: credit spreads are a fear gauge, and fear is a buying signal.
  When HY spreads blow out past their 10-year median, markets are pricing
  distress -- that is historically when risky assets are cheapest, so the
  strategy loads up on equities counter-cyclically (buy when others are
  fearful). When spreads are tight (complacency), the strategy asks a
  second question: what is inflation doing? A flat curve (below its own
  10-year median) means the bond market expects rising inflation / a
  policy mistake -- own real assets (gold, commodities). A steep curve
  means falling inflation expectations -- own duration (bonds). The
  200-day overlay is a circuit breaker: even in a "growth" regime, if a
  risky sleeve is in a confirmed downtrend (5 straight days below its
  200-day average), cut it and hide in Treasuries.

WHEN IT WORKS / WHEN IT DOESN'T:
  - Works: regime transitions it was designed for -- 2008 (wide spreads
    -> loaded equities into the recovery), inflation shocks where
    commodities/gold carry the portfolio while bonds suffer (2021-2022),
    slowdown phases where duration rallies.
  - Doesn't: whipsaw regimes where spreads oscillate around the median
    (frequent growth<->slowdown flips); the 200-day overlay lags sharp
    V-recoveries (sells the dip, buys back higher); prolonged periods
    where spreads stay wide but equities keep falling (2008 early months
    -- the counter-cyclical load is early by design).

PAPER-UNIQUE ITEMS:
  - Two-stage tree (spread THEN slope) vs single-indicator regime models;
    most library regime strategies use one signal (VIX, MA, or spread
    alone).
  - The spread signal is INVERTED vs conventional risk models: wide
    spread = buy risk (counter-cyclical), not sell. This is the paper's
    signature and the opposite of e.g. credit-gated short systems.
  - 10-year trailing medians (not means) for both indicators -- robust
    to the 2008/2020 spread spikes.
  - 5-consecutive-day confirmation on the 200-day overlay (not a single
    cross) to avoid whipsaw.
  - FRED series carry a 1-month publication lag in our implementation
    (signal for calendar month M uses FRED values labeled M-1).

DRAWDOWN ANATOMY (all observed from our 2006-2026 backtest, runner panel):
  1. 2022 rate shock: peak 2022-06-10, trough 2023-03-13 (-20.96%),
     recovered 2024-04-03. Cause: relentless Fed hiking crushed both the
     slowdown sleeve (IEF/LQD) and the 200-day overlay's IEF fallback --
     the "safe" asset wasn't safe. The inflation sleeve (GLD flat, DBC
     strong early then fading) couldn't offset. Mechanism: the tree
     correctly read the regime, but every defensive parking spot bled.
     Lesson: the overlay's Treasury fallback assumes bonds hedge equity
     risk; in a joint stock/bond selloff it just concentrates rate risk.
  2. GFC 2008-2009: intra-window max -12.43% (trough 2009-07-10), but
     +28.7% total over 2008-2009. Cause/mechanism: the tree flashed GROWTH
     (wide spreads = buy fear) through late 2008, but the 200-day overlay
     refused the falling knife -- sleeves sat in Treasuries through the
     crash, then the counter-cyclical equity load participated in the 2009
     recovery. Lesson: the overlay is what makes the counter-cyclical bet
     survivable; without it (nooverlay mode) the same signal lost -53.9%
     peak-to-trough into March 2009.
  3. COVID Feb-Mar 2020: -8.5% (peak 2020-03-09, trough 2020-03-19),
     recovered by June 2020. Cause: the
     200-day/5-day overlay cut equity sleeves within days of the break;
     the tree was in SLOWDOWN (bonds) into the crash anyway. Lesson:
     fast overlay + bond-heavy regime = the design working as intended.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (verdad rows).
  - Full library run: data/final_summary_report.csv
    (VerdadCountercyclical modes).
  - Validation (full-library run Nov 11 2026, 1731 runs, 0 omitted;
    2006-11-30 -> 2026-11-10, weekday panel -- the runner trial matched
    exactly):
    verdad_countercyclical 10.51% CAGR / 0.95 Sharpe / -20.96% MaxDD;
    verdad_nooverlay 11.20% / 0.64 / -53.88%. The overlay costs ~0.7pp
    CAGR for ~33pp less drawdown -- the intended trade. Runner numbers
    are the authority: the earlier standalone smoke (9.13%/0.91/-24.06%
    and 11.18%/0.71/-53.88% through 2026-10-13) ran on the raw panel
    including weekend rows, so its 200-row SMA covered ~143 trading days
    instead of 200; the runner strips weekends first.
  - Run `python strategy_verdad_countercyclical.py` for per-mode stats.

MAINTENANCE NOTE FOR AI AGENTS:
  If you modify this strategy's logic, thresholds, universe, rebalance
  rules, or data sources, you MUST update the documentation sections
  above to match. Specifically:
  - Logic/threshold change -> update ALGORITHM INTUITION and PAPER-UNIQUE ITEMS
  - New validation run -> update WHERE TO FIND RESULTS with new file paths
  - New drawdown episode observed -> append to DRAWDOWN ANATOMY
  - Regime behavior changed -> update WHEN IT WORKS / WHEN IT DOESN'T
  If a section would become wrong, mark it "needs review" rather than
  leaving stale claims.
"""

import os

import numpy as np
import pandas as pd

from algo import Algo
from data.ensure_cache import ensure_cache
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["DBC", "GLD", "IEF", "LQD", "SPY", "VBR"],
    "fmp": [],
    "fred": ["BAMLH0A0HYM2", "DGS1", "DGS10"],
    "parquet": [],
    "csv": ["fred_cache.csv"],
}


HERE = os.path.dirname(os.path.abspath(__file__))

# ============================================================
# VERDAD MODE REGISTRY
# ============================================================
VERDAD_MODE_REGISTRY = {
    "verdad_countercyclical": {
        "label": "Verdad Countercyclical: HY-spread / yield-curve regime tree + 200d overlay",
        "variant": "full",
        "tickers": {
            "growth": ["VBR", "SPY"],
            "inflation": ["GLD", "DBC"],
            "slowdown": ["IEF", "LQD"],
            "fallback": "IEF",
        },
        "citation": (
            "Verdad Capital (2021), 'Designing a Countercyclical Strategy': "
            "wide HY spread vs 10y median -> small value + equities; "
            "tight spread + flat curve -> commodities/gold; "
            "tight spread + steep curve -> IG bonds; "
            "200d/5-day overlay rotates weak sleeves to IEF."
        ),
    },
    "verdad_nooverlay": {
        "label": "Verdad Countercyclical without 200-day trend overlay",
        "variant": "nooverlay",
        "tickers": {
            "growth": ["VBR", "SPY"],
            "inflation": ["GLD", "DBC"],
            "slowdown": ["IEF", "LQD"],
            "fallback": "IEF",
        },
        "citation": ("Verdad Capital (2021): regime tree only (HY spread -> slope), no 200-day/5-day circuit breaker."),
    },
}
MODE_REGISTRY = {
    "verdad_countercyclical": VERDAD_MODE_REGISTRY["verdad_countercyclical"],
    "verdad_nooverlay": VERDAD_MODE_REGISTRY["verdad_nooverlay"],
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"VerdadCountercyclical": ["verdad_countercyclical", "verdad_nooverlay"]}


# Sleeve definitions (all liquid US ETFs)
GROWTH = ["VBR", "SPY"]  # small value + broad equity (counter-cyclical load)
INFLATION = ["GLD", "DBC"]  # gold + broad commodities
SLOWDOWN = ["IEF", "LQD"]  # intermediate Treasuries + IG corporates
RISKY = GROWTH + INFLATION  # sleeves subject to the 200d overlay
FALLBACK = "IEF"  # overlay destination (10Y Treasury proxy)
ALL_TICKERS = sorted(set(GROWTH + INFLATION + SLOWDOWN))

MEDIAN_WINDOW_M = 120  # 10-year trailing median
OVERLAY_LOOKBACK_D = 200  # 200-day SMA
OVERLAY_CONFIRM_D = 5  # 5 consecutive days below


# ============================================================
# FRED PANEL
# ============================================================
def _load_fred_panel():
    """HY spread and yield-curve slope, monthly, with 1-month pub lag.

    Returns DataFrame indexed by month-start with columns:
      spread      - BAMLH0A0HYM2 (HY OAS)
      spread_med  - trailing 120m median of spread
      slope       - DGS10 - DGS1
      slope_med   - trailing 120m median of slope
    All values are shifted one month so the row labeled M contains data
    knowable at the end of calendar month M (FRED publication lag).
    """
    fred = pd.read_csv(ensure_cache("fred_cache.csv"), index_col=0, parse_dates=True)
    fred.index = pd.to_datetime(fred.index)
    fred = fred.sort_index()
    # [Nov 11, 2026 fix] fred_cache.csv is a DAILY panel since the Nov 10
    # rebuild: monthly FRED series are sparse on it (values only on the 1st
    # of each month, NaN elsewhere). The 120-month trailing medians below
    # are MONTHLY statistics, so drop to the valid monthly observations
    # first -- a 120-observation rolling window on the daily grid never
    # sees 120 valid values and the medians come out all-NaN, which raised
    # "No valid FRED median history" and omitted both modes from the Nov 10
    # full-library run. dropna() restores the original monthly series
    # (month-start labels, no duplicate months in the current file); the
    # dedupe guard is belt-and-braces for any future rebuild that lands
    # two values in one month. The drop is a no-op on a monthly cache, so
    # this is robust to a future monthly rebuild of fred_cache.csv.
    spread = fred["BAMLH0A0HYM2"].astype(float).dropna()
    spread = spread[~spread.index.to_period("M").duplicated(keep="last")]
    dgs10 = fred["DGS10"].astype(float).dropna()
    dgs10 = dgs10[~dgs10.index.to_period("M").duplicated(keep="last")]
    dgs1 = fred["DGS1"].astype(float).dropna()
    dgs1 = dgs1[~dgs1.index.to_period("M").duplicated(keep="last")]
    slope = dgs10 - dgs1
    panel = pd.DataFrame(
        {
            "spread": spread,
            "spread_med": spread.rolling(MEDIAN_WINDOW_M, min_periods=MEDIAN_WINDOW_M).median(),
            "slope": slope,
            "slope_med": slope.rolling(MEDIAN_WINDOW_M, min_periods=MEDIAN_WINDOW_M).median(),
        }
    )
    # NOTE: no shift here -- the 1-month publication lag is applied at
    # lookup time in _regime_for_month (signal month M reads label M-1).
    return panel


# ============================================================
# VERDAD COUNTERCYCLICAL
# ============================================================
class VerdadCountercyclical(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "VerdadCountercyclical":
        key = mode.lower()
        if key not in VERDAD_MODE_REGISTRY:
            raise ValueError(f"Unknown Verdad registry mode: {mode}")
        cfg = VERDAD_MODE_REGISTRY[key].copy()
        return VerdadCountercyclical(
            variant=kwargs.pop("variant", cfg["variant"]),
            tickers=kwargs.pop("tickers", cfg["tickers"]),
            mode=key,
            **kwargs,
        )

    def __init__(self, variant="full", mode="verdad_countercyclical", tickers=None, **kwargs):
        super().__init__(min_history_months=MEDIAN_WINDOW_M + 2, **kwargs)
        if variant not in ("full", "nooverlay"):
            raise ValueError(f"Unknown Verdad variant: {variant}")
        self.variant = variant
        self.mode = mode
        t = dict(tickers) if tickers is not None else dict(VERDAD_MODE_REGISTRY[mode]["tickers"])
        self.tickers = t
        self.growth = list(t["growth"])
        self.inflation = list(t["inflation"])
        self.slowdown = list(t["slowdown"])
        self.fallback = t["fallback"]
        self.risky = self.growth + self.inflation
        self.investable = sorted(set(self.growth + self.inflation + self.slowdown))
        self._fred = None

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.investable if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")
        # need 120m of FRED medians + full ETF history
        fred = self._get_fred()
        fred_ok = fred["spread_med"].dropna()
        if fred_ok.empty:
            raise ValueError("No valid FRED median history")
        first_regime_month = fred_ok.index[0].to_period("M").to_timestamp("M")
        prices_m = prices_daily[self.investable].groupby(prices_daily.index.to_period("M")).tail(1)
        etf_start = prices_m.dropna().index[0]
        start = max(first_regime_month, etf_start)
        return start

    def _get_fred(self):
        if self._fred is None:
            self._fred = _load_fred_panel()
        return self._fred

    # --------------------------------------------------------
    # MONTHLY REGIME WEIGHTS
    # --------------------------------------------------------
    def _regime_for_month(self, month_per, fred):
        """Return 'growth' | 'inflation' | 'slowdown' for a calendar month.

        1-month FRED publication lag: the signal for calendar month M
        reads FRED values labeled M-1 (all published before month M ends).
        The trailing 120m medians likewise use data through M-1 only.
        """
        # Period-based lookup (2026-11-17): since fred_cache moved to a
        # trading-day grid, panel rows are stamped on each month's first
        # trading day, so the old exact month-start label lookup missed
        # every month whose 1st is not a trading day (regime silently
        # None). Selecting the row whose Period is M-1 selects the same
        # row under the old month-start stamps and the new grid alike.
        rows = fred[fred.index.to_period("M") == (month_per - 1)]
        if rows.empty:
            return None
        row = rows.iloc[-1]
        if row[["spread", "spread_med", "slope", "slope_med"]].isna().any():
            return None
        # Stage 1: HY spread vs 10y median (wide = counter-cyclical buy)
        if row["spread"] > row["spread_med"]:
            return "growth"
        # Stage 2: slope vs 10y median (flat = inflation, steep = slowdown)
        if row["slope"] < row["slope_med"]:
            return "inflation"
        return "slowdown"

    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        fred = self._get_fred()
        prices_m = prices_daily[self.investable].groupby(prices_daily.index.to_period("M")).tail(1)

        B = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)
        for date in prices_m.index:
            month_per = date.to_period("M")
            regime = self._regime_for_month(month_per, fred)
            row = pd.Series(0.0, index=self.investable)
            if regime == "growth":
                row[self.growth] = 0.5
            elif regime == "inflation":
                row[self.inflation] = 0.5
            elif regime == "slowdown":
                row[self.slowdown] = 0.5
            else:
                # pre-signal: park in fallback (stripped by run() anyway)
                row[self.fallback] = 1.0
            B.loc[date] = row

        weight_sums = B.sum(axis=1)
        nonzero = weight_sums > 1e-12
        bad = nonzero & ~np.isclose(weight_sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"Monthly Verdad weights do not sum to 1.0. First bad date: {B.index[bad][0]}")
        return B

    # --------------------------------------------------------
    # DAILY EXECUTION (Convention A: decision-date weights)
    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily: pd.DataFrame, initial_wealth: float = 1.0) -> AlgoResult:
        monthly_weights = self._compute_monthly_weights(prices_daily)
        start_date = self.compute_valid_start_date(prices_daily)

        px = prices_daily[self.investable].loc[start_date:].sort_index()
        X_d = px.pct_change().add(1.0).fillna(1.0)

        combined_index = monthly_weights.index.union(px.index).sort_values()
        B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)
        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        # ---- 200-day / 5-day trend overlay (full variant only) ----
        if self.variant == "full":
            sma = px.rolling(OVERLAY_LOOKBACK_D, min_periods=OVERLAY_LOOKBACK_D).mean()
            below = px[self.risky] < sma[self.risky]
            # 5 consecutive closes below the 200d SMA
            trigger = below.rolling(OVERLAY_CONFIRM_D, min_periods=OVERLAY_CONFIRM_D).sum() == OVERLAY_CONFIRM_D
            trigger = trigger.reindex(B_d.index).fillna(False)
            for t in self.risky:
                move = B_d[t].where(trigger[t], 0.0)
                if move.abs().sum() > 0:
                    B_d[t] = B_d[t] - move
                    B_d[self.fallback] = B_d[self.fallback] + move

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad.any():
                raise RuntimeError(
                    f"Daily Verdad weights do not sum to 1.0. First bad date: {daily_sums.loc[active].index[bad][0]}"
                )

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
    import yfinance as yf

    from utils_plotting import compute_stats

    for mode in VERDAD_MODE_REGISTRY:
        algo = VerdadCountercyclical.from_registry(mode)
        print(f"\n>>> Running: {mode}")
        prices = yf.download(algo.investable, start="2004-01-01", auto_adjust=True, progress=False)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        res = algo.run(prices)
        active = res.B.sum(axis=1) > 1e-12
        first_active = active[active].index[0]
        # Convention A: runner applies B.shift(1); mirror it here
        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).loc[first_active:]
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        print(
            f"Window: {equity.index[0].date()} -> {equity.index[-1].date()} | "
            f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
            f"MaxDD: {stats['MaxDD']:.2%}"
        )


if __name__ == "__main__":
    main()
