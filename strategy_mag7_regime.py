#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Regime-Aware Risk Management in Concentrated Equity Portfolios — Magnificent Seven.

SOURCE:
  - Paper: Richman, P.B. (2026), "Regime-Aware Risk Management in
    Concentrated Equity Portfolios: Evidence from the Magnificent Seven",
    SSRN (posted 12 Jan 2026).
  - URL: https://paperswithbacktest.com/api/paper/regime-aware-risk-management-in-concentrated-equity-portfolios-evidence-from-the-magnificent-seven/pdf
    (SSRN landing page carries the abstract; full PDF via the link above)
  - Replication status: RULES FROM PUBLISHED SOURCE (verbatim spec from the
    paper's Methodology section; no proxies). Not to be confused with the
    same author's 2026 HAA cap-rotation paper (SSRN 6096427, strategy_richman2026.py)
    — different universe (Mag7 stocks vs SPY/MDY/IJR), different momentum
    composite, different paper.
  - What we implemented: monthly, month-end signals, positions for t+1
    (no lookahead). Universe = the 7 Mag7 equities (AAPL, MSFT, AMZN, GOOGL,
    META, NVDA, TSLA). Relative momentum = unweighted average of trailing
    1-, 3-, 6-, 12-month total returns ("13612" composite). Rank descending,
    select top 3, subject to an absolute-momentum filter requiring a positive
    trailing 12-month total return; if fewer than three qualify, hold only
    the qualifying equities. Regime = trailing 12-month total return of the
    TIP canary: positive -> risk-on (equal-weight the qualifying selected
    equities); non-positive -> risk-off (100% SHY). Fully invested at all
    times, monthly rebalance, no leverage / shorting / vol targeting.
  - Our deviations: (1) paper uses GOOGL explicitly in its data section —
    we use GOOGL (matches). (2) Zero qualifiers during a risk-on month is
    unspecified in the paper; we park in SHY (labeled fallback — occurred in
    0 months in our sample). (3) Our price panel starts 1995; the strategy
    window begins at the first month-end where all 7 stocks + TIP have a
    full 12-month history (2013-05-31 signal -> June 2013 positions).
  - Validation: paper reports CAGR 33.7%, Sharpe 1.21, Sortino 2.18,
    MaxDD -37.4%, vol 27.1% vs equal-weight Mag7 37.8% / -45.7%, QQQ 19.4%
    / Sharpe 1.11, SPY 14.0% / Sharpe 0.99 (common sample period, begins once
    12m histories exist for all assets). Our measured numbers are reported
    by __main__ below and compared against these.

ALGORITHM INTUITION:
  Keeps the Mag7 concentration bet (top-3 momentum leaders, equal-weighted) but adds a slow macro circuit breaker: TIP's 12-month momentum proxies real-rate stress, and when TIP itself is falling the strategy refuses equity exposure entirely. Momentum picks the leaders; the canary decides whether the tape deserves equity risk.

WHEN IT WORKS:
  Rate-shock/tightening regimes where growth equities and TIP fall together (2022): the filter sidestepped the second half of the bear. Leadership-rotation markets where the 13612 composite stays in the winning mega-caps.

WHEN IT DOESN'T:
  Uninterrupted bull markets — underperforms equal-weight Mag7 buy-and-hold (paper: 33.7% vs 37.8%) via filter/gate participation cost. Exogenous shocks (COVID Mar-2020): TIP 12m stayed positive (real yields falling) so the canary did not fire (-41.6% drawdown). Whipsaw around slow regime flips; re-entry lags V-bottoms.

PAPER-UNIQUE ITEMS:
  - 13612 composite: unweighted mean of 1/3/6/12-month total returns. Note
    this is NOT the HAA 13612 — same horizons, but HAA averages them as a
    regime signal on TIP/BIL; here the composite is a cross-sectional stock
    ranking score. Coincidence of horizons, different use.
  - Top-3 of exactly 7 named stocks (AAPL, MSFT, AMZN, GOOGL, META, NVDA,
    TSLA) — the paper's data section names GOOGL explicitly.
  - Absolute filter on the 12-month leg only (positive 12m total return),
    not on the composite.
  - Regime asset is TIP (TIPS ETF), defensive asset is SHY (1-3y Treasury)
    — NOT BIL. The 12-month TIP lookback is the paper's macro choice: TIP
    falls when real yields spike, which is when long-duration growth
    equities suffer most.
  - Month-end sampling of daily adjusted closes; signals at month-end t,
    positions held during month t+1.

DRAWDOWN ANATOMY (observed, 2013-05-31 -> 2026-10-09):
  - Episode: 2021-11-19 -> 2022-05-24 (-43.0%, MaxDD) -> recovered 2024-03-22.
    Cause: real-yield spike / growth multiple compression.
    Mechanism: the TIP canary is SLOW — TIP's own 12m return stayed positive
    through early 2022 (it takes a full year of real-yield pain to flip the
    signal), so the strategy rode NVDA/TSLA/AAPL down risk-on until June
    2022, then sat in SHY through December. The filter dodged the second
    half of the bear but ate the first ~6 months, which is where the MaxDD
    trough sits. Lesson: the canary protects against protracted tightening,
    not the opening leg.
    [observed]
  - Episode: 2020-02-19 -> 2020-03-18 (-41.6%) -> recovered 2020-06-01.
    Cause: exogenous COVID shock.
    Mechanism: TIP 12m was positive into the crash (real yields were
    FALLING — the canary's blind spot: it detects real-yield spikes, not
    growth scares). Strategy held TSLA/NVDA/MSFT straight through March.
    Fast V-recovery meant the damage repaired by June, but the episode
    proves the regime filter is not a general crash hedge.
    [observed]
  - Episode: 2025-01-23 -> 2025-04-08 (-38.9%) -> recovered 2026-04-27.
    Cause: tariff-shock selloff in mega-cap growth.
    Mechanism: concentrated 3-name portfolio — when the whole Mag7 cohort
    falls together, ranking within it cannot diversify; the 12m>0 absolute
    filter can only shrink the portfolio, not hedge it.
    [observed]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "mag7_regime")
  - Full library run: data/final_summary_report.csv
  - Strategy-specific: data/mag7_regime_validation.csv (written by __main__)
  - Plots: plots/ (dashboard PNGs)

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
    "yahoo": ["AAPL", "AMZN", "GOOGL", "META", "MSFT", "NVDA", "SHY", "TIP", "TSLA"],
    "fmp": [],
    "fred": [],
    "parquet": ["sp500_prices.parquet"],
    "csv": ["mag7_regime_validation.csv", "taa_prices.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
STOCK_PANEL = os.path.join(DATA, "sp500_prices.parquet")
TAA_PRICES = os.path.join(DATA, "taa_prices.csv")

MAG7 = ["AAPL", "MSFT", "AMZN", "GOOGL", "META", "NVDA", "TSLA"]

# ============================================================
# MAG7 REGIME MODE REGISTRY
# ============================================================
MAG7_REGIME_MODE_REGISTRY = {
    "mag7_regime": {
        "label": "Richman (2026) Mag7 Regime-Aware Momentum (13612 top-3, TIP canary -> SHY)",
        "tickers": {"canary": "TIP", "cash": "SHY"},
        "universe": list(MAG7),
        "top_n": 3,
        "mom_windows": [1, 3, 6, 12],
        "abs_filter_months": 12,
        "regime_months": 12,
        "citation": (
            "Richman (2026) 'Regime-Aware Risk Management in Concentrated "
            "Equity Portfolios: Evidence from the Magnificent Seven', SSRN "
            "(12 Jan 2026): monthly 13612 composite momentum (mean of 1/3/6/12m "
            "total returns), top-3 of Mag7 with positive 12m filter, TIP 12m "
            "canary -> risk-on equal-weight qualifiers / risk-off 100% SHY. "
            "Published: 33.7% CAGR / 1.21 Sharpe / -37.4% MaxDD."
        ),
    },
}

MODE_REGISTRY = MAG7_REGIME_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"Mag7Regime": ["mag7_regime"]}


class Mag7Regime(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "Mag7Regime":
        key = mode.lower()
        if key not in MAG7_REGIME_MODE_REGISTRY:
            raise ValueError(f"Unknown Mag7Regime mode: {mode}")
        cfg = MAG7_REGIME_MODE_REGISTRY[key].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return Mag7Regime(
            tickers=tickers,
            mode=key,
            universe=kwargs.pop("universe", cfg.get("universe", list(MAG7))),
            top_n=kwargs.pop("top_n", cfg.get("top_n", 3)),
            **kwargs,
        )

    def __init__(self, tickers, mode="mag7_regime", universe=None, top_n=3, **kwargs):
        super().__init__(min_history_months=14, **kwargs)
        self.tickers = dict(tickers)
        self.mode = mode
        self.universe = list(universe) if universe else list(MAG7)
        self.top_n = int(top_n)
        self.canary = self.tickers["canary"]  # TIP
        self.cash = self.tickers["cash"]  # SHY
        self.investable = []
        self._picks = {}
        self._regime = {}

    def _compute_monthly_weights(self, px_daily, taa_daily):
        # last-tradable-day labels (values unchanged; signal dates must be trading days)
        _td = (
            px_daily[px_daily.notna().any(axis=1)]
            .groupby(px_daily[px_daily.notna().any(axis=1)].index.to_period("M"))
            .tail(1)
            .index
        )
        # month_end() = resample("ME").last() values with last-trading-day
        # labels (#19 hand conversion); the period reindex below then drops
        # any month with no tradable day, exactly as before.
        px_m = month_end(px_daily[px_daily.notna().any(axis=1)], "last")
        px_m = px_m.set_axis(px_m.index.to_period("M")).reindex(_td.to_period("M"))
        px_m.index = _td
        months = px_m.index
        # TIP canary: last observation of each month on its own calendar,
        # aligned to the stock panel's months by year-month
        _tip_td = taa_daily[self.canary].groupby(taa_daily.index.to_period("M")).tail(1)
        tip_m = _tip_td.set_axis(_tip_td.index.to_period("M")).reindex(months.to_period("M"))
        tip_m.index = months

        # 13612 composite: unweighted mean of 1/3/6/12m total returns
        rets = {}
        for w in (1, 3, 6, 12):
            rets[w] = px_m / px_m.shift(w) - 1.0
        composite = sum(rets[w] for w in (1, 3, 6, 12)) / 4.0
        ret12 = rets[12]
        tip12 = tip_m / tip_m.shift(12) - 1.0

        cols = self.universe + [self.cash]
        B = pd.DataFrame(0.0, index=months, columns=cols)
        self.investable = cols

        # First month-end where every Mag7 name AND TIP have a 12m history
        first_ok = None
        for rdate in months:
            if ret12.loc[rdate, self.universe].notna().all() and np.isfinite(tip12.loc[rdate]):
                first_ok = rdate
                break
        if first_ok is None:
            raise RuntimeError(
                "Mag7Regime: no month where all Mag7 names and TIP have "
                "a full 12-month history (check Mag7/TIP price coverage)"
            )

        for rdate in months:
            if rdate < first_ok:
                continue
            risk_on = tip12.loc[rdate] > 0
            self._regime[rdate] = "risk-on" if risk_on else "risk-off"
            if not risk_on:
                B.loc[rdate, self.cash] = 1.0
                self._picks[rdate] = []
                continue
            comp = composite.loc[rdate, self.universe]
            r12 = ret12.loc[rdate, self.universe]
            ranked = comp.sort_values(ascending=False).index.tolist()
            qual = [t for t in ranked[: self.top_n] if r12[t] > 0]
            self._picks[rdate] = qual
            if qual:
                w = 1.0 / len(qual)
                for t in qual:
                    B.loc[rdate, t] = w
            else:
                # Unspecified in the paper; SHY is the only defensive slot.
                B.loc[rdate, self.cash] = 1.0

        # No zero-filling through the warmup: start at the first valid signal.
        rvalid = [d for d in months if d >= first_ok]
        B = B.loc[rvalid].reindex(months).ffill().fillna(0.0)
        sums = B.sum(axis=1)
        active = sums > 1e-12
        bad = active & ~np.isclose(sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"Mag7Regime weights do not sum to 1.0. First bad: {B.index[bad][0]}")
        return B

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0) -> AlgoResult:
        if prices_daily is not None:
            taa = prices_daily
            panel = prices_daily[self.universe].astype(float).sort_index()
        else:
            panel = pd.read_parquet(ensure_cache("sp500_prices.parquet")).sort_index()
            taa = pd.read_csv(TAA_PRICES, index_col=0, parse_dates=True).sort_index()
        missing = [t for t in self.universe if t not in panel.columns]
        if missing:
            raise RuntimeError(f"Mag7 tickers missing from panel: {missing}")
        B_m = self._compute_monthly_weights(panel[self.universe], taa)
        px = panel[self.universe].copy()
        px[self.cash] = taa[self.cash].astype(float)
        active = B_m[B_m.sum(axis=1) > 1e-12]
        if active.empty:
            nan_tickers = [
                t
                for t in self.universe + [self.canary, self.cash]
                if t not in taa.columns
                or (t in panel.columns and panel[t].isna().all())
                or (t in taa.columns and taa[t].isna().all())
            ]
            raise RuntimeError(
                f"Mag7Regime: no positive-weight months (all-NaN or no-signal tickers: {nan_tickers or 'unknown'})"
            )
        start = active.index.min()
        px = px.loc[start:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        keep = [c for c in self.investable if c in px.columns]
        X_d, B_m = X_d[keep], B_m[keep]
        # Month-end t signal decided at t (no lookahead); the runner's
        # B.shift(1) applies t+1 execution.
        B_d = B_m.reindex(px.index).ffill().fillna(0.0)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_daily_direct(None)


def main():
    import warnings

    warnings.filterwarnings("ignore")
    from utils_plotting import compute_stats

    rows = []
    for mode in MAG7_REGIME_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        try:
            algo = Mag7Regime.from_registry(mode)
            res = algo.run(None)
            s = compute_stats(res.equity)
            n_picks = np.mean([len(v) for v in algo._picks.values()]) if algo._picks else 0
            n_riskoff = sum(1 for v in algo._regime.values() if v == "risk-off")
            n_months = len(algo._regime)
            print(
                f"  CAGR {s['CAGR']:.2%}  Sharpe {s['Sharpe']:.2f}  "
                f"MaxDD {s['MaxDD']:.2%}  vol {s['Vol']:.2%}  "
                f"({s['Start']} -> {s['End']})"
            )
            print(f"  avg names held {n_picks:.1f}; risk-off months {n_riskoff}/{n_months}")
            print("  Paper claims: 33.7% CAGR / 1.21 Sharpe / -37.4% MaxDD (sample starts once 12m histories exist)")
            rows.append(
                {
                    "mode": mode,
                    "CAGR": s["CAGR"],
                    "Sharpe": s["Sharpe"],
                    "MaxDD": s["MaxDD"],
                    "Vol": s["Vol"],
                    "start": str(s["Start"]),
                    "end": str(s["End"]),
                    "avg_names": n_picks,
                    "riskoff_months": n_riskoff,
                }
            )
        except Exception as e:
            print(f"  FAILED: {type(e).__name__}: {e}", flush=True)
    if rows:
        out = os.path.join(DATA, "mag7_regime_validation.csv")
        pd.DataFrame(rows).to_csv(out, index=False)
        print(f"\nwrote {out}", flush=True)


if __name__ == "__main__":
    main()
