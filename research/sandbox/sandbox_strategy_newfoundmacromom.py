#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
NEWFOUND MACRO + MOMENTUM FACTOR ROTATION (ThinkNewfound, Sep 2019)
— LABELED RECONSTRUCTION, NOT A VERBATIM REPLICATION.

SOURCE:
  - Yuling "Ivey" Zhang, Newfound Research, "Macro and Momentum
    Factor Rotation", Flirting with Models blog, 2019-09-30
    (updated 2020-02-07):
    https://blog.thinknewfound.com/2019/09/macro-and-momentum-factor-rotation/amp/
    Page copy + claims note saved at
    docs/literature/web/newfound-macromom-factor-rotation/
    (page.html + page-text.md + source.md; NO full-page PDF —
    no headless browser/PDF tool in the build environment, and
    the post's own PDF link is an email-gated Digioh form that
    was not submitted).
  - The post replicates MSCI's "Adaptive Multi-Factor
    Allocation" on US equity factors as a (slightly)
    out-of-sample test of MSCI's World-factor work. It is NOT
    Brodt (2025, SSRN 5131498): Brodt remains missing and must
    not be marked found because of this post. The root
    strategy_brodt_regime.py is a different strategy.
  - Published rules (all verified against the page text):
    * Universe: six long-only US factors — Value, Size, Low
      Volatility, High Yield, Quality, Momentum — from the
      MSCI USA Standard Universe (factor INDEX returns).
    * Macro-cycle allocation: classify each month into
      Expansion / Slowdown / Contraction / Recovery from the
      level and slope of (3-month MA minus 12-month MA) of
      three indicators — PMI (ISM), CFNAI (Chicago Fed),
      ADS (Aruoba-Diebold-Scotti). Spread above zero and
      increasing = Expansion; above zero and decreasing =
      Slowdown; below zero and decreasing = Contraction;
      below zero and increasing = Recovery. One EW portfolio
      of 3 of the 6 factors per state, per indicator,
      rebalanced monthly, plus a blended portfolio combining
      the three indicator sub-portfolios.
    * State baskets (EW, 3 of 6), predetermined from MSCI:
      Expansion = Momentum, Size, Value; Slowdown = Momentum,
      Quality, Low Volatility; Contraction = Low Volatility,
      Quality, Value; Recovery = Size, Value, High Yield.
    * Momentum allocation: rank the six factors on prior
      1-month, 6-month and 12-month total returns, hold the
      top 3, rebalance monthly.
    * Costs: NONE — results are gross of all fees, including
      manager fees, transaction costs and taxes; distributions
      reinvested. Our run is likewise gross of costs.
  - Published numbers (gross of fees; macro Nov 1997–Aug
    2019; momentum Dec 1998–Aug 2019):
      MSCI US Index:            7.3% ann. / 15.0% vol / Sharpe 0.55
      Macro-based (blended):   10.2% ann. / 14.1% vol / Sharpe 0.76
      Momentum-based (6-month): 9.1% ann. / 13.2% vol / Sharpe 0.75
      Rebalance frequency: macro 8.7/year; momentum (6m) 5.2/year.
    NOTE: the blog's Sharpes sit slightly ABOVE the plain
    return/vol ratios (10.2/14.1 = 0.72 vs 0.76; 9.1/13.2 =
    0.69 vs 0.75), so their Sharpe definition is not the raw
    ratio; Sharpe comparisons against the blog are approximate.
  - HINDSIGHT-BIAS LABEL (the post's own warning, carried
    here, not softened): with four states and 3-of-6 factors
    per state there are 160,000 possible state/factor
    configurations, and the MSCI basket selection sits at the
    98th percentile of the annualized-return distribution. Of
    12 factor choices matched against the fully data-mined
    allocations, MSCI aligns with 9. The post concludes that
    after discounting for fees, taxes and testing biases,
    "these methods may not offer much benefit over [the]
    naïve, equal-weight approach". The macro baskets in this
    file are therefore a HINDSIGHT-FLAGGED RECONSTRUCTION:
    the basket choices were selected with knowledge of the
    very history they are backtested on. Do NOT present this
    build's macro numbers — or the blog's 10.2% — as
    out-of-sample-clean evidence. The momentum arms are
    dynamic (no prespecified baskets) and do not carry the
    same flag, but the post itself finds momentum "far less
    compelling on U.S. equity factors than the World equity
    factors tested by MSCI".
  - What the post does NOT disclose (see source.md for the
    full list): the blended portfolio's weighting across the
    three indicator sub-portfolios; classification edge cases
    (spread or slope exactly zero); publication/revision lag
    for the macro indicators; rebalance execution timing;
    exact MSCI factor-index definitions; momentum tie-breaks.
    Every one of those gaps is filled below by a LABELED
    choice (D1–D7), never presented as the post's rule.

ALGORITHM INTUITION:
  Factor premiums are cyclical and linked to the business
  cycle: cyclical factors (value, size) are most exposed to
  negative growth, defensive factors (quality, low volatility)
  carry structurally lower equity betas. Two different bets
  rotate the same six factors. The macro bet says the
  economy's position and direction — read off a fast MA
  against a slow MA of a business-conditions indicator —
  tells you which three factors to own, with fixed baskets
  per regime (the fixed structure is meant to damp whipsaw
  versus a purely data-driven rotation). The momentum bet
  says factors, like stocks, trend: last period's winning
  factors keep winning for a while, so hold the top three
  by trailing total return. Both are long-only rotations
  inside equities — neither hedges a market drawdown; risk
  is shifted between factor sleeves, not destroyed.

WHEN IT WORKS:
  Macro arm: long, clean business cycles where the CFNAI
  spread stays on one side of zero long enough for a fixed
  basket to earn its regime premium, and where the post's
  baskets happen to match that cycle's winners (the
  hindsight caveat applies in full). Momentum arms: periods
  when factor leadership persists for months (the post's
  6-month arm is its best momentum variant) and regime
  transitions are slow enough for trailing returns to catch
  the new leaders before they rotate again.

WHEN IT DOESN'T:
  Macro arm: whipsaw regimes where the CFNAI spread crosses
  zero repeatedly (each crossing rotates a third of the
  portfolio into a basket chosen for a different regime);
  any cycle whose factor winners differ from MSCI's
  prespecified baskets — the baskets cannot adapt, by
  construction. The post's own Exhibit 4 warning: value is
  held in three of four states, yet growth, not value, is
  arguably the expansion factor. Momentum arms: sharp
  reversals and recovery entries — the post finds momentum
  reacts slowest when markets exit a recession and enter
  recovery, because the lookback must first unlearn the
  crash's losers. Both arms: equity drawdowns — long-only
  factor sleeves fall with the market, and rotating among
  them during a crash mostly rearranges the loss.

PAPER-UNIQUE ITEMS:
  - The 3-month-minus-12-month MA spread classification
    (level x slope -> four states) applied to business
    conditions, not prices — the post's macro signal is a
    trend filter on the economy, not on the factors.
  - Fixed, prespecified 3-factor baskets per state (not
    optimized per period, not ranked) — the feature that
    makes the macro arm both whipsaw-resistant and
    hindsight-exposed.
  - Three-indicator design with a blended portfolio: the
    post's headline macro number is the BLEND of three
    single-indicator portfolios, not any one indicator.
    Our build cannot reproduce that blend (see D2) — the
    single-indicator CFNAI mode is the honest subset.
  - Momentum on FACTORS (not stocks): rank six factor
    series on trailing total returns at 1/6/12 months and
    hold the top 3 EW. The 6-month variant is the post's
    best momentum arm.
  - Rebalance frequencies as a reported diagnostic: macro
    8.7/year (i.e. the state changes less than monthly on
    average), momentum-6m 5.2/year — rotation here is
    infrequent, not a high-turnover switch.

DRAWDOWN ANATOMY:
  (Post episodes — the post gives no dated drawdown depths
  for its own portfolios, only recession scenario tests, so
  the post items below are qualitative and marked as such;
  our run's episodes follow in WHERE TO FIND RESULTS.)
  - Dot-com + 2008 recessions [post, observed, qualitative]:
    momentum gave better factor combinations INSIDE both
    recessions but reacted slower at recovery entry/exit;
    macro was weaker inside recessions. Mechanism: the
    momentum lookback lags regime change in both directions
    — it holds crash winners too long into recovery and
    takes months to rotate out of crash losers. Lesson:
    neither arm times the turn; they time the middle of a
    regime.
  - Long-only equity drawdown [post, structural]: both arms
    are fully invested in equity factors at all times, so a
    market crash is a portfolio drawdown by construction,
    not a signal failure. Lesson: judge these arms on
    relative factor performance, never as downside
    protection.
  - COVID crash, all arms [our run, observed]: macro
    peak 2020-02-12 -> trough 2020-03-23, -37.36%; all other
    arms peak 2020-02-19 -> trough 2020-03-23: mom_1m
    -35.12%, mom_6m -34.90%, mom_12m -33.70%, ew6 -35.72%,
    blend -36.11%. Mechanism: none specific to rotation —
    the long-only factor sleeves fell with the market, and
    the macro arm's Contraction basket (lowvol/quality/
    value) fell FURTHER than naive EW (-37.36% vs -35.72%),
    the opposite of the defensive story. Lesson: the
    state baskets offered no crash protection in the one
    crash inside the ETF window, and the macro arm's
    deepest drawdown is its own worst episode.
  - No second drawdown episode is separately reported: the
    COVID crash dominates every arm's MaxDD, and all arms
    sit within 3.7pp of each other on MaxDD — rotation
    barely changes the drawdown shape, only its depth by
    a few points.

WHERE TO FIND RESULTS:
  - This file, run standalone: python3
    research/sandbox/sandbox_strategy_newfoundmacromom.py
  - Literature: docs/literature/web/
    newfound-macromom-factor-rotation/ (page.html +
    page-text.md + source.md; no PDF — see SOURCE).
  - Spec: docs/specs/newfoundmacromom.md
  - Macro data: data/newfound_macro.csv via
    data/pull_newfound_macro.py (registered in
    data/ensure_cache.py); factor prices via
    data/taa_prices.csv (ensure_cache).
  - OUR-RUN NUMBERS (standalone run 2026-10-24; iShares
    factor ETFs, CFNAI-only macro with D3 publication lag,
    gross of costs; Sharpe = daily mean/std x sqrt(252),
    no Rf subtraction; SPY same-window in brackets):
      macro_cfnaI:     12.82% / Sharpe 0.83 / vol 16.74% /
                       MaxDD -37.36% [SPY 14.68% / 0.93 /
                       16.95% / -33.72%]; Aug 2013–Oct 2026,
                       159 signals, 87 changes (6.6/year),
                       states: Contraction 53 / Expansion 46 /
                       Recovery 36 / Slowdown 24.
      mom_1m:          13.81% / 0.92 / 16.05% / -35.12%
                       [SPY 15.06% / 0.94 / 16.98% / -33.72%];
                       Sep 2013–Oct 2026, 159 signals.
      mom_6m:          14.14% / 0.93 / 16.24% / -34.90%
                       [SPY 14.74% / 0.92 / 17.15% / -33.72%];
                       Feb 2014–Oct 2026, 154 signals,
                       83 changes (6.5/year; blog: 5.2/year).
      mom_12m:         14.53% / 0.94 / 16.51% / -33.70%
                       [SPY 14.60% / 0.90 / 17.38% / -33.72%];
                       Aug 2014–Oct 2026, 148 signals.
      ew6:             13.17% / 0.90 / 15.66% / -35.72%
                       [SPY 14.68% / 0.93 / 16.95% / -33.72%];
                       Aug 2013–Oct 2026, 160 signals.
      macro_mom_blend: 13.53% / 0.89 / 16.43% / -36.11%
                       [SPY 14.74% / 0.92 / 17.15% / -33.72%];
                       Feb 2014–Oct 2026, 153 signals.
    Same-window gaps vs ew6 (CAGR pp; mean monthly spread):
      macro_cfnaI -0.36pp (-0.02%/mo, n=159); mom_1m +0.26pp;
      mom_6m +0.87pp (+0.06%/mo, n=153); mom_12m +1.43pp;
      blend +0.26pp (+0.02%/mo, n=153).
    vs blog (MSCI indices, 1997/1998–2019, gross): macro
    blended 10.2% / 14.1% / 0.76 vs benchmark 7.3% / 15.0% /
    0.55 (+2.9pp over benchmark); momentum 6m 9.1% / 13.2% /
    0.75. Our macro arm does NOT reproduce the blog's
    outperformance: it trails naive EW6 by 0.36pp in a
    window where every arm trails SPY. Absolute levels are
    not comparable across windows/instruments (D1/D2) — the
    comparable statement is the gap vs our own ew6, and
    that gap is negative for macro, mildly positive for
    momentum.
  - VERDICT: MIXED, leaning honest-NEGATIVE for the macro
    arm. In the ETF window, CFNAI-only macro rotation earns
    nothing over holding all six factors equally (-0.36pp
    CAGR, -0.02%/mo) and draws down deeper in COVID than
    EW6 — consistent with, not a refutation of, the post's
    own hindsight warning (98th-percentile baskets, gross
    of fees) and with its admission that US-factor momentum
    is weaker than World-factor momentum. Momentum rotation
    does add a little (+0.26 to +1.43pp vs EW6, best at
    12m), but no arm beats SPY on its window, and the
    blend (+0.26pp) adds nothing over momentum alone. Do
    NOT promote on this evidence: the macro headline does
    not survive a single-indicator, lagged, ETF
    implementation, and the momentum edge is small enough
    to be fee-sensitive (the blog's numbers are gross).
    What would change the verdict: vendored PMI + ADS
    restoring the true three-indicator blend, or an
    MSCI-index (pre-2013) window test — both outside this
    build's data, both named in D2, neither assumed.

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

DEVIATIONS / LABELED CHOICES (D1–D7 — none hidden):
  D1 (factor proxies — DATA-DRIVEN): the post uses MSCI USA
    factor INDEX returns (1997–2019). No MSCI factor index
    series is in the repo, so we use liquid iShares factor
    ETFs: Value VLUE, Size SIZE, Low Volatility USMV, High
    Yield HDV (high-dividend-yield — the closest liquid
    proxy for the MSCI high-dividend-yield factor, NOT
    high-yield bonds), Quality QUAL, Momentum MTUM. Window
    is therefore ETF-history-bound (common start Jul 2013),
    not 1997–2019, and absolute numbers are NOT comparable
    to the blog's — only gaps vs our own EW6 mode on the
    same window are. ETF inception dates: HDV 2011-03-31,
    USMV 2011-10-20, SIZE/VLUE/MTUM 2013-04-18, QUAL
    2013-07-18.
  D2 (macro indicators — DATA-DRIVEN, PARTIAL): only CFNAI
    is implementable here. PMI (ISM) was deleted from FRED
    in June 2016 with no free replacement, and the
    Philadelphia Fed ADS download returns a bot-challenge
    page to headless fetches. The post's three-indicator
    BLENDED portfolio therefore cannot be built in this
    environment, and no substitute indicator is smuggled in
    under a PMI/ADS label. macro_cfnaI is the paper-faithful
    single-indicator subset; the blend mode below blends
    macro with momentum (the post's closing proposal), not
    three macro indicators.
  D3 (macro publication lag — LOOK-AHEAD GUARD): at a
    month-end rebalance m, the classification uses CFNAI
    reference months through m-1 (the latest value
    published by month-end m). The post states no lag and
    its backtest plausibly used final revised values with
    no lag; our lagged version is the honest real-time
    analogue and will differ from an unlagged replication.
    CFNAI is also revised after first release; the cache
    holds latest-vintage values, so a residual revision
    look-ahead remains and is disclosed, not denied.
  D4 (classification tie-breaks — UNDISCLOSED IN POST):
    spread >= 0 counts as "above zero", slope >= 0 counts
    as "increasing": Expansion = spread>=0 & slope>=0;
    Slowdown = spread>=0 & slope<0; Recovery = spread<0 &
    slope>=0; Contraction = spread<0 & slope<0. Ties are
    measure-zero in a continuous index, so this choice is
    immaterial in practice but stated for exactness.
  D5 (momentum tie-breaks — UNDISCLOSED IN POST): factors
    are ranked by trailing total return descending, ties
    broken by factor-role name ascending (deterministic).
    Ranking uses month-end closes from the repo price panel
    (the panel's return convention, as in other sandbox
    files); the post's "total returns" include reinvested
    distributions, which the panel approximates via
    adjusted closes.
  D6 (execution — LIBRARY CONVENTION): monthly month-end
    signals; weights set at the signal close earn returns
    from the next trading day (w.shift(1) convention). The
    post states monthly rebalancing but no execution lag.
    A month with a missing factor close falls back to the
    prior weights for that sleeve rather than forcing a
    thin basket (never silently degrade to fewer factors
    without the fallback rule stated here).
  D7 (blend mode — OUR CONSTRUCTION, NOT THE POST'S):
    macro_mom_blend = 50% macro_cfnaI weights + 50%
    mom_6m weights, rebalanced monthly. The post proposes
    blending the approaches as future research; it does not
    test a 50/50 blend. This mode tests that proposal and
    is labeled as ours throughout.
"""

import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
from data.ensure_cache import ensure_cache  # noqa: E402

# ============================================================
# NEWFOUND MODE REGISTRY — ticker roles live here, never as
# literals in the logic. The only ticker named anywhere else
# is the SPY benchmark used for reporting in __main__ (not a
# portfolio holding).
# ============================================================
_FACTOR_ROLES = {
    "value": "VLUE",
    "size": "SIZE",
    "lowvol": "USMV",
    "highyield": "HDV",
    "quality": "QUAL",
    "momentum": "MTUM",
}

# MSCI/Newfound state baskets, in factor-role terms (post, verbatim).
_STATE_BASKETS = {
    "Expansion": ["momentum", "size", "value"],
    "Slowdown": ["momentum", "quality", "lowvol"],
    "Contraction": ["lowvol", "quality", "value"],
    "Recovery": ["size", "value", "highyield"],
}

NEWFOUND_MODE_REGISTRY = {
    "macro_cfnaI": {
        "label": "Macro-cycle baskets on CFNAI 3m-12m spread (single-indicator subset of the post's blend)",
        "kind": "macro",
    },
    "mom_1m": {
        "label": "Momentum top-3 on prior 1-month factor total returns",
        "kind": "momentum",
        "lookback": 1,
    },
    "mom_6m": {
        "label": "Momentum top-3 on prior 6-month factor total returns (post's best momentum arm)",
        "kind": "momentum",
        "lookback": 6,
    },
    "mom_12m": {
        "label": "Momentum top-3 on prior 12-month factor total returns",
        "kind": "momentum",
        "lookback": 12,
    },
    "ew6": {
        "label": "Naive equal-weight all 6 factors (post's benchmark portfolio)",
        "kind": "ew",
    },
    "macro_mom_blend": {
        "label": "50% macro_cfnaI + 50% mom_6m (OUR blend per the post's closing proposal, D7)",
        "kind": "blend",
    },
}
MODE_REGISTRY = NEWFOUND_MODE_REGISTRY


def _load_all():
    """Factor ETF prices + CFNAI macro cache.

    Fails loudly via ensure_cache (missing cache with no
    builder, empty file, or a builder that cannot fetch)
    — never silently degrades to a thinner panel.
    """
    px = pd.read_csv(ensure_cache("taa_prices.csv"), index_col=0, parse_dates=True)
    px.index = pd.to_datetime(px.index).tz_localize(None).as_unit("ns")
    px = px[~px.index.duplicated(keep="first")].sort_index()
    px = px[px.index.dayofweek < 5]
    tickers = sorted(set(_FACTOR_ROLES.values()) | {"SPY"})
    missing = [t for t in tickers if t not in px.columns]
    if missing:
        raise RuntimeError(
            "[newfoundmacromom] price panel is missing factor tickers "
            f"{missing}. Manual step: rebuild data/taa_prices.csv with "
            "the iShares factor ETF closes, then re-run."
        )
    px = px[tickers]
    macro = pd.read_csv(ensure_cache("newfound_macro.csv"), index_col=0, parse_dates=True)
    macro.index = pd.to_datetime(macro.index).astype("datetime64[ns]")
    macro = macro[~macro.index.duplicated(keep="first")].sort_index()
    if "cfnai" not in macro.columns or macro["cfnai"].dropna().empty:
        raise RuntimeError(
            "[newfoundmacromom] data/newfound_macro.csv has no usable "
            "cfnai column. Manual step: run "
            "python3 data/pull_newfound_macro.py --force (needs internet) "
            "or vendor CFNAI manually, then re-run."
        )
    return px, macro


def _classify_states(cfnai: pd.Series) -> pd.Series:
    """Paper rule on a monthly CFNAI series (D4 tie-breaks).

    spread = 3m MA - 12m MA (trailing, including current month);
    slope = spread - prior-month spread. Returns the state for
    each CFNAI reference month.
    """
    ma3 = cfnai.rolling(3).mean()
    ma12 = cfnai.rolling(12).mean()
    spread = ma3 - ma12
    slope = spread.diff()
    state = pd.Series(index=cfnai.index, dtype=object)
    state[(spread >= 0) & (slope >= 0)] = "Expansion"
    state[(spread >= 0) & (slope < 0)] = "Slowdown"
    state[(spread < 0) & (slope >= 0)] = "Recovery"
    state[(spread < 0) & (slope < 0)] = "Contraction"
    return state.dropna()


def _monthly_weights(px: pd.DataFrame, macro: pd.DataFrame, kind: str, lookback: int = 6):
    """Monthly (month-end indexed) weight rows in factor-role space.

    Returns (weights_df, diag dict). A weight row dated month-end m
    is the portfolio held during month m+1. Macro rows use the
    classification through CFNAI reference month m-1 (D3 lag):
    the state series is shifted by one month before alignment.
    """
    roles = list(_FACTOR_ROLES.keys())
    mc = px[list(_FACTOR_ROLES.values())].resample("ME").last()
    mc.columns = roles  # map ticker columns back to roles
    mc.index = mc.index.astype("datetime64[ns]")
    # Common month-end grid: months where all six closes exist.
    mc = mc.dropna()
    if kind == "macro":
        states = _classify_states(macro["cfnai"])
        # D3: publication lag — the state of reference month m is
        # usable at the month-end m+1 rebalance, so move each state
        # forward one month-end (a positional shift would NOT extend
        # the index past the last CFNAI month; this does).
        states_lagged = states.copy()
        states_lagged.index = states.index + pd.offsets.MonthEnd(1)
        rows = {}
        for m in mc.index:
            st = states_lagged.get(m, np.nan)
            if pd.isna(st):
                continue
            basket = [r for r in _STATE_BASKETS[st] if r in mc.columns]
            if not basket:
                continue
            rows[m] = {r: (1.0 / len(basket) if r in basket else 0.0) for r in roles}
        w = pd.DataFrame(rows).T
        w = w.reindex(columns=roles).fillna(0.0)
        diag = {"states": states_lagged.reindex(w.index).to_dict()}
        return w, diag
    if kind == "momentum":
        rets = mc.pct_change(lookback)
        rows = {}
        for m in mc.index:
            r = rets.loc[m].dropna()
            if len(r) < 3:
                continue
            top = sorted(r.index, key=lambda x: (-r[x], x))[:3]
            rows[m] = {role: (1.0 / 3.0 if role in top else 0.0) for role in roles}
        w = pd.DataFrame(rows).T
        w = w.reindex(columns=roles).fillna(0.0)
        return w, {"top3": {m: sorted([r for r in roles if w.loc[m, r] > 0]) for m in w.index}}
    if kind == "ew":
        w = pd.DataFrame(1.0 / len(roles), index=mc.index, columns=roles)
        return w, {}
    if kind == "blend":
        w_macro, _ = _monthly_weights(px, macro, "macro")
        w_mom, _ = _monthly_weights(px, macro, "momentum", lookback=6)
        common = w_macro.index.intersection(w_mom.index)
        w = 0.5 * w_macro.loc[common] + 0.5 * w_mom.loc[common]
        return w, {}
    raise ValueError(f"unknown kind {kind!r}")


def _build_weights(px: pd.DataFrame, macro: pd.DataFrame, cfg: dict):
    """Daily weight frame in TICKER space + diagnostics.

    Monthly rows are forward-filled to daily; a month with no
    valid row keeps the prior weights (D6 fallback). Weights
    are zeroed on days the ticker has no price (no look-ahead
    fill through a dead ETF).
    """
    kind = cfg["kind"]
    w_m, diag = _monthly_weights(px, macro, kind, cfg.get("lookback", 6))
    if w_m.empty:
        raise RuntimeError(
            "[newfoundmacromom] no valid monthly weight rows for kind "
            f"{kind!r}. Manual step: check factor ETF coverage in "
            "data/taa_prices.csv and CFNAI coverage in "
            "data/newfound_macro.csv."
        )
    w_roles = w_m.reindex(px.index, method="ffill")
    # Map roles -> tickers.
    w = pd.DataFrame(0.0, index=px.index, columns=[_FACTOR_ROLES[r] for r in w_roles.columns])
    for role in w_roles.columns:
        w[_FACTOR_ROLES[role]] = w_roles[role].values
    w = w.where(px[list(_FACTOR_ROLES.values())].notna(), 0.0).fillna(0.0)
    # Renormalize days where a held ticker went missing (rare);
    # days with zero total weight stay in cash.
    tot = w.sum(axis=1)
    w = w.div(tot, axis=0).where(tot > 0, 0.0)
    n_changes = int((w_m.diff().abs().sum(axis=1) > 1e-9).sum())
    diag = dict(diag)
    diag["n_rebalances"] = len(w_m)
    diag["n_changes"] = n_changes
    diag["first_signal"] = w_m.index[0]
    diag["last_signal"] = w_m.index[-1]
    return w, diag


def _port_returns(w: pd.DataFrame, px: pd.DataFrame) -> pd.Series:
    """Daily portfolio returns. min_count=1 is load-bearing: before
    the first signal (and on days every held ticker lacks a price)
    the products are all NaN and must stay NaN — a plain sum would
    silently emit 0.0 returns for decades of pre-inception history
    and corrupt every statistic."""
    rets = px.pct_change(fill_method=None)
    w_lag = w.shift(1)
    port = (w_lag * rets[list(_FACTOR_ROLES.values())]).sum(axis=1, min_count=1)
    # Days before the first signal carry zero weights, and zero
    # weight x a real return is 0.0 — those are not portfolio
    # days. Keep only days where lagged weights are actually on.
    active = w_lag.sum(axis=1) > 0
    return port.where(active).dropna()


def run_mode(mode: str) -> pd.Series:
    cfg = NEWFOUND_MODE_REGISTRY[mode]
    px, macro = _load_all()
    w, _diag = _build_weights(px, macro, cfg)
    return _port_returns(w, px)


def run_mode_with_diag(mode: str):
    cfg = NEWFOUND_MODE_REGISTRY[mode]
    px, macro = _load_all()
    w, diag = _build_weights(px, macro, cfg)
    return _port_returns(w, px), diag, w


def _stats(r: pd.Series) -> dict:
    r = r.dropna()
    eq = (1.0 + r).cumprod()
    yrs = (eq.index[-1] - eq.index[0]).days / 365.25
    cagr = float(eq.iloc[-1] ** (1.0 / yrs) - 1.0) if yrs > 0 else 0.0
    vol = float(r.std() * np.sqrt(252))
    sharpe = float(r.mean() / r.std() * np.sqrt(252)) if r.std() > 0 else 0.0
    maxdd = float((eq / eq.cummax() - 1.0).min())
    return {"cagr": cagr, "sharpe": sharpe, "vol": vol, "maxdd": maxdd, "start": eq.index[0], "end": eq.index[-1]}


if __name__ == "__main__":
    _px, _macro = _load_all()
    _rets = _px.pct_change(fill_method=None)
    _results = {}
    for _mode in NEWFOUND_MODE_REGISTRY:
        _cfg = NEWFOUND_MODE_REGISTRY[_mode]
        _w, _d = _build_weights(_px, _macro, _cfg)
        _r = _port_returns(_w, _px)
        _results[_mode] = _r
        _st = _stats(_r)
        _spy = _rets["SPY"].loc[_st["start"] : _st["end"]].dropna()
        _spy_st = _stats(_spy)
        print(
            f"{_mode}: {_st['start'].date()}->{_st['end'].date()} "
            f"CAGR={_st['cagr']:.2%} Sharpe={_st['sharpe']:.2f} "
            f"Vol={_st['vol']:.2%} MaxDD={_st['maxdd']:.2%} "
            f"signals={_d['n_rebalances']} "
            f"changed={_d['n_changes']} "
            f"first_sig={_d['first_signal'].date()} "
            f"last_sig={_d['last_signal'].date()}",
            flush=True,
        )
        print(
            f"   SPY same window: CAGR={_spy_st['cagr']:.2%} "
            f"Sharpe={_spy_st['sharpe']:.2f} Vol={_spy_st['vol']:.2%} "
            f"MaxDD={_spy_st['maxdd']:.2%}",
            flush=True,
        )
        _eq = (1.0 + _r).cumprod()
        _dd = _eq / _eq.cummax() - 1.0
        _tr = _dd.idxmin()
        _pk = _eq.loc[:_tr].idxmax()
        print(f"   worst episode: peak {_pk.date()} -> trough {_tr.date()} ({_dd.min():.2%})", flush=True)
        if _mode == "macro_cfnaI":
            _states = pd.Series(_d["states"]).dropna()
            print(f"   state counts (rebalance months): {_states.value_counts().to_dict()}", flush=True)
    _ew = _results["ew6"]
    for _mode in ["macro_cfnaI", "mom_6m", "macro_mom_blend"]:
        _m = pd.DataFrame({"a": _results[_mode], "b": _ew}).dropna()
        _ma = _m["a"].resample("ME").apply(lambda s: (1.0 + s).prod() - 1.0)
        _mb = _m["b"].resample("ME").apply(lambda s: (1.0 + s).prod() - 1.0)
        _sp = _ma - _mb  # exact monthly return spread vs EW6
        print(f"   {_mode} minus ew6: mean monthly {float(_sp.mean()):+.2%} (n={len(_sp)})", flush=True)
    print(
        "BLOG for comparison (MSCI USA factor indices, gross of fees): "
        "macro blended 10.2% / 14.1% / 0.76 (Nov 1997-Aug 2019); "
        "momentum 6m 9.1% / 13.2% / 0.75 (Dec 1998-Aug 2019); "
        "MSCI US Index 7.3% / 15.0% / 0.55. Our window is "
        "ETF-bound (from Jul 2013) and our macro arm is CFNAI-only "
        "(D1/D2) — compare gaps vs our own ew6, not absolute "
        "levels vs the blog.",
        flush=True,
    )
