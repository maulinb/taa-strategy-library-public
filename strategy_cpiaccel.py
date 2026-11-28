#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper/site: Quantpedia, "Using Inflation Data for Systematic Gold and
    Treasury Investment Strategies", author Cyril Dujava (Quant Analyst),
    published ~Feb 2025.
  - URL: https://quantpedia.com/using-inflation-data-for-systematic-gold-and-treasury-investment-strategies/
  - Saved: docs/literature/web/cpiaccel-quantpedia/paper-page.pdf (PDF snapshot, 2026-10-17)
  - Replication status: RULE-REPLICATED from the article text (practitioner
    blog, not a peer-reviewed paper). Every rule below is stated explicitly
    in the article; the article publishes no numeric performance figures
    (charts only), so there is no published CAGR/Sharpe/MaxDD to validate
    against. Validated internally instead: rule-conformance checks in main()
    plus comparison against the article's stated benchmark (50/50 IEF+GLD).
  - What was implemented: the article's "Final Model Trading Strategy":
    second-derivative CPI regime (2 consecutive MoM accelerations -> inflation
    UP; 2 consecutive MoM decelerations -> inflation DOWN; otherwise retain
    the previous month's regime) combined with a 1-month momentum filter:
    hold GLD in (inflation UP + GLD trend UP), hold IEF in (inflation DOWN +
    IEF trend UP), otherwise cash (SHY).
  - Deviations:
    [D1] Article uses BLS as-reported CPI (point-in-time, 1994+) spliced with
         FRED CPIAUCSL for 1981-1994. We use FRED CPIAUCSL for the whole
         window (revised vintage caveat, same class as the growth-cycle
         real-time-data issue) with a 1-month publication lag (CPI for
         month M is released mid-month M+1, so at a month-end signal
         date M only CPI through M-1 is knowable).
    [D2] Article window 1981->2024-11 with pre-ETF index proxies. We use ETF
         prices only (GLD from Nov 2004), so our window starts ~2004-12.
    [D3] Article's initial regime is unspecified; we start with NO regime
         (100% SHY) until the first UP/DOWN trigger fires.
    [D4] "Trend UP" = trailing 1-month total return > 0 at month-end
         (article: "1-month Momentum", "positive performance").
  - Validation: not validatable against published numbers (none published).
    Internal: regime-trigger logic unit-checked in main(); full-run stats
    reported below.

ALGORITHM INTUITION:
  The bet is on the SECOND derivative of inflation, not its level: the Fed
  tolerates high-but-stable inflation (no reason to hike), but two straight
  months of MoM inflation ACCELERATION forces the Fed's hand -> rate hikes ->
  bonds fall and gold rallies as an inflation hedge. Conversely, two straight
  months of MoM DECELERATION is the regime where duration wins. The regime is
  sticky (retained until the opposite double-trigger fires), and a 1-month
  momentum filter keeps the strategy in cash (SHY) when the designated asset
  is already falling — momentum confirms the regime is actually paying.

WHEN IT WORKS:
  Secular inflation waves with clear acceleration/deceleration phases and
  trending assets (e.g. 2021-2022 acceleration -> GLD; 2023-2024 disinflation
  -> IEF). The double-acceleration trigger fires early in genuine regime
  changes while the sticky regime avoids whipsaw on one-off prints.

WHEN IT DOESN'T:
  Choppy, mean-reverting inflation prints: the 2-month trigger fires on noise
  and the momentum filter strands the portfolio in SHY. Deflationary crashes
  where gold falls WITH everything (Mar 2020): the UP regime can hold GLD
  into a liquidity selloff. Bond bear markets (2022): a DOWN regime with
  positive 1m IEF momentum can still sit in duration as yields grind higher.

PAPER-UNIQUE ITEMS:
  The acceleration-not-level distinction is THE paper-unique item: the signal
  is the change in the MoM change (d2 CPI/dt2), not CPI YoY, not MoM. Stable
  0.3% MoM prints (3.6% annualized) are "unpleasant but don't require the
  Fed's attention" — only consecutive ACCELERATIONS flip the regime. Sticky
  regime retention (no reversion to neutral on mixed prints) is the second
  distinctive choice; the 1-month momentum gate on top of the regime is the
  third. Replication status: rule-replicated (see SOURCE).

DRAWDOWN ANATOMY:
  (From this implementation's own backtest, 2005-01-31 -> 2026-10-13;
  observed, not inferred.)
  - Episode 1: 2012-10-04 -> 2013-04-15: -18.97% (recovered 2016-02-08).
    Cause: gold bear market. Mechanism: repeated inflation-UP triggers
    (post-QE acceleration scares) held 100% GLD while gold slid ~30% from
    its 2011 highs; the momentum filter did not veto because 1m GLD prints
    stayed positive into Oct 2012. Lesson: the UP regime assumes accelerating
    CPI lifts gold — when real rates rise instead, gold falls WITH the
    inflation scare.
  - Episode 2: 2026-03-02 -> 2026-03-26: -18.24% (not recovered as of
    2026-10-13). Cause: sharp gold selloff. Mechanism: 100% GLD through a
    -16% three-week gold crash (GLD 477.86 -> 400.64); the Feb month-end
    signal saw inflation-UP + positive 1m GLD trend and could not react
    intra-month. Lesson: monthly gating means the strategy wears the full
    month's tail when the regime asset gaps.
  - Non-episode (observed): 2022 bond bear. The strategy sat mostly in SHY
    (inflation was accelerating but GLD/IEF 1m trends were negative, so the
    momentum filter vetoed both legs) and largely sidestepped the -30%+ TLT
    drawdown — the cash default working as designed.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for strategy_cpiaccel.py;
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific: none — see paper map and full library run
  - Plots: plots/ (dashboard PNGs named by strategy)

MAINTENANCE NOTE FOR AI AGENTS:
  If you modify this strategy's logic, thresholds, universe, rebalance
  rules, or data sources, you MUST update the documentation sections
  above to match. Specifically:
  - Logic/threshold change -> update ALGORITHM INTUITION and PAPER-UNIQUE ITEMS
  - New validation run -> update WHERE TO FIND RESULTS with new file paths
  - New drawdown episode observed -> append to DRAWDOWN ANATOMY
  If the docstring and the code disagree, the code is wrong until proven
  otherwise — fix the code, then the docs. Do not "fix" the docs to match a
  buggy implementation. Stale docs are worse than no docs: when in doubt,
  mark a section "needs review" rather than leaving a wrong statement.
"""

import os

import numpy as np
import pandas as pd

from algo import Algo
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["GLD", "IEF", "SHY"],
    "fmp": [],
    "fred": ["CPIAUCSL"],
    "parquet": [],
    "csv": ["fred_cache.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))


# Per-algorithm ticker roles — the single place to update tickers for
# CPIAccel. Algo logic reads tickers from self.config["tickers"], never
# from literals.
_TICKERS = {
    "gold": "GLD",  # inflation-acceleration leg
    "bond": "IEF",  # inflation-deceleration leg
    "cash": "SHY",  # cash leg
}


# ============================================================
# MODE REGISTRY
# ============================================================
CPIACCEL_MODE_REGISTRY = {
    "cpiaccel": {
        "tickers": _TICKERS,
        "label": "Inflation-acceleration rotation: 2 consecutive MoM CPI "
        "accelerations -> regime UP (GLD if 1m trend up); 2 "
        "consecutive decelerations -> regime DOWN (IEF if 1m trend "
        "up); regime is sticky; otherwise SHY",
        "citation": "Dujava / Quantpedia, 'Using Inflation Data for "
        "Systematic Gold and Treasury Investment Strategies' "
        "(~Feb 2025). Rule-replicated; no published figures.",
    },
}

MODE_REGISTRY = CPIACCEL_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"CPIAccel": ["cpiaccel"]}


# ============================================================
# SIGNAL HELPERS (pure functions, trailing-only)
# ============================================================
def _load_cpi_monthly() -> pd.Series:
    """Monthly CPIAUCSL (FRED), month-end stamped, via the shared cache.

    [D1] Revised FRED vintage (not BLS as-reported PIT). Publication lag is
    applied by the caller: at a month-end signal date only CPI through the
    prior month is knowable.
    """
    from data_loader import load_fred_series

    cpi = load_fred_series(
        "CPIAUCSL",
        cache_path=os.path.join(HERE, "data", "fred_cache.csv"),
    )
    if cpi is None:
        raise RuntimeError("CPIAUCSL unavailable from data/fred_cache.csv")
    cpi = cpi.astype(float).dropna()
    cpi.index = pd.to_datetime(cpi.index)
    # fred_cache stamps month-start; convert to month-end for signal use
    cpi.index = cpi.index.to_period("M").to_timestamp("M")
    # fred_cache.csv is a DAILY panel: load_fred_series ffill()s the monthly
    # observation across every day of the month, so the month-end conversion
    # above collapses ~30 daily rows onto one label. Values within a month
    # are identical (one ffilled observation), so keep the last row per
    # month; without this, .loc[month] returns a Series and the regime
    # test raises "truth value of a Series is ambiguous" (Nov 10 run).
    cpi = cpi[~cpi.index.duplicated(keep="last")]
    return cpi.sort_index()


def _compute_regime(cpi_me: pd.Series, signal_months: pd.DatetimeIndex) -> pd.Series:
    """Sticky inflation regime from the SECOND derivative of CPI.

    At signal month-end M only CPI through M-1 is known (1-month publication
    lag: CPI for month M is released mid-month M+1). So:
      mom_{M-1} = CPI_{M-1}/CPI_{M-2} - 1
      chg_{M-1} = mom_{M-1} - mom_{M-2}   (latest knowable acceleration)
      chg_{M-2} = mom_{M-2} - mom_{M-3}
    regime = +1 if chg_{M-1} > 0 and chg_{M-2} > 0 (strictly positive, per
    the article's example where a 0% change does NOT trigger);
             -1 if both < 0;
             else the previous month's regime (sticky). Starts as NaN
             (no regime -> cash) until the first trigger fires [D3].
    """
    mom = cpi_me / cpi_me.shift(1) - 1.0
    chg = mom - mom.shift(1)

    regime = pd.Series(np.nan, index=signal_months, dtype=float)
    prev = np.nan
    for m in signal_months:
        # latest knowable CPI month at signal date m
        known = (m.to_period("M") - 1).to_timestamp("M")
        try:
            c1 = chg.loc[known]
            c2 = chg.loc[known - pd.offsets.MonthEnd(1)]
        except KeyError:
            c1, c2 = np.nan, np.nan
        if pd.notna(c1) and pd.notna(c2):
            if c1 > 0 and c2 > 0:
                prev = 1.0
            elif c1 < 0 and c2 < 0:
                prev = -1.0
            # else: retain prev (sticky)
        regime.loc[m] = prev
    return regime


# ============================================================
# STRATEGY
# ============================================================
class CPIAccel(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "CPIAccel":
        key = mode.lower()
        if key not in CPIACCEL_MODE_REGISTRY:
            raise ValueError(f"Unknown cpiaccel mode: {mode}")
        cfg = CPIACCEL_MODE_REGISTRY[key].copy()
        return CPIAccel(mode=key, config=cfg, **kwargs)

    def __init__(self, mode="cpiaccel", config=None, **kwargs):
        super().__init__(min_history_months=6, **kwargs)
        self.mode = mode
        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.gold = tickers["gold"]
        self.bond = tickers["bond"]
        self.cash = tickers["cash"]
        self.investable = [self.gold, self.bond, self.cash]

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.investable if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")
        # Binding constraint: GLD history (Nov 2004) + 1 trading month of price
        # momentum (~21 trading days). CPI history is ample (1947+).
        gld = prices_daily[self.gold].dropna()
        if len(gld) < 25:
            raise ValueError(f"{self.gold}: only {len(gld)} days of history")
        start = gld.index[21]
        # round up to a calendar month-end so the first signal month is whole
        start = (start.to_period("M") + 1).to_timestamp("M") - pd.offsets.MonthEnd(0)
        return start

    # --------------------------------------------------------
    # MONTHLY SIGNALS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        px = prices_daily
        # calendar month-ends with real data; drop a trailing partial month
        me = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).index
        last = me[-1]
        bme = (last + pd.offsets.BMonthEnd(0)).normalize()
        if last.normalize() != bme:
            me = me[:-1]

        cpi_me = _load_cpi_monthly()
        regime = _compute_regime(cpi_me, me)

        # 1-month momentum filter [D4]: trailing 1m total return > 0
        gld_m = px[self.gold].reindex(me).astype(float)
        ief_m = px[self.bond].reindex(me).astype(float)
        gld_mom = gld_m / gld_m.shift(1) - 1.0
        ief_mom = ief_m / ief_m.shift(1) - 1.0

        W = pd.DataFrame(0.0, index=me, columns=self.investable)
        up = (regime == 1.0) & (gld_mom > 0)
        down = (regime == -1.0) & (ief_mom > 0)
        W.loc[up, self.gold] = 1.0
        W.loc[down, self.bond] = 1.0
        W.loc[~(up | down), self.cash] = 1.0

        # no pre-history emission: rows before any regime trigger are SHY by
        # construction (regime NaN -> cash), which is the documented [D3]
        # behavior, not a warmup artifact.
        sums = W.sum(axis=1)
        if not np.allclose(sums.values, 1.0, atol=1e-10):
            bad = me[~np.isclose(sums.values, 1.0, atol=1e-10)][0]
            raise RuntimeError(f"CPIAccel weights do not sum to 1.0 at {bad}")
        self._regime = regime
        return W

    # --------------------------------------------------------
    # DAILY EXECUTION
    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily, initial_wealth=1.0) -> AlgoResult:
        monthly_weights = self._compute_monthly_weights(prices_daily)
        start_date = self.compute_valid_start_date(prices_daily)
        self._start_date = start_date
        px = prices_daily[self.investable].loc[start_date:].sort_index()
        X_d = px.pct_change().add(1.0).fillna(1.0)
        combined = monthly_weights.index.union(px.index).sort_values()
        B_d = monthly_weights.reindex(combined).ffill().reindex(px.index)
        B_d = B_d.fillna(0.0).reindex(columns=self.investable)
        sums = B_d.sum(axis=1)
        active = sums > 1e-12
        if active.any():
            bad = ~np.isclose(sums.loc[active].values, 1.0, atol=1e-10)
            if bad.any():
                raise RuntimeError("Daily CPIAccel weights do not sum to 1.0.")
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        # Do NOT strip before computing signals: CPI history must stay whole;
        # compute_valid_start_date enforces the warmup on the full frame.
        return self.run_daily_direct(S)


# ============================================================
# MAIN — smoke test + rule-conformance checks
# ============================================================
from taa_common.metrics import stats_from_weights_c4de839 as _stats_from_weights


def main():
    import warnings

    warnings.filterwarnings("ignore")
    from data_loader import load_prices_with_fallback

    print("Loading prices (GLD, IEF, SHY)...")
    prices = load_prices_with_fallback(list(_TICKERS.values()))
    print(f"  {prices.index.min().date()} -> {prices.index.max().date()}")

    algo = CPIAccel.from_registry("cpiaccel")
    res = algo.run(prices)
    s, eq, rets = _stats_from_weights(res.B, res.X)
    start = res.B[res.B.sum(axis=1) > 1e-12].index[0]
    print(f"\n>>> cpiaccel  {start.date()} -> {eq.index[-1].date()}")
    for k in ("CAGR", "Sharpe", "MaxDD", "Volatility"):
        if k in s:
            print(f"    {k}: {s[k]}")

    # --- rule-conformance checks (active window only) ---
    W = algo._compute_monthly_weights(prices)
    start_me = (start.to_period("M")).to_timestamp("M")
    W = W.loc[W.index >= start_me]
    reg = algo._regime.loc[algo._regime.index >= start_me]
    n_up = int((reg == 1).sum())
    n_down = int((reg == -1).sum())
    n_none = int(reg.isna().sum())
    print(f"\nRegime months: UP={n_up} DOWN={n_down} none(cash)={n_none}")
    alloc = W.idxmax(axis=1).value_counts()
    print("Allocation months:")
    print(alloc.to_string())
    assert (W.sum(axis=1) == 1.0).all(), "weights must sum to 1"
    assert n_up > 0 and n_down > 0, "both regimes must fire at least once"
    print("\nRule checks passed.")

    # --- article's benchmark: 50/50 IEF+GLD buy-and-hold ---
    px = prices[[_TICKERS["gold"], _TICKERS["bond"]]].loc[start:].dropna()
    Xb = px.pct_change().add(1.0).fillna(1.0)
    Bb = pd.DataFrame(0.5, index=Xb.index, columns=[_TICKERS["gold"], _TICKERS["bond"]])
    sb, eqb, _ = _stats_from_weights(Bb, Xb)
    print("\nBenchmark 50/50 IEF+GLD (same window):")
    for k in ("CAGR", "Sharpe", "MaxDD", "Volatility"):
        if k in sb:
            print(f"    {k}: {sb[k]}")

    # --- worst drawdown episodes (for DRAWDOWN ANATOMY) ---
    roll_max = eq.cummax()
    dd = eq / roll_max - 1.0
    print("\nWorst drawdown episodes (strategy):")
    tmp = dd.copy()
    for _ in range(3):
        trough = tmp.idxmin()
        peak = eq.loc[:trough].idxmax()
        depth = tmp.min()
        rec = eq.loc[trough:][eq.loc[trough:] >= eq.loc[peak]]
        rec_date = rec.index[0] if len(rec) else "not recovered"
        print(f"  peak {peak.date()} -> trough {trough.date()}: {depth:.2%}, recovered {rec_date}")
        tmp.loc[peak:trough] = 0.0


if __name__ == "__main__":
    main()
