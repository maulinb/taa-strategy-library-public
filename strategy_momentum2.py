#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AlgoEdge "Momentum 2.0" — residual industry momentum + volatility scaling.

SOURCE:
  - Ayrat Murtazin, AlgoEdge Insights, "Momentum 2.0: Two Fixes for
    the Oldest Strategy in Quant", published Oct 19, 2026, updated
    Nov 12, 2026:
    https://algoedgeinsights.beehiiv.com/p/momentum-2-0-two-fixes-for-the-oldest-strategy-in-quant
    (read in full by the Nov 17, 2026 daily research sweep).
    Page copy + full-page PDF saved at promotion:
    docs/literature/web/algoedge-momentum2/ (source.md,
    paper-page.md, paper-page.pdf).
  - Replication status: VALIDATED — the rule as implemented here
    reproduces the article's published table to within 0.2pp on
    every metric (see WHERE TO FIND RESULTS). The article's free
    text prints the signal code with shift(2); the numbers prove
    the notebook engine indexes the formation window to the
    HOLDING month (see D1), which is what this file implements.
  - Fix 1 (residual momentum) follows Blitz, Huij & Martens
    (2011); Fix 2 (volatility scaling) follows Barroso &
    Santa-Clara (2015). Both are combined and tested on
    industries here, which the article notes retail investors
    can trade through sector/industry ETFs.
  - What was implemented (monthly, month-end signals, T+1):
      Kenneth French 49 US industry portfolios, value-weighted.
      At each month-end, rank all 49 industries by their
      momentum score over the formation window; long the top 10,
      short the bottom 10, equal-weight within each leg, $1 long
      / $1 short (gross 2.0). Four modes (see
      MOMENTUM2_MODE_REGISTRY): classic (total-return 12-1),
      residual-only (Fix 1), volscale-only (Fix 2), mom2 (both
      fixes). Costs 0.1% per unit of turnover, charged on every
      rebalance.
  - Deviations:
    (D1) FORMATION INDEXING: the article's text says "signal
    window: months t-12 to t-2" and prints
    `Z.rolling(11).sum().shift(2)`. Read literally in
    decision-month indexing that is a 12-2 formation (two
    skipped months) and does NOT reproduce the article's
    numbers (classic 7.98%/0.53/-47.16%, mom2 8.93%/0.66/
    -24.54%). The article's t is the HOLDING month: a
    formation of t-12..t-2 relative to the holding month is
    t-11..t-1 relative to the decision month, i.e.
    rolling(11).sum().shift(1) — the standard 12-1 skip-one
    convention (same double-skip trap the Oct 22 indmomrm
    recalibration fixed). With shift(1) every published
    number reproduces (see validation table). This file
    implements shift(1); the choice is validated, not assumed.
    (D2) UNIVERSE: 49 industries as published. The repo's
    committed panel is the 48-industry file (Comps unsplit);
    the 49-industry panel (Comps split into Hardw/Softw) is
    data/french_49_industry_vw_monthly.parquet (French site,
    202609 CRSP vintage, value-weighted monthly, decimals,
    sentinels as NaN), loaded via ensure_cache and built by
    data/pull_french_49_monthly.py — the builder reproduces
    the sandbox-validated file bit-for-bit (verified at
    promotion, max abs diff 0.0 on all 56,079 shared cells).
    On the 48 panel the same engine gives mom2 9.60%/0.70/
    -28.56% and classic 6.40%/0.42/-56.01% — directionally
    the same, MaxDD ~4.6pp worse. Do NOT silently fall back
    to the 48 panel.
    (D3) LEG SIZING: the article never states the gross
    explicitly; "$1 long / $1 short" (legs +-1.0, gross 2.0)
    is the convention that reproduces the published vols
    (classic 15.87% vs published 15.9%; gross 1.0 gives
    7.35%). All metrics below are on that convention.
    (D4) COSTS: turnover = sum |w_t - w_{t-1}| over the 49
    industries on the HELD weights (including vol-scale
    changes); cost = 0.1% x turnover, charged in the holding
    month. Mean turnover 0.88 (classic) / 1.14 (mom2) units
    per month. Gross-of-costs mom2 is 10.28%/0.75/-23.43%.
    (D5) MARKET EXCESS: French Mkt-RF from
    data/french_ff5_monthly.parquet (through Aug 2026),
    which bounds the validation window at Aug 2026 even
    though the industry panel runs to Sep 2026.
  - Validation (PUBLISHED, Aug 1968-Aug 2026, after costs):
      classic 7.1%/15.9%/0.44/-56%; residual-only 8.0%/13.2%/
      0.60/-38%; volscale-only 8.4%/14.0%/0.60/-38%; mom2
      10.1%/13.6%/0.74/-24%. 2009 Mar-Dec: classic -45%,
      residual -24%, volscale -20%, both fixes -12%.
      Subperiod Sharpes, mom2 vs classic: 2000-26 0.53 vs
      0.19; 2010-26 0.57 vs 0.38; last decade 0.42 vs 0.18.
  - Validation (OURS, same window, same costs, gross $1/$1):
      classic 7.05%/15.87%/0.44/-56.15%; residual-only 7.97%/
      13.23%/0.60/-37.68%; volscale-only 8.23%/13.97%/0.59/
      -37.67%; mom2 9.91%/13.58%/0.73/-23.97%. 2009 Mar-Dec:
      classic -44.62%, residual -24.16%, volscale -19.97%,
      mom2 -12.10%. April 2009 classic -35.83% (article:
      -36% in a single month). Subperiod Sharpes, mom2 vs
      classic: 2000-26 0.52 vs 0.19; 2010-26 0.56 vs 0.38;
      2016-26 0.41 vs 0.18. $1 -> $182.33 (mom2) vs $27.98
      (classic). Current holdings (held Aug 2026, decided end
      of Jul 2026) match the article's Aug-2026 list 10/10
      on BOTH legs (longs Soda/Drugs/Steel/Mach/ElcEq/Gold/
      Mines/Hardw/Chips/LabEq; shorts Food/Fun/Clths/MedEq/
      Telcm/PerSv/BusSv/Softw/Rtail/Fin).
    VERDICT: VALIDATED — every published figure reproduces
    within 0.2pp / 0.01 Sharpe, including the 2009 replay,
    the subperiod Sharpes, and the current holdings.
  - RUNNER ENCODING: the library runner recomputes returns
    from B/X with no per-month cost term, so returning the
    real B/X would print GROSS numbers in the runner —
    hiding the 0.1%-per-unit-turnover cost the validation
    targets are net of. run() therefore returns a synthetic
    single-column B/X (B = 1.0 on "MOMENTUM2", X = 1 + net
    monthly return, with a leading flat row at the month-end
    before the first holding month so the runner's B.shift(1)
    reproduces the standalone net equity exactly; trinitypub
    / etfrot / prometheustrend precedent). The real per-name
    decision-date-aligned weights are in res.weights and the
    held (vol-scaled) weights in res.weights_held; runner tax
    stats for these modes are computed on the synthetic B and
    are not meaningful — disclosed in the spec.

ALGORITHM INTUITION:
  Classic momentum crashes because it cannot tell an
  industry's own story from the market's mood: after a long
  bull market the winners are just high-beta industries that
  rode the market up, and after a bear market the losers are
  high-beta industries that fell with it — so momentum ends
  up short the most market-sensitive names exactly when the
  market snaps back (Apr 2009: -36% in one month). Fix 1
  strips the market out first: rank industries on their
  residual return (what is left after removing beta x market)
  divided by the residual's own volatility, so a steady calm
  climb ranks as highly as a wild one. Fix 2 sizes the whole
  book by trailing realized vol (12% target, capped at 2x),
  so the strategy steps back before crashes, which happen in
  turbulent markets. Each fix alone lifts Sharpe 0.44 -> 0.60;
  together they reach 0.73 and cut the worst drawdown from
  -56% to -24%. The bet is that industry-specific news
  diffuses slowly (residual momentum persists) and that
  momentum risk is predictable from its own recent vol.

WHEN IT WORKS:
  Every decade in the 58-year window: mom2 Sharpe beats
  classic in 2000-26 (0.52 vs 0.19), 2010-26 (0.56 vs 0.38)
  and 2016-26 (0.41 vs 0.18). The fixes earn their keep in
  rebounds after bear markets: Mar-Dec 2009 classic -44.62%
  vs mom2 -12.10%. The article's robustness check (5/7/10/15
  industries per side, three lookbacks, 24/36/60-month
  betas) found a positive Sharpe in every combination and
  every period. $1 -> $182.33 over Aug 1968-Aug 2026 vs
  $27.98 for classic.

WHEN IT DOESN'T:
  The recent decade is weaker for every version (mom2 Sharpe
  0.41, t-stat 1.4 per the article — not proven on its own
  over that short window). Momentum 2.0 is still a momentum
  strategy: its worst months are momentum-crash months
  (Oct 1978 -12.77%, Dec 2010 -12.18%, Jan 1985 -11.58%,
  Apr 2009 -11.05%). The 2010s drawdown (peak Jun 2008 ->
  trough Jan 2011, -23.80%) shows the vol scaler cannot
  fully dodge a regime where the signal itself is wrong for
  years. Costs are the real risk: at 0.2% per unit of
  turnover Sharpe falls to ~0.65 and at 0.5% to ~0.38
  (article's sensitivity); cheap execution matters more
  than any parameter. And the universe is index portfolios,
  not ETFs — real ETFs do not map one-to-one onto the 49
  industries and shorting them costs a borrow fee, so the
  0.1% cost is optimistic for thin names.

PAPER-UNIQUE ITEMS:
  - Universe: French 49 industry portfolios, value-weighted
    (NOT the repo's 48 — see D2). 49 = 48 with Comps split
    into Hardw (hardware) and Softw (software).
  - Positions: long top 10 / short bottom 10, equal-weight
    within each leg, $1 long / $1 short (legs +-1.0,
    gross 2.0), rebalanced monthly.
  - Formation (relative to the HOLDING month h): months
    h-12..h-2 (11 months, skip the most recent month).
    In decision-month indexing: rolling(11).sum().shift(1).
  - Beta: cov(r_i, m)/var(m) over trailing 36 months,
    min_periods 24, shifted 1 (uses data through the
    decision month); residual = r_i - beta * m.
  - Residual score: sum of residuals over the formation
    window divided by the trailing-36-month std of the
    residual (min_periods 24), both shifted to the decision
    month. Classic score: same formation sum on total excess
    returns, no vol division.
  - Vol scaling: exposure = min(2, 12% / trailing-12-month
    realized vol of the UNSCALED strategy excess returns,
    annualized), decided at the month-end before the holding
    month. No scaling on the classic/residual-only modes.
  - Costs: 0.1% per unit of turnover (sum |dw| on held
    weights), charged in the holding month.
  - No market-neutrality constraint, no stop loss, no
    lookback/parameter search in this build (the article's
    robustness grid is reported, not re-run).

DRAWDOWN ANATOMY (OURS — mom2, Aug 1968-Aug 2026, after costs):
  - Worst: peak 1982-07 -> trough 1985-01, -23.97%,
    recovered 1986-06. Mechanism: a grinding early-80s
    drawdown (worst month Jan 1985 -11.58%), not a single
    crash — residual momentum kept picking the wrong
    industries through the Volcker disinflation while the
    vol scaler stayed near full size in a low-vol grind.
    Lesson: vol scaling protects against crashes, not
    against a slow signal decay.
  - Second: peak 2008-06 -> trough 2011-01, -23.80%,
    recovered 2012-07. Mechanism: the GFC momentum crash
    and its long tail — Apr 2009 -11.05% is the fourth
    worst month; the residual fix cut the Mar-Dec 2009 loss
    to -12.10% (vs classic -44.62%) but the strategy still
    spent 2009-2010 digging out. Lesson: the fixes blunt
    the crash; they do not erase it.
  - Third: peak 2016-01 -> trough 2017-12, -19.10%,
    recovered 2018-08. Mechanism: a two-year sideways grind
    with no clean industry trends; momentum bled slowly.
    Lesson: in trendless regimes the strategy pays turnover
    costs for no edge.
  - Common thread (observed): the worst episodes are
    grinding, multi-year affairs, not single-month air
    pockets — the vol scaler caps the single-month damage
    (worst month -12.77% vs classic's -35.83% in Apr 2009)
    but cannot manufacture trends that are not there.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv — one row per
    mode (mom2_classic / mom2_resid / mom2_volscale / mom2),
    status "validated"; rendered in
    docs/PAPER_ALGORITHM_MAP.md.
  - Spec: docs/specs/strategy_momentum2.md.
  - Literature: docs/literature/web/algoedge-momentum2/
    (source.md + paper-page.md + paper-page.pdf).
  - Strategy-specific: run `python3 strategy_momentum2.py`
    (per-mode validation table vs published, 2009 replay,
    subperiod Sharpes, drawdown episodes, current holdings).
  - OURS vs PUBLISHED (Aug 1968-Aug 2026, after 0.1% costs):
    classic ours 7.05%/15.87%/0.44/-56.15% vs pub 7.1%/
    15.9%/0.44/-56%; residual-only ours 7.97%/13.23%/0.60/
    -37.68% vs pub 8.0%/13.2%/0.60/-38%; volscale-only ours
    8.23%/13.97%/0.59/-37.67% vs pub 8.4%/14.0%/0.60/-38%;
    mom2 ours 9.91%/13.58%/0.73/-23.97% vs pub 10.1%/13.6%/
    0.74/-24%. 2009 Mar-Dec: ours classic -44.62% / mom2
    -12.10% vs pub -45% / -12%. Subperiod mom2 Sharpes:
    ours 0.52/0.56/0.41 (2000-26/2010-26/2016-26) vs pub
    0.53/0.57/0.42. Current holdings (held Aug 2026)
    match the article's list 10/10 on both legs.
    Verdict: VALIDATED.
  - Full-history runner rows (scoped --strategy trial on
    the promotion branch, all 4 modes OK, 0 omitted; net
    of costs; the runner window is longer than the
    article's 1968-> window): classic CAGR 5.89% /
    MaxDD -56.15% (1963-07->2026-08); resid 7.10% /
    -37.68%; volscale 7.59% / -37.67% (1964-07->2026-08);
    mom2 9.39% / -23.97%. CAGR/MaxDD match the standalone
    engine to <=0.01pp via the synthetic B/X encoding.
    Runner Sharpe is the library CAGR/Vol convention
    (0.38/0.56/0.54/0.70) — the Sharpes quoted elsewhere
    in this docstring are the article's arithmetic
    mean/std convention.
  - Data: data/french_49_industry_vw_monthly.parquet
    (French site, 202609 CRSP vintage, 1926-07->2026-09;
    builder data/pull_french_49_monthly.py, registered in
    data/ensure_cache.py) + data/french_ff5_monthly.parquet
    (Mkt-RF, RF, 1963-07->2026-08; bounds the window).
  - Sandbox original (record): research/sandbox/
    sandbox_strategy_momentum2.py — promotion changes are
    plumbing only (see the spec's promotion section); no
    rule, threshold, or universe changes.
  - Related library files: root strategy_indmomrm.py
    (Grobys risk-managed industry momentum on the French 48
    panel — plain 12-1 total-return signal + vol scaling,
    NO residual; different rule, untouched) and root
    strategy_idiomom.py (residual momentum on individual
    stocks, currently quarantined — issue #42; different
    universe, untouched).

MAINTENANCE NOTE FOR AI AGENTS:
  Modifying the logic, thresholds, universe, rebalance, or
  data sources of this file MUST update the matching
  sections above (SOURCE validation table, PAPER-UNIQUE
  ITEMS, DRAWDOWN ANATOMY, WHERE TO FIND RESULTS) and the
  spec at docs/specs/strategy_momentum2.md. Stale docs are
  worse than no docs: mark "needs review" over wrong. Do
  NOT silently swap the 49-industry panel for the repo's
  48-industry panel (see D2) — that changes every number.
  Do NOT "fix" the shift(1) formation to shift(2) (see
  D1) — shift(1) is the validated convention; the
  double-skip version is documented in the validation
  history as the wrong reading.
"""

import os
import sys

import numpy as np
import pandas as pd

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

from algo import Algo  # noqa: E402
from data.ensure_cache import ensure_cache  # noqa: E402

# Explicit data sources (declare-then-use): the strategy self-loads
# the French 49-industry VW monthly panel and the FF5 monthly factors
# via ensure_cache (both registered in data/ensure_cache.py ->
# builders data/pull_french_49_monthly.py and
# data/pull_french_panels.py). SELF_LOADING (declare-then-use
# exempt); the runner's panel is ignored.
DATA_SOURCES = {
    "yahoo": [],
    "fmp": [],
    "fred": [],
    "parquet": ["french_49_industry_vw_monthly.parquet", "french_ff5_monthly.parquet"],
    "csv": [],
}

# Rule parameters (AlgoEdge Momentum 2.0, Oct 19 / Nov 12, 2026).
N_LONG = 10  # industries per leg
N_SHORT = 10
GROSS = 2.0  # $1 long / $1 short; legs +-GROSS/2
BETA_WINDOW = 36  # months, min_periods 24
FORM_LOOKBACK = 11  # months in the formation sum
VOL_TARGET = 0.12  # annualized target vol for scaling
VOL_WINDOW = 12  # months of trailing realized vol
VOL_CAP = 2.0
COST_BP = 0.001  # 0.1% per unit of turnover
START = "1968-08-01"  # first validation return month (article window)
END = "2026-08-01"  # last validation return month (FF5 bound)
PERIODS = 12  # monthly

MOMENTUM2_MODE_REGISTRY = {
    "mom2_classic": {
        "label": "Classic industry momentum (12-1 total return, top10/bottom10, $1/$1)",
        "tickers": {"universe": "french49"},
        "signal": "classic",
        "volscale": False,
        "freq": "monthly",
    },
    "mom2_resid": {
        "label": "Residual momentum only (Fix 1: Blitz-Huij-Martens residual score)",
        "tickers": {"universe": "french49"},
        "signal": "residual",
        "volscale": False,
        "freq": "monthly",
    },
    "mom2_volscale": {
        "label": "Classic + vol scaling only (Fix 2: Barroso-Santa-Clara 12% target)",
        "tickers": {"universe": "french49"},
        "signal": "classic",
        "volscale": True,
        "freq": "monthly",
    },
    "mom2": {
        "label": "Momentum 2.0 (residual score + vol scaling)",
        "tickers": {"universe": "french49"},
        "signal": "residual",
        "volscale": True,
        "freq": "monthly",
    },
}

# Bare-name alias (runner / test discovery convention).
MODE_REGISTRY = MOMENTUM2_MODE_REGISTRY

MODES = {"Momentum2Algo": ["mom2_classic", "mom2_resid", "mom2_volscale", "mom2"]}

_CACHE = {}


def _load_panel():
    """French 49 industry VW monthly returns + FF5 Mkt-RF/RF, decimals.

    The 49-industry panel comes from data/ via ensure_cache
    (builder data/pull_french_49_monthly.py; 202609 CRSP
    vintage, stored in decimals with sentinels as NaN); FF5
    comes from data/french_ff5_monthly.parquet (percent, via
    ensure_cache). Returns (X, m): industry EXCESS returns
    and market excess.
    """
    if "panel" in _CACHE:
        return _CACHE["panel"]
    ind = pd.read_parquet(ensure_cache("french_49_industry_vw_monthly.parquet"))
    ff = pd.read_parquet(ensure_cache("french_ff5_monthly.parquet")) / 100.0
    # The 49-industry parquet is stored in DECIMALS (parsed
    # from the French CSV with -99.99/-999 -> NaN and /100
    # applied by the builder). Guard anyway: if a future
    # refresh lands in percent, convert once, never twice.
    ind = ind.replace(-99.99, np.nan).replace(-999, np.nan)
    if ind.abs().max().max() > 5:
        ind = ind / 100.0
    X = ind.sub(ff["RF"], axis=0)
    m = ff["Mkt-RF"]
    idx = X.index.intersection(m.index)
    X, m = X.loc[idx], m.loc[idx]
    _CACHE["panel"] = (X, m)
    return X, m


def _scores(X, m, signal):
    """Momentum scores indexed by DECISION month d.

    Formation is relative to the holding month h = d+1:
    months h-12..h-2, i.e. rolling(11).sum().shift(1) in
    decision-month indexing (see D1). Beta uses data through d.
    """
    if signal == "classic":
        return X.rolling(FORM_LOOKBACK).sum().shift(1)
    var = m.rolling(BETA_WINDOW, min_periods=24).var()
    beta = pd.DataFrame({c: X[c].rolling(BETA_WINDOW, min_periods=24).cov(m) / var for c in X}).shift(1)
    Z = X.sub(beta.mul(m, axis=0))
    total = Z.rolling(FORM_LOOKBACK).sum().shift(1)
    scale = Z.rolling(BETA_WINDOW, min_periods=24).std().shift(1)
    return total / scale


def _weights_from_score(score):
    """Decision-month weights: +GROSS/2 per long leg, -GROSS/2 short."""
    rank = score.rank(axis=1, ascending=False)
    n_valid = score.notna().sum(axis=1)
    long_m = rank <= N_LONG
    short_m = rank > (n_valid - N_SHORT).values[:, None]
    w = pd.DataFrame(0.0, index=score.index, columns=score.columns)
    w = w.where(~long_m, GROSS / 2 / N_LONG)
    w = w.where(~short_m, -GROSS / 2 / N_SHORT)
    return w


def _simulate(mode="mom2"):
    """Return dict with net returns, weights, turnover (monthly)."""
    cfg = MOMENTUM2_MODE_REGISTRY[mode]
    X, m = _load_panel()
    score = _scores(X, m, cfg["signal"])
    w_dec = _weights_from_score(score)  # indexed by decision month
    # Unscaled excess return held in month h = d+1, indexed by h.
    r_hold = (w_dec * X.shift(-1)).sum(axis=1).shift(1)
    if cfg["volscale"]:
        past_vol = r_hold.rolling(VOL_WINDOW).std().shift(1) * np.sqrt(12)
        scale = (VOL_TARGET / past_vol).clip(upper=VOL_CAP)
        r_gross = r_hold * scale
        w_held = w_dec.shift(1) * scale.values[:, None]
    else:
        r_gross = r_hold
        w_held = w_dec.shift(1)
    turnover = w_held.diff().abs().sum(axis=1)
    # First held month: full build cost (diff is NaN there).
    turnover.iloc[0] = w_held.iloc[0].abs().sum()
    r_net = r_gross - COST_BP * turnover
    return {
        "returns": r_net,
        "returns_gross": r_gross,
        "weights": w_dec,
        "weights_held": w_held,
        "turnover": turnover,
        "periods": PERIODS,
    }


def _stats(r, periods=PERIODS):
    r = r.dropna()
    eq = (1 + r).cumprod()
    dd = eq / eq.cummax() - 1
    return {
        "n": len(r),
        "cagr": (eq.iloc[-1] ** (periods / len(r)) - 1) * 100 if len(r) else np.nan,
        "ann": r.mean() * periods * 100,
        "vol": r.std() * np.sqrt(periods) * 100,
        "sharpe": (r.mean() * periods) / (r.std() * np.sqrt(periods)),
        "maxdd": dd.min() * 100,
        "equity_end": eq.iloc[-1],
    }


def _drawdown_episodes(equity, top=3):
    dd = equity / equity.cummax() - 1
    work = dd.copy()
    out = []
    for _ in range(top):
        if work.min() == 0:
            break
        t = work.idxmin()
        peak = equity.loc[:t].idxmax()
        rec = equity.loc[t:]
        rec = rec[rec >= equity.loc[peak]]
        rec_d = rec.index.min() if len(rec) else None
        out.append((peak, t, work.loc[t] * 100, rec_d))
        end = rec_d if rec_d is not None else t
        work.loc[peak:end] = 0
        work.loc[:peak] = 0
    return out


class Momentum2Results:
    """run() output: synthetic runner-facing B/X plus the real weights.

    B/X are the synthetic single-column encoding (see RUNNER
    ENCODING in the module docstring): B = 1.0 on "MOMENTUM2",
    X = 1 + net monthly return with a leading flat row, so the
    runner reproduces the standalone net equity exactly. The
    real per-industry weights are in `weights` (decision-date
    aligned, unscaled) and `weights_held` (held, vol-scaled).
    """

    def __init__(self, B, X, equity, returns, weights, weights_held, stats):
        self.B = B
        self.X = X
        self.equity = equity
        self.returns = returns
        self.weights = weights
        self.weights_held = weights_held
        self.stats = stats


class Momentum2Algo(Algo):
    """AlgoEdge Momentum 2.0 (residual industry momentum + vol scaling)."""

    SELF_LOADING = True

    def __init__(self, mode="mom2", config=None, **kwargs):
        super().__init__(**kwargs)
        if mode not in MOMENTUM2_MODE_REGISTRY:
            raise ValueError(f"Unknown momentum2 mode: {mode}")
        self.mode = mode
        self.config = config

    @staticmethod
    def from_registry(mode, **kwargs):
        if mode not in MOMENTUM2_MODE_REGISTRY:
            raise ValueError(f"Unknown momentum2 mode: {mode}")
        cfg = MOMENTUM2_MODE_REGISTRY[mode].copy()  # COPY the dict (§2.6)
        cfg["tickers"] = dict(cfg["tickers"])  # COPY nested dicts too
        kwargs.pop("mode", None)
        kwargs.pop("config", None)
        return Momentum2Algo(mode=mode, config=cfg, **kwargs)

    def run(self, price_df=None, **kwargs):
        """Run one mode; return runner-facing results.

        The runner's panel is ignored (SELF_LOADING): the engine
        self-loads the French panels via ensure_cache and works
        in months. B/X are the synthetic single-column encoding
        (see RUNNER ENCODING in the module docstring): B = 1.0
        on "MOMENTUM2", X = 1 + net monthly return, with a
        leading flat row at the month before the first holding
        month so the runner's B.shift(1) reproduces the
        standalone net equity exactly. The real per-industry
        decision-date-aligned weights are in res.weights.
        """
        sim = _simulate(self.mode)
        r = sim["returns"].dropna()
        equity = (1 + r).cumprod()
        # Synthetic runner encoding (trinitypub precedent): the
        # leading flat row (return 0 at the month-end before the
        # first holding month) absorbs the runner's shift(1), so
        # every real month's net return is reproduced exactly.
        lead = r.index[0] - pd.DateOffset(months=1)
        idx = pd.DatetimeIndex([lead]).append(r.index)
        X_r = pd.DataFrame({"MOMENTUM2": 1.0}, index=idx, dtype="float64")
        X_r.loc[r.index, "MOMENTUM2"] = (1.0 + r).values
        B_r = pd.DataFrame(1.0, index=idx, columns=["MOMENTUM2"], dtype="float64")
        return Momentum2Results(
            B=B_r,
            X=X_r,
            equity=equity,
            returns=r,
            weights=sim["weights"],
            weights_held=sim["weights_held"],
            stats=_stats(sim["returns"], sim["periods"]),
        )


__all__ = ["Momentum2Algo", "MOMENTUM2_MODE_REGISTRY", "Momentum2Results", "MODE_REGISTRY"]


def run_mode(mode="mom2"):
    return Momentum2Algo.from_registry(mode).run()


def run_validation():
    """Per-mode table vs the article's published numbers."""
    pub = {
        "mom2_classic": (7.1, 15.9, 0.44, -56.0),
        "mom2_resid": (8.0, 13.2, 0.60, -38.0),
        "mom2_volscale": (8.4, 14.0, 0.60, -38.0),
        "mom2": (10.1, 13.6, 0.74, -24.0),
    }
    print("AlgoEdge Momentum 2.0 — validation (Aug 1968-Aug 2026, after 0.1% costs)")
    print(f"{'mode':16s} {'ann%':>7s} {'vol%':>6s} {'Sh':>5s} {'MaxDD%':>7s}  | published")
    for mode in ["mom2_classic", "mom2_resid", "mom2_volscale", "mom2"]:
        sim = _simulate(mode)
        st = _stats(sim["returns"].loc[START:END])
        p = pub[mode]
        print(
            f"{mode:16s} {st['ann']:7.2f} {st['vol']:6.2f} {st['sharpe']:5.2f} "
            f"{st['maxdd']:7.2f}  | {p[0]:.1f}/{p[1]:.1f}/{p[2]:.2f}/{p[3]:.0f}"
        )
    # 2009 replay + subperiods for mom2 and classic.
    for mode in ["mom2_classic", "mom2"]:
        r = _simulate(mode)["returns"]
        r09 = r.loc["2009-03-01":"2009-12-01"]
        print(
            f"{mode}: 2009 Mar-Dec {((1 + r09).prod() - 1) * 100:6.2f}% | "
            + " | ".join(
                f"Sharpe {lab}: {(r.loc[a:END].mean() * 12) / (r.loc[a:END].std() * np.sqrt(12)):.2f}"
                for a, lab in [
                    ("2000-01-01", "2000-26"),
                    ("2010-01-01", "2010-26"),
                    ("2016-01-01", "2016-26"),
                ]
            )
        )


def main():
    run_validation()
    sim = _simulate("mom2")
    r = sim["returns"].loc[START:END].dropna()
    eq = (1 + r).cumprod()
    print("\nmom2 drawdown episodes (peak -> trough, depth, recovered):")
    for peak, trough, depth, rec in _drawdown_episodes(eq):
        print(f"  {peak.date()} -> {trough.date()} {depth:.2f}% recovered {rec.date() if rec is not None else '—'}")
    print(f"mom2 $1 -> ${eq.iloc[-1]:.2f}; worst months:")
    print(" ", {str(k.date()): round(float(v), 4) for k, v in r.nsmallest(5).items()})
    # Current holdings: decided end of Jul 2026, held Aug 2026 (article's list).
    w = sim["weights"]
    for d in ["2026-07-01", "2026-08-01"]:
        row = w.loc[d]
        print(f"decided {d} (held {(pd.Timestamp(d) + pd.offsets.MonthBegin(1)).strftime('%Y-%m')}):")
        print("  longs :", [c for c in row.index if row[c] > 0])
        print("  shorts:", [c for c in row.index if row[c] < 0])
    # Algo-path smoke test: every mode constructs, runs, and its
    # synthetic B/X reproduces the standalone net returns exactly.
    for mode in MOMENTUM2_MODE_REGISTRY:
        res = run_mode(mode)
        rebuilt = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        # The runner's sum skips the NaN shift row into a 0.0 at the
        # leading flat row; every real month must match exactly.
        assert rebuilt.iloc[0] == 0.0, f"{mode}: leading flat row not flat"
        rebuilt = rebuilt.loc[res.returns.index]
        assert np.allclose(rebuilt.values, res.returns.values, atol=1e-12), f"{mode}: B/X != net returns"
        st = _stats(res.returns.loc[START:END])
        print(f"Algo {mode}: n={st['n']} ann={st['ann']:.2f}% Sharpe={st['sharpe']:.2f} MaxDD={st['maxdd']:.2f}%")
    print("OK — all modes run via the Algo path; B/X reproduces net returns.")


if __name__ == "__main__":
    main()
