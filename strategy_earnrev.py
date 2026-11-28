#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
EARNINGS-REVISION MOMENTUM — rank stocks by trailing analyst-revision
momentum (Chan, Jegadeesh & Lakonishok 1996, "Momentum Strategies",
Journal of Finance).

SOURCE:
  - Paper/site: Louis K. C. Chan, Narasimhan Jegadeesh & Josef Lakonishok
    (1996), "Momentum Strategies", Journal of Finance, Vol. 51, No. 5,
    pp. 1681-1713.
  - URL: n/a (journal); summary consulted at
    https://blankcapitalresearch.com/learn/chan-jegadeesh-lakonishok-earnings-momentum
    and the paper text at
    http://www-stat.wharton.upenn.edu/~steele/Courses/434/434Context/Momentum/MomentumStrategiesJF96.pdf
  - Replication status: labeled reconstruction with a documented data proxy.
    CJL rank stocks by 6-month changes in analysts' consensus EARNINGS
    FORECASTS (I/B/E/S) and by past returns, holding 6 months with
    overlapping cohorts. Their finding: earnings momentum (past earnings
    surprises and forecast revisions) has predictive power INDEPENDENT of
    price momentum — markets underreact to earnings news and analyst
    forecast adjustments are protracted (e.g. loser portfolios see ~2.1%
    average monthly downward forecast revision in the first 6 months after
    formation).
  - What was implemented: FMP analyst RECOMMENDATION grade revisions
    (data/analyst_grades_cache.csv) as the revision proxy: each analyst
    action is scored 1-5 by grade, the signal is the trailing-W-month sum of
    grade-score changes, winsorized 1/99% cross-sectionally; stocks ranked
    into quintiles at month-end, top quintile held long (overlapping
    cohorts, CJL-style), monthly rebalance.
  - Deviations: (1) recommendation-grade revisions, NOT consensus EPS
    forecast revisions — related but different signal (our implementable
    proxy; flagged); (2) 2011-12->2026-10 window (FMP grades history), not
    CJL's 1977-1993; (3) PIT S&P 500 large caps only, not all NYSE/AMEX;
    (4) long-only top-quintile mode is our investable variant (CJL report
    long-short spreads).
  - Validation: CJL's claim is that earnings-revision momentum predicts
    returns independently of price momentum. Measured 2012-05-31 ->
    2026-10-09 (FMP recommendation-grade revisions, PIT S&P 500):
    earnrev_long_6m 17.54% / 1.00 / -39.11%; earnrev_ls_6m (quintile
    long-short, the mode closest to the paper's spread) 0.54% / 0.22 /
    -4.99%; earnrev_long_3m 17.14% / 0.96 / -39.76%. Honest verdict: the
    long-short revision premium does NOT replicate on 2012-2026 large caps
    with this proxy — rank IC of REV6 vs 1-month forward returns is 0.0092
    (t=1.62), 0.0100 (t=1.82) after controlling for 6-month price momentum,
    i.e. statistically insignificant. The long-only headline is a
    beta/momentum-tilted large-cap book in a long bull market, not a clean
    revision premium. Contrast with strategy_pead.py: its SUE long-short
    is likewise dead (-0.18% CAGR) on the same window — both the surprise
    channel (PEAD) and the revision channel (this file) have decayed in
    large caps; only the beta-loaded long legs show up. Kept as a
    documented weak/negative on the LS mode; long-only modes kept as
    momentum-tilted equity sleeves with the caveat stated.

ALGORITHM INTUITION:
  Analysts revise views sluggishly (career risk of being the first bearer
  of bad news, confirmatory-evidence waiting — CJL's mechanism). A stock
  accumulating upgrades over 6 months is still digesting good news; the
  drift continues for months. Ranking by the SUM of grade changes captures
  both the direction and the breadth of analyst capitulation.

WHEN IT WORKS:
  In principle: earnings seasons and guidance cycles with genuine
  dispersed news and slow analyst adjustment (post-earnings revision
  waves, sector-wide estimate resets). The long-short mode is
  dollar-neutral per cohort by construction. In practice on 2012-2026
  large caps: the LS spread is ~zero (see SOURCE) — the long-only modes
  work when large-cap momentum/beta works, not because of a distinct
  revision premium.

WHEN IT DOESN'T:
  Quant-crowded, fast-diffusion regimes compress revision drift the same
  way they compressed PEAD; recommendation revisions are partly
  price-chasing (analysts upgrade after rallies), so sharp reversals and
  momentum crashes hurt the long leg; the short leg faces squeeze risk.
  Measured: the revision signal's rank IC vs 1-month forward returns is
  0.009 (t=1.6), insignificant — expect the LS mode to earn ~zero.

PAPER-UNIQUE ITEMS:
  - Revision signal (our proxy): REV_W = sum of (grade_score_new -
    grade_score_prev) over trailing W months per stock, from
    data/analyst_grades_cache.csv (FMP analyst grades, 2011-12-08 ->
    2026-10-09, 501 symbols). Grade scale 1-5 documented in GRADE_SCORE.
  - CJL's signal is the 6-month change in consensus EPS forecasts (I/B/E/S)
    — NOT available historically via FMP, so this is a documented proxy,
    not a direct replication. This is the key difference from
    strategy_pead.py: PEAD sorts on realized standardized earnings
    SURPRISE (what earnings WERE vs expected); this file sorts on analyst
    REVISIONS (how views CHANGED) — the forward-looking forecast-revision
    channel of CJL 1996.
  - Quintile sort, 6-month formation / 6-month holding with overlapping
    monthly cohorts (CJL's portfolio construction), equal-weighted;
    earnrev_long_3m is a 3m/3m robustness variant.
  - Universe: PIT S&P 500 members (members_on), prices from
    data/sp500_prices.parquet; eligible = PIT member with non-null REV.
  - No transaction costs; paper short with no borrow costs.

DRAWDOWN ANATOMY (measured 2012-05-31 -> 2026-10-09):
  - earnrev_long_6m: peak 2020-02-13, trough 2020-03-23, -39.11%, recovered
    2020-10-12. Cause: COVID crash — the long-only revision book is ~1.0
    gross long equity; upgrades concentrated in cyclicals that fell
    hardest. Deeper than the market because of the momentum tilt.
    [observed]
  - earnrev_long_6m: peak 2022-03-29, trough 2022-10-14, -20.09%,
    recovered 2023-07-12. Cause: 2022 bear — revision momentum tilted to
    growth names derated by duration. [observed]
  - earnrev_ls_6m: peak 2018-02-28, trough 2020-12-08, -4.99%, recovered
    2023-05-12. Cause: not a crash — a slow bleed of a zero-premium
    long-short book (mean IC ~0.01); the COVID whipsaw added a momentum-
    crash kicker as downgraded (short-leg) cyclicals snapped back.
    [observed]
  Lesson: with no real revision premium on this window, the LS book is
  noise; the long-only drawdowns are market drawdowns amplified by the
  momentum tilt.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific: data/earnrev_revision.parquet (cached REV panels);
    plots/strategy_earnrev_<mode>.png dashboards (written by __main__)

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

import pandas as pd

from algo import Algo
from data.ensure_cache import ensure_cache
from data.investable_universe import members_on
from result import AlgoResult

# Explicit data sources: only yahoo/fmp names reach the price loader.
# Dynamic PIT S&P 500 universe; long-only modes fully invested, LS mode
# dollar-neutral (no cash leg). Note: GRADES_PATH (analyst_grades_cache.csv)
# is defined at module level but never read — revision data is consumed
# pre-built from earnrev_revision.parquet.
DATA_SOURCES = {
    "yahoo": [],
    "fmp": [],
    "fred": [],
    "parquet": ["earnrev_revision.parquet", "sp500_prices.parquet"],
    "csv": [],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
GRADES_PATH = os.path.join(DATA, "analyst_grades_cache.csv")
CLOSE_CACHE = os.path.join(DATA, "sp500_prices.parquet")
REV_CACHE = os.path.join(DATA, "earnrev_revision.parquet")

MIN_ELIGIBLE = 50  # skip cohort formation below this universe size
N_GROUPS = 5  # quintile sort (CJL)

# Grade -> 1..5 score. Unmapped labels are skipped (delta treated as NaN).
GRADE_SCORE = {
    # 5: strong buy
    "Strong Buy": 5,
    "Conviction Buy": 5,
    "Action List Buy": 5,
    "Top Pick": 5,
    # 4: buy
    "Buy": 4,
    "Outperform": 4,
    "Market Outperform": 4,
    "Sector Outperform": 4,
    "Overweight": 4,
    "Positive": 4,
    "Accumulate": 4,
    "Gradually Accumulate": 4,
    "Long Term Buy": 4,
    "Speculative Buy": 4,
    "Above Average": 4,
    # 3: hold / neutral
    "Neutral": 3,
    "Hold": 3,
    "Equal Weight": 3,
    "Market Perform": 3,
    "Market Weight": 3,
    "Sector Perform": 3,
    "Sector Weight": 3,
    "In Line": 3,
    "Perform": 3,
    "Peer Perform": 3,
    "Average": 3,
    "Mixed": 3,
    "Cautious": 3,
    # 2: underperform
    "Underweight": 2,
    "Underperform": 2,
    "Market Underperform": 2,
    "Sector Underperform": 2,
    "Reduce": 2,
    "Below Average": 2,
    "Negative": 2,
    # 1: sell
    "Sell": 1,
    "Strong Sell": 1,
}

# Per-algorithm ticker roles. The ranked universe is PIT S&P 500 stocks
# (not a ticker list); roles are documented here as required.
TICKER_ROLES = {
    "universe": ("PIT S&P 500 members (data/investable_universe.members_on), prices data/sp500_prices.parquet"),
    "revision_data": "data/analyst_grades_cache.csv (FMP analyst grades)",
    "cash": "none — long-only modes fully invested; LS mode dollar-neutral",
}

EARNREV_MODE_REGISTRY = {
    "earnrev_long_6m": {
        "label": "CJL earnings-revision momentum: long top quintile by 6m grade-revision sum, 6m overlapping cohorts",
        "citation": "Chan, Jegadeesh & Lakonishok (1996, JoF); paper-style 6m/6m.",
        "tickers": dict(TICKER_ROLES),
        "long_only": True,
        "formation": 6,
        "hold_months": 6,
    },
    "earnrev_ls_6m": {
        "label": "Earnings-revision momentum long-short: long top / short bottom quintile, 6m overlapping cohorts",
        "citation": "CJL (1996): revision-sorted spread, independent of price momentum.",
        "tickers": dict(TICKER_ROLES),
        "long_only": False,
        "formation": 6,
        "hold_months": 6,
    },
    "earnrev_long_3m": {
        "label": "Earnings-revision momentum: long top quintile by 3m revision sum, 3m overlapping cohorts",
        "citation": "Robustness variant (3m formation, not in the paper).",
        "tickers": dict(TICKER_ROLES),
        "long_only": True,
        "formation": 3,
        "hold_months": 3,
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"EarnRevAlgo": ["earnrev_long_6m", "earnrev_ls_6m", "earnrev_long_3m"]}

_rev_cache = {}


def load_revision_panels(formations=(3, 6)):
    """(months x symbols) trailing-W-month grade-revision-sum panels.

    Each analyst action contributes delta = score(new) - score(prev) on its
    action date; unmapped grades and missing previous grades are skipped.
    Panels are forward-summed over trailing windows at month-ends — no
    lookahead by construction. Cached to data/earnrev_revision.parquet.
    Build logic lives in data/build_earnrev_revision.py (#5); this is a
    thin wrapper preserving the in-memory cache and parquet fast path.
    """
    key = tuple(sorted(formations))
    if key in _rev_cache:
        return _rev_cache[key]
    if os.path.exists(REV_CACHE):
        d = pd.read_parquet(ensure_cache("earnrev_revision.parquet"))
        out, _have = {}, set()
        for c in d.columns:
            k = c[0] if isinstance(c, tuple) else c
            if isinstance(k, str) and k.startswith("rev_"):
                w = int(k.split("_")[1][:-1])
                sym = c[1] if isinstance(c, tuple) else k
                out.setdefault(w, {})[sym] = d[c]
        out = {w: pd.DataFrame(v, index=d.index) for w, v in out.items()}
        if all(w in out for w in key):
            _rev_cache[key] = out
            return out
    from data.build_earnrev_revision import build_panels

    out = build_panels(key)
    try:
        pd.concat({f"rev_{w}m": out[w] for w in out}, axis=1).to_parquet(REV_CACHE)
    except Exception as _e:
        logging.getLogger(__name__).warning("strategy_earnrev.py:239 swallowed %s: %s", type(_e).__name__, _e)
        pass
    _rev_cache[key] = out
    return out


class EarnRevAlgo(Algo):
    """CJL (1996) earnings-revision momentum on FMP analyst grade revisions."""

    PRICE_TYPE = "absolute"
    PIT_MANAGED_UNIVERSE = True

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "EarnRevAlgo":
        key = mode.lower()
        if key not in EARNREV_MODE_REGISTRY:
            raise ValueError(f"Unknown earnings-revision mode: {mode}")
        cfg = EARNREV_MODE_REGISTRY[key].copy()
        tickers = cfg.pop("tickers")
        return EarnRevAlgo(mode=key, tickers=tickers, **cfg, **kwargs)

    def __init__(
        self, mode="earnrev_long_6m", tickers=None, long_only=True, formation=6, hold_months=6, index="sp500", **kwargs
    ):
        super().__init__(**kwargs)
        self.mode = mode
        # Ticker ROLES live in config; logic never uses ticker literals.
        self.tickers = dict(tickers) if tickers else {}
        self.long_only = bool(long_only)
        self.formation = int(formation)
        self.hold_months = int(hold_months)
        self.index = index
        self.investable = []
        self._n_cohorts = 0

    # --------------------------------------------------------
    def _form_cohort(self, M, rev_row, pit):
        elig = rev_row.dropna()
        elig = elig[elig.index.isin(pit)]
        # drop zero-revision names? No — zeros are informative (no revisions).
        if len(elig) < MIN_ELIGIBLE:
            return None
        try:
            groups = pd.qcut(elig, N_GROUPS, labels=False, duplicates="drop")
        except ValueError:
            return None
        if groups.isna().all():
            return None  # degenerate sort (e.g. all-zero revisions)
        w = pd.Series(0.0, index=elig.index)
        top = elig.index[groups == groups.max()]
        if self.long_only:
            w[top] = 1.0 / len(top)
        else:
            bot = elig.index[groups == groups.min()]
            if len(top) == 0 or len(bot) == 0:
                return None
            w[top] = 0.5 / len(top)
            w[bot] = -0.5 / len(bot)
        return w

    def _compute_monthly_weights(self, px_daily):
        panels = load_revision_panels((self.formation,))
        rev = panels[self.formation]
        months = rev.index.intersection(px_daily[px_daily.notna().any(axis=1)].resample("ME").last().index)
        tickers = list(px_daily.columns)
        self.investable = tickers
        B = pd.DataFrame(0.0, index=months, columns=tickers)

        cohorts = {}
        for M in months:
            pit = set(members_on(self.index, M.date()))
            w = self._form_cohort(M, rev.loc[M], pit)
            if w is not None:
                cohorts[M] = w
                self._n_cohorts += 1
            # Portfolio at month-end M = equal-weight average of cohorts
            # whose holding window covers month M+1 (ffill below; the runner's
            # B.shift(1) applies the one-day execution lag).
            active = [
                cohorts[d] for d in cohorts if 0 <= (M.year - d.year) * 12 + (M.month - d.month) < self.hold_months
            ]
            if active:
                # Jegadeesh-Titman 1/k: equal-weight average of the active
                # cohorts. NaN-skipping mean() divides each name by its
                # OWN cohort count (row sums up to ~1.29 with eligibility
                # churn); sum / k divides every name by the same k.
                port = pd.concat(active, axis=1).sum(axis=1) / len(active)
                B.loc[M, port.index] = port.values
        # Signal dates: calendar month-ends -> last tradable day of the month
        # (signal dates must be real trading days).
        _td = (
            px_daily[px_daily.notna().any(axis=1)]
            .groupby(px_daily[px_daily.notna().any(axis=1)].index.to_period("M"))
            .tail(1)
            .index
        )
        _td_by_p = pd.Series(_td.values, index=_td.to_period("M"))
        B.index = pd.DatetimeIndex([_td_by_p.get(p, d) for d, p in zip(B.index, B.index.to_period("M"), strict=True)])
        # Trim warmup: no zero-filling before the first formed cohort.
        nz = B.abs().sum(axis=1)
        first = nz[nz > 1e-12].index.min()
        if first is None or pd.isna(first):
            return B.iloc[0:0]
        return B.loc[first:]

    def compute_valid_start_date(self, prices_daily):
        panels = load_revision_panels((self.formation,))
        rev = panels[self.formation]
        months = rev.index.intersection(prices_daily[prices_daily.notna().any(axis=1)].resample("ME").last().index)
        for M in months:
            pit = set(members_on(self.index, M.date()))
            elig = rev.loc[M].dropna()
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
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        px = pd.read_parquet(ensure_cache("sp500_prices.parquet")).sort_index()
        return self.run_daily_direct(px)


def main():
    from utils_plotting import compute_stats

    print("=" * 72)
    print("CHAN-JEGADEESH-LAKONISHOK (1996) EARNINGS-REVISION MOMENTUM")
    print("FMP analyst-grade revision proxy (NOT I/B/E/S EPS revisions)")
    print("=" * 72)
    for mode in EARNREV_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        algo = EarnRevAlgo.from_registry(mode)
        res = algo.run(None)
        eq = res.equity
        stats = compute_stats(eq)
        nan_w = int(res.B.isna().sum().sum())
        gross = res.B.abs().sum(axis=1).mean()
        print(
            f"  {eq.index[0].date()} -> {eq.index[-1].date()}  "
            f"CAGR {stats['CAGR']:.2%}  Sharpe {stats['Sharpe']:.2f}  "
            f"MaxDD {stats['MaxDD']:.2%}  cohorts {algo._n_cohorts}  "
            f"NaN-w {nan_w}  avg-gross {gross:.2f}",
            flush=True,
        )
        # worst drawdown episode
        dd = eq / eq.cummax() - 1
        trough = dd.idxmin()
        peak = eq.loc[:trough].idxmax()
        rec = eq.loc[trough:]
        recovered = rec[rec >= eq.loc[peak]].index.min()
        print(
            f"  worst DD: peak {peak.date()} -> trough {trough.date()} "
            f"({dd.min():.2%}), recovered "
            f"{recovered.date() if pd.notna(recovered) else None}",
            flush=True,
        )
        out = os.path.join(HERE, "plots", f"strategy_earnrev_{mode}.png")
        os.makedirs(os.path.dirname(out), exist_ok=True)
        try:
            from utils_plotting import plot_standard_dashboard

            port_rets = eq.pct_change(fill_method=None)
            # benchmark: equal-weight PIT-S&P-500 price universe, monthly
            pxb = pd.read_parquet(ensure_cache("sp500_prices.parquet")).sort_index()
            bench = (
                pxb[pxb.notna().any(axis=1)]
                .resample("ME")
                .last()
                .pct_change(fill_method=None)
                .mean(axis=1)
                .add(1.0)
                .fillna(1.0)
                .cumprod()
                .reindex(eq[eq.notna().any(axis=1)].resample("ME").last().index)
                .ffill()
            )
            plot_standard_dashboard(
                eq, bench, port_rets=port_rets, weights=res.B, title=f"Earnings-revision momentum {mode}"
            )
            import matplotlib.pyplot as plt

            plt.savefig(out, dpi=110, bbox_inches="tight")
            plt.close()
        except Exception as e:
            print(f"  plot skipped: {e}")
    print(
        "\nCJL (1996): earnings momentum predicts returns independently of "
        "price momentum; analyst forecast adjustments are protracted."
    )


if __name__ == "__main__":
    main()
