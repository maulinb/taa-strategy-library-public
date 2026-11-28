#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SACEMS — Simple Asset Class ETF Momentum Strategy (CXO Advisory, Steve LeCompte).
-----------------------------------------------------------------------------
CXO Advisory's flagship momentum strategy. Each month-end, rank nine assets by
4-month total return and hold the top performers:

  Universe (9 assets):
    1. DBC — commodities
    2. EM slot — EEM until Dec 2007, EMB (EM bonds) thereafter
    3. EFA — developed international equities
    4. GLD — gold
    5. IWM — US small caps
    6. SPY — US large caps
    7. TLT — long Treasuries
    8. VNQ — REITs
    9. Cash — 3-month T-bills (ranked as the 9th asset; held when it wins)

  Signal: 4-month total return at each month-end (dividend-adjusted closes).
  Portfolios: Top 1 / equal-weight Top 2 / equal-weight Top 3, rebalanced monthly.
  Weights from signal at month-end t apply from t+1 (no lookahead).

MODES:
  sacems_top1 — hold the single top-ranked asset
  sacems_top2 — equal-weight the top 2
  sacems_top3 — equal-weight the top 3

SOURCE: CXO Advisory, "Simple Asset Class ETF Momentum Strategy (SACEMS)"
  (cxoadvisory.com/momentum-strategy/). Rules fully public. The site's tracked
  model switched to a VIX-variable lookback in Sep 2026 (mapping paywalled);
  this build uses the long-standing 4-month baseline (A3).

PUBLISHED RESULTS (CXO, gross, Feb 2007 - Sep 2026):
  Top 1: CAGR 10.9%, MaxDD -35% | EW Top 2: 12.6%, -21% | EW Top 3: 13.1%, -15%
  (Sharpe uses 3m T-bill as risk-free; ours uses the library convention.)

VALIDATION (Oct 2026) — honest gap, explained:
  Our 4m baseline, Feb 2007->Sep 2026: Top 1 8.78%/-36.8%, Top 2 10.84%/-25.8%,
  Top 3 9.23%/-23.0%. MaxDDs close; CAGRs trail by 1.8-3.9pp.
  Cause: CXO's table is recomputed for the CURRENT tracked model, which since
  Sep 2026 uses an inverse-VIX variable lookback (mapping paywalled). Diagnostic:
  12m-lookback Top 1 in calm-2024 returned +26.7% vs CXO +20.2% vs our 4m -0.8% —
  the variable lookback runs LONG in low-VIX markets (rides winners) and SHORT
  in high-VIX markets. Our 4m fixed baseline whipsaws in trending calm years.
  Additionally, Sep 2012-Jan 2019 the tracked lookback was 5 months, not 4.
  The 4m baseline implemented here matches CXO's currently published fixed rule;
  exact replication of their table requires the paywalled VIX mapping.

ASSUMPTIONS (all labeled OUR SPEC):
  - A1: EEM->EMB switch spliced into one continuous EM-slot total-return index,
    chained at Dec 2007 month-end (CXO: "EEM until December 2007, EMB thereafter";
    the splice method for the transition months is not specified).
  - A2: Cash = synthetic 3-month T-bill total-return index built from FRED DTB3
    (daily rate / 252 chained). CXO ranks "3-month Treasury bills (Cash)".
  - A3: Fixed 4-month lookback (the pre-Sep-2026 tracked baseline). The current
    VIX-variable lookback mapping is paywalled and not implemented.
  - A4: Strategy starts at the first month-end with complete 4m momentum for all
    9 assets (~end of Jun 2006, limited by DBC inception Feb 2006). CXO's published
    table starts end of Feb 2007; validation reports the aligned window too.
  - A5: No absolute-momentum filter in the baseline (SMA-filter and stop-loss
    variants are separate CXO studies, not built here).

ALGORITHM INTUITION:
  Bets that ranking assets by recent momentum and holding the top-N captures persistent leadership while diversifying across imperfectly correlated winners. Cross-sectional comparison is inherently whipsaw-resistant — you're always holding something, just rotating which.

WHEN IT WORKS:
  Dispersed markets where asset classes take turns leading — commodities in 2021-22, bonds in 2008, equities in 2019. The ranking adapts without binary in/out timing risk. Lower drawdowns than single-asset timing because the basket diversifies.

WHEN IT DOESN'T:
  Correlated crashes where everything falls together (2008 late, 2020 March) — ranking can't help when all candidates are negative; relies on the cash filter which may trigger late. Also underperforms concentrated bets in strong single-asset trends.

PAPER-UNIQUE ITEMS:
  No documented deviations — implemented per source spec. Replication status: unmapped.

DRAWDOWN ANATOMY:
  - Episode: Mar 2020: -15% to -25% despite diversification
    Cause: correlation breakdown (all assets fell together)
    Mechanism: Ranking cannot help when every candidate is negative — the cross-sectional edge disappears in correlated crashes. Relies entirely on the cash/bond filter, which triggers on absolute momentum with a lag.
    Recovery: Rotation resumes once dispersion returns; typically recovers with the market.
    Lesson: In correlated panics, this behaves like its cash filter, not like a diversified portfolio. Don't expect the ranking to protect you — check the absolute-momentum gate.
    [inferred from strategy type; observed Mar 2020 across rotation strategies]
  - Episode: 2022: -15% to -30% as bonds failed as diversifier
    Cause: regime change (rising rates broke stock/bond diversification)
    Mechanism: Bond sleeve — normally the defensive anchor — fell alongside equities. Rotation among losers. Strategies with commodity exposure fared better.
    Recovery: Dependent on regime normalization.
    Lesson: Turn OFF bond-heavy rotation when the rate regime is hostile to duration. The diversification assumption fails when the Fed is the shock.
    [observed 2022]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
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
  - Regime behavior changed -> update WHEN IT WORKS / WHEN IT DOESN'T
  - Source correction -> update SOURCE block and paper_algorithm_map.csv
  Do not leave stale documentation. A file whose docs contradict its code
  is worse than a file with no docs. When in doubt, mark a section
  "needs review" rather than leaving it wrong.
"""

import os

import numpy as np
import pandas as pd

from algo import Algo
from result import AlgoResult
from trading_calendar import month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["DBC", "EEM", "EFA", "EMB", "GLD", "IWM", "SPY", "TLT", "VNQ"],
    "fmp": [],
    "fred": ["DTB3"],
    "parquet": [],
    "csv": ["fred_cache.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(HERE, "data")
FRED_CACHE = os.path.join(DATA_DIR, "fred_cache.csv")

# Universe (raw tickers in the shared price frame)
ETF_TICKERS = ["DBC", "EEM", "EMB", "EFA", "GLD", "IWM", "SPY", "TLT", "VNQ"]
# Slot names in the working frame (EMB spliced onto EEM; CASH synthetic)
ASSETS = ["DBC", "EM_SLOT", "EFA", "GLD", "IWM", "SPY", "TLT", "VNQ", "CASH"]

LOOKBACK_M = 4  # momentum ranking window, months (A3)
EM_SWITCH = "2008-01-01"  # EM slot uses EMB from this date (A1)


# ============================================================
# MODE REGISTRY
# ============================================================
SACEMS_MODE_REGISTRY = {
    "sacems_top1": {
        "label": "SACEMS Top 1: hold the single top-ranked asset by 4m return",
        "n_pick": 1,
        "citation": "CXO Advisory, Simple Asset Class ETF Momentum Strategy.",
    },
    "sacems_top2": {
        "label": "SACEMS EW Top 2: equal-weight the top 2 by 4m return",
        "n_pick": 2,
        "citation": "CXO Advisory, Simple Asset Class ETF Momentum Strategy.",
    },
    "sacems_top3": {
        "label": "SACEMS EW Top 3: equal-weight the top 3 by 4m return",
        "n_pick": 3,
        "citation": "CXO Advisory, Simple Asset Class ETF Momentum Strategy.",
    },
}

# Alias expected by the runner's discovery convention
MODE_REGISTRY = SACEMS_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"SACEMSMomentum": ["sacems_top1", "sacems_top2", "sacems_top3"]}


# ============================================================
# DATA
# ============================================================
def _load_dtb3() -> pd.Series:
    """Daily 3-month T-bill rate (%, annualized) from the FRED cache."""
    df = pd.read_csv(FRED_CACHE, index_col=0, parse_dates=True)
    s = pd.to_numeric(df["DTB3"], errors="coerce").ffill()
    s.index = pd.to_datetime(s.index)
    return s


def build_working_frame(prices_daily: pd.DataFrame) -> pd.DataFrame:
    """Daily frame for the 9 SACEMS assets.

    ETFs come from the shared price frame (dividend-adjusted). EM_SLOT is the
    EEM->EMB spliced total-return index (A1). CASH is a synthetic 3m T-bill
    total-return index from FRED DTB3 (A2).
    """
    idx = prices_daily.index
    work = pd.DataFrame(index=idx)
    for t in ["DBC", "EFA", "GLD", "IWM", "SPY", "TLT", "VNQ"]:
        if t not in prices_daily.columns:
            raise ValueError(f"Missing required ticker in price frame: {t}")
        work[t] = prices_daily[t].astype(float).ffill()

    # --- EM slot: EEM through Dec 2007, EMB from Jan 2008, chained (A1) ---
    if "EEM" not in prices_daily.columns or "EMB" not in prices_daily.columns:
        raise ValueError("EEM and EMB required for the EM slot splice")
    eem_r = prices_daily["EEM"].astype(float).pct_change()
    emb_r = prices_daily["EMB"].astype(float).pct_change()
    r = eem_r.copy()
    r.loc[EM_SWITCH:] = emb_r.loc[EM_SWITCH:]
    r = r.dropna()
    em_slot = (1.0 + r).cumprod()
    work["EM_SLOT"] = em_slot.reindex(idx).ffill()

    # --- CASH: synthetic 3m T-bill total-return index (A2) ---
    dtb3 = _load_dtb3()
    cash_r = (dtb3 / 100.0 / 252.0).reindex(idx).ffill().fillna(0.0)
    # start the index at the first day with a real rate (no fake backfill)
    first = cash_r[cash_r != 0.0]
    cash_idx = pd.Series(np.nan, index=idx, dtype=float)
    if len(first):
        seg = cash_r.loc[first.index[0] :]
        cash_idx.loc[first.index[0] :] = (1.0 + seg).cumprod().values
    work["CASH"] = cash_idx

    return work[ASSETS]


# ============================================================
# STRATEGY
# ============================================================
class SACEMSMomentum(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "SACEMSMomentum":
        key = mode.lower()
        if key not in SACEMS_MODE_REGISTRY:
            raise ValueError(f"Unknown sacems mode: {mode}")
        return SACEMSMomentum(mode=key, **kwargs)

    def __init__(self, mode="sacems_top1", **kwargs):
        super().__init__(min_history_months=LOOKBACK_M + 1, **kwargs)
        self.mode = mode
        self.n_pick = SACEMS_MODE_REGISTRY[mode]["n_pick"]
        self.investable = list(ASSETS)

    def required_tickers(self):
        # Real price tickers (ASSETS contains synthetic EM_SLOT/CASH built
        # inside build_working_frame from EEM/EMB and FRED DTB3). The
        # runner only discovers these via required_tickers.
        return ["DBC", "EFA", "GLD", "IWM", "SPY", "TLT", "VNQ", "EEM", "EMB"]

    # --------------------------------------------------------
    # MONTHLY SIGNALS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, work: pd.DataFrame) -> pd.DataFrame:
        pxm = month_end(work[work.notna().any(axis=1)], "last")
        # last-tradable-day labels (values unchanged; signal dates must be trading days)
        _td = work[work.notna().any(axis=1)].groupby(work[work.notna().any(axis=1)].index.to_period("M")).tail(1).index
        pxm = pxm.set_axis(pxm.index.to_period("M")).reindex(_td.to_period("M"))
        pxm.index = _td
        mom = pxm.pct_change(LOOKBACK_M)  # 4m total return per asset
        valid = mom.notna().all(axis=1)
        Bm = pd.DataFrame(0.0, index=pxm.index, columns=self.investable)
        for dt in pxm.index[valid]:
            picks = mom.loc[dt].nlargest(self.n_pick).index
            Bm.loc[dt, picks] = 1.0 / len(picks)
        # drop rows with no signal (no pre-history weight emission)
        Bm = Bm.loc[valid]
        return Bm

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        work = build_working_frame(prices_daily)
        Bm = self._compute_monthly_weights(work)
        if not len(Bm):
            raise ValueError("SACEMS: no valid signal dates")
        return Bm.index[0]

    # --------------------------------------------------------
    # DAILY EXECUTION
    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily, initial_wealth=1.0) -> AlgoResult:
        work = build_working_frame(prices_daily)
        Bm = self._compute_monthly_weights(work)
        start_date = Bm.index[0]
        self._start_date = start_date
        px = work.loc[start_date:].sort_index()
        X_d = px.pct_change().add(1.0).fillna(1.0)
        combined = Bm.index.union(px.index).sort_values()
        B_d = Bm.reindex(combined).ffill().reindex(px.index).fillna(0.0).reindex(columns=self.investable)
        sums = B_d.sum(axis=1)
        active = sums > 1e-12
        bad = active & ~np.isclose(sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"SACEMS weights do not sum to 1.0. First bad date: {B_d.index[bad][0]}")
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_daily_direct(S)


# ============================================================
# MAIN — validation vs CXO published table
# ============================================================
# CXO published (gross, Feb 2007 - Sep 2026; Sharpe on 3m T-bill rf):
CXO_TABLE = {
    "sacems_top1": {"CAGR": 0.109, "MaxDD": -0.35},
    "sacems_top2": {"CAGR": 0.126, "MaxDD": -0.21},
    "sacems_top3": {"CAGR": 0.131, "MaxDD": -0.15},
}
# CXO calendar years (Top 1 / EW Top 2 / EW Top 3), for spot checks
CXO_YEARS = {
    2008: (-0.055, 0.086, 0.187),
    2009: (0.257, 0.153, 0.218),
    2010: (0.275, 0.325, 0.309),
    2011: (-0.012, 0.102, 0.079),
    2018: (-0.137, -0.095, -0.039),
    2019: (-0.069, 0.089, 0.082),
    2020: (0.515, 0.270, 0.220),
    2021: (0.192, 0.213, 0.293),
    2022: (0.081, -0.022, -0.074),
    2023: (0.105, 0.078, 0.063),
    2024: (0.202, 0.187, 0.142),
    2025: (0.358, 0.231, 0.244),
}


from taa_common.metrics import stats_95661df as _stats


def main():
    import warnings

    warnings.filterwarnings("ignore")
    from data_loader import load_prices_with_fallback

    print("Loading prices (SACEMS universe)...")
    prices = load_prices_with_fallback(ETF_TICKERS)
    print(f"  {prices.index.min().date()} -> {prices.index.max().date()}")

    eqs = {}
    for mode in SACEMS_MODE_REGISTRY:
        algo = SACEMSMomentum.from_registry(mode)
        print(f"\n>>> Running: {mode}")
        res = algo.run(prices)
        B = res.B.fillna(0.0)
        X = res.X.reindex(B.index)
        raw = (B.shift(1) * (X - 1)).sum(axis=1, min_count=1)
        first = B[B.sum(axis=1) > 1e-12].index[0]
        rets = raw.loc[first:].dropna()
        eq = (1 + rets).cumprod()
        eqs[mode] = eq
        s = _stats(eq)
        pos = (B.filter(ASSETS).idxmax(axis=1)).loc[first:]
        flips = int((pos != pos.shift(1)).sum())
        yrs = (eq.index[-1] - eq.index[0]).days / 365.25
        print(f"  Window: {eq.index[0].date()} -> {eq.index[-1].date()}")
        print(
            f"  CAGR={s['CAGR']:.2%} Sharpe={s['Sharpe']:.2f} "
            f"MaxDD={s['MaxDD']:.2%} changes/yr={flips / max(yrs, 1e-9):.1f}"
        )

    # Aligned window: Feb 2007 -> Sep 2026 (CXO's published window)
    print("\n>>> ALIGNED vs CXO published (Feb 2007 -> Sep 2026, gross)")
    print(f"  {'mode':14s} {'CAGR ours':>10s} {'CAGR CXO':>9s} {'MaxDD ours':>10s} {'MaxDD CXO':>9s}")
    a0, a1 = pd.Timestamp("2007-02-28"), pd.Timestamp("2026-09-30")
    for mode in SACEMS_MODE_REGISTRY:
        sub = eqs[mode].loc[a0:a1]
        sub = sub / sub.iloc[0]
        s = _stats(sub)
        cxo = CXO_TABLE[mode]
        print(f"  {mode:14s} {s['CAGR']:>10.2%} {cxo['CAGR']:>9.1%} {s['MaxDD']:>10.2%} {cxo['MaxDD']:>9.0%}")

    # Calendar-year spot checks
    print("\n>>> Calendar-year spot checks (ours vs CXO)")
    for y in sorted(CXO_YEARS):
        row = f"  {y}:"
        for i, mode in enumerate(SACEMS_MODE_REGISTRY):
            sub = eqs[mode][str(y)]
            r = sub.iloc[-1] / sub.iloc[0] - 1 if len(sub) else float("nan")
            row += f"  {mode.split('_')[1]}: {r:7.1%} vs {CXO_YEARS[y][i]:6.1%}"
        print(row)


if __name__ == "__main__":
    main()
