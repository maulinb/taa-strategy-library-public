#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
EQUITY RISK PREMIUM (FED MODEL GAP) TACTICAL TIMING
==================================================

SOURCE:
  - Debate: Cliff Asness (2003), "Fight the Fed Model" (Journal of Portfolio
    Management) vs Paulo Maio (2013), "The 'Fed Model' and the Predictability
    of Stock Returns" (Review of Finance, Vol 17, Issue 4).
  - Status: labeled reconstruction / original research (no single paper's
    trading rule is replicated; the modes test the two sides of the debate).
  - What we implemented: four monthly stock/bond timing modes driven by the
    earnings-yield-minus-bond-yield gap ("Fed model" gap), plus an Asness
    control that ignores bond yields entirely.
  - Data: Robert Shiller's ie_data.xls
    (http://www.econ.yale.edu/~shiller/data/ie_data.xls) — monthly S&P 500
    price (P), trailing-12m earnings (E), trailing-12m dividends (D), and the
    10-year Treasury yield (Rate GS10). Spliced from 2023-07 with multpl.com
    trailing S&P 500 P/E (monthly) and FRED DGS10 (monthly average of daily).
    Return legs: Shiller-implied S&P 500 total return (1950-1993) spliced with
    SPY (1993-02+); duration-approximation 10Y bond total return from GS10
    changes (1950-2002-07) spliced with IEF (2002-08+). All splices cached in
    data/erp_inputs.csv with per-column source flags.
  - Our deviations: (1) monthly-average Shiller prices vs point month-end
    prices — adds noise, no bias; (2) pre-2002 bond returns are a 7.5-duration
    approximation, not a traded index; (3) Shiller's file is revised
    ex-post, so the backtest uses final rather than real-time-vintage data
    (mild lookahead on the last 1-2 months of earnings — documented, not
    corrected); (4) signals are monthly on index-level data, so "next-open"
    execution is replaced by signal-at-month-t-end / hold-during-month-t+1.
  - Costs (2026-11-20, Maulin's direction): 2 bps one-way via the native
    res.fee hook. Each mode ships twice: the plain mode is GROSS (res.fee
    = 0) and the `<mode>_net` twin charges the 2bp cost — same rule, only
    the cost accounting differs. The 60/40 benchmark in benchmark_table()
    keeps the 2bp cost treatment.
  - Validation: see WHERE TO FIND RESULTS. No published return figure is
    replicated; the Maio correlation test and the Asness horse race are the
    validation targets.

ALGORITHM INTUITION:
  The "Fed model" gap = S&P 500 trailing earnings yield (E/P) minus the 10-year
  Treasury yield. When the gap is high, stocks are cheap relative to bonds
  (own stocks); when low/negative, bonds pay as much or more with less risk
  (own bonds). Mode 3 is the Asness control: rank E/P against its own history
  only — if bond yields add nothing, this should match or beat the gap modes.

WHEN IT WORKS:
  Long valuation-driven regime shifts: the gap correctly sat in bonds through
  the late-1970s rate spike and rode the 1982+ bond bull market (12.7% CAGR
  for the 1980s at 0.8% average stock weight), dodged 2008 (+17.9% vs -36.8%
  for stocks), and was heavily in stocks for the 2010s bull run (82.5% of
  months, 14.7% CAGR that decade). Works when the cross-asset relative-value
  signal is persistent for years at a time.

WHEN IT DOESN'T:
  Secular valuation drifts where the gap's historical median becomes stale
  (e.g., the post-2000 era of structurally lower yields kept the gap's
  expanding median depressed); fast momentum-driven markets where valuation
  says "expensive" for a decade while prices grind higher (2013-2021);
  inflation shocks where stocks AND bonds fall together and the "defensive"
  leg offers no shelter (2022). Mode 4's momentum gate mitigates the
  grind-higher failure at the cost of whipsaw.

PAPER-UNIQUE ITEMS:
  - Asness (2003): the earnings yield alone predicts long-run real returns;
    adding bond yields adds nothing (money-illusion critique: E/P is real,
    bond yield is nominal). Tested by mode 3 vs modes 1-2.
  - Maio (2013): the stock-bond yield gap forecasts positive excess market
    returns at short and long horizons, with out-of-sample power vs the
    historical mean. Tested by the gap/excess-return correlation diagnostic.
  - Ned Davis (2018): Fed-model R^2 of 0.5% vs 56% for plain P/E on 10-year
    returns — the gap is a weak forecaster at long horizons.
  - Hulbert (2020): adding Treasury yields *reduced* the predictive power of
    E/P alone (1871-2020).
  - Thresholds here (expanding median, z-score clip) are our choices, not
    paper parameters — this is a test harness for the debate, not a paper
    replication.

DRAWDOWN ANATOMY:
  - Episode: Sep 1981, worst drawdown -23.5%. Cause: bond bear market.
    Mechanism: the gap signal sat in bonds through 1980-81 while the 10-year
    yield spiked toward 15%; the "defensive" leg was the source of the loss.
    Recovery: the 1982-86 bond bull market repaired it within ~2 years.
    Lesson: the gap is a *relative* value signal — when bonds are the
    expensive leg, it offers no shelter. [observed in validation]
  - Episode: 2008-09 whipsaw (no net drawdown, but the defining opportunity
    cost). Cause: crash then V-recovery. Mechanism: 0% stocks through all of
    2007-2009 dodged the crash (+17.9% in 2008 vs -36.8% for stocks), but the
    gap stayed below its expanding median through 2009 — Treasury yields
    collapsed alongside stock prices, so the gap read "bonds" precisely when
    stocks were cheapest — and the strategy earned +0.6% from Mar 2009-Feb
    2010 vs +53.3% for stocks. Lesson: in flight-to-quality episodes the
    gap's bond leg falls with yields, delaying re-entry by ~9-12 months.
    [observed in validation]
  - Episode: 2022, -18.0% (vs -15.2% bonds, -18.2% stocks). Cause: inflation
    shock / joint stock-bond selloff. Mechanism: the signal held stocks into
    the early drawdown, flipped to bonds mid-year after much of the damage,
    and bonds themselves fell. Lesson: valuation timing cannot protect
    against regimes where both legs reprice on rates — again, relative
    signal, not absolute hedge. [observed in validation]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for strategy_erptiming —
    records our result vs the literature claims, both windows stated)
  - Strategy-specific validation: data/erp_timing_validation_YYYYMMDD.csv
    (per-mode CAGR/Sharpe/MaxDD/turnover vs 60/40 and SPY benchmarks;
    benchmark_table() covers all 8 modes: 4 gross + 4 _net twins)
  - Input data: data/erp_inputs.csv (cached Shiller/multpl/FRED splice with
    source flags per column)
  - Plots: plots/ (dashboard PNGs named by strategy; never plotted before
    the first valid signal date)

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

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from algo import Algo
from data.ensure_cache import ensure_cache
from result import AlgoResult
from taa_common.metrics import perf_stats

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["SPY"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["erp_inputs.csv", "erp_timing_validation_20261010.csv"],
}

# ============================================================
# ERP TIMING MODE REGISTRY
# ============================================================
ERP_MODE_REGISTRY = {
    "erp_gap_binary": {
        "label": "ERP gap binary (100% stocks if gap > expanding median, else 100% bonds)",
        "description": "Fed-model gap vs its own expanding history; binary switch.",
    },
    "erp_gap_scaled": {
        "label": "ERP gap scaled (continuous 0-100% stocks from gap z-score)",
        "description": "weight_stocks = clip(0.5 + 1.0*zscore(gap, trailing 10y), 0, 1).",
    },
    "erp_ey_value": {
        "label": "E/P value control (Asness: ignore bond yields entirely)",
        "description": "100% stocks if E/P > expanding median E/P, else 100% bonds.",
    },
    "erp_gap_mom": {
        "label": "ERP gap binary + 10m momentum gate (HAA-style)",
        "description": "Mode 1 signal AND 10-month stock momentum > 0 to hold stocks.",
    },
}

# Fee twins (2026-11-20, Track 5, Maulin's direction): every fee-charging
# mode ships as `<mode>_net` with the declared 2bp cost applied; the plain
# mode is gross (res.fee = 0). The twin shares the base config exactly —
# only `net_of_fee` / `base_mode` differ — so the rule is identical and
# only the cost accounting changes. __init__ normalizes to base_mode.
for _m in list(ERP_MODE_REGISTRY):
    ERP_MODE_REGISTRY[_m + "_net"] = dict(ERP_MODE_REGISTRY[_m], net_of_fee=True, base_mode=_m)

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {
    "ERPTiming": [
        "erp_gap_binary",
        "erp_gap_scaled",
        "erp_ey_value",
        "erp_gap_mom",
        "erp_gap_binary_net",
        "erp_gap_scaled_net",
        "erp_ey_value_net",
        "erp_gap_mom_net",
    ]
}

DATA_PATH = ensure_cache("erp_inputs.csv")

# Seed start for expanding statistics (pre-history; NOT lookahead — strictly
# data available before the 1950-01 backtest start).
SEED_START = "1920-01-31"
BACKTEST_START = "1950-01-31"
# One-way turnover cost applied per unit of stock-weight change.
TCOST_BPS = 2.0


def load_erp_inputs(path: str = DATA_PATH) -> pd.DataFrame:
    """Load cached ERP input panel (see data/erp_inputs.csv).

    Columns: P, D, E, gs10, ey (trailing earnings yield), gap (ey - gs10),
    stk_ret / bnd_ret (monthly total returns), plus *_src source flags.
    """
    df = pd.read_csv(path, parse_dates=["date"], index_col="date").sort_index()
    return df


class ERPTiming(Algo):
    """Monthly ERP (Fed-model gap) stock/bond timing. Index-level data."""

    PRICE_TYPE = "absolute"
    PIT_MANAGED_UNIVERSE = True

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "ERPTiming":
        key = mode.lower()
        if key not in ERP_MODE_REGISTRY:
            raise ValueError(f"Unknown ERP timing registry mode: {mode}")
        return ERPTiming(mode=key, **kwargs)

    def __init__(self, mode: str = "erp_gap_binary", **kwargs):
        super().__init__(**kwargs)
        key = mode.lower()
        if key not in ERP_MODE_REGISTRY:
            raise ValueError(f"Unknown ERP timing registry mode: {mode}")
        # Fee twins (2026-11-20): `<mode>_net` charges the declared 2bp
        # cost; the plain mode is gross. Normalize to the base mode so the
        # engine (exact `self.mode` branches in _compute_monthly_weights)
        # is identical for both variants.
        entry = ERP_MODE_REGISTRY[key]
        self.net_of_fee = bool(entry.get("net_of_fee", False))
        self.mode = entry.get("base_mode", key)
        self.investable = ["STOCKS", "BONDS"]
        self._inputs = None
        self._signals = None

    # --------------------------------------------------------
    # SIGNALS (all computed with information available at
    # month-end t; no lookahead: expanding stats use <= t only)
    # --------------------------------------------------------
    def _prepare(self) -> pd.DataFrame:
        if self._signals is not None:
            return self._signals
        m = load_erp_inputs().copy()
        m = m.loc[SEED_START:]

        # Stock price level for the 10m momentum gate (base 100 pre-seed).
        m["stk_px"] = 100.0 * (1.0 + m["stk_ret"]).cumprod()
        m["mom10"] = m["stk_px"] / m["stk_px"].shift(10) - 1.0

        gap = m["gap"]
        ey = m["ey"]
        # Expanding median/mean/std — pandas expanding() uses values up to
        # and including t only. Seeded from 1920 so the median is stable at
        # the 1950 backtest start.
        m["gap_med_exp"] = gap.expanding(min_periods=60).median()
        m["ey_med_exp"] = ey.expanding(min_periods=60).median()
        roll_mean = gap.rolling(120, min_periods=60).mean()
        roll_std = gap.rolling(120, min_periods=60).std()
        m["gap_z"] = (gap - roll_mean) / roll_std

        m["sig_gap_binary"] = (gap > m["gap_med_exp"]).astype(float)
        m["sig_ey_value"] = (ey > m["ey_med_exp"]).astype(float)
        m["w_scaled"] = (0.5 + 1.0 * m["gap_z"]).clip(0.0, 1.0)
        m["sig_gap_mom"] = ((gap > m["gap_med_exp"]) & (m["mom10"] > 0)).astype(float)

        self._inputs = m
        self._signals = m
        return m

    # --------------------------------------------------------
    # MONTHLY WEIGHTS — signal at month-end t-1 held during month t
    # --------------------------------------------------------
    def _compute_monthly_weights(self) -> pd.DataFrame:
        m = self._prepare()

        if self.mode == "erp_gap_binary":
            w_stk = m["sig_gap_binary"]
        elif self.mode == "erp_gap_scaled":
            w_stk = m["w_scaled"]
        elif self.mode == "erp_ey_value":
            w_stk = m["sig_ey_value"]
        elif self.mode == "erp_gap_mom":
            w_stk = m["sig_gap_mom"]
        else:  # pragma: no cover
            raise ValueError(self.mode)

        # Shift FIRST on the full (1920-seeded) series: signal known at end
        # of t-1 earns returns during month t. Because signals are seeded from
        # 1920, the 1949-12 signal exists, so 1950-01 has a valid weight —
        # no NaN, no zero-fill. Slice to the backtest window after shifting.
        w_stk = w_stk.shift(1).loc[BACKTEST_START:]
        if w_stk.isna().any():
            raise RuntimeError("NaN weights after signal shift — warmup leak.")
        B = pd.DataFrame(
            {"STOCKS": w_stk.values, "BONDS": 1.0 - w_stk.values},
            index=w_stk.index,
        )
        return B

    # --------------------------------------------------------
    # RUN — monthly AlgoResult on the two index-level legs
    # --------------------------------------------------------
    def required_tickers(self):
        # run() self-loads its data; give the runner a non-empty panel.
        return ["SPY"]

    def run(self, S=None, n_jobs=1, log_progress=True) -> AlgoResult:
        m = self._prepare().loc[BACKTEST_START:].copy()
        B = self._compute_monthly_weights()

        # Monthly price levels for the two legs (base 100 at 1949-12 so the
        # first return month is 1950-01).
        px = pd.DataFrame(
            {
                "STOCKS": 100.0 * (1.0 + m["stk_ret"]).cumprod(),
                "BONDS": 100.0 * (1.0 + m["bnd_ret"]).cumprod(),
            },
            index=m.index,
        )
        X = px.pct_change().add(1.0)
        X.iloc[0] = 1.0  # first month has no prior price; weight applies from here

        rel = pd.DataFrame({"STOCKS": X["STOCKS"], "BONDS": X["BONDS"]}, index=X.index)
        res = AlgoResult(rel, B, initial_wealth=1.0)
        # Turnover cost via the native fee hook: 2 bps one-way on the
        # rebalance trade (|to_rebalance| ~= |d(stock weight)| monthly).
        # Fee twins (2026-11-20): only `<mode>_net` charges it; the plain
        # mode is gross (res.fee = 0). The runner nets res.fee out of its
        # summary stats, so the plain mode's runner figures are gross and
        # the `_net` twin's are net of the 2bp cost.
        res.fee = TCOST_BPS / 1e4 if self.net_of_fee else 0.0
        res.mode = self.mode
        res.monthly_returns = res.r - 1.0
        res.monthly_weights = B
        return res

    def plot(self, label=None):
        res = self.run()
        w = res.equity  # cost-adjusted wealth path; starts at first valid signal
        fig, ax = plt.subplots(figsize=(10, 5))
        ax.plot(w.index, w.values, label=label or self.mode)
        ax.set_yscale("log")
        ax.set_title(f"ERP timing — {self.mode} (from {w.index[0].date()})")
        ax.legend()
        fig.tight_layout()
        return fig


# ============================================================
# DIAGNOSTICS — Maio correlation test + benchmark table
# ============================================================
def maio_gap_predictability(df: pd.DataFrame = None) -> dict:
    """Correlation between month-t gap and subsequent 12m stock-minus-bond
    excess return. The Maio (2013) claim: gap forecasts excess returns."""
    m = (df if df is not None else load_erp_inputs()).loc[BACKTEST_START:].copy()
    stk12 = (1.0 + m["stk_ret"]).rolling(12).apply(np.prod, raw=True).shift(-12) - 1.0
    bnd12 = (1.0 + m["bnd_ret"]).rolling(12).apply(np.prod, raw=True).shift(-12) - 1.0
    excess12 = stk12 - bnd12
    out = {}
    for label, sub in [("1950+", m), ("1993+", m.loc["1993-01-31":])]:
        x = sub["gap"]
        y = excess12.loc[sub.index]
        ok = pd.DataFrame({"x": x, "y": y}).dropna()
        c = ok["x"].corr(ok["y"])
        out[label] = {"n": len(ok), "corr": c, "r2": c**2}
    return out


def _stats(monthly_ret: pd.Series) -> dict:
    r = monthly_ret.dropna()
    n = len(r)
    eq = (1.0 + r).cumprod()
    # Canonical definitions, proposal #34
    s = perf_stats(eq)
    return {"CAGR": s["CAGR"], "Sharpe": s["Sharpe"], "MaxDD": s["MaxDD"], "n_months": n}


def benchmark_table() -> pd.DataFrame:
    """Per-mode stats vs 60/40 monthly-rebalanced and 100% stocks."""
    m = load_erp_inputs().loc[BACKTEST_START:].copy()
    rows = {}

    # Benchmarks. 60/40 gets the same 2bp cost treatment via monthly
    # rebalancing (constant-weight AlgoResult + native fee hook).
    px_b = pd.DataFrame(
        {
            "STOCKS": 100.0 * (1.0 + m["stk_ret"]).cumprod(),
            "BONDS": 100.0 * (1.0 + m["bnd_ret"]).cumprod(),
        },
        index=m.index,
    )
    Xb = px_b.pct_change().add(1.0)
    Xb.iloc[0] = 1.0
    B60 = pd.DataFrame({"STOCKS": 0.6, "BONDS": 0.4}, index=m.index)
    r60res = AlgoResult(Xb, B60, initial_wealth=1.0)
    r60res.fee = TCOST_BPS / 1e4
    rows["bench_60_40"] = _stats(r60res.r - 1.0)
    rows["bench_100_stocks"] = _stats(m["stk_ret"])
    rows["bench_100_bonds"] = _stats(m["bnd_ret"])

    for mode in ERP_MODE_REGISTRY:
        algo = ERPTiming.from_registry(mode)
        res = algo.run()
        s = _stats(res.monthly_returns)
        B = res.monthly_weights
        # turnover: one-way stock-weight change per year
        s["turnover_1way_yr"] = B["STOCKS"].diff().abs().sum() / (len(B) / 12.0)
        # fraction of months in stocks
        s["pct_in_stocks"] = (B["STOCKS"] > 0.5).mean()
        rows[mode] = s

    df = pd.DataFrame(rows).T
    return df[["CAGR", "Sharpe", "MaxDD", "turnover_1way_yr", "pct_in_stocks", "n_months"]]


def main():
    print("== ERP timing: import/construct/run check ==")
    for mode in ERP_MODE_REGISTRY:
        algo = ERPTiming.from_registry(mode)
        res = algo.run()
        w = res.monthly_weights
        assert w.notna().all().all(), mode
        assert np.allclose(w.sum(axis=1), 1.0), mode
        print(f"  {mode}: OK ({len(w)} months, {w.index[0].date()} -> {w.index[-1].date()})")

    print("\n== benchmark table ==")
    tbl = benchmark_table()
    pd.set_option("display.float_format", lambda x: f"{x:8.4f}")
    print(tbl.to_string())

    print("\n== Maio gap-predictability diagnostic ==")
    for k, v in maio_gap_predictability().items():
        print(f"  {k}: n={v['n']} corr(gap, fwd-12m excess)={v['corr']:.3f} R^2={v['r2']:.4f}")

    import os

    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "erp_timing_validation_20261010.csv")
    tbl.to_csv(out)
    print(f"\nsaved {out}")


if __name__ == "__main__":
    main()
