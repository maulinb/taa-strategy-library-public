#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ALLOCATESMARTLY MAX SHARPE PORTFOLIO (spin) — "Momentum and Markowitz"
------------------------------------------------------------------------
AllocateSmartly's test of the Max Sharpe (tangency) portfolio over the
four largest US asset classes: equities (SPY), government bonds (IEF),
non-government bonds (LQD) and real estate (VNQ).

Each month-end, at the close:
  (a) solve the long-only max-Sharpe (tangency) portfolio on trailing
      36-month month-end data — expected return ~= trailing sample mean,
      risk ~= trailing sample covariance;
  (b) solve the same tangency problem on trailing 12-month month-end data
      (momentum capture, after "Momentum and Markowitz: A Gold Combination");
  (c) average the two weight vectors.

Long-only, no min/max per asset, weights sum to 100% (no cash, no
leverage). Rebalanced at the month-end close; the month-end weights apply
to the FOLLOWING month (no lookahead).

CITATIONS:
  - AllocateSmartly, "Testing Popular Portfolio Optimization Techniques"
    (rules, universe, 36m/12m averaging note):
    https://allocatesmartly.com/testing-popular-portfolio-optimization-techniques/
  - Referenced paper: "Momentum and Markowitz: A Gold Combination"
    (the 12-month tangency leg is inspired by it).
  - Write-up is chart-only from 1975 (with mutual-fund stand-ins); no
    headline CAGR/Sharpe/MaxDD figures are published in text, so this
    implementation is sanity-validated instead (bond tilt in stress,
    equity tilt in bulls, no all-zero months).

NOTES:
  - Optimization inputs are trailing month-end closes through the signal
    date (inclusive), i.e. returns for the trailing 36 / 12 calendar
    months — "previous 36 month-end values, as of that moment in time",
    no lookahead.
  - Real ETF data only (no synthetics): VNQ starts Sep 2004, so the live
    window starts ~3 trading years later (36 monthly returns of history
    required).

ASSUMPTIONS (flagged):
  - A1: risk-free rate for the Sharpe tangency = 0 (the write-up does not
    state one; with rf=0 the tangency weights are scale-free in mu).
  - A2: tangency solved via scipy SLSQP as min w'Cov w subject to
    w'mu = 1, w >= 0, then normalized to sum 1 (the standard long-only
    tangency reformulation; equivalent to maximizing w'mu/sqrt(w'Cov w)).
  - A3: if trailing mean returns are all <= 0, or the optimizer fails for
    a month, fall back to equal weight (1/N); fallback months are flagged
    in main() output.

SOURCE:
  - Paper/site: AllocateSmartly, "Testing Popular Portfolio Optimization Techniques" (chart write-up, from 1975 with mutual-fund stand-ins)
  - URL: https://allocatesmartly.com/testing-popular-portfolio-optimization-techniques/
  - Status: verified replication (rules fully specified; no headline numbers published — chart-only)
  - What we implemented: Each month-end, average two long-only max-Sharpe (tangency) portfolios on SPY/IEF/LQD/VNQ: one on trailing 36m month-end data, one on trailing 12m ("Momentum and Markowitz" leg). Weights sum to 100%, no cash/leverage, applied the following month.
  - Our deviations: rf=0 for the tangency (write-up unstated); SLSQP min w'Cov w s.t. w'mu=1 reformulation; equal-weight fallback when all trailing means <= 0 or optimizer fails (A3).
  - Validation: sanity-validated only (bond tilt in stress years, equity tilt in bulls, no all-zero months); no published CAGR/Sharpe to match against.
  - _ext mode (Nov 25, 2026; low-drawdown audit §3): maxsharpe_standard_ext —
    same rules; VNQ leg chain-linked from VGSIX (Vanguard REIT Index,
    1996-05-13) at VNQ's first valid date 2004-09-29 (SPLICE, same index:
    both track the MSCI US REIT index). Measured overlap cost VGSIX vs
    VNQ −0.10pp/yr (2004–2026, audit §3.2). Next binder LQD 2002-07-30
    + 36m tangency warmup → earliest start 2005-07-29. Trial (Nov 25,
    2026): overlap window reproduces the original to the digit (36m/12m
    windows fully post-seam at the original's Sep 2007 start; SLSQP
    deterministic); full window 2005-07-29→2026-11-23, 6.81%/0.75/
    −28.17%/−26.37% (CAGR/Sharpe/MaxDD-d/MaxDD-m).

ALGORITHM INTUITION:
  Bets that the ex-post efficient portfolio is a better forward allocation than heuristics: the 36-month tangency leg estimates the long-run risk/return trade-off, while the 12-month leg tilts toward whatever worked recently (momentum capture). Averaging the two blends strategic estimation with tactical responsiveness. Long-only keeps it implementable.

WHEN IT WORKS:
  When trailing means and covariances are reasonable proxies for the near future — persistent regimes where recent winners keep a favorable risk/return profile. The 12m leg adapts to new leadership faster than pure strategic optimizers.

WHEN IT DOESN'T:
  Estimation error is the classic killer: sample means are noisy, so the tangency portfolio chases noise (the "error maximizer" problem). Regime breaks (2022: both legs' bond allocations relied on pre-hike covariances) produce the worst allocations exactly when it matters. Concentration in the highest-Sharpe asset can under-diversify.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: rf=0 (unstated in write-up); SLSQP tangency reformulation; equal-weight fallback (A3). Replication status: verified on rules; no headline figures exist to validate against. Key parameters from source: 36m / 12m lookbacks, 4-asset universe (SPY/IEF/LQD/VNQ).

DRAWDOWN ANATOMY:
  - Episode: 2022: optimizer's bond allocation failed as duration sold off
    Cause: regime change (rate shock broke trailing covariance estimates)
    Mechanism: Both tangency legs were estimated on data where bonds hedged equities; the optimizer loaded duration just as the Fed hiking cycle made it the loss engine.
    Recovery: As trailing windows rolled past the shock, allocations adapted.
    Lesson: Trailing-window optimizers are backward-looking by construction — they size the last regime's winners. Treat max-Sharpe weights as estimates with wide error bars, not truths.
    [inferred from optimizer behavior; needs review]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific: none — see paper map and full library run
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
from scipy.optimize import minimize

from algo import Algo
from result import AlgoResult
from taa_common.ext_splice import scope_like_runner, splice_and_scope

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["IEF", "LQD", "SPY", "VGSIX", "VNQ"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# MAX SHARPE MODE REGISTRY
# ============================================================
MAXSHARPE_MODE_REGISTRY = {
    "maxsharpe_standard": {
        "label": "AllocateSmartly Max Sharpe (36m + 12m tangency blend)",
        "universe": ["SPY", "IEF", "LQD", "VNQ"],
        "tickers": {
            "equity": "SPY",  # US equities leg
            "govt_bonds": "IEF",  # government bonds leg
            "nongovt_bonds": "LQD",  # non-government bonds leg
            "realestate": "VNQ",  # real estate leg
        },
        "lookbacks": [36, 12],
        "citation": (
            "AllocateSmartly 'Testing Popular Portfolio Optimization "
            "Techniques': each month average a 36-month max-Sharpe "
            "(tangency) portfolio with a 12-month max-Sharpe portfolio "
            "(momentum capture, after 'Momentum and Markowitz'); "
            "long-only, sum to 100%, monthly rebalance"
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"MaxSharpe": ["maxsharpe_standard", "maxsharpe_standard_ext"]}


# --- Low-drawdown extension (Nov 25, 2026; audit §3) ---
# maxsharpe_standard_ext: same rules; the VNQ leg is chain-linked from
# VGSIX at 2004-09-29 (SPLICE, same MSCI US REIT index). Overlap window
# reproduces the original to the digit. Earliest honest start 2005-07-29.
_MAXSHARPE_EXT = dict(MAXSHARPE_MODE_REGISTRY["maxsharpe_standard"])
_MAXSHARPE_EXT["label"] = "AllocateSmartly Max Sharpe (36m + 12m tangency blend) [extended: VNQ<-VGSIX splice]"
_MAXSHARPE_EXT["_ext_splice"] = {"VNQ": "VGSIX"}
MAXSHARPE_MODE_REGISTRY["maxsharpe_standard_ext"] = _MAXSHARPE_EXT
del _MAXSHARPE_EXT


# ============================================================
# MAX SHARPE (SPIN)
# ============================================================
class MaxSharpe(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "MaxSharpe":
        key = mode.lower()

        if key not in MAXSHARPE_MODE_REGISTRY:
            raise ValueError(f"Unknown Max Sharpe registry mode: {mode}")

        cfg = MAXSHARPE_MODE_REGISTRY[key].copy()
        return MaxSharpe(
            universe=kwargs.pop("universe", list(cfg["universe"])),
            lookbacks=kwargs.pop("lookbacks", list(cfg["lookbacks"])),
            mode=key,
            config=cfg,
            **kwargs,
        )

    def __init__(self, universe=None, lookbacks=None, mode="maxsharpe_standard", config=None, **kwargs):
        super().__init__(min_history_months=37, **kwargs)

        self.config = config if config is not None else {}
        # _ext chain-link map (None for originals): {"real": "proxy"}.
        self._ext_splice_map = self.config.get("_ext_splice")
        cfg = MAXSHARPE_MODE_REGISTRY.get(mode, MAXSHARPE_MODE_REGISTRY["maxsharpe_standard"])
        self.universe = list(universe if universe is not None else cfg["universe"])
        self.lookbacks = list(lookbacks if lookbacks is not None else cfg["lookbacks"])
        self.mode = mode

        self.fallback_months = []  # month-ends with equal-weight fallback
        self._start_date = None
        self._monthly_weights = None  # kept for sanity reporting

    def prepare_panel(self, panel: pd.DataFrame) -> pd.DataFrame:
        """Panel contract (Nov 25, 2026): _ext modes chain-link the VNQ leg
        from VGSIX, then restrict to the universe and trim to the common
        valid period (run() blanket-strips, so the panel must be
        column-scoped or the module trim re-binds the mode). Originals keep
        the runner's exact panel: `universe`-attribute columns, common
        valid period (column scope)."""
        ext = getattr(self, "_ext_splice_map", None)
        if ext:
            return splice_and_scope(panel, ext, self.universe)
        return scope_like_runner(panel, self.universe, column_scope=True)

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.universe if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")

        prices_m = prices_daily[self.universe].groupby(prices_daily.index.to_period("M")).tail(1)
        need = max(self.lookbacks) + 1  # 37 month-ends -> 36 monthly returns
        for i, d in enumerate(prices_m.index):
            if i >= need - 1:
                return d
        raise ValueError(f"Insufficient history: need {need} month-end observations.")

    # --------------------------------------------------------
    # LONG-ONLY TANGENCY PORTFOLIO (A1/A2)
    # --------------------------------------------------------
    def _tangency_weights(self, prices_m: pd.DataFrame, date, lookback: int):
        """Max-Sharpe (tangency) weights from trailing month-end data.

        Returns None when the problem is degenerate (all trailing means
        <= 0) or the optimizer fails -> caller falls back to equal weight.
        """
        sub = prices_m.loc[:date]
        if len(sub) < lookback + 1:
            return None
        window = sub.iloc[-(lookback + 1) :]
        rets = window.pct_change().dropna()
        if len(rets) < lookback:
            return None

        mu = rets.mean().to_numpy(dtype=float)  # A1: rf = 0
        cov = rets.cov().to_numpy(dtype=float) + np.eye(len(rets.columns)) * 1e-8

        if np.max(mu) <= 0:
            return None  # A3: no positive expected return -> fallback

        n = len(mu)

        def objective(w):
            return float(w @ cov @ w)

        # Standard long-only tangency reformulation: min w'Cov w s.t. w'mu = 1,
        # w >= 0 (no upper bound — weights are normalized to sum 1 after).
        res = minimize(
            objective,
            x0=np.ones(n) / n,
            method="SLSQP",
            bounds=[(0.0, None)] * n,
            constraints=[{"type": "eq", "fun": lambda w: float(w @ mu) - 1.0}],
            tol=1e-10,
        )
        if not res.success or not np.all(np.isfinite(res.x)):
            return None
        w = np.clip(res.x, 0.0, None)
        if w.sum() <= 0:
            return None
        return pd.Series(w / w.sum(), index=rets.columns)

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        px = prices_daily[self.universe].sort_index()
        prices_m = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1)
        start = self.compute_valid_start_date(px)
        self._start_date = start

        B = pd.DataFrame(0.0, index=prices_m.index, columns=self.universe)
        self.fallback_months = []
        n = len(self.universe)

        for date in prices_m.index:
            if date < start:
                continue  # warmup: no position emitted

            legs = [self._tangency_weights(prices_m, date, lb) for lb in self.lookbacks]
            if any(w is None for w in legs):
                # A3 fallback: equal weight.
                self.fallback_months.append(date)
                B.loc[date] = np.ones(n) / n
            else:
                B.loc[date] = sum(legs) / len(legs)

        weight_sums = B.sum(axis=1)
        nonzero = weight_sums > 1e-12
        bad = nonzero & ~np.isclose(weight_sums.values, 1.0, atol=1e-8)
        if bad.any():
            raise RuntimeError(f"Monthly Max Sharpe weights do not sum to 1.0. First bad date: {B.index[bad][0]}")
        if (B.loc[nonzero] == 0).all(axis=1).any():
            raise RuntimeError("A month has all-zero weights.")
        self._monthly_weights = B
        return B

    # --------------------------------------------------------
    # DAILY EXECUTION
    # --------------------------------------------------------
    def run_daily_direct(
        self,
        prices_daily: pd.DataFrame,
        initial_wealth: float = 1.0,
    ) -> AlgoResult:
        monthly_weights = self._compute_monthly_weights(prices_daily)

        start_date = self._start_date
        px = prices_daily[self.universe].loc[start_date:].sort_index()
        X_d = px.pct_change().add(1.0).fillna(1.0)

        combined_index = monthly_weights.index.union(px.index).sort_values()
        B_d = (
            monthly_weights
            # Repo Convention A: B[t] = weights decided at close t; the
            # runner applies the single execution shift B.shift(1), so no
            # shift here (the old internal shift delayed each monthly
            # signal by a day). Fixed Oct 2026.
            .reindex(combined_index)
            .ffill()
            .reindex(px.index)
        )
        B_d = B_d.fillna(0.0).reindex(columns=self.universe)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-8)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(f"Daily Max Sharpe weights do not sum to 1.0. First bad date: {bad_dates[0]}")

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        res = self.run_daily_direct(S_clean)
        self._last_result = res
        return res


# ============================================================
# MAIN
# ============================================================
def main():
    from utils_plotting import compute_stats

    tickers = MAXSHARPE_MODE_REGISTRY["maxsharpe_standard"]["universe"]

    for mode in MAXSHARPE_MODE_REGISTRY:
        algo = MaxSharpe.from_registry(mode)
        print(f"\n>>> Running: {mode}")
        prices = yf.download(tickers, start="2002-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        res = algo.run(prices)

        active = res.B.sum(axis=1) > 1e-12
        first_active = active[active].index[0]
        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).loc[first_active:]
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        print(
            f"Window: {equity.index[0].date()} -> {equity.index[-1].date()} | "
            f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
            f"MaxDD: {stats['MaxDD']:.2%}"
        )
        print(
            f"Equal-weight fallbacks: {len(algo.fallback_months)} "
            f"{list(algo.fallback_months)[:5] if algo.fallback_months else ''}"
        )

        # Sanity: bond tilt in stress years vs equity tilt in bull years.
        Bm = algo._monthly_weights
        for yr, label in ((2008, "stress"), (2022, "stress"), (2019, "bull"), (2021, "bull")):
            sub = Bm[Bm.index.year == yr]
            if not sub.empty:
                avg = sub.mean()
                print(f"  {yr} ({label}) avg weights: " + ", ".join(f"{t}={avg[t]:.0%}" for t in tickers))


if __name__ == "__main__":
    main()
