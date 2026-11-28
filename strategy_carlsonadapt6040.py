#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Author: Tom Carlson (2025/26); rules independently reviewed and
    backtested in a portfoliooptimizer.io review, Sep 2026.
  - URL: https://portfoliooptimizer.io/blog/tom-carlson-adaptive-60-40-portfolio-momentum-based-selection-of-stock-diversifiers/
  - Status: labeled reconstruction from the review's stated construction
    rules (no code published by Carlson; review is the primary source).
  - What we implemented: month-end 60% SPY + 40% into the single defensive
    asset (TLT, GLD, DBC) with the highest equal-weighted average of
    absolute total returns over 1, 3, 6, 12 months (Keller-style 13612
    composite); no absolute-momentum filter; monthly rebalance.
  - Deviations: none vs the review's stated rules. Window is shorter than
    the review's (see WHERE TO FIND RESULTS).
  - Validation: ours vs review published (review: Feb 1989 -> Aug 2026,
    12.3% CAGR / 10.7% vol / 1.14 Sharpe / -31.2% MaxDD monthly). Our
    measured numbers are on the real-ETF window only — see WHERE TO FIND
    RESULTS for the exact window and figures.

ALGORITHM INTUITION:
  The classic 60/40 dies when bonds stop diversifying stocks (2022 regime).
  Instead of a static 40% bond sleeve, this keeps the 60% equity anchor and
  makes the defensive 40% adaptive: each month-end it parks the sleeve in
  whichever of long Treasuries, gold, or broad commodities has the
  strongest multi-horizon momentum. The bet is that relative momentum
  across macro hedges picks the diversifier matched to the current shock —
  bonds for recessions, gold for monetary instability, commodities for
  stagflation/supply shocks — rather than relying on one hedge for all
  regimes.

WHEN IT WORKS:
  Regime shifts where the diversifier rotation matches the shock: 2008
  (flight to Treasuries), 2020 (gold bid), 2022 (commodities while bonds
  sold off with stocks). Works when the best diversifier's trend persists
  for months — the 13612 composite is slow by design, so it needs
  macro regimes, not week-long panics.

WHEN IT DOESN'T:
  Correlated selloffs where all three diversifiers fall together (then the
  40% sleeve is dead weight with extra whipsaw). Choppy range-bound
  markets where momentum leadership flips monthly, generating turnover
  with no payoff. The vanilla version has NO absolute-momentum filter, so
  it will hold a diversifier in a grinding downtrend if it is merely the
  least-bad of the three — the review notes this explicitly.

PAPER-UNIQUE ITEMS:
  - Defensive sleeve: exactly 40% in ONE asset (winner-take-all), not a
    blend. Score = (R1 + R3 + R6 + R12)/4 of absolute total returns.
  - No absolute-momentum gate in the vanilla version (Carlson's separate
    "Defense First" framework adds one; we do not implement it here).
  - Equity leg is a static 60% SPY — no adaptivity there.
  - Review's overfitting caveat: the Sharpe beats ~all 500k random
    60%+{TLT,GLD,DBC} portfolios. Construction is simple (only the 1/3/6/12
    lookbacks are tunable), but treat the headline Sharpe with caution.

DRAWDOWN ANATOMY:
  - Episode: 2022 inflation shock (review window): the review's adaptive
    MaxDD is -31.2%, WORSE than static 60/40's -28.4% — adaptivity bought
    return, not drawdown protection, in this episode.
    Cause: stock-bond positive correlation regime; the adaptive sleeve
    rotated into commodities late and could not fully offset the equity
    drawdown.
    Mechanism: winner-take-all momentum is slow to rotate when leadership
    flips within a correlated selloff.
    Lesson: adaptivity improves CAGR/Sharpe here, not MaxDD — do not
    sell this as a drawdown hedge.
    [observed in published numbers]
  - Episode: 2008 GFC (inferred): sleeve should have been in TLT during
    the flight to quality; equity leg still -60% gross -> ~-35% portfolio.
    [inferred from strategy type; our real-ETF window starts 2007 so only
    partially observed]
  - Episode: whipsaw months (inferred): momentum leadership flipping
    between GLD and DBC in choppy markets costs turnover and return.
    [inferred from strategy type]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (row for this file — our
    result vs the review's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv
  - Validation gap: the review's window (Feb 1989 -> Aug 2026) uses proxy
    chains for TLT (incepted 2002), GLD (2004), DBC (2006). Our run uses
    real ETF data only, so it starts at the first month-end with 12-month
    momentum for all three defensives (DBC-constrained, ~Mar 2007) and
    runs to the latest panel date. Measured Oct 2026 on Feb 2007 ->
    Oct 2026: 12.79% CAGR / 11.87% vol / 0.85 Sharpe (no-rf) / -35.33%
    MaxDD (daily; review's -31.2% is monthly). Same-window static 60/40
    (SPY/TLT): 8.59% / 10.09% / 0.69 / -29.92% — the adaptive sleeve
    beats static 60/40 by +4.2pp CAGR / +0.16 Sharpe on the same window,
    directionally consistent with the review's claim (12.3 vs 9.1).
    The Sharpe gap to published (0.85 vs 1.14) is window-driven:
    1989-2007 was the secular bond bull market, absent from our window.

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
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["DBC", "GLD", "SPY", "TLT"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["taa_prices.csv"],
}

# ============================================================
# MODE REGISTRY — per-algorithm ticker roles
# ============================================================
# Roles: equity -> 60% anchor; defensives -> 40% winner-take-all sleeve.
# Algo logic reads tickers from self.config["tickers"], never literals.
CARLSON_ADAPTIVE6040_REGISTRY = {
    "carlson_adaptive6040": {
        "label": "Carlson Adaptive 60/40 (vanilla)",
        "tickers": {
            "equity": "SPY",
            "bond": "TLT",
            "gold": "GLD",
            "commodity": "DBC",
        },
        "equity_weight": 0.60,
        "defensive_weight": 0.40,
        "lookbacks": [1, 3, 6, 12],
        "citation": (
            "Tom Carlson (2025/26), Adaptive 60/40; construction rules per "
            "portfoliooptimizer.io Sep 2026 review: month-end 60% SPY + 40% "
            "best of TLT/GLD/DBC by equal-weighted 1/3/6/12m absolute "
            "returns; no absolute-momentum filter; monthly rebalance."
        ),
    },
}

MODE_REGISTRY = CARLSON_ADAPTIVE6040_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"CarlsonAdaptive6040": ["carlson_adaptive6040"]}


# ============================================================
# CARLSON ADAPTIVE 60/40
# ============================================================
class CarlsonAdaptive6040(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "CarlsonAdaptive6040":
        key = mode.lower()
        if key not in CARLSON_ADAPTIVE6040_REGISTRY:
            raise ValueError(f"Unknown Carlson Adaptive 60/40 mode: {mode}")
        cfg = CARLSON_ADAPTIVE6040_REGISTRY[key].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return CarlsonAdaptive6040(mode=key, tickers=tickers, config=cfg, **kwargs)

    def __init__(self, mode="carlson_adaptive6040", tickers=None, config=None, **kwargs):
        super().__init__(min_history_months=12, **kwargs)
        self.config = dict(config) if config else {}
        self.tickers = dict(tickers) if tickers else dict(self.config.get("tickers", {}))
        if not self.tickers:
            raise ValueError("tickers dict (role -> ticker) is required.")
        self.mode = mode
        self.equity_w = float(self.config.get("equity_weight", 0.60))
        self.defensive_w = float(self.config.get("defensive_weight", 0.40))
        self.lookbacks = list(self.config.get("lookbacks", [1, 3, 6, 12]))

        self.equity_ticker = self.tickers["equity"]
        self.defensive_tickers = [self.tickers["bond"], self.tickers["gold"], self.tickers["commodity"]]
        self.investable = [self.equity_ticker] + self.defensive_tickers

    # --------------------------------------------------------
    # 13612-style composite momentum (equal-weighted average of
    # absolute total returns over the configured lookbacks)
    # --------------------------------------------------------
    def _composite_momentum(self, prices_m: pd.DataFrame) -> pd.DataFrame:
        scores = pd.DataFrame(index=prices_m.index, columns=prices_m.columns, dtype=float)
        for col in prices_m.columns:
            rets = [prices_m[col].pct_change(m) for m in self.lookbacks]
            scores[col] = sum(rets) / len(rets)
        return scores

    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        required = self.investable
        missing = [a for a in required if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")
        prices_m = prices_daily[required].groupby(prices_daily.index.to_period("M")).tail(1)
        valid_dates = []
        need = max(self.lookbacks) + 1  # 13 monthly obs for 12m return
        for asset in required:
            s = prices_m[asset].dropna()
            if len(s) < need:
                raise ValueError(f"{asset} has only {len(s)} monthly observations; at least {need} required.")
            valid_dates.append(s.index[need - 1])
        return max(valid_dates)

    def _compute_monthly_weights(self, prices_daily: pd.DataFrame) -> pd.DataFrame:
        prices_m = prices_daily[self.investable].groupby(prices_daily.index.to_period("M")).tail(1)
        mom = self._composite_momentum(prices_m[self.defensive_tickers])

        B = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)
        for date in prices_m.index:
            row = mom.loc[date].dropna()
            # Vanilla version: no absolute-momentum filter — always hold the
            # highest-scoring defensive asset, even if its score is negative.
            best = row.idxmax() if not row.empty else self.defensive_tickers[0]
            B.loc[date, self.equity_ticker] = self.equity_w
            B.loc[date, best] = self.defensive_w

        sums = B.sum(axis=1).values
        if not np.allclose(sums, 1.0, atol=1e-10):
            raise RuntimeError("Monthly weights do not sum to 1.0.")
        return B

    def run_daily_direct(self, prices_daily: pd.DataFrame, initial_wealth: float = 1.0) -> AlgoResult:
        monthly_weights = self._compute_monthly_weights(prices_daily)
        start_date = self.compute_valid_start_date(prices_daily)

        px = prices_daily[self.investable].loc[start_date:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)

        combined = monthly_weights.index.union(px.index).sort_values()
        B_d = monthly_weights.reindex(combined).ffill().reindex(px.index).fillna(0.0).reindex(columns=self.investable)

        active = B_d.sum(axis=1) > 1e-12
        if active.any():
            bad = ~np.isclose(B_d.loc[active].sum(axis=1).values, 1.0, atol=1e-10)
            if bad.any():
                raise RuntimeError("Daily weights do not sum to 1.0.")

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, _ = self.strip_until_all_tickers_valid(S[self.investable].copy())
        return self.run_daily_direct(S_clean)


# ============================================================
# MAIN — smoke test + validation vs published numbers
# ============================================================
def _load_panel(tickers):
    from data_loader import load_prices_with_fallback

    panel = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "taa_prices.csv")
    return load_prices_with_fallback(tickers, csv_path=panel, force_local=True)


def main():
    mode = "carlson_adaptive6040"
    cfg = CARLSON_ADAPTIVE6040_REGISTRY[mode]
    tickers = sorted(set(cfg["tickers"].values()))
    prices = _load_panel(tickers)

    algo = CarlsonAdaptive6040.from_registry(mode)
    res = algo.run(prices)

    daily_rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
    equity = (1 + daily_rets).cumprod()

    years = (equity.index[-1] - equity.index[0]).days / 365.25
    cagr = equity.iloc[-1] ** (1 / years) - 1
    vol = daily_rets.std() * np.sqrt(252)
    sharpe = (daily_rets.mean() / daily_rets.std()) * np.sqrt(252) if daily_rets.std() > 0 else np.nan
    max_dd = (equity / equity.cummax() - 1).min()

    print(f"mode: {mode}")
    print(f"window: {equity.index[0].date()} -> {equity.index[-1].date()}")
    print(f"OURS      CAGR {cagr:.2%} | vol {vol:.2%} | Sharpe {sharpe:.2f} | MaxDD {max_dd:.2%}")
    print(
        "PUBLISHED CAGR 12.30% | vol 10.70% | Sharpe 1.14 | MaxDD -31.20% "
        "(Feb 1989 -> Aug 2026, monthly, proxy chains for TLT/GLD/DBC)"
    )
    print(
        "NOTE: published window uses proxies back to 1989; ours uses real "
        "ETF data only (DBC-constrained start). Same-window static-60/40 "
        "comparison is the honest validation."
    )

    # Same-window static 60/40 benchmark (monthly rebalance, same tickers)
    px = prices[[cfg["tickers"]["equity"], cfg["tickers"]["bond"]]].loc[equity.index[0] : equity.index[-1]]
    rets = px.pct_change(fill_method=None).fillna(0.0)
    bench_rets = 0.6 * rets.iloc[:, 0] + 0.4 * rets.iloc[:, 1]
    bench_eq = (1 + bench_rets).cumprod()
    by = (bench_eq.index[-1] - bench_eq.index[0]).days / 365.25
    bcagr = bench_eq.iloc[-1] ** (1 / by) - 1
    bvol = bench_rets.std() * np.sqrt(252)
    bsh = (bench_rets.mean() / bench_rets.std()) * np.sqrt(252)
    bdd = (bench_eq / bench_eq.cummax() - 1).min()
    print(f"STATIC60/40 CAGR {bcagr:.2%} | vol {bvol:.2%} | Sharpe {bsh:.2f} | MaxDD {bdd:.2%}  (same window)")


if __name__ == "__main__":
    main()
