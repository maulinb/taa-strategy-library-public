#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Status: ORIGINAL RESEARCH — our own combination, no external claim.
    Neither parent paper proposes this hybrid; there is no published
    figure for the blend itself. The construction was specified by the
    hybrid/canary screen of 2026-11-24 (Maulin's question: can the
    library's low-CAGR / high-Sharpe shelf serve in a hybrid or as a
    canary?), which pre-registered the two blend forms and their pass
    bars BEFORE grading. Screen report:
    goals/full-strategy-library-run-and-ranked-results/hidden_files/
    hybrid_canary_screen_2026-11-24.md (workspace, not in the repo).
    Build report: hidden_files/haa_altrev_hybrid_build_2026-11-24.md.
    Sandbox original:
    research/sandbox/sandbox_strategy_haa_altrev_hybrid.py (kept as
    the research record; the HAA leg there loads the sandbox HAA-daily
    original — this root file repoints it at strategy_haa3.py, see
    below).
  - Parent 1 (the anchor): HAA-Simple SPY, TIP-only daily canary —
    Keller & Keuning (2023) HAA-Simple as varied by Maulin
    (2026-11-20): the TIP canary (VIPSX 13612U momentum) is evaluated
    DAILY and traded intramonth; the VFINX momentum leg and the
    defensive pick (best-momentum of VFISX/VFITX, else VFISX) stay
    month-end. Mode haa_simple_daily_tiponly of strategy_haa3.py
    (promoted by PR #260). Parent standalone figures
    (attempt-37 runner, 2001-06-29 -> 2026-11-20): 12.45% CAGR /
    1.12 Sharpe / -20.50% MaxDD.
  - Parent 2 (the diversifier): Niche Alternative-ETF Reversal,
    David Belobrad (Quantpedia, Feb 2026), mode comb_n5_bil of
    strategy_altrev.py — long the 4 niche ETFs (DBMF, MNA, PBP,
    WTMF) at their 5-day lows, short at their 5-day highs, 1-day
    hold, equal weight across active positions, shorts charged BIL
    as financing, and (the _bil twin, Nov 20 2026 cash-leg fix)
    uninvested capital earns BIL. Parent standalone figures
    (attempt-37 runner, 2007-12-26 -> 2026-10-27): 20.41% CAGR /
    2.06 Sharpe / -20.03% MaxDD.
  - What was implemented: the two parents are RUN (never pasted
    numbers) and combined at the DECISION-WEIGHT level over the
    union ticker set {VFINX, VFISX, VFITX, DBMF, MNA, PBP, WTMF,
    BIL}: B_blend[t] = w_h(t) * B_haa[t] + w_a(t) * B_altrev[t],
    with X the union price relatives, so the runner's Convention-A
    accounting (B.shift(1) * (X - 1)) reproduces the blended daily
    returns exactly (verified to 0.0 in the build).
    Modes (each its own registry row):
      hybrid_invvol   — w from trailing-60-trading-day volatility
                        of each parent's daily returns, inverse-vol
                        weights, reset monthly (weight for month m
                        uses returns through the last trading day of
                        month m-1; 0.5 until 30 observations exist).
      hybrid_5050     — w_h = w_a = 0.5 fixed, daily rebalanced
                        (the blend B is re-struck every day).
      haa_tiponly_ref — parent 1 alone, re-based on the identical
                        blend window (self-grading reference).
      altrev_ref      — parent 2 alone, same window.
  - HAA-leg repoint (promotion, Nov 24 2026): the sandbox build
    loaded the HAA leg from
    research/sandbox/sandbox_strategy_haa_daily.py (its checkout
    predated PR #260). This root file loads it from
    strategy_haa3.py's haa_simple_daily_tiponly mode instead and
    uses its DECISION weights directly (the root class returns
    Convention-A B; the sandbox original returned executed B, so
    the build rebuilt decisions from its holding series). The
    repoint reproduces the build-report figures EXACTLY (runner
    trial on this branch; see the PR body) — no tuning was applied
    to force the match. The Altrev leg likewise uses the native
    comb_n5_bil mode on main now (the sandbox reconstructed the
    _bil adjustment by hand because its checkout predated the
    twins); the native mode applies the identical adjustment.
  - Window-end limitation (KNOWN, not a silent gap): the blend
    window ends 2026-10-27 because the Altrev daily caches end
    there, although the HAA leg alone runs to the latest panel
    close. The window extends automatically when the Altrev
    caches refresh; figures quoted here are for the window as
    built, 2007-12-26 -> 2026-10-27.
  - Built figures (window 2007-12-26 -> 2026-10-27):
    hybrid_invvol 15.84% / 2.25 / -11.54%; hybrid_5050 17.02% /
    2.18 / -12.09%; haa_tiponly_ref 13.12% / 1.14 / -20.50%;
    altrev_ref 20.41% / 2.06 / -20.03%. Screen figures and the
    attribution of every difference are in the build report
    (headline: 50/50 reproduces to 0.04pp CAGR; invvol lands
    0.12pp lower — the screen mixed saved curves in return space,
    while the build applies the weight schedule at decision dates
    in B/X space, and the HAA leg itself re-measures -0.06pp on
    the build panel).

ALGORITHM INTUITION:
  The two parents make opposite bets. HAA-tiponly is a trend/
  canary system: long equities while TIP momentum is healthy, in
  bonds/cash when it is not — its returns arrive in long trending
  stretches and its worst days are whipsaws. Altrev is a 1-day
  mean-reversion system on niche alternative ETFs: it earns small
  amounts very often, is market-neutral-ish day to day, and its
  correlation to HAA's monthly returns is ~0 (-0.01 in the screen,
  -0.005 as built). Blending them is a pure diversification bet:
  neither leg's bad days are the other's bad days, so the blend's
  volatility (7-8%) is far below either parent's (10-11.5%) while
  the return stays between the parents' — Sharpe roughly doubles
  vs the HAA anchor. The inverse-vol form leans toward whichever
  leg has been calmer (mean HAA weight ~0.44 as built); the 50/50
  form keeps more of Altrev's higher CAGR.

WHEN IT WORKS:
  Choppy, range-bound, or crisis-recovery markets where HAA's
  canary whipsaws (2011, 2015-16, 2020) — Altrev's daily reversal
  income is steadiest exactly when trends are not, and the blend's
  worst drawdown (-11.5%) is roughly half of either parent's
  (-20%). Also any regime where the two return streams stay
  uncorrelated: the Sharpe gain is a correlation effect, not a
  return effect.

WHEN IT DOESN'T:
  A strong one-way equity trend with calm reversals: the blend
  dilutes HAA's trend capture and Altrev has little to harvest —
  expect the blend to trail the better parent by construction
  (it can never beat both). A correlation regime change (both
  legs stressed by the same liquidity event — niche-ETF reversals
  and equity canaries can fail together in a true liquidity
  crisis) removes the only edge the blend has. The inverse-vol
  form additionally lags at turning points: it up-weights the leg
  that WAS calm, monthly, so it is always one month behind a
  vol regime change.

PAPER-UNIQUE ITEMS:
  - None from a paper — the hybrid is ours. The parents' unique
    items stay theirs: HAA's 13612U TIP canary scored-not-held and
    best-momentum defensive leg (with the daily-canary split being
    Maulin's variant); Altrev's 5-day high/low reversal on the
    DBMF/MNA/PBP/WTMF basket with BIL-charged shorts and BIL-earning
    idle cash (the standing cash-leg principle: a cash leg earns
    the 3-month Treasury rate).
  - Blend-unique choices (ours, labeled): trailing-60d inverse-vol
    with monthly reset and a 30-observation warmup at 50/50; daily
    rebalancing of the 50/50 form (a live implementation would
    likely rebalance on a schedule and pay less turnover — the
    daily form is the screen's pre-registered shape, kept so the
    build grades the screen, not a new idea).

DRAWDOWN ANATOMY:
  (Observed for hybrid_invvol on the built window
  2007-12-27 -> 2026-10-27, from main(); both blend forms share
  the same -11.54% maximum.)
  - Episode 1 (the maximum): peak 2020-01-17, trough 2020-03-12,
    -11.54%, recovered 2020-08-07. The COVID crash: HAA's daily
    canary exited intramonth (its standalone MaxDD on this window
    is the same -20.50% episode) and Altrev's reversal book lost
    into the one-way fall — the legs fell together for five
    weeks, then the recovery was shared. Mechanism: a fast
    common shock overwhelms the correlation edge; the blend
    halves the depth (-11.54% vs -20.50% / -20.03% standalone)
    but cannot dodge it.
  - Episode 2: peak 2011-07-25, trough 2011-08-08, -10.33%,
    recovered 2011-12-07. The debt-ceiling / euro-crisis break:
    ten trading days down, four months to recover — HAA whipsaw
    territory, muted at half weight.
  - Episode 3: peak 2008-10-02, trough 2008-10-10, -8.29%,
    recovered 2008-10-22. The GFC's worst fortnight costs the
    blend less than half of either parent's standalone worst —
    HAA was defensive and Altrev kept earning through it.
    Lesson: the diversification is strongest in the slow crash
    and weakest in the fast one (episode 1).

WHERE TO FIND RESULTS:
  - Screen (the pre-registered test this build implements):
    goals/full-strategy-library-run-and-ranked-results/hidden_files/
    hybrid_canary_screen_2026-11-24.md (workspace).
  - Build report with full grading tables:
    goals/full-strategy-library-run-and-ranked-results/hidden_files/
    haa_altrev_hybrid_build_2026-11-24.md (workspace).
  - Spec: docs/specs/strategy_haa_altrev_hybrid.md.
  - Sandbox original (research record, kept):
    research/sandbox/sandbox_strategy_haa_altrev_hybrid.py.
  - Parents: strategy_haa3.py (haa_simple_daily_tiponly) and
    strategy_altrev.py (comb_n5_bil); attempt-37 ranking rows in
    ts-spaces/taa-strategy-library/assets/library_ranking.json.
  - Full library run: attempt 38 (pending at promotion; runner
    trial on the promotion branch reproduced the build-report
    figures — see the PR body).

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

import os
import sys

import numpy as np
import pandas as pd

_REPO = os.path.dirname(os.path.abspath(__file__))  # root file: __file__ is at the repo root
if _REPO not in sys.path:
    sys.path.insert(0, _REPO)

from algo import Algo  # noqa: E402
from result import AlgoResult  # noqa: E402
from taa_common.metrics import perf_stats  # noqa: E402

# Declare-then-use (AGENT_PROCEDURES §4.2): the files this strategy
# self-loads. csv-only (no "yahoo" key) like strategy_altrev:
# SELF_LOADING strategies are exempt from the declaration
# requirement, and the csv-only form keeps runner ticker discovery
# on the SPY placeholder instead of pulling tickers into the shared
# panel (the strategy ignores the runner panel entirely).
DATA_SOURCES = {
    "csv": [
        "taa_prices.csv",
        "DBMF_daily.csv",
        "MNA_daily.csv",
        "PBP_daily.csv",
        "WTMF_daily.csv",
        "BIL_daily.csv",
    ],
}

HAA_MODE = "haa_simple_daily_tiponly"
ALTREV_MODE = "comb_n5_bil"

HAA_TICKERS = ["VFINX", "VFISX", "VFITX"]  # VIPSX is scored, never held
HAA_PANEL_TICKERS = HAA_TICKERS + ["VIPSX"]
ALTREV_TICKERS = ["DBMF", "MNA", "PBP", "WTMF", "BIL"]
UNION_TICKERS = HAA_TICKERS + ALTREV_TICKERS

VOL_WINDOW = 60  # trailing trading days for the inverse-vol weights
VOL_MIN_OBS = 30  # observations required before leaving the 50/50 warmup

MODE_REGISTRY = {
    "hybrid_invvol": {
        "label": "HAA-tiponly x Altrev comb_n5_bil — inverse-vol blend (60d, monthly reset)",
        "blend": "invvol",
    },
    "hybrid_5050": {
        "label": "HAA-tiponly x Altrev comb_n5_bil — fixed 50/50, daily rebalanced",
        "blend": "5050",
    },
    "haa_tiponly_ref": {
        "label": "Reference: HAA haa_simple_daily_tiponly alone on the blend window",
        "blend": "haa_ref",
    },
    "altrev_ref": {
        "label": "Reference: Altrev comb_n5_bil alone on the blend window",
        "blend": "altrev_ref",
    },
}

MODES = {"HaaAltrevHybrid": list(MODE_REGISTRY)}


def _load_haa_panel() -> pd.DataFrame:
    """HAA panel from data/taa_prices.csv, cleaned exactly as the
    sandbox original did (drop all-NaN holiday rows, forward-fill,
    drop any row where a required ticker is still NaN) — but NOT
    truncated at the sandbox's LAST_CLOSE 2026-11-19: the panel now
    carries settled closes through 2026-11-23, and decisions inside
    the blend window (which ends 2026-10-27) cannot depend on
    post-window data. The runner's prepare_panel cleaning
    (AGENTS.md all-NaN holiday-row trap) is mirrored here because
    this SELF_LOADING strategy ignores the runner panel."""
    px = pd.read_csv(
        os.path.join(_REPO, "data", "taa_prices.csv"),
        index_col=0,
        parse_dates=True,
    ).sort_index()
    px = px[HAA_PANEL_TICKERS]
    px = px.dropna(how="all").ffill()
    # Drop any row where a required ticker is still NaN (leading rows
    # before a ticker's inception — VIPSX starts 2000-06-29), exactly
    # as the sandbox original's .replace(0, np.nan).dropna() did.
    px = px.replace(0, np.nan).dropna()
    return px


_LEGS = {}


def _legs():
    """Run both parents once and return their Convention-A (B, X)
    frames plus daily returns, restricted to the common window.

    HAA leg: strategy_haa3.HybridAssetAllocation, mode
    haa_simple_daily_tiponly (PR #260). Its run() returns an
    AlgoResult whose B is already the DECISION frame (Convention A),
    so it is used directly — no holding rebuild (the sandbox
    original returned executed B and rebuilt decisions from its
    holding series). The panel is self-loaded (see _load_haa_panel)
    because the runner hands SELF_LOADING strategies only an SPY
    placeholder panel.
    Altrev leg: strategy_altrev._mode_frames("comb_n5_bil") — the
    native _bil twin on main, which already carries the documented
    adjustment W[BIL] += 1 - sum(|W[TICKERS]|); no manual adjustment
    here (applying it again would double-count idle cash). The
    decision frame replicates AltrevAlgo.run exactly as the sandbox
    did.
    """
    if "legs" in _LEGS:
        return _LEGS["legs"]

    import strategy_altrev as alt  # noqa: E402
    import strategy_haa3 as haa3  # noqa: E402

    hres = haa3.HybridAssetAllocation.from_registry(HAA_MODE).run(_load_haa_panel())
    B_h = hres.B.reindex(columns=HAA_TICKERS).fillna(0.0)
    X_h = hres.X[HAA_TICKERS].reindex(B_h.index)
    r_h = hres.equity.pct_change()

    W, X_a_full = alt._mode_frames(ALTREV_MODE)
    W = W.copy()
    r_a = (W * (X_a_full - 1)).sum(axis=1).fillna(0.0)
    r_a = r_a.loc[r_a.index >= pd.Timestamp(alt.ARTICLE_START)]
    B_a = W.shift(-1)
    B_a.iloc[-1] = W.iloc[-1]
    nxt = B_a.index.to_series().shift(-1)
    B_a.loc[nxt < pd.Timestamp(alt.ARTICLE_START)] = 0.0
    # Keep the decision row that earns the first return day, and after.
    _pos = B_a.index.searchsorted(r_a.index.min())
    B_a = B_a.iloc[max(0, _pos - 1) :]
    X_a = X_a_full.reindex(B_a.index)

    # Common window: from the Altrev leg's first DECISION date (the
    # day before its first return, 2007-12-26) so the blend earns
    # the first Altrev return inside the frame, Convention-A style.
    idx = B_h.index.intersection(B_a.index)
    idx = idx[(idx >= B_a.index.min()) & (idx <= r_a.index.max())]
    legs = {
        "idx": idx,
        "B_h": B_h.reindex(idx).fillna(0.0),
        "X_h": X_h.reindex(idx),
        "B_a": B_a.reindex(idx).fillna(0.0),
        "X_a": X_a.reindex(idx),
        "r_h": r_h.reindex(idx),
        "r_a": r_a.reindex(idx),
    }
    _LEGS["legs"] = legs
    return legs


def _invvol_weights(legs) -> pd.Series:
    """HAA blend weight per date: inverse-vol on trailing-60d parent
    daily returns, reset monthly. The weight for month m is computed
    from returns through the last common-window date of month m-1
    (causal — no same-month information). 0.5 during warmup."""
    idx = legs["idx"]
    r_h, r_a = legs["r_h"], legs["r_a"]
    last_of_month = pd.Series(idx).groupby(idx.to_period("M")).max()
    months = sorted(last_of_month.index)
    w_by_month = {}
    for i, m in enumerate(months):
        if i == 0:
            w_by_month[m] = 0.5
            continue
        pe = last_of_month.iloc[i - 1]
        vh = r_h.loc[:pe].tail(VOL_WINDOW).dropna()
        va = r_a.loc[:pe].tail(VOL_WINDOW).dropna()
        if len(vh) < VOL_MIN_OBS or len(va) < VOL_MIN_OBS:
            w_by_month[m] = 0.5
            continue
        sh, sa = float(vh.std()), float(va.std())
        if sh <= 0 or sa <= 0:
            w_by_month[m] = 0.5
        else:
            w_by_month[m] = (1.0 / sh) / (1.0 / sh + 1.0 / sa)
    per = idx.to_period("M")
    return pd.Series([w_by_month[m] for m in per], index=idx, dtype=float)


def _blend_B(legs, kind: str):
    """Decision-weight frame over the union tickers for one mode."""
    idx = legs["idx"]
    B = pd.DataFrame(0.0, index=idx, columns=UNION_TICKERS)
    if kind == "haa_ref":
        B[HAA_TICKERS] = legs["B_h"][HAA_TICKERS]
    elif kind == "altrev_ref":
        B[ALTREV_TICKERS] = legs["B_a"][ALTREV_TICKERS]
    elif kind == "5050":
        B[HAA_TICKERS] = 0.5 * legs["B_h"][HAA_TICKERS]
        B[ALTREV_TICKERS] = 0.5 * legs["B_a"][ALTREV_TICKERS]
    elif kind == "invvol":
        w = _invvol_weights(legs)
        B[HAA_TICKERS] = legs["B_h"][HAA_TICKERS].mul(w, axis=0)
        B[ALTREV_TICKERS] = legs["B_a"][ALTREV_TICKERS].mul(1.0 - w, axis=0)
    else:  # pragma: no cover
        raise ValueError(f"Unknown blend kind: {kind}")
    X = pd.DataFrame(index=idx, columns=UNION_TICKERS, dtype=float)
    X[HAA_TICKERS] = legs["X_h"][HAA_TICKERS]
    X[ALTREV_TICKERS] = legs["X_a"][ALTREV_TICKERS]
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


class HaaAltrevHybrid(Algo):
    """HAA-tiponly x Altrev comb_n5_bil hybrid (original research).

    SELF_LOADING: the strategy runs its two parents (each loads its
    own data) and ignores the runner panel, exactly as Altrev does.
    run() returns an AlgoResult whose B/X are the blended decision
    weights and union price relatives, so the runner's
    _portfolio_returns reproduces the blend's daily returns.
    """

    SELF_LOADING = True

    def __init__(self, mode="hybrid_invvol", **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown haa-altrev hybrid mode: {mode}")
        self.mode = mode
        self.cfg = MODE_REGISTRY[mode]

    @staticmethod
    def from_registry(mode, **kwargs):
        return HaaAltrevHybrid(mode=mode, **kwargs)

    def prepare_panel(self, panel: pd.DataFrame) -> pd.DataFrame:
        # SELF_LOADING: parents load their own data; panel untouched.
        return panel

    def run(self, S=None, n_jobs=1, log_progress=True):
        legs = _legs()
        B, X = _blend_B(legs, self.cfg["blend"])
        out = AlgoResult(X=X, B=B)
        rets = _returns_from_BX(B, X)
        out.mode = self.mode
        out.blend_returns = rets
        out.blend_equity = (1.0 + rets).cumprod()
        out.blend_turnover = _turnover(B)
        if self.cfg["blend"] == "invvol":
            out.blend_weights = _invvol_weights(legs)
        return out


def run_mode(mode):
    return HaaAltrevHybrid.from_registry(mode).run()


def _fmt(st):
    return (
        f"CAGR {st['CAGR'] * 100:6.2f}%  Vol {st['Vol'] * 100:5.2f}%  "
        f"Sharpe {st['Sharpe']:5.2f}  MaxDD {st['MaxDD'] * 100:6.2f}%"
    )


def main():
    legs = _legs()
    idx = legs["idx"]
    print("=" * 78)
    print("HAA-TIPONLY x ALTREV comb_n5_bil HYBRID — original research")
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
    mh = (1 + legs["r_h"]).groupby(idx.to_period("M")).prod() - 1
    ma = (1 + legs["r_a"]).groupby(idx.to_period("M")).prod() - 1
    print(f"\nParent monthly-return correlation on the built window: {float(mh.corr(ma)):.3f}")
    print("\nhybrid_invvol worst drawdown episodes:")
    for peak, trough, depth, rec in _dd_episodes(results["hybrid_invvol"].blend_equity):
        print(
            f"  peak {peak.date()}  trough {trough.date()}  depth {depth * 100:.2f}%  "
            f"recovered {rec.date() if rec is not None else 'not by window end'}"
        )
    w = results["hybrid_invvol"].blend_weights
    print(f"\ninvvol HAA weight: mean {w.mean():.2f}  min {w.min():.2f}  max {w.max():.2f}")


if __name__ == "__main__":
    main()
