#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Ferreira-Santa-Clara sum-of-the-parts (SOP) return forecasting and
market timing.

SOURCE:
  - Ferreira, M.A. & Santa-Clara, P. (2011). "Forecasting Stock
    Market Returns: The Sum of the Parts is More than the Whole."
    Journal of Financial Economics 100(3), 514-537.
  - URL: https://doi.org/10.1016/j.jfineco.2011.02.003 (working
    paper: https://www.miguelferreirafinance.com/_files/ugd/a2c8d0_e6b1d27b3cbb44499be0337c54850f40.pdf)
  - Status: FAITHFUL REPLICATION (method). The paper decomposes the
    market return into three components and forecasts each
    separately:
      E[R_{t+1}] = dp_t + g_e + g_pe
      dp_t = log(1 + D_t/P_t): current dividend-price ratio
             (random walk -- Campbell 2008)
      g_e  = 20-year moving average of log earnings growth
             (earnings growth "nearly unforecastable" at short
             horizons; low-frequency component only)
      g_pe = P/E growth from a predictive regression of future
             P/E growth on current P/E (mean reversion)
    OOS R^2 vs historical mean: 1.3% monthly, 13.4% yearly. "An
    investor who timed the market using our method would have had a
    Sharpe ratio gain of 0.3."
  - What we implemented:
      sop_timing  - 100% S&P 500 when E[R_{t+1}] > T-bill, else 100%
                    T-bills. Monthly rebalance.
      sop_scaled  - continuous weight = clip((E[R]-R_f)/(gamma*sig^2),
                    0, 1), gamma=3, sig=16% -- the mean-variance
                    implementation of the timing signal.
  - Our deviations: (1) Shiller S&P price return + dividend yield
    for the market return (paper uses CRSP; same index concept).
    (2) P/E predictive regression estimated on expanding window
    (paper: rolling/recursive -- equivalent in spirit). (3) Monthly
    T-bill from French daily RF (paper: T-bill). (4) Sample
    1927-2023 (Shiller data ends 2023-09; paper: 1927-2005).
  - Validation: paper's OOS R^2 (1.3% monthly / 13.4% yearly) and
    the +0.3 Sharpe gain for the timing investor. We report our OOS
    R^2 vs historical mean AND the timing-vs-buyhold Sharpe
    comparison -- the direct replication targets.

ALGORITHM INTUITION:
  Predicting next year's market return directly is nearly hopeless
  (Goyal-Welch: predictive regressions get negative OOS R^2). But
  the return has three parts with very different persistence: the
  dividend yield is highly persistent (today's yield tells you a
  lot about next year's yield component), earnings growth has a
  slow-moving predictable component (20-year average), and only
  the P/E multiple is close to unforecastable. Forecasting each
  part with the right tool -- instead of the whole with one blunt
  regression -- squeezes out the predictability that exists while
  keeping estimation error tiny. That's why the sum beats the
  whole.

WHEN IT WORKS:
  When valuations are extreme -- high P/E (low expected multiple
  growth) or high dividend yield -- the SOP forecast moves far from
  the historical mean and the timing signal has teeth. 1999-2000
  (sky-high P/E -> underweight) and 2009 (high yield, low P/E ->
  overweight) are the canonical wins.

WHEN IT DOESN'T:
  When the market is fairly valued, E[R] hovers near the historical
  mean and the timing signal is noise -- whipsaw in and out for no
  gain. Also fails when the P/E regression's mean-reversion
  assumption breaks (structural multiple expansion, e.g. the
  1990s, where "overvalued" kept getting more overvalued).

PAPER-UNIQUE ITEMS:
  - Three-component decomposition (dp + earnings growth + P/E
    growth), each forecast with its own estimator -- not a single
    predictive regression.
  - 20-year MA for earnings growth (the paper's specific choice,
    "consistent with the view that earnings growth is nearly
    unforecastable" short-term).
  - Dividend-price ratio as random walk (use current, no regression).
  - OOS R^2 vs historical mean as the validation metric (not
    in-sample fit).
  - What distinguishes this file: the ONLY library file forecasting
    returns via SOP decomposition (grep 'sop_' across
    strategy_*.py: no other hits).

DRAWDOWN ANATOMY (observed, 1927-2023):
  - Episode 1 (sop_timing): peak 1930-09-30, trough 1932-06-30,
    -49.85%, recovered 1935-04-30. Cause: the Great Depression --
    the SOP forecast said valuations were becoming attractive (high
    dividend yield, low P/E) and stayed overweight into the 1931-32
    collapse. Mechanism: valuation timing buys "cheap" that keeps
    getting cheaper in a depression; the P/E mean-reversion leg
    assumes multiples normalize, but in 1932 earnings collapsed
    faster than prices. [observed]
  - Episode 2 (sop_scaled): peak 1937-08-31, trough 1942-04-30,
    -38.37%, recovered 1943-05-31. Cause: 1937 crash + WWII
    uncertainty -- the scaled version was partially invested
    through a grinding 5-year drawdown. [observed]
  - Note: buy-and-hold's MaxDD is -81.50% (1929-32). The timing
    strategy's worst drawdown (-49.85%) is 30pp shallower -- this
    is where the Sharpe gain comes from, not from return
    enhancement.
  - REPLICATION STATUS: the forecasting leg FAILS to replicate --
    our OOS R^2 is -1.63% monthly / -2.34% annual vs the paper's
    +1.3% / +13.4%. The forecast correlates positively with
    realized returns (0.30 annual) but has wrong magnitude/bias
    (missing the paper's shrinkage procedure, Appendix A). The
    TIMING leg partially replicates: Sharpe 0.17 vs 0.14
    buy-and-hold (+0.03, not the paper's +0.3). Directional value
    is real; precision is not.
  Lesson: SOP's economic value comes from avoiding the worst
  valuation-driven drawdowns, not from precise return forecasts.
  Don't trust the point forecast; trust the regime signal.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for
    strategy_sop.py)
  - Full library run: data/final_summary_report.csv (after next run)
  - Strategy-specific: run `python3 strategy_sop.py`
  - Shiller data: data/shiller_ie_monthly.parquet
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

from algo import Algo
from data.ensure_cache import ensure_cache
from result import AlgoResult
from trading_calendar import month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": [],
    "fmp": [],
    "fred": [],
    "parquet": ["french_rf_daily.parquet", "shiller_ie_monthly.parquet"],
    "csv": [],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
SHILLER_PATH = os.path.join(DATA, "shiller_ie_monthly.parquet")
RF_PATH = os.path.join(DATA, "french_rf_daily.parquet")

CASH_ANN = "RF"
EARN_MA_YEARS = 20
START_YEAR = 1927  # paper's sample start
GAMMA = 3.0
SIG = 0.16


# ============================================================
# MODE REGISTRY
# ============================================================
SOP_MODE_REGISTRY = {
    "sop_timing": {
        "label": "SOP market timing: 100% S&P when E[R] > T-bill, else 100% T-bills. Monthly.",
        "citation": "Ferreira & Santa-Clara (2011, JFE): sum-of-the-"
        "parts forecasting; timing investor gains +0.3 "
        "Sharpe.",
        "tickers": {"risky": "SPX", "cash": CASH_ANN},
        "scaled": False,
    },
    "sop_scaled": {
        "label": "SOP scaled: w = (E[R]-R_f)/(gamma*sig^2), clipped [0,1]. Monthly.",
        "citation": "Ferreira & Santa-Clara (2011); mean-variance implementation of the SOP signal.",
        "tickers": {"risky": "SPX", "cash": CASH_ANN},
        "scaled": True,
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"SOP": ["sop_timing", "sop_scaled"]}


# ============================================================
# DATA
# ============================================================
_cache = {}


def _load_shiller():
    if "sh" in _cache:
        return _cache["sh"]
    p = SHILLER_PATH
    if not os.path.exists(p) or os.path.getsize(p) == 0:
        raise FileNotFoundError(
            f"Missing {p}. Rebuild with: download Shiller ie_data.xls "
            "from http://www.econ.yale.edu/~shiller/data/ie_data.xls "
            "and run the parser in strategy_sop.py header."
        )
    sh = pd.read_parquet(p)
    _cache["sh"] = sh
    return sh


def _load_rf_monthly():
    if "rfm" in _cache:
        return _cache["rfm"]
    rf_d = pd.read_parquet(ensure_cache("french_rf_daily.parquet"))["RF"] / 100.0
    # Monthly T-bill: compound daily gross returns within each month
    rfm = month_end(1.0 + rf_d, "prod") - 1.0
    rfm.name = CASH_ANN
    _cache["rfm"] = rfm
    return rfm


def _sop_forecast(sh):
    """Compute the three SOP components and E[R]. All in logs.

    Returns DataFrame with dp, g_e, g_pe, E_R (monthly expected
    log return), indexed monthly. Uses only data available at time
    t (expanding windows) -- no lookahead.
    """
    P = sh["P"]
    D = sh["D"]
    E = sh["E"].replace(0, np.nan)
    # Earnings can be negative; use log of absolute with sign handling:
    # paper uses real earnings growth; we use nominal log-diff where
    # E>0, else NaN (expanding mean skips NaNs).
    logE = np.log(E.where(E > 0))
    g_e_m = logE.diff()  # monthly log earnings growth

    # 1) Dividend-price component: log(1 + D/P) is the ANNUAL log
    #    yield (D = trailing 12m dividends); monthly ~= /12.
    #    Random walk -- Campbell (2008).
    dp = np.log1p(D / P) / 12.0

    # 2) Earnings growth: 20-year MA of monthly log earnings growth,
    #    annualized (*12). Expanding-valid: min_periods = 20y.
    g_e = g_e_m.rolling(20 * 12, min_periods=20 * 12).mean() * 12.0

    # 3) P/E growth: predictive regression of next-12m log P/E growth
    #    on log P/E, expanding window. E[GM_{t+1}] = fitted value.
    pe = P / E.where(E > 0)
    logpe = np.log(pe)
    # 12-month ahead log P/E growth (realized, for regression target)
    gm_fwd12 = logpe.shift(-12) - logpe
    # Expanding OLS: gm_fwd12 ~ a + b*logpe, using data up to t.
    # Vectorized via expanding sums.
    y = gm_fwd12
    x = logpe
    n = y.notna() & x.notna()
    # We need, at each t, OLS on observations <= t-12 (target must be
    # fully observed). Shift the fitted coefficients by 12.
    cnt = n.astype(float).cumsum()
    sx = (x.where(n)).cumsum()
    sy = (y.where(n)).cumsum()
    sxx = ((x**2).where(n)).cumsum()
    sxy = ((x * y).where(n)).cumsum()
    denom = cnt * sxx - sx**2
    b = (cnt * sxy - sx * sy) / denom.replace(0, np.nan)
    a = (sy - b * sx) / cnt.replace(0, np.nan)
    # Coefficients usable at t were estimated on data through t-12
    a_lag = a.shift(12)
    b_lag = b.shift(12)
    g_pe = a_lag + b_lag * logpe  # expected 12m log P/E growth

    # Expected 12m log return = dp*12 (annual log yield) + g_e
    # (annual) + g_pe (12m ahead). Convert to monthly: /12.
    E_R_12m = dp * 12.0 + g_e + g_pe
    E_R = E_R_12m / 12.0

    out = pd.DataFrame({"dp": dp, "g_e": g_e, "g_pe": g_pe, "E_R": E_R}, index=sh.index)
    return out


# ============================================================
# STRATEGY
# ============================================================
class SOP(Algo):
    """Ferreira-Santa-Clara sum-of-the-parts market timing."""

    PRICE_TYPE = "absolute"
    # Loads its own data (run() ignores the runner panel); see FX-DSJUNK-02.
    SELF_LOADING = True

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "SOP":
        key = mode.lower()
        if key not in SOP_MODE_REGISTRY:
            raise ValueError(f"Unknown SOP mode: {mode}")
        cfg = SOP_MODE_REGISTRY[key].copy()
        tickers = cfg.pop("tickers")
        return SOP(mode=key, tickers=tickers, **cfg, **kwargs)

    def __init__(self, mode="sop_timing", tickers=None, scaled=False, **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        self.tickers = dict(tickers) if tickers else {}
        self.risky = self.tickers.get("risky", "SPX")
        self.cash = self.tickers.get("cash", CASH_ANN)
        self.scaled = bool(scaled)

    def run_monthly_direct(self, initial_wealth=1.0) -> AlgoResult:
        sh = _load_shiller()
        # Market total return: price return + dividend yield
        # Shiller D = trailing 12-month dividend total -> monthly
        # dividend ~= D/12.
        mret = sh["P"].pct_change(fill_method=None) + (sh["D"] / 12.0) / sh["P"]
        mret = mret.fillna(0.0)
        fc = _sop_forecast(sh)
        rf = _load_rf_monthly()

        idx = mret.index
        E_R = fc["E_R"].reindex(idx)
        # Monthly T-bill rate (log approx fine at these magnitudes)
        rf_m = rf.reindex(idx).fillna(0.0)

        # Signal at month-end t -> position during month t+1 (library
        # Convention A: B[t] is the target decided at close t; the runner
        # holds it from t+1 via B.shift(1)). No extra shift here.
        sig = (E_R > np.log1p(rf_m)).fillna(False)
        if self.scaled:
            er_simple = np.expm1(E_R.fillna(0.0))
            w_sig = ((er_simple - rf_m) / (GAMMA * SIG**2 / 12.0)).clip(0, 1)
            w_sig = w_sig.where(E_R.notna(), 0.0)
        else:
            w_sig = sig.astype(float)
        w = w_sig.fillna(0.0)

        # Restrict to paper-like sample; require valid forecast.
        valid = (idx >= f"{START_YEAR}-01-01") & fc["E_R"].notna().reindex(idx).fillna(False)
        w = w.where(valid, 0.0)

        X_m = pd.DataFrame(index=idx)
        X_m[self.risky] = 1.0 + mret
        X_m[self.cash] = 1.0 + rf_m

        B = pd.DataFrame(0.0, index=idx, columns=[self.risky, self.cash])
        B[self.risky] = w.values
        B[self.cash] = 1.0 - w.values

        # Trim to valid sample for the result
        start = idx[valid][0]
        X_m = X_m.loc[start:]
        B = B.loc[start:]

        res = AlgoResult(X_m, B, initial_wealth=initial_wealth)
        res.mode = self.mode
        # OOS R^2 vs historical mean (paper's metric), expanding mean
        realized = np.log1p(mret.reindex(fc.index))
        hist_mean = realized.expanding().mean().shift(1)
        fe_sop = realized - fc["E_R"]
        fe_mean = realized - hist_mean
        oos = 1.0 - (fe_sop**2).sum() / (fe_mean**2).sum()
        res.oos_r2 = float(oos)
        res.avg_weight = float(w[valid].mean())
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_monthly_direct()


def main():
    from utils_plotting import compute_stats

    print("=" * 72)
    print("FERREIRA-SANTA-CLARA SUM-OF-THE-PARTS -- market timing")
    print("E[R] = dividend yield + 20y earnings growth + P/E mean-reversion.")
    print("Paper: OOS R^2 1.3% monthly / 13.4% yearly; timing +0.3 Sharpe.")
    print("=" * 72)
    sh = _load_shiller()
    mret = sh["P"].pct_change(fill_method=None) + (sh["D"] / 12.0) / sh["P"]
    mret = mret.fillna(0.0)
    idx = mret.index
    valid = idx >= f"{START_YEAR}-01-01"
    bh_eq = (1.0 + mret[valid]).cumprod()
    s_bh = compute_stats(bh_eq)
    print(
        f"  {'S&P buy-hold':16s} {bh_eq.index[0].date()} -> "
        f"{bh_eq.index[-1].date()}  CAGR {s_bh['CAGR']:6.2%}  "
        f"Sharpe {s_bh['Sharpe']:5.2f}  MaxDD {s_bh['MaxDD']:7.2%}",
        flush=True,
    )
    for mode in SOP_MODE_REGISTRY:
        algo = SOP.from_registry(mode)
        res = algo.run_monthly_direct()
        # Runner-convention equity (B[t] = decision at month-end t, held
        # during month t+1) — matches the documented signal timing.
        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        s = compute_stats((1.0 + rets).cumprod())
        print(
            f"  {mode:16s} {res.equity.index[0].date()} -> "
            f"{res.equity.index[-1].date()}  CAGR {s['CAGR']:6.2%}  "
            f"Sharpe {s['Sharpe']:5.2f}  MaxDD {s['MaxDD']:7.2%}  "
            f"OOS R^2 {res.oos_r2:6.2%}  avg w {res.avg_weight:4.2f}",
            flush=True,
        )


if __name__ == "__main__":
    main()
