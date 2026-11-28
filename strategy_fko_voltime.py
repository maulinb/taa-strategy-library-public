#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Fleming-Kirby-Ostdiek volatility timing (2001, 2003).

SOURCE:
  - Fleming, J., Kirby, C. & Ostdiek, B. (2001). "The Economic Value
    of Volatility Timing." Journal of Finance 56(1), 329-352.
  - Fleming, J., Kirby, C. & Ostdiek, B. (2003). "The Economic Value
    of Volatility Timing Using 'Realized' Volatility." Journal of
    Financial Economics 67(3), 473-509.
  - URL: https://doi.org/10.1111/0022-1082.00327 (2001);
    https://ssrn.com/abstract=276921 (2003)
  - Status: RULE ADAPTATION (multi-asset -> single-asset). The
    papers allocate across stocks, bonds, and gold with conditional
    mean-variance weights from volatility forecasts, showing the
    volatility-timing investor beats static portfolios at the same
    target return/vol (willing to pay 50-200bps/year). We implement
    the single-risky-asset volatility-timing rule that captures the
    papers' economic mechanism: scale equity exposure inversely to
    conditional volatility, w_t = target_vol / cond_vol_t. This is
    the implementable core -- the same mechanic Kirby & Ostdiek
    (2012) and Moreira & Muir (2017) later used.
  - What we implemented:
      fko_voltime      - SPY weight = 16% target vol / 21-day
                         realized vol, capped [0, 1]; rest in
                         T-bills. Daily rebalance.
      fko_voltime_lev  - same, capped [0, 1.5] (allows modest
                         leverage in calm markets, as the
                         mean-variance framework implies).
      fko_voltime_ewma - EWMA (lambda 0.94) conditional vol instead
                         of 21-day rolling.
  - Our deviations: (1) single risky asset (SPY) vs the papers'
    stocks/bonds/gold covariance matrix. (2) 21-day rolling realized
    vol vs the papers' econometric volatility models (GARCH etc.)
    -- the 2003 paper shows realized-vol forecasts work as well or
    better, so this is within the papers' spirit. (3) Fixed 16%
    target vol (long-run SPY vol) vs the papers' utility-maximizing
    target. (4) Daily rebalance at the close, executed next open.
  - Validation: the papers' result is about certainty-equivalent
    gains vs static portfolios (50-200bps/year fee), not raw CAGR.
    We report the head-to-head: vol-timed SPY vs buy-and-hold SPY
    on Sharpe, CAGR, and MaxDD over 1993-2026 -- the honest
    implementable test of whether volatility timing pays.

ALGORITHM INTUITION:
  Volatility is persistent but mean-reverting: calm markets stay
  calm for a while, then vol spikes. A fixed equity allocation
  takes the most risk exactly when risk is highest (crashes) and
  the least when it's lowest. Volatility timing flips this: hold
  more equity when it's calm (vol low -> weight > 1 scaled back to
  cap), less when it's stormy. You're targeting constant risk, not
  constant dollars -- the portfolio's risk stays steady while the
  dollar exposure breathes with the market's mood.

WHEN IT WORKS:
  When vol spikes are temporary and markets recover -- the rule
  cuts exposure into the spike (dodging the worst) and reloads as
  vol normalizes (catching the recovery). 2008, 2020: the rule was
  underweight into the crash and scaled back up for the rebound.

WHEN IT DOESN'T:
  When low vol precedes a crash (vol is backward-looking -- 2007
  looked calm until it didn't, so the rule was near-max long into
  the GFC). Also bleeds in slow-grind bears where vol stays
  elevated for months (stays underweight through the recovery's
  early innings) and in whipsaw vol (2022: repeated spikes kept it
  underweight while the market chopped sideways).

PAPER-UNIQUE ITEMS:
  - Inverse-vol scaling (w = target/cond) rather than vol-triggered
    binary in/out -- the position is continuous in conditional vol.
  - 21-day realized vol as the conditioning variable (per the 2003
    realized-vol paper, not a GARCH model).
  - The levered mode tests the papers' actual mean-variance
    implication (weights CAN exceed 1 when vol is very low).
  - What distinguishes this file: the ONLY library file implementing
    FKO-style continuous volatility timing (strategy_volmanaged.py
    does Moreira-Muir vol targeting -- related but a different
    paper and specification; strategy_condvol.py is regime-gated).

DRAWDOWN ANATOMY (observed, 1993-2026):
  - Episode 1 (fko_voltime): peak 2000-09-01, trough 2003-03-11,
    -44.38%, recovered 2006-12-05. Cause: the dot-com grind --
    volatility stayed elevated for 2+ years, keeping the rule
    underweight, but not underweight ENOUGH: it still held 50-70%
    equity through a -50% bear market. Mechanism: vol timing
    scales down but doesn't go to cash; a slow grind with
    persistently high vol is the worst case (neither the crash
    dodge nor the calm-market leverage works). [observed]
  - Episode 2 (fko_voltime_lev): peak 2000-09-01, trough
    2003-03-11, -47.57%, recovered 2006-11-21. Same episode, deeper
    -- the leverage that helps in calm markets amplifies the grind.
    [observed]
  - Note the dog that didn't bark: 2008. The rule cut exposure as
    vol exploded in late 2008 and was underweight through the worst
    -- this is the episode that makes the strategy's Sharpe.
  Lesson: volatility timing protects against vol spikes, not vol
  regimes. A 3-year high-vol grind (2000-03) defeats it because
  the rule never fully exits.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for
    strategy_fko_voltime.py)
  - Full library run: data/final_summary_report.csv (after next run)
  - Strategy-specific: run `python3 strategy_fko_voltime.py`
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

from algo import Algo
from data.ensure_cache import ensure_cache
from result import AlgoResult
from taa_common.loaders import spy_with_rf

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["SPY"],
    "fmp": [],
    "fred": [],
    "parquet": ["french_rf_daily.parquet"],
    "csv": ["taa_prices.csv"],
}

# Paths come from ensure_cache(...) so TAA_DATA_DIR / offline sync is honored.


CASH_ANN = "RF"
TARGET_VOL = 0.16  # long-run SPY vol target
VOL_WINDOW = 21  # rolling realized-vol window (trading days)
EWMA_LAMBDA = 0.94


# ============================================================
# MODE REGISTRY
# ============================================================
FKO_MODE_REGISTRY = {
    "fko_voltime": {
        "label": "FKO volatility timing: SPY weight = 16% / 21-day realized vol, capped [0,1]; rest T-bills",
        "citation": "Fleming, Kirby & Ostdiek (2001, JF; 2003, JFE): the economic value of volatility timing.",
        "tickers": {"risky": "SPY", "cash": CASH_ANN},
        "cap": 1.0,
        "vol_model": "rolling",
    },
    "fko_voltime_lev": {
        "label": "FKO volatility timing, levered: cap [0, 1.5]",
        "citation": "FKO (2001): mean-variance weights can exceed 1 when conditional vol is very low.",
        "tickers": {"risky": "SPY", "cash": CASH_ANN},
        "cap": 1.5,
        "vol_model": "rolling",
    },
    "fko_voltime_ewma": {
        "label": "FKO volatility timing with EWMA(0.94) conditional vol, capped [0,1]",
        "citation": "FKO (2001, 2003); EWMA a la RiskMetrics.",
        "tickers": {"risky": "SPY", "cash": CASH_ANN},
        "cap": 1.0,
        "vol_model": "ewma",
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"FKOVolTime": ["fko_voltime", "fko_voltime_lev", "fko_voltime_ewma"]}


# ============================================================
# DATA
# ============================================================
_cache = {}


def _load_prices():
    if "px" in _cache:
        return _cache["px"]
    px = spy_with_rf(ensure_cache("taa_prices.csv"), ensure_cache("french_rf_daily.parquet"), CASH_ANN)
    _cache["px"] = px
    return px


# ============================================================
# STRATEGY
# ============================================================
class FKOVolTime(Algo):
    """Fleming-Kirby-Ostdiek volatility timing on SPY."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "FKOVolTime":
        key = mode.lower()
        if key not in FKO_MODE_REGISTRY:
            raise ValueError(f"Unknown FKOVolTime mode: {mode}")
        cfg = FKO_MODE_REGISTRY[key].copy()
        tickers = cfg.pop("tickers")
        return FKOVolTime(mode=key, tickers=tickers, **cfg, **kwargs)

    def __init__(self, mode="fko_voltime", tickers=None, cap=1.0, vol_model="rolling", **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        self.tickers = dict(tickers) if tickers else {}
        self.risky = self.tickers.get("risky", "SPY")
        self.cash = self.tickers.get("cash", CASH_ANN)
        self.cap = float(cap)
        self.vol_model = vol_model

    def _cond_vol(self, r):
        if self.vol_model == "ewma":
            var = (r**2).ewm(alpha=1.0 - EWMA_LAMBDA, adjust=False).mean()
            return np.sqrt(var * 252.0)
        return r.rolling(VOL_WINDOW).std() * np.sqrt(252.0)

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0) -> AlgoResult:
        px = _load_prices() if prices_daily is None else prices_daily
        close = px[self.risky].dropna()
        r = close.pct_change(fill_method=None)
        cond_vol = self._cond_vol(r).reindex(close.index)

        # Signal computed at close t; the runner's Convention A B.shift(1)
        # applies the one trading-day execution lag (2026-10-15 #183 fix:
        # removed the inner .shift(1) that baked the lag into the returned
        # B, which caused the runner to double-lag by one extra day).
        w_sig = (TARGET_VOL / cond_vol).clip(0.0, self.cap)
        w = w_sig.fillna(0.0)
        # No position before vol estimate is available (no warmup
        # zero-filling -- NaN cond vol -> 0 weight, disclosed).

        X_d = pd.DataFrame(index=close.index)
        X_d[self.risky] = r.add(1.0).fillna(1.0)
        X_d[self.cash] = 1.0 + px[CASH_ANN].reindex(close.index).fillna(0.0)

        B = pd.DataFrame(0.0, index=close.index, columns=[self.risky, self.cash])
        B[self.risky] = w.values
        B[self.cash] = 1.0 - w.values

        res = AlgoResult(X_d, B, initial_wealth=initial_wealth)
        res.mode = self.mode
        res.avg_weight = float(w[w > 0].mean()) if (w > 0).any() else 0.0
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_daily_direct()


def main():
    from utils_plotting import compute_stats

    print("=" * 72)
    print("FLEMING-KIRBY-OSTDIEK VOLATILITY TIMING -- SPY")
    print("w = 16% / conditional vol. Paper: vol timing beats static")
    print("portfolios; investor would pay 50-200bps/yr. Head-to-head")
    print("vs SPY buy-and-hold below.")
    print("=" * 72)
    px = _load_prices()
    bh = px["SPY"].dropna().pct_change(fill_method=None).add(1.0).fillna(1.0)
    bh_eq = bh.cumprod()
    s_bh = compute_stats(bh_eq)
    print(
        f"  {'SPY buy-hold':20s} CAGR {s_bh['CAGR']:6.2%}  Sharpe {s_bh['Sharpe']:5.2f}  MaxDD {s_bh['MaxDD']:7.2%}",
        flush=True,
    )
    for mode in FKO_MODE_REGISTRY:
        algo = FKOVolTime.from_registry(mode)
        res = algo.run_daily_direct(px)
        s = compute_stats(res.equity)
        print(
            f"  {mode:20s} {res.equity.index[0].date()} -> "
            f"{res.equity.index[-1].date()}  CAGR {s['CAGR']:6.2%}  "
            f"Sharpe {s['Sharpe']:5.2f}  MaxDD {s['MaxDD']:7.2%}  "
            f"avg w {res.avg_weight:4.2f}",
            flush=True,
        )


if __name__ == "__main__":
    main()
