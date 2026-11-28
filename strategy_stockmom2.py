#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MOMENTUM STOCK SELECTION — Phase 1/2/3/4 expansion (concentration, holds, universes).
--------------------------------------------------------------------------------------
Extends strategy_stockmom.py (original 12-mode lookback sweep, sp500, 1m hold,
top 25). User-directed re-sweep with finer grid:

  Phase 1: lookbacks {1m..12m (X-1), 13612W, 13612U} x top {10, 20},
           sp500, 1m hold, absolute filter ON (28 modes).
           Questions: smooth pattern 1m->12m or noisy? Does 12m
           underperformance replicate? Top 10 vs 20?
  Phase 2: top-2 Phase-1 combos x holds {1m..12m} (24 modes).
           Key question: turnover-vs-return tradeoff curve — sweet spot?
  Phase 3: best config x 3 indexes (sp500/nasdaq100/dow30).
  Phase 4: absolute filter ON vs OFF on the single best config.
  VFISX-cash variants (18 modes, mom3_ prefix): same engine/configs as the
  top-3 Phase-2 winners, but the cash slot uses VFISX (history from 1991)
  instead of BIL (no history before May 2007) for a longer backtest.
  Folded in from strategy_stockmom3.py (deleted Oct 2026 — it was the same
  engine with only the cash ticker differing; parameter variants belong as
  modes, not files). Set via the `cash` mode kwarg (default "BIL").

SURVIVORSHIP BIAS WARNING (Oct 10, 2026):
  These modes use point-in-time index membership (see
  data/investable_universe.py), which removes the classic survivorship bias
  of backtesting on CURRENT constituents. But the bias is only as good as
  the price data: delisted/removed stocks need price history to be
  tradeable in the backtest, and FMP only has pre-2021 prices for ~52% of
  historical tickers (~60% coverage overall).
  Measured impact (strategy_stockpick_pit.py, Oct 2026): momentum-only
  24.26% CAGR on current constituents -> 13.74% on ever-members (-10.5pp);
  Piotroski+momentum 18.03% -> 12.72% (-5.3pp). Treat the CAGRs below as
  UPPER BOUNDS — the true bias-free numbers are lower, and the remaining
  uncovered delisted names skew surviving results upward.

SOURCE:
  - Paper/site: Original research — extension of strategy_stockmom.py
    (Oct 2026). Cross-sectional momentum follows Jegadeesh & Titman (1993, JF);
    13612 composites follow Keller's convention (strategy_haa3.py).
  - URL: n/a (original research)
  - Status: original research
  - What we implemented: phased grid over lookback (1-1..12-1, 13612W/U),
    concentration (top 10/20/25/50), hold (1m..12m monthly steps), universe
    (sp500/nasdaq100/dow30 via data/investable_universe.py), absolute filter
    (negative-score slot -> BIL, not replaced).
  - Our deviations: n/a — original research; all grid choices OUR SPEC.
  - Validation: see WHERE TO FIND RESULTS.

ALGORITHM INTUITION:
  Same as Phase 1 (see strategy_stockmom.py): cross-sectional momentum —
  rank index members by trailing momentum score, equal-weight the top N.
  Phase 1 maps the full lookback surface 1m->12m to test whether the
  momentum effect strengthens, weakens, or is noisy across horizons;
  Phase 2 asks how fast the edge decays as the hold lengthens.

WHEN IT WORKS:
  See strategy_stockmom.py. Shorter lookbacks (1-3m) should win in fast,
  news-driven rotations; longer lookbacks (9-12m) in slow institutional
  trends. The 13612 composites blend both.

WHEN IT DOESN'T:
  See strategy_stockmom.py. 1m lookback is closest to the 1-month reversal
  boundary (even with the skip, microstructure noise leaks in). Top-10
  concentration magnifies whipsaw damage in reversals.

PAPER-UNIQUE ITEMS:
  - Absolute filter semantics (user-specified): a top-N pick with negative
    absolute lookback return sends THAT slot to BIL — the slot is NOT
    backfilled from rank N+1. Average cash % is reported per mode.
  - Fixed lookbacks X-1 skip the most recent month (Jegadeesh-Titman
    convention); 13612 composites do NOT skip (Keller convention).
    13612W = [0.4, 0.3, 0.2, 0.1], 13612U = equal-weight (OUR SPEC).
  - Hold "Nm" = rebalance every Nth month-end from the series start
    (even spacing, not calendar-quarter alignment).
  - Universe is point-in-time via data/investable_universe.py members_on().
  - Forced liquidation on index removal (automatic: removed tickers never
    enter the candidate set).

DRAWDOWN ANATOMY:
  (Populated from validation; see data/stockmom2_validation.csv.)
  - See strategy_stockmom.py for the archetypes. Shorter lookbacks deepen
    whipsaw drawdowns; longer holds deepen momentum-crash drawdowns.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "strategy_stockmom2.py")
  - Full library run: data/final_summary_report.csv
  - Strategy-specific: data/stockmom2_validation.csv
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

import numpy as np
import pandas as pd

# Shared logic from the Phase-1 file (never modified).
from strategy_stockmom import (
    StockMomentum,
)

# DATA_SOURCES (#41/#43, Nov 2026): mirrors strategy_stockmom — all data
# flows through the inherited StockMomentum class (own S&P 500 panel +
# BIL/VFISX cash; the runner panel is ignored). The runner's
# declare-then-use rule (d844a2d9) requires the declaration on THIS
# module too; without it the runner fails loudly at plan-build.
# No logic change.
DATA_SOURCES = {
    "yahoo": ["BIL", "VFISX"],
    "fmp": [],
    "fred": [],
    "parquet": ["sp500_prices.parquet", "sp500_pit_prices.parquet"],
    "csv": ["taa_prices.csv", "vfisx_daily.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")

# Phase-1 grid: full 1m->12m sweep + composites, top {10, 20}
P1_LOOKBACKS = [str(n) for n in range(1, 13)] + ["13612w", "13612u"]
P1_NS = (10, 20)


def _m(label, **kw):
    d = {"label": label}
    d.update(kw)
    return d


def _lb_name(lb):
    return {"13612w": "13612W", "13612u": "13612U"}.get(lb, f"{lb}-1")


def _phase1_mode(lb, n):
    return _m(
        f"S&P 500, {_lb_name(lb)} momentum, monthly hold, top {n}, absolute filter ON",
        index="sp500",
        lookback=lb,
        hold="1m",
        top_n=n,
        abs_filter=True,
    )


# ============================================================
# MODE REGISTRY
# Phase 1: 14 lookbacks x top {10, 20} (sp500, 1m hold, abs ON) = 28
# Phase 2: top-2 combos (lb6_n10, lb13612u_n10) x holds 1m..12m = 24
# Phase 3: best config x 3 indexes (added after Phase-2 results)
# Phase 4: abs ON vs OFF on best config (added after Phase-3 results)
# ============================================================
STOCKMOM2_MODE_REGISTRY = {f"mom2_sp500_lb{lb}_n{n}_abs": _phase1_mode(lb, n) for lb in P1_LOOKBACKS for n in P1_NS}


def _phase2_mode(lb, hold, n=10):
    return _m(
        f"S&P 500, {_lb_name(lb)} momentum, {hold} hold, top {n}, absolute filter ON",
        index="sp500",
        lookback=lb,
        hold=hold,
        top_n=n,
        abs_filter=True,
    )


# Phase-1 winners: lb6_n10 (Sharpe 0.79), lb13612u_n10 (Sharpe 0.75)
P2_WINNERS = ["6", "13612u"]
P2_HOLDS = [f"{n}m" for n in range(1, 13)]

for _lb in P2_WINNERS:
    for _h in P2_HOLDS:
        _key = f"mom2_sp500_lb{_lb}_h{_h}_n10_abs"
        STOCKMOM2_MODE_REGISTRY[_key] = _phase2_mode(_lb, _h)


def _phase34_mode(index, abs_filter):
    return _m(
        f"{index.upper()}, 6-1 momentum, monthly hold, top 10, absolute filter {'ON' if abs_filter else 'OFF'}",
        index=index,
        lookback="6",
        hold="1m",
        top_n=10,
        abs_filter=abs_filter,
    )


# Phase 3: best config (lb6, h1m, n10) x 3 indexes.
# sp500 variant already exists as mom2_sp500_lb6_n10_abs (Phase 1).
for _idx in ("nasdaq100", "dow30"):
    _key = f"mom2_{_idx}_lb6_n10_abs"
    STOCKMOM2_MODE_REGISTRY[_key] = _phase34_mode(_idx, True)

# Phase 4: abs filter ON vs OFF on best config (sp500).
# ON already exists as mom2_sp500_lb6_n10_abs (Phase 1).
STOCKMOM2_MODE_REGISTRY["mom2_sp500_lb6_n10_noabs"] = _phase34_mode("sp500", False)

# ============================================================
# VFISX-cash variants (folded in from strategy_stockmom3.py, Oct 2026).
# Same engine, same configs; the cash slot uses VFISX (history from 1991)
# instead of BIL (no history before May 2007), giving a longer backtest.
# Mode names keep the mom3_ prefix for continuity with existing
# reports and dashboards.
# Configs = top-3 by Phase-2 top-10 Sharpe:
#   lb6      — 6-1 lookback (23.17% / 0.788)
#   lb13612u — equal-weight 1/3/6/12 composite (21.84% / 0.747)
#   lb13612w — weighted 1/3/6/12 composite (21.43% / 0.743)
# ============================================================
_M3_CONFIGS = {"lb6": "6", "lb13612u": "13612u", "lb13612w": "13612w"}
_M3_LABEL = {"lb6": "6-1", "lb13612u": "13612U", "lb13612w": "13612W"}


def _m3_vfisx(config, index, n):
    return {
        "label": (
            f"{index.upper()}, {_M3_LABEL[config]} momentum, monthly hold, top {n}, absolute filter ON, VFISX cash"
        ),
        "index": index,
        "lookback": _M3_CONFIGS[config],
        "hold": "1m",
        "top_n": n,
        "abs_filter": True,
        "cash": "VFISX",
    }


for _mcfg in _M3_CONFIGS:
    for _midx in ("sp500", "nasdaq100", "dow30"):
        for _mn in (10, 20):
            STOCKMOM2_MODE_REGISTRY[f"mom3_{_mcfg}_{_midx}_n{_mn}"] = _m3_vfisx(_mcfg, _midx, _mn)

# Alias expected by the runner's discovery convention
MODE_REGISTRY = STOCKMOM2_MODE_REGISTRY


class StockMomentum2(StockMomentum):
    """Phase-2+ subclass: general hold spacing + abs-filter trigger stats."""

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "StockMomentum2":
        key = mode.lower()
        if key not in STOCKMOM2_MODE_REGISTRY:
            raise ValueError(f"Unknown stockmom2 mode: {mode}")
        cfg = STOCKMOM2_MODE_REGISTRY[key].copy()
        cfg.pop("label", None)
        return StockMomentum2(mode=key, **cfg, **kwargs)

    def __init__(self, *args, cash="BIL", **kwargs):
        super().__init__(*args, **kwargs)
        self.CASH = cash
        self._abs_triggers = []  # per rebalance: (n_cash_slots, top_n)
        self._cash_pct = []  # per rebalance: cash weight actually held

    def _rebalance_dates(self, months):
        # "Nm" hold -> every Nth month-end from the series start (even
        # spacing). "1m" == every month-end (matches parent behavior).
        k = int(self.hold.rstrip("m"))
        if k < 1:
            raise ValueError(f"Bad hold: {self.hold}")
        return list(months[::k])

    def _compute_monthly_weights(self, px_daily):
        B = super()._compute_monthly_weights(px_daily)
        # Reconstruct per-rebalance cash stats from the weight frame:
        # cash weight > 0 at a rebalance date => abs-filtered slots.
        C = self.CASH
        rdates = sorted(self._picks)
        for rdate in rdates:
            if rdate in B.index and C in B.columns:
                cash_w = float(B.loc[rdate, C])
                n_cash = round(cash_w * self.top_n)
                self._abs_triggers.append((n_cash, self.top_n))
                self._cash_pct.append(cash_w)
        return B

    def abs_filter_report(self):
        """(trigger_rate, avg_cash_pct): share of rebalances with >=1 cash
        slot, and mean cash weight across rebalances."""
        if not self._abs_triggers:
            return float("nan"), float("nan")
        trig = sum(1 for n, _ in self._abs_triggers if n > 0)
        return trig / len(self._abs_triggers), float(np.mean(self._cash_pct))


# ============================================================
# VALIDATION
# ============================================================
def _run_mode(mode):
    from utils_plotting import compute_stats

    algo = StockMomentum2.from_registry(mode)
    res = algo.run(None)
    # Runner-convention equity: res.B holds signal-date weights
    # (Convention A); the single execution shift B.shift(1) gives
    # next-day execution. res.equity read standalone would be
    # same-day (not timing-safe).
    port = (res.B.shift(1).fillna(0.0) * (res.X - 1)).sum(axis=1)
    eq = (1.0 + port).cumprod()
    s = compute_stats(eq)
    trig, cash = algo.abs_filter_report()
    return algo, s, trig, cash


def run_modes(modes, tag):
    rows = []
    print(f"\n{'=' * 72}\n{tag}\n{'=' * 72}", flush=True)
    for mode in modes:
        print(f"--- {mode} ---", flush=True)
        try:
            algo, s, trig, cash = _run_mode(mode)
            to = algo.turnover_annualized()
            cov = algo.coverage_report()
            print(
                f"  CAGR {s['CAGR']:.2%}  Sharpe {s['Sharpe']:.2f}  "
                f"MaxDD {s['MaxDD']:.2%}  turnover {to:.2f}/yr  "
                f"absTrig {trig:.0%}  avgCash {cash:.1%}",
                flush=True,
            )
            rows.append(
                {
                    "mode": mode,
                    "CAGR": s["CAGR"],
                    "Sharpe": s["Sharpe"],
                    "MaxDD": s["MaxDD"],
                    "turnover": to,
                    "abs_trigger_rate": trig,
                    "avg_cash_pct": cash,
                    "coverage": cov,
                    "start": str(s["Start"]),
                    "end": str(s["End"]),
                }
            )
        except Exception as e:
            print(f"  FAIL: {type(e).__name__}: {e}", flush=True)
            rows.append({"mode": mode, "error": str(e)})
    return pd.DataFrame(rows)


def main():
    import warnings

    warnings.filterwarnings("ignore")

    phase1_modes = [f"mom2_sp500_lb{lb}_n{n}_abs" for lb in P1_LOOKBACKS for n in P1_NS]
    out1 = run_modes(
        phase1_modes, "PHASE 1 — FULL LOOKBACK SWEEP 1m->12m + 13612W/U (sp500, 1m hold, top 10/20, abs ON)"
    )

    # Phase 2: hold sweep on the two winners
    phase2_modes = [f"mom2_sp500_lb{lb}_h{h}_n10_abs" for lb in P2_WINNERS for h in P2_HOLDS]
    # skip h1m: identical to Phase-1 lb6_n10 / lb13612u_n10 (already run)
    phase2_modes = [m for m in phase2_modes if "_h1m_" not in m]
    out2 = run_modes(phase2_modes, "PHASE 2 — HOLD SWEEP 1m..12m on lb6_n10 + lb13612u_n10 (sp500, top 10, abs ON)")

    out = pd.concat([out1, out2], ignore_index=True)
    out_path = os.path.join(DATA, "stockmom2_validation.csv")
    out.to_csv(out_path, index=False)
    print(f"\nWrote {out_path} ({len(out)} modes)")

    # Pattern analysis: Sharpe by lookback for each N
    print("\n--- LOOKBACK SURFACE (Sharpe) ---")
    hdr = "  lb     " + "".join(f"n{n:>8}" for n in P1_NS)
    print(hdr)
    for lb in P1_LOOKBACKS:
        row = f"  {_lb_name(lb):<7}"
        for n in P1_NS:
            r = out[out["mode"] == f"mom2_sp500_lb{lb}_n{n}_abs"]
            if len(r) and r.iloc[0].get("Sharpe") is not None:
                row += f"{r.iloc[0]['Sharpe']:>9.2f}"
            else:
                row += f"{'FAIL':>9}"
        print(row)

    # Top-10 vs top-20 verdict per lookback
    print("\n--- TOP 10 vs TOP 20 (Sharpe winner per lookback) ---")
    wins10 = wins20 = 0
    for lb in P1_LOOKBACKS:
        r10 = out[out["mode"] == f"mom2_sp500_lb{lb}_n10_abs"]
        r20 = out[out["mode"] == f"mom2_sp500_lb{lb}_n20_abs"]
        if len(r10) and len(r20) and r10.iloc[0].get("Sharpe") is not None:
            a, b = r10.iloc[0]["Sharpe"], r20.iloc[0]["Sharpe"]
            if a > b:
                wins10 += 1
                w = "10"
            else:
                wins20 += 1
                w = "20"
            print(f"  {_lb_name(lb):<7}: n10 {a:.2f} vs n20 {b:.2f} -> {w}")
    print(f"\n  Overall: top-10 wins {wins10}, top-20 wins {wins20}")


if __name__ == "__main__":
    main()
