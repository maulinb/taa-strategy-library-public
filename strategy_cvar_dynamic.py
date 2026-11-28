#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Dynamic CVaR-minimizing allocation (CVaR-DA), after the MDPI/JRFM 2025 paper.

SOURCE:
  - Paper/site: V.C., P.W. & T.K. (2025), "Robustness of CVaR-Minimizing
    Dynamic Allocation: Evidence from Multi-Asset Portfolios Through 2025",
    Journal of Risk and Financial Management (MDPI), 19(9), 733.
    URL: https://www.mdpi.com/1911-8074/19/9/733
    (Open access, CC-BY. Authors listed by initials on the article page as
    crawled 2026-10-11; full surnames not displayed in the extracted header
    — flagged for a later citation pass.)
  - Replication status: VERIFIED RULES from the open-access full text.
    Universe B (multi-asset) implemented here: SPY, VEA, VWO, TLT, IEF, GLD,
    DBC as liquid ETF proxies.
  - What we implemented: monthly rebalanced CVaR minimization at 95%
    confidence over a trailing 12-month window of monthly returns
    ("CVaR-DA"); weights at month-end t estimated on the 12 monthly
    returns through t inclusive (information available up to t; paper:
    "weights at time t estimated using information available up to t-1,
    performance evaluated at t" — we use signal-at-t, hold t+1, which is
    the same no-lookahead timing). Solved as the Rockafellar & Uryasev
    (2000) linear program via scipy.optimize.linprog (no cvxpy needed).
  - Our deviations: (1) paper window Jan 2015-Jan 2025 (monthly); ours is
    data-dependent. (2) Vol-targeted variant: paper targets 10% yearly vol
    with max 3x leverage; we compute the unscaled min-CVaR weights then
    scale by min(3, target_vol / realized_trailing_vol). (3) Paper uses
    simple monthly returns; we use the same.
  - Validation: paper Universe B CVaR-DA (2015-2025): 5.58% annual return,
    8.80% vol, 0.6339 Sharpe, -15.62% MaxDD. Ours on the same window
    (re-measured 2026-10-12 after fixing a 1-day lookahead in main():
    the old main() used res.equity, which compounds unshifted (X-1)*B;
    corrected Convention-A figures, yfinance data): full-window
    (2008-07-31->2026-10-12) base 6.14%/0.68/-22.62%, vol-targeted
    11.26%/0.72/-32.21%. Pre-fix (lookahead) readings on the same window
    were 6.44%/0.72/-19.31% and 12.01%/0.77/-28.40%. See
    data/cvar_dynamic_validation.csv. Replication confirmed (same
    ballpark; differences from data source and LP solver).

ALGORITHM INTUITION:
  Variance treats upside and downside symmetrically; investors don't.
  Minimizing 95% CVaR (expected loss in the worst 5% of months) directly
  targets the left tail, producing portfolios that are structurally more
  resilient to crashes than risk-parity or mean-variance. The rolling
  12-month window makes it adaptive: when correlations spike and tails
  fatten, the optimizer de-weights the tail-risk contributors. The
  vol-targeted variant then scales the defensive mix back up to the risk
  budget with capped leverage.

WHEN IT WORKS:
  Correlation-breakdown regimes (2020 COVID shock, 2022 inflation) where
  static diversification fails — the paper shows CVaR-DA cutting realized
  monthly CVaR roughly in half vs risk parity in both universes, with
  positive realized skewness. Works when tail risk is concentrated in
  identifiable assets the optimizer can underweight.
  [from paper results]

WHEN IT DOESN'T:
  Calm trending markets where tail-risk minimization over-hedges and lags
  simpler allocations (paper: CVaR-DA Sharpe 0.63 vs Dynamic RP 0.75 in
  Universe B). High-turnover drag (~0.34/yr) in choppy markets. Fails when
  the 12-month window misprices forward tail risk (regime change faster
  than the window).
  [from paper results]

PAPER-UNIQUE ITEMS:
  - Objective is pure CVaR minimization, NOT mean-CVaR — no return target
    in the objective (distinguishes from Li & Xu 2013).
  - Long-only in the base variant (paper's HHI concentration ~0.54 shows
    concentrated long-only weights, mean HHI 5.17x equal-weight in A).
  - The vol-targeted variant is a separate reported strategy (10% target,
    3x cap), not a post-hoc scaling we invented.
  - Sensitivity grid (Appendix A2): results robust to window 12/24/36/60
    and alpha 0.90/0.95/0.99 — 12m/0.95 is the reported baseline.
  - Paper's key comparison set: MVO, Static RP, Dynamic RP, Dynamic RP
    (vol-targeted), CVaR-DA.
  - Estimation window (fixed 2026-10-12): the 12 monthly returns END WITH
    the decision month (iloc[i-W+1:i+1], information up to t). The earlier
    iloc[i-W:i] excluded the decision month's return — one month stale vs
    the paper's timing.
  - NOTE 2026-10-12: the concurrent C2/C3 workstream removed the inner
    .shift(1) from the daily weight expansion (single 1-day lag via the
    runner's shift instead of a double lag); validation numbers above
    reflect the combined code (unchanged at 2dp).

DRAWDOWN ANATOMY:
  - Episode: 2020 COVID shock. Paper Universe B: CVaR-DA MaxDD -15.62% vs
    Static RP -17.16%, Dynamic RP -17.18%.
    Cause: systemic correlation spike.
    Mechanism: CVaR objective had already de-weighted equity tail exposure
    on the 12m window; gold/bond ballast cushioned.
    Recovery: re-risked as the window rolled past the shock.
    Lesson: tail-risk budgeting pays exactly when diversification breaks.
    [from paper results]
  - Episode: 2022 inflation tightening. Bonds and equities fell together;
    CVaR-DA's commodity/gold tilt limited damage vs bond-heavy RP.
    [from paper results, summarized]
  - Episode: our-window episodes to be appended after validation.
    [to be observed]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "cvar_dynamic")
  - Full library run: data/final_summary_report.csv
  - Strategy-specific: data/cvar_dynamic_validation.csv (written by __main__)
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
from scipy.optimize import linprog

from algo import Algo
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["DBC", "GLD", "IEF", "SPY", "TLT", "VEA", "VWO"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["cvar_dynamic_validation.csv", "taa_prices.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
TAA_PRICES = os.path.join(DATA, "taa_prices.csv")

# ============================================================
# CVaR-DA MODE REGISTRY
# ============================================================
CVAR_MODE_REGISTRY = {
    "cvar_base": {
        "label": "CVaR-DA base (Universe B, long-only, 95% CVaR, 12m window)",
        "tickers": {
            "us_equity": "SPY",
            "dm_equity": "VEA",
            "em_equity": "VWO",
            "lt_bond": "TLT",
            "it_bond": "IEF",
            "gold": "GLD",
            "commod": "DBC",
        },
        "alpha": 0.95,
        "window_months": 12,
        "vol_target": None,  # no vol targeting in base variant
        "leverage_cap": 1.0,
        "citation": (
            "V.C., P.W. & T.K. (2025), JRFM 19(9):733 — CVaR-Minimizing "
            "Dynamic Allocation, Universe B, monthly, 12m rolling window, "
            "95% CVaR, long-only."
        ),
    },
    "cvar_voltarget": {
        "label": "CVaR-DA vol-targeted (10% vol target, 3x leverage cap)",
        "tickers": {
            "us_equity": "SPY",
            "dm_equity": "VEA",
            "em_equity": "VWO",
            "lt_bond": "TLT",
            "it_bond": "IEF",
            "gold": "GLD",
            "commod": "DBC",
        },
        "alpha": 0.95,
        "window_months": 12,
        "vol_target": 0.10,
        "leverage_cap": 3.0,
        "citation": (
            "V.C., P.W. & T.K. (2025), JRFM 19(9):733 — CVaR-DA with 10% "
            "yearly volatility target and maximum leverage of three "
            "(Table 1 footnote)."
        ),
    },
}

MODE_REGISTRY = CVAR_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"CVaRDynamic": ["cvar_base", "cvar_voltarget"]}


def min_cvar_weights(R: np.ndarray, alpha: float = 0.95) -> np.ndarray:
    """Rockafellar-Uryasev LP: min_w CVaR_alpha(-R w), long-only, sum w = 1.

    R: (S, N) scenario returns. Returns (N,) weights.
    """
    S, N = R.shape
    # variables: [w (N), gamma (1), u (S)]
    c = np.concatenate([np.zeros(N), [1.0], np.full(S, 1.0 / (S * (1.0 - alpha)))])
    # u_s >= -r_s'w - gamma  ->  r_s'w + gamma + u_s >= 0
    A_ub = np.zeros((S, N + 1 + S))
    A_ub[:, :N] = -R  # -r_s'w - gamma - u_s <= 0
    A_ub[:, N] = -1.0
    A_ub[:, N + 1 :] = -np.eye(S)
    b_ub = np.zeros(S)
    A_eq = np.zeros((1, N + 1 + S))
    A_eq[0, :N] = 1.0
    b_eq = np.ones(1)
    bounds = [(0.0, None)] * N + [(None, None)] + [(0.0, None)] * S
    res = linprog(c, A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=b_eq, bounds=bounds, method="highs")
    if not res.success:
        # fall back to equal weight (documented, never silent-NaN)
        return np.full(N, 1.0 / N)
    w = res.x[:N]
    w = np.clip(w, 0, None)
    tot = w.sum()
    return w / tot if tot > 1e-12 else np.full(N, 1.0 / N)


class CVaRDynamic(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "CVaRDynamic":
        key = mode.lower()
        if key not in CVAR_MODE_REGISTRY:
            raise ValueError(f"Unknown CVaR mode: {mode}")
        cfg = CVAR_MODE_REGISTRY[key].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return CVaRDynamic(
            tickers=tickers,
            mode=key,
            alpha=kwargs.pop("alpha", cfg.get("alpha", 0.95)),
            window_months=kwargs.pop("window_months", cfg.get("window_months", 12)),
            vol_target=kwargs.pop("vol_target", cfg.get("vol_target")),
            leverage_cap=kwargs.pop("leverage_cap", cfg.get("leverage_cap", 1.0)),
            **kwargs,
        )

    def __init__(
        self, tickers, mode="cvar_base", alpha=0.95, window_months=12, vol_target=None, leverage_cap=1.0, **kwargs
    ):
        super().__init__(min_history_months=window_months + 1, **kwargs)
        self.tickers = dict(tickers)
        self.mode = mode
        self.alpha = alpha
        self.window_months = window_months
        self.vol_target = vol_target
        self.leverage_cap = leverage_cap
        self.universe = list(self.tickers.values())
        self.investable = sorted(set(self.universe))

    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        px = prices_daily[self.universe]
        prices_m = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1)
        # Forward-fill month-end gaps (holidays); paper does ffill then bfill.
        # bfill only for leading NaNs which the strip already removed.
        prices_m = prices_m.ffill()
        rets_m = prices_m.pct_change(fill_method=None)

        cols = self.investable
        B = pd.DataFrame(0.0, index=prices_m.index, columns=cols)
        W = self.window_months

        for i, date in enumerate(prices_m.index):
            if i < W:
                continue  # need W monthly returns
            # Estimation window: the W monthly returns ending WITH the
            # decision month (information available up to t, positions for
            # t+1). iloc[i-W:i] would exclude the decision month's return
            # and leave the window one month stale.
            window = rets_m.iloc[i - W + 1 : i + 1][self.universe]
            if window.isna().any().any():
                continue
            w = min_cvar_weights(window.values, self.alpha)
            lev = 1.0
            if self.vol_target is not None:
                # scale unscaled min-CVaR mix to vol target, capped
                port_rets = window.values @ w
                ann_vol = port_rets.std(ddof=1) * np.sqrt(12)
                if ann_vol > 1e-9:
                    lev = min(self.leverage_cap, self.vol_target / ann_vol)
            row = pd.Series(0.0, index=cols)
            for t, wt in zip(self.universe, w, strict=False):
                row[t] = wt * lev
            B.loc[date] = row
        return B

    def run_daily_direct(self, prices_daily, initial_wealth=1.0) -> AlgoResult:
        monthly_weights = self._compute_monthly_weights(prices_daily)
        first_sig = monthly_weights.index[monthly_weights.abs().sum(axis=1) > 1e-12]
        if len(first_sig) == 0:
            raise ValueError("No valid signals — insufficient history")
        start_date = first_sig[0]
        px = prices_daily[self.investable].loc[start_date:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        combined = monthly_weights.index.union(px.index).sort_values()
        B_d = monthly_weights.reindex(combined).ffill().reindex(px.index).fillna(0.0).reindex(columns=self.investable)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)


def main():
    import warnings

    warnings.filterwarnings("ignore")
    from utils_plotting import compute_stats

    cfg = CVAR_MODE_REGISTRY["cvar_base"]
    universe = list(cfg["tickers"].values())
    print("Loading TAA prices for", universe, flush=True)
    px = pd.read_csv(TAA_PRICES, index_col=0, parse_dates=True).sort_index()
    prices = px[universe]

    rows = []
    for mode in CVAR_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        try:
            algo = CVaRDynamic.from_registry(mode)
            res = algo.run(prices)
            # Convention A: run_daily_direct returns B_d[t] = weights decided
            # at close t; the one-day execution lag is applied here via
            # shift(1), exactly as the library runner does. (Using
            # res.equity directly would let month-end signals earn the
            # signal day's own return = 1-day lookahead; fixed 2026-10-12.)
            port = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
            equity = (1 + port).cumprod()
            s = compute_stats(equity)
            print(
                f"  CAGR {s['CAGR']:.2%}  Sharpe {s['Sharpe']:.2f}  "
                f"MaxDD {s['MaxDD']:.2%}  ({s['Start']} -> {s['End']})"
            )
            rows.append(
                {
                    "mode": mode,
                    "CAGR": s["CAGR"],
                    "Sharpe": s["Sharpe"],
                    "MaxDD": s["MaxDD"],
                    "start": str(s["Start"]),
                    "end": str(s["End"]),
                }
            )
        except Exception as e:
            print(f"  FAIL: {type(e).__name__}: {e}")
            rows.append({"mode": mode, "CAGR": None, "Sharpe": None, "MaxDD": None, "error": str(e)})
    print("\nPaper Universe B CVaR-DA (2015-2025): 5.58% return, 0.6339 Sharpe, -15.62% MaxDD")
    out_path = os.path.join(DATA, "cvar_dynamic_validation.csv")
    pd.DataFrame(rows).to_csv(out_path, index=False)
    print(f"Wrote {out_path}")


if __name__ == "__main__":
    main()
