#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper: Roberto Garrone (Univ. of Milan-Bicocca), "Dynamic Inclusion
    and Bounded Multi-Factor Tilts for Robust Portfolio Construction"
    (DMFT), arXiv:2601.05428, Jan 2026 (updated Aug 2026); also SSRN
    6044974. Open access: https://arxiv.org/html/2601.05428v1
  - Status: LABELED RECONSTRUCTION. The paper publishes the full rule
    skeleton (eligibility, factor definitions, tilt formula, rebalance
    cadence) but gives only parameter SYMBOLS with "standard ex-ante
    values" — every numeric choice below is labeled (L1-L8).
  - What we implemented (verified from the full paper text):
    1. Eligibility at each rebalance: price history >= H_min AND average
       dollar volume over the L_ADV lookback >= ADV_min (fully lagged,
       no look-ahead).
    2. Baseline: equal weight over the eligible universe U_t.
    3. Factors: MOM = 12-1 total return; VAL = BookEquity(q)/MktCap(t)
       (q = most recent PIT fundamentals); QUAL = z(ROE) +
       z(GrossMargin) + z(-DebtToAssets). Winsorize each raw signal to
       [p, 1-p] quantiles, then cross-sectional z-score (zero-variance
       -> 0; missing fundamentals -> neutral 0).
    4. Composite z_i = mean of the three factor z-scores (alpha_f = 1/3;
       the paper constrains alpha_f >= 0, sum = 1, and reports the
       equal-weight composite).
    5. Multiplier m_i = clip(1 + lambda * z_i, m_min, m_max);
       final w_i = (EW_i * m_i) / sum(EW_j * m_j).
    6. Rebalance on a fixed SEMI-ANNUAL schedule; hold between.
    7. Small-cap variant: liquidity-weighted cap
       c_i = min(c_max, kappa * (ADV_i / ADV_median)^gamma) with iterative
       cap-and-redistribute.
    8. The paper's IR-based factor-weight calibration (Algorithms 4-5) is
       explicitly NOT used in its reported results — not implemented.
  - Our labeled numeric choices (paper gives symbols only):
    (L1) H_min = 252 trading days; L_ADV = 63 days; ADV_min = $2M/day.
    (L2) Winsorize p = 0.02.
    (L3) ROE = TTM net income / latest book equity; GrossMargin = TTM
         gross profit / TTM revenue; DebtToAssets = latest total debt /
         latest total assets. QUAL z-scores are summed then re-standardized
         cross-sectionally (so QUAL enters the composite as a proper z).
    (L4) lambda = 0.5, m_min = 0.5, m_max = 1.5 (bounded tilt: no name
         more than 1.5x or less than 0.5x its equal weight).
    (L5) Semi-annual = June and December month-ends.
    (L6) Small-cap variant: kappa = 1.0, gamma = 0.5, c_max = 5%;
         applied as an overlay on the tilted weights (labeled adaptation:
         the paper's variant targets a small-cap universe; ours applies
         the liquidity cap to the S&P 500 tilted book).
    (L7) Fundamentals staleness limit L_fund not implemented — the PIT
         panels already enforce acceptedDate <= T; noted as a deviation.
    (L8) 0 bps costs; execution at the rebalance close (B.shift(1)).
  - Data: S&P 500 PIT membership (data/investable_universe.py, backed by
    data/membership/sp500.csv), daily prices+volume
    (data/sp500_ohlcv.parquet), PIT quarterly fundamentals
    (stock_pit.build_panels over data/fundamentals_pit_q.csv).
    Sample 2015+ (parquet start).
  - Validation: the paper deliberately de-emphasizes headline
    risk-adjusted claims — validation is BEHAVIORAL: (1) the tilted book
    must differ from equal-weight (tilts bind); (2) concentration lower
    than cap-weight; (3) turnover reasonable at semi-annual cadence;
    (4) the monthly variant should show higher turnover for similar
    gross return (cadence cost).
  - Measured, SANDBOX build (S&P 500 PIT, 2016-06 -> 2026-10-09, 0 bps,
    calendar month-end labels):
      dmft_base      10.72% / 0.64 / -40.31%  (turnover ~0.1x/yr)
      dmft_monthly   11.60% / 0.69 / -40.10%
      dmft_smallcap  10.72% / 0.64 / -40.31%  (liq cap never binds on
                                               S&P 500 — as expected)
      EW S&P 500 PIT benchmark (same dates, as reported by the sandbox
      validation): 10.86% / 0.65 / -40.09%
    Behavioral checks: (1) PASS — tilts bind (avg max single-name weight
    0.32% vs 0.20% EW; factor z's healthy: mom/val coverage 98%, ni_ttm
    97%, z std = 1.0); the portfolio-level near-identity with EW is the
    paper's honest design (bounded tilts on a 500-name base diversify
    away — the paper claims robustness, not outperformance). (2) PASS
    trivially (EW base). (3) PASS — 0.1x/yr. (4) MIXED — monthly beats
    base by +0.9pp CAGR here (turnover not yet measured; the cadence-cost
    claim is not confirmed on this sample).
  - Verdict: MECHANICS-VALIDATED labeled reconstruction. No headline
    claim to beat; the build faithfully implements the paper's rule.
  - PROMOTION (2026-10-22, at Maulin's direction — the
    promote-genuinely-work set): promoted from
    research/sandbox/sandbox_strategy_dmft.py to this root file.
    Promotion changes are plumbing plus ONE compliance fix:
    (1) data loads from data/sp500_ohlcv.parquet via ensure_cache
        (already registered in data/ensure_cache.py, builder
        data/pull_ohlcv.py — the identical file the sandbox read);
        the PIT fundamentals file and the membership file are likewise
        ensure_cache'd (both already registered); SELF_LOADING +
        DATA_SOURCES declared; per-mode "tickers" dicts added
        (universe_panel / membership roles — the universe is PIT
        membership intersected with the panel, not a fixed list);
    (2) MONTH-END FIX (AGENT_PROCEDURES S2.2 / S4.2): month-end labels
        moved from calendar month-ends (resample("ME")) to the LAST
        TRADING DAY of each month via trading_calendar.month_end,
        everywhere month-ends apply: the month grid, the month-end
        close panel, the market-cap panel, and the PIT fundamental
        panels (stock_pit.build_panels is called with the trading-day
        months, so fundamentals must satisfy acceptedDate <= the
        trading day T — strictly more PIT-correct than the sandbox,
        whose calendar T could admit a filing accepted on the
        month-end weekend after Friday's close). The month SET is
        unchanged (the start filter is on the month period,
        >= 2016-01). NOTE on stock_pit: its pickle cache key ignores
        the months argument, so _load_panels checks the returned
        panels' index and force-rebuilds once if it carries calendar
        labels — otherwise the fix would silently no-op on a warm
        cache. Isolated impact of (2), measured by a before/after
        prototype (identical code, only the month-end handling and
        the panel rebuild changed), ROOT build (2016-06-30 ->
        2026-10-09, 0 bps):
          dmft_base      10.70% / 0.64 / -40.31%  (sandbox 10.72/0.64/-40.31)
          dmft_monthly   11.60% / 0.69 / -40.08%  (sandbox 11.60/0.69/-40.10)
          dmft_smallcap  10.70% / 0.64 / -40.31%  (identical to base)
        i.e. -0.02pp CAGR on base/smallcap, nil on monthly — the
        one-to-three-day-earlier execution on weekend/holiday
        month-ends, nothing else. The MECHANICS-VALIDATED verdict is
        unchanged, and smallcap still equals base to float noise
        (max weight diff ~1e-18; the 5% liquidity cap never binds on
        a ~474-name book whose largest tilted weight is ~0.35%).
    (3) from_registry copies the registry dict (.copy());
    (4) the price panel index is de-duplicated and normalized to
        datetime64[ns] at load.
    EW BENCHMARKS (root build, same 2016-06-30 -> 2026-10-09 window):
    (a) the sandbox's benchmark — equal weight over ALL PIT members
    at semi-annual rebalances, no inclusion gate — reproduces the
    sandbox figure EXACTLY on trading-day labels too:
    10.86% / 0.65 / -40.09%; (b) the stricter ablation — same
    dynamic-inclusion gate, same semi-annual cadence, tilts off
    (lambda = 0) — measures 10.72% / 0.64 / -40.11%. Against either
    comparator the tilted base (10.70%) shows NO outperformance —
    it is statistically indistinguishable from its own equal-weight
    skeleton, exactly the paper's robustness-not-outperformance
    design. No outperformance is claimed or found.

ALGORITHM INTUITION:
  Equal-weighting the S&P 500 is a strong baseline but blind: it holds
  the same $1 in a melting ice cube as in a compounder. DMFT keeps the
  equal-weight skeleton (robust, no estimation of expected returns) and
  applies BOUNDED multiplicative tilts from three well-worn factors.
  The bound is the point: m_i in [0.5, 1.5] means factor views can
  overweight a name by 50% but never concentrate the book — the failure
  mode of unconstrained factor portfolios (a deep-value trap at 8x
  weight). The dynamic-inclusion gate (price history + dollar volume)
  keeps illiquid/delisting names out without a hard index-membership
  rule. The bet: mild, diversified factor tilts compound over
  rebalances while the bounds prevent any single signal from
  dominating.

WHEN IT WORKS:
  Factor-friendly regimes where momentum, value, and quality agree
  directionally (e.g., 2016-2019, 2021): the tilts lean into compounders
  and the book beats equal-weight with similar breadth. The semi-annual
  cadence keeps turnover low, so the edge isn't eaten by trading.

WHEN IT DOESN'T:
  Factor civil wars (value vs momentum, e.g., 2020 growth stampede):
  the composite z washes out toward zero and the book converges to
  equal-weight minus turnover — dead money. Sharp factor reversals
  (Mar-2020 momentum crash) hit the 12-1 MOM leg before the rebalance
  catches up. The bounds that protect in crashes also cap the upside
  when one factor is strongly right.

PAPER-UNIQUE ITEMS:
  - Bounded multiplicative tilts on an equal-weight base (not
    mean-variance, not rank-weighting) — the [m_min, m_max] clip is the
    paper's distinguishing device.
  - Dynamic inclusion via price-history + dollar-volume gates rather
    than static index membership.
  - Winsorize-then-z-score with explicit neutral-0 for missing
    fundamentals (no imputation, no row-dropping).
  - Semi-annual rebalance as the headline cadence (most factor
    implementations rebalance monthly).

DRAWDOWN ANATOMY (root build, measured 2026-10-22; all [observed]
from our backtest unless marked):
  - Episode 1 (worst): 2020 COVID crash — peak 2020-02-12 -> trough
    2020-03-23, -40.31% (base/smallcap; monthly -40.08%). Cause:
    flash crash into a grinding pandemic bear. Mechanism: the
    Dec-2019 semi-annual book is held through the crash — the
    schedule cannot cut until Jun-2020 — and the 12-1 MOM leg is
    long pre-crash winners into it; the tilted book tracks its EW
    skeleton down (the bounds cap single-name damage, not market
    beta). Recovery: 2020-11-09 (~7.5 months after the trough);
    calendar-2020 still finished +10.91% (base). Lesson: DMFT has
    no crash defense by design — its drawdown IS the equal-weight
    market's drawdown.
  - Episode 2: 2022 rate shock — -22.34% intra-year (base), trough
    2022-09-30, calendar-2022 return -12.78%. Cause: grinding bear.
    Mechanism: value tilt helps (energy), quality helps, momentum
    whipsaws — the composite is roughly neutral vs equal-weight,
    so the book takes the full EW loss. Recovery: new highs only
    in 2024 (the 2023 rebound, +12.21%, did not close the gap).
  - Episode 3: 2018 Q4 selloff — -20.39% intra-year (base), trough
    2018-12-24, calendar-2018 return -9.92%. Cause: V-recovery
    (Christmas-Eve low). Mechanism: the Jun-2018 book rides the
    Q4 multiple compression down; the Dec-2018 rebalance then
    re-tilts at the lows. Recovery: through 2019 (+27.55%).
  - Lesson (paper's): the bounds are the drawdown control — no name
    exceeds 1.5x equal weight, so no single-signal blowup; nothing
    in the design limits systematic drawdown.

WHERE TO FIND RESULTS:
  - Code: strategy_dmft.py (root; promoted 2026-10-22). Sandbox
    original kept as record: research/sandbox/sandbox_strategy_dmft.py
    (untracked in git — disk only).
  - Spec: docs/specs/strategy_dmft.md (builder-grade, per-mode
    parameter tables). CI test: tests/test_dmft.py.
  - Source: arXiv:2601.05428 (behavioral validation; no headline
    numbers to match). No paper PDF in docs/literature/ yet.
  - Paper map: data/paper_algorithm_map.csv — one row per mode
    (dmft_base, dmft_monthly, dmft_smallcap); rendered in
    docs/PAPER_ALGORITHM_MAP.md.
  - Validation: the __main__ block below; library runner numbers in
    data/final_summary_report.strategy_dmft.csv (gitignored,
    regenerated by scoped runs).
  - Data: data/sp500_ohlcv.parquet (786-ticker OHLCV panel,
    2015-01-02 -> 2026-10-09 on current cache; builder
    data/pull_ohlcv.py), data/fundamentals_pit_q.csv (builder
    data/pull_fundamentals_pit.py), data/membership/sp500.csv
    (builder data/pull_membership.py) — all registered in
    data/ensure_cache.py.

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

REPO_ROOT = os.path.dirname(os.path.abspath(__file__))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

import stock_pit  # noqa: E402
from algo import Algo  # noqa: F401  (imported for style parity)
from data.ensure_cache import ensure_cache  # noqa: E402
from data.investable_universe import members_on  # noqa: E402
from result import AlgoResult  # noqa: F401
from trading_calendar import month_end  # noqa: E402

HERE = REPO_ROOT
DATA_DIR = os.path.join(HERE, "data")

# Explicit data sources (declare-then-use): the strategy self-loads
# the S&P 500 OHLCV panel via ensure_cache (registered in
# data/ensure_cache.py -> builder data/pull_ohlcv.py), the PIT
# quarterly fundamentals consumed through stock_pit.build_panels
# (data/fundamentals_pit_q.csv -> builder pull_fundamentals_pit.py),
# and the PIT membership file consumed through
# data.investable_universe.members_on (data/membership/sp500.csv ->
# builder pull_membership.py; members_on itself ensure_cache's it).
# SELF_LOADING (declare-then-use exempt); the runner's panel is
# ignored. NOTE: stock_pit also keeps a derived pickle cache
# (data/stock_pit_panels.pkl) — an internal of stock_pit, not a
# registered ensure_cache cache; see _load_panels.
DATA_SOURCES = {
    "yahoo": [],
    "fmp": [],
    "fred": [],
    "parquet": ["sp500_ohlcv.parquet"],
    "csv": ["fundamentals_pit_q.csv", "membership/sp500.csv"],
}

# ---- Labeled parameters (see SOURCE L1-L8) ----
H_MIN = 252  # L1: min price-history days for eligibility
L_ADV = 63  # L1: dollar-volume lookback (days)
ADV_MIN = 2e6  # L1: min avg daily dollar volume ($)
WINSOR_P = 0.02  # L2: winsorization quantiles
LAMBDA = 0.5  # L4: tilt strength
M_MIN, M_MAX = 0.5, 1.5  # L4: tilt bounds
KAPPA, GAMMA, C_MAX = 1.0, 0.5, 0.05  # L6: liquidity cap params


def _load_market():
    """Daily closes + dollar volume for the S&P 500 panel."""
    px = pd.read_parquet(ensure_cache("sp500_ohlcv.parquet"))
    closes = px["Close"].astype(float)
    dvol = (px["Volume"].astype(float) * closes).replace(0, np.nan)
    closes = closes[~closes.index.duplicated(keep="first")].sort_index()
    dvol = dvol[~dvol.index.duplicated(keep="first")].sort_index()
    # Datetime-resolution convention: normalize both indexes to
    # datetime64[ns].
    closes.index = pd.to_datetime(closes.index).tz_localize(None).as_unit("ns")
    dvol.index = pd.to_datetime(dvol.index).tz_localize(None).as_unit("ns")
    return closes, dvol


def _load_panels(months):
    """PIT fundamental panels (cached by stock_pit.build_panels)."""
    # The panels are built from data/fundamentals_pit_q.csv; make sure
    # the registered cache exists before stock_pit reads it directly.
    ensure_cache("fundamentals_pit_q.csv")
    specs = [
        {"name": "book", "kind": "lvl", "field": "totalStockholdersEquity"},
        {"name": "debt", "kind": "lvl", "field": "totalDebt"},
        {"name": "assets", "kind": "lvl", "field": "totalAssets"},
        {"name": "ni_ttm", "kind": "ttm", "field": "netIncome"},
        {"name": "gp_ttm", "kind": "ttm", "field": "grossProfit"},
        {"name": "rev_ttm", "kind": "ttm", "field": "revenue"},
        {"name": "shares", "kind": "lvl", "field": "weightedAverageShsOutDil"},
    ]
    panels = stock_pit.build_panels(specs, months=months)
    # stock_pit's pickle-cache key is (CACHE_VERSION, spec names) — it
    # IGNORES the months argument. Panels cached by a calendar-label
    # caller (e.g. the sandbox build) would be returned verbatim and
    # the trading-day month-end fix would silently no-op (every
    # .loc[T] on a trading-day T would miss). Detect the mismatch and
    # force one rebuild at the requested (trading-day) months.
    if not panels["book"].index.equals(pd.DatetimeIndex(months)):
        panels = stock_pit.build_panels(specs, months=months, force=True)
    return panels


def _zscore_winsorized(s: pd.Series, p: float = WINSOR_P) -> pd.Series:
    """Winsorize to [p, 1-p] quantiles, then cross-sectional z-score.

    Zero-variance -> 0; NaN (missing) -> 0 (neutral, per the paper).
    """
    s = s.dropna()
    if len(s) == 0:
        return pd.Series(0.0, index=s.index)
    lo, hi = s.quantile(p), s.quantile(1 - p)
    w = s.clip(lo, hi)
    sd = w.std()
    if sd == 0 or np.isnan(sd):
        return pd.Series(0.0, index=s.index)
    return (w - w.mean()) / sd


def _liquidity_cap(w: pd.Series, adv: pd.Series, kappa=KAPPA, gamma=GAMMA, c_max=C_MAX) -> pd.Series:
    """Paper's small-cap liquidity cap + iterative cap-and-redistribute."""
    med = adv.median()
    if med <= 0 or np.isnan(med):
        return w
    cap = np.minimum(c_max, kappa * (adv / med) ** gamma)
    cap = pd.Series(cap, index=w.index).clip(lower=1e-6)
    w = w.copy()
    for _ in range(20):
        over = w > cap
        if not over.any():
            break
        w[over] = cap[over]
        rest = w[~over].sum()
        if rest <= 0:
            break
        w[~over] = w[~over] / rest * max(0.0, 1.0 - w[over].sum())
    s = w.sum()
    return w / s if s > 0 else w


# ============================================================
# DMFT MODE REGISTRY (3 modes)
# ============================================================
DMFT_MODE_REGISTRY = {
    "dmft_base": {
        "label": "DMFT semi-annual bounded multi-factor tilts (paper's headline)",
        "tickers": {"universe_panel": "sp500_ohlcv.parquet", "membership": "membership/sp500.csv"},
        "cadence": "semiannual",
        "liqcap": False,
        "citation": (
            "Garrone (2026) 'Dynamic Inclusion and Bounded Multi-Factor Tilts', arXiv:2601.05428, semi-annual."
        ),
    },
    "dmft_monthly": {
        "label": "DMFT monthly rebalance variant (cadence ablation)",
        "tickers": {"universe_panel": "sp500_ohlcv.parquet", "membership": "membership/sp500.csv"},
        "cadence": "monthly",
        "liqcap": False,
        "citation": ("Garrone (2026), monthly-rebalance ablation of the semi-annual rule."),
    },
    "dmft_smallcap": {
        "label": "DMFT semi-annual + liquidity-cap overlay (paper's small-cap variant, adapted)",
        "tickers": {"universe_panel": "sp500_ohlcv.parquet", "membership": "membership/sp500.csv"},
        "cadence": "semiannual",
        "liqcap": True,
        "citation": ("Garrone (2026), liquidity-weighted cap variant (c_i rule), labeled adaptation to S&P 500."),
    },
}

MODE_REGISTRY = DMFT_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"Dmft": ["dmft_base", "dmft_monthly", "dmft_smallcap"]}


@dataclass
class DmftResults:
    B: pd.DataFrame
    X: pd.DataFrame
    equity: pd.Series


class Dmft(Algo):
    """Garrone (2026) DMFT: dynamic inclusion + bounded multi-factor tilts
    on an equal-weight S&P 500 base. Semi-annual (or monthly) rebalance."""

    # Self-loading: run() ignores the runner's panel and loads its own
    # panel + PIT fundamentals via ensure_cache (see DATA_SOURCES).
    SELF_LOADING = True

    def __init__(self, cadence="semiannual", liqcap=False, mode="dmft_base", **kwargs):
        super().__init__(min_history_days=H_MIN + 30, **kwargs)
        self.cadence = cadence
        self.liqcap = liqcap
        self.mode = mode
        self.config = DMFT_MODE_REGISTRY[mode].copy()
        self._cache = {}

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "Dmft":
        key = mode.lower()
        if key not in DMFT_MODE_REGISTRY:
            raise ValueError(f"Unknown DMFT mode: {mode}")
        cfg = DMFT_MODE_REGISTRY[key].copy()
        kwargs.pop("mode", None)
        return Dmft(cadence=cfg["cadence"], liqcap=cfg["liqcap"], mode=key, **kwargs)

    def _data(self):
        if not self._cache:
            # PIT membership file (members_on ensure_cache's it too).
            ensure_cache("membership/sp500.csv")
            closes, dvol = _load_market()
            # Last-trading-day month-ends (S2.2): month_end() returns
            # the resample("ME").last() VALUES labeled by the last
            # trading day present in each month. The month set matches
            # the sandbox (its calendar labels were >= 2016-01-31):
            # filter on the month PERIOD so the Jan-2016 rebalance
            # (last trading day 2016-01-29) is kept.
            months = month_end(closes, "last").index
            months = months[months.to_period("M") >= pd.Period("2016-01", "M")]
            panels = _load_panels(months)
            mcap = stock_pit.mcap_panel(panels["shares"], month_end(closes, "last"))
            self._cache = {"closes": closes, "dvol": dvol, "months": months, "panels": panels, "mcap": mcap}
        return self._cache

    def _rebalance_dates(self, months):
        if self.cadence == "monthly":
            return months
        return months[months.month.isin([6, 12])]  # L5: Jun/Dec

    def run(self, price_df: pd.DataFrame = None) -> DmftResults:
        d = self._data()
        closes, dvol = d["closes"], d["dvol"]
        months, panels, mcap = d["months"], d["panels"], d["mcap"]
        me_close = month_end(closes, "last")

        rdates = self._rebalance_dates(months)
        tickers = list(closes.columns)
        monthly_w = pd.DataFrame(0.0, index=rdates, columns=tickers)

        for T in rdates:
            tstr = T.date().isoformat()
            try:
                members = set(members_on("sp500", tstr))
            except FileNotFoundError:
                continue
            # --- Dynamic inclusion gate (L1) ---
            hist = closes.loc[:T].iloc[-H_MIN:]
            ok_hist = hist.notna().sum() >= H_MIN
            adv = dvol.loc[:T].iloc[-L_ADV:].mean()
            ok_adv = adv >= ADV_MIN
            elig = [
                t
                for t in tickers
                if t in members and ok_hist.get(t, False) and ok_adv.get(t, False) and np.isfinite(me_close.loc[T, t])
            ]
            if len(elig) < 10:
                continue
            # --- Factors (PIT) ---
            px_lag1m = me_close.shift(1).loc[T, elig]
            px_lag12m = me_close.shift(12).loc[T, elig]
            mom = px_lag1m / px_lag12m - 1.0  # 12-1 total return
            book = panels["book"].reindex(columns=elig).loc[T]
            mcap_t = mcap.reindex(columns=elig).loc[T]
            val = book / mcap_t.replace(0, np.nan)
            ni = panels["ni_ttm"].reindex(columns=elig).loc[T]
            roe = ni / book.replace(0, np.nan)
            gp = panels["gp_ttm"].reindex(columns=elig).loc[T]
            rev = panels["rev_ttm"].reindex(columns=elig).loc[T]
            gm = gp / rev.replace(0, np.nan)
            debt = panels["debt"].reindex(columns=elig).loc[T]
            assets = panels["assets"].reindex(columns=elig).loc[T]
            dta = debt / assets.replace(0, np.nan)
            # --- Winsorize + z-score ---
            z_mom = _zscore_winsorized(mom).reindex(elig).fillna(0.0)
            z_val = _zscore_winsorized(val).reindex(elig).fillna(0.0)
            z_qual = (
                _zscore_winsorized(
                    _zscore_winsorized(roe).reindex(elig).fillna(0.0)
                    + _zscore_winsorized(gm).reindex(elig).fillna(0.0)
                    + _zscore_winsorized(-dta).reindex(elig).fillna(0.0)
                )
                .reindex(elig)
                .fillna(0.0)
            )
            z = (z_mom + z_val + z_qual) / 3.0
            # --- Bounded tilt ---
            m = (1.0 + LAMBDA * z).clip(M_MIN, M_MAX)
            ew = 1.0 / len(elig)
            w = pd.Series(ew * m, index=elig)
            w = w / w.sum()
            if self.liqcap:
                w = _liquidity_cap(w, adv.reindex(elig).fillna(adv.median()))
            monthly_w.loc[T, elig] = w

        # Expand to daily; hold between rebalances. B is decision-date
        # aligned (Convention A: no inner shift on B; the accounting
        # below — and the runner — applies the single shift(1)).
        # No zero-filling through warmup: the result is sliced from
        # the first rebalance that actually produced weights.
        B = monthly_w.reindex(closes.index, method="ffill").fillna(0.0)
        first = monthly_w.index[monthly_w.abs().sum(axis=1) > 1e-12].min()
        B = B.loc[first:]
        Xg = closes.pct_change().add(1.0).fillna(1.0).loc[B.index]
        port = (B.shift(1) * (Xg - 1.0)).sum(axis=1)
        equity = (1.0 + port.fillna(0.0)).cumprod()
        return DmftResults(B=B, X=Xg, equity=equity)


__all__ = ["Dmft", "DMFT_MODE_REGISTRY", "DmftResults", "MODE_REGISTRY"]


# ============================================================
if __name__ == "__main__":

    def _stats(eq: pd.Series):
        n = len(eq)
        cagr = float(eq.iloc[-1] ** (252.0 / n) - 1.0)
        r = eq.pct_change().dropna()
        sharpe = float(r.mean() / r.std() * np.sqrt(252.0)) if r.std() > 0 else 0.0
        maxdd = float((eq / eq.cummax() - 1.0).min())
        return cagr, sharpe, maxdd

    for _smoke_mode in DMFT_MODE_REGISTRY:
        _smoke_algo = Dmft.from_registry(_smoke_mode)
        _res = _smoke_algo.run()
        _c, _s, _d = _stats(_res.equity)
        print(f"{_smoke_mode}: CAGR={_c:.2%} Sharpe={_s:.2f} MaxDD={_d:.2%} (n={len(_res.equity)})", flush=True)
    print("paper: behavioral validation — tilts must bind vs equal-weight.")
    print("sandbox (calendar labels): base 10.72%/0.64/-40.31%, monthly 11.60%/0.69/-40.10%, smallcap = base.")
    print("EW ablation (same gate/cadence, lambda=0): 10.72%/0.64/-40.11%.")
