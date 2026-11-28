#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper/site: Lehnert, T., "Range-Based Volatility Timing", Journal of
      Portfolio Management, 2023, doi: 10.3905/jpm.2023.1.569
    - Status: rule-replicated (paywalled paper; rules from the build
      spec: take more equity risk when intraday range-based volatility
      is low, less when high; Parkinson (1980) range estimator;
      scale SPY exposure inversely to trailing 21-day range vol vs its
      252-day median; monthly rebalance).
    - What we implemented: daily Parkinson variance
      sigma^2 = (1/(4*ln2)) * ln(H/L)^2 on SPY daily OHLC from the
      shared OHLC cache; rv21 = trailing 21-trading-day mean of daily
      Parkinson sigma (annualized); med252 = trailing 252-day median of
      rv21; exposure = clip(med252 / rv21, 0.25, 1.5); SPY weight =
      exposure, BIL weight = 1 - exposure (negative BIL = leverage at
      the bill rate when exposure > 1); signal at month-end, held for
      the next month (monthly rebalance).
    - Our deviations:
      [D1] The paper's exact baseline/median window and clip bounds are
           not publicly documented; 21d/252d and the [0.25, 1.5] clip are
           the spec's concrete choices (standard vol-timing horizons).
      [D2] Remainder is BIL (cash earns the bill rate); exposure > 1
           implies borrowing at the bill rate (BIL weight negative).
      [D3] OHLC from data/sgtrend_etf_ohlc.parquet (SPY, 1993->); the
           runner's price panel carries closes only, so the range
           estimator reads the registered OHLC cache via ensure_cache.
    - Validation: no published strategy-level figures available to
      match (paywalled). Measured (1994-03-01 -> 2026-10-14): 11.47%
      CAGR / 0.75 Sharpe / -48.42% MaxDD. Exposure behaves as designed
      (2008Q4: 0.39x, 2017: 1.22x, Mar-2020: 0.29x); clip bounds
      respected; no lookahead (all inputs trailing-only).

ALGORITHM INTUITION:
  Intraday range carries more information per day than close-to-close
  returns (Parkinson 1980: the high-low range is a ~5x more efficient
  volatility estimator). When the market's recent trading ranges are
  narrow relative to their own year-long norm, realized risk is low and
  the strategy leans in (up to 1.5x SPY); when ranges blow out relative
  to norm, it de-risks toward 0.25x. The bet is volatility clustering:
  calm stays calm long enough to harvest, and storms persist long
  enough that cutting exposure first pays.

WHEN IT WORKS:
  Volatility regimes that persist for months: long calm grinds (2017,
  2019) where the strategy runs levered into the drift; prolonged
  stress (2008) where it stays de-risked.

WHEN IT DOESN'T:
  Volatility whipsaws: a one-day range spike (flash crash) slams
  exposure down just before the rebound; slow-burn drawdowns where
  ranges stay narrow while closes bleed (range vol misses drift).
  Leverage in 1.5x months amplifies any gap risk.

PAPER-UNIQUE ITEMS:
  - Range-based (not close-to-close) volatility as the timing signal.
  - Parkinson (1980) estimator: sigma^2 = (1/(4 ln 2)) * ln(H/L)^2.
  - Inverse scaling against the 252-day median (relative, not absolute,
    vol targeting): exposure = median_252 / rv_21.

DRAWDOWN ANATOMY:
  (From this implementation's own backtest, 1994-03 -> 2026-10-13;
  observed, not inferred.)
  - Episode 1: 2000-09-01 -> 2003-03-11: -48.42% (recovered 2006-10-13).
    Cause: tech-bust grind. Mechanism: the strategy entered the unwind
    near max 1.5x exposure (ranges were narrow through 2000); the
    exposure ratcheted down only as realized ranges blew out, so it
    wore the early, steepest part levered. Lesson: vol timing reacts
    to ranges, not to valuations -- it cannot see a bubble popping.
  - Episode 2: 2007-10-09 -> 2009-03-09: -40.47% (recovered 2009-11-16).
    Cause: GFC. Mechanism: same as above -- entered 2007-08 near 1.5x,
    de-risked with a lag as ranges exploded in 2008. The 0.25x floor
    still leaves meaningful equity exposure into a -50% market.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename --
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific: none -- see paper map and full library run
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

from algo import Algo
from data.ensure_cache import ensure_cache
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "SPY"],
    "fmp": [],
    "fred": [],
    "parquet": ["sgtrend_etf_ohlc.parquet"],
    "csv": [],
}

# ============================================================
# TICKER ROLES (per-algorithm; read from config, never literals)
# ============================================================
_TICKERS = {
    "equity": "SPY",  # timed equity leg
    "cash": "BIL",  # remainder / leverage funding leg [D2]
}

RANGEVOL_MODE_REGISTRY = {
    "rangevol_timing": {
        "tickers": _TICKERS,
        "label": "Range-Based Volatility Timing (Lehnert 2023)",
        "rv_window": 21,
        "med_window": 252,
        "lo": 0.25,
        "hi": 1.50,
        "citation": (
            "Lehnert 2023 (JPM, doi 10.3905/jpm.2023.1.569): Parkinson "
            "range estimator; exposure = clip(median_252d / rv_21d, "
            "0.25, 1.5); monthly rebalance"
        ),
    },
}

MODE_REGISTRY = RANGEVOL_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"RangeVolTiming": ["rangevol_timing"]}

_ANN = np.sqrt(252.0)
_LN2_4 = 4.0 * np.log(2.0)


def _load_spy_ohlc(equity=None) -> pd.DataFrame:
    """Equity-leg daily OHLC from the registered cache [D3].

    The ticker comes from the registry 'equity' role (config), never a
    literal; direct callers without config get the registry default.
    """
    if equity is None:
        equity = _TICKERS["equity"]
    path = ensure_cache("sgtrend_etf_ohlc.parquet")
    df = pd.read_parquet(path)
    ohlc = pd.DataFrame(
        {
            "high": df[(equity, "High")].astype(float),
            "low": df[(equity, "Low")].astype(float),
        }
    ).dropna()
    ohlc.index = pd.to_datetime(ohlc.index)
    return ohlc.sort_index()


def _parkinson_sigma(ohlc: pd.DataFrame) -> pd.Series:
    """Daily Parkinson (1980) sigma from high/low (decimal, daily)."""
    hl = np.log(ohlc["high"] / ohlc["low"])
    var = (hl**2) / _LN2_4
    return np.sqrt(var)


class RangeVolTiming(Algo):
    """Inverse range-volatility SPY exposure, monthly rebalanced."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "RangeVolTiming":
        key = mode.lower()
        if key not in RANGEVOL_MODE_REGISTRY:
            raise ValueError(f"Unknown rangevol mode: {mode}")
        cfg = RANGEVOL_MODE_REGISTRY[key].copy()
        return RangeVolTiming(mode=key, config=cfg, **kwargs)

    def __init__(self, mode="rangevol_timing", config=None, **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        self.config = config if config is not None else {}
        t = self.config["tickers"]
        self.spy, self.cash = t["equity"], t["cash"]
        self.investable = [self.spy, self.cash]
        self.rv_window = int(self.config.get("rv_window", 21))
        self.med_window = int(self.config.get("med_window", 252))
        self.lo = float(self.config.get("lo", 0.25))
        self.hi = float(self.config.get("hi", 1.50))

    # --------------------------------------------------------
    # MONTHLY SIGNALS + WEIGHTS
    # --------------------------------------------------------
    def _get_spy_ohlc(self, prices_daily: pd.DataFrame) -> pd.DataFrame:
        """Equity-leg OHLC, preferring the supplied panel.

        If prices_daily carries high/low columns (e.g. a MultiIndex panel
        or <equity>_High/<equity>_Low columns), derive OHLC from it.
        Otherwise fall back to the disk OHLC cache (the runner passes
        close-only panels).
        """
        if isinstance(prices_daily.columns, pd.MultiIndex):
            try:
                ohlc = pd.DataFrame(
                    {
                        "high": prices_daily[(self.spy, "High")].astype(float),
                        "low": prices_daily[(self.spy, "Low")].astype(float),
                    }
                ).dropna()
                if len(ohlc) > 100:
                    ohlc.index = pd.to_datetime(ohlc.index)
                    return ohlc.sort_index()
            except KeyError:
                pass
        for hcol, lcol in [(f"{self.spy}_High", f"{self.spy}_Low"), ("High", "Low")]:
            if hcol in prices_daily.columns and lcol in prices_daily.columns:
                ohlc = pd.DataFrame(
                    {
                        "high": prices_daily[hcol].astype(float),
                        "low": prices_daily[lcol].astype(float),
                    }
                ).dropna()
                if len(ohlc) > 100:
                    ohlc.index = pd.to_datetime(ohlc.index)
                    return ohlc.sort_index()
        return _load_spy_ohlc(self.spy)

    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        # Prefer supplied data for OHLC; fall back to disk cache.
        # The runner passes close-only panels, so the disk cache is the
        # normal path — but an OHLC-capable caller can supply high/low.
        ohlc = self._get_spy_ohlc(prices_daily)
        # trading-day month-ends of the OHLC calendar
        valid = ohlc.notna().all(axis=1)
        me = ohlc[valid].groupby(ohlc[valid].index.to_period("M")).tail(1).index
        if me[-1] != me[-1].to_period("M").to_timestamp("M"):
            me = me[:-1]

        sig_d = _parkinson_sigma(ohlc)  # trailing-only
        rv21 = sig_d.rolling(self.rv_window).mean() * _ANN  # annualized
        med252 = rv21.rolling(self.med_window).median()
        exposure = (med252 / rv21).clip(self.lo, self.hi)
        self._exposure_daily = exposure

        exp_m = exposure.reindex(me).ffill()  # signal known at close t
        W = pd.DataFrame(0.0, index=me, columns=self.investable)
        W[self.spy] = exp_m
        W[self.cash] = 1.0 - exp_m

        ok = exp_m.notna()
        W = W.loc[ok]  # no pre-history emission (warmup)
        self._exposure_m = exp_m.loc[ok]

        sums = W.sum(axis=1)
        if not np.allclose(sums.values, 1.0, atol=1e-10):
            bad = W.index[~np.isclose(sums.values, 1.0, atol=1e-10)][0]
            raise RuntimeError(f"RangeVolTiming weights do not sum to 1.0 at {bad}")
        return W

    def compute_valid_start_date(self, prices_daily: pd.DataFrame):
        return self._exposure_m.index[0].normalize() + pd.Timedelta(days=1)

    # --------------------------------------------------------
    # DAILY EXECUTION (Convention A: runner applies B.shift(1))
    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily, initial_wealth=1.0) -> AlgoResult:
        if prices_daily is None:
            monthly_weights = self._compute_monthly_weights(prices_daily)
        else:
            monthly_weights = self._compute_monthly_weights(prices_daily)
        start_date = self.compute_valid_start_date(prices_daily)
        self._start_date = start_date
        px = prices_daily[self.investable].loc[start_date:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        combined = monthly_weights.index.union(px.index).sort_values()
        B_d = monthly_weights.reindex(combined).ffill().reindex(px.index).fillna(0.0).reindex(columns=self.investable)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_daily_direct(S)


# ============================================================
# MAIN -- smoke test + rule-conformance checks
# ============================================================
from taa_common.metrics import stats_from_weights_6414771 as _stats_from_weights


def main():
    import warnings

    warnings.filterwarnings("ignore")
    from data_loader import load_prices_with_fallback

    tickers = sorted(set(_TICKERS.values()))
    print(f"Loading prices {tickers} ...")
    prices = load_prices_with_fallback(tickers)
    print(f"  {prices.index.min().date()} -> {prices.index.max().date()}")

    algo = RangeVolTiming.from_registry("rangevol_timing")
    res = algo.run(prices)
    s, eq, _ = _stats_from_weights(res.B, res.X)
    start = res.B[res.B.sum(axis=1).abs() > 1e-12].index[0]
    print(f"\n>>> rangevol_timing  {start.date()} -> {eq.index[-1].date()}")
    for k in ("CAGR", "Sharpe", "MaxDD"):
        print(f"    {k}: {s[k]}")

    # rule-conformance: exposure low in 2008-10, high in calm 2017
    exp = algo._exposure_m
    e2008 = exp.loc["2008-10":"2008-12"].mean()
    e2017 = exp.loc["2017-01":"2017-12"].mean()
    e2020 = exp.loc["2020-03":"2020-04"].mean()
    print(f"    mean exposure 2008Q4: {e2008:.2f}, 2017: {e2017:.2f}, 2020-03/04: {e2020:.2f}")
    assert e2008 < 0.75, "exposure must de-risk in 2008"
    assert e2017 > 1.0, "exposure must lever up in calm 2017"
    assert e2020 < 0.75, "exposure must de-risk in Mar-2020"
    assert exp.between(0.25 - 1e-9, 1.5 + 1e-9).all(), "clip bounds violated"
    # weights sum to 1 on active days
    sums = res.B.sum(axis=1)
    active = sums.abs() > 1e-12
    assert np.allclose(sums.loc[active].values, 1.0, atol=1e-10)
    print("    rule checks passed.")


if __name__ == "__main__":
    main()
