#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Report: Bocconi Students Investment Club (BSIC) x BAINSA, "Time
    Series Momentum Strategy with Macro-Instrumented Regime Switching:
    TSMOM on Liquid ETFs with State-Dependent De-Risking" (Dec 2025;
    page posted ~Sep 2026). https://bsic.it/time-series-momentum-strategy-
    with-macro-instrumented-regime-switching/
    PDF + extracted text: docs/literature/bsic_tsmom_macro_regime_2025.pdf
    and .txt (saved in-repo).
  - Status: PRACTITIONER SOURCE (student-club report, NOT peer-reviewed).
    Labeled reconstruction; several pipeline details are unpublished
    (see "Our deviations").
  - What we implemented (from the report):
    * Universe SPY (risk-on) / GLD (risk-off), fully invested:
      w_SPY in [0, 1], w_GLD = 1 - w_SPY.
    * Multi-horizon TSMOM: avg of 3/6/12-month log-return sums with a
      1-month skip, 63-trading-day smoothing, 1-day implementation lag
      (report section 1.4).
    * EWMA volatility targeting toward 10% annual (report section 4.2).
    * OVX gate (final formula-based, section 3.1.3): g = (30.2/OVX)^0.5,
      EWMA smoothing lambda = 0.8, clipped to [0.5, 1.0].
    * State gate (section 3.2): Nelson-Siegel curve decomposition + tree
      classifier on FFR / CPI inflation / capacity utilization -> 3
      regimes with position scales 1.000 / 0.537 / 0.355.
    * Integration: w_SPY = w_base * scale_regime * scale_OVX, clip
      [0, 1]; monthly rebalance; next-open execution (section 5.1).
    * No-trade rule: rebalance an ETF only if |dW| >= delta (delta
      calibrated to costs; value unpublished).
    * Costs: $1/order placeholder (section 5.1).
  - Published (May 2007 -> Aug 2025, 230 months, risk-free = 0):
    Sharpe 1.059, implied CAGR 14.16%, vol 12.57%; OVX gate alone +28%
    Sharpe in isolation (0.396 -> 0.508); COVID drawdown cut 33%
    (-6.7% -> -4.5%); turnover 0.32%, 168 total orders.
  - Our deviations / labeled choices:
    (a) D-signal: the report defines momentum on MONTHLY log returns;
        we implement the daily analog: 63/126/252-trading-day log-return
        sums with a 21-trading-day skip, averaged, then 63-day rolling
        mean. The report's 1-day implementation lag (sections 1.4.3 /
        5.1) is applied ONCE, as the next-day execution shift in run().
        Same horizons, same skip, same smoothing -- daily cadence
        labeled. (Recalibration 2026-10-22: an inner .shift(1) inside
        _tsmom_signal previously double-counted that lag -- signal data
        through day t-1 traded from t+1; removed. Effect negligible, as
        expected for 1 day on a 63-day-smoothed monthly signal: full
        mode 8.78% / 0.68 / -33.78% -> 8.76% / 0.68 / -33.55% on the
        standalone harness; the replication gap is NOT execution lag.)
    (b) D-base-weight: the report's f(s_t) ("normalized signal strength
        -> base SPY weight") is NOT specified. Our reconstruction:
        z_t = smoothed_signal_t / trailing-252d std of the smoothed
        signal; w_base = clip((0.10 / SPY_EWMA_ann_vol_t) * max(z_t, 0),
        0, 1) -- vol-targeted, long-only momentum tilt. Labeled.
    (c) D-cap: report section 4.3 imposes a +-0.25 per-ETF cap, but
        section 5's backtest spec (our validation target) clips w_SPY to
        [0, 1] with w_GLD = 1 - w_SPY and reports "fraction of months at
        full allocation (wSPY = 1)" -- impossible under a 0.25 cap, and a
        0.25 cap makes the published 14.16% CAGR unreachable. We follow
        the section-5 spec (clip [0, 1], no 0.25 cap). Labeled.
    (d) D-tree: the full tree JSON is NOT published. Our labeled
        approximation of the documented splits: FFR > 2.5 -> Regime 0
        (scale 1.000); FFR <= 2.5 and CPI_YoY <= 2.5% -> Regime 1
        (0.537); FFR <= 2.5 and CPI_YoY > 2.5% -> Regime 2 (0.355).
        The CPI split threshold is unpublished (we use 2.5%, labeled);
        capacity utilization's role in the tree is documented but its
        split is unpublished, so it is OMITTED (labeled gap). The report's
        own regime counts (55/173/44 months) do not match a literal
        FFR>2.5 -> R0 reading -- observed discrepancy, flagged.
    (e) D-lag: macro data for month t is assumed available at the start
        of month t+1 (report section 2.3); regime scale for a month-end
        rebalance uses the PREVIOUS month's macro (1-month publication
        lag, labeled per the report).
    (f) D-vol-lambda: the EWMA vol decay is unspecified; we use
        RiskMetrics lambda = 0.94 (labeled).
    (g) D-delta: the no-trade threshold is unspecified; we use
        delta = 0.02 (2pp weight change, labeled).
    (h) D-costs: $1/order placeholder ~= 0 bps in our backtest (labeled;
        at monthly rebalance the placeholder is economically zero).
    (i) D-yields: the Nelson-Siegel decomposition needs the Treasury
        curve, but our tree approximation (d) does not use NS factors, so
        no yield data is pulled (labeled; fewer dependencies, no silent
        substitution).
  - Data: SPY/GLD daily closes from data/taa_prices.csv (repo cache);
    OVX daily + FEDFUNDS/CPIAUCSL/TCU monthly from FRED via
    data/pull_bsic_macro.py, registered in data/ensure_cache.py as
    bsic_macro_daily.csv / bsic_macro_monthly.csv (FRED primary; labeled
    Yahoo-^OVX and fred_cache.csv fallbacks for OVX/CPI; FEDFUNDS and
    TCU have NO fallback -- the builder fails loudly naming the manual
    step, per the data-cache convention).
  - Validation: honest replication vs published (see WHERE TO FIND
    RESULTS). Source caveats: risk-free = 0 in their Sharpe; $1/order
    placeholder costs; student-club report (not peer-reviewed); the
    +28% OVX claim comes from a 36-month test window (their own SE note:
    improvement 0.112 < one SE of 0.17).
  - Measured: see WHERE TO FIND RESULTS (filled in after the smoke run).

ALGORITHM INTUITION:
  Time-series momentum (buy what has risen, avoid what has fallen)
  works until it doesn't: momentum crashes arrive exactly when macro
  regimes flip (2008, 2020). The BSIC design keeps the classic
  multi-horizon TSMOM core on two liquid ETFs but wraps it in two
  state-dependent de-risking gates. The OVX gate is backward-looking
  commodity-stress insurance: when oil implied vol spikes, scale the
  whole book down mechanically (Moreira-Muir-style square-root rule).
  The State gate is forward-looking: tight money + anchored inflation
  (Regime 0) means stable yield-curve dynamics -> full size; easy money
  + low inflation (Regime 1) is fine but less certain -> half size;
  easy money + HIGH inflation (Regime 2, stagflation/policy conflict)
  means the curve is unstable and momentum is crash-prone -> one-third
  size. The bet: macro states predict momentum-crash risk better than
  price volatility alone, and two cheap gates (2 params for OVX, 3
  regimes) beat complex alternatives (their 53-parameter HMM lost to
  the formula gate out-of-sample).

WHEN IT WORKS:
  Prolonged equity trends with stable macro (2012-2019, 2023-2024):
  momentum rides SPY, gates stay near 1.0, GLD sleeve cushions
  wobbles. Commodity shocks with supportive policy (Apr 2020): OVX
  spikes to 325 -> gate halves exposure while the State gate sees
  accommodative policy (Regime 1, 0.537) -> combined 0.27 scale cuts
  the COVID drawdown by a third.

WHEN IT DOESN'T:
  Sharp V-reversals inside a month: monthly rebalancing cannot react
  intra-month (report's own limitation 4.7.2). Whipsaw macro (2022):
  Regime 2 (stagflation) keeps exposure at 0.355 through a grinding
  bear AND the early recovery -- de-risking costs upside when the
  regime label lags the turn. Long calm low-vol stretches: gates add
  nothing and the no-trade rule just saves costs.

PAPER-UNIQUE ITEMS:
  - The OVX formula gate g = (30.2/OVX)^0.5 with lambda=0.8 EWMA
    smoothing and [0.5, 1.0] clipping, calibrated on 2003-2018 only --
    no other repo strategy uses oil implied vol as a position gate.
  - The Nelson-Siegel + AR(1)-homogeneity tree regime model with
    volatility-inverse position scales (1.000/0.537/0.355) -- the
    regime concept (not our approximation) is unique in the library.
  - The documented FFR root split at 2.5 with CPI/capacity-utilization
    children -- macro-tree gating rather than VIX/term-spread
    thresholds.
  - Their empirical finding that the 2-parameter formula beat the
    53-parameter HMM (+28% vs +15% Sharpe) -- parsimony evidence.

DRAWDOWN ANATOMY:
  - Episode: COVID-19 Mar-Apr 2020 (report 6.2): baseline -6.7% ->
    gated -4.5% (-33%). [observed by source] OVX=325 -> gate 0.50,
    Regime 1 scale 0.537 -> combined 0.27 exposure through the crash.
    Lesson: the two gates are complementary (commodity stress x policy
    regime), neither alone suffices.
  - Episode: 2008 GFC (report): OVX > 80, State gate in Regime 2
    (stagflation scale 0.355). [observed by source] De-risking cushions
    but the monthly rebalance still rides part of the fall.
  - Episode: 2022 inflation regime (report 4.7): Regime 2 pins
    exposure at 0.355 through the bear market AND the rebound --
    [inferred] whipsaw cost of discrete regimes; the report flags
    abrupt exposure changes as a limitation.
  - Lesson: gates trade upside for crash protection; discrete regimes
    can overstay (2022), and monthly rebalancing caps responsiveness.

WHERE TO FIND RESULTS:
  - Sandbox file: research/sandbox/sandbox_strategy_bsic_tsmom.py
    (this file).
  - Data: data/taa_prices.csv (SPY/GLD daily) + data/bsic_macro_daily.csv
    + data/bsic_macro_monthly.csv (via data/ensure_cache.py; builder
    data/pull_bsic_macro.py).
  - Source numbers: May 2007 -> Aug 2025: Sharpe 1.059 (rf = 0), CAGR
    14.16% (implied), vol 12.57%; OVX-only +28% Sharpe (0.396 -> 0.508);
    COVID DD -6.7% -> -4.5%; turnover 0.32%.
  - Our smoke-run numbers (2026-10-21, May 2007 -> Aug 2025, rf = 0,
    monthly-rebalanced, next-day execution):
      bsic_full      : CAGR  8.71% / Sharpe 0.67 / MaxDD -33.78% /
                       vol 13.89% / avgSPY 0.43 / turnover 5.89%/mo
      bsic_no_ovx    : CAGR  8.94% / Sharpe 0.68 / MaxDD -34.70% /
                       vol 14.02% / avgSPY 0.45 / turnover 5.41%/mo
      bsic_no_regime : CAGR 10.62% / Sharpe 0.78 / MaxDD -33.78% /
                       vol 14.35% / avgSPY 0.67 / turnover 8.54%/mo
      bsic_base      : CAGR 10.77% / Sharpe 0.76 / MaxDD -34.70% /
                       vol 15.09% / avgSPY 0.71 / turnover 7.73%/mo
    vs source full system: Sharpe 1.059, CAGR 14.16%, vol 12.57%.
  - Ablation findings: OVX gate adds +0.02 Sharpe (0.76 -> 0.78),
    directionally consistent with the paper's +28% claim but an order
    of magnitude smaller -- the +28% (0.396 -> 0.508) does NOT
    replicate. The regime-gate approximation SUBTRACTS 0.09-0.11 Sharpe
    (full 0.67 < base 0.76) at every CPI split tried (2.0/2.5/3.0/4.0)
    -- the gate's value in the paper comes from their fitted tree,
    which is unpublished and not reproducible (our regime counts
    73/139/60 vs their 55/173/44). COVID drawdown cut DOES replicate
    directionally and more strongly: base -33.7% -> full -19.6% (-42%;
    paper: -6.7% -> -4.5%, -33%) -- but note our baseline's absolute
    COVID DD (-33.7%) is far deeper than theirs (-6.7%), i.e. their
    base construction is structurally more conservative than our
    reconstruction of f(s_t) (unspecified in the report). Turnover
    5.9-8.5%/mo vs their 0.32% -- their weights are far stickier than
    any faithful reading of the spec produces.
  - Recalibration (2026-10-22): execution-convention audit found and
    fixed ONE genuine (a) bug -- the TSMOM signal's inner .shift(1)
    double-counted the report's single 1-day lag (see D-signal). The
    regime gate itself was correctly timed (publication-lagged macro
    known at month-end t gates returns from t+1 via the execution
    shift; no same-day gating, no extra lag). Fix impact negligible
    (see D-signal); verdict below unchanged -- the gap is the
    unpublished f(s_t) / tree (structural), not execution.
  - VERDICT: MIXED. Base multi-horizon TSMOM validates as a reasonable
    strategy (Sharpe 0.76). The paper's distinctive claims -- OVX gate
    +28%, regime-gate improvement, full-system Sharpe 1.059 -- do NOT
    replicate. The regime gate cannot be faithfully built (tree JSON
    unpublished). NOT a promotion candidate in this form; kept in the
    sandbox as a documented MIXED result. Revisit only if the authors
    publish the tree JSON / f(s_t) specification.
  - Data notes (2026-10-21): FRED was in site maintenance during the
    build; OVX came from Yahoo ^OVX (labeled fallback; verified
    Apr-2020 peak 325.1 = FRED/CBOE), FEDFUNDS from Fed H.15 direct
    (RIFSPFF_N.M), capacity utilization from Fed G.17 direct
    (CAPUTL.B50001.S), CPI from repo data/fred_cache.csv -- all labeled
    in data/pull_bsic_macro.py, which prefers FRED when reachable.
  - Paper map row: NOT added (not promoted).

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
from dataclasses import dataclass

import numpy as np
import pandas as pd

from algo import Algo  # noqa: F401  (imported for style parity)
from result import AlgoResult  # noqa: F401

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(os.path.dirname(HERE))

# ---------------------------------------------------------------------------
# Report-frozen parameters. See SOURCE (D-signal .. D-costs).
# ---------------------------------------------------------------------------
VOL_TARGET = 0.10  # EWMA vol target, annual (report 4.2)
VOL_LAMBDA = 0.94  # RiskMetrics EWMA decay (D-vol-lambda, labeled)
OVX_BASELINE = 30.2  # 2003-2018 median OVX (report 3.1.3)
OVX_ALPHA = 0.5  # Moreira-Muir square-root power (report 3.1.3)
OVX_EWMA_LAMBDA = 0.8  # gate smoothing (report 3.1.3)
OVX_LO, OVX_HI = 0.5, 1.0  # conservative clip bounds (report 3.1.3)
FFR_SPLIT = 2.5  # tree root split (report 3.2.5)
CPI_SPLIT = 2.5  # inflation split, UNPUBLISHED (D-tree, labeled)
REGIME_SCALES = {0: 1.000, 1: 0.537, 2: 0.355}  # report Table 1
NO_TRADE_DELTA = 0.02  # |dW| threshold (D-delta, labeled)
SKIP_D = 21  # 1-month skip in trading days (D-signal)
SMOOTH_D = 63  # 63-day smoothing (report 1.4.3)
VAL_START = "2007-05-01"  # validation window (report 5.1)
VAL_END = "2025-08-31"
TRADING_DAYS = 252.0


def _load_prices() -> pd.DataFrame:
    """SPY/GLD daily closes from the repo price cache.

    Keeps only fully-valid trading days: the cache intersperses NaN rows
    (non-trading days), which would break consecutive rolling windows.
    """
    df = pd.read_csv(
        os.path.join(REPO_ROOT, "data", "taa_prices.csv"), usecols=["Date", "SPY", "GLD"], parse_dates=["Date"]
    )
    df = df.set_index("Date").sort_index()
    df.index = pd.to_datetime(df.index)  # datetime64[ns], both sides (rule)
    return df.dropna(how="any")


def _load_ovx() -> pd.Series:
    """OVX daily via ensure_cache (loud on miss)."""
    from data.ensure_cache import ensure_cache

    d = pd.read_csv(ensure_cache("bsic_macro_daily.csv"), parse_dates=["date"])
    d = d.set_index("date").sort_index()
    d.index = pd.to_datetime(d.index)  # datetime64[ns], both sides (rule)
    return d["OVX"]


def _load_macro_monthly() -> pd.DataFrame:
    """FEDFUNDS/CPI/TCU monthly via ensure_cache (loud on miss)."""
    from data.ensure_cache import ensure_cache

    m = pd.read_csv(ensure_cache("bsic_macro_monthly.csv"), parse_dates=["date"])
    m = m.set_index("date").sort_index()
    m.index = pd.to_datetime(m.index)  # datetime64[ns], both sides (rule)
    return m


def _tsmom_signal(spy: pd.Series) -> pd.Series:
    """Daily analog of the report's multi-horizon TSMOM (D-signal).

    avg of 63/126/252-trading-day log-return sums with a 21-trading-day
    skip, 63-day rolling-mean smoothing, 1-day implementation lag.
    """
    lr = np.log(spy / spy.shift(1))
    skipped = lr.shift(SKIP_D)
    s3 = skipped.rolling(63, min_periods=63).sum()
    s6 = skipped.rolling(126, min_periods=126).sum()
    s12 = skipped.rolling(252, min_periods=252).sum()
    comp = (s3 + s6 + s12) / 3.0
    # NO .shift(1) here: the report's single 1-day implementation lag
    # (sections 1.4.3 / 5.1 -- signals recomputed at next month-start,
    # traded just after the open) is implemented ONCE, as the
    # B.shift(1) next-day execution in run(). An inner shift here
    # double-counted that lag (recalibration fix, 2026-10-22).
    return comp.rolling(SMOOTH_D, min_periods=SMOOTH_D).mean()


def _ewma_ann_vol(spy: pd.Series) -> pd.Series:
    lr = np.log(spy / spy.shift(1))
    var = (lr**2).ewm(alpha=1.0 - VOL_LAMBDA, adjust=False).mean()
    return np.sqrt(var * TRADING_DAYS)


def _ovx_gate(ovx: pd.Series, idx: pd.DatetimeIndex) -> pd.Series:
    """Formula OVX gate, EWMA-smoothed, clipped [0.5, 1.0], LOCF to daily."""
    g_raw = (OVX_BASELINE / ovx) ** OVX_ALPHA
    g_sm = g_raw.ewm(alpha=1.0 - OVX_EWMA_LAMBDA, adjust=False).mean()
    g = g_sm.clip(OVX_LO, OVX_HI)
    return g.reindex(idx).ffill()


def _regime_scale(macro: pd.DataFrame, idx: pd.DatetimeIndex) -> pd.Series:
    """Labeled tree approximation (D-tree) with 1-month publication lag.

    FFR > 2.5 -> Regime 0 (1.000); FFR <= 2.5 and INFL_YOY > 2.5% ->
    Regime 2 (0.355); else Regime 1 (0.537). The scale applied at a
    month-end rebalance uses the PREVIOUS month's macro (D-lag).
    """
    mm = macro.copy()
    ffr = mm["FEDFUNDS"]
    infl = mm["INFL_YOY"]
    regime = pd.Series(1, index=mm.index)  # default Regime 1
    regime[ffr > FFR_SPLIT] = 0
    regime[(ffr <= FFR_SPLIT) & (infl > CPI_SPLIT)] = 2
    scale_m = regime.map(REGIME_SCALES).shift(1)  # 1-month publication lag
    return scale_m.reindex(idx).ffill()


@dataclass
class BsicTsmomResults:
    B: pd.DataFrame  # daily weights (applied t -> t+1 via shift)
    X: pd.DataFrame  # gross returns
    equity: pd.Series


BSIC_MODE_REGISTRY = {
    "bsic_full": {
        "label": "BSIC TSMOM full model: base signal + OVX gate + regime gate",
        "citation": (
            "BSIC x BAINSA Dec 2025: multi-horizon TSMOM on SPY/GLD, "
            "vol-targeted, OVX formula gate x state-gate scales. Published "
            "May 2007->Aug 2025: Sharpe 1.059 (rf=0), CAGR 14.16%."
        ),
        "use_ovx": True,
        "use_regime": True,
    },
    "bsic_no_ovx": {
        "label": "Ablation: regime gate only (tests the +28% OVX claim)",
        "citation": "bsic_full with scale_OVX = 1.",
        "use_ovx": False,
        "use_regime": True,
    },
    "bsic_no_regime": {
        "label": "Ablation: OVX gate only",
        "citation": "bsic_full with scale_regime = 1.",
        "use_ovx": True,
        "use_regime": False,
    },
    "bsic_base": {
        "label": "Control: pure TSMOM, no gates",
        "citation": "bsic_full with both gate scales = 1.",
        "use_ovx": False,
        "use_regime": False,
    },
}

MODE_REGISTRY = BSIC_MODE_REGISTRY


class BsicTsmom(Algo):
    """BSIC (2025) TSMOM on SPY/GLD with macro-instrumented regime gates."""

    def __init__(self, use_ovx=True, use_regime=True, mode="bsic_full", **kwargs):
        super().__init__(min_history_days=252 + 126 + 63 + 21, **kwargs)
        self.use_ovx = use_ovx
        self.use_regime = use_regime
        self.mode = mode

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "BsicTsmom":
        key = mode if mode in BSIC_MODE_REGISTRY else mode.lower()
        if key not in BSIC_MODE_REGISTRY:
            raise ValueError(f"Unknown BsicTsmom mode: {mode}")
        cfg = BSIC_MODE_REGISTRY[key]
        kwargs.pop("mode", None)
        return BsicTsmom(use_ovx=cfg["use_ovx"], use_regime=cfg["use_regime"], mode=key, **kwargs)

    def run(self, price_df: pd.DataFrame = None) -> BsicTsmomResults:
        px = _load_prices()
        spy = px["SPY"]
        # Load only the macro data the enabled gates need (loud on miss).
        ovx = _load_ovx() if self.use_ovx else None
        macro = _load_macro_monthly() if self.use_regime else None
        idx = px.index

        sig = _tsmom_signal(spy)
        sig_vol = sig.rolling(252, min_periods=252).std()
        z = sig / sig_vol
        spy_vol = _ewma_ann_vol(spy)
        k_vol = VOL_TARGET / spy_vol
        # D-base-weight: vol-targeted long-only momentum tilt, clip [0, 1].
        w_base = (k_vol * z.clip(lower=0.0)).clip(0.0, 1.0)

        g_ovx = _ovx_gate(ovx, idx) if self.use_ovx else None
        s_reg = _regime_scale(macro, idx) if self.use_regime else None

        # Monthly rebalance dates (last trading day of each month).
        me = idx.to_series().resample("ME").last().dropna()
        me = me[(me >= VAL_START) & (me <= VAL_END)]
        if len(me) == 0:
            raise RuntimeError("No rebalance dates in validation window.")

        w_spy_m = pd.Series(np.nan, index=me)
        prev = None
        for d in me:
            wb = float(w_base.loc[d]) if np.isfinite(w_base.loc[d]) else 0.0
            s_o = float(g_ovx.loc[d]) if g_ovx is not None else 1.0
            s_r = float(s_reg.loc[d]) if s_reg is not None else 1.0
            w_d = min(max(wb * s_o * s_r, 0.0), 1.0)
            # No-trade rule (D-delta): skip economically tiny adjustments.
            if prev is not None and abs(w_d - prev) < NO_TRADE_DELTA:
                w_d = prev
            w_spy_m.loc[d] = w_d
            prev = w_d

        w_spy = w_spy_m.reindex(idx).ffill()
        B = pd.DataFrame({"SPY": w_spy, "GLD": 1.0 - w_spy})
        B = B.dropna()  # no zero-filling through warmup
        X = (px.pct_change() + 1.0).reindex(B.index).fillna(1.0)
        # Next-open execution: month-end weights apply from the next day.
        Be = B.shift(1).fillna(0.0)
        port = (Be * (X - 1.0)).sum(axis=1)
        equity = (1.0 + port.fillna(0.0)).cumprod()
        return BsicTsmomResults(B=Be, X=X, equity=equity)


__all__ = ["BsicTsmom", "BSIC_MODE_REGISTRY", "BsicTsmomResults", "MODE_REGISTRY"]


# ===========================================================
if __name__ == "__main__":

    def _stats(eq: pd.Series):
        meq = eq.resample("ME").last()
        r = meq.pct_change().dropna()
        yrs = len(r) / 12.0
        cagr = float(meq.iloc[-1] ** (1.0 / yrs) - 1.0)
        sharpe = float(r.mean() / r.std() * np.sqrt(12.0)) if r.std() > 0 else 0.0
        maxdd = float((meq / meq.cummax() - 1.0).min())
        annvol = float(r.std() * np.sqrt(12.0))
        return cagr, sharpe, maxdd, annvol

    print("Source (May 2007->Aug 2025, rf=0): Sharpe 1.059, CAGR 14.16%, vol 12.57%.")
    for _mode in BSIC_MODE_REGISTRY:
        try:
            _algo = BsicTsmom.from_registry(_mode)
            _res = _algo.run()
        except Exception as e:  # noqa: BLE001 -- report data blockers loudly
            print(f"{_mode}: BLOCKED: {type(e).__name__}: {e}")
            continue
        _c, _s, _d, _v = _stats(_res.equity)
        _to = float(((_res.B["SPY"] - _res.B["SPY"].shift(1)).abs().resample("ME").sum().mean()))
        print(
            f"{_mode}: CAGR={_c:.2%} Sharpe={_s:.2f} MaxDD={_d:.2%} "
            f"vol={_v:.2%} avgSPY={_res.B['SPY'].mean():.2f} "
            f"turnover/mo={_to:.2%} "
            f"({_res.equity.index.min().date()} -> "
            f"{_res.equity.index.max().date()})"
        )
