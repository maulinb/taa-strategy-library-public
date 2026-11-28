#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CTA FROM SCRATCH — minimal educational trend-following CTA
("Trend Following Made Easy: How to Create a CTA from Scratch", 2023).

Rules (reconstructed in own words from the concept-level spec):
  1. Universe: 8 liquid multi-asset ETFs — SPY (US equity), EFA (intl
     equity), TLT (long Treasuries), IEF (intermediate Treasuries),
     GLD (gold), DBC (broad commodities), VNQ (REITs), BIL (cash).
  2. Signal (month-end): 12-month time-series momentum sign per asset —
     long if trailing 12m total return > 0, short if < 0
     (Moskowitz-Ooi-Pedersen style, the standard teaching example).
  3. Position sizing: inverse trailing 60-day volatility. Each asset gets
     a vol budget of (10% / sqrt(N)) so uncorrelated assets aggregate to
     roughly the portfolio target: w_i = sign_i * budget / sigma_i(60d).
  4. Portfolio vol target: scale all weights by 10% / trailing-60d realized
     portfolio volatility, clipped to [0.25, 2.0] to avoid leverage blow-ups
     in calm regimes and excessive de-risking in panics.
  5. Cash sleeve: BIL holds 1 - sum(w) (can be negative = funded).
  6. Signals computed at month-end apply to the following month
     (no lookahead; Convention A).

Created Oct 13 2026.

TIMING: run_daily_direct() returns signal-date weights: B_d.loc[t] is the
target decided at close t. Apply B.shift(1) before daily returns (the
runner does); AlgoResult equity read standalone is not timing-safe.

SOURCE:
  - Paper/site: "Trend Following Made Easy: How to Create a CTA from
    Scratch" (2023) — educational reference implementation of a minimal
    CTA: time-series momentum signals across a multi-asset universe,
    vol-targeted position sizing, portfolio-level vol target.
  - Status: LABELED RECONSTRUCTION — the source spec is concept-level
    (signal family + sizing philosophy); all exact parameters below are
    our choices, documented as assumptions.
  - What we implemented: 8-ETF multi-asset universe, 12m TS-momentum
    sign signal, inverse-60d-vol sizing with a 10%/sqrt(N) per-asset vol
    budget, portfolio-level 10% vol targeting (scale clipped [0.25, 2]).
  - Deviations: none from a published spec (there is no published
    parameter set); see ASSUMPTIONS for every choice.
  - Validation: no published figures exist for this educational spec
    [labeled reconstruction].

ALGORITHM INTUITION:
  A baby CTA: bet with each asset's own trend, size each bet so it
  contributes equal risk (inverse vol), then scale the whole book so the
  portfolio breathes at a constant 10% volatility. Trends persist,
  volatility clusters — the sizing adapts to both mechanically.

WHEN IT WORKS:
  Sustained multi-asset trends with stable vol (2014-2019 USD trends,
  2022 rate/gold/commodity trends): inverse-vol sizing loads the
  working themes while the vol target keeps realized risk near 10%.

WHEN IT DOESN'T:
  Volatility spikes that whipsaw the 12m signal (fast reversals like
  Mar-2020, where the vol target deleverages exactly when the signal
  flips); correlated crashes where the sqrt(N) budget math breaks down
  and the [0.25, 2] clip can't keep realized vol at target.

PAPER-UNIQUE ITEMS:
  - The three-legged stool made explicit: (a) TS-momentum signal,
    (b) inverse-vol position sizing with a per-asset vol budget,
    (c) portfolio-level vol targeting. Most library trend strategies do
    (a) only, or (a)+(b) without the portfolio target.
  - Per-asset vol budget = 10%/sqrt(N): the diversification math written
    directly into the sizing rule.

DRAWDOWN ANATOMY (observed, this implementation):
  - No measured drawdown episodes recorded yet [needs review — run the
    full library backtest and inspect the equity curve].

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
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

from algo import Algo
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "DBC", "EFA", "GLD", "IEF", "SPY", "TLT", "VNQ"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# CTA-FROM-SCRATCH MODE REGISTRY
# ============================================================
CTASCRATCH_MODE_REGISTRY = {
    "ctascratch": {
        "label": "CTA from Scratch (12m TSMOM, inv-vol sizing, 10% port vol target)",
        "tickers": {
            "assets": ["SPY", "EFA", "TLT", "IEF", "GLD", "DBC", "VNQ"],
            "cash": "BIL",
        },
        "signal_months": 12,  # A1: TS-momentum lookback
        "vol_days": 60,  # A2: trailing vol window for sizing
        "port_vol_target": 0.10,  # A3: portfolio annualized vol target
        "scale_lo": 0.25,  # A4: portfolio vol-target scale clip
        "scale_hi": 2.0,
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"CTAFromScratch": ["ctascratch"]}

# ASSUMPTIONS (all ours — the source is concept-level):
#  A1: 12m signal: classic Moskowitz-Ooi-Pedersen TSMOM horizon.
#  A2: 60d vol window: standard CTA practice (1-3 months).
#  A3: 10% vol target: the CTA industry anchor (SG Trend vol ~10%).
#  A4: scale clip [0.25, 2.0]: prevents absurd leverage; arbitrary but
#      documented.
#  A5: zero 12m return -> long: deterministic tie-break (rare with real data).
#  A6: missing 60d vol -> assume 20% ann.: avoids dropping the asset;
#      only binds in the first months after inception.


# ============================================================
# CTA FROM SCRATCH
# ============================================================
class CTAFromScratch(Algo):
    """Minimal educational CTA: 12m TS-momentum signals, inverse-vol
    sizing, portfolio-level 10% vol target."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "CTAFromScratch":
        key = mode.lower()
        if key not in CTASCRATCH_MODE_REGISTRY:
            raise ValueError(f"Unknown CTAFromScratch registry mode: {mode}")
        cfg = CTASCRATCH_MODE_REGISTRY[key].copy()
        label = cfg.pop("label")
        tickers = cfg.pop("tickers")
        return CTAFromScratch(
            assets=kwargs.pop("assets", tickers["assets"]),
            cash=kwargs.pop("cash", tickers["cash"]),
            signal_months=kwargs.pop("signal_months", cfg["signal_months"]),
            vol_days=kwargs.pop("vol_days", cfg["vol_days"]),
            port_vol_target=kwargs.pop("port_vol_target", cfg["port_vol_target"]),
            scale_lo=kwargs.pop("scale_lo", cfg["scale_lo"]),
            scale_hi=kwargs.pop("scale_hi", cfg["scale_hi"]),
            mode=key,
            name=label,
            config=cfg,
            **kwargs,
        )

    def __init__(
        self,
        assets,
        cash="BIL",
        signal_months=12,
        vol_days=60,
        port_vol_target=0.10,
        scale_lo=0.25,
        scale_hi=2.0,
        mode="ctascratch",
        name="CTAFromScratch",
        config=None,
        **kwargs,
    ):
        super().__init__(min_history_months=signal_months + 3, **kwargs)
        self.config = config if config is not None else {}
        self.assets = list(assets)
        self.cash = cash
        self.signal_months = int(signal_months)
        self.vol_days = int(vol_days)
        self.port_vol_target = float(port_vol_target)
        self.scale_lo = float(scale_lo)
        self.scale_hi = float(scale_hi)
        self.mode = mode
        self.name = name
        self.investable = sorted(set(self.assets) | {self.cash})
        self._start_date = None

    def required_tickers(self):
        return list(self.investable)

    # --------------------------------------------------------
    # MONTHLY WEIGHTS (signal at month-end t -> position for month t+1)
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        px = prices_daily[self.investable]
        prices_m = (
            px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).sort_index()
        )

        # 12m TS-momentum sign signal
        mom = prices_m[self.assets].pct_change(self.signal_months)
        sig = np.sign(mom)
        sig = sig.replace(0.0, 1.0)  # A5: flat 12m -> treat as long

        # per-asset trailing 60d annualized vol (at month-end)
        rets_d = px[self.assets].pct_change(fill_method=None)
        vol_d = rets_d.rolling(self.vol_days).std() * np.sqrt(252)
        vol_m = (
            vol_d[vol_d.notna().any(axis=1)]
            .groupby(vol_d[vol_d.notna().any(axis=1)].index.to_period("M"))
            .tail(1)
            .sort_index()
        )
        vol_m = vol_m.reindex(prices_m.index)

        n = len(self.assets)
        budget = self.port_vol_target / np.sqrt(n)  # per-asset vol budget
        fallback_vol = 0.20  # A6: if vol missing, assume 20% ann.

        # raw inverse-vol weights
        W = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)
        for date in prices_m.index:
            srow = sig.loc[date].dropna()
            if len(srow) == 0:
                W.loc[date, self.cash] = 1.0
                continue
            row = pd.Series(0.0, index=self.investable)
            for t in srow.index:
                v = vol_m.loc[date, t]
                if not np.isfinite(v) or v <= 0:
                    v = fallback_vol
                row[t] = srow[t] * budget / v
            # portfolio-level vol target: scale by target / realized port vol
            if len(row[row != 0]) > 0:
                port_rets = rets_d.loc[:date].tail(self.vol_days)
                w_vec = row[self.assets].values
                port_vol = np.sqrt(np.nansum((port_rets.values @ w_vec) ** 2) / len(port_rets)) * np.sqrt(252)
                if np.isfinite(port_vol) and port_vol > 1e-8:
                    scale = float(
                        np.clip(
                            self.port_vol_target / port_vol,
                            self.scale_lo,
                            self.scale_hi,
                        )
                    )
                    row[self.assets] = row[self.assets] * scale
            row[self.cash] = 1.0 - row[self.assets].sum()
            W.loc[date] = row
        return W

    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        px = prices_daily[self.investable]
        prices_m = (
            px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).sort_index()
        )
        mom = prices_m[self.assets].pct_change(self.signal_months)
        rets_d = px[self.assets].pct_change(fill_method=None)
        vol_m = (
            (rets_d.rolling(self.vol_days).std() * np.sqrt(252))
            .groupby(rets_d.index.to_period("M"))
            .tail(1)
            .sort_index()
            .reindex(prices_m.index)
        )
        valid = mom.notna().all(axis=1) & vol_m.notna().all(axis=1)
        # need vol_days of daily history before first valid month for port-vol scale
        first = valid.idxmax()
        if not valid.any():
            raise ValueError("Insufficient history for CTAFromScratch signals.")
        return first

    # --------------------------------------------------------
    # DAILY EXECUTION
    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily: pd.DataFrame, initial_wealth: float = 1.0) -> AlgoResult:
        monthly_weights = self._compute_monthly_weights(prices_daily)
        start_date = self.compute_valid_start_date(prices_daily)
        self._start_date = start_date

        # Runner convention: rets = B.shift(1) * (X - 1), so B[d] holds the
        # weights DECIDED at the close of day d; ffill carries each month-end
        # signal forward; the runner applies it starting day t+1.
        px = prices_daily[self.investable].loc[start_date:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)

        combined_index = monthly_weights.index.union(px.index).sort_values()
        B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)
        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        # gross-leverage guard (long/short allowed; no sum-to-1 assertion)
        gross = B_d[self.assets].abs().sum(axis=1)
        if (gross > 4.0 + 1e-9).any():
            bad = gross[gross > 4.0 + 1e-9].index[0]
            raise RuntimeError(f"CTAFromScratch gross leverage {gross.loc[bad]:.2f} > 4x at {bad}.")

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)


__all__ = ["CTAFromScratch", "CTASCRATCH_MODE_REGISTRY"]


# ============================================================
# MAIN
# ============================================================
def main():
    from utils_plotting import compute_stats

    for mode in ["ctascratch"]:
        cfg = CTASCRATCH_MODE_REGISTRY[mode]
        tickers = sorted(set(cfg["tickers"]["assets"]) | {cfg["tickers"]["cash"]})

        print(f"\n>>> Running: {mode}")
        prices = yf.download(tickers, start="1998-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()
        prices = prices[prices.index.dayofweek < 5]  # weekday filter

        algo = CTAFromScratch.from_registry(mode)
        res = algo.run(prices)

        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        print(
            f"Window: {stats['Start']} -> {stats['End']} | "
            f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
            f"MaxDD: {stats['MaxDD']:.2%}"
        )
        # realized vol check: is the 10% target roughly achieved?
        ann_vol = rets.std() * np.sqrt(252)
        print(f"Realized ann vol: {ann_vol:.2%} (target 10%)")
        print(f"First allocation: {algo._start_date.date()}")


if __name__ == "__main__":
    main()
