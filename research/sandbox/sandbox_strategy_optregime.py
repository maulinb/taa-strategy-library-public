#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper: Zakamulin, Valeriy (2026), "Rethinking Trend Following:
    Optimal Regime-Dependent Allocation", SSRN 6376479, Mar 9, 2026.
    Summary: https://alphaarchitect.com/rethinking-trend-following-optimal-regime-dependent-allocation/
    (Sourced via the Practitioner-lane dossier; Alpha Architect summary
    + paper abstract. Full estimation details need the paper — labeled.)
  - Status: LABELED RECONSTRUCTION.
  - What we implemented (from the summaries):
    * Take the detected market regime as given; derive the
      Sharpe-optimal (tangency) weight per regime from
      regime-conditional means and covariances (μ/Σ → Σ^{-1}μ style).
    * 2-regime: bull/bear via 12-month trend.
    * 4-regime: bull / bear / correction / rebound.
    * Key finding: optimal bear exposure is near zero/mildly positive,
      NOT full short — enforced via long-only clip.
    * OOS Jan 1998 → Dec 2025 on 18 Kenneth French diversified datasets:
      2-regime Sharpe 0.208 → 0.506 (vs time-series momentum);
      4-regime 0.496 → 0.628 (vs dynamic-speed momentum).
  - Our deviations / labeled choices:
    (a) Universe: 6 equity ETFs (SPY, QQQ, IWM, DIA, EFA, EEM) as the
        labeled proxy for "diversified equity datasets" (paper: 18
        French portfolios; we use tradable ETFs).
    (b) Market regime from SPY (labeled): 2-regime = 12m total return
        > 0 → bull else bear; 4-regime adds the 1m return sign:
        bull (12m>0,1m>0), correction (12m>0,1m<0),
        rebound (12m<0,1m>0), bear (12m<0,1m<0).
    (c) Regime-conditional μ, Σ estimated on the EXPANDING history of
        months spent in each regime (labeled; paper's estimator in the
        full text).
    (d) Weights = tangency Σ^{-1}μ per regime, clipped to [0, 1.0] per
        asset (long-only; the paper's "bear ≈ 0, not short"), rescaled
        to sum ≤ 1 (rest cash). Shrinkage: Σ + 1e-6·I.
    (e) Monthly rebalance at month-end close (B.shift(1)); 0 bps.
    (f) TSMOM baseline mode included for the paper's comparison.
  - Validation: (1) 2-regime must beat the TSMOM baseline on Sharpe
    (paper: 0.506 vs 0.208); (2) 4-regime must beat 2-regime
    (paper: 0.628 vs 0.496); (3) bear-regime weights must average near
    zero (paper's key finding).
  - Measured (6-ETF panel, 2005-01 -> 2026-10-09, 0 bps): 2r 11.19% /
    0.77 / -32.72%; 4r 5.95% / 0.51 / -32.52%; tsmom 7.92% / 0.60 /
    -33.87%. Check (1) PASSES (0.77 > 0.60); check (2) FAILS
    (0.51 < 0.77 — the labeled 12m/1m 4-regime split is too naive;
    the paper uses a proper regime model); check (3) PARTIAL
    (bear gross 0.41 vs bull 0.86 — de-risks but not to zero).
    Verdict: MIXED — the 2-regime core idea validates, the 4-regime
    needs the paper's regime estimator. Hold in sandbox; do not
    promote without the full paper.

ALGORITHM INTUITION:
  Classic trend-following uses one rule for all weather: long when the
  trend is up, short/flat when down, with the SAME position size logic
  in bull and bear. But the return distribution differs by regime —
  bull markets have positive drift with moderate vol; bears have
  negative drift with high vol; corrections/rebounds are transition
  noise. The Sharpe-optimal weight in each regime is Σ_regime^{-1}
  μ_regime: in bears, high vol + negative drift make the optimal weight
  ~0 (not short, because bear rallies are violent); in bulls, it's a
  full risk-on tangency weight. The bet: regimes are persistent enough
  that regime-conditional estimates beat unconditional ones, and the
  4-regime split separates true bears from sharp corrections (where
  staying invested pays).

WHEN IT WORKS:
  Clean regime separation: sustained bulls (2012-2019, 2023-2024) where
  the bull-regime tangency compounds; true bears (2008, 2022) where the
  ~0 weight sidesteps the drawdown. The 4-regime version earns its keep
  in choppy transitions (2020) by distinguishing correction from bear.

WHEN IT DOESN'T:
  Regime flicker: when the 12m trend whipsaws (2015-2016, 2018), the
  regime label flips and the book churns between bull/bear weights.
  The expanding regime-conditional estimates are slow to adapt to a
  NEW regime type (e.g., the first inflation bear).

PAPER-UNIQUE ITEMS:
  - Regime-CONDITIONAL tangency weights (not regime-timed binary
    in/out) — the position SIZE is optimized per regime.
  - The "bear ≈ 0, not short" finding — contradicts the naive
    symmetric trend-following intuition.
  - 4-regime bull/bear/correction/rebound split beating 2-regime.
  - OOS from 1998 with parameters estimated on 1926-1968 (the paper's
    honest long-horizon test).

DRAWDOWN ANATOMY:
  - Episode: 2008. Bear regime → ~0 weight → sidesteps most of the
    crash; the risk is late regime detection (12m trend lags).
    [to verify]
  - Episode: 2020. 4-regime should label Mar-2020 a correction/rebound
    rather than a full bear — expect the 4-regime book to recover
    faster than the 2-regime. [to verify]
  - Lesson: the drawdown risk is regime misclassification, not market
    direction — the weights themselves are conservative.

WHERE TO FIND RESULTS:
  - Sandbox file: research/sandbox/sandbox_strategy_optregime.py
    (this file; NOT in the paper map — sandbox builds are logged on
    promotion, not before).
  - Source: SSRN 6376479; Alpha Architect summary.
  - Paper map row: added only if/when promoted to strategy_optregime.py.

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
from dataclasses import dataclass

import numpy as np
import pandas as pd

from algo import Algo  # noqa: F401  (imported for style parity)
from result import AlgoResult  # noqa: F401

HERE = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(HERE, "data")

# (a) labeled diversified-equity proxy universe
UNIVERSE = ["SPY", "QQQ", "IWM", "DIA", "EFA", "EEM"]
W_MAX = 1.0  # (d) per-asset long-only clip


def _load_prices() -> pd.DataFrame:
    frames = {}
    for t in UNIVERSE:
        # reuse acanto8a vintage where available, else download
        for prefix in ("acanto8a", "optregime"):
            p = os.path.join(DATA_DIR, f"{prefix}_{t}_daily.csv")
            if os.path.exists(p):
                break
        df = pd.read_csv(p, index_col=0, parse_dates=True, header=[0, 1])
        df.index = pd.to_datetime(df.index, errors="coerce")
        df = df[~df.index.isna()]
        lvl0 = "Adj Close" if "Adj Close" in df.columns.get_level_values(0) else "Close"
        s = df.xs(lvl0, axis=1, level=0).iloc[:, 0].astype(float)
        frames[t] = s[~s.index.duplicated(keep="first")].rename(t)
    px = pd.DataFrame(frames).sort_index()
    return px[px.index.dayofweek < 5]


# ============================================================
# OPTREGIME MODE REGISTRY (3 modes)
# ============================================================
OPTREGIME_MODE_REGISTRY = {
    "optregime_2r": {
        "label": "Regime-optimal 2-regime (bull/bear, paper)",
        "regimes": 2,
        "citation": ("Zakamulin (2026) 'Rethinking Trend Following', SSRN 6376479, 2-regime."),
    },
    "optregime_4r": {
        "label": "Regime-optimal 4-regime (bull/bear/correction/rebound)",
        "regimes": 4,
        "citation": ("Zakamulin (2026), 4-regime variant."),
    },
    "optregime_tsmom": {
        "label": "Classic time-series momentum baseline (paper's benchmark)",
        "regimes": 0,
        "citation": ("Zakamulin (2026), TSM benchmark."),
    },
}

MODE_REGISTRY = OPTREGIME_MODE_REGISTRY


@dataclass
class OptRegimeResults:
    B: pd.DataFrame
    X: pd.DataFrame
    equity: pd.Series


class OptRegime(Algo):
    """Zakamulin (2026) regime-dependent optimal allocation: tangency
    weights per detected regime. Monthly rebalance."""

    def __init__(self, regimes=2, mode="optregime_2r", **kwargs):
        super().__init__(min_history_days=24 * 21 + 30, **kwargs)
        self.regimes = regimes
        self.mode = mode

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "OptRegime":
        key = mode.lower()
        if key not in OPTREGIME_MODE_REGISTRY:
            raise ValueError(f"Unknown optregime mode: {mode}")
        cfg = OPTREGIME_MODE_REGISTRY[key]
        kwargs.pop("mode", None)
        return OptRegime(regimes=cfg["regimes"], mode=key, **kwargs)

    def _regime(self, r12, r1):
        if self.regimes == 2:
            return "bull" if r12 > 0 else "bear"
        if r12 > 0:
            return "bull" if r1 > 0 else "correction"
        return "rebound" if r1 > 0 else "bear"

    def run(self, price_df: pd.DataFrame = None) -> OptRegimeResults:
        prices = _load_prices()
        idx = prices.index
        me = prices.resample("ME").last().dropna(how="all")
        rets_m = me.pct_change()

        r12 = me["SPY"] / me["SPY"].shift(12) - 1.0
        r1 = me["SPY"] / me["SPY"].shift(1) - 1.0
        regimes = pd.Series(
            [self._regime(a, b) if np.isfinite(a) and np.isfinite(b) else np.nan for a, b in zip(r12, r1)],
            index=me.index,
        )

        rdates = me.index[(me.index >= "2005-01-31") & regimes.notna()]
        monthly_w = pd.DataFrame(0.0, index=rdates, columns=UNIVERSE)

        for T in rdates:
            reg = regimes.loc[T]
            if self.regimes == 0:  # TSMOM baseline: sign(12m-1m) per asset
                mom = me.shift(1).loc[T] / me.shift(12).loc[T] - 1.0
                for t in UNIVERSE:
                    if np.isfinite(mom[t]) and mom[t] > 0:
                        monthly_w.loc[T, t] = 1.0 / len(UNIVERSE)
                continue
            # Regime-conditional tangency on expanding history.
            hist_reg = rets_m.loc[:T][regimes.loc[:T] == reg].iloc[:-1]
            if len(hist_reg) < 24:
                continue
            mu = hist_reg.mean().values
            Sigma = np.cov(hist_reg.values, rowvar=False)
            Sigma = (Sigma + Sigma.T) / 2 + np.eye(len(UNIVERSE)) * 1e-6
            try:
                w = np.linalg.solve(Sigma, mu)
            except np.linalg.LinAlgError:
                continue
            w = np.clip(w, 0, W_MAX)  # (d) long-only: bear ≈ 0, not short
            s = w.sum()
            if s > 1.0:
                w = w / s
            monthly_w.loc[T] = w

        B = monthly_w.reindex(idx, method="ffill").fillna(0.0)
        first = rdates[0]
        B = B.loc[B.index >= first]
        Xg = prices.pct_change().add(1.0).fillna(1.0).loc[B.index]
        port = (B.shift(1) * (Xg - 1.0)).sum(axis=1)
        equity = (1.0 + port.fillna(0.0)).cumprod()
        return OptRegimeResults(B=B, X=Xg, equity=equity)


__all__ = ["OptRegime", "OPTREGIME_MODE_REGISTRY", "OptRegimeResults", "MODE_REGISTRY"]


# ============================================================
if __name__ == "__main__":
    # ensure EFA/EEM/DIA/IWM/QQQ/SPY CSVs exist (download missing)
    import yfinance as yf

    for _t in UNIVERSE:
        _p = os.path.join(DATA_DIR, f"optregime_{_t}_daily.csv")
        _pa = os.path.join(DATA_DIR, f"acanto8a_{_t}_daily.csv")
        if not os.path.exists(_p) and not os.path.exists(_pa):
            yf.download(_t, start="2000-01-01", auto_adjust=False, progress=False).to_csv(_p)
            print("downloaded", _t, flush=True)

    def _stats(eq: pd.Series):
        n = len(eq)
        cagr = float(eq.iloc[-1] ** (252.0 / n) - 1.0)
        r = eq.pct_change().dropna()
        sharpe = float(r.mean() / r.std() * np.sqrt(252.0)) if r.std() > 0 else 0.0
        maxdd = float((eq / eq.cummax() - 1.0).min())
        return cagr, sharpe, maxdd

    for _smoke_mode in OPTREGIME_MODE_REGISTRY:
        _smoke_algo = OptRegime.from_registry(_smoke_mode)
        _res = _smoke_algo.run()
        _c, _s, _d = _stats(_res.equity)
        print(f"{_smoke_mode}: CAGR={_c:.2%} Sharpe={_s:.2f} MaxDD={_d:.2%} (n={len(_res.equity)})", flush=True)
    print("paper: 2-regime Sharpe 0.506 vs TSM 0.208; 4-regime 0.628.")
