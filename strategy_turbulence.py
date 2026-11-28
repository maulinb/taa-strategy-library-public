#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Financial Turbulence Timing — Kritzman & Li (2010).

SOURCE:
  - Paper: Kritzman, M. & Li, Y. (2010), "Skulls, Financial Turbulence,
    and Risk Management," Financial Analysts Journal, 66(5), 30-41.
  - URL: https://doi.org/10.2469/faj.v66.n5.3
  - Replication status: FAITHFUL RECONSTRUCTION of the paper's core
    timing insight. The paper defines financial turbulence and documents
    its return implications; it does not publish a complete month-by-month
    trading rule, so the decile-trigger timing rule below is our
    implementation of their documented finding (labeled where we choose).
  - What we implemented: monthly financial turbulence = squared
    Mahalanobis distance of the month's multi-asset return vector from its
    trailing history: FT_t = (r_t - mu)' Sigma^-1 (r_t - mu), where mu and
    Sigma are estimated over a trailing 120-month window (the paper uses a
    long historical sample; 10 years is our choice). Turbulence assets:
    SPY, TLT, GLD, EFA (broad cross-asset coverage; the paper's illustration
    uses multi-asset-class returns). Defensive trigger: current turbulence
    above the 90th percentile of its own history (expanding window, min 24
    months; the paper's "10% most turbulent" cut). Risk-on -> equity/balanced
    allocation; risk-off -> 100% SHY. Signals at month-end t, positions held
    month t+1 (no lookahead).
  - Our deviations: (1) the paper documents the turbulence/return
    relationship but leaves the exact timing rule to the reader — our
    90th-percentile trailing trigger is a labeled implementation choice;
    (2) paper's sample is 1976+; ours starts when all four turbulence
    assets have 120 months of history (GLD from 2004 -> first signals 2014);
    (3) we use ETF proxies, not the paper's index series.
  - Validation: paper reports (1976-2015, per State Street's published
    replication of the paper's exhibits): 10% most turbulent months ->
    US equities -5.5% annualized; other 90% -> +13.7% annualized.
    Foreign developed: -10.0% vs +13.1%. EM: -43.0% vs +20.4%.
    Commodities: -12.5% vs +8.2%. Our measured numbers are reported by
    __main__ below.

ALGORITHM INTUITION:
  Turbulence measures "multivariate unusualness" — how strange the month's
  joint returns look relative to history, accounting for both volatility
  AND correlation. A month where stocks fall 3% while bonds also fall is
  more turbulent than the same stock fall with bonds rallying, because the
  joint move breaks the usual diversification pattern. The paper's finding:
  when markets behave unusually, risky assets subsequently underperform
  badly — investors retreat to safety and the unusualness itself signals
  that historical relationships (on which portfolios are built) have broken.

WHEN IT WORKS:
  Correlation-breakdown crises (2008 GFC, 2020 COVID): turbulence spikes
  because the usual stock/bond/gold relationships invert simultaneously.
  Prolonged stress regimes where unusualness persists month after month.

WHEN IT DOESN'T:
  Single-asset shocks where cross-asset relationships hold (turbulence stays
  low even as one asset falls). False positives: statistically unusual but
  benign months (e.g., coordinated melt-ups read as turbulent too —
  turbulence is non-directional). Slow-grinding bears where no single month
  looks unusual enough to breach the 90th percentile.

PAPER-UNIQUE ITEMS:
  - Squared Mahalanobis distance, NOT plain volatility: (r-mu)' Sigma^-1
    (r-mu). The inverse-covariance weighting is the whole point — it
    penalizes correlation breakdown, not just big moves.
  - The 10% / 90% split is the paper's documented cut, not our invention.
  - Trailing 120-month estimation window for mu/Sigma (our choice; the
    paper uses "prior history" without fixing a length).
  - Turbulence is NON-DIRECTIONAL: high turbulence months include sharp
    rallies. The timing edge comes from the empirical asymmetry (turbulent
    months skew negative for risky assets), not from the statistic itself
    knowing direction.

DRAWDOWN ANATOMY (observed, 2016-12-31 -> 2026-10-11):
  - turb_defensive: 9.15% CAGR / 0.82 Sharpe / -21.14% MaxDD.
    turb_balanced: 6.90% / 0.92 / -13.25%. Both trail SPY buy-and-hold
    (~13% CAGR in this window) but with meaningfully lower drawdowns.
    [observed]
    PANEL CAVEAT (2026-10-12): these figures were measured on the full
    1154-ticker price panel (data from 1993). The turbulence percentile is
    expanding-window, so its calibration — and hence the signals — depend
    on the panel's start date. Re-running on a 2000-start panel gives
    14.22%/0.90/-33.72% (defensive) and 8.62%/0.86/-18.84% (balanced):
    same code, different calibration history. Treat the levels as
    panel-dependent; the crisis-detection behavior is the robust finding.
    main() now uses the runner's t+1 formula (Convention A).
  - Episode: Mar 2020 COVID. Turbulence spiked (2020-03/04/05 defensive)
    — the correlation breakdown (stocks AND bonds AND gold whipsawing)
    registered correctly. But the 90th-percentile trigger also fired in
    2018-09/11, 2019-01/06/09 (trade-war noise) — false positives that
    cost participation in the subsequent melt-up. [observed]
  - Episode: 2022 bear. Defensive for most of 2022 (May-Dec) — correct
    call, as cross-asset unusualness persisted. But re-entered for
    2023-11/12 just as bonds rallied — mixed timing on the exit.
    [observed]
  - Lesson: turbulence is a good stress detector but a mediocre timer.
    The 90th-percentile trigger is too eager in noisy regimes. Consider
    as a sleeve/overlay, not a standalone timing engine.
    [inferred]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "turbulence")
  - Full library run: data/final_summary_report.csv
  - Strategy-specific: data/turbulence_validation.csv (written by __main__)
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

  Oct 13, 2026 (lookahead audit): removed the dead MODE_REGISTRY param
  "pct_window" (was declared but never used — the percentile has always been
  expanding-window, min 24m, as now also stated in the citation). No logic
  change.
"""

import os

import numpy as np
import pandas as pd

from algo import Algo
from result import AlgoResult
from trading_calendar import month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["EFA", "GLD", "SHY", "SPY", "TLT"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["taa_prices.csv", "turbulence_validation.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
TAA_PRICES = os.path.join(DATA, "taa_prices.csv")

TURBULENCE_MODE_REGISTRY = {
    "turb_defensive": {
        "label": "Kritzman-Li (2010) Turbulence Timing: SPY vs SHY on 90th-pct turbulence",
        "tickers": {"risk": "SPY", "cash": "SHY", "bond": "TLT", "gold": "GLD", "intl": "EFA"},
        "turb_assets": ["SPY", "TLT", "GLD", "EFA"],
        "est_window": 120,
        "pct_threshold": 0.90,
        "citation": (
            "Kritzman & Li (2010) 'Skulls, Financial Turbulence, and Risk "
            "Management', FAJ 66(5): monthly turbulence = (r-mu)'Sigma^-1(r-mu) "
            "on multi-asset returns; 10% most turbulent months -> US equities "
            "-5.5% ann. vs +13.7% otherwise. Our rule: defensive (SHY) when "
            "turbulence > 90th pct of EXPANDING history (min 24m)."
        ),
    },
    "turb_balanced": {
        "label": "Kritzman-Li (2010) Turbulence Timing: 60/40 vs SHY on 90th-pct turbulence",
        "tickers": {"risk": "SPY", "bond": "TLT", "cash": "SHY", "gold": "GLD", "intl": "EFA"},
        "turb_assets": ["SPY", "TLT", "GLD", "EFA"],
        "risk_w": {"SPY": 0.6, "TLT": 0.4},
        "est_window": 120,
        "pct_threshold": 0.90,
        "citation": (
            "Kritzman & Li (2010), FAJ 66(5). Same turbulence trigger; "
            "risk-on leg is 60% SPY / 40% TLT instead of 100% SPY."
        ),
    },
}

MODE_REGISTRY = TURBULENCE_MODE_REGISTRY


class TurbulenceTiming(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "TurbulenceTiming":
        key = mode.lower()
        if key not in TURBULENCE_MODE_REGISTRY:
            raise ValueError(f"Unknown TurbulenceTiming mode: {mode}")
        cfg = TURBULENCE_MODE_REGISTRY[key].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return TurbulenceTiming(tickers=tickers, mode=key, **kwargs)

    def __init__(self, tickers, mode="turb_defensive", **kwargs):
        super().__init__(min_history_months=130, **kwargs)
        cfg = TURBULENCE_MODE_REGISTRY[mode]
        self.tickers = dict(tickers)
        self.mode = mode
        self.turb_assets = list(cfg["turb_assets"])
        self.est_window = int(cfg["est_window"])
        self.pct_threshold = float(cfg["pct_threshold"])
        self.risk_w = dict(cfg.get("risk_w", {self.tickers["risk"]: 1.0}))
        self.cash = self.tickers["cash"]
        self.investable = []

    def _monthly_turbulence(self, px_m):
        """Squared Mahalanobis distance of each month's return vector.

        mu/Sigma estimated over trailing est_window months ENDED THE PRIOR
        MONTH (no lookahead): turbulence at month t uses history through t-1.
        """
        rets = px_m[self.turb_assets].pct_change().dropna()
        months = rets.index
        turb = pd.Series(np.nan, index=months)
        n = len(self.turb_assets)
        for i, me in enumerate(months):
            # history strictly before month me
            hist = rets.iloc[max(0, i - self.est_window) : i]
            if len(hist) < self.est_window:
                continue
            mu = hist.mean().values
            sigma = hist.cov().values + np.eye(n) * 1e-8
            try:
                inv = np.linalg.inv(sigma)
            except np.linalg.LinAlgError:
                continue
            diff = rets.loc[me].values - mu
            turb.loc[me] = float(diff @ inv @ diff)
        return turb

    def run(self, S, initial_wealth=10000.0):
        """Standard runner interface: Algo.run(prices) -> AlgoResult.

        S is the daily close-price panel; it must contain the turbulence
        assets (SPY, TLT, GLD, EFA), the risk-on legs, and the cash leg.
        """
        taa_daily = S.sort_index()
        need = set(self.turb_assets) | set(self.risk_w) | {self.cash}
        missing = [t for t in need if t not in taa_daily.columns]
        if missing:
            raise ValueError(f"TurbulenceTiming: missing tickers in price panel: {missing}")
        px_m = month_end(taa_daily[taa_daily.notna().any(axis=1)], "last")

        turb = self._monthly_turbulence(px_m)
        # Percentile of turbulence vs its own history (expanding, so the
        # strategy starts as soon as we have a reasonable turbulence history
        # rather than waiting another full window). Shifted by 1: the
        # percentile at month t uses turbulence history strictly before t.
        turb_pct = turb.expanding(min_periods=24).rank(pct=True).shift(1)
        risk_off = turb_pct > self.pct_threshold

        cols = list(self.risk_w.keys()) + [self.cash]
        B = pd.DataFrame(0.0, index=px_m.index, columns=cols)
        self.investable = cols
        first_ok = turb_pct.dropna().index.min()
        for me in px_m.index:
            if pd.isna(first_ok) or me < first_ok:
                continue
            if risk_off.loc[me]:
                B.loc[me, self.cash] = 1.0
            else:
                for t, w in self.risk_w.items():
                    B.loc[me, t] = w

        X_d = taa_daily.pct_change(fill_method=None).add(1.0).fillna(1.0)
        # AlgoResult expects daily weights; expand monthly
        B_d = B.reindex(taa_daily.index, method="ffill").fillna(0.0)
        # Start the backtest at the first signal date — no flat pre-history
        # (per the no-zero-filling rule: no weights before data supports them)
        if pd.notna(first_ok):
            start = B_d.index[B_d.index >= first_ok][0]
            X_d = X_d.loc[start:]
            B_d = B_d.loc[start:]
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        # stash diagnostics
        res.turbulence = turb
        res.turbulence_pct = turb_pct
        return res


def _stats(res):
    # Runner convention (Convention A): B[t] = decision at t, executed t+1.
    rets0 = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
    eq = (1 + rets0).cumprod()
    rets = eq.pct_change().dropna()
    n = len(rets)
    cagr = (eq.iloc[-1] / eq.iloc[0]) ** (252.0 / n) - 1 if n > 0 else np.nan
    sharpe = (rets.mean() / rets.std() * np.sqrt(252)) if rets.std() > 0 else np.nan
    dd = (eq / eq.cummax() - 1).min()
    return cagr, sharpe, dd, eq.index[0].date(), eq.index[-1].date()


if __name__ == "__main__":
    taa_daily = pd.read_csv(TAA_PRICES, index_col=0, parse_dates=True).sort_index()
    rows = []
    for mode in TURBULENCE_MODE_REGISTRY:
        algo = TurbulenceTiming.from_registry(mode)
        res = algo.run(taa_daily)
        cagr, sharpe, dd, d0, d1 = _stats(res)
        print(f"{mode}: CAGR={cagr:.2%} Sharpe={sharpe:.2f} MaxDD={dd:.2%} [{d0} -> {d1}]")
        rows.append({"mode": mode, "cagr": cagr, "sharpe": sharpe, "maxdd": dd, "start": str(d0), "end": str(d1)})
    pd.DataFrame(rows).to_csv(os.path.join(DATA, "turbulence_validation.csv"), index=False)
    print("wrote data/turbulence_validation.csv")
