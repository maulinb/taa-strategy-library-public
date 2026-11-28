#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
BHANSALI RISK PARITY + CARRY-FILTERED TREND
===========================================

SOURCE:
  - Paper: Vineer Bhansali, Linda Chang, Jeremie Holdom, Matthew Johnson,
    Colin Suvak, "Risk Parity with Trend-Following", Journal of Alternative
    Investments (2025); open preprint (v. Jan 30, 2024):
    https://www.longtailalpha.com/wp-content/uploads/2025/09/LongTail-Alpha-Risk-Parity-With-Trend-Following.pdf
    - Status: VERIFIED replication of the paper's construction, with labeled
      ETF-proxy substitutions (see deviations below).
    - What was implemented: risk parity across three sleeves -- stocks,
      bonds, and a carry-optimized trend-following sleeve -- with EQUAL
      VOLATILITY CONTRIBUTION from each sleeve; 52-week covariance lookback;
      15% portfolio volatility target (leverage via scaling, as in the
      paper). The trend sleeve: 200-day moving average + carry filter on
      liquid assets -- long only when positive trend AND positive carry,
      short only when negative trend AND negative carry, flat otherwise --
      with inverse-vol weighting across the trend universe.
    - Paper results (monthly stats, 01/01/1999-11/30/2023, 15% vol target):
      stocks+bonds = 8.46% CAGR / 0.56 Sharpe; stocks+bonds+vanilla trend =
      9.49% / 0.63; stocks+bonds+carry-optimized trend = 10.41% / 0.71
      Sharpe (mean weights ~64% stocks / 251% bonds / 54% trend; realized
      vol 16.2%).
    - Our deviations (labeled):
      D1. Futures -> ETF proxies: stocks = SPY (paper: ES futures), bonds =
      IEF (paper: Bloomberg US Aggregate index; IEF is 7-10y Treasury, a
      bit longer duration than the Agg). Trend universe = SPY, EFA, EEM,
      IEF, TLT, DBC, GLD (paper: 78 liquid futures across equities, rates,
      currencies, commodities). Broader than the task's DBC/GLD minimum to
      stay closer to the paper's multi-asset trend program.
      D2. Carry proxy: paper carry = futures-implied carry (basis/funding).
      We use trailing 252-trading-day total return of the asset minus
      trailing 252-day total return of SHY (short-Treasury cash proxy), as
      an ETF-observable "paid to participate" proxy.
      D3. Financing / cash leg (Nov 20, 2026 cash-leg fix): the cash
      leg — the uninvested remainder 1 - sum(B) — earns the 3-month
      T-bill rate via the synthetic TBILL total-return series from
      FRED DTB3 (same PIT-fixed construction as strategy_ivy.py /
      strategy_kalmantrend.py; BIL the fund starts 2007-05-30, after
      this strategy's 2007-01-31 start, so the synthetic preserves the
      full window). The remainder is usually NEGATIVE (leverage ~3.8x
      invested gross): a negative TBILL weight means the leverage is
      financed at the T-bill rate. The paper's cash earns LIBOR-50bps
      (Appendix, Margin Assumptions: "all cash (idle cash + cash
      posted for derivatives margin) earn the same LIBOR - 50bps" —
      verified from the paper Nov 20, 2026); the library uses the
      DTB3 T-bill rate instead (labeled gap: the LIBOR-minus-T-bill
      spread less 50bps, small). Instrument-level financing (paper:
      bonds LIBOR+50bps, trend LIBOR+100bps) and 5bps per-trade costs
      are still NOT modeled. SHY remains the carry-proxy reference
      only — it is not the cash leg. Before the fix the remainder
      earned flat 0%: runner rptrend_full 19.30%/1.10/-30.85% ->
      15.91%/0.91/-34.33% (2007-01-31 -> 2026-11-20); standalone
      20.03%/1.16/-47.50% -> 15.99%/0.92/-49.09%. The ~3.4-4.0pp
      CAGR cost is the T-bill rate charged on ~2.2x average net
      borrowing — the paper's own figures include financing, so this
      moves our figures toward the paper's.
      D4. Vol target uses trailing 52w covariance of daily sleeve returns;
      paper's realized vol ran ~16.2% on a 15% target; same expected here.
      D5. Sleeves with <0.5% trailing annualized vol (e.g. a fully-flat
      trend sleeve during its warmup year) are excluded from that month's
      ERC solve instead of breaking it; the solver also falls back to
      inverse-vol weights if the fixed-point iteration degenerates.
    - Validation: see WHERE TO FIND RESULTS.

ALGORITHM INTUITION:
  Classic risk parity failed in 2022 because stocks and bonds fell
  together -- the negative correlation the whole construction relies on
  flipped sign. Trend-following is the natural third sleeve: it adapts to
  whatever is trending (it can be short duration when bonds are falling),
  and its correlation to stocks is often MORE negative than the stock-bond
  correlation. The carry filter fixes trend-following's Achilles heel
  (reversal whipsaws that cost more than the trend pays): only take a
  position when the market pays you to hold it -- long with positive trend
  and positive carry, short with negative trend and negative carry.

WHEN IT WORKS:
  Correlation-regime breaks (2022-style: stocks and bonds down together)
  where the trend sleeve shorts the losers; sustained multi-asset trends
  with positive carry (pre-2010, 2022).

WHEN IT DOESN'T:
  Muted, range-bound markets (2010s): trend sleeve churns and the strategy
  hugs the stock+bond baseline; sharp V-reversals where the carry filter
  keeps the trend sleeve flat through the snapback.

PAPER-UNIQUE ITEMS:
  - Three-sleeve EQUAL RISK CONTRIBUTION (not inverse-vol): long-only
    weights minimizing squared deviations of risk contributions, solved
    with SLSQP on the 52-week daily-return covariance (a plain fixed-point
    iteration can flip sleeve weights negative when a risk contribution
    goes negative, e.g. 2022 -- the paper's sleeves are long-only).
  - 15% portfolio vol target applied by SCALING the ERC weights (leverage
    allowed; paper mean weights 64/251/54 -- this is a levered strategy).
  - Trend leg entry rule: sign(200d MA) must agree with sign(carry);
    disagreement or zero carry -> flat. Inverse-52w-vol weighting within
    the trend sleeve, then the whole sleeve is vol-scaled to the 15%
    target on trailing 52w vol (capped 3x) -- the paper tunes the trend
    program's vol to match the portfolio's risk profile (their sleeve
    vols: 15.4% vanilla / 15.6% optimized).
  - 52-week lookback for both the ERC covariance and the trend-sleeve
    vol/carry windows.
  - Cash leg: the uninvested remainder (1 - sum(B)) earns the 3-month
    T-bill rate (synthetic TBILL from FRED DTB3; paper: cash at
    LIBOR-50bps, Appendix Margin Assumptions). Usually negative —
    leverage financed at the T-bill rate. SHY is the carry-proxy
    reference only, not the cash leg (Nov 20, 2026 cash-leg fix).

DRAWDOWN ANATOMY:
  (Observed from our ETF-proxy backtest, rptrend_full, 2007-01-31 ->
  2026-11-20, AFTER the Nov 20, 2026 cash-leg fix: 15.99% CAGR / 0.92
  Sharpe / -49.09% MaxDD / 17.3% vol / 380% avg invested gross exposure
  (602% incl. the TBILL financing leg). All episodes observed, none
  inferred. Pre-fix figures for comparison: 20.03% / 1.16 / -47.50%.)
  1. Sep 2021 -> Oct 2023, -49.09% (NOT yet recovered as of Nov 2026).
     The 2022 joint stock/bond crash hitting ~3.8x levered ERC sleeves:
     the bonds sleeve (highest ERC weight from low trailing vol) rode
     the fastest bond drawdown in history; the carry-trend sleeve
     gained +26.0% in 2022 but could not offset levered duration
     losses, then gave back -14.8% in 2023 as trends reversed. The
     T-bill financing leg deepened the trough vs pre-fix (-47.50% to
     Mar 2023, recovered Oct 2025) and delayed the recovery: the
     financing drag compounds through the drawdown. Lesson: vol-target
     leverage calibrated on trailing vol de-risks slowly into a
     vol-regime change; the paper's 2022 diversification story holds
     at the sleeve level, but leverage dominates at the portfolio
     level — and financing costs make that dominance worse, not better.
  2. Jan -> Feb 2018, -23.53% (recovered May 2019). Volmageddon: the
     vol spike crushed the levered RP sleeves; the trend sleeve
     finished 2018 at +1.0%, whipsawed by the V-shape (long equities
     into the spike, flat through the snapback).
  3. Mar -> Oct 2008, -23.18% (recovered Nov 2009). GFC: the levered
     sleeves rode the equity drawdown into the October waterfall; the
     trend sleeve's crisis gains were not enough to offset ~3.5x
     leverage.
  (rptrend_notrend worst: Dec 2021 -> Oct 2023, -47.09%: same 2022 episode
  without the trend cushion; its COVID episode, Mar 2020, was -32.77%.)

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename --
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Cash-leg fix trial (Nov 20, 2026, runner FILE_FILTER, panel through
    2026-11-20): rptrend_full 19.30%/1.10/-30.85% (pre-fix) ->
    15.91%/0.91/-34.33% (post-fix); rptrend_notrend 16.60%/0.96/-40.08%
    -> 13.44%/0.78/-40.66%. NOTE: the runner's MaxDD column for this
    strategy is suspect (see spec §11: code-verified -49.09% / -47.09%
    vs runner -34.33% / -40.66%) — a pre-existing runner-path
    discrepancy, unchanged by the cash-leg fix.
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

DIFFERENCE vs strategy_riskparitytf.py (Clare et al. / AllocateSmartly):
  That file is a DIFFERENT specification and is NOT duplicated here:
  inverse-volatility (1/sigma) risk parity sizing, a 10-month moving-average
  gate per sleeve (weight -> cash when below), and weights capped at 1.0
  (never levered). This file implements the Bhansali spec: covariance-based
  EQUAL RISK CONTRIBUTION across sleeves, a 15% portfolio vol target
  achieved with leverage, and a carry-filtered (trend AND carry must agree)
  trend sleeve. Both share the "risk parity + trend" name but differ in
  every construction detail.
"""

import os

import numpy as np
import pandas as pd

from algo import Algo
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["DBC", "EEM", "EFA", "GLD", "IEF", "SHY", "SPY", "TLT"],
    "fmp": [],
    "fred": ["DTB3"],
    "parquet": [],
    "csv": [],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")

# ============================================================
# BHANSALI RISK PARITY + CARRY-FILTERED TREND — MODE REGISTRY
# ============================================================
BHANSALI_MODE_REGISTRY = {
    "rptrend_full": {
        "label": "Bhansali Risk Parity + Carry-Filtered Trend (3 sleeves)",
        "sleeves": ["stocks", "bonds", "trend"],
        "tickers": {
            "stocks": "SPY",
            "bonds": "IEF",
            "cash": "SHY",
            "cash_leg": "TBILL",
            "trend": ["SPY", "EFA", "EEM", "IEF", "TLT", "DBC", "GLD"],
        },
        "citation": (
            "Bhansali et al., J. Alternative Investments 2025: risk parity "
            "across stocks/bonds/carry-trend, equal vol contribution, 52w "
            "covariance, 15% vol target; trend = 200d MA + carry filter "
            "(long only if trend>0 and carry>0; short only if trend<0 and "
            "carry<0); 1999-2023 paper: 10.41% CAGR / 0.71 Sharpe"
        ),
    },
    "rptrend_notrend": {
        "label": "Bhansali Risk Parity, stocks+bonds only (baseline)",
        "sleeves": ["stocks", "bonds"],
        "tickers": {
            "stocks": "SPY",
            "bonds": "IEF",
            "cash": "SHY",
            "cash_leg": "TBILL",
            "trend": ["SPY", "EFA", "EEM", "IEF", "TLT", "DBC", "GLD"],
        },
        "citation": (
            "Bhansali et al. 2025 baseline: risk parity across stocks/bonds "
            "only, equal vol contribution, 52w covariance, 15% vol target; "
            "1999-2023 paper: 8.46% CAGR / 0.56 Sharpe"
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"BhansaliRiskParityTrend": ["rptrend_full", "rptrend_notrend"]}

# ETF proxies for the paper's futures-based sleeves (per-mode "tickers"
# roles in BHANSALI_MODE_REGISTRY: stocks SPY = S&P 500 E-mini futures;
# bonds IEF = Bloomberg US Aggregate; cash SHY = carry-proxy reference;
# trend = liquid multi-asset ETFs for the paper's 78 liquid futures).

VOL_TARGET = 0.15  # paper: all portfolios target 15% volatility
COV_LOOKBACK_DAYS = 252  # paper: 52-week lookback for covariance/volatility
TREND_MA_DAYS = 200  # paper: 200-day moving average for the trend signal
CARRY_LOOKBACK_DAYS = 252  # trailing window for the carry proxy


# ============================================================
# SYNTHETIC T-BILL CASH LEG (Nov 20, 2026 cash-leg fix)
# ============================================================
# Same PIT-fixed construction as strategy_ivy.py /
# strategy_kalmantrend.py (which matches strategy_shu_jump.py):
# monthly simple return = (DTB3 annualized %) / 12, spread evenly
# (geometric) across the month's trading days, accruing at the rate
# observed at the end of month m-1 — the rate actually known when
# month m begins. BIL the fund starts 2007-05-30, after this
# strategy's 2007-01-31 start, so the synthetic preserves the full
# window. Validated Nov 2026 (ivy): 1.52% CAGR vs BIL's 1.39% over
# 2007-05-30 -> 2026-11-10 (gap ~ BIL's expense ratio; the synthetic
# series carries no fund fee).
from functools import lru_cache


@lru_cache(maxsize=1)
def _load_dtb3():
    """Daily 3-month T-bill rate (annualized %, FRED DTB3), local cache."""
    from data_loader import load_fred_with_fallback

    dtb3 = load_fred_with_fallback("DTB3", csv_path=os.path.join(DATA, "fred_cache.csv"), force_local=True)
    if dtb3 is None or dtb3.dropna().empty:
        raise ValueError("FRED DTB3 unavailable — cannot build T-bill leg.")
    return dtb3.ffill()


def _synthetic_tbill_prices(dates: pd.DatetimeIndex, dtb3: pd.Series) -> pd.Series:
    """Daily synthetic T-bill total-return price series (see above)."""
    dtb3 = dtb3.reindex(dates).ffill().bfill()
    me = dtb3.dropna(how="all").groupby(dtb3.dropna(how="all").index.to_period("M")).tail(1)
    me.index = pd.DatetimeIndex(me.index).to_period("M").to_timestamp("M")
    monthly_ret = me / 100.0 / 12.0
    # Shift by one month: month m's accrual uses month m-1's month-end
    # rate. The first month has no prior rate; the bfill below covers
    # that single edge month.
    monthly_ret = monthly_ret.set_axis(monthly_ret.index.to_period("M")).shift(1)
    monthly_ret.index = monthly_ret.index.to_timestamp("M")
    month_end = dates.to_period("M").to_timestamp("M")
    months = pd.DatetimeIndex(sorted(set(month_end)))
    r_m = monthly_ret.reindex(months).ffill().bfill()
    n_days = month_end.value_counts()
    r_m_day = r_m.reindex(month_end).to_numpy()
    n_day = n_days.reindex(month_end).to_numpy()
    r_d = (1.0 + r_m_day) ** (1.0 / n_day) - 1.0
    return pd.Series(1.0 + r_d, index=dates).cumprod()


# ============================================================
# EQUAL-RISK-CONTRIBUTION SOLVER (long-only, SLSQP)
# ============================================================
def _erc_weights(cov: np.ndarray) -> np.ndarray:
    """Weights w (sum 1, w >= 0) with equal volatility contribution.

    Minimizes sum of squared deviations of risk contributions from their
    mean, subject to sum(w)=1 and w>=0. The paper's sleeves are long-only
    instruments (the trend sleeve shorts internally); a plain fixed-point
    iteration can flip sleeve weights negative when a risk contribution
    goes negative (e.g. 2022), so a constrained solve is required.
    Falls back to inverse-vol weights if the optimizer fails.
    """
    from scipy.optimize import minimize

    n = cov.shape[0]
    vols = np.sqrt(np.maximum(np.diag(cov), 1e-16))
    w0 = 1.0 / vols
    w0 /= w0.sum()
    if n == 1:
        return np.ones(1)

    def _obj(w):
        port_var = float(w @ cov @ w)
        if port_var <= 0:
            return 1e6
        rc = w * (cov @ w) / np.sqrt(port_var)
        t = rc.mean()
        return float(np.sum((rc - t) ** 2))

    res = minimize(
        _obj,
        w0,
        method="SLSQP",
        bounds=[(0.0, None)] * n,
        constraints={"type": "eq", "fun": lambda w: w.sum() - 1.0},
        options={"maxiter": 500, "ftol": 1e-14},
    )
    if res.success and np.all(res.x >= -1e-9):
        w = np.maximum(res.x, 0.0)
        s = w.sum()
        if s > 0:
            return w / s
    return w0


# ============================================================
# BHANSALI RISK PARITY + CARRY-FILTERED TREND
# ============================================================
class BhansaliRiskParityTrend(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "BhansaliRiskParityTrend":
        key = mode.lower()
        if key not in BHANSALI_MODE_REGISTRY:
            raise ValueError(f"Unknown BhansaliRPTrend registry mode: {mode}")
        cfg = BHANSALI_MODE_REGISTRY[key].copy()
        return BhansaliRiskParityTrend(
            sleeves=kwargs.pop("sleeves", cfg["sleeves"]),
            tickers=kwargs.pop("tickers", cfg["tickers"]),
            mode=key,
            **kwargs,
        )

    def __init__(self, sleeves, mode="rptrend_full", tickers=None, **kwargs):
        # 252 trading days of daily history needed for the ERC covariance
        # and the trend-sleeve signals; 14 months is a safe buffer.
        super().__init__(min_history_months=14, **kwargs)
        self.sleeves = list(sleeves)
        self.mode = mode
        self.include_trend = "trend" in self.sleeves
        t = dict(tickers) if tickers is not None else dict(BHANSALI_MODE_REGISTRY[mode]["tickers"])
        self.tickers = t
        self.stock = t["stocks"]
        self.bond = t["bonds"]
        self.cash = t["cash"]
        # "cash" (SHY) is the CARRY-PROXY reference only (see
        # _trend_sleeve_returns). The cash LEG — the uninvested remainder
        # 1 - sum(B) — earns the 3-month T-bill rate via the synthetic
        # TBILL series (Nov 20, 2026 cash-leg fix; was flat 0%).
        self.cash_leg = t.get("cash_leg", "TBILL")
        self.trend_universe = list(t["trend"])

        self.all_assets = sorted(set([self.stock, self.bond, self.cash] + self.trend_universe))
        # Final investable columns; the TBILL cash leg is appended in
        # run_daily_direct as 1 - sum(invested) (negative when levered:
        # leverage financed at the T-bill rate, per the paper's
        # LIBOR-50bps cash assumption).
        self.investable = sorted(set([self.stock, self.bond] + self.trend_universe))
        self._start_date = None

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.all_assets if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")
        need_days = COV_LOOKBACK_DAYS + 5  # covariance window + buffer
        valid_dates = []
        for asset in self.all_assets:
            s = prices_daily[asset].dropna()
            if len(s) < need_days:
                raise ValueError(f"{asset} has only {len(s)} daily observations; {need_days} required.")
            valid_dates.append(s.index[need_days - 1])
        return max(valid_dates)

    # --------------------------------------------------------
    # CARRY-FILTERED TREND SLEEVE (monthly signals -> daily series)
    # --------------------------------------------------------
    def _trend_sleeve_returns(self, prices_daily: pd.DataFrame):
        """Build the carry-optimized trend sleeve daily return series.

        At each month-end t (using data through t only):
          trend_i  = sign(close_i(t) - 200d MA_i(t))
          carry_i  = 252d total return of i minus 252d total return of SHY
          pos_i    = +1 if trend>0 and carry>0; -1 if trend<0 and carry<0;
                     0 otherwise (flat)
          w_i      = pos_i * (1/vol_i) / sum_j |pos_j * (1/vol_j)|
                     (vol = 252d daily stdev)
        Returns (sleeve_rets_daily, internal_weights_monthly).
        """
        px = prices_daily[self.trend_universe].copy()
        cash = prices_daily[self.cash]

        rets_d = px.pct_change(fill_method=None)
        ma200 = px.rolling(TREND_MA_DAYS, min_periods=TREND_MA_DAYS).mean()
        vol252 = rets_d.rolling(COV_LOOKBACK_DAYS, min_periods=COV_LOOKBACK_DAYS).std() * np.sqrt(252)
        # Carry proxy: trailing 252d total return minus trailing 252d cash return.
        tot252 = px / px.shift(CARRY_LOOKBACK_DAYS) - 1.0
        cash252 = cash / cash.shift(CARRY_LOOKBACK_DAYS) - 1.0
        carry = tot252.sub(cash252, axis=0)

        month_ends = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).index

        W = pd.DataFrame(0.0, index=month_ends, columns=self.trend_universe)
        for t in month_ends:
            if t not in ma200.index:
                continue
            trend_sign = np.sign(px.loc[t] - ma200.loc[t])
            carry_sign = np.sign(carry.loc[t])
            pos = pd.Series(0.0, index=self.trend_universe)
            long_ok = (trend_sign > 0) & (carry_sign > 0)
            short_ok = (trend_sign < 0) & (carry_sign < 0)
            pos[long_ok] = 1.0
            pos[short_ok] = -1.0
            v = vol252.loc[t].replace(0, np.nan)
            score = pos / v
            denom = score.abs().sum()
            if denom > 0 and np.isfinite(denom):
                W.loc[t] = score / denom
            # else: all flat -> sleeve earns 0 that month

        # Convention A: weights decided at close t apply from open t+1.
        combined = W.index.union(px.index).sort_values()
        W_d = W.reindex(combined).ffill().shift(1).reindex(px.index).fillna(0.0)
        r_unscaled = (W_d * rets_d.fillna(0.0)).sum(axis=1)

        # Vol-scale the sleeve to the 15% target (paper: "the volatility of
        # such programs can be tuned to match the risk and reward profile";
        # paper sleeve vols were 15.4%/15.6%). Trailing 52w vol, PIT;
        # capped at 3x; flat when the unscaled sleeve has <0.5% vol.
        rvol = r_unscaled.rolling(COV_LOOKBACK_DAYS, min_periods=COV_LOOKBACK_DAYS).std() * np.sqrt(252)
        SV = pd.Series(0.0, index=month_ends)
        for t in month_ends:
            if t in rvol.index:
                v = rvol.loc[t]
                if np.isfinite(v) and v > 0.005:
                    SV.loc[t] = min(VOL_TARGET / v, 3.0)
        Ws = W.mul(SV, axis=0)
        Ws_d = Ws.reindex(combined).ffill().shift(1).reindex(px.index).fillna(0.0)
        sleeve_rets = (Ws_d * rets_d.fillna(0.0)).sum(axis=1)
        return sleeve_rets, Ws

    # --------------------------------------------------------
    # MONTHLY RISK-PARITY WEIGHTS (equal risk contribution, 15% target)
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        px = prices_daily[[self.stock, self.bond]]
        rets_d = px.pct_change(fill_method=None)

        sleeve_rets = {"stocks": rets_d[self.stock], "bonds": rets_d[self.bond]}
        W_trend = None
        if self.include_trend:
            trend_rets, W_trend = self._trend_sleeve_returns(prices_daily)
            sleeve_rets["trend"] = trend_rets

        sleeve_names = self.sleeves
        S = pd.DataFrame({k: sleeve_rets[k] for k in sleeve_names})

        month_ends = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).index
        cols = self.investable
        B = pd.DataFrame(0.0, index=month_ends, columns=cols)

        for t in month_ends:
            hist = S.loc[:t].tail(COV_LOOKBACK_DAYS)
            if len(hist) < COV_LOOKBACK_DAYS:
                continue  # warmup: no position
            vols = hist.std() * np.sqrt(252)
            # A sleeve with <0.5% trailing vol is effectively flat (e.g. the
            # trend sleeve during its warmup year) and would break the ERC
            # solve; exclude it for that month (D5).
            live = [s for s in sleeve_names if vols[s] > 0.005 and np.isfinite(vols[s])]
            if not live:
                continue
            cov = np.cov(hist[live].values, rowvar=False)
            if cov.ndim == 0:
                cov = np.array([[cov]])
            w_erc = _erc_weights(np.atleast_2d(cov))
            cov2 = np.atleast_2d(cov)
            # cov is DAILY: annualize the ERC portfolio vol before scaling
            # to the 15% target (un-annualized here = ~25x over-leverage).
            port_vol_ann = np.sqrt(float(w_erc @ cov2 @ w_erc)) * np.sqrt(252)
            lever = VOL_TARGET / port_vol_ann if port_vol_ann > 0 else 0.0
            for s, w in zip(live, w_erc, strict=False):
                w_sleeve = w * lever
                if s == "stocks":
                    B.loc[t, self.stock] = w_sleeve
                elif s == "bonds":
                    B.loc[t, self.bond] = w_sleeve
                elif s == "trend":
                    iw = W_trend.loc[t] if t in W_trend.index else None
                    if iw is not None:
                        # NOTE: += not = : the trend universe contains SPY/IEF,
                        # which already hold the stocks/bonds sleeve weights
                        # above; the trend sleeve's internal positions add.
                        B.loc[t, self.trend_universe] += w_sleeve * iw.values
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
        # Cash leg (Nov 2026 fix): the uninvested remainder earns the
        # 3-month T-bill rate via the synthetic TBILL total-return series
        # from FRED DTB3 (see _synthetic_tbill_prices). Fails loudly if
        # DTB3 is missing — never silently degrades to zero-yield cash.
        tbill_px = _synthetic_tbill_prices(px.index, _load_dtb3())
        X_d[self.cash_leg] = tbill_px.pct_change(fill_method=None).add(1.0).fillna(1.0)

        # Convention A (repo standard): B_d[t] carries the weights decided
        # at close t; the runner's B.shift(1) applies the one-day execution
        # lag. Do NOT pre-shift here.
        combined_index = monthly_weights.index.union(px.index).sort_values()
        B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)
        B_d = B_d.fillna(0.0).reindex(columns=self.investable)
        # Cash remainder: 1 - sum(invested). Positive = idle cash earning
        # the T-bill rate; negative = leverage financed at the T-bill
        # rate (paper: all cash earns LIBOR-50bps, Appendix, Margin
        # Assumptions; the library uses the DTB3 T-bill rate per the
        # Nov 19 cash-leg principle — see docstring D3).
        B_d[self.cash_leg] = 1.0 - B_d.sum(axis=1)

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)


# ============================================================
# MAIN (smoke validation)
# ============================================================
from taa_common.metrics import drawdown_episodes_top_n as _drawdown_episodes


def main():
    import sys

    sys.path.insert(0, ".")
    from data_loader import load_prices_with_fallback
    from utils_plotting import compute_stats

    tickers = sorted(set(BhansaliRiskParityTrend.from_registry("rptrend_full").all_assets))
    print("Loading prices (local cache first)...", flush=True)
    prices = load_prices_with_fallback(tickers, force_local=True)

    for mode in ["rptrend_full", "rptrend_notrend"]:
        print(f"\n>>> Running: {mode}")
        algo = BhansaliRiskParityTrend.from_registry(mode)
        res = algo.run(prices)

        invested = res.B.sum(axis=1)
        first_active = invested[invested.abs() > 1e-12].index[0]
        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).loc[first_active:]
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        avg_gross = res.B.abs().sum(axis=1).loc[first_active:].mean()
        print(
            f"Window: {equity.index[0].date()} -> {equity.index[-1].date()} | "
            f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
            f"MaxDD: {stats['MaxDD']:.2%} | Vol: {stats['Vol']:.2%} | "
            f"Avg gross exposure: {avg_gross:.0%}"
        )
        for peak, trough, depth in _drawdown_episodes(equity):
            print(f"  DD episode: peak {peak.date()} -> trough {trough.date()} ({depth:.2%})")


if __name__ == "__main__":
    main()
