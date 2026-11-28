#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper: Carlo Zarattini & Gary Antonacci, "A Century of Profitable
    Industry Trends" (2025 Charles H. Dow Award winner; first version
    June 2024, this version Oct 2025). PDF saved at
    docs/literature/industry_trends_century_zarattini_antonacci_2025.pdf.
  - Status: RULE REPLICATION of the paper's Timing Industry portfolio
    (Sections 3-4). All formulas follow the paper exactly.
  - What we implemented:
    Universe: 48 Kenneth French industry portfolios, daily value-weighted
      returns (data/french_48_industry_vw_daily.parquet, percent units).
      Price index = cumprod(1 + r/100). Missing (-99.99) -> NaN.
    Entry (per industry, day t):
      DonchianUp(20)  = max(close, 20d)
      KeltnerUp(20,2) = EMA(close,20) + 1.4*2*mean(|dClose|,20)
        (1.4 = paper's ATR proxy: ATR ~= 1.4 * mean absolute daily change,
         since only closes available)
      UpperBand = min(DonchianUp(20), KeltnerUp(20,2))
      Enter long when close_t >= UpperBand_{t-1}. Long-only.
    Exit:
      DonchianDown(40)  = min(close, 40d)
      KeltnerDown(40,2) = EMA(close,40) - 1.4*2*mean(|dClose|,40)
      LowerBand = max(DonchianDown(40), KeltnerDown(40,2))
      TrailingStop_{t+1} = max(TrailingStop_t, LowerBand_t)  (never down)
      Exit when close_t < TrailingStop_t.
    Sizing (daily rebalanced):
      sigma_j = 14-day std of daily returns.
      w_j = (1.5% / 48) / sigma_j   (each position targets 1.5%/48 vol)
      If sum(w) > 200%: rescale all to 200% (max leverage).
    Cash: 1-month T-bill (French daily RF, data/french_rf_daily.parquet).
      Borrowing cost = RF when leveraged >100%.
    Costs: none in the main 1926-2024 backtest (paper excludes them
      there too; addresses costs in the ETF section). Our assumption:
      none.
    Modes:
      - industrytrend_timing (headline): the full model above.
      - industrytrend_equalweight: equal-weight 48 industries buy-and-hold
        (paper's decomposition benchmark, Section 4.3).
  - Our deviations / choices:
    (a) D1 We use the value-weighted French file (paper: market-cap
        weighted, rebalanced annually — same thing).
    (b) D2 Missing values (-99.99/-999) -> NaN; industries with NaN
        cannot trigger entry (no look-ahead).
    (c) D3 RF: French daily RF in percent -> decimal/252 approx? No —
        we use (1+rf/100)^(1/252)-1? Actually French daily RF is already
        a daily percent; we use rf/100 directly as the daily rate.
    (d) D4 No transaction costs (matches paper's main backtest).
  - Validation: paper Table 1 (1926-2024, no costs): Timing 18.2% IRR,
    12.6% vol, Sharpe 1.39, MaxDD 33%, alpha 10.9%, beta 0.5; Market
    9.7%, 17.1% vol, Sharpe 0.63, MaxDD 84%. Our numbers: see WHERE TO
    FIND RESULTS.

ALGORITHM INTUITION:
  Industries trend. Don't pick stocks — pick industries in uptrends, with
  a trailing stop that never loosens. The Donchian/Keltner combo creates
  a "noise region" so you don't churn on every wiggle; the vol-target
  sizing means each industry contributes equally to risk (a calm utility
  gets more capital than a wild biotech). When nothing's trending, sit in
  T-bills. It's Turtle-Trader logic applied to industries instead of
  commodities.

WHEN IT WORKS:
  Sustained sector trends (1950s-60s bull, 1990s tech, 2009-2020):
  winners run with trailing stops ratcheting up; losers get cut quickly.
  Crisis periods: the model de-risks to cash/T-bills (1987, 2008, 2020),
  hence the 33% vs 84% MaxDD.

WHEN IT DOESN'T:
  Choppy, trendless markets (2015, 2018): whipsaws — stopped out then
  re-enter as the trend re-establishes. The paper notes declining
  profitability over the last 30 years (more noise, faster reversals).
  High-cost environments: 291 trades/year adds up (paper's ETF section).

PAPER-UNIQUE ITEMS:
  - The 1.4x ATR proxy (they measured ATR vs mean|dP| on 20 years of
    OHLC and found a stable 1.4 ratio) — lets them use close-only data.
  - Asymmetric bands: 20-day upper (quick entry) vs 40-day lower (slow
    exit) = structural long bias.
  - Vol-target sizing at 1.5%/48 per name with 200% cap (Basso/Hite
    inspired).
  - Trailing stop NEVER moves down (ratchet).
  - 69% of entries from Donchian, 85% of exits from Keltner (their
    stats) — the two indicators do different jobs.

DRAWDOWN ANATOMY:
  (From the paper's Table 1/Figure 2.)
  1. 1929-1932: market -84%; timing model far less (exact timing-model
     DD in 1930s not tabulated, but the 33% century MaxDD implies it
     sidestepped the worst via T-bill rotation).
  2. 2008: model went defensive; yearly -11.0% vs market far worse.
  3. 2022: -9.1% (trendless whipsaw year).
  Lesson: the edge is NOT picking winners — it's the T-bill rotation
  during bear markets (beta 0.5, downside beta 0.31).

WHERE TO FIND RESULTS:
  - Paper map row: data/paper_algorithm_map.csv (industrytrend entry).
  - Smoke run: python3 research/sandbox/sandbox_strategy_industrytrend.py

MAINTENANCE NOTE FOR AI AGENTS:
  Modifying logic/thresholds/universe/rebalance/data MUST update the
  matching sections above; stale docs are worse than no docs. The 1.4x
  ATR proxy and the 1.5%/48 vol target are the calibrated constants —
  change with care. Mark "needs review" over wrong.
"""

import os
import sys

import numpy as np
import pandas as pd

REPO_ROOT = os.path.abspath(os.path.dirname(__file__))
sys.path.insert(0, REPO_ROOT)
from algo import Algo  # noqa: E402
from data.ensure_cache import ensure_cache  # noqa: E402
from result import AlgoResult  # noqa: E402

# Explicit data sources (self-loading; declare-then-use exempt).
DATA_SOURCES = {
    "yahoo": [],
    "fmp": [],
    "fred": [],
    "parquet": ["french_48_industry_vw_daily.parquet", "french_rf_daily.parquet"],
    "csv": [],
}

N_IND = 48
VOL_TARGET_EACH = 0.015 / N_IND  # 1.5%/48 per position
MAX_LEV = 2.00  # 200% max leverage
ATR_PROXY = 1.4  # paper's measured ATR/mean|dP| ratio


def _load_data():
    """French 48 industry daily returns (percent) -> price indices + RF."""
    ind_path = ensure_cache("french_48_industry_vw_daily.parquet")
    rf_path = ensure_cache("french_rf_daily.parquet")
    ind = pd.read_parquet(ind_path)
    ind = ind.replace([-99.99, -999.0, -99.9], np.nan)
    # Price index from returns (percent -> decimal).
    px = (1.0 + ind / 100.0).cumprod()
    # If an industry starts later (NaN early), backfill the start to 1.0
    # is WRONG (look-ahead). Instead: keep NaN; signals require valid data.
    rf = pd.read_parquet(rf_path)
    # RF file: check format.
    if isinstance(rf, pd.DataFrame):
        rf_s = rf.iloc[:, 0]
    else:
        rf_s = rf
    rf_s = rf_s.replace([-99.99, -999.0], np.nan) / 100.0  # daily decimal
    rf_s = rf_s.reindex(px.index).ffill().fillna(0.0)
    return px, rf_s


def _bands(px: pd.DataFrame):
    """Compute UpperBand and LowerBand per paper eq. (7) and (11)."""
    # Donchian
    don_up20 = px.rolling(20, min_periods=20).max()
    don_dn40 = px.rolling(40, min_periods=40).min()
    # Keltner (ATR proxied)
    dpx = px.diff().abs()
    ema20 = px.ewm(span=20, min_periods=20, adjust=False).mean()
    ema40 = px.ewm(span=40, min_periods=40, adjust=False).mean()
    mad20 = dpx.rolling(20, min_periods=20).mean()
    mad40 = dpx.rolling(40, min_periods=40).mean()
    kel_up20 = ema20 + ATR_PROXY * 2.0 * mad20
    kel_dn40 = ema40 - ATR_PROXY * 2.0 * mad40
    upper = pd.DataFrame(np.minimum(don_up20.values, kel_up20.values), index=px.index, columns=px.columns)
    lower = pd.DataFrame(np.maximum(don_dn40.values, kel_dn40.values), index=px.index, columns=px.columns)
    return upper, lower


def run_timing(px: pd.DataFrame, rf: pd.Series):
    """Daily backtest. Returns (equity, diagnostics)."""
    upper, lower = _bands(px)
    rets = px.pct_change(fill_method=None)
    sigma = rets.rolling(14, min_periods=10).std()

    # State: in_pos (bool), trailing stop (float) per industry.
    in_pos = pd.DataFrame(False, index=px.index, columns=px.columns)
    stop = pd.DataFrame(np.nan, index=px.index, columns=px.columns)
    # We iterate days; vectorize per-day across industries.
    pos = np.zeros(len(px.columns), dtype=bool)
    tstops = np.full(len(px.columns), np.nan)
    weights = pd.DataFrame(0.0, index=px.index, columns=px.columns)

    cols = list(px.columns)
    up = upper.values
    lo = lower.values
    cl = px.values
    sig = sigma.values

    for i in range(1, len(px)):
        # Entry: close_t >= UpperBand_{t-1} (and not already in).
        entry_sig = (cl[i] >= up[i - 1]) & ~pos & np.isfinite(up[i - 1])
        # Update trailing stops for held positions: max(prev, LowerBand_t).
        held = pos
        new_stop = np.where(np.isfinite(lo[i]), lo[i], np.nan)
        tstops = np.where(held, np.fmax(np.where(np.isfinite(tstops), tstops, -np.inf), new_stop), tstops)
        # Exit: close_t < trailing stop.
        exit_sig = held & np.isfinite(tstops) & (cl[i] < tstops)
        pos = (pos | entry_sig) & ~exit_sig
        tstops = np.where(exit_sig, np.nan, tstops)
        # For new entries, initialize stop at LowerBand_t.
        tstops = np.where(entry_sig & ~np.isfinite(tstops), new_stop, tstops)
        # Sizing: w = (1.5%/48)/sigma_14d; 0 if not in position or no sigma.
        w = np.where(pos & np.isfinite(sig[i]) & (sig[i] > 0), VOL_TARGET_EACH / sig[i], 0.0)
        tot = w.sum()
        if tot > MAX_LEV:
            w = w / tot * MAX_LEV
        weights.iloc[i] = w

    # T+1 execution: weights set at close t apply to return t->t+1.
    w_exec = weights.shift(1).fillna(0.0)
    port_ret = (w_exec * rets).sum(axis=1)
    gross_lev = w_exec.abs().sum(axis=1)
    # Cash earns RF; leverage >100% pays RF on the borrowed part.
    cash_w = 1.0 - gross_lev
    port_ret = port_ret + cash_w.clip(lower=0) * rf.reindex(port_ret.index).fillna(0.0)
    borrow = (-cash_w).clip(lower=0) * rf.reindex(port_ret.index).fillna(0.0)
    port_ret = port_ret - borrow
    port_ret = port_ret.fillna(0.0)
    # Trim pre-live warmup (first 60 days for band warmup; no zero-fill).
    start = port_ret.index[60]
    port_ret = port_ret.loc[start:]
    equity = (1.0 + port_ret).cumprod()
    diag = {"n_trades_per_year": None, "avg_exposure": float(w_exec.abs().sum(axis=1).mean())}
    return equity, port_ret, weights, diag


INDUSTRYTREND_MODE_REGISTRY = {
    "industrytrend_timing": {
        "label": "Zarattini/Antonacci century industry trend-following "
        "(headline): Donchian/Keltner entry, trailing-stop exit, "
        "vol-target sizing, 48 French industries",
        "kind": "timing",
        "tickers": {"industries": "french_48_industry_vw_daily", "rf": "french_rf_daily"},
        "citation": (
            "Zarattini & Antonacci (2025, Dow Award), 'A Century of "
            "Profitable Industry Trends'. Paper Table 1 (1926-2024, no "
            "costs): 18.2% IRR, 12.6% vol, Sharpe 1.39, MaxDD 33%, "
            "alpha 10.9%."
        ),
    },
    "industrytrend_equalweight": {
        "label": "Equal-weight 48 industries buy-and-hold (decomposition benchmark)",
        "kind": "equalweight",
        "tickers": {"industries": "french_48_industry_vw_daily"},
        "citation": "Paper Section 4.3 decomposition benchmark.",
    },
}

MODE_REGISTRY = INDUSTRYTREND_MODE_REGISTRY


class IndustryTrend(Algo):
    """Zarattini & Antonacci (2025) long-only industry trend-following."""

    # Self-loading: run() ignores the runner's panel and loads its own
    # daily French industry data (declare-then-use exempt).
    SELF_LOADING = True

    def __init__(self, kind: str = "timing", mode: str = "industrytrend_timing", **kwargs):
        super().__init__(min_history_days=252, **kwargs)
        self.kind = kind
        self.mode = mode

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "IndustryTrend":
        key = mode if mode in INDUSTRYTREND_MODE_REGISTRY else mode.lower()
        if key not in INDUSTRYTREND_MODE_REGISTRY:
            raise ValueError(f"Unknown industrytrend mode: {mode}")
        cfg = INDUSTRYTREND_MODE_REGISTRY[key]
        kwargs.pop("mode", None)
        return IndustryTrend(kind=cfg["kind"], mode=key, **kwargs)

    def run(self, price_df: pd.DataFrame = None):
        px, rf = _load_data()
        if self.kind == "timing":
            equity, port, w, diag = run_timing(px, rf)
            # Runner interface: AlgoResult(X=price relatives, B=weights).
            # w holds target weights at time t; runner applies B.shift(1).
            X = (px.pct_change(fill_method=None) + 1.0).reindex(w.index)
            # Store diagnostics for standalone use.
            res = AlgoResult(X.fillna(1.0), w.fillna(0.0))
            res._diag = diag
            res._equity = equity
            return res
        else:
            rets = px.pct_change(fill_method=None)
            # Equal-weight, rebalance daily; require valid data.
            valid = rets.notna()
            n = valid.sum(axis=1).replace(0, np.nan)
            port = (rets.where(valid).sum(axis=1) / n).fillna(0.0)
            port = port.loc[port.index[60] :]
            equity = (1.0 + port).cumprod()
            # Equal weights across valid industries.
            w = valid.div(n, axis=0).fillna(0.0).loc[port.index]
            X = (rets + 1.0).reindex(port.index).fillna(1.0)
            res = AlgoResult(X, w)
            res._diag = {}
            res._equity = equity
            return res


__all__ = ["IndustryTrend", "INDUSTRYTREND_MODE_REGISTRY", "MODE_REGISTRY"]


def _stats(equity: pd.Series):
    r = equity.pct_change().dropna()
    yrs = (equity.index[-1] - equity.index[0]).days / 365.25
    cagr = float(equity.iloc[-1] ** (1 / yrs) - 1)
    vol = float(r.std() * np.sqrt(252)) if len(r) else np.nan
    sharpe = float(r.mean() / r.std() * np.sqrt(252)) if r.std() else np.nan
    dd = float((equity / equity.cummax() - 1).min())
    return cagr, vol, sharpe, dd


if __name__ == "__main__":
    for mname in INDUSTRYTREND_MODE_REGISTRY:
        algo = IndustryTrend.from_registry(mname)
        out = algo.run()
        c, v, s, d = _stats(out["equity"])
        print(
            f"{mname}: CAGR {c:7.2%}  Vol {v:6.2%}  Sharpe {s:5.2f}  "
            f"MaxDD {d:7.2%}  ({out['equity'].index[0].date()} -> "
            f"{out['equity'].index[-1].date()})"
        )
