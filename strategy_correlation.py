#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CORRELATION-BASED TAA METHODS — AllocateSmartly bottom-up batch
----------------------------------------------------------------
Four long-only, monthly-rebalanced weighting schemes built from the
trailing correlation / covariance structure (no expected-return
estimates anywhere):

  us_mincorr  — Varadi's Minimum Correlation Algorithm (MCA) on a
                 US multi-asset ETF universe.
  us_erc      — Roncalli equal risk contribution (ERC): weights such
                 that each asset contributes equally to portfolio
                 volatility.
  us_maxdiv   — Choueifaty maximum diversification: maximize the
                 diversification ratio (weighted-avg vol / portfolio
                 vol), long-only.
  varadi_mca  — Varadi's MCA on daaport.com's 8-ETF universe
                 (SPY/EFA/EEM/VNQ/IEF/TLT/DBC/GLD), for independent
                 validation against daaport's backtest.

Common mechanics (all modes):
  * Monthly rebalance. At the close of the last trading day of month M,
    weights are computed from the trailing 252 trading days of daily
    simple returns (through M, inclusive).
  * Month-end signals apply to the following month (no lookahead); per
    library convention the daily weight frame is forward-filled and
    shifted one trading day, so returns use the prior day's holdings.
  * No weights are emitted before a full 12-month lookback exists
    (never zero-filled; the runner trims the warmup).

MCA (us_mincorr / varadi_mca) — Varadi/Kapler/Bee (2012), mincorr2
variant, implemented exactly per the paper appendix R code (verified
against the paper's worked 3-asset example: [50/30/20]):
  1. Pearson correlation matrix over the lookback (diagonal set to 0).
  2. Average correlation per asset (row mean, self excluded).
  3. Normal-inverse transform of the averages, then rank assets
     (rankdata of the negated transform, R-compatible).
  4. Combine: rank-weights x (1 - correlation), then vol-normalize
     (divide by asset vol) and normalize to sum 1. Long-only by
     construction.

ERC (us_erc) — Roncalli (2013): cyclical coordinate descent on
  x_i*(Sigma*x)_i = sigma_p/n; SLSQP fallback; inverse-vol fallback.

MaxDiv (us_maxdiv) — Choueifaty & Coignard (2008): min y'Sigma y
  s.t. sigma'y = 1, y >= 0 (convex reformulation), w = y/sum(y).

CITATIONS:
  - Varadi, Kapler & Bee (2012), "The Minimum Correlation Algorithm:
    A Practical Diversification Tool", CSS Analytics.
    https://rybn.org/halloffame/PDFS/2012-09_The Minimum Correlation Algorithm A Practical Diversification Tool.pdf
  - breakingdownfinance.com, "Minimum Correlation Portfolio" (4-step
    summary).
    https://breakingdownfinance.com/finance-topics/modern-portfolio-theory/minimum-correlation-portfolio/
  - daaport.com, "Varadi's Minimum Correlation Portfolio" — independent
    backtest: 8-ETF universe (SPY/EFA/EEM/VNQ/IEF/TLT/DBC/GLD), monthly
    long-only, from 2007: 5.82% CAGR / 0.43 Sharpe / -32.79% MaxDD.
    https://daaport.com/strategy-varadi-min-correlation?lang=en
  - Roncalli (2013), "Introduction to Risk Parity and Budgeting",
    Chapman & Hall — ERC and the cyclical coordinate descent solver.
  - Choueifaty & Coignard (2008), "Toward Maximum Diversification",
    Journal of Portfolio Management — max diversification ratio.
  - AllocateSmartly member list: US Min Correlation / US Equal Risk
    Contribution / US Max Diversification (exact universe, lookback and
    rebalance rules are proprietary — standard textbook methods used).

NOTES:
  - MCA rank direction follows the published R code exactly (rank of
    the negated normal-inverse transform), confirmed against the
    paper's numerical example. The (1 - correlation) combine step is
    what tilts the final weights toward low-correlation assets.
  - Sharpe here = CAGR/vol with no risk-free rate (library
    convention); daaport's Sharpe convention is undisclosed.
  - daaport notes its own backtest is a long-only approximation whose
    details may differ from the original algorithm.

ASSUMPTIONS (flagged):
  - A1: 12-month lookback = trailing 252 trading days of DAILY simple
    returns for correlation/vol/covariance (the paper used 60 weekly
    periods; daaport's lookback is undisclosed).
  - A2: AllocateSmartly's exact universe/lookback/rebalance for the
    three US methods are proprietary; the 11-ETF US multi-asset
    universe (SPY/QQQ/IWM/EFA/EEM/VNQ/IEF/TLT/TIP/DBC/GLD) and 12m
    monthly-rebalance choices are ours and documented.
  - A3: MCA uses the paper's mincorr2 variant (raw correlation row
    averages + normal-inverse transform), not the adjusted-matrix
    mincorr variant; both are published, mincorr2 matches the task's
    4-step description.
  - A4: ERC risk budgets are equal (1/n); long-only enforced by the
    positive CCD root and (0, None) SLSQP bounds.
  - A5: MaxDiv uses Choueifaty's convex reformulation with a tiny
    ridge (1e-10 * mean variance) for numerical stability.
  - A6: First held month needs 252 trading days of history for every
    ticker; for varadi_mca (DBC inception 2006-02-03) that is ~Mar 2007,
    matching daaport's "from 2007".

SOURCE:
  - Paper/site: Varadi, Kapler & Bee (2012), "The Minimum Correlation
    Algorithm: A Practical Diversification Tool" (CSS Analytics);
    Roncalli (2013), "Introduction to Risk Parity and Budgeting";
    Choueifaty & Coignard (2008), "Toward Maximum Diversification"
  - URLs: see CITATIONS in header
  - Status: verified replication (MCA verified against the paper's
    worked 3-asset example: [50.2/30.3/19.5] vs paper [50/30/20])
  - What we implemented: four long-only monthly modes on trailing
    252d daily returns — us_mincorr (Varadi MCA mincorr2), us_erc
    (Roncalli ERC), us_maxdiv (Choueifaty max-div), varadi_mca
    (MCA on daaport's 8-ETF universe).
  - Our deviations: 12m daily lookback vs paper's 60 weekly (A1);
    AllocateSmartly's exact universe/lookback proprietary — ours
    documented (A2).
  - Validation: ours — us_mincorr 5.22%/0.77, us_erc 5.77%/0.78,
    us_maxdiv 6.10%/0.77, varadi_mca 5.17%/0.69/−20.20% vs daaport
    5.82%/0.43/−32.79% from 2007 (Sharpe-gap = convention: ours is
    CAGR/vol with no rf).
  - 2026-10-13 audit fix (MINOR): removed the inner .shift(1) from
    run_daily_direct's B_d construction — combined with the library
    runner's own shift(1) it double-lagged every signal by one extra
    trading day. B_d is now Convention-A signal-date weights.
    Re-validate before quoting the figures above.
  - _ext mode (Nov 25, 2026; low-drawdown audit §3): us_maxdiv_ext — same
    rules; DBC leg chain-linked from PCRIX (PIMCO CommodityRealReturn,
    2002-07-01) at DBC's first valid date 2006-02-06 (PROXY, different
    index: PCRIX tracks the Bloomberg Commodity index vs DBC's DBIQ
    Optimum Yield index — never called a splice). Measured overlap cost
    PCRIX vs DBC −0.53pp/yr (2006–2026, audit §3.2; tracking error
    10.3%/yr). Next binder GLD 2004-11-18 + 252d lookback → earliest
    start 2005-11-30. Trial (Nov 25, 2026): overlap window reproduces
    the original to the digit (252d lookback fully post-seam at the
    original's Jan 2007 start); full window 2005-11-30→2026-11-23,
    6.49%/0.84/−22.69%/−20.12% (CAGR/Sharpe/MaxDD-d/MaxDD-m).

ALGORITHM INTUITION:
  Bets that the correlation/covariance structure is more persistent
  than expected returns, so you can build a diversified portfolio
  without forecasting returns at all. MCA tilts to low-correlation
  assets, ERC equalizes risk contributions, MaxDiv maximizes the
  diversification ratio.

WHEN IT WORKS:
  Dispersed markets where diversification across imperfectly
  correlated assets actually diversifies — the methods harvest the
  rebalancing premium quietly.

WHEN IT DOESN'T:
  Correlated crashes (2008 late, 2020 March): correlations spike
  toward 1 and every weighting scheme becomes an equity portfolio.
  Also lags concentrated momentum strategies in strong single-asset
  trends.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: A1–A6 flagged in header
  (lookback, universe, mincorr2 variant, ERC budgets, MaxDiv ridge,
  warmup). Replication status: verified (MCA vs paper example).

DRAWDOWN ANATOMY:
  - Episode: 2008 / Mar 2020: correlation breakdown
    Cause: systemic shock — diversification evaporates
    Mechanism: trailing correlation estimates go to ~1 with a lag;
    weights can't adapt until after the crash.
    [inferred from strategy type; needs review for exact episodes]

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

import numpy as np
import pandas as pd
import yfinance as yf
from scipy.optimize import minimize
from scipy.stats import norm, rankdata

from algo import Algo
from result import AlgoResult
from taa_common.ext_splice import scope_like_runner, splice_and_scope

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": [
        "DBC",
        "EEM",
        "EFA",
        "GLD",
        "IEF",
        "IWM",
        "PCRIX",
        "QQQ",
        "SPY",
        "TIP",
        "TLT",
        "VNQ",
    ],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

LOOKBACK_D = 252  # trading days of daily returns for corr/vol/cov (A1)


# ============================================================
# MODE REGISTRY
# ============================================================
US_UNIVERSE = ["SPY", "QQQ", "IWM", "EFA", "EEM", "VNQ", "IEF", "TLT", "TIP", "DBC", "GLD"]
DAAPORT_UNIVERSE = ["SPY", "EFA", "EEM", "VNQ", "IEF", "TLT", "DBC", "GLD"]

CORRELATION_MODE_REGISTRY = {
    "us_mincorr": {
        "label": "US Min Correlation (Varadi MCA)",
        "universe": US_UNIVERSE,
        "method": "mca",
        "citation": (
            "Varadi/Kapler/Bee 2012 MCA (mincorr2); AllocateSmartly "
            "US Min Correlation universe/lookback proprietary -> 11-ETF "
            "US universe, 12m lookback, monthly (A2)"
        ),
    },
    "us_erc": {
        "label": "US Equal Risk Contribution (Roncalli ERC)",
        "universe": US_UNIVERSE,
        "method": "erc",
        "citation": (
            "Roncalli 2013 ERC via cyclical coordinate descent; "
            "AllocateSmartly US ERC universe/lookback proprietary -> "
            "11-ETF US universe, 12m lookback, monthly (A2)"
        ),
    },
    "us_maxdiv": {
        "label": "US Max Diversification (Choueifaty)",
        "universe": US_UNIVERSE,
        "method": "maxdiv",
        "citation": (
            "Choueifaty & Coignard 2008 max diversification ratio; "
            "AllocateSmartly US MaxDiv universe/lookback proprietary -> "
            "11-ETF US universe, 12m lookback, monthly (A2)"
        ),
    },
    "varadi_mca": {
        "label": "Varadi MCA (daaport 8-ETF universe)",
        "universe": DAAPORT_UNIVERSE,
        "method": "mca",
        "citation": (
            "Varadi/Kapler/Bee 2012 MCA (mincorr2) on daaport 8-ETF "
            "universe; validate vs daaport 5.82%/0.43/-32.79% from 2007"
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"CorrelationTAA": ["us_mincorr", "us_erc", "us_maxdiv", "varadi_mca", "us_maxdiv_ext"]}


# --- Low-drawdown extension (Nov 25, 2026; audit §3) ---
# us_maxdiv_ext: same rules; the DBC leg is chain-linked from PCRIX at
# 2006-02-06 (PROXY, different index). Overlap window reproduces the
# original to the digit. Earliest honest start 2005-11-30.
_CORRELATION_EXT = dict(CORRELATION_MODE_REGISTRY["us_maxdiv"])
_CORRELATION_EXT["label"] = "US Max Diversification (Choueifaty) [extended: DBC<-PCRIX proxy]"
_CORRELATION_EXT["_ext_splice"] = {"DBC": "PCRIX"}
CORRELATION_MODE_REGISTRY["us_maxdiv_ext"] = _CORRELATION_EXT
del _CORRELATION_EXT


# Fallback counters (module-level so main() can report them).
_FALLBACKS = {"erc": 0, "maxdiv": 0}


# ============================================================
# WEIGHTING SCHEMES
# ============================================================
def mca_weights(corr: pd.DataFrame, sigma: pd.Series) -> pd.Series:
    """Varadi (2012) Minimum Correlation Algorithm — mincorr2 variant.

    Faithful port of the paper appendix R code
    (min.corr2.portfolio), verified against the paper's worked
    3-asset example (corr [[1,.90,.85],[.90,1,.70],[.85,.70,1]],
    sigma [14,18,22] -> [50.2, 30.3, 19.5] vs paper [50, 30, 20]).
    """
    cols = list(corr.columns)
    rho = corr.values.astype(float).copy()
    np.fill_diagonal(rho, 0.0)

    avg = rho.mean(axis=1)  # (2) avg correlation/asset
    mu = float(np.mean(avg))
    sd = float(np.std(avg, ddof=1))
    if not np.isfinite(sd) or sd < 1e-12:
        sd = 1e-12
    t = 1.0 - norm.cdf((avg - mu) / sd)  # normal-inverse transform
    r = rankdata(-t)  # (3) rank (R-compatible)
    rw = r / r.sum()  # rank weights

    raw = rw @ (1.0 - rho)  # (4a) combine w/ (1-corr)
    raw = np.clip(raw, 0.0, None)  # long-only safety

    sig = sigma.values.astype(float).copy()
    sig[~np.isfinite(sig) | (sig <= 1e-12)] = 1e-12
    w = raw / sig  # (4b) vol-normalize
    s = w.sum()
    if not np.isfinite(s) or s <= 0:
        w = np.ones_like(w) / len(w)
    else:
        w = w / s
    return pd.Series(w, index=cols)


def _risk_contributions(w: np.ndarray, Sigma: np.ndarray):
    pv = float(np.sqrt(max(w @ Sigma @ w, 0.0)))
    if pv <= 0:
        return np.full_like(w, np.nan), pv
    return w * (Sigma @ w) / pv, pv


def _erc_slsqp(Sigma: np.ndarray, b: np.ndarray, x0: np.ndarray):
    n = len(b)

    def obj(x):
        pv = float(np.sqrt(max(x @ Sigma @ x, 1e-18)))
        rc = x * (Sigma @ x) / pv
        return float(np.sum((rc - b * pv) ** 2))

    return minimize(
        obj,
        x0,
        method="SLSQP",
        bounds=[(0.0, None)] * n,
        constraints={"type": "eq", "fun": lambda x: float(np.sum(x) - 1.0)},
        options={"maxiter": 500, "ftol": 1e-12},
    )


def erc_weights(cov: pd.DataFrame) -> pd.Series:
    """Roncalli (2013) equal risk contribution, long-only.

    Cyclical coordinate descent (closed-form per-coordinate update);
    SLSQP fallback, then inverse-volatility fallback. (A4)
    """
    cols = list(cov.columns)
    n = len(cols)
    Sigma = cov.values.astype(float)
    b = np.full(n, 1.0 / n)

    x = np.ones(n) / n
    for _ in range(2000):
        x_old = x.copy()
        pv = float(np.sqrt(max(x @ Sigma @ x, 0.0)))
        if pv <= 0:
            break
        for i in range(n):
            c = float(Sigma[i] @ x - Sigma[i, i] * x[i])
            vii = Sigma[i, i]
            if vii <= 1e-18:
                continue
            x[i] = (-c + np.sqrt(c * c + 4.0 * vii * b[i] * pv)) / (2.0 * vii)
        if np.max(np.abs(x - x_old)) < 1e-10:
            break

    x = np.clip(x, 0.0, None)
    s = x.sum()
    ok = np.all(np.isfinite(x)) and s > 0
    if ok:
        x = x / s
        rc, pv = _risk_contributions(x, Sigma)
        ok = np.all(np.isfinite(rc)) and pv > 0 and np.max(np.abs(rc / pv - b)) < 1e-6
    if not ok:
        # SLSQP fallback on squared RC deviations.
        res = _erc_slsqp(Sigma, b, np.ones(n) / n)
        x = np.clip(res.x, 0.0, None)
        s = x.sum()
        if res.success and s > 0:
            x = x / s
            rc, pv = _risk_contributions(x, Sigma)
            ok = np.all(np.isfinite(rc)) and pv > 0 and np.max(np.abs(rc / pv - b)) < 1e-4
        else:
            ok = False
    if not ok:
        _FALLBACKS["erc"] += 1
        iv = 1.0 / np.sqrt(np.maximum(np.diag(Sigma), 1e-18))
        x = iv / iv.sum()
    return pd.Series(x, index=cols)


def maxdiv_weights(cov: pd.DataFrame, sigma: pd.Series) -> pd.Series:
    """Choueifaty & Coignard (2008) maximum diversification, long-only.

    Convex reformulation: min y'Sigma y s.t. sigma'y = 1, y >= 0,
    then w = y / sum(y). Falls back to equal weight if the solver
    fails or the diversification ratio is not improved. (A5)
    """
    cols = list(cov.columns)
    n = len(cols)
    Sigma = cov.values.astype(float).copy()
    tr = np.trace(Sigma) / n if n else 1.0
    Sigma += np.eye(n) * 1e-10 * max(tr, 1e-12)  # ridge (A5)
    s = sigma.values.astype(float).copy()
    s[~np.isfinite(s) | (s <= 1e-12)] = 1e-12

    y0 = np.ones(n) / s.sum()  # feasible: s'y0 = 1
    res = minimize(
        lambda y: float(y @ Sigma @ y),
        y0,
        method="SLSQP",
        bounds=[(0.0, None)] * n,
        constraints={"type": "eq", "fun": lambda y: float(s @ y - 1.0)},
        options={"maxiter": 1000, "ftol": 1e-14},
    )
    weq = np.ones(n) / n
    y = np.clip(res.x, 0.0, None)
    if (not res.success) or y.sum() <= 0:
        _FALLBACKS["maxdiv"] += 1
        return pd.Series(weq, index=cols)
    w = y / y.sum()

    def dr(v):
        return float(s @ v / np.sqrt(max(v @ Sigma @ v, 1e-18)))

    if dr(w) < dr(weq) - 1e-8:
        _FALLBACKS["maxdiv"] += 1
        return pd.Series(weq, index=cols)
    return pd.Series(w, index=cols)


# ============================================================
# CORRELATION TAA
# ============================================================
class CorrelationTAA(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "CorrelationTAA":
        key = mode.lower()
        if key not in CORRELATION_MODE_REGISTRY:
            raise ValueError(f"Unknown CorrelationTAA registry mode: {mode}")
        cfg = CORRELATION_MODE_REGISTRY[key]
        return CorrelationTAA(
            universe=kwargs.pop("universe", cfg["universe"]),
            method=kwargs.pop("method", cfg["method"]),
            mode=key,
            _ext_splice=cfg.get("_ext_splice"),
            **kwargs,
        )

    def __init__(self, universe, method, mode, lookback_d=LOOKBACK_D, **kwargs):
        # _ext chain-link map (None for originals): {"real": "proxy"}.
        self._ext_splice_map = kwargs.pop("_ext_splice", None)
        super().__init__(**kwargs)
        self.universe = list(universe)
        self.method = method
        self.mode = mode
        self.lookback_d = int(lookback_d)
        self.investable = sorted(set(self.universe))
        self._start_date = None

    def prepare_panel(self, panel: pd.DataFrame) -> pd.DataFrame:
        """Panel contract (Nov 25, 2026): _ext modes chain-link the DBC leg
        from PCRIX, then restrict to the universe and trim to the common
        valid period (run() blanket-strips, so the panel must be
        column-scoped or the module trim re-binds the mode). Originals keep
        the runner's exact panel: `universe`-attribute columns, common
        valid period (column scope)."""
        ext = getattr(self, "_ext_splice_map", None)
        if ext:
            return splice_and_scope(panel, ext, self.universe)
        return scope_like_runner(panel, self.universe, column_scope=True)

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.investable if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")
        px = prices_daily[self.investable]
        d0 = px.dropna().index[0]  # first all-valid date
        idx = px.index
        need = idx.get_loc(d0) + self.lookback_d  # need lookback_d returns
        if need >= len(idx):
            raise ValueError("Insufficient history for the lookback window.")
        month_ends = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).index
        first_signal = month_ends[month_ends >= idx[need]]
        if len(first_signal) == 0:
            raise ValueError("No month-end with a full lookback in sample.")
        return max(d0, first_signal[0])

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _month_weights(self, hist: pd.DataFrame) -> pd.Series:
        """Weights from one lookback window of daily simple returns."""
        cols = self.investable
        h = hist[cols]
        if self.method == "mca":
            return mca_weights(h.corr(method="pearson"), h.std(ddof=1))
        cov = h.cov(ddof=1)
        if self.method == "erc":
            return erc_weights(cov)
        if self.method == "maxdiv":
            return maxdiv_weights(cov, h.std(ddof=1))
        raise ValueError(f"Unknown method: {self.method}")

    def _compute_monthly_weights(self, prices_daily: pd.DataFrame) -> pd.DataFrame:
        px = prices_daily[self.investable]
        month_ends = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).index
        rets = px.pct_change(fill_method=None)  # daily simple returns

        B = pd.DataFrame(0.0, index=month_ends, columns=self.investable)
        for m in month_ends:
            hist = rets.loc[:m].tail(self.lookback_d)
            if len(hist) < self.lookback_d or hist.isna().any().any():
                continue  # warmup: no weights
            B.loc[m] = self._month_weights(hist).reindex(self.investable).fillna(0.0)

        sums = B.sum(axis=1)
        nonzero = sums > 1e-12
        bad = nonzero & ~np.isclose(sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"Monthly CorrelationTAA weights do not sum to 1.0. First bad date: {B.index[bad][0]}")
        return B

    # --------------------------------------------------------
    # DAILY EXECUTION
    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily: pd.DataFrame, initial_wealth: float = 1.0) -> AlgoResult:
        monthly_weights = self._compute_monthly_weights(prices_daily)

        start_date = self.compute_valid_start_date(prices_daily)
        self._start_date = start_date

        px = prices_daily[self.investable].loc[start_date:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)

        combined_index = monthly_weights.index.union(px.index).sort_values()
        # Convention A: B_d[t] = weights decided at close t; the
        # runner's B.shift(1) applies the one-day execution lag. (The
        # pre-2026-10-13 inner .shift(1) double-lagged signals to t+2
        # in the runner.)
        B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)
        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        sums = B_d.sum(axis=1)
        active = (sums > 1e-12).values
        if active.any():
            bad_mask = ~np.isclose(sums.values[active], 1.0, atol=1e-6)
            if bad_mask.any():
                raise RuntimeError(
                    f"Daily CorrelationTAA weights do not sum to 1.0. First bad date: {sums.index[active][bad_mask][0]}"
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
    from utils_plotting import compute_stats

    for mode in ["us_mincorr", "us_erc", "us_maxdiv", "varadi_mca"]:
        cfg = CORRELATION_MODE_REGISTRY[mode]
        universe = sorted(set(cfg["universe"]))

        print(f"\n>>> Running: {mode} — {cfg['label']}")
        prices = yf.download(universe, start="2005-01-01", auto_adjust=True, progress=False)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        algo = CorrelationTAA.from_registry(mode)
        res = algo.run(prices)

        sums = res.B.sum(axis=1)
        active = (sums > 1e-12).values
        assert active.any(), "no active weights emitted"
        bad_mask = ~np.isclose(sums.values[active], 1.0, atol=1e-6)
        assert not bad_mask.any(), f"weights do not sum to 1.0 (first bad: {sums.index[active][bad_mask][0]})"
        print(f"    weights sum to 1.0: OK ({int(active.sum())} active days)")

        first_active = sums.index[active][0]
        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).loc[first_active:]
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        print(
            f"    Window: {stats['Start']} -> {stats['End']} | "
            f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
            f"MaxDD: {stats['MaxDD']:.2%} | Vol: {stats['Vol']:.2%}"
        )

    print(f"\nOptimizer fallbacks: {_FALLBACKS}")


if __name__ == "__main__":
    main()
