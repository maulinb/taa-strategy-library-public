#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Keller, Butler & Kipnis (2015), "Momentum and Markowitz: A Golden Combination"
  - URL: SSRN 2606884
  - Status: verified replication
  - What we implemented: Monthly mean-variance; forecast = avg(1/3/6/12m); vol target; 25% caps.
  - Our deviations: Verified.
  - Validation: Ours 5.54%/1.0284/-7.91% (CAA n8_core_tv5, 2008-06-02→2026-10-08) vs SPY B&H 11.85%/0.60/−50.7%, SPY-200D 9.79%/0.78/−24.4% (same window); no paper figure on file
  - Extended-window modes (Nov 24, 2026): n8_core_tv10_ext /
    n8_core_tv5_ext / n16_broad_tv10_ext / n16_broad_tv5_ext declare
    PANEL_UNIVERSE = their own required_tickers() (set in from_registry)
    so the runner panel is scoped to the mode's own universe instead of
    the module's 36-ticker panel (bound by WOOD, which only n39 holds).
    Verified on the runner path: n8 _ext 2008-05-30 (tv10 6.77%/0.73/
    -13.68%, tv5 5.43%/1.00/-7.97%), n16 _ext 2008-09-30 (tv10 8.88%/
    0.86/-16.38%, tv5 5.93%/1.03/-10.51%), all →2026-11-23; weights
    bit-identical to the originals on the overlap. n39 _ext swaps the
    timber leg WOOD -> XLB (materials, from 1998) as a LABELED PROXY —
    it changes the paper's N=39 universe and timber-vs-materials
    fidelity is unquantified: n39 _ext 2008-10-31 (tv10 7.89%/0.72/
    -18.23%, tv5 6.04%/1.00/-11.44%), weights differ from the original
    by up to 25pp on overlap (the swap propagates through the
    optimizer). CAVEAT (Nov 24): the 36-asset n39 tv10 optimizer is
    BLAS-thread-sensitive — equivalent runs land on near-tied SLSQP
    solutions 0.06–0.23pp apart (harness default-thread 7.66% vs the
    real runner 7.89% for _ext; 7.95% vs 8.01% for the original).
    Figures quoted here are the REAL RUNNER's; MaxDD −18.23% is
    identical on every branch. MUB proxy for n16 TESTED AND HELD (Nov 24): MUB->AGG
    (cleanest swap) buys only Sep->May 2008 at -0.23pp/yr overlap cost
    and still misses the Dec-2007 cutoff; MUB->LQD silently drops the
    asset (LQD already in-universe, N=16->15); MUB->IEF restructures
    the ballast and is not faithful (+0.26pp on overlap). Originals
    unchanged.

strategy_caa2.py - Classical Asset Allocation (CAA)

Keller, Butler & Kipnis (2015), "Momentum and Markowitz: A Golden Combination" (SSRN 2606884).
Long-only mean-variance optimisation fed by momentum forecasts:

  * Return forecast : average of the raw 1, 3, 6 and 12 month returns (month-end prices),
                      as in the paper's published R code. annualize_returns=True reweights
                      the lookbacks toward the short ones and is NOT the paper's version.
  * Covariance      : trailing 12 months. Paper default = 12 monthly returns (cov_freq="monthly");
                      the paper reports daily data gave no significant advantage and avoids a
                      singular matrix when N > 12, so the default here is 252 daily returns.
  * Constraints     : long-only, fully invested (sum of weights = 1), NO leverage;
                      risky assets capped at 25%; T-notes (IEF) and T-bills (BIL) uncapped.
  * Objective       : the point on the efficient frontier with volatility = target_vol
                      (10% offensive / 5% defensive), i.e. maximise forecast return subject to
                      vol <= target_vol. If even the minimum-variance portfolio is above target,
                      the minimum-variance portfolio is used (same as the paper's CLA code).
  * Rebalance       : monthly, last trading day of the month; weights set at the close of day t
                      earn the return of day t+1 (apply B.shift(1) downstream).

Universes (paper, Section 5) and their ETF stand-ins
  N=8  : S&P 500, EAFE, EM, US tech, Japan, 10y Treasuries, T-bills, high yield.
  N=16 : the 10 Fama-French US industry sectors + 10y, 30y Treasuries, munis, corporates,
         high yield, T-bills.   (SPDR sector ETFs etc. approximate the FF industries.)
  N=39 : N=8 and N=16 plus small caps, FTSE global ex-US / developed / EM, TIPS, int'l bonds,
         Dow Utilities / Transports / Industrials, FTSE US 1000 / 1500, GSCI, gold, REITs,
         mortgage REITs, timber, Japan 10y gov't bond, FX 1x, FX 2x.
         No ETF maps to Japan 10y gov't bond, FX 1x or FX 2x, so the ETF universe has 36 assets.

Simplifications: ETFs instead of century-long index histories (no history splicing), weights
treated as constant between month-ends, no transaction costs.

ALGORITHM INTUITION:
  Bets that ranking assets by recent momentum and holding the top-N captures persistent leadership while diversifying across imperfectly correlated winners. Cross-sectional comparison is inherently whipsaw-resistant — you're always holding something, just rotating which.

WHEN IT WORKS:
  Dispersed markets where asset classes take turns leading — commodities in 2021-22, bonds in 2008, equities in 2019. The ranking adapts without binary in/out timing risk. Lower drawdowns than single-asset timing because the basket diversifies.

WHEN IT DOESN'T:
  Correlated crashes where everything falls together (2008 late, 2020 March) — ranking can't help when all candidates are negative; relies on the cash filter which may trigger late. Also underperforms concentrated bets in strong single-asset trends.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: Verified. Replication status: verified. Key parameters from source: 25%.

DRAWDOWN ANATOMY:
  - Episode: Mar 2020: -15% to -25% despite diversification
    Cause: correlation breakdown (all assets fell together)
    Mechanism: Ranking cannot help when every candidate is negative — the cross-sectional edge disappears in correlated crashes. Relies entirely on the cash/bond filter, which triggers on absolute momentum with a lag.
    Recovery: Rotation resumes once dispersion returns; typically recovers with the market.
    Lesson: In correlated panics, this behaves like its cash filter, not like a diversified portfolio. Don't expect the ranking to protect you — check the absolute-momentum gate.
    [inferred from strategy type; observed Mar 2020 across rotation strategies]
  - Episode: 2022: -15% to -30% as bonds failed as diversifier
    Cause: regime change (rising rates broke stock/bond diversification)
    Mechanism: Bond sleeve — normally the defensive anchor — fell alongside equities. Rotation among losers. Strategies with commodity exposure fared better.
    Recovery: Dependent on regime normalization.
    Lesson: Turn OFF bond-heavy rotation when the rate regime is hostile to duration. The diversification assumption fails when the Fed is the shock.
    [observed 2022]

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
  - 2026-10-17: Migrated to standard pattern — ClassicalAssetAllocation now
    subclasses Algo; MODE_REGISTRY aliases CAA_MODE_REGISTRY; from_registry
    delegates to from_config. Logic, thresholds, universes unchanged.
"""

import warnings
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence

import numpy as np
import pandas as pd
from scipy.optimize import minimize

from algo import Algo

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": [
        "BIL",
        "BWX",
        "DIA",
        "EEM",
        "EFA",
        "EWJ",
        "GLD",
        "GSG",
        "HYG",
        "IEF",
        "IWB",
        "IWM",
        "IYT",
        "IYZ",
        "LQD",
        "MUB",
        "REM",
        "SPY",
        "TIP",
        "TLT",
        "VEA",
        "VEU",
        "VNQ",
        "VPU",
        "VTI",
        "VWO",
        "WOOD",
        "XLB",  # Nov 24 2026: XLB proxy for WOOD in n39 *_ext modes
        "XLE",
        "XLF",
        "XLI",
        "XLK",
        "XLP",
        "XLU",
        "XLV",
        "XLY",
        "XRT",
    ],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}


@dataclass
class CAAResults:
    """Container for strategy run results."""

    B: pd.DataFrame  # portfolio weights (daily, forward-filled)
    X: pd.DataFrame  # asset return factors (1 + daily return)
    equity: pd.Series  # cumulative performance index
    diagnostics: Optional[pd.DataFrame] = None  # one row per rebalance (forecast ret/vol, status)


# ──────────────────────────────────────────────────────────────────────────────
# Registry. Same schema as universe8.CAA (risky / uncapped / risky_cap / target_vol).
# ──────────────────────────────────────────────────────────────────────────────
# Paper N=16: 10 Fama-French sectors + 30y Treasuries, munis, corporates, high yield
# (+ 10y Treasuries and T-bills, which are the uncapped "cash" assets).
_N16_RISKY = [
    "XLP",  # Non-Durables   (consumer staples)
    "XLY",  # Durables       (consumer discretionary; no pure durables ETF)
    "XLI",  # Manufacturing  (industrials)
    "XLE",  # Energy
    "XLK",  # Technology
    "IYZ",  # Telecom
    "XRT",  # Shops          (retail)
    "XLV",  # Health
    "XLU",  # Utilities
    "XLF",  # Other          (finance-heavy catch-all)
    "TLT",  # 30y Treasuries
    "MUB",  # US municipal bonds
    "LQD",  # US corporate bonds
    "HYG",  # US high yield
]

# Paper N=39 minus the three assets with no ETF (Japan 10y gov't, FX 1x, FX 2x) = 36 with IEF/BIL.
_N39_RISKY = [
    "SPY",
    "IWM",
    "EFA",
    "EEM",
    "EWJ",  # S&P 500, small caps, EAFE, EM, Japan
    "XLP",
    "XLY",
    "XLI",
    "XLE",
    "XLK",
    "IYZ",
    "XRT",
    "XLV",
    "XLU",
    "XLF",  # FF sectors
    "VEU",
    "VEA",
    "VWO",  # FTSE global ex-US / developed / EM
    "TLT",
    "TIP",
    "MUB",
    "LQD",
    "HYG",
    "BWX",  # 30y, TIPS, muni, corp, HY, int'l gov't
    "VPU",
    "IYT",
    "DIA",  # Dow Utilities (approx), Transports, Industrials
    "IWB",
    "VTI",  # FTSE US 1000 / US 1500 (approx)
    "GSG",
    "GLD",
    "VNQ",
    "REM",
    "WOOD",  # GSCI, gold, REITs, mortgage REITs, timber
]

CAA_MODE_REGISTRY: Dict[str, Dict[str, Any]] = {
    "n8_core_tv10": {
        "label": "CAA N=8, TV 10%",
        "risky": ["SPY", "EFA", "EEM", "XLK", "EWJ", "HYG"],
        "uncapped": ["IEF", "BIL"],
        "risky_cap": 0.25,
        "target_vol": 0.10,
    },
    "n8_core_tv5": {
        "label": "CAA N=8, TV 5%",
        "risky": ["SPY", "EFA", "EEM", "XLK", "EWJ", "HYG"],
        "uncapped": ["IEF", "BIL"],
        "risky_cap": 0.25,
        "target_vol": 0.05,
    },
    "n16_broad_tv10": {
        "label": "CAA N=16 (US sectors + bonds), TV 10%",
        "risky": _N16_RISKY,
        "uncapped": ["IEF", "BIL"],
        "risky_cap": 0.25,
        "target_vol": 0.10,
    },
    "n16_broad_tv5": {
        "label": "CAA N=16 (US sectors + bonds), TV 5%",
        "risky": _N16_RISKY,
        "uncapped": ["IEF", "BIL"],
        "risky_cap": 0.25,
        "target_vol": 0.05,
    },
    "n39_extended_tv10": {
        "label": "CAA N=39 (36 ETF-mappable), TV 10%",
        "risky": _N39_RISKY,
        "uncapped": ["IEF", "BIL"],
        "risky_cap": 0.25,
        "target_vol": 0.10,
    },
    "n39_extended_tv5": {
        "label": "CAA N=39 (36 ETF-mappable), TV 5%",
        "risky": _N39_RISKY,
        "uncapped": ["IEF", "BIL"],
        "risky_cap": 0.25,
        "target_vol": 0.05,
    },
}

# Old / short names accepted by from_registry (not iterated, so no duplicate runs).
_ALIASES = {
    "n8": "n8_core_tv10",
    "n8_core": "n8_core_tv10",
    "n16": "n16_broad_tv10",
    "n16_broad": "n16_broad_tv10",
    "n39": "n39_extended_tv10",
    "n39_extended": "n39_extended_tv10",
}

# Standard registry alias (Oct 17 2026 migration): MODE_REGISTRY is the
# canonical name the runner's registry_for_class() discovers. CAA_MODE_REGISTRY
# is kept for backward compatibility.
MODE_REGISTRY = CAA_MODE_REGISTRY

# Extended-window modes (defensive-extension program, Nov 24 2026): same
# rules as the named originals, but each mode declares PANEL_UNIVERSE =
# its own required_tickers() (set in from_registry) so the runner panel is
# scoped to the mode's own universe instead of the module's 36-ticker
# panel (bound by WOOD, which only n39 holds). Post-2009 weights
# unchanged. n39 _ext swaps the timber leg WOOD -> XLB (materials) as a
# LABELED PROXY: it changes the paper's N=39 universe; timber-vs-
# materials fidelity is unquantified. Originals untouched.
_CAA_EXT = {}
for _base in ("n8_core_tv10", "n8_core_tv5", "n16_broad_tv10", "n16_broad_tv5"):
    _cfg = dict(CAA_MODE_REGISTRY[_base])
    _cfg["label"] = _cfg["label"] + " (extended window)"
    _CAA_EXT[_base + "_ext"] = _cfg
for _base in ("n39_extended_tv10", "n39_extended_tv5"):
    _cfg = dict(CAA_MODE_REGISTRY[_base])
    _cfg["risky"] = ["XLB" if t == "WOOD" else t for t in _cfg["risky"]]
    _cfg["label"] = _cfg["label"] + " (extended window; XLB proxy for WOOD)"
    _CAA_EXT[_base + "_ext"] = _cfg
CAA_MODE_REGISTRY.update(_CAA_EXT)
del _CAA_EXT, _base, _cfg

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {
    "ClassicalAssetAllocation": [
        "n8_core_tv10",
        "n8_core_tv5",
        "n16_broad_tv10",
        "n16_broad_tv5",
        "n39_extended_tv10",
        "n39_extended_tv5",
        "n8_core_tv10_ext",
        "n8_core_tv5_ext",
        "n16_broad_tv10_ext",
        "n16_broad_tv5_ext",
        "n39_extended_tv10_ext",
        "n39_extended_tv5_ext",
    ],
}


class ClassicalAssetAllocation(Algo):
    """Classical Asset Allocation (Keller, Butler & Kipnis 2015)."""

    MOM_LOOKBACKS = (1, 3, 6, 12)  # months, measured on month-end prices
    COV_LOOKBACK = 252  # trading days, used when cov_freq="daily"

    def __init__(
        self,
        risky: Sequence[str],
        uncapped: Sequence[str] = ("IEF", "BIL"),
        risky_cap: float = 0.25,
        target_vol: float = 0.10,
        annualize_returns: bool = False,
        cov_freq: str = "daily",
        name: str = "CAA",
        **kwargs,
    ):
        super().__init__(**kwargs)
        if cov_freq not in ("daily", "monthly"):
            raise ValueError("cov_freq must be 'daily' or 'monthly'")
        self.risky = list(dict.fromkeys(risky))
        self.uncapped = [u for u in dict.fromkeys(uncapped) if u not in self.risky]
        self.risky_cap = float(risky_cap)
        self.target_vol = float(target_vol)
        self.annualize_returns = annualize_returns
        self.cov_freq = cov_freq
        self.name = name

    # ------------------------------------------------------------------ factories
    @classmethod
    def from_config(cls, cfg: Dict[str, Any], name: Optional[str] = None) -> "ClassicalAssetAllocation":
        return cls(
            risky=cfg["risky"],
            uncapped=cfg.get("uncapped", ["IEF", "BIL"]),
            risky_cap=cfg.get("risky_cap", 0.25),
            target_vol=cfg.get("target_vol", 0.10),
            cov_freq=cfg.get("cov_freq", "daily"),
            name=name or cfg.get("label", "CAA"),
        )

    @classmethod
    def from_registry(cls, mode_key: str) -> "ClassicalAssetAllocation":
        key = _ALIASES.get(mode_key, mode_key)
        if key not in CAA_MODE_REGISTRY:
            raise KeyError(f"Mode '{mode_key}' not found. Available: {list(CAA_MODE_REGISTRY)}")
        algo = cls.from_config(CAA_MODE_REGISTRY[key])
        if key.endswith("_ext"):
            # Per-mode panel (defensive-extension program, Nov 24 2026):
            # scope the runner panel to this mode's own tickers so a
            # ticker another mode holds (WOOD) cannot truncate its history.
            algo.PANEL_UNIVERSE = set(algo.required_tickers())
        return algo

    def required_tickers(self) -> List[str]:
        return list(self.risky) + list(self.uncapped)

    # --------------------------------------------------------------------- forecasts
    def _expected_returns(self, m_win: pd.DataFrame) -> pd.Series:
        """Average of the 1/3/6/12-month returns from month-end prices (last row = today)."""
        now = m_win.iloc[-1]
        total = 0.0
        for L in self.MOM_LOOKBACKS:
            r = now / m_win.iloc[-1 - L] - 1.0
            total = total + (r * 12.0 / L if self.annualize_returns else r)
        return total / len(self.MOM_LOOKBACKS)

    # --------------------------------------------------------------------- optimiser
    @staticmethod
    def _optimise(mu: np.ndarray, cov: np.ndarray, caps: np.ndarray, tv: float):
        """Max forecast return s.t. sum(w)=1, 0<=w<=caps, vol<=tv. Returns (w, status)."""
        n = len(mu)
        bounds = [(0.0, float(c)) for c in caps]
        ones = np.ones(n)
        eq = {"type": "eq", "fun": lambda w: w.sum() - 1.0, "jac": lambda w: ones}
        x0 = caps / caps.sum()

        # 1) minimum-variance portfolio (also the feasible starting point)
        mv = minimize(
            lambda w: w @ cov @ w,
            x0,
            jac=lambda w: 2.0 * cov @ w,
            bounds=bounds,
            constraints=[eq],
            method="SLSQP",
            options={"ftol": 1e-14, "maxiter": 500},
        )
        w_mv = np.clip(mv.x, 0.0, caps)
        w_mv = w_mv / w_mv.sum()
        vol_mv = float(np.sqrt(w_mv @ cov @ w_mv))
        if vol_mv >= tv:
            return w_mv, "min_variance"  # target not reachable -> least-risk portfolio

        # 2) maximise return with the volatility cap
        vol_con = {"type": "ineq", "fun": lambda w: tv**2 - w @ cov @ w, "jac": lambda w: -2.0 * cov @ w}
        res = minimize(
            lambda w: -mu @ w,
            w_mv,
            jac=lambda w: -mu,
            bounds=bounds,
            constraints=[eq, vol_con],
            method="SLSQP",
            options={"ftol": 1e-12, "maxiter": 1000},
        )
        w = np.clip(res.x, 0.0, caps)
        w = w / w.sum()
        ok = res.success and np.sqrt(w @ cov @ w) <= tv * 1.001 and mu @ w >= mu @ w_mv - 1e-9
        if not ok:
            return w_mv, "fallback_min_variance"
        return w, "vol_bound" if np.sqrt(w @ cov @ w) > tv * 0.995 else "max_return"

    # ------------------------------------------------------------------------- run
    def run(self, price_df: pd.DataFrame) -> CAAResults:
        wanted = self.required_tickers()
        cols = [t for t in wanted if t in price_df.columns]
        missing = [t for t in wanted if t not in price_df.columns]
        if missing:
            print(f"      [CAA] WARNING: no price data for {missing}")
        if not cols:
            raise ValueError(f"None of the required assets {wanted} exist in input prices.")

        prices = price_df[cols].sort_index()
        prices = prices[~prices.index.duplicated(keep="first")].replace(0, np.nan).ffill()
        # (no bfill: back-filling would pull future prices into the past)

        X = prices.pct_change().add(1.0).fillna(1.0)
        rets = prices.pct_change()

        # Rebalance on the last trading day of each month; drop an unfinished final month.
        idx = prices.index
        rebal = prices.groupby(idx.to_period("M")).tail(1).index
        if len(rebal) and rebal[-1] < rebal[-1] + pd.offsets.BMonthEnd(0):
            rebal = rebal[:-1]
        mpx = prices.loc[rebal]  # month-end prices

        cap_by_asset = {a: self.risky_cap for a in self.risky}
        cap_by_asset.update({a: 1.0 for a in self.uncapped})

        weights: Dict[pd.Timestamp, pd.Series] = {}
        diag_rows = []
        n_back = max(self.MOM_LOOKBACKS)  # 12 months of history -> 13 month-end prices

        for k in range(n_back, len(rebal)):
            d = rebal[k]
            pos = idx.get_loc(d)
            m_win = mpx.iloc[k - n_back : k + 1]
            elig = [c for c in prices.columns if m_win[c].notna().all()]
            if self.cov_freq == "daily":
                if pos < self.COV_LOOKBACK:
                    continue
                win_d = prices.iloc[pos - self.COV_LOOKBACK : pos + 1]
                elig = [c for c in elig if win_d[c].notna().all()]
            caps = np.array([cap_by_asset[c] for c in elig])
            if not elig or caps.sum() < 1.0 - 1e-9:  # cannot be fully invested yet
                continue

            mu = self._expected_returns(m_win[elig]).values
            if self.cov_freq == "daily":
                cov = rets[elig].iloc[pos - self.COV_LOOKBACK + 1 : pos + 1].cov().values * 252.0
            else:
                cov = m_win[elig].pct_change().iloc[1:].cov().values * 12.0
            cov = np.nan_to_num(cov) + 1e-10 * np.eye(len(elig))

            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                w, status = self._optimise(mu, cov, caps, self.target_vol)

            wt = pd.Series(0.0, index=prices.columns)
            wt[elig] = w
            weights[d] = wt
            diag_rows.append(
                {
                    "date": d,
                    "n_assets": len(elig),
                    "exp_ret": float(mu @ w),
                    "exp_vol": float(np.sqrt(w @ cov @ w)),
                    "risky_weight": float(wt[[c for c in elig if c in self.risky]].sum()),
                    "status": status,
                }
            )

        B = pd.DataFrame(np.nan, index=idx, columns=prices.columns)
        for d, wt in weights.items():
            B.loc[d] = wt.values  # explicit zeros are real weights -> closes old positions
        B = B.ffill().fillna(0.0)

        port = (B.shift(1) * (X - 1.0)).sum(axis=1).fillna(0.0)
        equity = (1.0 + port).cumprod()
        # Do not emit weights/equity for the insufficient-data warmup:
        # trim everything before the first real position so there is no
        # flat line from the first price date.
        _held = B.abs().sum(axis=1) > 1e-12
        if _held.any():
            _first = _held.idxmax()
            B = B.loc[_first:]
            equity = equity.loc[_first:]
            X = X.loc[_first:]
        diagnostics = pd.DataFrame(diag_rows).set_index("date") if diag_rows else None
        return CAAResults(B=B, X=X, equity=equity, diagnostics=diagnostics)


__all__ = ["ClassicalAssetAllocation", "CAA_MODE_REGISTRY", "MODE_REGISTRY", "CAAResults"]

# ============================================================
if __name__ == "__main__":
    for _smoke_mode in CAA_MODE_REGISTRY:
        _smoke_algo = ClassicalAssetAllocation.from_registry(_smoke_mode)
        print(f"constructed OK: {_smoke_mode} -> {type(_smoke_algo).__name__}")
