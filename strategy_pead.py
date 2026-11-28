#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
POST-EARNINGS ANNOUNCEMENT DRIFT (PEAD) — SUE-sorted long/short + long-only.
--------------------------------------------------------------------------
Academic basis: Bernard & Thomas (1989, Journal of Accounting and
Economics), "Post-Earnings-Announcement Drift: Delayed Price Response or
Risk Premium?" Sorting stocks into deciles by standardized unexpected
earnings (SUE), the long-short drift persists ~60 trading days after the
announcement. Foster, Olsen & Shevlin (1984) and Ball & Brown (1968) are
the earlier foundations; Livnat & Mendenhall (2006) compare analyst- vs
time-series-based SUE.

SUE proxy (no analyst data available): the seasonal random-walk surprise
  SUE_q = (EPS_q - EPS_{q-4}) / std(seasonal EPS diffs over the prior
            8 quarters),
cross-sectionally winsorized at the 1st/99th percentiles each quarter
(the standard time-series SUE in the literature).

Portfolio construction (Jegadeesh-Titman-style overlapping cohorts):
  At each month-end M, the universe is PIT S&P 500 members whose latest
  quarter was reported >= 45 days ago (conservative reporting lag) and
  whose SUE is computable and fresh (quarter-end within 180 days).
  Stocks are ranked by SUE:
    pead_ls   — long top decile / short bottom decile, each cohort
                dollar-neutral (long leg sums to +0.5, short to -0.5)
    pead_long — long-only top quintile (each cohort sums to +1.0)
  Each monthly cohort is held 3 months; the portfolio is the equal-weight
  average of the active cohorts (documented choice: overlapping cohorts,
  the standard approach, rather than a single 3-month hold, to avoid
  formation-timing luck).

Modes:
  pead_ls    — long/short SUE deciles, 3-month overlapping cohorts
  pead_long  — long-only top SUE quintile, 3-month overlapping cohorts

CITATIONS:
  - Bernard & Thomas (1989, JAE): SUE-decile drift ~60 trading days
    post-announcement; long-short spread significant.
  - Ball & Brown (1968, JAR): the original earnings-drift finding.
  - Livnat & Mendenhall (2006, JAR): time-series SUE vs analyst SUE.
  - Replication (quantpedia, "Earnings Announcements are Full of
    Surprises"): quintile long-short ~+3.2% over 60 trading days,
    ~+5.1% over 120 trading days — consistent with Bernard & Thomas.
  - Modern decay documented (e.g. empirical-finance replication, 2025):
    PEAD is no longer broadly significant; persists selectively in
    large-caps (~+0.96%, p=0.04). Expect our large-cap S&P 500 version
    to show heavy decay vs 1974-86.

ASSUMPTIONS (flagged):
  - A1: SUE uses the seasonal random-walk proxy (no analyst forecasts);
    Livnat & Mendenhall show analyst-based SUE is stronger — ours is the
    weaker but implementable variant.
  - A2: 45-day reporting lag after quarter-end (conservative; actual 10-Q
    deadlines are 40/45 days). No lookahead by construction.
  - A3: SUE freshness: only quarters ending within 180 days of the
    formation month-end are ranked (stale surprises dropped).
  - A4: Overlapping 3-month cohorts, equal-weighted; no transaction costs
    (turnover is high — monthly cohort replacement — costs would bite).
  - A5: Short side is a paper short (no borrow costs, no hard-to-borrow
    constraints); gross exposure ~1.0 (0.5 long / 0.5 short per cohort).
  - A6: EPS = netIncome / weightedAverageShsOut from the quarterly
    income statement; requires 12 quarters of EPS history per name.

SOURCE:
  - Paper/site: Bernard & Thomas (1989, JAE) — "Post-Earnings-Announcement
    Drift: Delayed Price Response or Risk Premium?"
  - URL: n/a (journal). Secondary replications consulted via web search,
    Oct 2026 (quantpedia PDF; empirical-finance GitHub replication).
  - Status: verified rules (SUE deciles, ~60-day drift window); SUE
    implemented as the standard time-series proxy.
  - What we implemented: seasonal-RW SUE, 1/99% winsorization, decile
    long/short + quintile long-only, 3-month overlapping cohorts,
    45-day reporting lag, PIT S&P 500 universe.
  - Our deviations: monthly (not daily) formation; monthly cohorts instead
    of announcement-day formation; no size adjustment of returns; paper
    short with no borrow costs (A5).
  - Validation: published 1974-86 long-short ~4.5%/quarter (~18%/yr);
    replication ~3.2%/60 trading days (quintile spread). Measured
    2017-11-30 -> 2026-10-09 (runner path, after the Nov 2026 #40
    formation-month fix): pead_ls -0.01% / -0.00 / -14.69% —
    the long-short drift is DEAD on recent large-cap data (mean SUE
    rank IC vs 63d forward returns = 0.027, t = 1.55, not significant),
    consistent with the modern decay literature. pead_long (top
    quintile, long-only): 14.66% / 0.85 / -32.81% — the SUE long leg
    behaves as a quality/momentum-flavored long book, not as PEAD.
    (Oct 15 baseline: pead_ls -0.92%, pead_long 11.91% — the residual
    gap is SUE-panel data vintage, not code: the panel was rebuilt
    Oct 15 10:23 UTC from the Oct 10 fundamentals refresh, and a fresh
    build from the current fundamentals reproduces the cached panel
    exactly; the #40 fix itself restores the pre-change code
    bit-for-bit on identical data.)
  - KNOWN LIMIT (out of scope, Nov 2026 #43 investigation): the
    diagnostic `qe` (quarter-end dates) panel is built as
    datetime64[us] under pandas 3 vs [ns] under pandas 2 — same dates,
    different resolution. The strategy reads only d['sue'], so this is
    NOT a pead bug; it is a latent merge_asof hazard for any future
    consumer of `qe`. Normalize to [ns] in build_panels if `qe` is ever
    consumed. DO NOT fix here.
  - Promotion validation (Nov 19, 2026): standalone re-measurement on
    the Nov 13 caches and the §5.5 frozen-snapshot run (vintage
    2026-11-13) both reproduce the figures above exactly (ΔCAGR
    0.00pp, 108 cohorts); runner FILE_FILTER trial 2/2 modes,
    0 omitted, same figures (runner Sharpe = CAGR/vol).

ALGORITHM INTUITION:
  Bets that prices underreact to earnings news: the surprise keeps
  drifting in the same direction for ~3 months as information diffuses.
  Ranking by standardized surprise isolates genuine news from noise.

WHEN IT WORKS:
  Earnings seasons with dispersed, genuine surprises and slow information
  diffusion (smaller/neglected names, high uncertainty). The long-short
  version is market-neutral by construction.

WHEN IT DOESN'T:
  Post-2000s decay: faster information diffusion, quant crowding and
  announcement-day repricing have compressed the drift, especially in
  large caps. Factor reversals and short squeezes hurt the short leg.

PAPER-UNIQUE ITEMS:
  - Time-series SUE (seasonal RW, 8-quarter diff std), 1/99% winsorized —
    the Bernard & Thomas specification without analyst data.
  - Decile long/short (paper) + quintile long-only (investable variant).
  - 3-month overlapping cohorts map the ~60-trading-day drift window
    onto monthly rebalancing.
  - Nov 2026 formation-month fix (#40): the SUE panel is stamped with
    calendar month-ends; the Oct 2026 month-end conversion changed the
    formation-month intersection to trading-day labels without relabeling
    the panel, dropping 114/382 formation months (382 -> 268). Fixed by
    relabeling the panel to last trading days first (all 382 months, 108
    cohorts); fixed numbers are bit-identical to the pre-change code on
    the same data (pead_ls -0.01%, pead_long 14.66%). The cached panel
    now resolves via ensure_cache() (the HERE/data/... fast path was
    broken by the quarantine move, so every sandbox run rebuilt it).

DRAWDOWN ANATOMY (measured 2017-11-30 -> 2026-10-09, runner path, Nov 2026 #40 fix):
  - pead_ls: peak 2018-09-04, trough 2021-03-08, -14.69%, NOT recovered
    by 2026-10-09. Cause: not a crash — a 2.5-year grind of a decayed
    anomaly (mean IC 0.027, insignificant). The "drawdown" is the
    strategy earning ~zero with short-side whipsaws.
    Mechanism: with no real drift, the long-short book is noise plus
    short-squeeze/rebound risk (Mar-2020 snapback inside the window).
    [observed]
  - pead_long: peak 2020-02-19, trough 2020-03-23, -32.81%, recovered
    2020-08-28. Cause: COVID crash — the long-only SUE book is ~0.9
    gross long equity, so it takes the market's drawdown.
    Mechanism: high-SUE names are pro-cyclical growers; no hedge.
    [observed]
  - pead_long: peak 2018-09-20, trough 2018-12-24, -19.47%, recovered
    2019-04-12. Cause: Q4 2018 selloff. [observed]
  - pead_long: peak 2021-12-29, trough 2022-06-16, -19.18%, recovered
    2023-07-12. Cause: 2022 bear market (duration/growth selloff).
    [observed]
  Lesson: the short leg adds nothing on this universe/window — the
  documented decay of PEAD, not an implementation bug (IC check).

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific: data/pead_sue.parquet (cached SUE panel)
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

import logging
import os

import numpy as np
import pandas as pd

from algo import Algo, relabel_to_trading_days
from data.ensure_cache import ensure_cache
from data.investable_universe import members_on
from result import AlgoResult
from trading_calendar import month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["SPY"],
    "fmp": [],
    "fred": [],
    "parquet": ["pead_sue.parquet", "sp500_prices.parquet"],
    "csv": ["fundamentals_quarterly.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
CLOSE_CACHE = os.path.join(DATA, "sp500_prices.parquet")  # 1995+ daily closes
FUND_QTR = os.path.join(DATA, "fundamentals_quarterly.csv")
# NB: no SUE_CACHE constant (Nov 2026, #40): the cached panel resolves via
# ensure_cache() / _sue_cache_path() -- HERE/data/... broke in the sandbox.

REPORT_LAG_DAYS = 45  # A2: quarter usable 45 days after quarter-end
FRESH_DAYS = 180  # A3: SUE must come from a quarter within 180 days
HOLD_MONTHS = 3
MIN_ELIGIBLE = 50  # skip cohort formation below this universe size


# ============================================================
# MODE REGISTRY
# ============================================================
PEAD_MODE_REGISTRY = {
    "pead_ls": {
        "label": "PEAD long top SUE decile / short bottom decile, 3-mo overlapping cohorts",
        "citation": "Bernard & Thomas (1989, JAE); seasonal-RW SUE proxy.",
        "tickers": {"cash": None},  # dollar-neutral long/short; no cash leg
        "long_only": False,
        "n_groups": 10,
        "hold_months": HOLD_MONTHS,
    },
    "pead_long": {
        "label": "PEAD long-only top SUE quintile, 3-mo overlapping cohorts",
        "citation": "Long-only investable variant of the SUE drift.",
        "tickers": {"cash": None},  # long-only; uninvested weight sits in 0
        "long_only": True,
        "n_groups": 5,
        "hold_months": HOLD_MONTHS,
    },
}


# ============================================================
# SUE COMPUTATION
# ============================================================
_fund_cache = {}


def _load_fundamentals():
    if "fund" in _fund_cache:
        return _fund_cache["fund"]
    df = pd.read_csv(ensure_cache("fundamentals_quarterly.csv"))
    df["date"] = pd.to_datetime(df["date"])
    _fund_cache["fund"] = df
    return df


def _symbol_sue(df, symbol):
    """SUE series for one symbol, indexed by availability date (qe + 45d).

    SUE_q = (EPS_q - EPS_{q-4}) / std(seasonal EPS diffs over prior 8 qtrs).
    Returns (sue_series, qe_series) both indexed by availability date.
    """
    inc = df[(df["symbol"] == symbol) & (df["stmt"] == "income-statement")].copy()
    inc = inc.sort_values("date").drop_duplicates("date", keep="last")
    if len(inc) < 12:
        return None, None
    eps = pd.to_numeric(inc["netIncome"], errors="coerce") / pd.to_numeric(
        inc["weightedAverageShsOut"], errors="coerce"
    )
    eps = eps.replace([np.inf, -np.inf], np.nan)
    qe = inc["date"].reset_index(drop=True)
    eps = eps.reset_index(drop=True)
    if eps.isna().all():
        return None, None
    diff = eps - eps.shift(4)  # seasonal EPS diff
    std = diff.rolling(8).std()  # std of prior 8 diffs
    # rolling(8).std() at position t uses diffs t-7..t; paper uses the 8
    # diffs ENDING at t-1 -> shift by 1 for strict no-lookahead
    sue = diff / std.shift(1)
    sue = sue.replace([np.inf, -np.inf], np.nan)
    avail = qe + pd.to_timedelta(REPORT_LAG_DAYS, unit="D")
    out = pd.DataFrame({"sue": sue.values, "qe": qe.values}, index=avail.values)
    out = out.dropna(subset=["sue"]).sort_index()
    out = out[~out.index.duplicated(keep="last")]
    if out.empty:
        return None, None
    return out["sue"], out["qe"]


def load_sue_panel(symbols=None):
    """(months x symbols) SUE + quarter-end panels, forward-filled by
    availability date. Cached to data/pead_sue.parquet.
    Build logic lives in data/build_pead_sue.py (#5 follow-up); this is a
    thin wrapper preserving the in-memory cache, parquet fast path, and
    the symbols-subset path used by tests.
    """
    if "sue" in _fund_cache:
        return _fund_cache["sue"]
    if symbols is None:
        try:
            d = pd.read_parquet(ensure_cache("pead_sue.parquet"))
            _fund_cache["sue"] = (d["sue"], d["qe"])
            return _fund_cache["sue"]
        except FileNotFoundError:
            pass  # no cached panel: build from fundamentals below
    if symbols is not None:
        # Subset path (tests/diagnostics): build full panels, then slice.
        sue_panel, qe_panel = load_sue_panel(None)
        keep = [s for s in symbols if s in sue_panel.columns]
        return sue_panel[keep], qe_panel[keep]
    from data.build_pead_sue import build_panels

    sue_panel, qe_panel = build_panels()
    try:
        pd.concat({"sue": sue_panel, "qe": qe_panel}, axis=1).to_parquet(_sue_cache_path())
    except Exception as _e:
        logging.getLogger(__name__).warning("strategy_pead.py:264 swallowed %s: %s", type(_e).__name__, _e)
        pass
    _fund_cache["sue"] = (sue_panel, qe_panel)
    return sue_panel, qe_panel


def _sue_cache_path():
    """Repo data-dir path for the cached SUE panel (Nov 2026, #40).

    The old SUE_CACHE constant joined HERE/data/..., which broke when the
    file moved to research/sandbox/: the parquet fast path never fired and
    every run rebuilt the panel from fundamentals instead.
    """
    import data.ensure_cache as _ec

    return os.path.join(_ec.HERE, "pead_sue.parquet")


def _relabel_to_trading_days(idx, px_daily):
    """Map a calendar-month-end index to last-trading-day labels (Nov 2026, #40).

    The SUE panel is stamped with calendar month-ends. The Oct 2026
    month-end conversion changed the intersection partner in
    _compute_monthly_weights to trading-day labels WITHOUT relabeling the
    SUE panel, so the intersection dropped the ~30% of months whose
    calendar month-end is not a trading day (382 -> 268 formation
    months) -- the #40 pead drift. Map by monthly period, as the B.index
    relabel at the end of _compute_monthly_weights already does.

    Track W: the mapping itself now lives in the shared
    algo.relabel_to_trading_days helper; this wrapper only restricts
    the price panel to rows with data before delegating. Verified
    identical to the hand-rolled spelling on the live panel.
    """
    _px = px_daily[px_daily.notna().any(axis=1)]
    return relabel_to_trading_days(idx, _px.index)


# ============================================================
# STRATEGY
# ============================================================
class PEADAlgo(Algo):
    PIT_MANAGED_UNIVERSE = True  # #25: loads own panel; runner supplies minimal frame
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "PEADAlgo":
        key = mode.lower()
        if key not in PEAD_MODE_REGISTRY:
            raise ValueError(f"Unknown PEAD mode: {mode}")
        cfg = PEAD_MODE_REGISTRY[key].copy()
        tickers = cfg.pop("tickers")
        return PEADAlgo(mode=key, tickers=tickers, **cfg, **kwargs)

    def __init__(
        self,
        mode="pead_ls",
        tickers=None,
        long_only=False,
        n_groups=10,
        hold_months=HOLD_MONTHS,
        index="sp500",
        **kwargs,
    ):
        super().__init__(**kwargs)
        self.mode = mode
        # Ticker ROLES live in config; logic never uses ticker literals.
        self.tickers = dict(tickers) if tickers else {}
        self.long_only = bool(long_only)
        self.n_groups = int(n_groups)
        self.hold_months = int(hold_months)
        self.index = index
        self.investable = []
        self._n_cohorts = 0

    # --------------------------------------------------------
    def _form_cohort(self, M, sue_row, qe_row, pit):
        """Weights for the cohort formed at month-end M (sums to +1/-1 or +1)."""
        # eligible: PIT member, SUE available, quarter fresh (A3)
        elig = sue_row.dropna()
        elig = elig[elig.index.isin(pit)]
        qe = qe_row.reindex(elig.index)
        fresh = (M - pd.to_datetime(qe)) <= pd.to_timedelta(FRESH_DAYS, unit="D")
        elig = elig[fresh.fillna(False)]
        if len(elig) < MIN_ELIGIBLE:
            return None
        try:
            groups = pd.qcut(elig, self.n_groups, labels=False, duplicates="drop")
        except ValueError:
            return None
        w = pd.Series(0.0, index=elig.index)
        if self.long_only:
            top = elig.index[groups == groups.max()]
            w[top] = 1.0 / len(top)
        else:
            top = elig.index[groups == groups.max()]
            bot = elig.index[groups == groups.min()]
            if len(top) == 0 or len(bot) == 0:
                return None
            w[top] = 0.5 / len(top)  # dollar-neutral per cohort (A5)
            w[bot] = -0.5 / len(bot)
        return w

    def _compute_monthly_weights(self, px_daily):
        sue_panel, qe_panel = load_sue_panel()
        # SUE panel is calendar-month-end stamped: relabel to last trading
        # days first (Nov 2026, #40 -- see _relabel_to_trading_days), so
        # the intersection below keeps all 382 formation months.
        sue_td = _relabel_to_trading_days(sue_panel.index, px_daily)
        sue_panel = sue_panel.set_axis(sue_td)
        qe_panel = qe_panel.set_axis(sue_td)
        months = sue_panel.index.intersection(month_end(px_daily[px_daily.notna().any(axis=1)], "last").index)
        tickers = list(px_daily.columns)
        self.investable = tickers
        B = pd.DataFrame(0.0, index=months, columns=tickers)

        cohorts = {}  # formation month -> weight Series
        for M in months:
            pit = set(members_on(self.index, M.date()))
            w = self._form_cohort(M, sue_panel.loc[M], qe_panel.loc[M], pit)
            if w is not None:
                cohorts[M] = w
                self._n_cohorts += 1
            # Portfolio at month-end M = equal-weight average of cohorts whose
            # 3-month holding window covers month M+1. Weights set at M apply
            # to M+1 via ffill, with the 1-day lag applied in
            # AlgoResult._recalculate (Convention A, Oct 2026 #102 — the
            # strategy-level shift(1) was removed, so the shift no longer
            # lives here); a cohort formed at d is in rows d, d+1, d+2
            # (drives returns in d+1, d+2, d+3).
            active = [
                cohorts[d] for d in cohorts if 0 <= (M.year - d.year) * 12 + (M.month - d.month) < self.hold_months
            ]
            if active:
                port = pd.concat(active, axis=1).mean(axis=1)
                B.loc[M, port.index] = port.values
        # Signal dates: calendar month-ends -> last tradable day of the month
        # (signal dates must be real trading days). Track W: same shared
        # helper as the SUE-panel relabel above.
        B.index = _relabel_to_trading_days(B.index, px_daily)
        return B

    def compute_valid_start_date(self, prices_daily):
        sue_panel, _ = load_sue_panel()
        sue_panel = sue_panel.set_axis(_relabel_to_trading_days(sue_panel.index, prices_daily))
        months = sue_panel.index.intersection(month_end(prices_daily[prices_daily.notna().any(axis=1)], "last").index)
        for M in months:
            pit = set(members_on(self.index, M.date()))
            elig = sue_panel.loc[M].dropna()
            elig = elig[elig.index.isin(pit)]
            if len(elig) >= MIN_ELIGIBLE:
                return M
        return months[0]

    def run_daily_direct(self, prices_daily, initial_wealth=1.0) -> AlgoResult:
        B_m = self._compute_monthly_weights(prices_daily)
        start = self.compute_valid_start_date(prices_daily)
        px = prices_daily.loc[start:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        B_d = B_m.reindex(px.index).ffill().fillna(0.0).reindex(columns=self.investable)
        # AlgoResult handles negative weights: r = (X-1)*B summed (A5)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        # single-stock sleeve: load constituent panel internally
        px = pd.read_parquet(ensure_cache("sp500_prices.parquet")).sort_index()
        px.columns = [c.replace(".", "-") for c in px.columns]
        return self.run_daily_direct(px)


def main():
    from utils_plotting import compute_stats

    print("=" * 72)
    print("POST-EARNINGS ANNOUNCEMENT DRIFT — validation")
    print("=" * 72)
    for mode in PEAD_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        algo = PEADAlgo.from_registry(mode)
        res = algo.run(None)
        eq = res.equity
        stats = compute_stats(eq)
        gross = res.B.abs().sum(axis=1).mean()
        print(
            f"  {eq.index[0].date()} -> {eq.index[-1].date()}  "
            f"CAGR {stats['CAGR']:.2%}  Sharpe {stats['Sharpe']:.2f}  "
            f"MaxDD {stats['MaxDD']:.2%}  cohorts {algo._n_cohorts}  "
            f"avg gross {gross:.2f}",
            flush=True,
        )
    print(
        "\nPublished: Bernard & Thomas (1989) long-short ~4.5%/qtr (~18%/yr) "
        "1974-86; replication ~3.2%/60 trading days (quintile spread). "
        "Expect heavy decay on recent large-cap data."
    )


if __name__ == "__main__":
    main()
