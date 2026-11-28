#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Source: Decision Moose (decisionmoose.com), the MooseCalls weekly
    newsletter. The author is named as Bill Dirlam by third-party
    write-ups (Red Dirt Trader blog, 2008; Quantocracy's summary of the
    CXO review); the site's own first-person pages are signed "Bill".
    The flagship is the Global Index Model ("Index Moose").
  - Key public pages (fetched live 2026-11-24; captures saved under
    docs/literature/web/decisionmoose/):
    * https://decisionmoose.com/global-index-model — model description,
      indicator definitions, the current 11/22/2026 strategy table
      (CI% / TS+ / RSI / PMO per asset), and the site's published
      annual-return table for Index Moose vs AOA/AOM buy-and-hold
      (2017-2026 YTD).
    * http://decisionmoose.com/moosemodels — the three models, the
      seven-ETF Global Index universe, and the four-step method:
      rank by CI -> compare to cash -> switch when the signal changes
      -> follow the signal.
    * https://www.cxoadvisory.com/economic-indicators/the-decision-moose-asset-allocation-framework/
      — CXO Advisory (Steve LeCompte, Oct 25, 2019): independent
      evaluation of the service's PUBLISHED SWITCH HISTORY,
      8/30/1996-9/30/2019 (the OLD nine-asset-class framework):
      gross CAGR 15.9% vs SPY 8.7%; MaxDD -24.5% (3/7/14-6/24/16,
      measured on switch dates) vs SPY -42.9%; 5.3-7.5 switches/yr;
      marked underperformance vs SPY over the last 10 and 5 years of
      that window; outperformance concentrated in US equity bear
      markets; beta 0.38, R^2 ~0.15 vs SPY.
  - What the source PUBLISHES about the rules (Global Index Model):
    1. Universe of seven ETFs: SPY (US large), IWM (US small), EFA
       (developed), EEM (emerging), SGOV (short US income = cash),
       EDV (very long US bonds), GLD (gold). 100% in a single asset.
    2. Daily signals, published weekly (Friday newsletter). Each week
       every asset is scored on four dimensions: CI%, TS+, RSI, PMO.
    3. CI% (Confidence Index) is the PRIMARY signal: "rooted in their
       (smoothed) rate of change (ROC) over a period of approximately
       six months"; "a composite of its relative rank among peers and
       its Technical Strength (TS) reading" (MooseModels page).
       Positive CI% = uptrend, negative = downtrend. "The model
       rotates into whichever asset has the highest CI% each week."
    4. TS+ (Technical Strength) "combines several moving averages and
       regression analysis"; TS+ above 60% is bullish, below 40%
       bearish.
    5. RSI is the standard 14-day oscillator; PMO is the (DecisionPoint)
       Price Momentum Oscillator — a twice-smoothed rate of change
       oscillating around zero; positive = uptrend. RSI and PMO
       "confirm the primary signals and assist in switch timing".
    6. Cash hurdle: "The top-ranked asset above the cash yield gets the
       allocation. When nothing clears cash, you sit in cash."
    7. Stop-loss: the holding is kept "until another asset surpasses it
       or until it triggers a stop-loss using a standard 20-day
       price-channel". Current-strategy narrative (11/22/2026): the
       model holds Cash (SGOV) since 11/02/2026; SPY is still #1 by CI
       but was rejected because TS+ < 60, PMO < 0 and deteriorating,
       RSI < 50 ("bearish"), and SPY "triggered a third 20-day low
       (stop-loss) on 11/2/2026"; cash was "the only bullish timing
       choice with a positive PMO".
    8. Switches are "typically a handful per year".
  - Published performance claims (the site's own table, Global Index
    Model page): Index Moose annual returns 2017 +9.0%, 2018 +5.1%,
    2019 -6.5%, 2020 +13.2%, 2021 +11.7%, 2022 -16.3%, 2023 +3.6%,
    2024 +5.5%, 2025 +58.7%, 2026 YTD +19.2%. On the Demoostify page
    the author claims the original Index Moose "worked well for
    16 years, returning close to 30% a year" (pre-2009 era claim).
  - Status: LABELED RECONSTRUCTION. The allocation architecture, the
    universe, the weekly cadence, the CI-is-primary ranking, the cash
    hurdle, the TS+ 60% bullish threshold, the PMO sign test, and the
    20-day channel stop are all published (above). The EXACT formulas
    for CI% and TS+ are proprietary and NOT published — the site gives
    ingredients, not equations. Where this file fills a gap it does so
    with an explicitly labelled INFERENCE (D1-D6 below), picked on
    principle from the published ingredients and NEVER tuned to
    force-match the service's track record (per Maulin's standing
    clarification, 2026-11-21). The service's historical switch record
    (which CXO evaluated) is the product of the proprietary formulas
    plus the older nine-asset universe, so it cannot be reproduced
    from the published description; validation below is therefore
    against the site's published ANNUAL returns for the current model
    (2017-2025) and against buy-and-hold, not against CXO's
    1996-2019 figures (different universe, different formula vintage).
  - INFERENCES (each is ours, not published):
    D1 CI proxy: CI% is reconstructed as the 126-trading-day rate of
       change of an EMA(10)-smoothed adjusted close ("smoothed ROC
       over approximately six months"). The published CI% is a
       relative, roughly -100..+100 scaled score blending peer rank
       and TS; only the RANKING it induces is used here, and our
       ranking statistic is the raw smoothed ROC itself. The exact
       scaling/blend is unpublished.
    D2 Smoothing: EMA span 10 for the ROC base series — the source
       says "smoothed" without a parameter.
    D3 TS+ proxy: a transparent 0-100 score from the published
       ingredients (moving averages + regression): 20 points each for
       Close > SMA20, Close > SMA50, Close > SMA200, SMA50 > SMA200,
       and a positive 126-session log-price regression slope. The 60%
       bullish threshold applied to it IS published; the composition
       is ours.
    D4 PMO: the standard published DecisionPoint formula — 10-day ROC
       x 10, exponentially smoothed with factor 2/35, then 2/20. Only
       its sign is used (published usage).
    D5 Gate thresholds: the gated modes require TS+ >= 60 (published),
       PMO > 0 (published), and RSI >= 50 (the site's own narrative
       calls RSI < 50 "bearish" when rejecting SPY on 11/22/2026).
       The published text says RSI/PMO "confirm" and "assist in switch
       timing" without a formal gate; formalising them as a gate is
       our reconstruction of the 11/22/2026 decision narrative. The
       narrative supports TWO readings, so both are implemented as
       separate modes and neither is tuned: (a) WALK — walk down the
       CI ranking and take the first asset passing the gate ("no
       other choices with both a positive CI and PMO" implies the
       others were considered); (b) LEADER — only the CI leader is
       eligible; if it fails the gate the model sits in cash (the
       narrative's outcome: leader rejected -> cash, and the
       service's "handful of switches per year" fits this reading's
       inertia better).
    D6 Cash leg: the site's cash asset is SGOV; the repo panel has no
       SGOV (inception 2020), so the cash leg is BIL (the house T-bill
       ETF; adjusted close earns the T-bill yield). The weekly
       decision day is the last trading day of each ISO week (the
       newsletter is weekly, published Friday).

ALGORITHM INTUITION:
  A "hottest hand" weekly rotation: rank seven global asset classes by
  a ~6-month smoothed momentum score (CI), own the single best one at
  100%, and let cash compete for the slot. The bet is that
  intermediate-term momentum leadership persists for weeks at a time
  and that being fully invested in whichever of stocks / bonds / gold
  is leading — or in cash when nothing is — beats a static mix. The
  gated variants add the service's own confirmation layer: leadership
  alone is not enough, the leader must also be technically bullish
  (TS+ >= 60) with short-term momentum confirming (PMO > 0, RSI >= 50);
  if no asset passes, sit in cash. The stop variant adds the published
  20-day channel stop-loss: a holding that prints a new 20-day closing
  low mid-week is cut to cash until the next weekly decision.

WHEN IT WORKS / WHEN IT DOESN'T:
  - Works: trending bear markets and regime breaks, where leadership
    rotates decisively into bonds/gold/cash and stays there (CXO:
    outperformance concentrates in US equity bear markets; the two
    largest historical trades were gold 2001-02 +94.8% and Asian
    stocks late 2003 +46.6% — old universe). Gold-led years flatter
    the current model: the site's own table shows +58.7% for 2025,
    "due to the inclusion of Gold".
  - Doesn't: long one-way equity bull markets, where a fully-invested
    SPY beats any rotation that spends time elsewhere (CXO: marked
    underperformance vs SPY over the 10 and 5 years to Sep 2019, with
    a deteriorating alpha trend). Choppy sideways markets whipsaw a
    top-1 weekly ranking; the cash hurdle and the gate are the
    service's mitigations. A single-asset 100% concentration also
    means the model's drawdown is whatever the current leader does
    between weekly checks (plus the stop variant's mid-week cut).

PAPER-UNIQUE ITEMS:
  - Seven-ETF universe with a very-long-bond rung (EDV, ~30y zero-ish
    duration) rather than an aggregate bond fund, and SGOV as an
    in-universe cash competitor rather than an external default.
  - CI is a RELATIVE score (peer rank + technical strength blend),
    not a raw momentum number; the published table's CI% spans
    roughly -100..+100 with the leader normalised to 100%.
  - The 13-week and 26-week returns are called out on the model page
    as "key metrics in the model" — consistent with the ~6-month ROC
    at the heart of CI.
  - A discretionary-sounding but rule-stated stop: repeated new
    20-day lows ("a third 20-day low") triggered the Nov 2026 exit to
    cash even though SPY still ranked #1 on CI.
  - The service also runs TSP and USES (US equity strategy) models on
    the same CI methodology — NOT implemented here (different
    universes; USES needs factor ETFs, TSP needs TSP funds).

DRAWDOWN ANATOMY:
  - Published (CXO, old framework, switch-date sampling): MaxDD
    -24.5%, 3/7/2014-6/24/2016 — a two-year grind, not a crash: the
    model bled through the 2014-16 chop while SPY's worst episode of
    the era was shallower on switch dates. Note CXO's caveat that
    switch-date sampling understates intra-holding drawdowns.
  - Published (site's annual table): 2022 -16.3% and 2019 -6.5% are
    the losing years of the current model — 2022 shows the ladder
    does NOT dodge a simultaneous stock/bond bear; it lost about what
    a moderate buy-and-hold lost (AOM -16.4%).
  - Ours (observed, build run 2026-11-24, window 2008-08-01 ->
    2026-11-19): dm_gim_ci worst episode -31.91% (peak 2018-01-26,
    trough 2020-03-19, recovered 2021-01-06) — the mode sat in EDV
    through the March 2020 liquidity crash, when the very-long-bond
    rung itself cratered; second-worst -31.51% (peak 2008-12-26,
    trough 2009-05-01) across the GFC tail and the spring-2009
    rotation. The gated variants are WORSE, not better: a slow
    -44.93% peak-to-trough grind (2015-01-30 -> 2022-12-19) for
    dm_gim_ci_gate — the hard gate (D5) churns the holding
    (17-20 switches/yr vs the service's handful) and bleeds in chop,
    evidence that the service's TS is blended INSIDE CI (as the
    MooseModels page states) rather than applied as a separate hard
    gate. Mechanism: single-asset concentration — the drawdown is
    whatever the current leader does between weekly decisions.

WHERE TO FIND RESULTS:
  - Build report: ~/workspace/goals/full-strategy-library-run-and-ranked-results/hidden_files/decisionmoose_build_2026-11-24.md
    (rules as pinned, our figures vs the site's published annual
    returns 2017-2025, verdict, current signal).
  - Source captures: docs/literature/web/decisionmoose/ (source.md
    with verbatim claims, page copies of the model pages and of the
    CXO Advisory evaluation).
  - Spec: docs/specs/decisionmoose.md.
  - Standalone run: `python3 research/sandbox/sandbox_strategy_decisionmoose.py`
    prints per-mode CAGR/Sharpe/MaxDD, the calendar-year comparison
    against the site's published Index Moose returns, and the current
    signal.
  - Paper map row: added only if/when promoted to
    strategy_decisionmoose.py.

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
from dataclasses import dataclass

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(os.path.dirname(HERE))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from algo import Algo  # noqa: E402,F401  (imported for style parity)
from result import AlgoResult  # noqa: E402
from taa_common.metrics import perf_stats  # noqa: E402,F401

# Per-algorithm parameters — the single place to update rules.
# Universe (decisionmoose.com/moosemodels, verbatim order): US large,
# US small, developed, emerging, cash, very long bonds, gold. The
# site's cash ETF is SGOV; the repo panel carries BIL instead (D6).
UNIVERSE = ["SPY", "IWM", "EFA", "EEM", "EDV", "GLD"]
CASH = "BIL"
ROC_DAYS = 126  # ~6 months (published: "approximately six months")
SMOOTH_SPAN = 10  # D2: EMA span for the smoothed ROC base series
TS_BULLISH = 60.0  # published TS+ bullish threshold
COST = 0.0  # CXO evaluates the service gross; we run gross too.
LAST_CLOSE = "2026-11-19"  # Nov 20 rows are partial intraday bars.

# The site's published annual returns for Index Moose (Global Index
# Model page, captured 2026-11-24) — validation targets, NOT inputs.
PUBLISHED_ANNUAL = {
    2017: 0.090,
    2018: 0.051,
    2019: -0.065,
    2020: 0.132,
    2021: 0.117,
    2022: -0.163,
    2023: 0.036,
    2024: 0.055,
    2025: 0.587,
}


def _load_panel(tickers) -> pd.DataFrame:
    """Adjusted closes from the repo panel, truncated to the last
    settled close. BIL adjusted close grows with the T-bill yield,
    so the cash leg earns yield (no zero-yield placeholder).
    NOTE: the panel index carries weekend/holiday rows where every
    ticker is NaN — those rows are dropped and the rest forward-
    filled, otherwise any rolling mean is NaN everywhere (a 20-row
    window always spans a weekend)."""
    px = pd.read_csv(
        os.path.join(REPO_ROOT, "data", "taa_prices.csv"),
        index_col=0,
        parse_dates=True,
    ).sort_index()
    px = px[tickers].loc[:LAST_CLOSE]
    px = px.dropna(how="all").ffill()
    return px


def _week_ends(idx: pd.DatetimeIndex) -> list:
    """Last trading day of each ISO week (the weekly decision day;
    the MooseCalls newsletter is weekly, published Friday)."""
    iso = idx.isocalendar()
    key = pd.Series(iso["year"] * 100 + iso["week"], index=idx)
    out = []
    for _, grp in pd.Series(index=idx).groupby(key.values):
        out.append(grp.index.max())
    return sorted(out)


def _rsi_wilder(close: pd.Series, days: int = 14) -> pd.Series:
    """Standard Wilder RSI (published: 'RSI is a 14-day momentum
    oscillator')."""
    delta = close.diff()
    gain = delta.clip(lower=0.0)
    loss = -delta.clip(upper=0.0)
    avg_gain = gain.ewm(alpha=1.0 / days, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1.0 / days, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0.0, np.nan)
    rsi = 100.0 - 100.0 / (1.0 + rs)
    return rsi.where(avg_loss > 0, 100.0)


def _pmo(close: pd.Series) -> pd.Series:
    """DecisionPoint Price Momentum Oscillator (D4 — the standard
    published formula): 10-day ROC x 10, exponentially smoothed with
    factor 2/35, then with factor 2/20. Oscillates around zero;
    positive = uptrend (published usage: sign only)."""
    roc = (close / close.shift(10) - 1.0) * 10.0
    s1 = roc.ewm(alpha=2.0 / 35.0, adjust=False).mean()
    return s1.ewm(alpha=2.0 / 20.0, adjust=False).mean()


def _ts_proxy(close: pd.Series) -> pd.Series:
    """TS+ reconstruction (D3 — composition is OURS; the published
    ingredients are 'several moving averages and regression
    analysis', the published bullish threshold is 60). Five equally
    weighted checks of 20 points: Close > SMA20, Close > SMA50,
    Close > SMA200, SMA50 > SMA200, and a positive 126-session
    log-price regression slope (sign via rolling correlation with
    time)."""
    sma20 = close.rolling(20).mean()
    sma50 = close.rolling(50).mean()
    sma200 = close.rolling(200).mean()
    t = pd.Series(np.arange(len(close), dtype=float), index=close.index)
    slope_pos = np.log(close).rolling(ROC_DAYS).corr(t) > 0
    checks = [
        (close > sma20).astype(float),
        (close > sma50).astype(float),
        (close > sma200).astype(float),
        (sma50 > sma200).astype(float),
        slope_pos.astype(float),
    ]
    return 20.0 * sum(checks)


def _indicators(prices: pd.DataFrame) -> dict:
    """Per-asset indicator frames on the risky universe + cash CI."""
    ci, ts, pmo, rsi = {}, {}, {}, {}
    for t in UNIVERSE:
        c = prices[t]
        smooth = c.ewm(span=SMOOTH_SPAN, adjust=False).mean()
        ci[t] = smooth / smooth.shift(ROC_DAYS) - 1.0  # D1
        ts[t] = _ts_proxy(c)
        pmo[t] = _pmo(c)
        rsi[t] = _rsi_wilder(c)
    cash_smooth = prices[CASH].ewm(span=SMOOTH_SPAN, adjust=False).mean()
    ci_cash = cash_smooth / cash_smooth.shift(ROC_DAYS) - 1.0
    return {
        "ci": pd.DataFrame(ci),
        "ts": pd.DataFrame(ts),
        "pmo": pd.DataFrame(pmo),
        "rsi": pd.DataFrame(rsi),
        "ci_cash": ci_cash,
    }


# ============================================================
# DECISION MOOSE MODE REGISTRY
# ============================================================
DECISIONMOOSE_MODE_REGISTRY = {
    "dm_gim_ci": {
        "label": "Decision Moose Global Index Model, CI-rank top-1 vs cash hurdle, weekly (reconstruction, D1/D2/D6)",
        "gate": False,
        "gate_scope": "walk",
        "stop": False,
        "citation": (
            "Published: rank seven ETFs by CI (smoothed ~6-month ROC), "
            "hold the top-ranked asset only if it clears the cash "
            "hurdle, else cash; weekly. CI formula itself is "
            "proprietary — D1/D2 are our reconstruction."
        ),
    },
    "dm_gim_ci_gate": {
        "label": "Decision Moose Global Index Model, CI-rank + TS+/PMO/RSI gate (walk-the-ranking reading), weekly (reconstruction, D1-D5)",
        "gate": True,
        "gate_scope": "walk",
        "stop": False,
        "citation": (
            "Published decision narrative (11/22/2026): the CI leader "
            "is rejected when TS+ < 60, PMO < 0 and RSI < 50; the "
            "model takes the best-ranked asset passing the bullish "
            "checks, else cash (D5 formalises the gate, walk reading)."
        ),
    },
    "dm_gim_ci_gate_stop": {
        "label": "Decision Moose Global Index Model, CI-rank + gate (walk) + 20-day channel stop-loss, weekly (reconstruction, D1-D5)",
        "gate": True,
        "gate_scope": "walk",
        "stop": True,
        "citation": (
            "As dm_gim_ci_gate plus the published stop-loss: a holding "
            "that triggers a new 20-day (closing) low exits to cash "
            "until the next weekly decision (SPY stop fired "
            "11/2/2026 in the published narrative)."
        ),
    },
    "dm_gim_ci_leadgate": {
        "label": "Decision Moose Global Index Model, CI leader must pass the gate else cash (leader reading), weekly (reconstruction, D1-D5)",
        "gate": True,
        "gate_scope": "leader",
        "stop": False,
        "citation": (
            "Alternative published-narrative reading (D5): only the "
            "CI leader is eligible; when it fails TS+/PMO/RSI the "
            "model sits in cash rather than substituting a "
            "lower-ranked asset (the 11/22/2026 outcome, and the "
            "reading consistent with 'a handful of switches per year')."
        ),
    },
    "dm_gim_ci_leadgate_stop": {
        "label": "Decision Moose Global Index Model, leader gate + 20-day channel stop-loss, weekly (reconstruction, D1-D5)",
        "gate": True,
        "gate_scope": "leader",
        "stop": True,
        "citation": (
            "As dm_gim_ci_leadgate plus the published 20-day channel "
            "stop-loss (SPY stop fired 11/2/2026 in the narrative)."
        ),
    },
}

MODE_REGISTRY = DECISIONMOOSE_MODE_REGISTRY
MODES = {"DecisionMoose": list(MODE_REGISTRY)}


@dataclass
class DecisionMooseResults:
    B: pd.DataFrame  # daily DECIDED weights (runner applies shift(1))
    X: pd.DataFrame  # gross price relatives
    equity: pd.Series
    picks: pd.Series  # asset held at each weekly decision date
    switches: int  # holding changes (weekly re-picks + stop exits)
    snapshot: pd.DataFrame  # indicator table at the last settled close


def _returns_from_BX(B: pd.DataFrame, X: pd.DataFrame) -> pd.Series:
    """The runner's accounting: (B.shift(1) * (X - 1)).sum(axis=1)."""
    return (B.shift(1) * (X - 1)).sum(axis=1).dropna()


class DecisionMoose(Algo):
    """Decision Moose Global Index Model (labeled reconstruction).

    SELF_LOADING: the strategy loads the repo panel itself (the
    runner panel carries tickers this universe does not use, and the
    common-valid start is set by EDV's 2008 inception). run()
    returns an AlgoResult whose B holds DECIDED weights (unshifted);
    the runner's accounting applies B.shift(1) (next-close
    execution, repo Convention A).
    """

    SELF_LOADING = True

    def __init__(self, gate=False, gate_scope="walk", stop=False, mode="dm_gim_ci", **kwargs):
        super().__init__(min_history_days=300, **kwargs)
        self.gate = gate
        self.gate_scope = gate_scope
        self.stop = stop
        self.mode = mode

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "DecisionMoose":
        key = mode if mode in DECISIONMOOSE_MODE_REGISTRY else mode.lower()
        if key not in DECISIONMOOSE_MODE_REGISTRY:
            raise ValueError(f"Unknown Decision Moose mode: {mode}")
        cfg = DECISIONMOOSE_MODE_REGISTRY[key]
        kwargs.pop("mode", None)
        return DecisionMoose(gate=cfg["gate"], gate_scope=cfg["gate_scope"], stop=cfg["stop"], mode=key, **kwargs)

    def prepare_panel(self, panel: pd.DataFrame) -> pd.DataFrame:
        # SELF_LOADING: the strategy loads its own panel; the runner
        # panel is passed through untouched.
        return panel

    # -- weekly decision logic ------------------------------------
    def _passes_gate(self, t, ind, cand) -> bool:
        return (
            ind["ts"].loc[t, cand] >= TS_BULLISH and ind["pmo"].loc[t, cand] > 0.0 and ind["rsi"].loc[t, cand] >= 50.0
        )

    def _weekly_pick(self, t, ind) -> str:
        ci_row = ind["ci"].loc[t]
        order = list(ci_row.sort_values(ascending=False).index)
        if not self.gate:
            top = order[0]
            # Cash hurdle (published): hold the leader only if it
            # clears cash; cash competes with its own CI.
            return top if ci_row[top] > ind["ci_cash"].loc[t] else CASH
        if self.gate_scope == "leader":
            top = order[0]
            if ci_row[top] <= ind["ci_cash"].loc[t]:
                return CASH
            return top if self._passes_gate(t, ind, top) else CASH
        for cand in order:
            if self._passes_gate(t, ind, cand):
                return cand
        return CASH

    def run(self, S=None, n_jobs=1, log_progress=True):
        tickers = UNIVERSE + [CASH]
        prices = _load_panel(tickers).replace(0, np.nan)
        # Start only once the whole universe exists (EDV, the last to
        # launch, starts 2008-01-29) — no zero-filling through warmup.
        prices = prices.dropna()
        ind = _indicators(prices)
        idx = prices.index

        ready = ind["ci"].notna().all(axis=1) & ind["ts"].notna().all(axis=1)
        ready &= ind["pmo"].notna().all(axis=1) & ind["rsi"].notna().all(axis=1)
        dec_dates = [t for t in _week_ends(idx) if bool(ready.loc[t])]
        if not dec_dates:
            raise ValueError("No weekly decision dates with full indicators")
        start = dec_dates[0]

        # Daily decided holdings.
        dec_set = set(dec_dates)
        pick_at = {}
        held = pd.Series(index=idx, dtype=object)
        pick = None
        stopped = False
        # Prior-20-session closing low of each risky asset (channel).
        chan_low = prices[UNIVERSE].rolling(20).min().shift(1)
        switches = 0
        prev_decided = None
        for t in idx:
            if t in dec_set:
                pick = self._weekly_pick(t, ind)
                pick_at[t] = pick
                stopped = False
            if pick is None:
                continue
            if self.stop and not stopped and pick != CASH:
                if prices.at[t, pick] < chan_low.at[t, pick]:
                    stopped = True
            decided = CASH if stopped else pick
            held.loc[t] = decided
            if prev_decided is not None and decided != prev_decided:
                switches += 1
            prev_decided = decided

        held = held.loc[start:]
        B = pd.DataFrame(0.0, index=held.index, columns=tickers)
        for t, asset in held.items():
            B.at[t, asset] = 1.0
        Xg = prices.pct_change(fill_method=None).add(1.0).fillna(1.0).loc[B.index]
        rets = _returns_from_BX(B, Xg)
        equity = (1.0 + rets).cumprod()

        snap = pd.DataFrame(
            {
                "CI_proxy_pct": (ind["ci"].iloc[-1] * 100).round(1),
                "TS_proxy": ind["ts"].iloc[-1].round(0),
                "RSI": ind["rsi"].iloc[-1].round(1),
                "PMO": ind["pmo"].iloc[-1].round(2),
            }
        ).sort_values("CI_proxy_pct", ascending=False)

        out = AlgoResult(X=Xg, B=B)
        out.mode = self.mode
        out.dm_equity = equity
        out.dm_returns = rets
        out.dm_picks = pd.Series(pick_at, dtype=object)
        out.dm_switches = switches
        out.dm_snapshot = snap
        return out


def run_mode(mode):
    return DecisionMoose.from_registry(mode).run()


if __name__ == "__main__":

    def _fmt(st):
        return (
            f"CAGR {st['CAGR'] * 100:6.2f}%  Vol {st['Vol'] * 100:5.2f}%  "
            f"Sharpe {st['Sharpe']:5.2f}  MaxDD {st['MaxDD'] * 100:6.2f}%  "
            f"({st['Start']} -> {st['End']})"
        )

    print("=" * 78)
    print("DECISION MOOSE — Global Index Model (LABELED RECONSTRUCTION, D1-D6)")
    print("Published claims (site, current model): annual returns 2017 +9.0%,")
    print("2018 +5.1%, 2019 -6.5%, 2020 +13.2%, 2021 +11.7%, 2022 -16.3%,")
    print("2023 +3.6%, 2024 +5.5%, 2025 +58.7%. CXO (old 9-asset framework,")
    print("published signals 1996-2019, gross): CAGR 15.9% vs SPY 8.7%,")
    print("MaxDD -24.5%, 5.3-7.5 switches/yr — different universe/vintage,")
    print("shown for context only, NOT a like-for-like target.")
    print("Ours: adjusted closes incl. dividends, gross (0 bps), weekly")
    print("decisions at week-end close, next-close execution.")
    print("=" * 78)

    results = {}
    for _mode in MODE_REGISTRY:
        _res = run_mode(_mode)
        results[_mode] = _res
        _st = perf_stats(_res.dm_equity)
        _yrs = (_res.dm_equity.index.max() - _res.dm_equity.index.min()).days / 365.25
        print(f"\n--- {_mode} — {MODE_REGISTRY[_mode]['label']} ---")
        print("  " + _fmt(_st))
        print(
            f"  switches: {_res.dm_switches} ({_res.dm_switches / _yrs:.1f}/yr; "
            "source: 'a handful per year', CXO 5.3-7.5/yr)"
        )
        _occ = (_res.dm_picks.value_counts(normalize=True) * 100).round(1).to_dict()
        print(f"  weekly-pick occupancy %: {_occ}")

    # Calendar-year comparison vs the site's published annual returns.
    print("\nCalendar-year returns: ours (per mode) vs PUBLISHED Index Moose")

    def _cal_years(eq):
        yr = eq.resample("YE").last().pct_change()
        fy = eq.loc[eq.index.year == eq.index.year.min()]
        yr.iloc[0] = fy.iloc[-1] / fy.iloc[0] - 1.0
        yr.index = yr.index.year
        return yr

    _years = {m: _cal_years(results[m].dm_equity) for m in MODE_REGISTRY}
    _hdr = "  year  published " + " ".join(f"{m.replace('dm_gim_', ''):>14}" for m in MODE_REGISTRY)
    print(_hdr)
    for _y in sorted(PUBLISHED_ANNUAL):
        _row = " ".join(f"{_years[m].get(_y, np.nan):+14.1%}" for m in MODE_REGISTRY)
        print(f"  {_y}  {PUBLISHED_ANNUAL[_y]:+9.1%} {_row}")

    # Buy-and-hold reference on the same window.
    _px = _load_panel(["SPY"]).loc[:LAST_CLOSE].dropna()
    _eq_spy = _px["SPY"] / _px["SPY"].iloc[0]
    _eq_spy = _eq_spy.loc[results["dm_gim_ci"].dm_equity.index.min() :]
    _eq_spy = _eq_spy / _eq_spy.iloc[0]
    print(f"\nBUY-HOLD SPY (same window): {_fmt(perf_stats(_eq_spy))}")

    # Current signal from the leader-gate + stop mode (the reading
    # closest to the published 11/22/2026 decision narrative).
    _cur = results["dm_gim_ci_leadgate_stop"]
    _last_pick_date = _cur.dm_picks.index.max()
    print(
        f"\nCurrent signal (ours, {_cur.mode}): last weekly decision "
        f"{_last_pick_date.date()} -> {_cur.dm_picks.iloc[-1]}; "
        f"decided holding at {LAST_CLOSE}: "
        f"{_cur.B.iloc[-1].idxmax()}"
    )
    print("Published current signal (site, 11/22/2026): Cash (SGOV) since")
    print("11/02/2026, Risk-OFF; SPY still #1 by CI but TS+ 31%, PMO -1.43,")
    print("RSI 24.9 -> rejected; 20-day stop-loss fired 11/2/2026.")
    print("\nOur indicator snapshot at last close (proxies, D1/D3):")
    print(_cur.dm_snapshot.to_string())
