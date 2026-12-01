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
    - EXECUTION NOTE (Nov 17, 2026): weights are recorded at the
      decision month M (B[M]) and the T-bill leg is carried as an
      explicit RF column in B/X (weight 1-w, relatives 1+RF), so the
      runner reproduces the funded construction earning month M+1.
      Before the fix, weights were recorded at M+1 (the runner earned
      them in M+2 — e.g. 2-regime printed 8.27% / -35.19% vs the
      file's 7.67% / -32.43%) and B/X carried only the risky asset, so
      the runner also dropped the (1-w) T-bill return entirely.
    - RF FIX (Nov 19, 2026 — french_ff5 audit, Sadek D6 pattern):
      the Nov 17 note's claim that "the file's own accounting was
      always correct" was WRONG: _load_rf() returned the month-start
      French RF, which rf.reindex(m.index) onto last-trading-day
      month-ends matched NOT AT ALL (0 of 563 months non-zero), so
      the T-bill leg silently earned 0% and every excess return was
      computed gross. Fixed by aligning RF to m.index by calendar
      month (period) — a plain MonthEnd shift is insufficient here,
      calendar month-ends fall on weekends ~30% of months. Validated
      figures below are POST-FIX, re-verified 2026-11-19; same-data
      pre-fix figures (main() convention, to 2026-10-31): 2regime
      7.46%/0.55/-32.43%, longonly 7.74%/0.64/-30.23%, 4regime
      5.37%/0.45/-24.49%, 4regime_longonly 5.60%/0.52/-24.49%,
      taa 5.35%/0.50/-30.42%.
    - CASH-LEG AUDIT VERIFICATION (Nov 19, 2026): the RF fix was
      verified by instrumenting the trial, not just by headline CAGR
      — on the exact docstring window (1999-03-31->2026-10-31) all
      five modes reproduce the post-fix figures exactly, and the cash
      leg's realized yield (cash-weighted RF, annualized) is: 2regime
      1.50%/yr (mean cash weight 33.0%, +0.50pp/yr contribution),
      2regime_longonly 1.73%/yr (19.8%, +0.34pp), 4regime 1.72%/yr
      (39.4%, +0.68pp), 4regime_longonly 1.88%/yr (30.4%, +0.57pp),
      taa 1.68%/yr (6.9%, +0.12pp). RF aligns on every month where
      the French vintage has data (only 2026-09/10 are NaN — vintage
      ends 2026-08; the 72 zero months are genuine ZLB-era RF = 0).
      Runner-style B/X returns reproduce the file's gross to machine
      precision; the CI golden was regenerated (stale since Oct 17).
    - Burn-in: no weights before 60 months of history (no zero-filling).
    - Long-only TAA variants clip w_r to [0,1] and park the rest in T-bills.
    - zakamulin_opt_taa (ORIGINAL RESEARCH extension): per-asset
      2-regime regime-optimal exposure on SPY/EFA/IEF/VNQ/GLD/DBC,
      long-only clipped, normalized to 100% across assets (rest in T-bills).
  - Our deviations: SPY ETF + FF T-bill series instead of the paper's French
    index portfolios; 60-month burn-in instead of the paper's fixed training
    windows (1926-1968 / through-1997 / through-2003); long-only variants and
    the multi-asset TAA mode are our extensions.
  - Validation: ours (SPY monthly, 1999-03-31->2026-10-31, 2 bps cost sensitivity (legacy reported figures);
    POST RF FIX, re-verified 2026-11-19):
      zakamulin_opt_2regime            8.06% / 0.58 / -33.03%
      zakamulin_opt_2regime_longonly   8.11% / 0.70 / -21.80%
      zakamulin_opt_4regime            5.97% / 0.50 / -29.42%
      zakamulin_opt_4regime_longonly   6.43% / 0.64 / -20.84%
      zakamulin_opt_taa                5.84% / 0.55 / -30.42%
    Paper (OOS 1998-2025, 18 diversified French-index datasets): avg Sharpe
      0.208 -> 0.506 (2-regime vs TSM), 0.496 -> 0.628 (4-regime vs
      dynamic-speed momentum). No SPY-ETF figure exists in the paper, so
      there is no direct published number to validate against; our 2-regime
      Sharpe (0.58-0.70) sits in the same ballpark as the paper's OPT range,
      reported plainly.
  - _ext MODES (Nov 25, 2026, low-drawdown extension; T1 trial pattern):
    zakamulin_opt_2regime_longonly_ext and
    zakamulin_opt_4regime_longonly_ext run the identical regime-optimal
    rule with the equity leg on VFINX (Vanguard 500 Index Fund — same
    S&P 500 index as SPY, so this is a SPLICE per audit §3.1 rules 1-3,
    not a proxy). The equity leg is VFINX closes for the FULL window
    (outright same-index fund swap, as in trial T1 — there is no
    chain-link seam; VFINX is in-panel from 1980-01-02), loaded via
    load_prices_with_fallback(["VFINX"]); required_tickers() honors
    config["tickers"]["equity"]. Cash leg unchanged (FF monthly RF).
    First weights at monthly-return index 72 (60m burn-in + 12m
    regime-history) -> first signal 1986-02-28. Panel overlap cost
    (audit §3.2): VFINX vs SPY +0.00pp/yr CAGR over 1993-2026 (daily
    corr 0.985); ER gap VFINX 0.14% vs SPY 0.09% is 0.05pp/yr, below
    the 0.10pp rule-3 threshold, so no ER adjustment applied. No
    throttle applies to any Zakamulin mode (no ZakamulinOptimalRegime
    label in data/stress_throttle_map.csv, verified Nov 25, 2026),
    originals and _ext alike.
    KNOWN DISCREPANCY (trial T1): the stitch reproduces the return
    LEVEL but not the exact drawdown path — on the shared window the
    trial 2-regime _ext MaxDD was +6.34pp shallower than the original
    (regime-weight flips at the margin). Measured overlap for the two
    longonly _ext modes (FILE_FILTER trial Nov 25, 2026; grading
    output data/final_summary_report.filtered.csv; overlap =
    original's window 1999-02-26 -> 2026-11-23): 2regime_longonly_ext
    +0.50pp CAGR (8.55% vs 8.06%), MaxDD +1.35pp shallower (-20.42%
    vs -21.77%) — MISSES the 0.3pp T1 bar, disclosed not tuned;
    4regime_longonly_ext +0.11pp CAGR (6.53% vs 6.43%), MaxDD +1.18pp
    shallower (-19.62% vs -20.80%) — within the bar. Decomposition
    (standalone, shared window 1999-03-31 -> 2026-11-23): the
    2-regime +0.50pp is +0.52pp longer-estimation-history effect
    (13 extra years of regime observations change the expanding-window
    mu/sigma estimates) and -0.01pp VFINX-vs-SPY return noise; the
    4-regime +0.08pp is +0.67pp history effect offset by -0.59pp
    return noise. For regime-estimation rules the extension changes
    the estimates themselves, not just the window — the overlap gap
    is that effect, measured, not a tracking cost.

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

DRAWDOWN ANATOMY (all [observed], 1999-03->2026-10; RE-VERIFIED 2026-11-19
post RF-alignment fix — all episodes below are post-fix):
  - 2-regime (long/short): Feb 2009 - Sep 2009: -33.0% (worst; pre-fix
    this episode was -29.8%). Cause: post-GFC whipsaw. Mechanism:
    short/zero bear exposure into the V-shaped recovery, then slow
    re-entry as bull-regime Sharpe estimates rebuild. The tech-bust
    grind that was -32.4% pre-fix now bottoms at -23.7% (trough
    Dec 2001) — the cash leg now earns RF through the grind.
  - 2-regime: Sep 2018 - Apr 2020: -25.5%. Cause: COVID crash/rebound
    whipsaw. Mechanism: same slow-regime recognition; bear exposure
    near zero into the rebound, then slow re-entry.
  - 2-regime long-only: Aug 2000 - Sep 2001: -21.8% (worst; pre-fix
    -30.2% to Sep 2006). Cause: tech-bust grinding bear — the 12m
    regime detector stayed "bull" into the decline, then held only
    partial exposure through the choppy bottom. Dec 2021 - Jun 2022:
    -20.0%. Cause: 2022 bear — same slow recognition.
  - 4-regime: Feb 2009 - Jun 2010: -29.4% (worst; pre-fix worst was
    -24.5% Sep 2000 - Oct 2006). Cause: post-GFC whipsaw; the 4-state
    model exits faster via correction/rebound states, but the 2009-2010
    grind still dominates. Jul 2015 - Mar 2016: -25.5%. Cause: 2015-16
    selloff — slow regime recognition in a grinding, non-crashing decline.
  - 4-regime long-only: Dec 2021 - Sep 2022: -20.8% (worst). Cause:
    2022 bear — detector stayed "bull" into the decline. Aug 2000 -
    Aug 2001: -20.0%. Cause: tech-bust grinding bear.
  - taa (multi-asset): Sep 2000 - Mar 2006: -30.4% (trough Sep 2001;
    UNCHANGED by the fix). Dec 2021 - Sep 2022: -21.4%. Cause: 2022
    bear — equity assets (SPY/EFA/VNQ) all entered bear regimes
    together; the diversifiers (IEF/GLD/DBC) had short histories and
    thin regime estimates. The 2007-2012 episode is now -18.7%
    (trough Oct 2008; pre-fix -23.1%).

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
    "yahoo": ["DBC", "EFA", "GLD", "IEF", "SPY", "VFINX", "VNQ"],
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
DEFAULT_DEFAULT_COST_BPS = 0.0  # No transaction costs by default; pass cost_bps for sensitivity.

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
    # _ext modes (low-drawdown extension, Nov 25 2026; T1 trial pattern):
    # identical regime-optimal rule with the equity leg on VFINX
    # (Vanguard 500 Index Fund — same S&P 500 index as SPY, audit §3.1
    # rules 1-3). Requires the required_tickers() patch below; a registry
    # swap alone does nothing because run() ignores the handed panel and
    # _load() uses required_tickers(). Originals untouched.
    "zakamulin_opt_2regime_longonly_ext": {
        "label": "Zakamulin OPT 2-regime (long-only TAA) — VFINX stitch [_ext]",
        "n_regimes": 2,
        "long_only": True,
        "multi_asset": False,
        "tickers": {"equity": "VFINX", "cash": "T-bill (FF RF series)"},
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
    "zakamulin_opt_4regime_longonly_ext": {
        "label": "Zakamulin OPT 4-regime (long-only TAA) — VFINX stitch [_ext]",
        "n_regimes": 4,
        "long_only": True,
        "multi_asset": False,
        "tickers": {"equity": "VFINX", "cash": "T-bill (FF RF series)"},
    },
    "zakamulin_opt_taa": {
        "label": "Zakamulin OPT multi-asset TAA (original extension)",
        "n_regimes": 2,
        "long_only": True,
        "multi_asset": True,
        "tickers": {"universe": "SPY/EFA/IEF/VNQ/GLD/DBC", "cash": "T-bill (FF RF series)"},
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {
    "ZakamulinOptimalRegime": [
        "zakamulin_opt_2regime",
        "zakamulin_opt_2regime_longonly",
        "zakamulin_opt_2regime_longonly_ext",
        "zakamulin_opt_4regime",
        "zakamulin_opt_4regime_longonly",
        "zakamulin_opt_4regime_longonly_ext",
        "zakamulin_opt_taa",
    ],
}

MODE_PARAMS = list(ZAKAMULIN_OPT_MODE_REGISTRY)


def _load_monthly(tickers):
    px = load_prices_with_fallback(tickers).sort_index()
    px = px[~px.index.duplicated(keep="first")].ffill()
    m = month_end(px[px.notna().any(axis=1)], "last")
    return m.pct_change()


def _load_rf():
    ff = pd.read_parquet(FF5_PATH)
    rf = (ff["RF"] / 100.0).sort_index()
    # FIX (Nov 19, 2026 — french_ff5 audit, Sadek D6 pattern): the French
    # monthly file is dated by MONTH-START, but _load_monthly() returns
    # last-TRADING-day month-ends, so the pre-fix rf.reindex(m.index)
    # matched NOTHING (0 of 563 months non-zero): the T-bill leg silently
    # earned 0% and excess returns were computed gross. A plain MonthEnd
    # shift is NOT enough here — calendar month-ends fall on weekends
    # ~30% of months, so the shift would still miss those months. Align
    # by calendar month (period), not by label; run_monthly_direct maps
    # the periods back onto m.index.
    rf.index = rf.index.to_period("M")
    return rf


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
        self.cost_bps = float(self.config.get("cost_bps", DEFAULT_COST_BPS))
        if not np.isfinite(self.cost_bps) or self.cost_bps < 0:
            raise ValueError("cost_bps must be finite and non-negative")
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
        # _ext patch (low-drawdown extension, Nov 25 2026; T1 trial
        # pattern): honor the registry's equity ticker so an _ext mode can
        # load VFINX instead of the hardcoded SPY. Original modes still
        # resolve to ["SPY"]; the multi-asset mode still resolves to the
        # 6-ticker TAA universe.
        if self.multi_asset:
            return list(TAA_UNIVERSE)
        eq = (self.config.get("tickers") or {}).get("equity")
        return [eq] if eq else ["SPY"]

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
            # Record at the DECISION month m (Nov 17, 2026): under the
            # runner's Convention A, B[m] earns month m+1 — "signals at
            # month-end M apply to month M+1" as documented. Before the
            # fix the weight was recorded at m+1 and the runner earned
            # it in m+2, one month late; the file's own accounting was
            # correct because it paired the holding-indexed w with
            # same-month returns (it now uses held = w.shift(1)).
            w.iloc[m] = wt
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
        # rf is Period-indexed (see _load_rf): align by calendar month.
        rf_m = rf.reindex(m.index.to_period("M"))
        rf_m.index = m.index
        rf_m = rf_m.fillna(0.0)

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
            # W is decision-indexed (Nov 17, 2026): held = W.shift(1).
            H = W.shift(1).fillna(0.0)
            gross = (H * r).sum(axis=1)
            w_cash = 1.0 - H.sum(axis=1)
            gross = gross + w_cash * rf_m.loc[W.index]
            traded = H.diff().abs().sum(axis=1).fillna(H.abs().sum(axis=1))
        else:
            a = assets[0]
            excess = (m[a] - rf_m).dropna()
            w = self._weights_single(excess)
            if len(w) == 0:
                raise ValueError("Insufficient history for burn-in")
            # funded construction: w in equity, (1-w) in T-bills
            r_a = m[a].loc[w.index].fillna(0.0)
            rf_w = rf_m.loc[w.index]
            held = w.shift(1).fillna(0.0)
            gross = held * r_a + (1.0 - held) * rf_w
            traded = held.diff().abs().fillna(held.abs())
            W = pd.DataFrame({a: w})

        net = gross - (self.cost_bps / 10000.0) * traded
        # The first row is the first decision month (nothing held yet);
        # the validated equity starts at the first holding month,
        # exactly as before the recording fix.
        net = net.iloc[1:]
        equity = initial_wealth * (1.0 + net.fillna(0.0)).cumprod()
        # Runner-facing B/X: W is decision-indexed, and the documented
        # T-bill leg is carried as an explicit RF column (weight 1 - w,
        # relatives 1 + RF) so the runner reproduces the funded
        # construction instead of dropping the cash leg's return
        # (Nov 17, 2026; before, B/X carried only the risky asset and
        # the (1-w) sleeve earned 0% in the runner).
        W_out = W.copy()
        W_out["RF"] = 1.0 - W.sum(axis=1)
        X = (1.0 + m.loc[W.index, assets]).fillna(1.0)
        X["RF"] = 1.0 + rf_m.loc[W.index].fillna(0.0)
        res = AlgoResult(X, W_out, initial_wealth=initial_wealth)
        res.mode = self.mode
        res._port_net = net
        res._equity = equity
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_monthly_direct()

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0):
        """Reject daily panels: regime estimation is defined on monthly data.

        Passing daily prices would reinterpret the 12-month lookback and
        expanding regime history as trading-day counts. The public run()
        adapter self-loads the monthly French panel instead.
        """
        if prices_daily is not None:
            raise ValueError(
                "Zakamulin optimal regime allocation requires monthly prices; "
                "run_daily_direct does not accept daily panels."
            )
        return self.run_monthly_direct(initial_wealth=initial_wealth)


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
