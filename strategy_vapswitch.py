#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper: Ghazi, M.A., Schneider, M. & Strauss, J. (2025),
    "Volatility-amplified pessimism and the momentum anomaly",
    Journal of Empirical Finance 84: 101653.
    DOI: 10.1016/j.jempfin.2025.101653
  - Status: LABELED RECONSTRUCTION — built from the paper's abstract/
    headline claims only (full text not available). Do NOT attribute
    specific thresholds or results to Ghazi et al.
  - What we implemented: a volatility-amplified pessimism (VAP) index =
    trailing realized volatility x a pessimism proxy; high VAP -> hold
    the market portfolio (SPY); low VAP -> hold a momentum portfolio
    (MTUM as the ETF proxy). Threshold: trailing-252-trading-day median
    of the daily VAP index (task spec: "median or top-tercile split" —
    median chosen for maximal out-of-sample-style simplicity; labeled).
  - Deviations from the paper (inferred from abstract only):
      * Pessimism proxy = VIX level (^VIX close). The paper's pessimism
        measure is not public from the abstract; VIX is the simplest PIT
        proxy (task-sanctioned: "VIX is simplest and PIT").
      * Realized vol = trailing 21-trading-day std of SPY daily returns
        (annualized). The paper's vol window is unknown; 21d is the
        standard 1-month realized-vol convention.
      * VAP = RV_21d x VIX (multiplicative, per the "volatility-amplified"
        name). Additive vs multiplicative combination is unknown from the
        abstract — multiplicative is our labeled reading of the name.
      * Momentum portfolio = MTUM (iShares MSCI USA Momentum Factor
        ETF), not a cross-sectional 12-1 stock momentum portfolio.
      * Rebalance: monthly, month-end signal -> position from the next
        trading day (daily shift-1 book, close-to-close; see
        PAPER-UNIQUE ITEMS — not next-open, labeled).
      * Window: MTUM inception 2013-04 -> effective start ~2014-05 after
        the 252d VAP-median warmup.
  - Published numbers we validate against: none quoted from the abstract
    (no numeric claim available); validation is directional only — does
    the switch beat a static blend on a risk-adjusted basis?
  - Validation (measured) 2026-11-14, see WHERE TO FIND RESULTS.

ALGORITHM INTUITION:
  Pessimism about future returns is most damaging to momentum precisely
  when it is amplified by high realized volatility — the paper's core
  claim. Momentum is a crowded, sentiment-sensitive anomaly: when
  investors are pessimistic AND volatility is high, momentum crashes
  cluster (momentum's option-like payoff turns against it in panics).
  In calm, low-pessimism regimes, momentum's premium accrues normally.
  The switch therefore treats VAP as a regime filter: high VAP = sit out
  momentum and hold the market; low VAP = harvest the momentum premium.

WHEN IT WORKS:
  Momentum-crash regimes where pessimism spikes before/during the crash
  (2009 rebound, 2020-03, 2022): the filter exits MTUM into SPY ahead of
  (or during) momentum drawdowns. Long low-vol bull markets where the
  VAP median adapts and the strategy stays in momentum for the premium.

WHEN IT DOESN'T:
  False positives — VAP spikes (high RV x high VIX) that resolve without
  a momentum crash (2018-Q4, 2020-09): the strategy sits in SPY and
  misses a momentum snapback. Low-vol grinding bears where VAP stays
  below median the whole time (no protection triggered, e.g. 2015-16
  chop). Regime where momentum itself underperforms the market for years
  (2019-2020 growth run: MTUM lagged broad beta).

PAPER-UNIQUE ITEMS:
  - VAP_base(t) = RV_21d(t) x VIX(t); VAP_vixonly(t) = VIX(t) (sensitivity
    mode: drops the realized-vol amplification).
  - RV_21d = trailing-21-trading-day std of SPY daily returns x sqrt(252),
    min_periods=21, computed on the close at t using returns up to t
    (PIT; no shift needed since the window is strictly trailing).
  - Threshold = trailing-252-trading-day median of daily VAP, evaluated
    at month-end T from values <= T (PIT, min_periods=252).
  - Rule at month-end T: VAP(T) > median_252(T) -> 100% SPY next month;
    else -> 100% MTUM.
  - Execution: month-end signal at close -> daily target book ffill +
    shift(1), i.e. the new position earns from the NEXT trading day's
    close (close-to-close). This is the library's ETF-strategy convention
    (vixbottom/gtaa13), labeled here because MTUM opens are not available
    locally so honest next-open execution is impossible.
  - Trading-days-only: weekend rows filtered on the tickers used
    (SPY, MTUM), not the full panel.
  - Costs: none charged (turnover is 2-6x/yr; labeled, same as vixbottom).
  - Ticker roles: {"market": "SPY", "momentum": "MTUM"} per the
    per-algorithm ticker-role convention.

DRAWDOWN ANATOMY:
  (Measured 2026-10-14; see WHERE TO FIND RESULTS.)
  - Both modes: MaxDD -33.72%, peak 2020-02-19 -> trough 2020-03-23
    (COVID crash). Worst months: Mar-2020 -12.5%, Oct-2026 -10.5%,
    Oct-2018 -9.9%.
  - Mechanism (observed): the drawdown is SPY-like because the strategy
    was IN SPY during the crash — VAP spiked high in Feb-2020, so the
    rule correctly exited MTUM into the market, but the market itself
    fell 34%. The filter dodged the *momentum* leg of the crash, not
    the market leg. Same story 2018-Q4 (held SPY through -9.9%).
  - Observed vs inferred: depths and dates observed; the "dodged the
    momentum leg" attribution is observed from the position book (in
    SPY at 2020-02 month-end) — the counterfactual MTUM path is
    inferred.
  - Honest verdict: over 2014-2026 the switch ≈ buy-and-hold MTUM
    (13.63% CAGR) on return with a slightly better Sharpe (0.78 vs
    0.72) and SPY's MaxDD. The median-split VAP is a weak discriminator
    in this sample (in momentum 50% of days) — the paper's abstract
    claims predictive power we cannot verify from the abstract alone.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "vapswitch")
  - Strategy-specific: data/vapswitch_validation_20261014.csv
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
import sys

import numpy as np
import pandas as pd

from algo import Algo
from result import AlgoResult
from trading_calendar import month_end

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "data"))
from ensure_cache import ensure_cache  # noqa: E402

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["MTUM", "SPY"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["taa_prices.csv", "vapswitch_validation_20261014.csv", "vix_cache.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
PRICES = os.path.join(DATA, "taa_prices.csv")

RV_WINDOW = 21  # trailing trading days for realized vol
MED_WINDOW = 252  # trailing trading days for the VAP median threshold

MODE_PARAMS = {
    # VAP = trailing 21d realized vol x VIX, split at trailing 252d median.
    "vapswitch_base": {"use_rv": True, "tickers": {"market": "SPY", "momentum": "MTUM"}},
    # Sensitivity: pessimism proxy alone (VIX), same median-split rule.
    "vapswitch_vixonly": {"use_rv": False, "tickers": {"market": "SPY", "momentum": "MTUM"}},
}
MODE_REGISTRY = {k: None for k in MODE_PARAMS}  # filled after class def


# ============================================================
# STRATEGY
# ============================================================
class VAPSwitch(Algo):
    """Ghazi, Schneider & Strauss (2025) VAP-conditioned market/momentum
    switch — labeled reconstruction."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "VAPSwitch":
        key = mode.lower()
        if key not in MODE_PARAMS:
            raise ValueError(f"Unknown vapswitch mode: {mode}")
        cfg = MODE_PARAMS[key].copy()
        return VAPSwitch(mode=key, **cfg, **kwargs)

    def __init__(
        self, mode="vapswitch_base", use_rv=True, tickers=None, rv_window=RV_WINDOW, med_window=MED_WINDOW, **kwargs
    ):
        super().__init__(min_history_days=rv_window + med_window + 5, **kwargs)
        self.mode = mode
        self.use_rv = bool(use_rv)
        self.tickers = tickers or {}
        self.market = self.tickers.get("market", "SPY")
        self.momentum = self.tickers.get("momentum", "MTUM")
        self.rv_window = int(rv_window)
        self.med_window = int(med_window)
        self.funds = [self.market, self.momentum]
        self.investable = sorted(set(self.funds))

    # ---------------- data ----------------
    def _load_data(self):
        """Daily closes for the two ETFs (weekends filtered on the tickers
        used) plus the PIT VIX series from the registered cache."""
        px = pd.read_csv(PRICES, index_col=0, parse_dates=True)[self.funds]
        px = px[px.index.weekday < 5]  # trading-days-only
        px = px.dropna()  # common valid history
        vix_path = ensure_cache("vix_cache.csv")
        vix = pd.read_csv(vix_path, index_col=0, parse_dates=True).iloc[:, 0].rename("VIX")
        vix = vix[vix.index.weekday < 5]
        return px, vix

    # ---------------- signals ----------------
    def _monthly_weights(self, px, vix):
        """Month-end VAP regime -> next-month target weights."""
        spy = px[self.market]
        r = spy.pct_change(fill_method=None)
        rv = r.rolling(self.rv_window, min_periods=self.rv_window).std() * np.sqrt(252.0)
        vix_a = vix.reindex(spy.index).ffill()
        vap = rv * vix_a if self.use_rv else vix_a
        med = vap.rolling(self.med_window, min_periods=self.med_window).median()
        months = month_end(spy, "last").index
        months = months[months.isin(med.index)]  # drop pre-warmup month-ends
        B = pd.DataFrame(0.0, index=months, columns=self.investable)
        for T in months:
            if pd.isna(med.loc[T]):
                continue  # warmup: no median yet
            if vap.loc[T] > med.loc[T]:
                B.loc[T, self.market] = 1.0  # high VAP -> market
            else:
                B.loc[T, self.momentum] = 1.0  # low VAP -> momentum
        # Drop leading all-zero (warmup) rows.
        nz = B.abs().sum(axis=1) > 1e-12
        return B.loc[nz[nz].index[0] :] if nz.any() else B.iloc[0:0]

    # ---------------- execution ----------------
    def run_daily_direct(self, px, B_m, initial_wealth=1.0) -> AlgoResult:
        start = B_m.index[0]
        px = px.loc[start:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        combined = B_m.index.union(px.index).sort_values()
        # Convention A (2026-10-15 #139 fix): B[t] = weights DECIDED at
        # close t. The runner's B.shift(1) applies the one trading-day
        # execution lag. (The inner .shift(1) used to bake the lag into
        # the returned B, so the runner double-lagged by two days.)
        B_d = B_m.reindex(combined).ffill().reindex(px.index).fillna(0.0).reindex(columns=self.investable)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        res.execution = "close+1 (shift-1 daily book; see PAPER-UNIQUE ITEMS)"
        return res

    def run(self, S=None, n_jobs=1, log_progress=True):
        px, vix = self._load_data()
        B_m = self._monthly_weights(px, vix)
        if B_m.empty or (B_m.abs().sum(axis=1) <= 1e-12).all():
            raise ValueError("No valid VAP signal in sample.")
        return self.run_daily_direct(px, B_m)


MODE_REGISTRY = {k: VAPSwitch for k in MODE_PARAMS}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"VAPSwitch": ["vapswitch_base", "vapswitch_vixonly"]}


# ============================================================
# VALIDATION
# ============================================================
def main():
    from stock_pit import metrics

    rows = []
    for mode in MODE_PARAMS:
        a = VAPSwitch.from_registry(mode)
        res = a.run()
        active = res.B.sum(axis=1) > 1e-12
        # Convention A: B holds decision-date weights; the runner applies
        # B.shift(1). main() previously used unshifted B (1-day lookahead
        # in the printed stats; the engine was already correct).
        eq = (1 + (res.B.shift(1).fillna(0.0) * (res.X - 1)).sum(axis=1)).cumprod()
        eq = eq.loc[active[active].index[0] :]
        cagr, sharpe, maxdd, years = metrics(eq)
        n_switch = int((res.B.diff().abs().sum(axis=1) > 1e-9).sum())
        in_mom = float((res.B[a.momentum] > 0.5).mean())
        assert not res.B.isna().any().any(), "NaN in daily weights!"
        rows.append(
            {
                "mode": mode,
                "CAGR": round(cagr, 4),
                "Sharpe": round(sharpe, 4),
                "MaxDD": round(maxdd, 4),
                "years": round(years, 2),
                "switch_days": n_switch,
                "frac_in_momentum": round(in_mom, 3),
                "start": str(eq.index[0].date()),
                "end": str(eq.index[-1].date()),
            }
        )
        print(
            f"{mode:20s} CAGR {cagr:7.2%}  Sharpe {sharpe:5.2f}  "
            f"MaxDD {maxdd:7.2%}  in_mom {in_mom:.0%}  "
            f"{eq.index[0].date()} -> {eq.index[-1].date()}"
        )
    out = os.path.join(DATA, "vapswitch_validation_20261014.csv")
    pd.DataFrame(rows).to_csv(out, index=False)
    print("wrote", out)


if __name__ == "__main__":
    main()
