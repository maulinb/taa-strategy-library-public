#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Wang "trend_vol_target" (financial-agent / fa-quant 1.3.0, Medium Nov 2, 2026).

A weekly volatility-targeted trend strategy over 11 ETFs. At each week's
last trading day, every ETF gets a trend signal equal to the mean over
lags (21, 63, 126, 252 sessions) of sign(close_t / close_{t-lag} - 1),
clipped below at 0. Volatility is the EWMA (halflife 42 sessions)
standard deviation of daily returns, annualized. Only ETFs with a
positive signal, positive finite vol, no missing values in the trailing
126 return days, and no missing closes in the trailing 253 sessions are
eligible. Raw scores signal/vol are scaled so the portfolio's ex-ante
volatility (126-day sample covariance, annualized) equals the 12%
target, each weight capped at 25%; if the capped weights sum above 1
they are normalized, and the residual is cash. Weights decided at a
week-end close apply from the next trading day.

SOURCE:
  - Author/source: Wang, "trend_vol_target" strategy in the
    financial-agent (fa-quant 1.3.0) project, Medium article Nov 2,
    2026. Code repository: https://github.com/BichengWang/financial-agent
    (strategy source: src/financial_agent/quant/strategies/trend.py;
    frozen configuration: examples/quant/paper.toml). The rule below
    was verified by the parent agent against both files before this
    build; this file restates the rule in the implementer's
    own words.
  - Replication status: VERIFIED RULE, FROZEN CONFIG (not a published
    academic paper — a practitioner open-source strategy; the
    "published" figures below are the author's own backtests).
    Verdict on promotion: Sharpe replicates almost exactly (0.75 vs
    0.740), drawdown is shallower than published (-13.95% vs -16.533%),
    CAGR is +0.67pp higher — all consistent with our window starting
    ~1 year later (253-session warmup after DBC inception) and missing
    the author's 2006–early-2007 stretch. The window mismatch is
    disclosed, not claimed as an exact-window match.
  - What was implemented:
    - Universe (11 ETFs): SPY, QQQ, IWM, EFA, EEM, TLT, IEF, LQD, GLD,
      DBC, VNQ. All exist in data/taa_prices.csv (daily, through
      2026-10-30). Prices are Yahoo adjusted closes (total return).
    - Weekly signals: at each week's last trading day (last session
      of each Monday-start week), using daily closes. Signal per ETF =
      mean over lags (21, 63, 126, 252 sessions) of
      sign(close_t / close_{t-lag} - 1), clipped below at 0
      (negative means become 0 and are therefore ineligible).
      Warmup 253 sessions (a signal needs closes at t-252).
    - Vol = EWMA std of daily returns, halflife 42 sessions,
      annualized x sqrt(252) (pandas ewm, default adjust=True).
    - Eligible: signal > 0, vol > 0 and finite, no missing values in
      the trailing 126 return days, no missing closes in the trailing
      253 sessions.
    - raw_i = signal_i / vol_i; portfolio variance =
      raw' . (126-day sample covariance x 252) . raw;
      w_i = min(raw_i x 0.12 / sqrt(variance), 0.25); if sum(w) > 1,
      normalize to sum 1; residual is cash (0 return in our math).
    - Frozen params from paper.toml: target_vol = 0.12,
      max_weight = 0.25. The factory defaults (0.10 / 0.30) are NOT
      the frozen variant and are NOT used here.
    - Execution: weights decided at week-end close apply from the
      next trading day (single B_d.shift(1) in returns, Convention A).
    - Costs: the author's sims used 2bp half-spread + 3bp slippage
      per side; implemented here as turnover x 5bp one-way, where
      turnover is the one-way traded fraction (half the sum of
      absolute weight changes, as in strategy_carter12.py).
    - No weights before warmup complete (no zero-filling).
  - Our deviations / assumptions:
    - Author's 2% cash buffer: OMITTED in return math and documented
      here (immaterial: it would scale all weights by 0.98).
    - Whole-share rounding: omitted (fractional weights; immaterial
      at portfolio scale).
    - Residual cash earns 0 return here (no T-bill leg); the author's
      treatment of idle cash is not specified in the frozen config.
    - All-NaN panel rows (US market holidays when the market was fully
      closed, plus stub weekend/future rows) are dropped before return
      math, as in strategy_carter12.py. Without this, pct_change
      zeroes multi-day returns spanning holidays.
    - Week definition: Monday-start calendar weeks; the signal date is
      the last trading session in each week (normally Friday).
    - EWMA vol uses pandas ewm(halflife=42).std() (adjust=True); the
      author's code uses the same EWMA family, and small adjust/bias
      choices move vol by <1% relative.
    - Covariance window: the 126 daily return observations ending on
      the signal date, inclusive (sample covariance, ddof=1, x 252).
  - Validation: published (author backtests; windows differ from ours
    — see below, do NOT claim an exact match): full-period backtest
    2006-02-06 to 2026-10-12: CAGR 5.625%, net Sharpe 0.740,
    MaxDD 16.533%, turnover 14.375x/yr. Frozen walk-forward
    out-of-sample (to Oct 27, 2026): Sharpe 0.704, MaxDD 13.7%,
    return 5.3%/yr vs SPY 13.5%/yr. Our window starts after the
    253-session warmup once all 11 ETFs exist (DBC starts 2006-02-06,
    so first signals fall in early 2007) — our window is reported
    explicitly in __main__ output and in WHERE TO FIND RESULTS, and
    must not be presented as the published window.
  - Validation (this build, first run Nov 3, 2026; window
    2007-02-09 -> 2026-10-30, first signal 2007-02-09, 1007 nonzero
    signal weeks, 5bp one-way costs, single shift in returns, holiday
    rows dropped): CAGR 6.29% / Sharpe 0.75 / MaxDD -13.95%, turnover
    7.88x/yr one-way (15.75x/yr on a gross sum|dW| basis). SPY same
    window: CAGR 10.79% / Sharpe 0.55 / MaxDD -55.19%. vs published
    full-period (2006-02-06 -> 2026-10-12): CAGR 5.625% / Sharpe 0.740 /
    MaxDD 16.533% / turnover 14.375x/yr. The Sharpe matches to 0.01
    and CAGR is +0.67pp higher; MaxDD is 2.6pp shallower, consistent
    with our window starting a year later (missing the author's
    2006-early-2007 stretch) and with cost/definition details.
    Turnover matches on the gross basis (15.75 vs 14.375), so the
    author's 14.375x/yr is most plausibly a gross (sum|dW|) count,
    not one-way — a definition difference, not a trading-frequency
    gap. Calendar years: 2008 +3.56% (intra-year MaxDD -12.08%),
    2020 +9.21%, 2022 -7.38%; only losing calendar years in-window
    are 2015 (-5.63%) and 2018 (-5.62%).
  - Validation (promotion re-run Nov 8, 2026, root file): full data
    through 2026-11-06 gives 6.14%/0.74/-13.95% (1008 nonzero signal
    weeks; window 2007-02-09 -> 2026-11-06). Truncating the panel to
    the sandbox vintage (2026-10-30) reproduces 6.28%/0.75/-13.95%
    vs the sandbox's 6.29%/0.75/-13.95% — a 0.01pp CAGR rounding-level
    difference, consistent with a price revision in the refreshed
    taa_prices.csv; Sharpe and MaxDD reproduce exactly, as does the
    1007-week count. The window-end drift is data-vintage drift, not
    a logic change.

ALGORITHM INTUITION:
  Trend persistence plus volatility targeting. The four-lag sign average
  is a robust trend vote: an ETF scores 1 only if it is up over every
  horizon from one month to one year, 0.5 if up on half the horizons,
  and 0 (ineligible) if down on balance. Dividing by EWMA vol turns
  that vote into a risk-scaled score, so a calm uptrend gets more
  capital than a violent one. Scaling the whole book to 12% ex-ante
  vol (through the 126-day covariance, so correlations count) keeps
  total risk roughly constant through regimes instead of letting it
  balloon in crises, and the 25% cap stops any single ETF — however
  calm and trendy — from dominating. The bet is that multi-horizon
  trend persists one more week, and that recent vol and correlation
  are usable forecasts of next week's risk.

WHEN IT WORKS:
  Persistent multi-horizon trends with contained vol: the signal stays
  near 1, vol stays low, and the 12% scaler levers the book up toward
  full investment (e.g. broad equity uptrends, gold/commodity runs).
  Crisis-risk-off transitions where vol spikes: the scaler cuts
  exposure before the worst drawdowns compound, and the covariance
  term penalizes correlated equity/bond selloffs together.
  Dispersed trends: several uncorrelated ETFs trend at once, so the
  covariance scaler allows larger total weights than a
  vol-only (diagonal) scaler would.
WHEN IT DOESN'T:
  Whipsaw / V-shaped reversals: a weekly cadence with a 252-day lag in
  the vote is slow to flip — it can hold a just-reversed trend through
  a sharp leg down, and the 42-session EWMA vol lags the spike, so the
  scaler cuts exposure after part of the loss. The author's OOS
  5.3%/yr vs SPY 13.5%/yr is the cost of that caution in a strong
  equity bull market: the vol target systematically underweights
  equities when they are calmly compounding, and cash earns nothing
  here. Correlated drawdowns (2022-style joint stock/bond falls):
  the covariance term helps, but every eligible asset can still fall
  together and the book has no short leg and no cash-yield offset.

PAPER-UNIQUE ITEMS:
  - Four-lag sign-average trend vote (21/63/126/252 sessions), not a
    single lookback and not a return magnitude — direction only, so a
    +30% run and a +1% run vote identically on that lag.
  - Signal clipped below at 0 and eligibility gated on signal > 0:
    downtrend assets are excluded outright, never shorted.
  - Risk scaling in two stages: signal/vol per asset, then a
    portfolio-level 12% vol target through the full 126-day sample
    covariance (correlations matter), then a 25% per-asset cap, then
    normalization if the sum exceeds 1.
  - Weekly rebalance on the last trading day of each week — faster
    than monthly TAA, slower than daily trend systems.
  - Frozen config (paper.toml) target_vol 0.12 / max_weight 0.25
    differs from factory defaults (0.10 / 0.30); the frozen variant
    is the one validated here.
  - Cost model 5bp one-way (2bp half-spread + 3bp slippage per side,
    per the author's sims) — heavier than the 2bp convention used by
    strategy_carter12.py, and material at ~14x/yr turnover.

DRAWDOWN ANATOMY (all [observed], window 2007-02-09 -> 2026-10-30,
5bp one-way costs, single shift in returns):
  - Mar 2022 - Nov 2023: -13.95% (peak 2022-03-08, trough 2023-11-09,
    recovered 2024-04-09; the worst episode). Cause: 2022
    inflation/rate-shock bear plus the grinding 2023 regime.
    Mechanism: the vol scaler cut exposure as vol spiked, but the
    trend vote kept re-entering equity/commodity legs on multi-horizon
    uptrends that then reversed, and the 2023 leg down (rates staying
    high) hit bonds again. Calendar 2022: -7.38%. Lesson: vol
    targeting caps the depth (SPY fell -55% peak-to-trough in-window)
    but cannot turn a joint stock/bond drawdown into a flat line.
  - Mar 2008 - Oct 2008: -12.08% (peak 2008-03-14, trough 2008-10-31,
    recovered 2009-09-10). Cause: GFC grinding bear. Mechanism: the
    book entered 2008 in trending equity/commodity legs and the weekly
    vote plus 252-day lag were slow to exit; the vol scaler limited
    the fall to roughly a quarter of SPY's. Full 2008 still finished
    +3.56% as the book rotated into Treasuries/gold into year-end.
  - Feb 2020 - Mar 2020: -10.17% (peak 2020-02-20, trough 2020-03-18,
    recovered 2020-07-29). Cause: COVID flash crash. Mechanism:
    weekly cadence — the vote held pre-crash trends through the
    fastest leg down, then the vol spike cut weights; re-entry on
    the rebound was quick enough that 2020 finished +9.21%.
    Lesson: weekly + 42-session EWMA vol cannot dodge a 4-week crash,
    it only sizes it.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv, row for
    strategy_trendvoltarget.py (Wang "trend_vol_target" — one row, one mode)
  - Spec: docs/specs/strategy_trendvoltarget.md (builder-grade, §4.4)
  - Full library run: data/final_summary_report.csv (after the next
    full-library run picks this file up)
  - Strategy-specific: this file's __main__ output (window, CAGR,
    Sharpe, MaxDD, turnover/yr, SPY same-window stats, worst
    drawdown peak/trough). No validation CSV is written by this file.
  - Plots: none (plots are a promotion-time artifact)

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
import sys

import numpy as np
import pandas as pd

_HERE = os.path.dirname(os.path.abspath(__file__))
# Root file: the repo root is this file's own directory (the sandbox copy
# used two dirname() levels because it lived in research/sandbox/).
_ROOT = _HERE
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from algo import Algo  # noqa: E402
from data.ensure_cache import ensure_cache  # noqa: E402
from result import AlgoResult  # noqa: E402

# Data sources: the runner downloads only yahoo + fmp names; fred series
# come from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["DBC", "EEM", "EFA", "GLD", "IEF", "IWM", "LQD", "QQQ", "SPY", "TLT", "VNQ"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["taa_prices.csv"],
}

DATA = os.path.join(_ROOT, "data")
TAA_PRICES = os.path.join(DATA, "taa_prices.csv")

LAGS = (21, 63, 126, 252)  # trend-vote lookbacks, sessions
WARMUP = 253  # sessions of closes needed before the first signal
COV_WINDOW = 126  # daily returns in the sample covariance
EWMA_HALFLIFE = 42  # sessions, vol EWMA halflife
TARGET_VOL = 0.12  # frozen paper.toml target (NOT factory default 0.10)
MAX_WEIGHT = 0.25  # frozen paper.toml cap (NOT factory default 0.30)
COST = 0.0005  # 5bp one-way (2bp half-spread + 3bp slippage per side)

_TICKERS = {
    "us_lc": "SPY",  # US large-cap equity
    "us_nasdaq": "QQQ",  # Nasdaq-100 equity
    "us_sc": "IWM",  # US small-cap equity
    "intl_dev": "EFA",  # developed ex-US equity
    "em": "EEM",  # emerging-markets equity
    "lt_treas": "TLT",  # long Treasury
    "int_treas": "IEF",  # intermediate Treasury
    "ig_credit": "LQD",  # investment-grade credit
    "gold": "GLD",  # gold
    "commod": "DBC",  # broad commodities
    "reit": "VNQ",  # US real estate
}

TRENDVOLTARGET_MODE_REGISTRY = {
    "trendvoltarget": {
        "tickers": _TICKERS,
        "label": (
            "Wang trend_vol_target (fa-quant frozen config): weekly "
            "4-lag sign-average trend vote, EWMA-42 vol scaling, 12% "
            "portfolio vol target via 126-day covariance, 25% cap"
        ),
        "citation": (
            "financial-agent / fa-quant 1.3.0, Medium Nov 2, 2026; "
            "frozen config examples/quant/paper.toml. Author backtest "
            "2006-02-06->2026-10-12: CAGR 5.625%, net Sharpe 0.740, "
            "MaxDD 16.533%, turnover 14.375x/yr."
        ),
    },
}

MODE_REGISTRY = TRENDVOLTARGET_MODE_REGISTRY


class TrendVolTarget(Algo):
    """Wang trend_vol_target: weekly vol-targeted multi-horizon trend."""

    PRICE_TYPE = "absolute"
    # SELF_LOADING: the runner passes no panel, so this loads its own
    # daily closes from data/taa_prices.csv (weekly signals need the
    # full daily history, including the 253-session warmup). A panel
    # passed to run_daily_direct is used as-is.
    SELF_LOADING = True

    @staticmethod
    def from_registry(mode="trendvoltarget", **kwargs):
        key = mode.lower()
        if key not in TRENDVOLTARGET_MODE_REGISTRY:
            raise ValueError(f"Unknown TrendVolTarget mode: {mode}")
        cfg = TRENDVOLTARGET_MODE_REGISTRY[key].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return TrendVolTarget(tickers=tickers, mode=key, **kwargs)

    def __init__(self, tickers, mode="trendvoltarget", **kwargs):
        super().__init__(min_history_months=12, **kwargs)
        self.tickers = dict(tickers)
        self.mode = mode
        self.universe = list(self.tickers.values())

    def required_tickers(self):
        return list(self.universe)

    def _load_prices(self):
        # Registered cache (data/ensure_cache.py: "taa_prices.csv" ->
        # pull_taa_prices.py); no-op returning data/taa_prices.csv while
        # the file exists and is non-empty, loud failure otherwise.
        path = ensure_cache("taa_prices.csv")
        if path is None or not os.path.exists(path) or os.path.getsize(path) == 0:
            raise RuntimeError(
                "[trendvoltarget] data/taa_prices.csv is missing or empty.\n"
                "Manual step: rebuild it via python3 data/pull_taa_prices.py, "
                "then re-run this strategy."
            )
        px = pd.read_csv(path, index_col=0, parse_dates=True)
        px = px.sort_index().astype(float)
        px = px[px.index.dayofweek < 5]  # trading days only
        missing = [t for t in self.universe if t not in px.columns]
        if missing:
            raise ValueError(f"taa_prices.csv missing columns: {missing}")
        px = px[self.universe]
        # Drop stub rows (weekends/holidays/future dates) where the whole
        # universe is NaN — they would otherwise become phantom week-ends.
        px = px.dropna(how="all")
        if px[self.universe].isna().all().any():
            empty = [t for t in self.universe if px[t].isna().all()]
            raise ValueError(f"taa_prices.csv has no data for: {empty}")
        return px

    def _compute_weekly_weights(self, px):
        cols = list(self.universe)
        rets = px.pct_change(fill_method=None)
        # EWMA vol, annualized (pandas ewm, halflife 42 sessions).
        vol = rets.ewm(halflife=EWMA_HALFLIFE).std() * np.sqrt(252.0)
        # Trend vote: mean over lags of sign(close_t/close_{t-lag} - 1).
        votes = [np.sign(px / px.shift(lag) - 1.0) for lag in LAGS]
        # DataFrame addition aligns on columns, so the sum/4 is the
        # per-ticker mean over the four lag votes.
        signal = (sum(votes) / len(votes)).clip(lower=0.0)

        # Signal dates: last trading session of each Monday-start week.
        week_start = px.index - pd.to_timedelta(px.index.dayofweek, unit="D")
        pos = pd.Series(np.arange(len(px)), index=px.index)
        sig_pos = pos.groupby(week_start).max().values

        B = pd.DataFrame(0.0, index=px.index[sig_pos], columns=cols)
        n_signals = 0
        for p in sig_pos:
            if p < WARMUP - 1:
                continue  # need closes at t-252 (253 sessions incl. t)
            date = px.index[p]
            close_win = px.iloc[p - (WARMUP - 1) : p + 1]
            ret_win = rets.iloc[p - (COV_WINDOW - 1) : p + 1]
            if close_win.isna().any().any() or ret_win.isna().any().any():
                continue  # missing-data gate: no weights this week
            sig = signal.iloc[p]
            v = vol.iloc[p]
            eligible = (sig > 0) & v.notna() & (v > 0) & np.isfinite(v)
            if not eligible.any():
                continue  # all-cash week (row stays zero)
            raw = pd.Series(0.0, index=cols)
            raw[eligible] = sig[eligible] / v[eligible]
            cov = ret_win[cols].cov() * 252.0  # sample cov, annualized
            var = float(raw.values @ cov.values @ raw.values)
            if not np.isfinite(var) or var <= 0:
                continue
            w = raw * (TARGET_VOL / np.sqrt(var))
            w = w.clip(upper=MAX_WEIGHT)
            tot = float(w.sum())
            if tot > 1.0:
                w = w / tot
            B.loc[date] = w
            n_signals += 1

        # Trim pre-history: drop signal rows before the first nonzero week.
        active = B.sum(axis=1) > 1e-12
        if not active.any():
            return B, 0
        first_sig = B.index[active][0]
        B = B.loc[first_sig:]
        return B, int(active.sum())

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0) -> AlgoResult:
        px = prices_daily if prices_daily is not None else self._load_prices()
        B_w, n_nonzero = self._compute_weekly_weights(px)
        self._n_nonzero_weeks = n_nonzero
        self._first_signal = B_w.index.min() if len(B_w) else None
        start = B_w.index.min()
        px = px.loc[start:].sort_index()
        cols = list(self.universe)
        X_d = px[cols].pct_change(fill_method=None).add(1.0).fillna(1.0)
        # Convention A: B_d[t] holds the weights DECIDED at close t
        # (unshifted). The single execution lag is applied once, in the
        # returns: positions decided at week-end close earn returns from
        # the next trading day. NOT double-shifted.
        B_d = B_w.reindex(px.index).ffill().fillna(0.0)
        B_s = B_d.shift(1).fillna(0.0)
        turnover = B_s.diff().abs().sum(axis=1).fillna(0.0) / 2.0
        port = (B_s * (X_d - 1.0)).sum(axis=1) - turnover * COST
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        res.turnover_ = turnover
        res.port_rets_ = port
        return res

    def run(self, S=None, n_jobs=1, log_progress=True):
        return self.run_daily_direct(S)


__all__ = ["TrendVolTarget", "TRENDVOLTARGET_MODE_REGISTRY", "MODE_REGISTRY"]


def _fallback_stats(equity):
    """CAGR/Sharpe/MaxDD from an equity curve (used if utils_plotting is unavailable)."""
    eq = equity.dropna()
    years = (eq.index[-1] - eq.index[0]).days / 365.25
    cagr = float(eq.iloc[-1] / eq.iloc[0]) ** (1.0 / years) - 1.0
    rets = eq.pct_change(fill_method=None).dropna()
    sharpe = float(rets.mean() / rets.std() * np.sqrt(252.0)) if rets.std() > 0 else float("nan")
    dd = eq / eq.cummax() - 1.0
    return {"CAGR": cagr, "Sharpe": sharpe, "MaxDD": float(dd.min())}


def _worst_dd(equity):
    dd = equity / equity.cummax() - 1.0
    trough = dd.idxmin()
    peak = equity.loc[:trough].idxmax()
    return float(dd.min()), peak.date(), trough.date()


def main():
    import warnings

    warnings.filterwarnings("ignore")
    try:
        from utils_plotting import compute_stats

        def stats(eq):
            return compute_stats(eq)
    except Exception:
        stats = _fallback_stats

    for mode in TRENDVOLTARGET_MODE_REGISTRY:
        print(f"\n--- {mode}: {TRENDVOLTARGET_MODE_REGISTRY[mode]['label']} ---", flush=True)
        algo = TrendVolTarget.from_registry(mode)
        res = algo.run(None)
        port = res.port_rets_.dropna()
        eq = (1.0 + port).cumprod()
        eq.index = pd.to_datetime(eq.index)

        s = stats(eq)
        spy = algo._load_prices()["SPY"]
        spy_eq = (1.0 + spy.pct_change(fill_method=None).fillna(0.0)).cumprod().loc[eq.index]
        spy_s = stats(spy_eq / spy_eq.iloc[0])

        years = (eq.index[-1] - eq.index[0]).days / 365.25
        turnover_yr = float(res.turnover_.sum() / years) if years > 0 else float("nan")
        wdd, wpeak, wtrough = _worst_dd(eq)
        avg_w = float(res.B[res.B.sum(axis=1) > 1e-12].sum(axis=1).mean())

        print(f"  window        {eq.index[0].date()} -> {eq.index[-1].date()}")
        print(
            f"  first signal  {algo._first_signal.date() if algo._first_signal is not None else None} "
            f"({algo._n_nonzero_weeks} nonzero signal weeks)"
        )
        print(f"  full window   CAGR {s['CAGR']:7.2%}  Sharpe {s['Sharpe']:5.2f}  MaxDD {s['MaxDD']:7.2%}")
        print(f"  SPY same win. CAGR {spy_s['CAGR']:7.2%}  Sharpe {spy_s['Sharpe']:5.2f}  MaxDD {spy_s['MaxDD']:7.2%}")
        print(
            f"  turnover      {turnover_yr:6.2f}x/yr one-way ({2 * turnover_yr:6.2f}x/yr gross sum|dW|; "
            f"published: 14.375x/yr, full-period author backtest)"
        )
        print(f"  avg invested  {avg_w:5.1%} of capital (residual is cash at 0 return)")
        print(f"  worst DD      {wdd:7.2%} (peak {wpeak}, trough {wtrough})")
        print(
            "  published     CAGR 5.625% / Sharpe 0.740 / MaxDD 16.533% "
            "(author backtest 2006-02-06 -> 2026-10-12; OUR window differs: "
            "starts after 253-session warmup, first signals early 2007)"
        )
        print(
            "  published OOS Sharpe 0.704 / MaxDD 13.7% / 5.3%/yr vs SPY 13.5%/yr "
            "(frozen walk-forward, to Oct 27, 2026)"
        )

        last_sig = res.B[res.B.sum(axis=1) > 1e-12].index.max()
        hold = res.B.loc[last_sig]
        hold = hold[hold > 1e-9].to_dict()
        print(f"  latest signal ({last_sig.date()}): " + ", ".join(f"{k} {v:.1%}" for k, v in hold.items()))


if __name__ == "__main__":
    main()
