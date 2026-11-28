#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Chen-Jiang-Tu downside-risk-timed dynamic allocation (2014).

Implements the aggregate market-timing strategy from Jian Chen (陈建,
Xiamen University), Fuwei Jiang (姜富伟, Singapore Management University)
and Jun Tu (涂俊, Singapore Management University), "Dynamic Asset
Allocation in Chinese Stock Market", working paper, January 2014.

SOURCE:
  - Paper: Jian Chen, Fuwei Jiang & Jun Tu (2014), "Dynamic Asset
    Allocation in Chinese Stock Market", working paper (Jan 2014).
  - URL: http://www.mysmu.edu/faculty/tujun/PortfolioChina2014Jan13.pdf
  - Replication status: LABELED RECONSTRUCTION + GEOGRAPHY ADAPTATION.
    The paper's rules are fully public (recursive predictive regressions,
    mean-variance weights, EVT-VaR formula); we transfer them from Chinese
    A-shares (CSMAR value-weighted market, 2002-2012) to US SPY because the
    library's mandate is US-ETF-implementable strategies. The mechanism --
    downside risk predicts next-month excess return; time the market on
    that forecast -- is geography-agnostic, but no Chinese-market number
    below is claimed to be replicated on our window.
  - What was implemented (paper eq. 1, App. A-B, endnote 1):
    - Predictor X_t at each month-end: downside risk = 95% VaR of the
      market from a 5-year rolling window of DAILY returns via extreme
      value theory: VaR = u + (σ/ξ)·[((N/n)·p)^{-ξ} − 1] (eq. B.1), where
      u = loss threshold, n = exceedances of u in N observations, ξ/σ =
      GPD shape/scale by MLE, p = 0.05. (cjtu_downside)
    - Alternative predictor: realized volatility = sum of squared daily
      returns over the 5-year rolling window (paper section 3).
      (cjtu_rvol)
    - Forecast: recursive (expanding-window) OLS
      R̂_{t+1} = α̂_t + β̂_t·X_t, estimated on data through t (App. eq.
      A.1); paper's initial estimation window 2001:12-2004:12 (36 months).
    - Allocation: w_t = (1/γ)·Σ̂^{-1}_{t+1}·R̂_{t+1} (eq. 1), γ = 5;
      weights restricted to [0, 1.5] (endnote 1); two-asset case -> 1-w in
      T-bills. Σ̂ from a 60-month rolling variance of monthly excess
      returns (the paper forecasts "both the mean and covariance"; the
      60m window matches its 5-year risk-measurement windows).
  - Our deviations/choices (documented): threshold u = 95th percentile of
    5y daily losses (paper: "a determined loss threshold", value unstated);
    GPD MLE with exponential fallback; plain OLS with NO
    Campbell-Thompson restrictions (the paper uses none); SPY total-return
    ETF instead of CSMAR A-share index; BIL as the T-bill leg; initial
    estimation 36 months per the paper; monthly last-tradable-day signals,
    next-day-open execution via the library's single-shift convention.
  - Validation: paper (A-shares, OOS 2005:01-2012:12, γ=5):
      DR market timing:  R²_OS 5.99%, CER gain 594 bp/yr vs buy-and-hold,
                         monthly Sharpe 0.24 vs 0.09 B&H, turnover 2.68%/mo
                         (net-of-cost CER 593 bp)
      RV market timing:  R²_OS 1.40%, CER gain ~300 bp/yr
    Ours (SPY/BIL adaptation, OOS 2001-01->2026-09, γ=5, [0,1.5]):
      cjtu_downside  R²_OS -0.85% | CER gain +0.16%/yr | 4.28% / 0.51 / -23.99%
      cjtu_rvol      R²_OS -1.23% | CER gain +0.34%/yr | 4.81% / 0.49 / -27.69%
    Honest verdict: the mechanism transfers directionally (recursive β>0
    at every checkpoint 2008/2015/2021/2026; corr(X_t, r_{t+1}) ≈ +0.07 for
    both predictors -- higher downside risk does predict higher next-month
    excess return on US data), but the OOS MSFE does NOT beat the
    historical mean on SPY 2001-2026 (R²_OS < 0), unlike the paper's
    +5.99% on A-shares 2005-2012. The mean-variance portfolio still ekes
    out a small positive CER gain (+16-34 bp/yr) -- the timing gets big
    moves directionally right even though the point forecasts are noisy.
    Kept as a labeled geography-transfer with the negative MSFE result
    stated plainly.

ALGORITHM INTUITION:
  Downside risk (how bad the worst 5% of days were over the last 5 years)
  is a slow-moving state variable for market fear. When the left tail has
  been fat, investors demand compensation to hold equities, so next-month
  expected excess return is high -- and vice versa. A recursive regression
  learns that mapping out-of-sample, and the mean-variance rule converts
  the forecast into a position: w = forecast / (γ · variance), capped at
  150%. It is market timing by predicted compensation-for-risk, not by
  price trend. Realized volatility plays the same role through the classic
  risk-return tradeoff.

WHEN IT WORKS:
  When the risk-return relation is stable and positive (fear predicts
  reward): post-crisis recoveries where VaR stays elevated while prices
  rebound -- the rule holds high equity weight through the recovery. Long
  grinding bears where realized vol/VaR expand gradually: the forecast
  turns up as compensation rises.
WHEN IT DOESN'T:
  When fear does NOT predict reward: sudden crashes where VaR spikes but
  expected return doesn't compensate (2008Q4, Mar 2020) -- the rule can
  read high VaR as "high expected return" and hold into the fall. The
  expanding-window OLS adapts slowly, so fresh regimes (e.g. the first
  months of a new volatility regime) are mistimed. Like all predictive-
  regression timers, it whipsaws when the predictor mean-reverts faster
  than the 5-year window forgets.

PAPER-UNIQUE ITEMS:
  - The predictor is EVT-VaR (GPD tail fit on 5y daily returns), not
    trailing volatility or a drawdown: a tail-quantile state variable with
    AR(1) 0.92 (paper Exhibit 2) -- extremely persistent, hence a
    low-turnover timer (2.68%/mo in the paper).
  - Recursive OLS on the raw predictor (no standardization, no CT
    restrictions) feeding a textbook mean-variance weight with γ=5 and a
    [0, 1.5] collar -- the same evaluation rig as Campbell-Thompson (2008)
    and Neely-Rapach-Tu-Zhou, so CER gains are directly comparable.
  - Headline magnitudes on A-shares: 594 bp/yr CER gain and Sharpe 0.24
    vs 0.09 for buy-and-hold from a single predictor -- among the largest
    timing gains in the predictability literature.
  - Companion result: the same downside-risk predictor also drives
    industry/size/value ROTATION (13 CSRC industries: Sharpe 0.15 vs 0.08
    EW, ~600 bp CER) -- not implemented here (A-share industry data).

DRAWDOWN ANATOMY (all [observed], SPY/BIL, 2001-01->2026-10):
  - cjtu_downside: Oct 2007 - Jun 2008: -24.0%. Cause: GFC onset.
    Mechanism: VaR spiked as 2008 unfolded; the positive-β rule read
    elevated fear as elevated expected return and held equity into the
    crash -- the textbook failure mode (fear predicts reward only when
    compensation actually follows).
  - cjtu_rvol: Oct 2007 - Sep 2008: -27.7%. Same mechanism via realized
    vol; deeper because RV reacts faster than EVT-VaR, whipsawing the
    weight before the September collapse.
  - Both: Jan 2022 - Oct 2022: -12.1% / -12.9%. Cause: 2022 rate-driven
    bear. Mechanism: vol/VaR rose only gradually, so the forecast stayed
    near historical mean and the rule rode most of the drawdown at
    moderate weight -- the slow-adaptation weakness of expanding-window
    OLS.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename --
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific: research/china_hunt_20261012.md (R²_OS / CER-gain
    validation table vs paper Exhibits 3-4)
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
from scipy.optimize import minimize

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
    "parquet": ["data/french_rf_daily.parquet", "french_rf_daily.parquet"],
    "csv": ["taa_prices.csv"],
}


# ---------------------------------------------------------------------------
# Paper spec constants (Chen-Jiang-Tu 2014)
# ---------------------------------------------------------------------------
GAMMA = 5.0  # risk aversion (paper eq. 1)
W_MAX = 1.5  # weight collar [0, 1.5] (endnote 1)
W_MIN = 0.0
VAR_WIN = 60  # 60-month rolling variance for Sigma_hat
INIT_MONTHS = 36  # initial estimation 2001:12-2004:12 (paper App. A)
RISK_WIN_Y = 5  # 5-year rolling daily window for DR/RV (paper s.3)
VAR_CONF = 0.95  # 95% VaR (paper: "95-percentile VaR")
P_TAIL = 1.0 - VAR_CONF

EQUITY = "SPY"
CASH = "BIL"


def _last_tradable_day_index(daily_index):
    td = daily_index.to_series().groupby(daily_index.to_period("M")).tail(1).index
    return td


def _gpd_var(losses, p=P_TAIL):
    """EVT 95% VaR via GPD fit on threshold exceedances (paper eq. B.1).

    losses: 1-D array of daily losses (positive = loss) over the rolling
    window. Threshold u = 95th percentile of losses (paper leaves the
    threshold choice unstated; this is the standard Gencay-Selcuk style
    choice). Returns the VaR as a positive loss amount, NaN if unfit.
    """
    losses = np.asarray(losses, dtype=float)
    losses = losses[np.isfinite(losses)]
    n_all = len(losses)
    if n_all < 250:
        return np.nan
    u = np.quantile(losses, VAR_CONF)
    exc = losses[losses > u] - u
    n = len(exc)
    if n < 10:
        return np.nan

    # MLE for GPD(xi, sigma) on exceedances
    def nll(theta):
        xi, lns = theta
        sig = np.exp(lns)
        if sig <= 0:
            return 1e12
        z = 1.0 + xi * exc / sig
        if np.any(z <= 0):
            return 1e12
        if abs(xi) < 1e-6:
            return n * lns + exc.sum() / sig
        return n * lns + (1.0 + 1.0 / xi) * np.log(z).sum()

    try:
        res = minimize(
            nll,
            x0=np.array([0.1, np.log(exc.std() + 1e-8)]),
            method="Nelder-Mead",
            options={"maxiter": 500, "xatol": 1e-4, "fatol": 1e-4},
        )
        xi, sig = res.x[0], np.exp(res.x[1])
        if not np.isfinite(xi) or not np.isfinite(sig) or sig <= 0:
            raise ValueError
    except Exception:
        # exponential (xi=0) fallback: sigma = mean exceedance
        xi, sig = 0.0, exc.mean()
    q = (n_all / n) * p
    if abs(xi) < 1e-6:
        return u - sig * np.log(q)
    return u + (sig / xi) * (q ** (-xi) - 1.0)


class CJTUDownsideTiming(Algo):
    """Chen-Jiang-Tu (2014) downside-risk / realized-vol market timing."""

    PRICE_TYPE = "absolute"

    def __init__(self, mode="cjtu_downside", **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        self.tickers = [EQUITY, CASH]
        self.investable = list(self.tickers)
        self.all_assets = list(self.tickers)

    @classmethod
    def from_registry(cls, mode="cjtu_downside", **kwargs):
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown CJTUDownsideTiming mode: {mode}")
        return cls(mode=mode, **kwargs)

    # ------------------------------------------------------------------
    # Monthly predictor X_t from 5y daily windows + monthly excess returns
    # ------------------------------------------------------------------
    def _load_monthly_inputs(self, prices_daily):
        px = prices_daily[[EQUITY]].copy()
        px = px.dropna()
        td = _last_tradable_day_index(px.index)
        px_m = px.loc[td, EQUITY]
        # daily log returns for the 5y risk windows
        r_d = np.log(px[EQUITY] / px[EQUITY].shift(1)).dropna()
        (-r_d).rename("loss")
        X = pd.Series(index=px_m.index, dtype=float)
        RV = pd.Series(index=px_m.index, dtype=float)
        win = RISK_WIN_Y * 252
        r_d_np = r_d
        for t in px_m.index:
            window = r_d_np.loc[:t].iloc[-win:]
            if len(window) < win:
                continue
            wloss = -window.values
            if self.mode == "cjtu_downside":
                X.loc[t] = _gpd_var(wloss)
            else:
                X.loc[t] = float(np.square(window.values).sum())
            RV.loc[t] = float(np.square(window.values).sum())
        # monthly log excess returns (FF daily RF -> monthly)
        rf_d = pd.read_parquet(ensure_cache("french_rf_daily.parquet"))["RF"] / 100.0
        rf_d = rf_d[rf_d.index.isin(px.index)]
        rf_m = (1.0 + rf_d).groupby(rf_d.index.to_period("M")).prod() - 1.0
        rf_m.index = rf_m.index.to_timestamp("M")
        month_ends = td.to_period("M").to_timestamp("M")
        rf_m = rf_m.reindex(month_ends)
        rf_m.index = td
        rf_m = rf_m.reindex(px_m.index).fillna(0.0)
        r = np.log(px_m / px_m.shift(1))
        r_ex = r - np.log(1.0 + rf_m)
        return X, r_ex

    # ------------------------------------------------------------------
    # Recursive OLS forecast (paper App. eq. A.1), no CT restrictions
    # ------------------------------------------------------------------
    def _forecasts(self, X, r_ex):
        F = pd.Series(index=X.index, dtype=float)
        H = pd.Series(index=X.index, dtype=float)
        xv = X.values
        rv = r_ex.values
        n = len(X)
        for t in range(INIT_MONTHS, n - 1):
            x = xv[:t]
            y = rv[1 : t + 1]
            m = min(len(x), len(y))
            x, y = x[-m:], y[-m:]
            ok = np.isfinite(x) & np.isfinite(y)
            x, y = x[ok], y[ok]
            if len(y) < INIT_MONTHS:
                continue
            H.iloc[t] = y.mean()
            Xd = np.column_stack([np.ones_like(x), x])
            b, *_ = np.linalg.lstsq(Xd, y, rcond=None)
            F.iloc[t] = b[0] + b[1] * xv[t]
        return F, H

    def _compute_monthly_weights(self, prices_daily):
        X, r_ex = self._load_monthly_inputs(prices_daily)
        F, H = self._forecasts(X, r_ex)
        sig2 = r_ex.rolling(VAR_WIN).var()
        self._diag = {"F": F, "H": H, "r_ex": r_ex, "sig2": sig2}
        w = (1.0 / GAMMA) * (F / sig2)
        w = w.clip(W_MIN, W_MAX).fillna(0.0)
        B_m = pd.DataFrame(0.0, index=X.index, columns=self.tickers)
        first = F.first_valid_index()
        if first is not None:
            idx = B_m.index[B_m.index >= first]
            B_m.loc[idx, EQUITY] = w.loc[idx].values
            B_m.loc[idx, CASH] = 1.0 - w.loc[idx].values
        return B_m

    def r2_os_cer(self):
        """R²_OS and CER gain vs historical-average benchmark (paper
        Exhibits 3-4 / eq. A.2-A.3). Forecasts at signal date t are for
        month t+1; realized values are r_ex shifted by -1."""
        d = self._diag
        F, H, r_ex = d["F"], d["H"], d["r_ex"]
        re1 = r_ex.shift(-1)
        valid = F.notna() & H.notna() & re1.notna()
        F, H, re1 = F[valid], H[valid], re1[valid]
        r2 = 1.0 - ((re1 - F) ** 2).sum() / ((re1 - H) ** 2).sum()
        sig2 = d["sig2"].reindex(F.index).ffill()
        w_f = ((1.0 / GAMMA) * (F / sig2)).clip(W_MIN, W_MAX)
        w_h = ((1.0 / GAMMA) * (H / sig2)).clip(W_MIN, W_MAX)
        rp_f, rp_h = w_f * re1, w_h * re1
        u_f = rp_f.mean() - 0.5 * GAMMA * rp_f.var()
        u_h = rp_h.mean() - 0.5 * GAMMA * rp_h.var()
        cer = (u_f - u_h) * 1200.0
        vidx = valid[valid].index
        return float(r2), float(cer), vidx[0], vidx[-1]

    def compute_valid_start_date(self, prices_daily):
        # ffill first: BIL starts 2007, SPY 1993; plain row-dropna()
        # emptied the frame -> IndexError (Oct 12 2026 fix). Leading
        # NaNs (pre-inception) are still dropped.
        px = prices_daily[self.tickers].ffill().dropna()
        if len(px) == 0:
            raise ValueError(f"CJTUDownsideTiming: no overlapping valid prices for {self.tickers}")
        return px.index[0]

    def run_daily_direct(self, prices_daily, initial_wealth=1.0):
        B_m = self._compute_monthly_weights(prices_daily)
        start = self.compute_valid_start_date(prices_daily)
        px = prices_daily.loc[start:, self.tickers].sort_index()
        px = px.dropna(how="all")
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        B_d = B_m.reindex(px.index).ffill().fillna(0.0).reindex(columns=self.tickers)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_daily_direct(S)


MODE_REGISTRY = {
    "cjtu_downside": CJTUDownsideTiming,  # EVT 95% VaR predictor, gamma=5, [0,1.5]
    "cjtu_rvol": CJTUDownsideTiming,  # realized-vol predictor, gamma=5, [0,1.5]
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"CJTUDownsideTiming": ["cjtu_downside", "cjtu_rvol"]}


def main():
    from data.ensure_cache import ensure_cache
    from utils_plotting import compute_stats

    px = pd.read_csv(ensure_cache("taa_prices.csv"), index_col=0, parse_dates=True)
    print("=" * 72)
    print("CHEN-JIANG-TU (2014) DOWNSIDE-RISK MARKET TIMING")
    print("Paper (A-shares, OOS 2005-2012): DR R2_OS 5.99%, CER +594bp,")
    print("  Sharpe 0.24 vs 0.09 B&H; RV R2_OS 1.40%, CER +~300bp.")
    print("Ours: SPY/BIL adaptation -- mechanism check, not number match.")
    print("=" * 72)
    for mode in MODE_REGISTRY:
        algo = CJTUDownsideTiming.from_registry(mode)
        res = algo.run(px)
        r2, cer, d0, d1 = algo.r2_os_cer()
        port = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        eq = (1 + port).cumprod()
        stats = compute_stats(eq)
        w = res.B["SPY"]
        print(f"\n--- {mode} ---")
        print(f"  OOS {d0.date()} -> {d1.date()}")
        print(f"  R2_OS (vs hist-mean): {r2:.3%}")
        print(f"  CER gain (ann. %, gamma=5): {cer:.2f}%")
        print(f"  traded CAGR {stats['CAGR']:.2%}  Sharpe {stats['Sharpe']:.2f}  MaxDD {stats['MaxDD']:.2%}")
        print(f"  avg equity weight: {w[w > 0].mean():.2f}")


if __name__ == "__main__":
    main()
