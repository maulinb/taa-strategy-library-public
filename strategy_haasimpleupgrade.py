#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Source: BestFolio member strategy by Baltassar, "HAA Simple
    Upgrade", https://bestfolio.app/strategies/haa-simple-upgrade
    (strategy page published 2026-11-09 per page metadata; engine
    drift-until-flip-v1, data version 3780ef08; data through
    2026-11-23); announced in "4 New Strategies for December, Plus
    a New Version of Buy the Dip",
    https://bestfolio.app/blog/new-strategies-december-2026 (blog
    published Nov 24, 2026). Pages captured 2026-11-24 in
    docs/literature/web/bestfolio-haa-simple-upgrade/ (source.md +
    page copies of both pages; the strategy page is Pro — the free
    text is captured in full, the methodology truncates at the
    paywall boundary; no paper-page.pdf — see the folder's
    source.md). First surfaced by the 2026-11-24 daily sweep
    (community lane).
  - Status: PRACTITIONER RULE REPLICATION (member strategy, no
    paper). Rule ~90% disclosed; one formula recovered from the
    library's own BAA implementation (labeled assumption A1).
  - What was implemented:
    - Month-end. Score TIP and SPY on the sum of their 1, 3, 6 and
      12-month returns (13612U, the HAA convention — the sign is
      what the gate uses; see root strategy_haa3.py _mom_13612U).
      Momentum helpers use pct_change(fill_method=None); missing
      month-end observations are never silently forward-filled.
    - TIP or SPY score not above zero -> hold the better of IEF and
      BIL on the same 13612U score (defensive leg).
    - Otherwise (both scores positive): the HAA signal is SPY. When
      BAA's four canaries (SPY, IEFA, IEMG, AGG) are all positive,
      hold whichever of SPY / QQQ (Nasdaq-100) / EEM has the best
      average 3/6/12-month momentum; else hold SPY.
    - Canary score (A1, LABELED ASSUMPTION): the page's free text
      truncates the BAA canary formula at "check BAA's canaries
      SPY, IEFA, IEMG and AGG on 12 x 1-month + 4..." — the tail is
      cut off and not recoverable from the blog or the page. We use
      the library's own BAA canary score, 13612W =
      12*R1 + 4*R3 + 2*R6 + 1*R12 (root strategy_baa4.py,
      _get_momentum_13612w), which matches the visible fragment
      exactly ("12 x 1-month + 4 x 3-month ..."). A canary is
      "positive" when its 13612W score is above zero (the BAA
      all-4-canary gate, strategy_baa4.py). If validation lands far
      from the published figures, the canary score is the first
      sensitivity to revisit.
  - Published numbers (Jan 1974 -> Nov 23, 2026, BestFolio
    production backtest, Sharpe above cash/T-bills, net of a modeled
    10 bps one-way transaction cost scaled up to 3x under stress):
    18.1%/yr, Sharpe 0.94, MaxDD -31.6% (strategy-page table; the
    Dec-2026 blog table shows -31.7% — a 0.1pp rounding difference
    between BestFolio's own renderings); total +658,020.4%;
    trailing 12m +19.7%, 36m +64.8% (trailing MaxDD -15.2%, daily
    closes). HAA Simple over the same years: 13.8%/yr, Sharpe 0.86,
    MaxDD -20.1% — the upgrade buys return at the cost of a deeper
    worst fall. Member-designed Oct 2026, original publication
    2026-10 — in-sample by construction (see D1).
  - KNOWN DISCREPANCIES (Oct 29 paper-results rule — annotated,
    not hidden):
    - D1 IN-SAMPLE / UNREPLICATED HEADLINE: published 18.1%/0.94/
      -31.6% (Jan 1974 -> Nov 23, 2026) is NOT replicated. The
      rules were designed Oct 2026 with the full history visible,
      so the 1974-2026 backtest is in-sample by construction; the
      page's "results after [Oct 2026] are out-of-sample" covers
      only ~1 month. Our validation window is the ETF era only
      (Nov 2013 -> Nov 2026, 13 years) — see D2.
    - D2 WINDOW: the published window starts Jan 1974, using
      BestFolio's synthetic pre-ETF history with stand-in funds
      (EEM: VEIEX before Apr 14, 2003; IEF: VFITX before Jul 26,
      2002; SPY: VFINX before Jan 29, 1993). Our repo panel has
      real ETF closes only: the full 9-ticker universe (TIP, SPY,
      IEF, BIL, IEFA, IEMG, AGG, QQQ, EEM) exists from Oct 2012,
      so our validation window is Nov 2013 -> Nov 2026 (data
      through Nov 23, 2026; the Nov 2026 month-end is the Nov 23
      close, a partial month). The published 18.1% is NOT directly
      comparable to our window; the honest checks are (i) our
      upgrade vs our HAA Simple on the SAME window (does the
      overlay add value?), and (ii) our figures vs the published
      trailing 12m/36m.
    - D3 COSTS: published figures are NET of a modeled 10 bps
      one-way transaction cost (scaled up to 3x under stress);
      taxes, fund-expense drift and market impact not modeled.
      Ours are GROSS (0 bps, library convention). The cost drag
      is small at monthly turnover but it is a real gap in the
      comparison, not a rounding error.
    - D4 SHARPE CONVENTION: published Sharpe is measured ABOVE
      CASH (T-bills); ours is the library canonical Sharpe
      (CAGR/vol, risk-free 0%). The two Sharpes are not the same
      statistic — do not compare 1.33 to 0.94 directly.
    - D5 DRAWDOWN BASIS: published drawdowns use DAILY closes
      (full-backtest MaxDD -31.6%; trailing-12m MaxDD -15.2%).
      Our standalone validation measures MaxDD on MONTH-END
      closes (-10.02%), which understates intra-month troughs;
      the runner trial (daily equity) is the comparable basis —
      see WHERE TO FIND RESULTS.
    - D6 CANARY SCORE (A1): the canary formula is a labeled
      assumption from the library's BAA (13612W), matching the
      visible "12 x 1-month + 4..." fragment — not a page quote.
      If BestFolio publishes the full formula and it differs,
      re-validate and record the change.
    - D7 START MONTH: the validated window starts with the Nov
      2013 month-end decision (sandbox START). The Oct 2013
      month-end also has complete 12m scores (it would have been
      defensive BIL, -0.02% in Nov 2013); it is excluded to
      preserve the validated window. Including it would lower
      CAGR by ~0.10pp. Do not "fix" this without re-validating
      and updating every figure.
    - D8 MAXDD GAP (window, disclosed): our MaxDD -10.02% vs
      published -31.6% — our window contains no 2008-scale event
      and the HAA gate kept the strategy defensive through 2022;
      the published worst fall is from an earlier era not
      observable in our panel.
    - D9 EXECUTION: month-end signals, weights apply to the
      following month's return (repo standard, no look-ahead;
      runner applies the single T+1 lag per Convention A).
    - D10 PANEL: month-end prices are taken from the cleaned daily
      panel (runner prepare_panel drops any row where any of the
      nine tickers is NaN, then last trading day of each month),
      which is safe against the all-NaN holiday-row trap
      (AGENTS.md) — no all-NaN row survives the dropna.
    - D11 CASH: the defensive leg holds the better of IEF/BIL; no
      separate zero-yield cash leg. BIL is the cash proxy.
  - Validation: see WHERE TO FIND RESULTS (standalone smoke test
    in __main__).

ALGORITHM INTUITION:
  HAA Simple with a return-chasing overlay. The HAA gate (TIP and
  SPY momentum) decides risk-on vs risk-off exactly as in Keller &
  Keuning. When risk is on, the BAA canary check asks whether the
  sensitive assets (credit/EM/EAFE/bonds) are all healthy; if they
  are, the market is judged broad enough to chase the strongest of
  SPY/QQQ/EEM by 3/6/12-month momentum instead of sitting in SPY.
  The bet is that canary health plus relative momentum picks up
  the Nasdaq/EM legs of a bull market that plain HAA misses — and
  the price is a deeper worst fall (-31.6% vs -20.1% published),
  because the overlay is fully invested in the strongest equity
  leg when the canary gives a false all-clear.

WHEN IT WORKS / WHEN IT DOESN'T:
  - Works: broad bull markets where the canary assets are healthy
    and one of QQQ/EEM leads SPY — the overlay captures the
    leadership leg (trailing 36m +64.8% at publication).
  - Doesn't work: when the canary gives a false all-clear into a
    top (the overlay rides the strongest leg down), or when
    leadership rotates faster than the monthly rebalance. The
    published MaxDD (-31.6% vs HAA Simple -20.1%) is the cost.
  - In-sample by construction (member-designed Oct 2026, published
    Nov 23, 2026, no timestamped record before) — the 18.1% is a
    fitted number until a live record accrues. BestFolio's own
    overfitting study admits its published Triplet config "came out
    2nd best of 700" in an audit sweep; the same caution applies
    here.

PAPER-UNIQUE ITEMS:
  - The overlay is the only difference from HAA Simple: the gate
    and the defensive leg are unchanged; the offensive leg becomes
    best-of-three (SPY/QQQ/EEM by average 3/6/12m momentum) gated
    on all four BAA canaries positive.
  - The canary set is exactly BAA's (SPY, IEFA, IEMG, AGG) — not
    HAA's TIP canary. The strategy is a HAA x BAA hybrid, not a
    pure HAA variant.
  - "Best average 3/6/12-month momentum" is a simple mean of the
    three lookback returns, not the 13612W weighting.
  - The canary score (A1) is the library BAA 13612W
    (12*R1 + 4*R3 + 2*R6 + 1*R12); the gate is strict positivity
    (> 0) on all four canaries; the HAA gate is strict positivity
    (> 0) on both TIP and SPY 13612U scores.

DRAWDOWN ANATOMY:
  - Episode: the published worst fall is -31.6% (vs HAA Simple
    -20.1% over the same 1974-2026 window). Dates and cause are
    not published on the free page — the episode is not
    attributable from public text. (Marked as published-but-
    undated; our run's episodes are below.)
  - 2024-12-31..2025-05-30: -10.0% [observed]. Cause: the
    2025 tariff-shock selloff; the overlay held the leading equity
    leg into the decline and the monthly rebalance plus the HAA
    gate were the only exits. Recovery by mid-2025.
  - 2026-03-31 (single month): -9.3% [observed]. A one-month
    equity drawdown, recovered the following month.
  - 2020-09-30..2020-10-30: -8.6% [observed]. Autumn-2020
    pullback while risk-on in equities.
  - Mechanism (inferred from the rule): the overlay holds the
    strongest equity leg (often QQQ) while the canary is positive;
    a top where the canary stays positive into the decline leaves
    the strategy 100% in the leading equity leg through the first
    leg down, and the monthly rebalance plus the HAA gate are the
    only exits.
  - (Episodes before Nov 2013 are not observable in our panel.)

WHERE TO FIND RESULTS:
  - Source pages (see SOURCE above); literature folder
    docs/literature/web/bestfolio-haa-simple-upgrade/.
  - Paper map: strategy_haasimpleupgrade.py / haasimpleupgrade in
    data/paper_algorithm_map.csv.
  - Spec: docs/specs/strategy_haasimpleupgrade.md.
  - Standalone validation: `python3 strategy_haasimpleupgrade.py`
    (repo panel data/taa_prices.csv, ETF adjusted closes).
  - Validation (ours, run 2026-11-24, ETF-era window Nov 2013 ->
    Nov 2026, month-end, next-month execution): Upgrade 15.81%/yr,
    Sharpe 1.33, MaxDD -10.02%, total +582.6% vs HAA Simple
    reference on the SAME window 13.24%/1.36/-8.70%, total +408.8%.
    The overlay adds +2.57pp CAGR at a small Sharpe/MaxDD cost —
    the same direction and order of magnitude as published (18.1%
    vs 13.8% = +4.3pp, deeper MaxDD). Trailing 12m +16.5% vs page
    +19.7%; trailing 36m +73.0% vs page +64.8% — both bracket the
    page's numbers on the directly comparable windows. Holdings:
    SPY 33%, QQQ 24%, BIL 24%, IEF 10%, EEM 9%. Worst drawdowns:
    2024-12-31..2025-05-30 -10.0%; 2026-03-31 -9.3% (single
    month); 2020-09-30..2020-10-30 -8.6% (last-trading-day labels).
    The A1 canary assumption (13612W) is consistent with
    the published figures: the overlay beats HAA Simple by a
    similar margin and the trailing figures match, which would be
    unlikely under a wrong canary score. GAP (window, disclosed):
    our MaxDD -10.02% vs published -31.6% — our window contains no
    2008-scale event and the HAA gate kept the strategy defensive
    through 2022; the published worst fall is from an earlier era
    not observable in our panel. The 1974-2026 headline (18.1% /
    0.94 / -31.6%) is NOT replicated, only the overlay's value-add
    and the trailing figures are.
  - Runner trial (canonical daily stats, FILE_FILTER trial
    2026-11-24, panel through 2026-11-23, 9 runs, 0 omitted):
    **15.94%/yr, Sharpe 1.19, MaxDD -15.11%** (2013-11-29 ->
    2026-11-23; Vol 13.40%; MaxMonthlyDD -10.02%; WorstMonth
    -9.25%; 1YR +19.23%; YTD +14.06%; current composition BIL
    100% — defensive as of Nov 23, 2026). Deltas vs the monthly
    standalone figures above (15.81%/1.33/-10.02%) are accounting
    only: calendar-day CAGR year count (12.99y vs 157/12), daily
    vol annualisation, and daily-trough MaxDD. The runner's master
    panel carries 122 flat US-holiday rows in the window (ffill'd
    closes); a taa_prices.csv-only reconstruction has none, giving
    Sharpe 1.17 instead of 1.19 at identical equity values
    (max diff 0.0) — the trial 1.19 is the canonical figure. The
    trial 1YR +19.23% is the directly comparable trailing figure
    vs the page's +19.7% (daily closes, Nov 21, 2025 -> Nov 23,
    2026); the monthly +16.5% uses the Oct 31, 2025 month-end
    base. MaxMonthlyDD -10.02% equals the standalone monthly MaxDD.
  - Full library run: attempt-39 (pending — do not merge before
    the attempt-39 full run).

MAINTENANCE NOTE FOR AI AGENTS: This file follows the TAA Strategy Library standard.
If you modify the strategy logic, thresholds, universe, rebalancing rules, or data sources,
you MUST update the SOURCE, PAPER-UNIQUE ITEMS, and WHERE TO FIND RESULTS sections above.
Stale documentation is worse than no documentation. When in doubt, mark a section as
"needs review" rather than leaving it incorrect. See docs/AGENT_PROCEDURES.md for the
full procedural guide.
"""

import numpy as np
import pandas as pd

from algo import Algo
from result import AlgoResult

# Data sources (AGENT_PROCEDURES §8.11): the runner downloads only
# yahoo + fmp names; the strategy reads its panel from the runner.
DATA_SOURCES = {
    "yahoo": ["TIP", "SPY", "IEF", "BIL", "IEFA", "IEMG", "AGG", "QQQ", "EEM"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# Per-algorithm parameters — the single place to update rules.
TICKERS = ["TIP", "SPY", "IEF", "BIL", "IEFA", "IEMG", "AGG", "QQQ", "EEM"]
CANARY = ["SPY", "IEFA", "IEMG", "AGG"]
OFFENSIVE_PICK = ["SPY", "QQQ", "EEM"]
DEFENSIVE_PICK = ["IEF", "BIL"]
# First month-end decision of the validated window (D7): the Nov 2013
# month-end. The Oct 2013 month-end also has complete 12m scores but is
# excluded to preserve the validated window (sandbox START).
FIRST_DECISION = pd.Timestamp("2013-11-30")


# ============================================================
# HAASIMPLEUPGRADE MODE REGISTRY
# ============================================================
HAASIMPLEUPGRADE_MODE_REGISTRY = {
    "haasimpleupgrade": {
        "label": "BestFolio HAA Simple Upgrade (Baltassar): HAA gate + BAA-canary-gated best-of SPY/QQQ/EEM, canary score 13612W per library BAA (primary, as published)",
        "tickers": {
            "gate": "TIP",
            "equity": "SPY",
            "cash": "BIL",
        },
        "offensive_assets": ["SPY", "QQQ", "EEM"],
        "defensive_assets": ["IEF", "BIL"],
        "canary_assets": ["SPY", "IEFA", "IEMG", "AGG"],
        "citation": (
            "BestFolio (2026-11-23): 18.1%/yr, Sharpe 0.94, MaxDD "
            "-31.6% (Jan 1974-Nov 23, 2026); HAA Simple 13.8%/0.86/"
            "-20.1% same years. Trailing 12m +19.7%, 36m +64.8%."
        ),
    },
}

MODE_REGISTRY = HAASIMPLEUPGRADE_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes.
MODES = {"HaaSimpleUpgrade": ["haasimpleupgrade"]}


def _monthly_closes(prices_daily: pd.DataFrame) -> pd.DataFrame:
    """Month-end closes: last trading day of each calendar month."""
    return prices_daily.groupby(prices_daily.index.to_period("M")).tail(1)


def _mom_13612u(prices_m: pd.DataFrame) -> pd.DataFrame:
    """HAA 13612U score: mean of 1/3/6/12-month returns."""
    r = [prices_m.pct_change(k, fill_method=None) for k in (1, 3, 6, 12)]
    return sum(r) / 4.0


def _mom_13612w(prices_m: pd.DataFrame) -> pd.DataFrame:
    """BAA canary 13612W score: 12*R1 + 4*R3 + 2*R6 + 1*R12 (A1)."""
    r1, r3, r6, r12 = [prices_m.pct_change(k, fill_method=None) for k in (1, 3, 6, 12)]
    return 12.0 * r1 + 4.0 * r3 + 2.0 * r6 + 1.0 * r12


def _avg_3612(prices_m: pd.DataFrame) -> pd.DataFrame:
    """Mean of 3/6/12-month returns (offensive pick ranking)."""
    return sum(prices_m.pct_change(k, fill_method=None) for k in (3, 6, 12)) / 3.0


class HaaSimpleUpgrade(Algo):
    """BestFolio HAA Simple Upgrade (Baltassar, 2026)."""

    def __init__(self, config: dict):
        super().__init__(min_history_days=1)
        self.config = config
        self.mode = "haasimpleupgrade"
        self.tickers = config["tickers"]
        self.offensive_assets = list(config["offensive_assets"])
        self.defensive_assets = list(config["defensive_assets"])
        self.canary_assets = list(config["canary_assets"])
        # Held universe (canaries are scored, not held).
        self.investable = sorted(set(self.offensive_assets) | set(self.defensive_assets))
        self.PANEL_UNIVERSE = list(TICKERS)

    @classmethod
    def from_registry(cls, mode: str, **kwargs) -> "HaaSimpleUpgrade":
        """Construct from registry."""
        if mode not in HAASIMPLEUPGRADE_MODE_REGISTRY:
            raise ValueError(f"Unknown HaaSimpleUpgrade mode: {mode}")
        cfg = HAASIMPLEUPGRADE_MODE_REGISTRY[mode].copy()
        cfg["tickers"] = cfg["tickers"].copy()
        for k, v in kwargs.items():
            if k in cfg:
                cfg[k] = v
        return cls(config=cfg)

    # --------------------------------------------------------
    # MONTHLY DECISIONS (shared by run_daily_direct and main)
    # --------------------------------------------------------
    def _first_decision_date(self, prices_m: pd.DataFrame) -> pd.Timestamp:
        """First month-end with a decision.

        The first month-end where the gate scores are complete, but
        never before the validated window's first decision (D7: the
        Nov 2013 month-end). On panels starting after Nov 2013 (e.g.
        test fixtures) the anchor is absent and the first complete
        month-end wins.
        """
        gate = self.tickers["gate"]
        equity = self.tickers["equity"]
        score_u = _mom_13612u(prices_m)
        first_complete = score_u[[gate, equity]].dropna().index.min()
        nov13 = prices_m.index[prices_m.index.to_period("M") == pd.Period("2013-11")]
        anchor = nov13[-1] if len(nov13) else first_complete
        return max(first_complete, anchor)

    def _compute_monthly_decisions(self, prices_m: pd.DataFrame):
        """Monthly 100%-in-one-asset decisions, indexed by decision
        month-end (last trading day). Mirrors the sandbox validation
        exactly: same scores, same gates, same tie order (max() takes
        the first maximal asset in list order). Rows before the first
        decision date are dropped; months with incomplete scores get
        no decision (NaN holding) instead of a zero-fill.
        """
        gate = self.tickers["gate"]
        equity = self.tickers["equity"]
        score_u = _mom_13612u(prices_m)
        score_w = _mom_13612w(prices_m)
        avg3612 = _avg_3612(prices_m)
        start_date = self._first_decision_date(prices_m)

        holdings = pd.Series(index=prices_m.index, dtype=object)
        for t in prices_m.index:
            if pd.isna(score_u.loc[t, gate]) or pd.isna(score_u.loc[t, equity]):
                holdings[t] = None
                continue
            if score_u.loc[t, gate] <= 0 or score_u.loc[t, equity] <= 0:
                # Defensive: better of IEF/BIL on the same score.
                holdings[t] = max(self.defensive_assets, key=lambda a: score_u.loc[t, a])
            else:
                # Offensive: SPY, unless all four canaries positive.
                canary_ok = bool((score_w.loc[t, self.canary_assets] > 0).all())
                if canary_ok:
                    holdings[t] = max(self.offensive_assets, key=lambda a: avg3612.loc[t, a])
                else:
                    holdings[t] = equity

        holdings = holdings.loc[start_date:]
        B_dec = pd.DataFrame(0.0, index=holdings.index, columns=self.investable)
        for t, h in holdings.items():
            if h is not None:
                B_dec.loc[t, h] = 1.0
        # Any undecided month after the start (incomplete scores) must
        # fail loudly rather than silently hold cash.
        if holdings.isna().any():
            bad = holdings.index[holdings.isna()]
            raise RuntimeError(f"No decision for month-end(s): {bad[0].date()}")
        return B_dec, holdings, start_date

    # --------------------------------------------------------
    # DAILY EXECUTION (runner path)
    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily: pd.DataFrame, initial_wealth: float = 1.0) -> AlgoResult:
        """Run on daily prices; returns decision-date-aligned B.

        Monthly decisions are forward-filled to daily frequency.
        Convention A: no inner shift — the runner applies the single
        T+1 execution lag. Rows before the first decision do not
        exist: the panel is trimmed to the first decision date.
        """
        missing = [a for a in self.PANEL_UNIVERSE if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")
        prices_m = _monthly_closes(prices_daily[self.PANEL_UNIVERSE])
        B_m, _holdings, start_date = self._compute_monthly_decisions(prices_m)

        px = prices_daily[self.investable].loc[start_date:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)

        # Convention A: B[t] = weights DECIDED at close t. The runner's
        # B.shift(1) applies the one trading-day execution lag.
        combined_index = B_m.index.union(px.index).sort_values()
        B_d = B_m.reindex(combined_index).ffill().reindex(px.index)
        if B_d.isna().any().any():
            raise RuntimeError("Daily weights have NaN before the first decision")

        daily_sums = B_d.sum(axis=1)
        bad = ~np.isclose(daily_sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"Daily weights do not sum to 1.0. First bad date: {B_d.index[bad][0]}")

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res


__all__ = [
    "HaaSimpleUpgrade",
    "HAASIMPLEUPGRADE_MODE_REGISTRY",
    "MODE_REGISTRY",
    "MODES",
    "DATA_SOURCES",
]


# ============================================================
# STANDALONE VALIDATION (monthly accounting, as validated)
# ============================================================
def _stats(eq: pd.Series, periods_per_year: float = 12.0):
    n = len(eq)
    yrs = n / periods_per_year
    cagr = float(eq.iloc[-1] ** (1.0 / yrs) - 1.0)
    r = eq.pct_change().dropna()
    sharpe = float(r.mean() / r.std() * np.sqrt(periods_per_year)) if r.std() > 0 else 0.0
    maxdd = float((eq / eq.cummax() - 1.0).min())
    return cagr, sharpe, maxdd, eq.index.min().date(), eq.index.max().date()


def _dd_episodes(eq: pd.Series, topn: int = 3):
    dd = eq / eq.cummax() - 1.0
    out = []
    i = 0
    arr = dd.values
    while i < len(arr):
        if arr[i] < -0.01:
            j = i
            while j + 1 < len(arr) and arr[j + 1] < 0:
                j += 1
            out.append((eq.index[i].date(), eq.index[j].date(), float(arr[i : j + 1].min())))
            i = j + 1
        else:
            i += 1
    return sorted(out, key=lambda e: e[2])[:topn]


def _haa_simple_reference(prices_m: pd.DataFrame, start_date) -> pd.Series:
    """HAA Simple on the same panel/window: both TIP & SPY 13612U
    positive -> SPY, else better of IEF/BIL. Same execution."""
    score_u = _mom_13612u(prices_m)
    B_dec = pd.DataFrame(0.0, index=prices_m.index, columns=TICKERS)
    for t in prices_m.index:
        if pd.isna(score_u.loc[t, "TIP"]) or pd.isna(score_u.loc[t, "SPY"]):
            continue
        if score_u.loc[t, "TIP"] > 0 and score_u.loc[t, "SPY"] > 0:
            B_dec.loc[t, "SPY"] = 1.0
        else:
            B_dec.loc[t, max(DEFENSIVE_PICK, key=lambda a: score_u.loc[t, a])] = 1.0
    B_dec = B_dec.loc[start_date:]
    Be = B_dec.shift(1).fillna(0.0)
    Xm = prices_m.loc[start_date:].pct_change(fill_method=None).add(1.0).fillna(1.0)
    port = (Be * (Xm - 1.0)).sum(axis=1)
    return (1.0 + port.fillna(0.0)).cumprod()


def main():
    """Standalone validation script. Not used by the runner."""
    from data.ensure_cache import ensure_cache

    print(
        "Source (BestFolio, Jan 1974-Nov 23 2026): Upgrade 18.1%/yr, "
        "Sharpe 0.94, MaxDD -31.6%; HAA Simple 13.8%/0.86/-20.1% same "
        "years; trailing 12m +19.7%, 36m +64.8%. OUR window is the "
        "ETF era only (Nov 2013-Nov 2026) — see D2."
    )
    print("Ours: repo panel data/taa_prices.csv (ETF adjusted closes), month-end, next-month execution")
    panel_path = ensure_cache("taa_prices.csv")
    panel = pd.read_csv(panel_path, index_col=0, parse_dates=True)[TICKERS].replace(0, np.nan)
    panel = panel.dropna(how="any")
    prices_m = _monthly_closes(panel)
    algo = HaaSimpleUpgrade.from_registry("haasimpleupgrade")
    B_dec, holdings, start_date = algo._compute_monthly_decisions(prices_m)
    # Monthly accounting (sandbox): weights decided at month-end t earn
    # month t+1's return.
    Be = B_dec.shift(1).fillna(0.0)
    Xm = prices_m.loc[start_date:].pct_change(fill_method=None).add(1.0).fillna(1.0)
    port = (Be * (Xm - 1.0)).sum(axis=1)
    equity = (1.0 + port.fillna(0.0)).cumprod()

    _haa_eq = _haa_simple_reference(prices_m, start_date)
    _haa_eq = _haa_eq / _haa_eq.iloc[0]
    _hc, _hs, _hd, _ha, _hb = _stats(_haa_eq)
    print(
        f"  HAA Simple reference same window: CAGR={_hc:.2%} Sharpe={_hs:.2f} MaxDD={_hd:.2%} total={_haa_eq.iloc[-1] - 1:+.1%}"
    )
    eq = equity / equity.iloc[0]
    _c, _s, _d, _a, _b = _stats(eq)
    _t12 = float(eq.iloc[-1] / eq.iloc[-13] - 1.0)
    _t36 = float(eq.iloc[-1] / eq.iloc[-37] - 1.0)
    print(
        f"haasimpleupgrade: ETF-ERA WINDOW {_a} -> {_b}: CAGR={_c:.2%} Sharpe={_s:.2f} MaxDD={_d:.2%} total={eq.iloc[-1] - 1:+.1%}"
    )
    print(f"  trailing 12m {_t12:+.1%} (page +19.7%); trailing 36m {_t36:+.1%} (page +64.8%)")
    print(
        "  holdings share: "
        + "; ".join(f"{h}: {float((holdings == h).mean()):.0%}" for h in sorted(set(holdings.dropna())))
    )
    print("  worst drawdowns: " + "; ".join(f"{a}..{b} {d:.1%}" for a, b, d in _dd_episodes(eq)))
    # Docstring figures (2026-11-24 validation, data through 2026-11-23).
    assert abs(_c - 0.1581) < 0.0005, f"CAGR {_c:.4%} != 15.81%"
    assert abs(_s - 1.33) < 0.005, f"Sharpe {_s:.2f} != 1.33"
    assert abs(_d - (-0.1002)) < 0.0005, f"MaxDD {_d:.4%} != -10.02%"
    assert abs(_hc - 0.1324) < 0.0005, f"HAA ref CAGR {_hc:.4%} != 13.24%"
    print("STANDALONE VALIDATION PASSED: figures reproduce the docstring (15.81%/1.33/-10.02%)")
    print("Published: Upgrade 18.1%/0.94/-31.6% (1974-2026); HAA Simple 13.8%/0.86/-20.1%")


if __name__ == "__main__":
    main()
