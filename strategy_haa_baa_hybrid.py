#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Status: PROMOTED RESEARCH IMPLEMENTATION — original combination, not a published BestFolio rule or canonical HAA replication.
    Neither parent paper proposes this hybrid; there is no published
    figure for the blend itself. The construction was specified by
    the Keller family extension of the hybrid/canary screen of
    2026-11-24 (Maulin's question: "What about BAA VAA CAA FAA
    DAA?"), which graded the library's Keller canary family under
    the screen's pre-registered hybrid bars. BAA was the extension's
    headline: the only family member passing outright as an HAA
    hybrid, in both blend forms. Screen report:
    goals/full-strategy-library-run-and-ranked-results/hidden_files/
    hybrid_canary_screen_2026-11-24.md (workspace, not in the repo),
    "Keller family extension" section. Build report:
    hidden_files/haa_baa_hybrid_build_2026-11-24.md.
  - Parent 1 (the anchor): HAA-Simple SPY, TIP-only daily canary —
    Keller & Keuning (2023) HAA-Simple as varied by Maulin
    (2026-11-20): the TIP canary (VIPSX 13612U momentum) is evaluated
    DAILY and traded intramonth; the VFINX momentum leg and the
    defensive pick (best-momentum of VFISX/VFITX, else VFISX) stay
    month-end. Mode haa_simple_daily_tiponly, implemented in
    research/sandbox/sandbox_strategy_haa_daily.py (the original
    build; the same mode was promoted into strategy_haa3.py by
    PR #260 — this checkout's strategy_haa3.py predates that merge,
    so the sandbox original is imported here, exactly as in the
    HAA x Altrev hybrid). Parent standalone figures (attempt-37
    runner, 2001-06-29 -> 2026-11-20): 12.45% CAGR / 1.12 Sharpe /
    -20.50% MaxDD.
  - Parent 2 (the partner): Bold Asset Allocation (BAA) —
    Keller (2022, SSRN 4166845), implemented in strategy_baa4.py.
    Monthly: a 4-asset canary (VFINX/VEIEX/VGTSX/VBMFX, 13612W
    absolute momentum, all-positive required) gates offensive vs
    defensive; offensive Top-N and defensive Top-3 are ranked by
    SMA(12) relative momentum, and defensive picks below VFISX's
    SMA(12) momentum are REPLACED by VFISX. Two modes are blended:
      baa_g4   — paper G4 (aggressive): offensive universe
                 QQQ/VEIEX/VGTSX/VBMFX, Top-1. Attempt-37 runner
                 (2003-07-31 -> 2026-11-20): 13.45% / 1.08 / -19.42%.
      baa_g4_t — G4 plus a 200-day ^GSPC trend filter on the
                 offensive regime. Attempt-37 runner: 13.35% /
                 1.08 / -19.42%. The screen's recommended primary:
                 its blend forms post the family's best drawdowns.
    The BAA leg is run the way the runner runs it: the mode's
    PANEL_UNIVERSE subset of data/taa_prices.csv (weekday rows),
    the Algo panel contract (prepare_panel), then algo.run(panel)
    — never run_daily_direct on a raw panel.
  - What was implemented: the parents are RUN (never pasted
    numbers) and combined at the DECISION-WEIGHT level over the
    union ticker set {VFINX, VFISX, VFITX, QQQ, VEIEX, VGTSX,
    VBMFX, VIPSX, PCRIX, VUSTX, VWESX}: B_blend[t] = w_h(t) *
    B_haa[t] + w_b(t) * B_baa[t], with X the union price
    relatives, so the runner's Convention-A accounting
    (B.shift(1) * (X - 1)) reproduces the blended daily returns
    exactly (verified in the tests). VFISX and VFITX are held by
    BOTH parents (HAA's defensive leg; BAA's defensive menu and
    replacement asset); their relatives agree in the two legs on
    every session that carries a position (asserted in the
    tests — the sole exception is the window's first row, where
    BAA's X is its fillna(1.0) boundary value and no in-window
    decision precedes it), so the weighted sum needs no netting
    convention. Modes (each its own registry row):
      hybrid_invvol    — baa_g4_t, inverse-vol weights (below).
      hybrid_5050      — baa_g4_t, w_h = w_b = 0.5 fixed, daily
                         rebalanced.
      hybrid_invvol_g4 — baa_g4, inverse-vol weights.
      hybrid_5050_g4   — baa_g4, fixed 50/50.
      haa_tiponly_ref  — parent 1 alone, re-based on the
                         identical blend window (self-grading).
      baa_ref          — parent 2 (baa_g4_t) alone, same window.
    Inverse-vol form: w from trailing-60-trading-day volatility
    of each parent's daily returns, reset monthly (weight for
    month m uses returns through the last trading day of month
    m-1; 0.5 until 30 observations exist) — the same schedule
    convention as the HAA x Altrev hybrid.
  - Screen figures (attempt-37 saved curves, pair window
    2003 -> 2026-11; HAA alone on-window 12.84% / 1.14 / -20.50%):
    baa_g4 invvol 13.42% / 1.32 / -15.19%, 50/50 13.36% / 1.31 /
    -15.04%; baa_g4_t invvol 13.38% / 1.32 / -12.69%, 50/50
    13.32% / 1.31 / -13.12%. Monthly correlation HAA-BAA +0.47
    (g4) / +0.46 (g4_t). Built figures and the attribution of
    every difference are in the build report.

ALGORITHM INTUITION:
  Both parents are Keller canary systems, but they watch
  different canaries on different clocks. HAA-tiponly reads one
  canary (TIP) daily and holds a single asset at a time; BAA
  reads a 4-asset canary monthly, holds a Top-1 offensive asset
  or a Top-3 defensive basket, and (in the _t mode) adds a
  200-day index trend filter. Their monthly correlation is
  +0.46 — family resemblance, not doubling. The blend's edge is
  arithmetic, not diversification magic: BAA's standalone CAGR
  on the pair window (13.45%) is ABOVE HAA's (12.84%), so a
  50/50 mix raises return while the imperfect correlation and
  BAA's basket structure cut the drawdown by 5.5-7.8pp. The
  inverse-vol form leans toward whichever parent has been
  calmer; the 50/50 keeps the split fixed.

WHEN IT WORKS:
  Regimes where the two canaries disagree — one system
  wrong-footed while the other is not. Different canary
  universes (TIP vs an equity/bond/commodity mix), different
  evaluation clocks (daily vs month-end), and different
  defensive menus (single best bond vs a Top-3 basket with a
  VFISX floor) mean the parents' defensive episodes only
  partly overlap: 2008-09, 2011, 2015-16, 2022 each catch the
  two systems in different postures, and the blend inherits
  the better half of each disagreement.

WHEN IT DOESN'T:
  The shared Keller failure mode: both canaries are global
  momentum readings, so a fast, broad crash that begins with
  both systems offensive reaches the blend at full weight —
  the best blend drawdown is still -12.69%. A long whipsaw
  (2015-16 style, extended) can also flip both defensively
  late and back late. And by construction the blend trails
  whichever parent is simply right for a whole regime (e.g.
  BAA's 2003-07 run is diluted at half weight).

PAPER-UNIQUE ITEMS:
  - None from a paper — the hybrid is ours. The parents' unique
    items stay theirs: BAA's 13612W canary-only momentum vs
    SMA(12) ranking momentum split, the VFISX replacement rule
    for sub-hurdle defensive picks, G4's Top-1 offensive
    concentration, the _t mode's 200-day ^GSPC trend filter;
    HAA's 13612U TIP canary scored-not-held and best-momentum
    defensive leg (with the daily-canary split being Maulin's
    variant).
  - Blend-unique choices (ours, labeled): trailing-60d
    inverse-vol with monthly reset and a 30-observation warmup
    at 50/50; daily rebalancing of the 50/50 form (a live
    implementation would likely rebalance on a schedule and
    pay less turnover — the daily form is the screen's
    pre-registered shape, kept so the build grades the screen,
    not a new idea).

DRAWDOWN ANATOMY:
  (Observed for hybrid_invvol — the baa_g4_t primary — on the
  built window 2003-07-31 -> 2026-11-19, from main().)
  - Episode 1 (the maximum): peak 2024-12-16, trough
    2025-04-11, -12.73%, recovered 2025-10-01. The 2025
    drawdown: a fast, broad fall from the post-election peak
    into the April tariff selloff, begun with both canaries
    green — the shared Keller failure mode in the WHEN IT
    DOESN'T section, in its most recent instance. The blend's
    worst episode is neither 2008 nor COVID.
  - Episode 2: peak 2010-04-23, trough 2010-09-16, -12.50%,
    recovered 2011-02-01. The flash-crash / euro-crisis
    grind: five months underwater — the slow-whipsaw case,
    where the two clocks (daily vs month-end) repeatedly
    re-entered into a falling tape.
  - Episode 3: peak 2020-09-02, trough 2020-09-23, -11.24%,
    recovered 2020-12-16. The post-COVID September pullback.
    Note the COVID crash proper (Feb-Mar 2020) is NOT a top-3
    episode: both parents were defensively postured through
    it, so the blend's COVID drawdown is shallower than its
    2025 one. Lesson: the blend cuts the parents' standalone
    maxima (-20.50% / -19.42%) by roughly a third, and its
    residual risk concentrates in fast falls that start with
    both canaries green.

WHERE TO FIND RESULTS:
  - Screen (the pre-registered test this build implements):
    goals/full-strategy-library-run-and-ranked-results/
    hidden_files/hybrid_canary_screen_2026-11-24.md
    (workspace), "Keller family extension" section.
  - Build report with full grading tables:
    goals/full-strategy-library-run-and-ranked-results/
    hidden_files/haa_baa_hybrid_build_2026-11-24.md (workspace).
  - Spec: docs/specs/strategy_haa_baa_hybrid.md.
  - Parents: research/sandbox/sandbox_strategy_haa_daily.py
    (haa_simple_daily_tiponly) and strategy_baa4.py (baa_g4 /
    baa_g4_t); attempt-37 ranking rows in
    ts-spaces/taa-strategy-library/assets/library_ranking.json.
  - Sibling build (same conventions): research/sandbox/
    sandbox_strategy_haa_altrev_hybrid.py.

MAINTENANCE NOTE FOR AI AGENTS: This file follows the TAA Strategy
Library standard. If you modify the strategy logic, thresholds,
universe, rebalancing rules, or data sources, you MUST update the
SOURCE, PAPER-UNIQUE ITEMS, and WHERE TO FIND RESULTS sections
above. Stale documentation is worse than no documentation. When in
doubt, mark a section as "needs review" rather than leaving it
incorrect. See docs/AGENT_PROCEDURES.md for the full procedural
guide.
"""

from __future__ import annotations

import importlib.util
import os
import sys

import pandas as pd

_REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _REPO not in sys.path:
    sys.path.insert(0, _REPO)

from algo import Algo  # noqa: E402
from result import AlgoResult  # noqa: E402
from taa_common.metrics import perf_stats  # noqa: E402

_HAA_DAILY_PATH = os.path.join(_REPO, "research", "sandbox", "sandbox_strategy_haa_daily.py")
_PRICES_PATH = os.path.join(_REPO, "data", "taa_prices.csv")

HAA_MODE = "haa_simple_daily_tiponly"
BAA_PRIMARY = "baa_g4_t"
BAA_MODES = ("baa_g4", "baa_g4_t")

HAA_TICKERS = ["VFINX", "VFISX", "VFITX"]  # VIPSX is scored, never held
# BAA g4 held universe (B columns of strategy_baa4 minus ^GSPC,
# which is the trend-filter reference, scored never held; VFINX is
# a canary column that carries zero weight in the g4 modes).
BAA_TICKERS = [
    "VFINX",
    "QQQ",
    "VEIEX",
    "VGTSX",
    "VBMFX",
    "VIPSX",
    "PCRIX",
    "VFISX",
    "VFITX",
    "VUSTX",
    "VWESX",
]
UNION_TICKERS = HAA_TICKERS + [t for t in BAA_TICKERS if t not in HAA_TICKERS]

VOL_WINDOW = 60  # trailing trading days for the inverse-vol weights
VOL_MIN_OBS = 30  # observations required before leaving the 50/50 warmup

MODE_REGISTRY = {
    "hybrid_invvol": {
        "label": "HAA-tiponly x BAA baa_g4_t — inverse-vol blend (60d, monthly reset)",
        "blend": "invvol",
        "baa_mode": BAA_PRIMARY,
    },
    "hybrid_5050": {
        "label": "HAA-tiponly x BAA baa_g4_t — fixed 50/50, daily rebalanced",
        "blend": "5050",
        "baa_mode": BAA_PRIMARY,
    },
    "hybrid_invvol_g4": {
        "label": "HAA-tiponly x BAA baa_g4 — inverse-vol blend (60d, monthly reset)",
        "blend": "invvol",
        "baa_mode": "baa_g4",
    },
    "hybrid_5050_g4": {
        "label": "HAA-tiponly x BAA baa_g4 — fixed 50/50, daily rebalanced",
        "blend": "5050",
        "baa_mode": "baa_g4",
    },
    "haa_tiponly_ref": {
        "label": "Reference: HAA haa_simple_daily_tiponly alone on the blend window",
        "blend": "haa_ref",
        "baa_mode": BAA_PRIMARY,
    },
    "baa_ref": {
        "label": "Reference: BAA baa_g4_t alone on the blend window",
        "blend": "baa_ref",
        "baa_mode": BAA_PRIMARY,
    },
}

MODES = {"HaaBaaHybrid": list(MODE_REGISTRY)}


def _load_haa_daily_module():
    spec = importlib.util.spec_from_file_location("sandbox_strategy_haa_daily", _HAA_DAILY_PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _run_baa(mode: str):
    """Run one BAA mode the way the runner runs it: PANEL_UNIVERSE
    subset of data/taa_prices.csv (weekday rows only), the Algo
    panel contract via prepare_panel, then algo.run(panel).
    Returns (B, X, daily returns) — decision weights, relatives,
    and the parent's own Convention-A returns."""
    import strategy_baa4 as baa

    algo = baa.BoldAssetAllocation.from_registry(mode)
    prices = pd.read_csv(_PRICES_PATH, index_col=0, parse_dates=True)
    prices = prices[prices.index.dayofweek < 5]
    cols = [c for c in prices.columns if c in set(algo.PANEL_UNIVERSE)]
    sub = prices[cols].dropna(axis=1, how="all")
    sub = algo.prepare_panel(sub)
    res = algo.run(sub)
    B = res.B
    X = res.X.reindex(B.index)
    rets = (B.shift(1) * (X - 1)).sum(axis=1)
    return B, X, rets


_LEGS = {}


def _legs():
    """Run the parents once and return their Convention-A (B, X)
    frames plus daily returns, restricted to the common window.

    HAA leg: sandbox_strategy_haa_daily.HaaDaily — its result B is
    EXECUTED weights, so the decision frame is rebuilt from the
    decided `holding` series (one-hot); (B.shift(1) * (X - 1))
    then reproduces its equity exactly (asserted in the tests).
    BAA legs: strategy_baa4.BoldAssetAllocation run through the
    runner's panel path (see _run_baa); its result B is already
    the decision frame.
    Common window: from the BAA legs' first DECISION date
    (2003-07-31, the first month-end signal; its weights earn the
    next session's return) through the last date both parents
    share — the same construction as the HAA x Altrev hybrid.
    """
    if "legs" in _LEGS:
        return _LEGS["legs"]

    haa_mod = _load_haa_daily_module()
    hres = haa_mod.HaaDaily.from_registry(HAA_MODE).run()
    B_h = pd.DataFrame(0.0, index=hres.B.index, columns=HAA_TICKERS)
    hold = hres.holding.reindex(hres.B.index)
    for t in HAA_TICKERS:
        B_h.loc[hold == t, t] = 1.0
    X_h = hres.X[HAA_TICKERS].reindex(B_h.index)
    r_h = hres.equity.pct_change()

    B_b, X_b, r_b = {}, {}, {}
    for mode in BAA_MODES:
        B_b[mode], X_b[mode], r_b[mode] = _run_baa(mode)

    idx = B_h.index
    for mode in BAA_MODES:
        idx = idx.intersection(B_b[mode].index)
    start = max(B_b[mode].index.min() for mode in BAA_MODES)
    end = min(r_b[mode].index.max() for mode in BAA_MODES)
    idx = idx[(idx >= start) & (idx <= end)]

    legs = {
        "idx": idx,
        "B_h": B_h.reindex(idx).fillna(0.0),
        "X_h": X_h.reindex(idx),
        "B_b": {m: B_b[m].reindex(idx).fillna(0.0) for m in BAA_MODES},
        "X_b": {m: X_b[m].reindex(idx) for m in BAA_MODES},
        "r_h": r_h.reindex(idx),
        "r_b": {m: r_b[m].reindex(idx) for m in BAA_MODES},
    }
    _LEGS["legs"] = legs
    return legs


def _invvol_weights(legs, baa_mode: str) -> pd.Series:
    """HAA blend weight per date: inverse-vol on trailing-60d parent
    daily returns, reset monthly. The weight for month m is computed
    from returns through the last common-window date of month m-1
    (causal — no same-month information). 0.5 during warmup."""
    idx = legs["idx"]
    r_h, r_b = legs["r_h"], legs["r_b"][baa_mode]
    last_of_month = pd.Series(idx).groupby(idx.to_period("M")).max()
    months = sorted(last_of_month.index)
    w_by_month = {}
    for i, m in enumerate(months):
        if i == 0:
            w_by_month[m] = 0.5
            continue
        pe = last_of_month.iloc[i - 1]
        vh = r_h.loc[:pe].tail(VOL_WINDOW).dropna()
        vb = r_b.loc[:pe].tail(VOL_WINDOW).dropna()
        if len(vh) < VOL_MIN_OBS or len(vb) < VOL_MIN_OBS:
            w_by_month[m] = 0.5
            continue
        sh, sb = float(vh.std()), float(vb.std())
        if sh <= 0 or sb <= 0:
            w_by_month[m] = 0.5
        else:
            w_by_month[m] = (1.0 / sh) / (1.0 / sh + 1.0 / sb)
    per = idx.to_period("M")
    return pd.Series([w_by_month[m] for m in per], index=idx, dtype=float)


def _blend_B(legs, kind: str, baa_mode: str):
    """Decision-weight frame over the union tickers for one mode."""
    idx = legs["idx"]
    B_h = legs["B_h"]
    B_b = legs["B_b"][baa_mode]
    B = pd.DataFrame(0.0, index=idx, columns=UNION_TICKERS)
    if kind == "haa_ref":
        B[HAA_TICKERS] = B_h[HAA_TICKERS]
    elif kind == "baa_ref":
        B[BAA_TICKERS] = B_b[BAA_TICKERS]
    elif kind == "5050":
        B[HAA_TICKERS] = 0.5 * B_h[HAA_TICKERS]
        B[BAA_TICKERS] = B[BAA_TICKERS] + 0.5 * B_b[BAA_TICKERS]
    elif kind == "invvol":
        w = _invvol_weights(legs, baa_mode)
        B[HAA_TICKERS] = B_h[HAA_TICKERS].mul(w, axis=0)
        B[BAA_TICKERS] = B[BAA_TICKERS] + B_b[BAA_TICKERS].mul(1.0 - w, axis=0)
    else:  # pragma: no cover
        raise ValueError(f"Unknown blend kind: {kind}")
    X = pd.DataFrame(index=idx, columns=UNION_TICKERS, dtype=float)
    X[HAA_TICKERS] = legs["X_h"][HAA_TICKERS]
    for t in BAA_TICKERS:
        if t not in HAA_TICKERS:
            X[t] = legs["X_b"][baa_mode][t]
    return B, X


def _returns_from_BX(B: pd.DataFrame, X: pd.DataFrame) -> pd.Series:
    """The runner's accounting: (B.shift(1) * (X - 1)).sum(axis=1)."""
    return (B.shift(1) * (X - 1)).sum(axis=1).dropna()


def _turnover(B: pd.DataFrame) -> float:
    """Annualized one-way decision-weight turnover:
    mean daily 0.5 * sum_i |B[t] - B[t-1]|, x 252. Drift-free
    convention (target weights, not drifted holdings)."""
    daily = 0.5 * B.diff().abs().sum(axis=1).iloc[1:]
    return float(daily.mean() * 252.0)


def _dd_episodes(equity: pd.Series, top: int = 3):
    """Top-n drawdown episodes: (peak, trough, depth, recovery)."""
    eq = equity.dropna()
    underwater = eq / eq.cummax() - 1.0
    episodes = []
    in_dd = False
    for date, val in underwater.items():
        if val < 0 and not in_dd:
            in_dd = True
            peak = eq.loc[:date].idxmax()
            trough, depth = date, val
        elif val < 0 and in_dd:
            if val < depth:
                trough, depth = date, val
        elif val >= 0 and in_dd:
            in_dd = False
            episodes.append((peak, trough, float(depth), date))
    if in_dd:
        episodes.append((peak, trough, float(depth), None))
    episodes.sort(key=lambda e: e[2])
    return episodes[:top]


class HaaBaaHybrid(Algo):
    """HAA-tiponly x BAA (baa_g4_t primary / baa_g4) hybrid
    (original research).

    SELF_LOADING: both parent systems load/run their own source panels;
    the runner panel is intentionally ignored. This is an original
    research hybrid, not a paper-defined HAA strategy. run() returns
    the blended decision weights and union price relatives so the
    standard runner accounting reproduces the blended daily returns.
    """

    SELF_LOADING = True

    def __init__(self, mode="hybrid_invvol", **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown haa-baa hybrid mode: {mode}")
        self.mode = mode
        self.cfg = MODE_REGISTRY[mode]

    @staticmethod
    def from_registry(mode, **kwargs):
        return HaaBaaHybrid(mode=mode, **kwargs)

    def prepare_panel(self, panel: pd.DataFrame) -> pd.DataFrame:
        # SELF_LOADING: parents load their own data; panel untouched.
        return panel

    def run(self, S=None, n_jobs=1, log_progress=True):
        legs = _legs()
        B, X = _blend_B(legs, self.cfg["blend"], self.cfg["baa_mode"])
        out = AlgoResult(X=X, B=B)
        rets = _returns_from_BX(B, X)
        out.mode = self.mode
        out.blend_returns = rets
        out.blend_equity = (1.0 + rets).cumprod()
        out.blend_turnover = _turnover(B)
        if self.cfg["blend"] == "invvol":
            out.blend_weights = _invvol_weights(legs, self.cfg["baa_mode"])
        return out


def run_mode(mode):
    return HaaBaaHybrid.from_registry(mode).run()


def _fmt(st):
    return (
        f"CAGR {st['CAGR'] * 100:6.2f}%  Vol {st['Vol'] * 100:5.2f}%  "
        f"Sharpe {st['Sharpe']:5.2f}  MaxDD {st['MaxDD'] * 100:6.2f}%"
    )


def main():
    legs = _legs()
    idx = legs["idx"]
    print("=" * 78)
    print("HAA-TIPONLY x BAA (baa_g4_t primary / baa_g4) HYBRID — original research")
    print(f"Common window: {idx.min().date()} -> {idx.max().date()} ({len(idx)} sessions)")
    print("=" * 78)
    results = {}
    for mode in MODE_REGISTRY:
        res = run_mode(mode)
        results[mode] = res
        st = perf_stats(res.blend_equity)
        print(f"\n--- {mode} — {MODE_REGISTRY[mode]['label']} ---")
        print("  full window:  " + _fmt(st))
        sub = res.blend_equity.loc["2020-01-01":]
        sub = sub / sub.iloc[0]
        print("  post-2020:    " + _fmt(perf_stats(sub)))
        print(f"  turnover (decision-weight, one-way): {res.blend_turnover:.2f}x/yr")
    for bm in BAA_MODES:
        mb = (1 + legs["r_b"][bm]).groupby(idx.to_period("M")).prod() - 1
        mh = (1 + legs["r_h"]).groupby(idx.to_period("M")).prod() - 1
        print(f"\nParent monthly-return correlation HAA vs {bm} (built window): {float(mh.corr(mb)):.3f}")
        stb = perf_stats((1 + legs["r_b"][bm].dropna()).cumprod())
        print(f"{bm} alone on the built window: " + _fmt(stb))
    print("\nhybrid_invvol (baa_g4_t primary) worst drawdown episodes:")
    for peak, trough, depth, rec in _dd_episodes(results["hybrid_invvol"].blend_equity):
        print(
            f"  peak {peak.date()}  trough {trough.date()}  depth {depth * 100:.2f}%  "
            f"recovered {rec.date() if rec is not None else 'not by window end'}"
        )
    w = results["hybrid_invvol"].blend_weights
    print(f"\ninvvol HAA weight (primary): mean {w.mean():.2f}  min {w.min():.2f}  max {w.max():.2f}")


if __name__ == "__main__":
    main()
