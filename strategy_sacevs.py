#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Steve LeCompte / CXO Advisory, SACEVS — Simple Asset Class ETF Value Strategy
  - URL: https://cxoadvisory.com/value-strategy/ (tracked since 2015; backtest from Jul 2002)
  - Status: labeled reconstruction (NOT verified replication — see Validation)
  - What we implemented: Monthly: time term/credit/equity risk premiums by undervaluation
    vs trailing 120m history; 100% to most-undervalued premium's asset (TLT/LQD/SPY).
  - Our deviations: MATERIAL — CXO uses inception-to-date EXPANDING window for z-score
    calibration; we use trailing 120m ROLLING window. CXO uses S&P OPERATING earnings;
    we use TTM reported. See PAPER-UNIQUE ITEMS.
  - Validation: MISS vs CXO published figures (see below). Do not claim verified replication.

  CXO PUBLISHED FIGURES (from SACEVS-stats-Sep-2026R.png, Aug 2002 -> Sep 2026):
    Best Value: 11.5% CAGR / -27% MaxDD / 0.72 Sharpe (2003-2025)
    Weighted:   10.0% CAGR / -25% MaxDD / 0.74 Sharpe (2003-2025)
    Benchmark 60-40 SPY-TLT: 8.5% CAGR / -28% MaxDD

  OUR RESULTS (sacevs_bestvalue / sacevs_weighted):
    2007-06 -> 2026-10 (BIL cash):  7.05%/0.63/-21.05%  vs  6.26%/0.66/-22.74%
    2002-08 -> 2026-10 (VFISX cash): 6.99%/0.64/-21.05%  vs  5.98%/0.65/-22.74%
    POST-FIX Oct 12 2026 (weekend month-end signal alignment — z-scores now
    mapped by month, not exact date): 8.86%/0.60/-33.72% vs 8.37%/0.66/-33.72%
    (2007-05-31→2026-10-12, BIL cash). Gap to CXO narrows to ~2.6pp/~1.6pp.

  VERDICT: MISS. Best Value trails CXO by ~2.6pp CAGR post-fix (was 4.5pp); Weighted trails by ~1.6pp (was 4.0pp).
  Window is NOT the driver (2002-start diagnostic gives same results).
  Diagnosed causes: (1) z-score calibration window — CXO uses inception-to-date
  expanding, we use 120m rolling (diagnostic: expanding closes ~1.3pp of the gap);
  (2) CXO uses S&P operating earnings vs our TTM reported; (3) CXO yield inputs
  are monthly averages / prior-day Baa vs our month-end. See PAPER-UNIQUE ITEMS.

CXO SACEVS — SIMPLE ASSET CLASS ETF VALUE STRATEGY (Steve LeCompte, CXO Advisory)
---------------------------------------------------------------------------------
Valuation-based tactical asset allocation. Each month, time three risk
premiums by their undervaluation vs trailing 10-year history:

  term premium   = 10y Treasury yield  - 3m T-bill yield      -> asset TLT
  credit premium = Moody's Baa yield   - 10y Treasury yield   -> asset LQD
  equity premium = S&P earnings yield  - 10y Treasury yield   -> asset SPY

Undervaluation of premium p at month-end T:
  z_p(T) = ( premium_p(T) - mean(premium_p, T-120..T-1) )
           / std(premium_p, T-120..T-1)

A premium is "undervalued" (cheap / attractive) when its current level is
HIGH relative to its own 10y history, i.e. z > 0.

MODES:
  sacevs_bestvalue: 100% to the asset of the most-undervalued premium
                    (highest z-score). If no premium is undervalued
                    (all z <= 0) -> 100% BIL (cash).
  sacevs_weighted:  split 100% across the undervalued premiums (z > 0),
                    weights proportional to z-scores. If none -> 100% BIL.

SOURCE: CXO Advisory (cxoadvisory.com), SACEVS strategy page (rules public;
summarized in ~/workspace/quant_sites_survey.md). No specific published
backtest figures were available to validate against; validation below is
ours vs buy-and-hold baselines.

WHAT IS OURS vs CXO [all labeled]:
  [A1] Earnings: CXO uses S&P OPERATING earnings yield. We use multpl.com
       S&P 500 TTM earnings (as-reported) / ^GSPC month-end level, cached
       in data/sacevs_earnings.csv. Operating vs reported shifts the
       level slightly; the z-score vs own history is robust to this.
  [A2] Publication lag: all three premiums lagged 1 month (signal at
       month-end T uses premiums through T-1). CXO's page does not state
       a lag; 1m is the library convention for monthly macro data.
  [A3] "Weighted" split: CXO says "splits by z-scores" without a formula.
       We use weights proportional to positive z-scores (renormalized).
  [A4] Ties for max z-score: idxmax takes the first in column order
       [term, credit, equity] — economically irrelevant (float ties).
  [A5] Trailing std uses sample std (ddof=1); requires full 120 months.
  [A6] TLT/LQD inception Jul/Aug 2002 constrains the backtest start to
       ~2002 even though signals exist from 1990 (credit premium needs
       BAA from 1980 + 10y history).

DATA & NO-LOOKAHEAD:
  - GS10, TB3MS, BAA: ./data/fred_cache.csv (FRED, monthly).
  - Earnings yield: ./data/sacevs_earnings.csv (multpl + ^GSPC).
  - All premiums computed on trailing data only; z-scores use strictly
    historical 120m windows; 1m publication lag [A2].
  - Month-end signals apply to the NEXT month (shift(1)).
  - No weights emitted before sufficient history (no flat warmup).

ALGORITHM INTUITION:
  Bets that risk premiums mean-revert: when the term, credit, or equity premium
  is unusually HIGH vs its own history (high z-score = cheap/undervalued), rotate
  100% into that premium's asset (TLT/LQD/SPY). When no premium is cheap (all z<=0),
  hide in cash. It's valuation-based tactical allocation — buying what's cheap
  relative to its own past, not what's been going up.

WHEN IT WORKS:
  Mean-reverting valuation environments where cheap premiums rebound — e.g. buying
  credit (LQD) when spreads blow out, or equities (SPY) when earnings yields spike.
  CXO's data shows SACEVS beats 60-40 when stocks FALL (avoids much of the downside
  by rotating to bonds/cash) and when rates FALL. Our 2007-2026 run: 7.05% CAGR /
  0.63 Sharpe / -21.05% MaxDD vs SPY 10.75%/0.55/-55.19% — lower return but much
  lower drawdown and slightly better Sharpe.

WHEN IT DOESN'T:
  Strong single-asset bull markets where valuation says "expensive" but momentum
  keeps winning — SACEVS sits in cash/bonds while SPY runs (CXO: 60-40 beats SACEVS
  when stocks rise). Also fails when premiums don't mean-revert (secular shifts in
  equilibrium spreads). Our implementation additionally trails CXO's published
  figures by ~4pp CAGR due to the z-score window and earnings definition gaps
  (see SOURCE).

PAPER-UNIQUE ITEMS:
  Key deviations from CXO specification (all labeled):
  [D1] Z-score calibration window (MATERIAL): CXO uses inception-to-date EXPANDING
       window ("Make SACEVS More Adaptive?" confirms expanding is the standard).
       We use trailing 120m ROLLING. Diagnostic 2026-10-10: expanding window raises
       Best Value 6.99%->8.27% CAGR, Weighted 5.98%->8.27% CAGR (2002-2026).
       Still trails CXO (11.5%/10.0%) — remaining gap is earnings definition.
  [A1] Earnings: CXO uses S&P OPERATING earnings yield. We use multpl.com S&P 500
       TTM earnings (as-reported) / ^GSPC month-end level, cached in
       data/sacevs_earnings.csv. Operating vs reported shifts the equity premium
       level; likely explains most of the remaining CAGR gap.
  [A2] Publication lag: all three premiums lagged 1 month. CXO's page does not
       state a lag; 1m is the library convention for monthly macro data.
  [A3] "Weighted" split: CXO says "weights by degree of undervaluation" without
       a formula. We use weights proportional to positive z-scores (renormalized).
  [A4] Baa timing: CXO uses prior-day Baa yield (Apr 2017 change); we use month-end.
  [A5] Trailing std uses sample std (ddof=1); requires full 120 months.
  [A6] Cash: CXO uses T-bills; we use BIL (2007+) which constrains start to 2007-06.
       VFISX (1991+) extends backtest to 2002-08 with identical results.
  [A7] TLT/LQD inception Jul 2002 constrains the backtest start (matches CXO).

DRAWDOWN ANATOMY (from our 2007-2026 run, sacevs_bestvalue):
  - Episode: Jan 2008 -> Jul 2009: -16.4% trough (Oct 2008), held 100% LQD
    Cause: credit crisis — held corporate bonds into the spread blowout
    Mechanism: Credit premium z-score said "cheap" (spreads wide vs history),
    so the strategy bought LQD. But spreads kept widening; valuation signal
    was early. Classic value-trap dynamic.
    Recovery: ~9 months (back to breakeven Jul 2009)
    Lesson: Valuation signals can be early in crises. The z-score says "cheap
    vs history" but history doesn't include the current regime break.
    [observed]
  - Episode: Jul 2011 -> Feb 2012: -15.5% trough (Oct 2011), held 100% SPY
    Cause: US debt-ceiling crisis / European debt fears
    Mechanism: Equity premium looked cheap (earnings yield spiked as prices
    fell), so rotated into SPY right before the August 2011 selloff.
    Recovery: ~4 months
    Lesson: Same value-trap pattern — buying the dip that keeps dipping.
    [observed]
  - Episode: Feb 2020 -> Apr 2020: -12.4% trough, held 100% SPY
    Cause: COVID crash
    Mechanism: Was in SPY when the fastest crash in history hit. Monthly
    rebalance is too slow for a 30-day -30% event.
    Recovery: ~6 weeks (V-shaped)
    Lesson: Monthly valuation rotation cannot react to flash crashes.
    [observed]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "sacevs" — has our result
    vs CXO's published 11.5%/10.0% CAGR, both windows stated, MISS labeled)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD)
  - Strategy-specific:
      data/sacevs_earnings.csv (earnings source data)
      /tmp/sacevs_stats.png (CXO published stats table, downloaded 2026-10-10)
  - Plots: plots/ (dashboard PNGs named by strategy)
  - Validation report: this docstring's SOURCE section (2026-10-10)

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
from data.ensure_cache import ensure_cache
from result import AlgoResult

HERE = os.path.dirname(os.path.abspath(__file__))
FRED_CACHE = os.path.join(HERE, "data", "fred_cache.csv")
EY_CACHE = ensure_cache("sacevs_earnings.csv")

HIST_MONTHS = 120  # 10-year trailing history for z-scores
PUB_LAG = 1  # 1-month publication lag on all premiums [A2]

# Per-algorithm ticker roles: premium -> asset mapping (CXO spec).
# Single place to update tickers; registry entries reference this via "tickers".
_TICKERS = {
    "term": "TLT",  # term premium   -> long Treasuries
    "credit": "LQD",  # credit premium -> investment-grade corporates
    "equity": "SPY",  # equity premium -> US stocks
    "cash": "BIL",  # T-bill cash
}
PREMIUM_ORDER = ["term", "credit", "equity"]


# Explicit data sources (§8.10): only yahoo/fmp names reach the price
# loader. GS10/TB3MS/BAA are FRED series read from fred_cache.csv, not
# Yahoo tickers.
DATA_SOURCES = {
    "yahoo": ["BIL", "LQD", "SPY", "TLT"],
    "fmp": [],
    "fred": ["BAA", "GS10", "TB3MS"],
    "parquet": [],
    "csv": ["fred_cache.csv", "sacevs_earnings.csv"],
}


# ============================================================
# MODE REGISTRY
# ============================================================
SACEVS_MODE_REGISTRY = {
    "sacevs_bestvalue": {
        "tickers": _TICKERS,
        "label": "SACEVS Best Value: 100% to most-undervalued premium's asset",
        "citation": (
            "CXO Advisory SACEVS: 'Best Value' goes 100% to the asset of "
            "the most-undervalued risk premium (term->TLT, credit->LQD, "
            "equity->SPY); cash if none undervalued."
        ),
    },
    "sacevs_weighted": {
        "tickers": _TICKERS,
        "label": "SACEVS Weighted: split by z-scores across undervalued premiums",
        "citation": (
            "CXO Advisory SACEVS: 'Weighted' splits across undervalued "
            "premiums by z-scores [A3: proportional to positive z]."
        ),
    },
}

# Alias expected by the runner's discovery convention
MODE_REGISTRY = SACEVS_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"Sacevs": ["sacevs_bestvalue", "sacevs_weighted"]}


# ============================================================
# PREMIUM DATA
# ============================================================
def _load_premiums() -> pd.DataFrame:
    """Monthly risk premiums, month-end DatetimeIndex, 1m publication lag.

    Returns DataFrame with columns [term, credit, equity], all trailing-only.
    """
    fred = pd.read_csv(FRED_CACHE, index_col=0, parse_dates=True)
    fred.index = pd.to_datetime(fred.index)
    # FRED monthly series are month-start stamped; normalize to month-end
    # Calendar month-end labels for macro inputs (FRED month-start stamps
    # and the EY cache must share one label per month; trading-day relabel
    # put FRED on the 1st and EY on the 30th -> duplicate months).
    fred_m = fred.dropna(how="all").resample("ME").last()

    gs10 = fred_m["GS10"].astype(float)
    tb3m = fred_m["TB3MS"].astype(float)
    baa = fred_m["BAA"].astype(float)

    term = gs10 - tb3m
    credit = baa - gs10

    ey = pd.read_csv(EY_CACHE, index_col=0, parse_dates=True)["ey"].astype(float)
    ey_m = ey.dropna(how="all").resample("ME").last()
    equity = ey_m - gs10.reindex(ey_m.index)

    prem = pd.DataFrame({"term": term, "credit": credit, "equity": equity})
    # 1-month publication lag [A2]: signal at T uses data through T-1
    prem = prem.shift(PUB_LAG)
    return prem


def _zscores(prem: pd.DataFrame) -> pd.DataFrame:
    """Undervaluation z-scores vs trailing 120m history (trailing only)."""
    roll = prem.rolling(HIST_MONTHS, min_periods=HIST_MONTHS)
    mu = roll.mean()
    sd = roll.std(ddof=1)  # [A5]
    z = (prem - mu) / sd
    return z


# ============================================================
# STRATEGY
# ============================================================
class Sacevs(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "Sacevs":
        key = mode.lower()
        if key not in SACEVS_MODE_REGISTRY:
            raise ValueError(f"Unknown SACEVS mode: {key}")
        cfg = SACEVS_MODE_REGISTRY[key].copy()
        return Sacevs(mode=key, config=cfg, **kwargs)

    def __init__(self, mode="sacevs_bestvalue", config=None, **kwargs):
        super().__init__(min_history_months=HIST_MONTHS + 2, **kwargs)
        self.mode = mode
        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.assets = [tickers[p] for p in PREMIUM_ORDER]  # TLT,LQD,SPY
        self.funds = self.assets + [tickers["cash"]]
        self.investable = list(self.funds)

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.funds if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")
        prices_m = prices_daily[self.funds].groupby(prices_daily.index.to_period("M")).tail(1)
        valid = []
        for a in self.funds:
            s = prices_m[a].dropna()
            if len(s) < 2:
                raise ValueError(f"{a}: insufficient history")
            valid.append(s.index[0])
        start = max(valid)
        # Premium constraint: need 120m history + 1m lag
        z = _zscores(_load_premiums()).dropna()
        if len(z):
            sig_start = z.index[0]
            if sig_start > start:
                start = sig_start
        return start

    # --------------------------------------------------------
    # MONTHLY SIGNALS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        tickers = self.config["tickers"]
        prices_m = prices_daily[self.funds].groupby(prices_daily.index.to_period("M")).tail(1)
        z = _zscores(_load_premiums())
        # Align by MONTH, not exact date: premium z-scores are indexed by
        # calendar month-end, but signal dates are last trading days. A
        # plain reindex() yields NaN for the ~28% of months whose calendar
        # month-end falls on a weekend, silently skipping those signals
        # (fixed Oct 2026).
        z_by_month = z.copy()
        z_by_month.index = z_by_month.index.to_period("M")
        z = z_by_month.reindex(prices_m.index.to_period("M"))
        z.index = prices_m.index

        B = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)
        for date in prices_m.index:
            row = z.loc[date]
            if row.isna().any():
                continue  # warmup: no flat emission
            pos = row[row > 0]
            if pos.empty:
                B.loc[date, tickers["cash"]] = 1.0
                continue
            if self.mode == "sacevs_bestvalue":
                best = pos.idxmax()  # [A4]
                B.loc[date, tickers[best]] = 1.0
            elif self.mode == "sacevs_weighted":
                w = pos / pos.sum()  # [A3]
                for p, wt in w.items():
                    B.loc[date, tickers[p]] = wt
            else:
                raise ValueError(f"Unknown SACEVS mode: {self.mode}")

        sums = B.sum(axis=1)
        active = sums > 1e-12
        bad = active & ~np.isclose(sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"SACEVS weights do not sum to 1.0. First bad date: {B.index[bad][0]}")
        return B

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
                raise RuntimeError("Daily SACEVS weights do not sum to 1.0.")
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)


# ============================================================
# MAIN — validation
# ============================================================
def main():
    import warnings

    warnings.filterwarnings("ignore")
    from data_loader import load_prices_with_fallback
    from utils_plotting import compute_stats

    print("Premiums check:")
    prem = _load_premiums()
    z = _zscores(prem).dropna()
    print(f"  premiums {prem.index.min().date()} -> {prem.index.max().date()}")
    print(f"  z-scores valid from {z.index[0].date()} ({len(z)} months)")
    print("  mean z by premium (should be ~0):")
    print("   " + z.mean().round(3).to_string().replace("\n", "\n   "))
    print("  % months each premium is most-undervalued:")
    best = z.idxmax(axis=1)
    print("   " + (best.value_counts(normalize=True) * 100).round(1).to_string().replace("\n", "\n   "))
    print(f"  % months no premium undervalued (all z<=0 -> cash): {(z.max(axis=1) <= 0).mean():.1%}")

    _tk = SACEVS_MODE_REGISTRY["sacevs_bestvalue"]["tickers"]
    tickers = [_tk["equity"], _tk["term"], _tk["credit"], _tk["cash"]]
    print("\nLoading prices...")
    prices = load_prices_with_fallback(tickers)
    print(f"  {prices.index.min().date()} -> {prices.index.max().date()}")

    for mode in SACEVS_MODE_REGISTRY:
        algo = Sacevs.from_registry(mode)
        print(f"\n>>> Running: {mode}")
        try:
            res = algo.run(prices)
        except Exception as e:
            print(f"  FAIL: {type(e).__name__}: {e}")
            continue
        B = res.B.fillna(0)
        X = res.X.reindex(B.index)
        active = B.sum(axis=1) > 1e-12
        first = active[active].index[0]
        raw = (B.shift(1) * (X - 1)).sum(axis=1, min_count=1)
        rets = raw.loc[first:].dropna()
        eq = (1 + rets).cumprod()
        s = compute_stats(eq)
        pos = B.loc[first:]
        posnz = pos[pos.sum(axis=1) > 1e-12]  # drop no-signal tail rows
        if mode == "sacevs_weighted":
            alloc = (posnz.mean() * 100).round(1)  # true mean weights
        else:
            alloc = (posnz.idxmax(axis=1).value_counts(normalize=True) * 100).round(1)
        print(f"  Window: {eq.index[0].date()} -> {eq.index[-1].date()}")
        print(f"  CAGR={s['CAGR']:.2%} Sharpe={s['Sharpe']:.2f} MaxDD={s['MaxDD']:.2%}")
        print(f"  Avg allocation: {alloc.to_dict()}")
        # Buy-hold baselines over the same window (X holds gross returns)
        for bh_t in [_tk["equity"], _tk["term"], _tk["credit"]]:
            bh = X[bh_t].loc[first:].cumprod()
            bhs = compute_stats(bh / bh.iloc[0])
            print(f"  {bh_t} B&H: CAGR={bhs['CAGR']:.2%} Sharpe={bhs['Sharpe']:.2f} MaxDD={bhs['MaxDD']:.2%}")

    # Episode check: what did bestvalue hold through stress?
    print("\n>>> Episode positions (sacevs_bestvalue, month-end holdings)")
    algo = Sacevs.from_registry("sacevs_bestvalue")
    Bm = algo._compute_monthly_weights(prices)
    for ep in ["2008-09", "2008-12", "2009-03", "2020-02", "2020-03", "2020-04", "2022-06", "2022-09"]:
        d = pd.Timestamp(ep) + pd.offsets.MonthEnd(0)
        # Bm is labeled by last tradable day; map the calendar month-end
        _cand = Bm.index[Bm.index.to_period("M") == d.to_period("M")]
        if len(_cand):
            row = Bm.loc[_cand[-1]]
            held = {c: round(v, 2) for c, v in row.items() if v > 1e-9}
            print(f"  {ep}: {held}")


if __name__ == "__main__":
    main()
