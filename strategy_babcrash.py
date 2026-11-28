#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper: Xu, Z. (2025), "Betting against beta: beta crashes and ..."
    (title reconstructed from abstract), Journal of Empirical Finance
    80: 101577. DOI: 10.1016/j.jempfin.2024.101577
  - Status: LABELED RECONSTRUCTION — built from the paper's abstract/
    headline claims only (full text not available). Do NOT attribute
    specific thresholds or results to Xu (2025).
  - What we implemented:
      * BAB replication: reuse strategy_bab.py's BettingAgainstBeta
        "longshort" construction verbatim (trailing-252d daily beta vs
        SPY on PIT S&P 500, decile legs, rank-distance weighting within
        legs, Vasicek-shrunk beta-1 leverage per leg, monthly rebalance,
        next-open execution via its hedged engine fork). See
        strategy_bab.py SOURCE for that construction's own deviations.
      * Beta-crash overlay (OUR labeled parameterization of the paper's
        claim that "BAB drifts from market-neutral and crashes"): at
        each month-end T compute the trailing-60-trading-day realized
        OLS beta of the BAB portfolio's own daily returns vs SPY
        (strictly PIT — returns up to T only). Hysteresis gate:
          |beta_60(T)| > 0.30  -> scale gross exposure to 50% (cut)
          |beta_60(T)| < 0.15  -> restore 100% exposure
          in between           -> hold the current scale state.
        The 50%-cut is the task's first option ("cut gross exposure
        50% (or move to cash)" — cut chosen; labeled).
    Modes: babcrash_overlay (BAB + the beta gate), babcrash_plain
    (the same BAB replication with no overlay — the control that shows
    the overlay's effect).
  - Deviations from the paper (abstract-only; all labeled):
      * The paper's drift/crash trigger is unknown from the abstract;
        our |beta|>0.3 / <0.15 hysteresis band on trailing-60d realized
        BAB beta is OUR construction, not the paper's.
      * Overlay acts by scaling the whole book 50%, not by deleveraging
        individual legs or rotating to cash.
      * BAB base is strategy_bab.py's S&P 500 decile construction, not
        Frazzini-Pedersen's full-cross-section CRSP rank weighting.
      * No leverage financing cost / no short rebate (engine semantics,
        inherited from strategy_bab.py — labeled there).
  - Published numbers we validate against: none quotable from the
    abstract; validation is the overlay-vs-control comparison — does
    the beta gate cut the left tail without giving up the premium?
  - Validation (measured) 2026-10-14, see WHERE TO FIND RESULTS.

ALGORITHM INTUITION:
  BAB is engineered to be market-neutral, but ex-ante beta neutrality
  is not ex-post beta neutrality: when correlations spike or the beta
  estimates go stale, the levered long leg and the short leg stop
  offsetting and the portfolio acquires a large realized market beta —
  long into a selloff or short into a melt-up. Those are exactly the
  "beta crashes": the strategy's worst losses come when it is no
  longer the market-neutral portfolio it was designed to be. The
  overlay watches the trailing realized beta of the BAB book itself and
  halves gross exposure while the book is off-neutral, restoring full
  size only once realized beta has decayed back near zero. It is a
  circuit breaker on the construction's own failure mode, not a market
  view.

WHEN IT WORKS:
  Correlation shocks where ex-ante betas break (Mar-2020: low-beta
  "safe" stocks sold with everything else; the gate cuts the levered
  long leg's exposure as realized beta spikes). Factor-rotation months
  where the BAB book drifts directionally (2021-02 meme squeeze on the
  high-beta short leg; 2026-09 rotation).

WHEN IT DOESN'T:
  Slow-bleed regimes where BAB loses with LOW realized beta (the
  2017-2025 bull-market bleed: short high-beta mega-caps while staying
  near beta-neutral — the gate never fires and the overlay adds only
  whipsaw turnover). Hysteresis lag: beta is trailing-60d, so the cut
  arrives weeks into the crash and the restore lags the recovery.

PAPER-UNIQUE ITEMS:
  - Base book B_m: imported verbatim from strategy_bab.BettingAgainstBeta
    ("longshort"); see strategy_bab.py PAPER-UNIQUE ITEMS for the beta
    estimation, decile legs, rank weighting, and leverage scaling.
  - Gate beta: beta_60(t) = cov(r_p, r_m)/var(r_m) over the trailing 60
    trading days ending at t (min_periods=60), where r_p = daily returns
    of the plain-BAB equity curve and r_m = SPY daily returns. PIT: the
    value used at month-end T uses only returns <= T.
  - Hysteresis: scale_0 = 1.0; at each month-end T with a BAB signal:
      |beta_60(T)| > 0.30 -> scale = 0.5
      |beta_60(T)| < 0.15 -> scale = 1.0
      else -> scale unchanged.
    Scaled book: B_m_scaled.loc[T] = scale(T) * B_m.loc[T].
  - Execution: strategy_bab.execute_next_open_hedged on the scaled book
    (same honest next-open engine as the base: signal at month-end T,
    trade at the next trading day's open, gamma half-turnover charged,
    per-leg drift renormalization, gross leverage preserved).
  - Trading-days-only and PIT membership inherited from the base
    construction.
  - Costs: 2bps half-turnover via the engine (inherited); the overlay's
    scale toggles add turnover, reported in the validation CSV.
  - Ticker roles: dynamic stock universe — MODE_REGISTRY "tickers" is {}
    (per-algorithm ticker-role convention; universe is PIT membership).

DRAWDOWN ANATOMY:
  (Measured 2026-10-14; see WHERE TO FIND RESULTS.)
  - plain (control): MaxDD -82.44%, peak 2016-02-11 -> trough 2026-06-22
    — a decade-long grinding bleed, identical to strategy_bab.py's
    documented longshort (import-reuse verified byte-consistent:
    -11.88%/-0.26/-82.44% both).
  - overlay: MaxDD -57.27% (same peak/trough dates). Worst months:
    Jan-2023 -13.6%, Sep-2026 -12.7%, Feb-2021 -8.5% — the gate does
    NOT dodge the worst single months (beta is trailing-60d, so the
    cut lags the shock; Jan-2023 and Sep-2026 are rotation months
    where the book was already cut yet still fell hard).
  - Mechanism (observed): the overlay cuts MaxDD by 25pp and adds
    +7pp CAGR, BUT the gate fired 118/142 months (83%, only 6 distinct
    cut episodes): realized |beta_60| of this BAB construction rarely
    decays below the 0.15 restore line (median |beta| 0.79 in cut
    months). So the "crash overlay" is effectively a near-permanent
    50% deleveraging, not a crash-timed circuit breaker — the MaxDD
    improvement is mostly the leverage effect. This is itself
    evidence for the paper's premise: the book drifts off
    market-neutral persistently, not just in crashes.
  - Observed vs inferred: depths/dates/episode counts observed; the
    "mostly leverage effect" attribution is inferred from the 83%
    cut fraction — needs review.
  - Honest verdict: the overlay helps exactly as specified
    (-82.44% -> -57.27% MaxDD, -11.88% -> -4.83% CAGR) but the base
    BAB stays deeply negative in this universe/period; the gate does
    not rescue the construction, it only shrinks it.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "babcrash")
  - Strategy-specific: data/babcrash_validation_20261014.csv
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

import os
import sys

import numpy as np
import pandas as pd

from algo import Algo
from result import AlgoResult

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stock_pit as sp  # noqa: E402
from stock_pit import GAMMA  # noqa: E402
from strategy_bab import (  # noqa: E402  (reuse the BAB construction)
    BettingAgainstBeta,
    execute_next_open_hedged,
)

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["SPY"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["babcrash_validation_20261014.csv", "taa_prices.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
PRICES = os.path.join(DATA, "taa_prices.csv")

BETA_WINDOW = 60  # trailing trading days for the gate beta
BETA_CUT = 0.30  # |beta| above this -> halve gross exposure
BETA_RESTORE = 0.15  # |beta| below this -> restore full exposure
CUT_SCALE = 0.5

MODE_PARAMS = {
    # BAB + trailing-60d |beta| hysteresis gate (halve at 0.30,
    # restore at 0.15).
    "babcrash_overlay": {"overlay": True, "tickers": {}},
    # BAB replication control (no overlay) — shows the overlay effect.
    "babcrash_plain": {"overlay": False, "tickers": {}},
}
MODE_REGISTRY = {k: None for k in MODE_PARAMS}  # filled after class def


# ============================================================
# STRATEGY
# ============================================================
class BABCrash(Algo):
    """Xu (2025) BAB beta-crash overlay — labeled reconstruction on top
    of strategy_bab.py's BAB construction."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "BABCrash":
        key = mode.lower()
        if key not in MODE_PARAMS:
            raise ValueError(f"Unknown babcrash mode: {mode}")
        cfg = MODE_PARAMS[key].copy()
        return BABCrash(mode=key, **cfg, **kwargs)

    def __init__(
        self,
        mode="babcrash_overlay",
        overlay=True,
        beta_window=BETA_WINDOW,
        beta_cut=BETA_CUT,
        beta_restore=BETA_RESTORE,
        cut_scale=CUT_SCALE,
        tickers=None,
        gamma=GAMMA,
        **kwargs,
    ):
        super().__init__(min_history_months=13, **kwargs)
        self.mode = mode
        self.overlay = bool(overlay)
        self.beta_window = int(beta_window)
        self.beta_cut = float(beta_cut)
        self.beta_restore = float(beta_restore)
        self.cut_scale = float(cut_scale)
        self.tickers = tickers or {}
        self.gamma = float(gamma)
        self._gate = {}  # month -> (beta_60, scale)

    # ---------------- gate ----------------
    def _gate_scales(self, months, beta):
        """Hysteresis state machine -> per-month exposure scale."""
        scale = 1.0
        out = {}
        for T in months:
            b = beta.get(T, np.nan)
            if np.isfinite(b):
                if abs(b) > self.beta_cut:
                    scale = self.cut_scale
                elif abs(b) < self.beta_restore:
                    scale = 1.0
            out[T] = scale
            self._gate[T] = (float(b) if np.isfinite(b) else np.nan, scale)
        return pd.Series(out)

    def _realized_beta(self, eq, spy_d):
        """Trailing-60d OLS beta of BAB daily returns vs SPY (PIT)."""
        r_p = eq.pct_change(fill_method=None)
        r_m = spy_d.pct_change(fill_method=None).reindex(eq.index)
        cov = r_p.rolling(self.beta_window, min_periods=self.beta_window).cov(r_m)
        var = r_m.rolling(self.beta_window, min_periods=self.beta_window).var()
        return (cov / var).rename("beta_60")

    # ---------------- run ----------------
    def run(self, S=None, n_jobs=1, log_progress=True):
        closes, opens = sp.load_ohlcv()
        months = sp.monthly_index()
        spy_d = pd.read_csv(PRICES, index_col=0, parse_dates=True)["SPY"].dropna()
        spy_d = spy_d[spy_d.index.weekday < 5]

        # Base BAB book (imported construction).
        bab = BettingAgainstBeta.from_registry("longshort")
        B_m = bab._monthly_weights(months, closes, spy_d)
        if (B_m.abs().sum(axis=1) <= 1e-12).all():
            raise ValueError("No valid BAB signal in sample.")

        eq_plain, _ = execute_next_open_hedged(closes, opens, B_m, self.gamma)

        if self.overlay:
            beta = self._realized_beta(eq_plain, spy_d)
            scales = self._gate_scales(B_m.index, beta)
            B_m = B_m.mul(scales, axis=0)

        eq, to = execute_next_open_hedged(closes, opens, B_m, self.gamma)

        X_d = closes.pct_change(fill_method=None).add(1.0).fillna(1.0)
        B_d = B_m.reindex(closes.index, method="ffill").fillna(0.0)
        res = AlgoResult(X_d.loc[eq.index], B_d.loc[eq.index])
        res.mode = self.mode
        res.execution = "open"
        res.equity_net = eq
        res.daily_turnover = to
        return res


MODE_REGISTRY = {k: BABCrash for k in MODE_PARAMS}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"BABCrash": ["babcrash_overlay", "babcrash_plain"]}


# ============================================================
# VALIDATION
# ============================================================
def main():
    rows = []
    for mode in MODE_PARAMS:
        a = BABCrash.from_registry(mode)
        res = a.run()
        eq = res.equity_net
        cagr, sharpe, maxdd, years = sp.metrics(eq)
        to_yr = res.daily_turnover.sum() / years
        assert not res.B.isna().any().any(), "NaN in daily weights!"
        gate = pd.DataFrame.from_dict(a._gate, orient="index", columns=["beta_60", "scale"])
        rows.append(
            {
                "mode": mode,
                "CAGR": round(cagr, 4),
                "Sharpe": round(sharpe, 4),
                "MaxDD": round(maxdd, 4),
                "turnover_yr": round(to_yr, 2),
                "years": round(years, 2),
                "frac_months_cut": (round(float((gate["scale"] < 1.0).mean()), 3) if not gate.empty else ""),
                "n_cut_episodes": (
                    int(((gate["scale"] < 1.0).astype(int).diff() == 1).sum()) if not gate.empty else ""
                ),
                "start": str(eq.index[0].date()),
                "end": str(eq.index[-1].date()),
            }
        )
        print(
            f"{mode:18s} CAGR {cagr:7.2%}  Sharpe {sharpe:5.2f}  "
            f"MaxDD {maxdd:7.2%}  TO/yr {to_yr:5.1f}x  "
            f"{eq.index[0].date()} -> {eq.index[-1].date()}"
        )
    out = os.path.join(DATA, "babcrash_validation_20261014.csv")
    pd.DataFrame(rows).to_csv(out, index=False)
    print("wrote", out)


if __name__ == "__main__":
    main()
