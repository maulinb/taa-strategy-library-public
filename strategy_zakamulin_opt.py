#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Zakamulin Optimal Regime-Dependent Allocation (2026).

Implements Valeriy Zakamulin's "Rethinking Trend Following: Optimal
Regime-Dependent Allocation" (SSRN 6376479, March 2026): instead of the
standard binary rule (+1 in bull / -1 in bear), the paper treats the
detected market regime as conditioning information and derives the
Sharpe-optimal exposure per regime from first principles, estimated on an
expanding training window.

SOURCE:
  - Paper: Valeriy Zakamulin (2026), "Rethinking Trend Following: Optimal
      Regime-Dependent Allocation", SSRN 6376479.
  - URL: https://ssrn.com/abstract=6376479
  - Summaries: Alpha Architect (2026-05-01,
      alphaarchitect.com/rethinking-trend-following-optimal-regime-dependent-allocation/);
      CXO Advisory "Regime-Optimal Trend Following" (2026-04-22).
  - Replication status: labeled reconstruction. The paper's exact Sharpe-
    maximization derivation is not public (abstract only); our allocation
    rule is reconstructed from the mechanism described by CXO Advisory:
    "100% long for the regime with the highest estimated Sharpe ratio and
    exposures scaled down across other regimes according to their relative
    signal-to-noise ratios. Regimes with sufficiently negative estimates may
    reach 100% short, but regimes with weak/very noisy signals have weights
    close to zero." Our rule below reproduces exactly that behavior.
  - What was implemented:
    - Regime detection at month-end M from monthly excess returns
      (asset over T-bill):
        * 2-regime (Moskowitz-Ooi-Pedersen style): bull if trailing-12m
          mean excess >= 0, else bear.
        * 4-regime (Goulding-Harvey-Mazzoleni "dynamic speed" style, same
          state definitions as the library's momentumturningpoints):
          bull (12m>=0, 1m>=0), correction (12m>=0, 1m<0),
          bear (both<0), rebound (12m<0, 1m>=0).
    - Regime-optimal exposure: from expanding-window pairs
      (regime_s -> excess_{s+1}), s < M, estimate per-regime mean mu_r and
      std sigma_r; gross Sharpe S_r = |mu_r| / sigma_r. Exposure
      w_r = sign(mu_r) * S_r / max_j(S_j), in [-1, +1]. The regime with the
      best estimated gross Sharpe gets 100% (long); other regimes are
      scaled by relative signal-to-noise; sufficiently negative regimes go
      short up to -100%; weak/noisy regimes sit near zero. Regimes with
      <12 observations fall back to pooled (all-regime) estimates.
    - Signals at month-end M apply to month M+1 (no lookahead).
    - Burn-in: no weights before 60 months of history (no zero-filling).
    - Long-only TAA variants clip w_r to [0,1] and park the rest in T-bills.
    - zakamulin_opt_taa (ORIGINAL RESEARCH extension): per-asset
      2-regime regime-optimal exposure on SPY/EFA/IEF/VNQ/GLD/DBC,
      long-only clipped, normalized to 100% across assets (rest in T-bills).
  - Our deviations: SPY ETF + FF T-bill series instead of the paper's French
    index portfolios; 60-month burn-in instead of the paper's fixed training
    windows (1926-1968 / through-1997 / through-2003); long-only variants and
    the multi-asset TAA mode are our extensions.
  - Validation: ours (SPY monthly, 1999-03-31->2026-10-31, 2 bps costs):
      zakamulin_opt_2regime            7.58% / 0.61 / -32.43%
      zakamulin_opt_2regime_longonly   7.86% / 0.69 / -30.23%
      zakamulin_opt_4regime            5.47% / 0.50 / -24.49%
      zakamulin_opt_4regime_longonly   5.70% / 0.57 / -24.49%
      zakamulin_opt_taa                5.41% / 0.54 / -30.42%
    Paper (OOS 1998-2025, 18 diversified French-index datasets): avg Sharpe
      0.208 -> 0.506 (2-regime vs TSM), 0.496 -> 0.628 (4-regime vs
      dynamic-speed momentum). No SPY-ETF figure exists in the paper, so
      there is no direct published number to validate against; our 2-regime
      Sharpe (0.61-0.69) sits in the same ballpark as the paper's OPT range,
      reported plainly.

ALGORITHM INTUITION:
  Standard time-series momentum hard-codes exposures (+1 bull / -1 bear),
  implicitly assuming the risk-reward is identical in every regime. It is
  not: bear-market "downtrend" months have a much worse signal-to-noise
  ratio than bull months, so the Sharpe-optimal short is usually far
  smaller than -100% (often near zero or even mildly long). Estimating the
  per-regime gross Sharpe on an expanding window and sizing each regime by
  its own signal-to-noise turns the regime detector into a position sizer.

WHEN IT WORKS:
  Regimes with stable, distinct risk-reward profiles (e.g. a long history of
  bull months paying reliably while bear months are choppy) — the estimates
  settle and the sizer avoids the classic TSM trap of being fully short
  into bear-market rallies.
WHEN IT DOESN'T:
  Regime estimates are noisy early and after structural breaks (a new asset
  with <12 bear observations falls back to pooled estimates); in a fresh
  regime type with no history the rule cannot know the optimal size.
  Long-only variants still whipsaw around regime flips like any monthly
  trend system.

PAPER-UNIQUE ITEMS:
  - The allocation rule is the paper's contribution: exposure per regime
    derived from Sharpe maximization, NOT the usual +/-1 mapping. Standard
    TSM and dynamic-speed momentum are nested as (suboptimal) special
    cases.
  - Two regime detectors: 2-regime (Moskowitz-Ooi-Pedersen 2012 sign of
    trailing 12m return) and 4-regime (Goulding-Harvey-Mazzoleni 2023
    bull/correction/bear/rebound via 12m + 1m speeds).
  - Expanding-window regime-specific mu/sigma; 100% to the best regime's
    gross Sharpe; scaling by relative signal-to-noise; up to -100% short
    for sufficiently negative regimes; ~0 for weak/noisy regimes.
  - Paper headline (OOS): 2-regime avg Sharpe 0.208 -> 0.506 vs TSM across
    18 diversified datasets (1963-1997 training, 1998-2025 OOS);
    4-regime avg Sharpe 0.496 -> 0.628 vs dynamic-speed momentum. "In many
    cases the optimal bear-market exposure is close to zero and sometimes
    even mildly positive."

DRAWDOWN ANATOMY (all [observed], 1999-03->2026-10):
  - 2-regime (long/short): Sep 2000 - Oct 2006: -32.4% (trough Jun 2003).
    Cause: tech-bust grinding bear. Mechanism: per the paper's own finding,
    the optimal bear exposure is near zero rather than -100% short, so the
    rule rides part of the decline; bull weight rebuilds only as regime
    estimates adapt.
  - 2-regime: Mar 2009 - Mar 2012: -29.8% (trough Sep 2009). Cause:
    post-GFC whipsaw. Mechanism: short/zero bear exposure into the V-shaped
    recovery, then slow re-entry as bull-regime Sharpe estimates rebuild.
  - 2-regime long-only: Sep 2000 - Sep 2006: -30.2% (trough May 2002);
    Jan 2022 - Feb 2024: -21.5% (trough Sep 2022). Cause: 2022 bear —
    the 12m regime detector stayed "bull" into the decline, then held only
    partial exposure through the choppy bottom.
  - 4-regime: Sep 2000 - Oct 2006: -24.5% (trough Sep 2001);
    Jan 2022 - Jun 2024: -23.7% (trough Dec 2022). Cause: same slow-regime
    recognition; the 4-state model exits faster via correction/rebound
    states, hence the shallower drawdowns vs 2-regime.
  - taa (multi-asset): Sep 2000 - Mar 2006: -30.4% (trough Sep 2001);
    Nov 2007 - Jan 2012: -23.1% (trough Oct 2008). Cause: equity assets
    (SPY/EFA/VNQ) all entered bear regimes together; the diversifiers
    (IEF/GLD/DBC) had short histories and thin regime estimates.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific: plots/strategy_zakamulin_opt_<mode>.png dashboards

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
import sys

import numpy as np
import pandas as pd

from algo import Algo
from data_loader import load_prices_with_fallback
from result import AlgoResult
from trading_calendar import month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["DBC", "EFA", "GLD", "IEF", "SPY", "VNQ"],
    "fmp": [],
    "fred": [],
    "parquet": ["french_ff5_monthly.parquet"],
    "csv": [],
}

HERE = os.path.dirname(os.path.abspath(__file__))
FF5_PATH = os.path.join(HERE, "data", "french_ff5_monthly.parquet")

LOOKBACK_12M = 12  # slow momentum speed (months)
BURNIN_MONTHS = 60  # no weights before this much history
MIN_REGIME_OBS = 12  # in-regime obs before per-regime estimates are used
COST_BPS = 0.0002  # 2 bps on traded value

TAA_UNIVERSE = ["SPY", "EFA", "IEF", "VNQ", "GLD", "DBC"]

ZAKAMULIN_OPT_MODE_REGISTRY = {
    "zakamulin_opt_2regime": {
        "label": "Zakamulin OPT 2-regime (long/short)",
        "n_regimes": 2,
        "long_only": False,
        "multi_asset": False,
        "tickers": {"equity": "SPY", "cash": "T-bill (FF RF series)"},
    },
    "zakamulin_opt_2regime_longonly": {
        "label": "Zakamulin OPT 2-regime (long-only TAA)",
        "n_regimes": 2,
        "long_only": True,
        "multi_asset": False,
        "tickers": {"equity": "SPY", "cash": "T-bill (FF RF series)"},
    },
    "zakamulin_opt_4regime": {
        "label": "Zakamulin OPT 4-regime (long/short)",
        "n_regimes": 4,
        "long_only": False,
        "multi_asset": False,
        "tickers": {"equity": "SPY", "cash": "T-bill (FF RF series)"},
    },
    "zakamulin_opt_4regime_longonly": {
        "label": "Zakamulin OPT 4-regime (long-only TAA)",
        "n_regimes": 4,
        "long_only": True,
        "multi_asset": False,
        "tickers": {"equity": "SPY", "cash": "T-bill (FF RF series)"},
    },
    "zakamulin_opt_taa": {
        "label": "Zakamulin OPT multi-asset TAA (original extension)",
        "n_regimes": 2,
        "long_only": True,
        "multi_asset": True,
        "tickers": {"universe": "SPY/EFA/IEF/VNQ/GLD/DBC", "cash": "T-bill (FF RF series)"},
    },
}

MODE_PARAMS = list(ZAKAMULIN_OPT_MODE_REGISTRY)


def _load_monthly(tickers):
    px = load_prices_with_fallback(tickers).sort_index()
    px = px[~px.index.duplicated(keep="first")].ffill()
    m = month_end(px[px.notna().any(axis=1)], "last")
    return m.pct_change()


def _load_rf():
    ff = pd.read_parquet(FF5_PATH)
    return (ff["RF"] / 100.0).sort_index()


from taa_common.metrics import monthly_stats_v2 as monthly_stats


def _detect_regime(sig12, sig1, n_regimes):
    """State label at month-end: 0..1 (2-regime) or 0..3 (4-regime)."""
    if n_regimes == 2:
        return 0 if sig12 >= 0 else 1  # 0=bull, 1=bear
    # 4-regime: bull / correction / bear / rebound
    if sig12 >= 0 and sig1 >= 0:
        return 0
    if sig12 >= 0 and sig1 < 0:
        return 1
    if sig12 < 0 and sig1 < 0:
        return 2
    return 3


def _optimal_weight(regime, hist_regimes, hist_excess_next, n_regimes, long_only):
    """Sharpe-optimal exposure for `regime` from (regime -> next excess) history.

    w_r = sign(mu_r) * S_r / max_j(S_j), S_r = |mu_r| / sigma_r (gross Sharpe
    per regime). Falls back to pooled estimates for thin regimes.
    """
    mu = np.zeros(n_regimes)
    sig = np.zeros(n_regimes)
    for r in range(n_regimes):
        xs = hist_excess_next[hist_regimes == r]
        if len(xs) < MIN_REGIME_OBS:
            xs = hist_excess_next  # pooled fallback (shrinkage to grand mean)
        mu[r] = float(np.mean(xs))
        sig[r] = float(np.std(xs, ddof=1)) if len(xs) > 1 else np.nan
    sig = np.where((sig <= 0) | ~np.isfinite(sig), np.nan, sig)
    with np.errstate(invalid="ignore"):
        s = np.abs(mu) / sig
    s = np.where(np.isfinite(s), s, 0.0)
    smax = s.max()
    if smax <= 0:
        return 0.0
    w = float(np.sign(mu[regime]) * s[regime] / smax)
    w = float(np.clip(w, -1.0, 1.0))
    if long_only:
        w = max(0.0, w)
    return w


class ZakamulinOptimalRegime(Algo):
    """Zakamulin (2026): optimal regime-dependent allocation.

    Regime detection (TSM 2-regime or dynamic-speed 4-regime) + per-regime
    Sharpe-optimal position sizing on an expanding window.
    """

    PRICE_TYPE = "absolute"

    def __init__(self, mode="zakamulin_opt_2regime_longonly", config=None, **kwargs):
        super().__init__(**kwargs)
        self.config = config if config is not None else {}
        self.mode = mode
        self.n_regimes = int(self.config.get("n_regimes", 2))
        self.long_only = bool(self.config.get("long_only", True))
        self.multi_asset = bool(self.config.get("multi_asset", False))
        self._m = None
        self._rf = None

    @classmethod
    def from_registry(cls, mode="zakamulin_opt_2regime_longonly", **kwargs):
        key = mode.lower()
        if key not in ZAKAMULIN_OPT_MODE_REGISTRY:
            raise ValueError(f"Unknown Zakamulin OPT mode: {mode}")
        cfg = ZAKAMULIN_OPT_MODE_REGISTRY[key].copy()
        cfg.pop("label")
        cfg.update(kwargs)
        return cls(mode=key, config=cfg, **cfg)

    def required_tickers(self):
        return list(TAA_UNIVERSE) if self.multi_asset else ["SPY"]

    def _load(self, prices_daily=None):
        if self._m is None:
            tickers = self.required_tickers()
            if prices_daily is not None:
                self._m = prices_daily
            else:
                self._m = _load_monthly(tickers)
            self._rf = _load_rf()
        return self._m, self._rf

    def _weights_single(self, excess):
        """Monthly weights (applied t -> t+1) for one asset's excess series."""
        ex = excess.dropna()
        idx = ex.index
        n = len(ex)
        w = pd.Series(0.0, index=idx)
        if n < BURNIN_MONTHS + 2:
            return w.iloc[0:0]
        arr = ex.values
        # rolling signals
        sig12 = pd.Series(arr, index=idx).rolling(LOOKBACK_12M).mean().values
        sig1 = arr
        hist_reg, hist_next = [], []
        for m in range(BURNIN_MONTHS, n - 1):
            if not np.isfinite(sig12[m]) or not np.isfinite(sig1[m]):
                continue
            r = _detect_regime(sig12[m], sig1[m], self.n_regimes)
            # history: pairs (regime_s -> excess_{s+1}) for s < m
            while len(hist_reg) < m - BURNIN_MONTHS:
                s = BURNIN_MONTHS + len(hist_reg)
                if s >= m or not np.isfinite(sig12[s]) or not np.isfinite(sig1[s]):
                    break
                hist_reg.append(_detect_regime(sig12[s], sig1[s], self.n_regimes))
                hist_next.append(arr[s + 1])
            if len(hist_reg) < MIN_REGIME_OBS:
                continue
            wt = _optimal_weight(r, np.array(hist_reg), np.array(hist_next), self.n_regimes, self.long_only)
            w.iloc[m + 1] = wt
        # trim leading no-position period (never emit pre-data weights)
        held = w.abs() > 1e-12
        if not held.any():
            return w.iloc[0:0]
        return w.loc[held.idxmax() :]

    def run_monthly_direct(self, initial_wealth=1.0, prices_daily=None):
        m, rf = self._load(prices_daily=prices_daily)
        assets = [a for a in self.required_tickers() if a in m.columns]
        if not assets:
            raise ValueError("No universe tickers in price data")
        rf_m = rf.reindex(m.index).fillna(0.0)

        if self.multi_asset:
            W = pd.DataFrame(0.0, index=m.index, columns=assets)
            for a in assets:
                excess = (m[a] - rf_m).dropna()
                wa = self._weights_single(excess)
                W.loc[wa.index, a] = wa.values
            # normalize long-only weights across assets to 100% (rest = cash)
            tot = W.sum(axis=1)
            W = W.div(tot.where(tot > 1e-12, np.nan), axis=0).fillna(0.0)
            W = W.loc[(W.abs().sum(axis=1) > 1e-12).idxmax() :]
            r = m[assets].loc[W.index].fillna(0.0)
            gross = (W * r).sum(axis=1)
            w_cash = 1.0 - W.sum(axis=1)
            gross = gross + w_cash * rf_m.loc[W.index]
            traded = W.diff().abs().sum(axis=1).fillna(W.abs().sum(axis=1))
        else:
            a = assets[0]
            excess = (m[a] - rf_m).dropna()
            w = self._weights_single(excess)
            if len(w) == 0:
                raise ValueError("Insufficient history for burn-in")
            # funded construction: w in equity, (1-w) in T-bills
            r_a = m[a].loc[w.index].fillna(0.0)
            rf_w = rf_m.loc[w.index]
            gross = w * r_a + (1.0 - w) * rf_w
            traded = w.diff().abs().fillna(w.abs())
            W = pd.DataFrame({a: w})

        net = gross - COST_BPS * traded
        equity = initial_wealth * (1.0 + net.fillna(0.0)).cumprod()
        X = (1.0 + m.loc[equity.index, assets]).fillna(1.0)
        res = AlgoResult(X, W, initial_wealth=initial_wealth)
        res.mode = self.mode
        res._port_net = net
        res._equity = equity
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_monthly_direct()

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0):
        return self.run_monthly_direct(initial_wealth=initial_wealth, prices_daily=prices_daily)


__all__ = ["ZakamulinOptimalRegime", "ZAKAMULIN_OPT_MODE_REGISTRY"]


def main():
    from utils_plotting import plot_standard_dashboard

    print("Zakamulin (2026) optimal regime-dependent allocation")
    for mode in MODE_PARAMS:
        algo = ZakamulinOptimalRegime.from_registry(mode)
        try:
            res = algo.run_monthly_direct()
        except Exception as e:
            print(f"{mode:34s} FAILED: {e}")
            continue
        equity = res._equity
        stats = monthly_stats(equity)
        print(
            f"{mode:34s} {stats['Start']} -> {stats['End']}  "
            f"CAGR={stats['CAGR']:7.2%} Vol={stats['Vol']:5.2%} "
            f"Sharpe={stats['Sharpe']:5.2f} MaxDD={stats['MaxDD']:7.2%}"
        )
        bench = (1.0 + algo._m["SPY"].loc[equity.index].fillna(0.0)).cumprod()
        out = os.path.join(HERE, "plots", f"strategy_zakamulin_opt_{mode}.png")
        os.makedirs(os.path.dirname(out), exist_ok=True)
        try:
            plot_standard_dashboard(
                equity,
                bench,
                port_rets=pd.Series(res._port_net).reindex(equity.index),
                weights=res.B,
                title=f"Zakamulin OPT {mode}",
            )
            import matplotlib.pyplot as plt

            plt.savefig(out, dpi=110, bbox_inches="tight")
            plt.close()
        except Exception as e:
            print(f"  plot skipped: {e}")
    print(
        "Paper headline (OOS 1998-2025, 18 diversified datasets): "
        "2-regime avg Sharpe 0.208 -> 0.506 vs TSM; 4-regime 0.496 -> 0.628 vs DSM."
    )
    sys.exit(0)


if __name__ == "__main__":
    main()
