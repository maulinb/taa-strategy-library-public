#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PAAA -- Protected Adaptive Asset Allocation (Bellu & Conversano 2020).

SOURCE:
  - Paper: Bellu, R. & Conversano, C. (2020). "Protected Adaptive Asset
    Allocation." Finance Research Letters 32, DOI 10.1016/j.frl.2019.01.007.
  - Replication status: LABELED RECONSTRUCTION. We do not have the full
    paper text; the implementation below is built from the paper's title,
    abstract, and described rules (a momentum index capturing short-run
    market dynamics, combined with explicit cash protection during
    negative market periods to cut drawdowns).
  - What we implemented (paper -> our spec):
      * Momentum index over risky assets -> composite 12-1 monthly
        momentum: at each month-end, for each risky asset compute the
        average of its trailing 12-month, 6-month, and 3-month returns
        (all skipping the most recent month, i.e. classic 12-1 formation),
        then average across the risky basket. THIS IS OUR INVENTION; the
        paper's exact momentum-index formula is not in our source
        material.
      * Cash protection: when the momentum index <= 0 -> 100% cash
        (T-bills, SHY); when > 0 -> hold the risky basket equal-weight.
        (The == 0 boundary was assigned to cash on 2026-11-17; it
        previously left an all-zero weight row. No historical month
        sits exactly on the boundary.)
        THE THRESHOLD AND THE "100% CASH" SPEC ARE OUR INVENTION; the
        abstract only states that the strategy moves to cash protection
        in negative market periods.
      * Universe -> our choice: risky basket SPY / EFA / EEM / VNQ
        (broad equity including small cap via VNQ); cash = SHY.
        The paper's exact universe is not in our source material.
  - Modes:
      paaa_base     - momentum index + cash protection (reconstructed rule)
      paaa_noprotect- identical momentum basket allocation but no cash leg
                      (stays invested) -- isolates the value of protection
  - Validation: no published figures available to validate against (we
    lack the paper's performance tables). This file is kept as a labeled
    reconstruction and must never be attributed as a verified replication.
  - EXTENDED MODE 2026-11-25 (low-drawdown audit §2, batch E2; NEW mode
    only, originals unchanged): paaa_base_ext — same-index fund splice
    VNQ→VGSIX (both MSCI US REIT). Seam: VGSIX first valid 1996-05-13;
    _ext window starts 2004-04-30 (EEM Apr 2003 + 12m 12-1 momentum).
    Measured overlap cost (total-return legs, 2004-09-29→2026-11-23):
    VGSIX trails VNQ by −0.10pp/yr CAGR, monthly-return corr 0.994.
    Runner-verified window/figures (paper map): Runner-verified
    (FILE_FILTER trial run 2, Nov 25, 2026, EXIT=0, 79 runs, 0 omitted):
    paaa_base_ext 2004-04-30→2026-10-31, 9.28%/0.84/MaxDD-d −21.83%
    (MaxDD-m −21.83%), monthly leg (monthly series ends Oct 2026).
    Overlap vs paaa_base (2005-09-30→2026-10-31) −0.01pp CAGR — PASS
    (reproduces to the digit at 2dp).

ALGORITHM INTUITION:
  Markets trend in the short run but reverse or crash fast enough that a
  plain momentum basket still eats full drawdowns. PAAA keeps the
  short-run momentum harvest (12-1 composite across the risky set) but
  adds a circuit breaker: when the broad momentum index itself turns
  negative -- i.e. the whole risky universe is drifting down -- step
  aside into T-bills rather than betting that your ranking picks survive
  a falling market. The protection leg is what distinguishes it from a
  standard momentum rotation.

WHEN IT WORKS:
  Sustained risk-on/risk-off regimes: a decisive momentum regime lets
  the basket compound while the index is positive; a decisive bear lets
  the cash leg dodge the bulk of the fall (GFC, 2022). Broad, correlated
  risky-asset drawdowns are where the circuit breaker earns its keep.

WHEN IT DOESN'T:
  Choppy, whipsawing markets: the index flickers around zero and the
  strategy toggles between basket and cash, bleeding rebalancing costs
  and missing rebounds (classic protection-leg whipsaw -- see the HAA
  filtered-variant April 2026 episode). Late-cycle markets where only
  one sleeve of the basket falls can push the index negative and sit in
  cash while equities recover.

PAPER-UNIQUE ITEMS:
  - Composite 12-1 momentum index (avg of trailing 12m / 6m / 3m returns,
    skipping the latest month) averaged across SPY, EFA, EEM, VNQ.
  - Binary trigger: index > 0 -> equal-weight risky basket; index <= 0 ->
    100% SHY. No partial hedges, no bands.
  - Monthly rebalance, month-end signals, next-open execution
    (Convention A).
  - What distinguishes this file: the ONLY library file combining a
    momentum index with an explicit binary cash-protection leg on a
    multi-region equity universe (HAA-style strategies trigger on
    individual-asset momentum, not a basket-wide index).

DRAWDOWN ANATOMY (observed, 2005-2026, paaa_base):
  - Episode 1 (GFC): peak 2007-10-31, trough 2008-06-30, -21.98%,
    recovered 2009-11-30. Cause: the global financial crisis bear market.
    Mechanism: the index was cash for almost all of 2008-2009, but the
    June 2008 holding month was 100% risky (a whipsaw re-entry decided at
    end-May on a briefly positive index) and ate the June crash; that
    single month is the trough. Lesson: binary triggers re-enter on
    noise bounces; the drawdown came from one whipsawed re-entry, not
    from riding the bear. [observed]
  - Episode 2 (2022 bear): peak 2021-12-31, trough 2023-10-31,
    -21.11%, recovered 2025-06-30. Cause: the 2022 multi-asset selloff --
    unlike 2008, SHY itself lost value (Fed hiking cycle) and the index
    flickered, producing multiple cash/basket toggles; the October 2023
    trough reflects sitting partly invested through the 2022 bond+equity
    double drawdown rather than cleanly sidestepped. [observed]
  - Protection value (observed): paaa_noprotect (no cash leg) max drawdown
    -57.98% (peak 2007-10-31, trough 2009-02-28, recovered 2013-01-31)
    vs paaa_base -21.98% -- the cash leg cut the worst drawdown by ~36pp
    at a +0.58pp CAGR gain (8.58% vs 8.00%).

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for
    strategy_paaa.py -- add a row on the next map update)
  - Full library run: data/final_summary_report.csv (after next full run)
  - Strategy-specific: run `python3 strategy_paaa.py` (prints CAGR /
    Sharpe / MaxDD per mode)

MAINTENANCE NOTE FOR AI AGENTS:
  If you modify this strategy's logic, thresholds, universe, rebalance
  rules, or data sources, you MUST update the documentation sections
  above to match. Specifically:
  - Logic/threshold change -> update ALGORITHM INTUITION and
    PAPER-UNIQUE ITEMS
  - New validation run -> update WHERE TO FIND RESULTS with new file paths
  - New drawdown episode observed -> append to DRAWDOWN ANATOMY
  - Regime behavior changed -> update WHEN IT WORKS / WHEN IT DOESN'T
  - Source correction -> update SOURCE block and paper_algorithm_map.csv
  Do not leave stale documentation. A file whose docs contradict its code
  is worse than a file with no docs. When in doubt, mark a section
  "needs review" rather than leaving it wrong.
"""

import pandas as pd

from algo import Algo
from data.ensure_cache import ensure_cache
from result import AlgoResult
from taa_common.loaders import read_price_csv

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["EEM", "EFA", "SHY", "SPY", "VGSIX", "VNQ"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["taa_prices.csv"],
}

# Paths come from ensure_cache(...) so TAA_DATA_DIR / offline sync is honored.


RISKY = ["SPY", "EFA", "EEM", "VNQ"]
CASH = "SHY"


# ============================================================
# MODE REGISTRY
# ============================================================
PAAA_MODE_REGISTRY = {
    "paaa_base": {
        "label": "PAAA (Bellu & Conversano 2020, labeled reconstruction): "
        "12-1 composite momentum index over SPY/EFA/EEM/VNQ; "
        "index > 0 -> equal-weight risky basket, index < 0 -> "
        "100% SHY cash protection",
        "citation": "Bellu & Conversano (2020), Finance Research Letters "
        "32, doi:10.1016/j.frl.2019.01.007. LABELED "
        "RECONSTRUCTION: momentum-index formula, cash trigger, "
        "and universe are our spec from the abstract; exact "
        "paper figures unavailable.",
        "protect": True,
        "tickers": {"risky": ["SPY", "EFA", "EEM", "VNQ"], "cash": CASH},
    },
    "paaa_noprotect": {
        "label": "PAAA no-protection control: same momentum basket allocation but never moves to cash (stays invested)",
        "citation": "Control mode invented for this file; isolates the value of the cash-protection leg.",
        "protect": False,
        "tickers": {"risky": ["SPY", "EFA", "EEM", "VNQ"], "cash": CASH},
    },
}

# --- Low-drawdown _ext mode (Nov 25, 2026; lowdd_ext audit §2,
# batch E2) --- Same-index fund splice: VNQ→VGSIX (both track the MSCI
# US REIT index; mutual fund vs ETF). Seam: VGSIX first valid
# 1996-05-13; the _ext window starts 2004-04-30 (next binder EEM Apr
# 2003 + 12m 12-1 momentum). Measured overlap cost (total-return legs,
# 2004-09-29→2026-11-23): VGSIX trails VNQ by −0.10pp/yr CAGR,
# monthly-return corr 0.994. Original modes untouched. No PANEL_UNIVERSE
# needed: run() ignores the handed panel (loads its own tickers from
# taa_prices.csv) and required_tickers() already declares the mode's
# tickers.
PAAA_MODE_REGISTRY["paaa_base_ext"] = {
    "label": "PAAA (Bellu & Conversano 2020, labeled reconstruction): "
    "12-1 composite momentum index over SPY/EFA/EEM/VGSIX; "
    "index > 0 -> equal-weight risky basket, index < 0 -> "
    "100% SHY cash protection [extended: VNQ→VGSIX splice]",
    "citation": "Bellu & Conversano (2020), Finance Research Letters "
    "32, doi:10.1016/j.frl.2019.01.007. LABELED "
    "RECONSTRUCTION: momentum-index formula, cash trigger, "
    "and universe are our spec from the abstract; exact "
    "paper figures unavailable.",
    "protect": True,
    "tickers": {"risky": ["SPY", "EFA", "EEM", "VGSIX"], "cash": CASH},
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"PAAA": ["paaa_base", "paaa_noprotect", "paaa_base_ext"]}


# ============================================================
# DATA
# ============================================================
_px_cache = {}


def _load_prices(cols=None):
    if cols is None:
        cols = RISKY + [CASH]
    key = tuple(cols)
    if key in _px_cache:
        return _px_cache[key]
    px = read_price_csv(ensure_cache("taa_prices.csv"), list(cols))
    _px_cache[key] = px
    return px


# ============================================================
# STRATEGY
# ============================================================
class PAAA(Algo):
    """Protected Adaptive Asset Allocation: momentum index + cash
    protection (Bellu & Conversano 2020, labeled reconstruction)."""

    PRICE_TYPE = "ratio"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "PAAA":
        key = mode.lower()
        if key not in PAAA_MODE_REGISTRY:
            raise ValueError(f"Unknown PAAA mode: {key}")
        cfg = PAAA_MODE_REGISTRY[key].copy()
        tickers = kwargs.pop("tickers", cfg.pop("tickers"))
        return PAAA(mode=key, tickers=tickers, **cfg, **kwargs)

    def required_tickers(self):
        return self.risky + [self.cash]

    def __init__(self, mode="paaa_base", protect=True, tickers=None, **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        self.protect = protect
        t = dict(tickers) if tickers is not None else dict(PAAA_MODE_REGISTRY[mode]["tickers"])
        self.tickers = t
        self.risky = list(t["risky"])
        self.cash = t["cash"]
        self.investable = self.risky + [self.cash]

    def _monthly_weights(self, px: pd.DataFrame) -> pd.DataFrame:
        me = px[px.notna().any(axis=1)].resample("ME").last()
        # 12-1 formation: skip the most recent month (PIT by construction).
        r12 = me[self.risky].pct_change(12, fill_method=None).shift(1)
        r6 = me[self.risky].pct_change(6, fill_method=None).shift(1)
        r3 = me[self.risky].pct_change(3, fill_method=None).shift(1)
        comp = (r12 + r6 + r3) / 3.0  # per-asset composite
        idx = comp.mean(axis=1)  # basket-wide momentum index
        cols = self.risky + [self.cash]
        Bm = pd.DataFrame(0.0, index=me.index, columns=cols)
        valid = comp.notna().all(axis=1)  # need full 12m history: PIT
        long_mask = valid & (idx > 0)
        # idx == 0 exactly -> cash (fixed 2026-11-17): the row used to
        # match neither mask and stayed all-zero (a 0% month earning
        # nothing, not even the cash rate). No historical month has
        # idx == 0.0 (min |idx| = 1.5e-4 over 254 valid months), so
        # this closes an undefined edge without changing any result.
        cash_mask = valid & (idx <= 0) if self.protect else None
        Bm.loc[long_mask, self.risky] = 1.0 / len(self.risky)
        if self.protect:
            Bm.loc[cash_mask, self.cash] = 1.0
        else:
            # no protection: exactly idx <= 0 rows stay in the basket
            Bm.loc[valid & ~long_mask, self.risky] = 1.0 / len(self.risky)
        Bm = Bm.loc[valid]
        return Bm

    def run_monthly_direct(self, initial_wealth=1.0) -> AlgoResult:
        px = _load_prices(self.risky + [self.cash])
        Bm = self._monthly_weights(px)
        me = px[px.notna().any(axis=1)].resample("ME").last()
        r = me.pct_change(fill_method=None).loc[Bm.index]
        gross = (Bm * r.fillna(0.0)).sum(axis=1)
        equity = initial_wealth * (1.0 + gross).cumprod()
        # Convention A: B[t] = weights decided at t. Bm above is "held
        # during month m" (= decided at end of m-1); relabel each row to
        # its decision month so the runner's B.shift(1) applies it to the
        # correct month.
        B_out = Bm.copy()
        B_out.index = Bm.index - pd.offsets.MonthEnd(1)
        X = (1.0 + me.pct_change(fill_method=None)).fillna(1.0)
        X = X.reindex(B_out.index).fillna(1.0)
        res = AlgoResult(X, B_out, initial_wealth=initial_wealth)
        res.mode = self.mode
        res._port_net = gross
        res._equity = equity
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_monthly_direct()


def main():
    from utils_plotting import compute_stats

    print("=" * 72)
    print("PAAA -- Protected Adaptive Asset Allocation (Bellu & Conversano 2020)")
    print("LABELED RECONSTRUCTION: no published figures available to")
    print("validate against; numbers below are our spec only.")
    print("=" * 72)
    for mode in PAAA_MODE_REGISTRY:
        algo = PAAA.from_registry(mode)
        res = algo.run_monthly_direct()
        eq = res._equity
        s = compute_stats(eq)
        print(f"  {mode:16s} [{eq.index[0].date()} -> {eq.index[-1].date()}]")
        print(f"    CAGR {s['CAGR']:6.2%}  Sharpe {s['Sharpe']:5.2f}  MaxDD {s['MaxDD']:7.2%}  n_months {len(eq)}")
    print()


if __name__ == "__main__":
    main()
