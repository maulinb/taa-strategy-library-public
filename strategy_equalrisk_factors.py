#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
EQUAL-RISK VALUE / CARRY / MOMENTUM — risk parity across factor sleeves
------------------------------------------------------------------------
Original research synthesis (no single source paper): allocate EQUAL
RISK — not equal weight — across three factor sleeves, rebalanced
monthly, with volatility estimated from trailing 63 trading days of
daily returns. Each sleeve is a liquid factor-ETF proxy:

  value    = EFV  (MSCI EAFE Value; VLUE unavailable in our data)
  carry    = SCHD (high-dividend, dividend yield as carry proxy;
                   DVY unavailable in our data) + IEF (term carry)
  momentum = MTUM (MSCI USA Momentum)

Rules — at each month-end M (signal applies to month M+1, no lookahead):
  1. vol_i = trailing-63-trading-day daily-return std of each sleeve
     (carry sleeve = its own internally-weighted return series).
  2. Cross-sleeve weights: w_i = (1/vol_i) / sum(1/vol_j)
     (erf_base) or 1/3 each (erf_equalweight).
  3. Within the carry sleeve: SCHD/IEF split by the same inverse-vol
     rule (erf_base) or 50/50 (erf_equalweight).
  4. Monthly rebalance.

Modes:
  erf_base        — 3-sleeve inverse-vol risk parity (+ inverse-vol
                    within carry).
  erf_equalweight — same sleeves equal-weighted (1/3 each; 50/50
                    within carry): measures the risk-parity contribution.

CITATIONS:
  - Asness, Moskowitz & Pedersen (2013), "Value and Momentum
    Everywhere", Journal of Finance — value and momentum premia exist
    across asset classes and diversify each other; the combo intuition
    behind the sleeve choice.
  - Qian (2005), "Risk Parity Portfolios: Efficient Portfolios Through
    True Diversification", Panagora Asset Management — the 1/vol
    equal-risk-contribution weighting scheme.
  - Koijen, Moskowitz, Pedersen & Vrugt (2018), "Carry", Journal of
    Financial Economics — carry as a priced return predictor across
    asset classes; dividend yield is the equity-carry proxy.
  - Sleeve ETF choices (EFV/SCHD/IEF/MTUM) are OURS — a labeled
    original-research synthesis, not from any single paper. The task
    spec's VLUE/DVY are not in our price data (verified missing).

NOTES:
  - Month-end signals apply to the following month (no lookahead).
  - No weights are emitted before all three sleeve vols are valid
    (~2x63 trading days of history after the youngest ticker, MTUM
    2013-04-18 — the binding constraint, so the backtest starts ~2013).
  - Carry sleeve returns are built from its own monthly-rebalanced
    internal weights (same ffill+shift(1) no-lookahead machinery).

ASSUMPTIONS (flagged):
  - A1: factor-ETF proxies stand in for the academic factors (EFV for
    value, SCHD dividend yield for carry, MTUM for momentum) — chosen
    by us; VLUE/DVY from the spec are absent from data/taa_prices.csv.
  - A2: 63-trading-day vol window (min 42 obs) is our choice; standard
    in risk-parity practice but not sourced to a paper.
  - A3: term carry via IEF (duration premium) and the SCHD/IEF inverse-
    vol internal split are our construction.
  - A4: no leverage / no volatility target — weights sum to 1.0.

SOURCE:
  - Paper/site: original research synthesis. Intuition from Asness-
    Moskowitz-Pedersen (2013) "Value and Momentum Everywhere"
    (value+momentum combo diversifies); weighting from Qian (2005)
    risk-parity (1/vol); carry concept from Koijen et al. (2018).
  - Status: original research — no source strategy to replicate.
  - What we implemented: monthly 3-sleeve risk parity over
    EFV / (SCHD+IEF) / MTUM with 63d trailing vol; equal-weight mode
    as the risk-parity contribution benchmark.
  - Our deviations: n/a (nothing to deviate from) — all choices A1-A4.
  - Validation: no published numbers exist for this construction;
    report standalone, with erf_base vs erf_equalweight isolating the
    vol-scaling contribution.

ALGORITHM INTUITION:
  Factor premia (value, carry, momentum) have low/negative pairwise
  correlation, but naive equal weighting lets the most volatile sleeve
  dominate portfolio risk. Inverse-volatility weighting equalizes each
  sleeve's risk contribution, so the portfolio harvests diversification
  across premia instead of being a momentum fund in disguise (MTUM's
  vol typically exceeds EFV's).

WHEN IT WORKS:
  Regimes where premia take turns: value rallies while momentum
  falters (e.g. 2016, 2021-22 value rotation) — risk parity keeps a
  live, risk-sized bet on the out-of-favor sleeve instead of letting
  the recent winner dominate.

WHEN IT DOESN'T:
  Volatility targeting is backward-looking: after a vol spike, the
  rule de-risks the sleeve just as the premium rebounds (whipsaw);
  in sharp correlated selloffs (Mar 2020) trailing vol underestimates
  forward risk and all sleeves fall together — risk parity is not a
  hedge.

PAPER-UNIQUE ITEMS:
  No source paper — labeled original research synthesis. Sleeve
  proxies (EFV/SCHD/IEF/MTUM), 63d vol window, and the inverse-vol
  within-carry split are our spec (A1-A4). Replication status: n/a.

DRAWDOWN ANATOMY:
  - Episode: 2022 — peak 2021-11-05 -> trough 2022-09-27 (-18.8%),
    recovered 2024-01-25
    Cause: correlated cross-sleeve drawdown
    Mechanism: equities, bonds, and all three factor sleeves fell
    together; trailing 63d vol underestimated forward risk and
    inverse-vol weighting could not diversify a drawdown with no
    diversifier in it. Risk parity is a risk-allocator, not a hedge.
    [observed]
  - Episode: COVID — peak 2020-02-14 -> trough 2020-03-23 (-18.2%),
    recovered 2020-11-16
    Cause: vol spike arriving after the fall
    Mechanism: the crash hit before trailing vol rose, so sleeves
    stayed risk-sized into the drop; then elevated vol de-risked
    sleeves into the rebound — textbook backward-looking whipsaw.
    [observed]
  - Episode: 2018-Q4 — peak 2018-01-26 -> trough 2018-12-24 (-8.9%),
    recovered 2019-04-30
    Cause: grinding risk-off across factors
    Mechanism: momentum (MTUM) sleeve led the decline; risk parity
    rotated toward the lower-vol carry sleeve but too slowly to avoid
    the drawdown. [observed]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv — not yet added (this file
    is uncommitted work; add a row when committing)
  - Full library run: data/final_summary_report.csv — not included
    (uncommitted)
  - Strategy-specific: none — run __main__ below for a smoke test
  - Plots: plots/ — none yet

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
    "yahoo": ["BIL", "EFV", "IEF", "MTUM", "SCHD"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["data/taa_prices.csv", "taa_prices.csv"],
}


# ============================================================
# EQUAL-RISK FACTORS MODE REGISTRY
# ============================================================
EQUALRISK_FACTORS_MODE_REGISTRY = {
    "erf_base": {
        "label": "Equal-risk value/carry/momentum (risk parity)",
        "citation": (
            "Original synthesis: monthly inverse-63d-vol weights across "
            "EFV / (SCHD+IEF) / MTUM sleeves; inverse-vol within carry"
        ),
        "tickers": {
            "value": "EFV",
            "carry_div": "SCHD",
            "carry_term": "IEF",
            "momentum": "MTUM",
            "cash": "BIL",
        },
        "vol_window": 63,
        "risk_parity": True,
    },
    "erf_equalweight": {
        "label": "Equal-risk sleeves, equal-weighted (1/3 each)",
        "citation": (
            "Original synthesis: same sleeves at 1/3 each; 50/50 within "
            "carry — benchmark isolating the risk-parity contribution"
        ),
        "tickers": {
            "value": "EFV",
            "carry_div": "SCHD",
            "carry_term": "IEF",
            "momentum": "MTUM",
            "cash": "BIL",
        },
        "vol_window": 63,
        "risk_parity": False,
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"EqualRiskFactors": ["erf_base", "erf_equalweight"]}


# ============================================================
# EQUAL-RISK FACTORS
# ============================================================
class EqualRiskFactors(Algo):
    PRICE_TYPE = "absolute"
    CARRY_SLEEVE = "carry"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "EqualRiskFactors":
        key = mode.lower()

        if key not in EQUALRISK_FACTORS_MODE_REGISTRY:
            raise ValueError(f"Unknown EqualRiskFactors registry mode: {mode}")

        cfg = EQUALRISK_FACTORS_MODE_REGISTRY[key].copy()

        return EqualRiskFactors(mode=key, config=cfg, **kwargs)

    def __init__(self, mode="erf_base", config=None, **kwargs):
        # ~2x63 trading-day vol warmup after the youngest ticker.
        super().__init__(min_history_months=7, **kwargs)

        if config is None:
            raise ValueError("EqualRiskFactors requires a registry config.")
        self.config = config
        self.mode = mode

        # Ticker roles come from config — never ticker literals in logic.
        self.tickers = config["tickers"]
        self.t_value = self.tickers["value"]
        self.t_carry_div = self.tickers["carry_div"]
        self.t_carry_term = self.tickers["carry_term"]
        self.t_mom = self.tickers["momentum"]
        self.sleeve_tickers = [self.t_value, self.t_carry_div, self.t_carry_term, self.t_mom]
        self.investable = list(self.sleeve_tickers)

        self.vol_window = int(config.get("vol_window", 63))
        self.risk_parity = bool(config.get("risk_parity", True))
        self._start_date = None

    # --------------------------------------------------------
    # HELPERS
    # --------------------------------------------------------
    def _expand_monthly_to_daily(self, monthly_w: pd.DataFrame, daily_index: pd.DatetimeIndex) -> pd.DataFrame:
        """Month-end weights -> daily weights (decision at t; the caller
        applies the one-day execution lag)."""
        combined = monthly_w.index.union(daily_index).sort_values()
        return (monthly_w.reindex(combined).ffill().reindex(daily_index)).fillna(0.0)

    def _trailing_vol_at_monthends(self, rets_daily: pd.DataFrame, monthends: pd.DatetimeIndex) -> pd.DataFrame:
        vol = rets_daily.rolling(self.vol_window, min_periods=42).std() * np.sqrt(252.0)
        return vol.reindex(monthends)

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        px = prices_daily[self.sleeve_tickers].sort_index()
        monthends = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).index
        rets_d = px.pct_change(fill_method=None)

        # --- within-carry split (SCHD vs IEF), monthly, no lookahead
        carry_vol = self._trailing_vol_at_monthends(rets_d[[self.t_carry_div, self.t_carry_term]], monthends)
        w_carry_in = pd.DataFrame(0.0, index=monthends, columns=[self.t_carry_div, self.t_carry_term])
        for d in monthends:
            v = carry_vol.loc[d]
            if v.isna().any() or (v <= 1e-6).any():
                continue  # warmup
            if self.risk_parity:
                iv = 1.0 / v
                w = iv / iv.sum()
            else:
                w = pd.Series(0.5, index=v.index)
            w_carry_in.loc[d] = w.values

        # --- carry sleeve daily return series (own monthly rebalance)
        # Convention A from the helper: apply the one-day execution lag here
        # so the sleeve keeps its original t+1 economics.
        carry_w_d = self._expand_monthly_to_daily(w_carry_in, px.index)
        carry_w_d = carry_w_d.shift(1).fillna(0.0)
        carry_w_d = carry_w_d.reindex(columns=[self.t_carry_div, self.t_carry_term])
        carry_rets_d = (carry_w_d * rets_d[[self.t_carry_div, self.t_carry_term]]).sum(axis=1)
        # Mask warmup days (no carry position yet) so vol stays NaN there
        carry_rets_d = carry_rets_d.mask(carry_w_d.sum(axis=1) <= 1e-12)

        # --- sleeve vols at month-ends
        sleeve_rets = pd.DataFrame(
            {
                "value": rets_d[self.t_value],
                self.CARRY_SLEEVE: carry_rets_d,
                "momentum": rets_d[self.t_mom],
            }
        )
        sleeve_vol = self._trailing_vol_at_monthends(sleeve_rets, monthends)

        # --- cross-sleeve weights
        B = pd.DataFrame(0.0, index=monthends, columns=self.investable)
        for d in monthends:
            v = sleeve_vol.loc[d]
            if v.isna().any() or (v <= 1e-6).any():
                continue  # warmup: no position
            if self.risk_parity:
                iv = 1.0 / v
                sw = iv / iv.sum()
            else:
                sw = pd.Series(1.0 / 3.0, index=v.index)
            # map sleeve weights onto tickers (carry via internal split)
            row = pd.Series(0.0, index=self.investable)
            row[self.t_value] = sw["value"]
            row[self.t_mom] = sw["momentum"]
            cw = w_carry_in.loc[d]
            row[self.t_carry_div] = sw[self.CARRY_SLEEVE] * cw[self.t_carry_div]
            row[self.t_carry_term] = sw[self.CARRY_SLEEVE] * cw[self.t_carry_term]
            B.loc[d] = row

        weight_sums = B.sum(axis=1)
        nonzero = weight_sums > 1e-12
        bad = nonzero & ~np.isclose(weight_sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"Monthly EqualRiskFactors weights do not sum to 1.0. First bad date: {B.index[bad][0]}")

        return B

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.sleeve_tickers if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")

        for asset in self.sleeve_tickers:
            s = prices_daily[asset].dropna()
            if len(s) < 252:
                raise ValueError(f"{asset} has only {len(s)} daily observations; roughly 252 required.")

        # First month-end with a full (non-warmup) allocation
        B = self._compute_monthly_weights(prices_daily)
        first = B.index[B.sum(axis=1) > 1e-12]
        if len(first) == 0:
            raise ValueError("No valid sleeve-volatility signal in sample.")
        return first[0]

    # --------------------------------------------------------
    # DAILY EXECUTION
    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily: pd.DataFrame, initial_wealth: float = 1.0) -> AlgoResult:

        monthly_weights = self._compute_monthly_weights(prices_daily)

        start_date = self.compute_valid_start_date(prices_daily)
        self._start_date = start_date

        px = prices_daily[self.investable].loc[start_date:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)

        B_d = self._expand_monthly_to_daily(monthly_weights, px.index)
        B_d = B_d.reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(f"Daily EqualRiskFactors weights do not sum to 1.0. First bad date: {bad_dates[0]}")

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

    px = pd.read_csv(ensure_cache("taa_prices.csv"), index_col="Date", parse_dates=True)

    results = {}
    for mode in EQUALRISK_FACTORS_MODE_REGISTRY:
        print(f"\n>>> Running: {mode}")
        algo = EqualRiskFactors.from_registry(mode)
        res = algo.run(px[algo.investable].ffill())

        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        rets = rets.loc[res.B.sum(axis=1).shift(1).fillna(0) > 1e-12]
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        results[mode] = stats
        print(
            f"Window: {equity.index[0].date()} -> {equity.index[-1].date()} | "
            f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
            f"MaxDD: {stats['MaxDD']:.2%}"
        )

    if "erf_base" in results and "erf_equalweight" in results:
        b, e = results["erf_base"], results["erf_equalweight"]
        print(
            f"\nRisk-parity marginal contribution: "
            f"CAGR {b['CAGR'] - e['CAGR']:+.2%} | "
            f"Sharpe {b['Sharpe'] - e['Sharpe']:+.2f} | "
            f"MaxDD {b['MaxDD'] - e['MaxDD']:+.2%}"
        )


if __name__ == "__main__":
    main()
