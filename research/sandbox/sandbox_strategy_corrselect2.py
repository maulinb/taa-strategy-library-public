#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CORRELATION-SELECT ROUND 2: RANK PERSISTENCE, CORR-ADJUSTED RISK,
RANKING MECHANICS — original research (Maulin's ideas 3-5, 2026).

SOURCE:
  - Original research, NOT a paper replication. These experiments were
    proposed by Maulin (Oct 24, 2026) as ideas 3-5 from his
    correlation-and-ranking brainstorm, following ideas 1-2 which were
    built the same day as sandbox_strategy_corrselect.py (corrpen /
    corrclust). No paper is claimed, no published numbers are
    replicated, and no result below is attributable to any paper. The
    baseline being attacked is hqm_base (strategy_hqm.py, promoted
    Oct 24, 2026): 11.01% CAGR / 0.51 Sharpe / -58.83% MaxDD on the
    PIT S&P 500 panel, 2000+ window (see WHERE TO FIND RESULTS).
  - Replication status: original research. The signal, universe, and
    execution are copied exactly from strategy_hqm.py via
    sandbox_strategy_corrselect.py so that only the SELECTION /
    RANKING rule differs; any gap vs hqm_base is therefore a
    selection effect, not a signal, universe, or cost difference.
  - What was implemented: (3) rank persistence — score a name by its
    HQM percentile averaged over the last 3 or 6 monthly signals, or
    require top-50% HQM in >=2 of the last 3 signals; (4) momentum
    per unit of correlation-adjusted risk — HQM percentile divided by
    (1 + mean trailing correlation to the other top-20 names), and
    divided by (1 + trailing correlation to SPY); (5) ranking
    mechanics — winsorized (1%/99%) cross-sectional z-scores
    (plain and sector-neutral), decay-weighted multi-horizon
    percentiles (recent-heavy and distant-heavy), and turnover /
    cost-aware ranking (penalty for names not held at the prior
    signal). Three replication modes (persist_1m, decay_equal,
    costpen_0) must each reproduce hqm_base exactly on the 2000+
    window.
  - Deviations from hqm_base: selection/ranking rule only. Universe
    (PIT S&P 500 membership), four-horizon percentile score
    (21/63/126/252 trading days), 25th-percentile gate on every
    horizon, top-8 equal weight, monthly calendar-month-end signals,
    0.1% one-way slippage, and the daily post-decision weight
    engine are all identical to strategy_hqm.py. The regime overlay
    (hqm_regime) is NOT included: the question here is selection,
    not exposure.

ALGORITHM INTUITION:
  hqm_base's weakness is concentration: its top 8 by momentum score
  tend to come from one factor cohort, so they fall together
  (-58.83% MaxDD). Ideas 1-2 attacked that with correlation
  (corrclust_c70 cut the drawdown to -41.99% at 0.53pp CAGR cost,
  corrpen mostly did not). Ideas 3-5 attack three different
  suspicions about WHY the baseline fails:
  - (3) Persistence: a single-month HQM snapshot is noisy — a name
    can top the list on one hot month and then revert. Averaging
    the rank over 3-6 signals, or demanding repeated top-half
    finishes, should buy the names whose leadership is real and
    drop the one-month wonders. The bet: stability is signal, and
    the turnover saving is a free bonus.
  - (4) Correlation-adjusted risk: corrpen priced correlation as a
    subtractive penalty in score points, which is arbitrary in
    units. Dividing by (1 + correlation) prices it as risk: a
    name's momentum per unit of the correlation risk it adds. The
    SPY variant is the cheapest version of the same idea — a name
    highly correlated with the market adds little diversification,
    so its momentum must be stronger to earn a slot. The bet: a
    ratio is a better price of duplication than a subtraction.
  - (5) Ranking mechanics: the baseline's mean-of-percentiles is
    one arbitrary aggregation. Winsorized z-scores let the
    MAGNITUDE of returns matter again (percentiles throw magnitude
    away); decay weights test whether recent or distant momentum
    carries the signal; a turnover penalty tests whether the
    baseline's churn is itself a cost worth paying to avoid. The
    bet: at least one of these aggregations is closer to how
    momentum actually persists than the flat mean of percentiles.

WHEN IT WORKS / WHEN IT DOESN'T:
  Works when the failure it targets is the real failure: persistence
  works if one-month wonders are really what drag the baseline
  (names that spike into the top 8 and then mean-revert before the
  next rebalance); corr-adjusted risk works if the drawdown is
  really a correlation story (names that fall together because they
  load the same factor — the corrclust_c70 GFC result says this is
  partly true); winsorized z-scores work if return magnitude
  carries information percentiles discard (a 40% run should count
  for more than a 12% run that happens to rank the same); decay
  weights work if momentum's predictive horizon is really skewed
  recent or distant rather than flat; the turnover penalty works
  if the baseline's churn is mostly noise-trading rather than
  signal-following.
  Doesn't work when the target isn't the failure: persistence fails
  if leadership genuinely rotates fast (then averaging ranks is
  averaging stale news, and the stable gate keeps yesterday's
  winners into their reversal); corr-adjusted risk fails the same
  way corrpen did if correlation is coincident rather than
  causal in drawdowns; z-scores fail if return magnitude is mostly
  volatility (then winsorizing still lets the noisiest names
  dominate); decay weights fail if the flat mean was already the
  right aggregation (then any tilt is just a bet on one horizon);
  the turnover penalty fails if churn IS the signal (momentum
  leadership does rotate, and refusing to rotate is refusing the
  strategy). In a systemic crash none of these diversify anything:
  trailing correlations spike toward 1 for everything, so the
  corrisk denominators converge, persistence keeps the pre-crash
  leaders, and the turnover penalty keeps the names that are
  falling — all three can only avoid concentrating a fall further,
  never avoid it.

PAPER-UNIQUE ITEMS:
  - There is no paper, so there are no paper-unique items. Every
    parameter below is OUR spec, chosen a-priori before seeing
    results (see the tuning caveat in WHERE TO FIND RESULTS):
  - HQM score: percentile (0-100) on 21/63/126/252-day returns,
    mean percentile, gate at >=25th percentile on EVERY horizon
    (identical to strategy_hqm.py).
  - Trailing correlation: 252 trading days of daily returns ENDING
    AT the signal date (window [loc-251, loc] in panel coordinates),
    Pearson correlation. Columns with fewer than 126 valid daily
    returns in the window are dropped from the correlation step.
    Missing pairwise correlations are treated as 0 (no penalty, no
    adjustment) — a stated convention, not a data fill.
  - (3) Persistence: persist_3m = mean HQM percentile over the
    current signal and the prior 2 signals; persist_6m = mean over
    the current signal and the prior 5. A name must have a (gated)
    HQM score at EVERY signal in the window to be eligible — a
    name missing from any prior window signal is excluded, not
    averaged over fewer signals. Signals before enough history
    exists (the first 2 / 5 signals of the run) hold cash. The
    score histories use prior signals only, data <= each signal
    date. stable_gate: a name must have been top-50% (score >=
    median of the eligible scores) in at least 2 of the last 3
    signals including the current one; a signal where the name had
    no score counts as NOT top-50%. Survivors are ranked by the
    CURRENT HQM score, top 8. persist_1m = current signal only:
    the engine-replication mode, must equal hqm_base exactly.
  - (4) Correlation-adjusted risk, defined exactly BEFORE running:
    corrk_div: candidate set = top 20 eligible names by HQM score.
    For each candidate c, mean_corr(c) = mean trailing-252d
    correlation of c to the OTHER 19 names in the top 20.
    Adjusted score = HQM percentile(c) / (1 + mean_corr(c)).
    Rank adjusted scores descending, top 8. (A name ranked 21st by
    HQM cannot enter, however low its correlation — that is the
    specified formula, not an oversight.) corrk_spy: for every
    eligible name, corr_spy = trailing-252d Pearson correlation of
    its daily returns to SPY (SPY column of the panel; present —
    verified — so the mode is built, no proxy invented).
    Adjusted score = HQM percentile / (1 + corr_spy). Pairs with
    fewer than 126 overlapping valid daily returns get corr 0
    (stated convention). Rank adjusted scores descending, top 8.
    Denominator range: mean_corr / corr_spy in [-1, 1] in
    principle, typically 0.2-0.6, so the divisor is typically
    1.2-1.6 — a mild shrink, deliberately much weaker than the
    corrpen lambdas.
  - (5a) Winsorized z-scores: for each horizon, take the raw
    returns of the candidates (the same set the percentile frame
    is built on), winsorize cross-sectionally at the 1st/99th
    percentiles, convert to z-scores (mean 0, std 1, ddof=1;
    a horizon whose winsorized std is 0 or NaN contributes z=0
    to every name), then mean z across the four horizons. The
    >=25th-percentile gate is applied exactly as in HQM (on the
    percentile ranks, which winsorizing leaves unchanged except
    for ties at the clip points). Rank by mean z descending,
    top 8. rankwin_z_sect: identical, but winsorizing and
    z-scoring are done WITHIN sector groups from
    data/sp500_sectors.csv. CAVEAT (labeled, non-PIT): that file
    is a STATIC current snapshot (ticker -> sector, no dates),
    applied retrospectively to the whole 2000+ window. Sector
    assignments change rarely but do change (reclassifications),
    so the sector-neutral mode carries a mild look-ahead / label
    staleness that the cross-sectional mode does not. Names with
    no label go in an "Unknown" group; a group with fewer than 2
    names contributes z=0 to its members.
  - (5b) Decay-weighted percentiles: weighted mean of the four
    horizon percentiles. decay_recent weights (0.4, 0.3, 0.2, 0.1)
    on (21d, 63d, 126d, 252d); decay_distant (0.1, 0.2, 0.3,
    0.4); decay_equal (0.25, 0.25, 0.25, 0.25) = the mean of
    percentiles, i.e. the engine-replication mode, must equal
    hqm_base exactly. Same >=25th-percentile gate on every
    horizon, top 8 by weighted score. TIE-BREAK (diagnosed during
    the build): mean percentiles tie EXACTLY, so the 8th slot is
    decided by the sort's tie-break. decay_equal therefore uses
    pandas' default sort, identical to _hqm_scores; every other
    mode here uses kind="stable" as a stated tie-break choice.
  - (5c) Turnover / cost-aware ranking: score_adj = HQM
    percentile - penalty if the name was NOT held at the prior
    signal. Penalty 0 (costpen_0 = engine-replication mode, must
    equal hqm_base exactly), 5 (costpen_5), or 10 (costpen_10)
    percentile points. "Held at the prior signal" means in the
    picks of the immediately preceding SIGNAL (not the prior
    trading day). At the first signal there is no prior holding,
    so the penalty applies to every name equally (no ranking
    effect). Sorting is stable (kind="stable") with the HQM score
    as the implicit tiebreak, so costpen_0 reproduces hqm_base
    picks exactly.
  - Costs: 0.1% one-way slippage on traded notional at each signal,
    exactly as in strategy_hqm.py. No other costs.
  - NO-LOOK-AHEAD (explicit): every input to a signal — prices
    for the HQM returns, membership at the signal date, trailing
    correlations, rank histories (prior signals only), prior
    holdings, and SPY returns — uses data with timestamps <= the
    signal date only. Correlations are trailing, never full-sample,
    never same-month, never forward-filled across the signal date.
    The ONE labeled exception is the sector labels in
    rankwin_z_sect (static current snapshot, see above) — a label
    caveat, not a price look-ahead: no future PRICE is used
    anywhere.

DRAWDOWN ANATOMY:
  (Measured on the 2000+ slice; run 2026-10-24, 385 signals.
  Baseline hqm_base worst episode is the GFC. Window drawdowns
  below are peak-to-trough within the named calendar window.)
  - Baseline (persist_1m = hqm_base): MaxDD -58.83%, peak
    2007-10-18, trough 2009-05-28 (GFC). Window drawdowns:
    GFC -58.83%, COVID -43.29%, 2022 -32.64%.
  - persist_3m: MaxDD -64.91% — WORSE than baseline. Averaging
    over 3 signals keeps names through the start of a fall (the
    average is still high when the turn has happened) and the
    mode's worst episode is deeper than the baseline's.
  - persist_6m: MaxDD -55.20% — a 3.63pp cut vs baseline, but its
    holding correlation ROSE to 0.381 (highest in the set): the
    cut does not come from diversification. It comes from slower
    rotation (turnover 0.285 vs 0.522) — the mode holds through
    wobbles instead of churning into the falling cohort. The cut
    is consistent across episodes, not one window: GFC -53.04%
    vs -58.83%, COVID -36.99% vs -43.29%, 2022 -17.75% vs
    -32.64%. That consistency is more than a single-episode
    artefact — but persist_3m losing on every dimension keeps
    the tuning flag (see Verdict).
  - stable_gate: MaxDD -62.62% — worse than baseline. The gate
    rarely binds (turnover 0.509 vs 0.522), so it changes almost
    nothing; what it does change is slightly for the worse.
  - corrk_div: MaxDD -58.35% — essentially the baseline's
    drawdown (0.48pp better) despite holding correlation falling
    0.311 -> 0.224. Same lesson as corrpen: lower average holding
    correlation is not, by itself, drawdown protection. Windows:
    GFC -58.35%, COVID -43.08% (baseline -43.29%), 2022 -24.18%
    (baseline -32.64%) — the 2022 improvement is the only
    episode where the decorrelation shows up.
  - corrk_spy: MaxDD -62.26% — worse than baseline on return AND
    drawdown. Favouring low-market-correlation names loads the
    weaker momentum names, which fall harder.
  - rankwin_z: MaxDD -60.77% — worse than baseline. Return
    magnitude adds noise, not signal, on this universe.
  - rankwin_z_sect: MaxDD -55.28% — a 3.55pp cut, the second-best
    drawdown in the set, with the BEST CAGR (13.34%). The cut
    comes with forced cross-sector spread (within-sector z-scores
    cannot all pick the same hot sector). Windows: GFC -55.28%,
    COVID -42.82% (baseline -43.29%, barely better), 2022
    -22.62% (baseline -32.64%). Caveat: the sector labels are a
    static current snapshot (non-PIT, see PAPER-UNIQUE ITEMS), so
    part of the edge could be label information; a PIT sector
    rebuild is needed before trusting it.
  - decay_recent / decay_distant: -57.51% / -61.69%. Recent-heavy
    buys a 1.32pp drawdown cut for 0.44pp CAGR and the highest
    turnover in the set (0.560); distant-heavy is worst on all
    three numbers. The flat mean is the right aggregation here.
  - costpen_5 / costpen_10: -60.28% / -59.05%. Neither cuts the
    drawdown; costpen_10's CAGR edge (+0.77pp) comes with turnover
    nearly halved (0.381) but no risk compensation — the edge is
    a slower-rotation premium, not protection.

WHERE TO FIND RESULTS:
  - Baseline (strategy_hqm.py, PIT S&P 500, 2000+ window, 0.1%
    slippage): hqm_base 11.01% CAGR / 0.51 Sharpe / -58.83% MaxDD;
    hqm_regime 7.13% / 0.44 / -48.02%.
  - This file's results (same window, same stats convention:
    CAGR by calendar years, Sharpe = mean/std x sqrt(252), MaxDD
    from the equity curve; window = equity sliced to >= 2000-01-01
    and renormalized; run 2026-10-24, 385 signals; turnover =
    mean one-way traded notional per signal; holdcorr = mean
    pairwise trailing-252d correlation of holdings, averaged over
    signals; mean_n_2000 = mean picks on 2000+ signals = 8.00 for
    EVERY mode — all modes fill all 8 slots on every 2000+ signal):
    persist_1m   (replication): 2000+ 11.01% / 0.51 / -58.83%;
      turnover 0.522; holdcorr 0.311. Reproduces hqm_base EXACTLY.
    persist_3m: 2000+ 10.53% / 0.50 / -64.91%; turnover 0.362;
      holdcorr 0.333.
    persist_6m: 2000+ 11.86% / 0.58 / -55.20%; turnover 0.285;
      holdcorr 0.381.
    stable_gate: 2000+ 10.93% / 0.51 / -62.62%; turnover 0.509;
      holdcorr 0.317.
    corrk_div: 2000+ 12.24% / 0.58 / -58.35%; turnover 0.500;
      holdcorr 0.224.
    corrk_spy: 2000+ 7.56% / 0.42 / -62.26%; turnover 0.467;
      holdcorr 0.224.
    rankwin_z: 2000+ 11.13% / 0.49 / -60.77%; turnover 0.454;
      holdcorr 0.300.
    rankwin_z_sect: 2000+ 13.34% / 0.60 / -55.28%; turnover 0.461;
      holdcorr 0.268.
    decay_recent: 2000+ 10.57% / 0.50 / -57.51%; turnover 0.560;
      holdcorr 0.309.
    decay_distant: 2000+ 9.76% / 0.46 / -61.69%; turnover 0.467;
      holdcorr 0.314.
    decay_equal (replication): 2000+ 11.01% / 0.51 / -58.83%;
      turnover 0.522; holdcorr 0.311. Reproduces hqm_base EXACTLY.
    costpen_0 (replication): 2000+ 11.01% / 0.51 / -58.83%;
      turnover 0.522; holdcorr 0.311. Reproduces hqm_base EXACTLY.
    costpen_5: 2000+ 10.57% / 0.49 / -60.28%; turnover 0.450;
      holdcorr 0.310.
    costpen_10: 2000+ 11.78% / 0.53 / -59.05%; turnover 0.381;
      holdcorr 0.308.
    Full-window (1981-03-31 -> 2026-10-22) figures are in the
    __main__ output; the 2000+ window is the comparable one.
  - Verdict: no mode in this round SOLVES the drawdown problem
    the way corrclust_c70 did (-41.99%). The best drawdown cuts
    here are small (persist_6m -55.20%, rankwin_z_sect -55.28%)
    and both come with a tuning or data caveat. What this round
    DOES show, three times over, is that the baseline's churn is
    expensive and its aggregation is already near-optimal:
    persist_6m, costpen_10, and rankwin_z_sect all beat the
    baseline on CAGR while trading LESS — but persist_6m wins
    where persist_3m loses, and costpen_10 wins where costpen_5
    loses, so both are flagged as likely tuning artefacts by the
    rule in the tuning caveat, not findings. The flag on
    persist_6m is the weaker of the two: its drawdown cut is
    consistent across all three episodes (GFC/COVID/2022), which
    is more than a single-episode artefact — but the window
    length itself was one of only two values tried, and 6m
    winning while 3m loses on every dimension is exactly the
    pattern the flag is for. It needs an out-of-sample check, not
    a promotion. rankwin_z_sect is the most promising single mode
    on numbers (13.34% / 0.60 / -55.28%) but carries the non-PIT
    sector-label caveat and has no neighbour variant to check
    against — it needs a PIT sector rebuild and an out-of-sample
    check before it is anything more than a lead. corrk_div
    (12.24% / 0.58, holdcorr 0.224, no drawdown cut) is a
    PARTIAL: the ratio re-ranking buys return without buying
    protection, and its SPY sibling failing badly (7.56% / 0.42 /
    -62.26%, honest NEGATIVE) undercuts the ratio theory in its
    market-beta form. Honest NEGATIVES: corrk_spy, decay_distant,
    stable_gate (no effect — the gate barely binds), rankwin_z
    (magnitude adds noise). The flat mean of percentiles stands:
    neither decay tilt beats it on CAGR, and the turnover penalty
    only pays at one of two values.
  - Tuning caveat (read before quoting any mode): every parameter
    below is a small A-PRIORI grid — persistence windows (1/3/6),
    stable-gate (2-of-3, top-50%), corrisk formulas (fixed before
    running), winsorization (1%/99%), decay weights (two tilts +
    equal), turnover penalties (0/5/10). The grid was fixed before
    the run and NO parameter was changed after seeing results. Even
    so, all parameters were evaluated on the same 2000+ window
    they are judged on. No mode below is out-of-sample validated.
    A mode that wins only at one parameter value and loses at its
    neighbours (e.g. persist_3m up, persist_6m down; costpen_5 up,
    costpen_10 down) is a likely tuning artefact, not a finding.
    The untuned comparisons are the three replication modes, which
    must equal hqm_base by construction.
  - Spec: docs/specs/corrselect2.md.
  - Literature: none (original research; no paper to file).

MAINTENANCE NOTE FOR AI AGENTS:
  Modifying logic/thresholds/universe/rebalance/data MUST update the
  matching sections above; stale docs are worse than no docs. If in
  doubt, mark a section "needs review" rather than leaving it wrong.
"""

import os
import sys

import numpy as np
import pandas as pd

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from algo import Algo  # noqa: E402,F401  (imported for style parity)
from data.ensure_cache import ensure_cache  # noqa: E402
from result import AlgoResult  # noqa: E402,F401

DATA_SOURCES = {
    "yahoo": [],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["taa_prices.csv", "membership/sp500.csv"],
}

DATA_DIR = os.path.join(REPO_ROOT, "data")

HORIZONS = {"r1m": 21, "r3m": 63, "r6m": 126, "r1y": 252}
HORIZON_ORDER = ["r1m", "r3m", "r6m", "r1y"]
MIN_PCT = 25.0
TOP_N = 8
SLIPPAGE = 0.001
CORR_WINDOW = 252
CORR_MIN_OBS = 126
TOP20_N = 20


# ============================================================
# MODE REGISTRY
# ============================================================
CORRSELECT2_MODE_REGISTRY = {
    "persist_1m": {
        "label": "HQM score, current signal only (baseline replication of hqm_base)",
        "kind": "persist",
        "window": 1,
        "tickers": {},
    },
    "persist_3m": {
        "label": "Mean HQM percentile over current + prior 2 signals (all 3 required)",
        "kind": "persist",
        "window": 3,
        "tickers": {},
    },
    "persist_6m": {
        "label": "Mean HQM percentile over current + prior 5 signals (all 6 required)",
        "kind": "persist",
        "window": 6,
        "tickers": {},
    },
    "stable_gate": {
        "label": "Top-50% HQM in >=2 of last 3 signals, rank by current HQM",
        "kind": "stable_gate",
        "tickers": {},
    },
    "corrk_div": {
        "label": "HQM pct / (1 + mean trailing-252d corr to other top-20 names)",
        "kind": "corrk_div",
        "tickers": {},
    },
    "corrk_spy": {
        "label": "HQM pct / (1 + trailing-252d corr to SPY)",
        "kind": "corrk_spy",
        "tickers": {},
    },
    "rankwin_z": {
        "label": "Winsorized (1/99%) cross-sectional z-scores, mean across horizons",
        "kind": "rankwin_z",
        "tickers": {},
    },
    "rankwin_z_sect": {
        "label": "Winsorized z-scores within sector (static labels, non-PIT caveat)",
        "kind": "rankwin_z_sect",
        "tickers": {},
    },
    "decay_recent": {
        "label": "Decay-weighted percentiles 0.4/0.3/0.2/0.1 on 21/63/126/252d",
        "kind": "decay",
        "weights": (0.4, 0.3, 0.2, 0.1),
        "tickers": {},
    },
    "decay_distant": {
        "label": "Decay-weighted percentiles 0.1/0.2/0.3/0.4 on 21/63/126/252d",
        "kind": "decay",
        "weights": (0.1, 0.2, 0.3, 0.4),
        "tickers": {},
    },
    "decay_equal": {
        "label": "Equal-weighted percentiles (baseline replication of hqm_base)",
        "kind": "decay",
        "weights": (0.25, 0.25, 0.25, 0.25),
        "tickers": {},
    },
    "costpen_0": {
        "label": "HQM, no turnover penalty (baseline replication of hqm_base)",
        "kind": "costpen",
        "penalty": 0.0,
        "tickers": {},
    },
    "costpen_5": {
        "label": "HQM - 5pts if not held at prior signal",
        "kind": "costpen",
        "penalty": 5.0,
        "tickers": {},
    },
    "costpen_10": {
        "label": "HQM - 10pts if not held at prior signal",
        "kind": "costpen",
        "penalty": 10.0,
        "tickers": {},
    },
}
MODE_REGISTRY = CORRSELECT2_MODE_REGISTRY


def _load_pit_panel():
    taa_path = ensure_cache("taa_prices.csv")
    px = pd.read_csv(taa_path, index_col=0, parse_dates=True)
    px.index = pd.to_datetime(px.index).tz_localize(None).as_unit("ns")
    px = px[~px.index.duplicated(keep="first")].sort_index()
    px = px[px.index.dayofweek < 5]
    mem = pd.read_csv(os.path.join(DATA_DIR, "membership", "sp500.csv"))
    mem["date_added"] = pd.to_datetime(mem["date_added"]).dt.as_unit("ns")
    mem["date_removed"] = pd.to_datetime(mem["date_removed"], errors="coerce").dt.as_unit("ns")
    return px, mem


_SECTORS = None


def _load_sectors():
    """Static ticker -> sector map from data/sp500_sectors.csv.

    LABELED CAVEAT: this file is a current snapshot (no dates). It is
    applied retrospectively, so rankwin_z_sect carries mild label
    staleness / look-ahead in the LABELS only (no future prices).
    Names absent from the file map to "Unknown".
    """
    global _SECTORS
    if _SECTORS is None:
        path = os.path.join(DATA_DIR, "sp500_sectors.csv")
        if os.path.exists(path):
            df = pd.read_csv(path)
            _SECTORS = dict(zip(df["ticker"].astype(str), df["sector"].astype(str)))
        else:
            _SECTORS = {}
    return _SECTORS


def _signal_dates(px: pd.DataFrame) -> pd.DatetimeIndex:
    idx = pd.Series(1, index=px.index)
    sig = idx.resample("ME").last().index
    sig = sig[sig.isin(px.index)]
    vcount = px.notna().sum(axis=1)
    vmax = vcount.rolling(252, min_periods=1).max()
    keep = (vcount.reindex(sig) >= 0.5 * vmax.reindex(sig)).to_numpy()
    sig = sig[keep]
    return pd.DatetimeIndex(sorted(sig))


def _candidates_at(px, mem, t):
    m = mem[(mem["date_added"] <= t) & ((mem["date_removed"].isna()) | (mem["date_removed"] > t))]
    members = [x for x in m["ticker"].unique() if x in px.columns]
    return members


def _frames(px, signal_date, candidates):
    """HQM primitives at one signal date, identical to strategy_hqm.py.

    Returns (ret_df, pct_gated, scores): raw horizon returns for
    candidates valid on every horizon; percentile ranks (0-100) of
    those returns, gated to >=25th percentile on EVERY horizon;
    scores = gated mean percentile, descending. Empty inputs give
    empty frames (no picks) rather than an error.
    """
    empty_df = pd.DataFrame()
    empty_s = pd.Series(dtype=float)
    loc = px.index.get_loc(signal_date)
    if loc < HORIZONS["r1y"] + 1:
        return empty_df, empty_df, empty_s

    def _price_at(back: int) -> pd.Series:
        w = px.iloc[max(0, loc - back - 5) : loc - back + 1][candidates]
        return w.ffill().iloc[-1]

    p_now = _price_at(0)
    rets = {}
    for k, lag in HORIZONS.items():
        p_then = _price_at(lag)
        r = p_now / p_then - 1.0
        r = r[np.isfinite(r)]
        rets[k] = r
    ret_df = pd.DataFrame(rets).dropna()
    if ret_df.empty:
        return empty_df, empty_df, empty_s
    pct = ret_df.rank(pct=True) * 100.0
    qual = pct[pct.min(axis=1) >= MIN_PCT]
    if qual.empty:
        return ret_df, empty_df, empty_s
    scores = qual.mean(axis=1).sort_values(ascending=False)
    return ret_df, qual, scores


def _hqm_scores(px, signal_date, candidates):
    """HQM percentile scores, identical to strategy_hqm.py / corrselect."""
    return _frames(px, signal_date, candidates)[2]


def _trailing_corr(rets, px_index, signal_date, names):
    """Trailing 252-day daily-return Pearson correlation, lagged.

    Window is [loc-251, loc] in panel coordinates, i.e. daily returns
    with timestamps <= the signal date only. Columns with fewer than
    126 valid returns in the window are dropped. Missing pairwise
    values are filled with 0.0 (stated convention).
    """
    loc = px_index.get_loc(signal_date)
    if loc < CORR_WINDOW:
        return pd.DataFrame(index=names, columns=names, dtype=float)
    window = rets.iloc[loc - CORR_WINDOW + 1 : loc + 1][names]
    valid = window.notna().sum()
    keep = valid[valid >= CORR_MIN_OBS].index.tolist()
    if len(keep) < 2:
        return pd.DataFrame(index=names, columns=names, dtype=float)
    corr = window[keep].corr()
    return corr.fillna(0.0)


def _trailing_corr_spy(rets, px_index, signal_date, names):
    """Trailing 252-day Pearson correlation of each name to SPY.

    SPY is the panel's SPY column (verified present). Pairs with
    fewer than 126 overlapping valid daily returns get 0.0 (stated
    convention, via min_periods). Returns a Series indexed by names.
    """
    out = pd.Series(0.0, index=list(names), dtype=float)
    if "SPY" not in rets.columns:
        return out
    loc = px_index.get_loc(signal_date)
    if loc < CORR_WINDOW:
        return out
    cols = [n for n in names if n in rets.columns] + ["SPY"]
    window = rets.iloc[loc - CORR_WINDOW + 1 : loc + 1][cols]
    corr = window.corr(min_periods=CORR_MIN_OBS)
    if "SPY" not in corr.columns:
        return out
    s = corr["SPY"].drop(labels=["SPY"], errors="ignore")
    return s.reindex(list(names)).fillna(0.0)


def _winsor_z(ret_df, pct_gated, sector_map=None):
    """Winsorized (1%/99%) z-scores, mean across horizons.

    ret_df: raw horizon returns (candidates valid on all horizons).
    pct_gated: gated percentile frame — its index is the eligible set
    (gate applied exactly as in HQM). If sector_map is given,
    winsorizing and z-scoring are done WITHIN each sector group
    (names absent from the map -> "Unknown" group; groups with <2
    names contribute z=0). Returns a Series of mean z, descending.
    """
    if ret_df.empty or pct_gated.empty:
        return pd.Series(dtype=float)
    cols = [c for c in HORIZON_ORDER if c in ret_df.columns]
    z = pd.DataFrame(index=ret_df.index, columns=cols, dtype=float)
    if sector_map is None:
        groups = {"all": ret_df.index.tolist()}
    else:
        groups = {}
        for name in ret_df.index:
            g = sector_map.get(name, "Unknown")
            groups.setdefault(g, []).append(name)
    for _g, members in groups.items():
        if len(members) < 2:
            z.loc[members, cols] = 0.0
            continue
        sub = ret_df.loc[members, cols]
        for c in cols:
            lo, hi = sub[c].quantile(0.01), sub[c].quantile(0.99)
            w = sub[c].clip(lower=lo, upper=hi)
            sd = w.std(ddof=1)
            if sd is None or not np.isfinite(sd) or sd == 0:
                z.loc[members, c] = 0.0
            else:
                z.loc[members, c] = (w - w.mean()) / sd
    mean_z = z.mean(axis=1)
    mean_z = mean_z.reindex(pct_gated.index).dropna()
    return mean_z.sort_values(ascending=False, kind="stable")


def _persist_picks(score_hist, window, top_n=TOP_N):
    """Mean HQM percentile over the last `window` signals.

    score_hist: list of gated score Series in signal order, the last
    element being the CURRENT signal's scores. A name must have a
    score at EVERY signal in the window (dropna) — missing from any
    prior window signal means excluded, not averaged over fewer.
    Fewer than `window` signals of history -> no picks (cash).
    window == 1 returns the current scores' top_n unchanged.
    """
    if not score_hist:
        return []
    if window == 1:
        return score_hist[-1].head(top_n).index.tolist()
    if len(score_hist) < window:
        return []
    df = pd.concat(score_hist[-window:], axis=1).dropna()
    if df.empty:
        return []
    return df.mean(axis=1).sort_values(ascending=False, kind="stable").head(top_n).index.tolist()


def _stable_gate_picks(score_hist, top_n=TOP_N):
    """Top-50% HQM in >=2 of the last 3 signals, rank by current HQM.

    Top-50% at a signal = score >= median of that signal's eligible
    scores. A signal where the name had no score counts as NOT
    top-50%. Survivors are ranked by the CURRENT signal's HQM score.
    """
    if not score_hist:
        return []
    current = score_hist[-1]
    if current.empty:
        return []
    hist3 = score_hist[-3:]
    counts = pd.Series(0, index=current.index, dtype=int)
    for s in hist3:
        if s.empty:
            continue
        med = s.median()
        hit = s[s >= med].index
        counts.loc[counts.index.intersection(hit)] += 1
    survivors = counts[counts >= 2].index.tolist()
    if not survivors:
        return []
    return current.reindex(survivors).sort_values(ascending=False, kind="stable").head(top_n).index.tolist()


def _corrk_div_picks(scores, corr, top_n=TOP_N):
    """HQM pct / (1 + mean corr to the other top-20 names).

    Candidate set = top 20 by HQM. Missing pairwise correlations are
    0 (stated convention); a candidate absent from the corr matrix
    gets mean_corr 0 (no adjustment).
    """
    if scores.empty:
        return []
    top20 = scores.head(TOP20_N).index.tolist()
    adj = {}
    for c in top20:
        cs = [corr.at[c, o] for o in top20 if o != c if c in corr.index and o in corr.columns]
        mean_corr = float(np.mean(cs)) if cs else 0.0
        adj[c] = float(scores[c]) / (1.0 + mean_corr)
    adj_s = pd.Series(adj).sort_values(ascending=False, kind="stable")
    return adj_s.head(top_n).index.tolist()


def _corrk_spy_picks(scores, spy_corr, top_n=TOP_N):
    """HQM pct / (1 + trailing corr to SPY), ranked descending."""
    if scores.empty:
        return []
    adj = scores / (1.0 + spy_corr.reindex(scores.index).fillna(0.0))
    return adj.sort_values(ascending=False, kind="stable").head(top_n).index.tolist()


def _decay_picks(pct_gated, weights, top_n=TOP_N):
    """Weighted mean of the four horizon percentiles.

    Equal weights route through the plain mean sorted with the
    DEFAULT sort (the identical code path as _hqm_scores) so
    decay_equal reproduces hqm_base exactly. This is the same
    quantity, not a different rule. DIAGNOSED, first attempt: a
    stable sort (kind="stable") read 11.07% vs 11.01% CAGR. The
    picks differed on 31 of 385 signals — mean percentiles tie
    EXACTLY (rank-based percentiles), so the tie-break at the 8th
    slot decides between two equal-scoring names (e.g. DOV vs BKR,
    1996-04-30). pandas' default quicksort and a stable sort break
    those ties differently. The replication modes therefore use the
    default sort, exactly as _hqm_scores does; every other mode in
    this file uses kind="stable" as a stated tie-break choice.
    """
    if pct_gated.empty:
        return []
    w = np.array(weights, dtype=float)
    if np.all(w == w[0]):
        return pct_gated[HORIZON_ORDER].mean(axis=1).sort_values(ascending=False).head(top_n).index.tolist()
    weighted = (pct_gated[HORIZON_ORDER] * w).sum(axis=1)
    return weighted.sort_values(ascending=False, kind="stable").head(top_n).index.tolist()


def _costpen_picks(scores, prev_sel, penalty, top_n=TOP_N):
    """HQM pct - penalty if not held at the prior signal.

    penalty == 0 returns the current top_n unchanged (exact
    replication of hqm_base, no re-sort).
    """
    if scores.empty:
        return []
    if penalty == 0.0:
        return scores.head(top_n).index.tolist()
    held = set(prev_sel or [])
    adj = scores.copy()
    not_held = [n for n in adj.index if n not in held]
    adj.loc[not_held] = adj.loc[not_held] - penalty
    return adj.sort_values(ascending=False, kind="stable").head(top_n).index.tolist()


class CorrSelect2Results:
    def __init__(self, B, X, equity, picks, diagnostics):
        self.B = B
        self.X = X
        self.equity = equity
        self.picks = picks
        self.diagnostics = diagnostics


class CorrSelect2(Algo):
    """CorrSelect round 2: persistence, corr-adjusted risk, ranking
    mechanics (original research)."""

    PIT_MANAGED_UNIVERSE = True

    def __init__(
        self,
        kind: str = "persist",
        window: int = 1,
        weights=None,
        penalty: float = 0.0,
        mode: str = "persist_1m",
        **kwargs,
    ):
        super().__init__(min_history_days=HORIZONS["r1y"] + 5, **kwargs)
        self.kind = kind
        self.window = window
        self.weights = weights
        self.penalty = penalty
        self.mode = mode
        self.config = CORRSELECT2_MODE_REGISTRY[mode].copy()
        self.config["tickers"] = dict(self.config["tickers"])
        self.tickers = dict(self.config["tickers"])

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "CorrSelect2":
        key = mode.lower()
        if key not in CORRSELECT2_MODE_REGISTRY:
            raise ValueError(f"Unknown CorrSelect2 mode: {mode}")
        cfg = CORRSELECT2_MODE_REGISTRY[key].copy()
        cfg["tickers"] = dict(cfg["tickers"])
        kwargs.pop("mode", None)
        return CorrSelect2(
            kind=cfg["kind"],
            window=cfg.get("window", 1),
            weights=cfg.get("weights"),
            penalty=cfg.get("penalty", 0.0),
            mode=key,
            **kwargs,
        )

    def run(self, price_df: pd.DataFrame = None) -> CorrSelect2Results:
        px, mem = _load_pit_panel()
        cols = px.columns
        rets = px.pct_change(fill_method=None)
        sig_dates = _signal_dates(px)
        sig_dates = sig_dates[sig_dates >= px.index[HORIZONS["r1y"] + 5]]
        first_sig = sig_dates[0]
        daily_idx = px.index[px.index >= first_sig]
        sig_set = set(sig_dates)

        work_cols = list(cols) + ["CASH"]
        rets_full = rets.copy()
        rets_full["CASH"] = 0.0

        score_hist = []  # gated HQM score Series per signal, in order
        prev_sel = []  # picks at the immediately preceding signal
        sectors = _load_sectors() if self.kind == "rankwin_z_sect" else None

        cur = pd.Series(0.0, index=work_cols)
        B_rows, picks, costs, hold_corrs = [], {}, {}, []
        for t in daily_idx:
            r_t = rets_full.loc[t].fillna(0.0)
            rp = float((cur * r_t).sum())
            denom = 1.0 + rp
            cur = cur * (1.0 + r_t) / denom if denom > 1e-12 else pd.Series(0.0, index=work_cols)
            if t in sig_set:
                cands = _candidates_at(px, mem, t)
                ret_df, pct_gated, scores = _frames(px, t, cands)
                score_hist.append(scores)
                if scores.empty:
                    sel = []
                elif self.kind == "persist":
                    sel = _persist_picks(score_hist, self.window)
                elif self.kind == "stable_gate":
                    sel = _stable_gate_picks(score_hist)
                elif self.kind == "corrk_div":
                    corr = _trailing_corr(rets, px.index, t, scores.head(TOP20_N).index.tolist())
                    sel = _corrk_div_picks(scores, corr)
                elif self.kind == "corrk_spy":
                    spy_corr = _trailing_corr_spy(rets, px.index, t, scores.index.tolist())
                    sel = _corrk_spy_picks(scores, spy_corr)
                elif self.kind == "rankwin_z":
                    z = _winsor_z(ret_df, pct_gated, sector_map=None)
                    sel = z.head(TOP_N).index.tolist()
                elif self.kind == "rankwin_z_sect":
                    z = _winsor_z(ret_df, pct_gated, sector_map=sectors)
                    sel = z.head(TOP_N).index.tolist()
                elif self.kind == "decay":
                    sel = _decay_picks(pct_gated, self.weights)
                elif self.kind == "costpen":
                    sel = _costpen_picks(scores, prev_sel, self.penalty)
                else:
                    raise ValueError(f"Unknown kind: {self.kind}")
                picks[str(t.date())] = sel
                # Holding-correlation diagnostic: pairwise trailing
                # corr among the picks only (pairwise values are the
                # same as from the full eligible-universe matrix).
                if len(sel) >= 2:
                    corr_h = _trailing_corr(rets, px.index, t, sel)
                    vals = [
                        corr_h.at[a, b]
                        for i, a in enumerate(sel)
                        for b in sel[i + 1 :]
                        if a in corr_h.index and b in corr_h.columns
                    ]
                    if vals:
                        hold_corrs.append(float(np.mean(vals)))
                # Slot sizing: each pick occupies one of 8 equal slots
                # at 1/8 weight; unfilled slots are cash (no gross-up).
                new_w = pd.Series(0.0, index=work_cols)
                n = len(sel)
                if n:
                    new_w[sel] = 1.0 / TOP_N
                new_w["CASH"] = 1.0 - (n / TOP_N if n else 0.0)
                turnover = float((new_w - cur).abs().sum()) / 2.0
                costs[str(t.date())] = turnover
                cur = new_w
                prev_sel = sel
            B_rows.append(cur.copy())

        B = pd.DataFrame(B_rows, index=daily_idx, columns=work_cols)
        port_ret = (B.shift(1) * rets_full.loc[daily_idx]).sum(axis=1).fillna(0.0)
        cost_s = pd.Series(costs).reindex(pd.Index([str(d.date()) for d in daily_idx]), fill_value=0.0)
        cost_s.index = daily_idx
        port_ret = port_ret - SLIPPAGE * cost_s
        equity = (1.0 + port_ret).cumprod()
        X = 1.0 + rets.fillna(0.0)
        diagnostics = {
            "mean_oneway_turnover": float(np.mean(list(costs.values()))) if costs else 0.0,
            "mean_holding_pairwise_corr": float(np.mean(hold_corrs)) if hold_corrs else float("nan"),
            "n_signals": len(picks),
            "mean_n_picks": float(np.mean([len(v) for v in picks.values()])) if picks else 0.0,
        }
        return CorrSelect2Results(B=B, X=X, equity=equity, picks=picks, diagnostics=diagnostics)


__all__ = ["CorrSelect2", "CORRSELECT2_MODE_REGISTRY", "MODE_REGISTRY", "CorrSelect2Results"]


def _stats(eq: pd.Series, freq: int = 252):
    eq = eq.dropna()
    yrs = (eq.index[-1] - eq.index[0]).days / 365.25
    cagr = float(eq.iloc[-1] ** (1.0 / yrs) - 1.0) if yrs > 0 else 0.0
    r = eq.pct_change().dropna()
    vol = r.std()
    sharpe = float(r.mean() / vol * np.sqrt(freq)) if vol > 0 else 0.0
    maxdd = float((eq / eq.cummax() - 1.0).min())
    return cagr, sharpe, maxdd


if __name__ == "__main__":
    for _mode in CORRSELECT2_MODE_REGISTRY:
        _res = CorrSelect2.from_registry(_mode).run()
        _eq = _res.equity
        _c, _sh, _dd = _stats(_eq)
        _eq2000 = _eq[_eq.index >= "2000-01-01"]
        _eq2000 = _eq2000 / _eq2000.iloc[0]
        _c2, _sh2, _dd2 = _stats(_eq2000)
        _d = _res.diagnostics
        _n2000 = [len(v) for k, v in _res.picks.items() if k >= "2000-01-01"]
        _mean_n2000 = float(np.mean(_n2000)) if _n2000 else 0.0
        print(
            f"{_mode}: full {_eq.index[0].date()}->{_eq.index[-1].date()} "
            f"CAGR={_c:.2%} Sharpe={_sh:.2f} MaxDD={_dd:.2%} | "
            f"2000+ CAGR={_c2:.2%} Sharpe={_sh2:.2f} MaxDD={_dd2:.2%} | "
            f"turnover={_d['mean_oneway_turnover']:.3f} "
            f"holdcorr={_d['mean_holding_pairwise_corr']:.3f} "
            f"mean_n_picks={_d['mean_n_picks']:.2f} "
            f"mean_n_2000={_mean_n2000:.2f} "
            f"n={_d['n_signals']}",
            flush=True,
        )
