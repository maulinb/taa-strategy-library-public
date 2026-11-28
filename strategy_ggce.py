#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Fri Oct  9 2026

@author: maulin

GLOBAL GROWTH CYCLE ENHANCED (GGCE) — Grzegorz Link / AllocateSmartly
--------------------------------------------------------------------
Monthly dual-momentum strategy wrapped in an OECD CLI diffusion-index
risk-on/off regime.

Rules (from Link's page https://grzegorz.link/momentum-enhanced — PUBLIC):
  On the last trading day of each month M:
  1. RISK-ON/OFF: OECD CLI Diffusion Index = (# countries with rising
     CLI) / (total countries), using the PRIOR month's value (Link used
     the prior month's index because the data is released mid-month).
     Diffusion >= 0.5 -> risk-on; else risk-off.
  2. RISK-ON branch: hold whichever of SPY / VXUS has the higher
     12-month total-return momentum.
  3. RISK-OFF branch (the "enhancement" vs base GGC): hold whichever of
     IEF / BIL has the higher 12-month momentum, instead of blindly
     buying bonds.
  4. Hold until the final trading day of M+1. Rebalance monthly.

CITATIONS:
  - Grzegorz Link, "Momentum Enhanced":
    https://grzegorz.link/momentum-enhanced
  - OECD Composite Leading Indicators (amplitude-adjusted, monthly):
    https://sdmx.oecd.org/ dataflow DSD_STES@DF_CLI v4.1
    (bundled in data/oecd_cli_monthly.csv)

NOTES:
  - Month-end signals apply to the following month (no lookahead).
  - No weights are emitted before 13 months of price history plus
    diffusion-index history exist.
  - AllocateSmartly tracks this in two variants ("Monthly" and
    "Mid-Month"), members-only; this implements the Monthly rules from
    Link's public page.
  - REAL-TIME-DATA CAVEAT (from source): Link's published curve used
    REVISED (not real-time vintage) OECD data — the real-time version is
    weaker. Our diffusion index is likewise built from latest-vintage
    OECD data.

ASSUMPTIONS (flagged):
  - A1: diffusion country set = 17 G20+Spain areas with OECD CLI data
    (ARG/RUS/SAU have no CLI); "rising" = CLI_m > CLI_{m-1} on the
    amplitude-adjusted index; denominator = areas with data in both m
    and m-1. Link's exact country list is not stated on his page.
  - A2: threshold >= 0.5 -> risk-on (the >0.5 vs >=0.5 distinction only
    matters at exactly 0.5, impossible with an odd country count
    today, per the source).
  - A3: 12-month momentum = total return over the prior 12 month-ends.
  - A4: real-data window starts at VXUS inception (2011); IEF from 2002.

SOURCE:
  - Paper/site: Grzegorz Link, "Momentum Enhanced"
    (grzegorz.link/momentum-enhanced); OECD Composite Leading
    Indicators, amplitude-adjusted, monthly.
  - Status: verified spec from Link's public page (AllocateSmartly
    tracks Monthly/Mid-Month variants members-only; this is the
    public Monthly rule).
  - What we implemented: OECD CLI diffusion >= 0.5 (prior month) ->
    risk-on: higher 12m momentum of SPY/VXUS; risk-off: higher 12m
    momentum of IEF/BIL (the "enhancement" vs base GGC).
  - Deviations: 17-area G20+Spain country set (A1); latest-vintage
    OECD data, not real-time vintages (source's own caveat).
  - Validation: none on file [needs review].
  - Fix 2026-11-14 (Pattern-B double-lag, cf. #81/PR #83): run_daily_direct
    pre-shifted B_d (.shift(1)); AlgoResult._recalculate and the runner
    each shift B again, so every monthly rebalance applied a trading day
    late (decision first held t+2). B_d is now decision-date aligned
    (Convention A). The file carried a CLEAN audit verdict, so the
    finding had never been recorded in the verdict record — no verdict
    change is needed. Runner trial (data asof 2026-11-13):
    ggce_standard 12.68% / 1.29 / -18.76% (was 12.69% / 1.29 /
    -18.76%) — the timing fix is real (decision now applies t+1, not
    t+2, verified against a re-paired standalone), but the headline is
    essentially unchanged because decisions are sticky month to month.

ALGORITHM INTUITION:
  The OECD CLI diffusion index is a breadth gauge of the global
  growth cycle: when most economies' leading indicators rise, risk
  assets have a tailwind. Wrapping dual momentum in that regime
  filter avoids buying momentum into a globally synchronized
  slowdown, and the risk-off branch momentum-times even the
  defensive leg (IEF vs BIL).

WHEN IT WORKS:
  Synchronized global cycles (2009-10 recovery, 2017): diffusion
  flips cleanly and the winning equity region rides.

WHEN IT DOESN'T:
  Desynchronized cycles (US vs rest-of-world divergence): diffusion
  hovers near 0.5 and whipsaws the regime; the real-time-data caveat
  — revised OECD data flatters the backtest vs what was knowable.

PAPER-UNIQUE ITEMS:
  Prior-month diffusion (released mid-month) — the file's key
  anti-lookahead device; risk-off branch picks higher-12m of IEF/BIL
  instead of blindly buying bonds; >= 0.5 threshold on an odd
  country count.

DRAWDOWN ANATOMY:
  - Worst (observed, post-fix runner curve): Feb-Apr 2025 — peak
    2025-02-19 -> trough 2025-04-08 (-18.8%), recovered 2025-06-30
    Cause: growth-cycle regime whipsaw (diffusion flipped as the cycle
    turned; momentum leg caught the tariff selloff)
    [depth/dates observed; mechanism inferred — needs review]
  - Episode: Sep 2020 — peak 2020-09-02 -> trough 2020-09-23 (-9.4%),
    recovered 2020-10-14 [observed]
  - Episode: Jul-Aug 2024 — peak 2024-07-16 -> trough 2024-08-05
    (-8.4%), recovered 2024-08-13 [observed]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window) — Nov 11, 2026 run rows are
    pre-fix; post-fix numbers from the targeted runner trial
    (2026-11-14, data asof 2026-11-13) in the SOURCE fix record above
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

import numpy as np
import pandas as pd
import yfinance as yf

from algo import Algo
from data.ensure_cache import ensure_cache
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "IEF", "SPY", "VXUS"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["oecd_cli_diffusion_monthly.csv"],
}

# ============================================================
# GGCE MODE REGISTRY
# ============================================================
GGCE_MODE_REGISTRY = {
    "ggce_standard": {
        "label": "Global Growth Cycle Enhanced (Link, standard)",
        "risk_on": ["SPY", "VXUS"],
        "risk_off": ["IEF", "BIL"],
        "citation": (
            "Grzegorz Link via grzegorz.link/momentum-enhanced: monthly "
            "OECD CLI diffusion >=0.5 -> higher-12m of SPY/VXUS, else "
            "higher-12m of IEF/BIL"
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"GlobalGrowthCycleEnhanced": ["ggce_standard"]}


# ============================================================
# GLOBAL GROWTH CYCLE ENHANCED
# ============================================================
class GlobalGrowthCycleEnhanced(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def _load_diffusion():
        """Load the precomputed monthly OECD CLI diffusion index.

        Built from the OECD CLI (amplitude-adjusted, monthly) for 17
        G20+Spain areas via sdmx.oecd.org, dataflow DSD_STES@DF_CLI v4.1:
        diffusion_m = (# areas with CLI_m > CLI_{m-1}) / (# areas with
        data in both months). Raw download: data/oecd_cli_monthly.csv
        (not in repo; regenerable). Rebuild with:
        strategy_ggce.GlobalGrowthCycleEnhanced._load_diffusion.__doc__
        """
        path = ensure_cache("oecd_cli_diffusion_monthly.csv")
        s = pd.read_csv(path, index_col=0, parse_dates=True).iloc[:, 0]
        s.index = pd.to_datetime(s.index)
        return s.sort_index().ffill()

    @staticmethod
    def from_registry(mode: str, cli_diffusion=None, **kwargs) -> "GlobalGrowthCycleEnhanced":
        key = mode.lower()

        if key not in GGCE_MODE_REGISTRY:
            raise ValueError(f"Unknown GGCE registry mode: {mode}")

        cfg = GGCE_MODE_REGISTRY[key].copy()

        if cli_diffusion is None:
            try:
                cli_diffusion = GlobalGrowthCycleEnhanced._load_diffusion()
            except Exception as e:
                raise ValueError(f"GGCE needs OECD CLI data: {e}") from e

        return GlobalGrowthCycleEnhanced(
            risk_on=kwargs.pop("risk_on", cfg["risk_on"]),
            risk_off=kwargs.pop("risk_off", cfg["risk_off"]),
            mode=key,
            cli_diffusion=cli_diffusion,
            **kwargs,
        )

    def __init__(self, risk_on, risk_off, mode="ggce_standard", cli_diffusion=None, **kwargs):
        super().__init__(min_history_months=13, **kwargs)

        self.risk_on = list(risk_on)
        self.risk_off = list(risk_off)
        self.mode = mode
        self.cli_diffusion = cli_diffusion

        self.all_assets = self.risk_on + self.risk_off
        self.investable = sorted(set(self.all_assets))
        self._start_date = None

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.all_assets if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")
        if self.cli_diffusion is None or self.cli_diffusion.dropna().empty:
            raise ValueError("GGCE missing CLI diffusion data")

        need_months = 13  # 12m momentum + 1 buffer
        valid_dates = []
        for asset in self.all_assets:
            s = prices_daily[asset].dropna()
            monthly = s.dropna(how="all").groupby(s.dropna(how="all").index.to_period("M")).tail(1)
            if len(monthly) < need_months:
                raise ValueError(f"{asset} has only {len(monthly)} monthly observations; {need_months} required.")
            valid_dates.append(monthly.index[need_months - 1])

        return max(valid_dates)

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        px = prices_daily[self.all_assets]
        prices_m = px.dropna(how="all").groupby(px.dropna(how="all").index.to_period("M")).tail(1)

        mom12 = prices_m.pct_change(12)

        diffusion = self.cli_diffusion.sort_index()

        B = pd.DataFrame(np.nan, index=prices_m.index, columns=self.investable)

        for date in prices_m.index:
            ts = pd.Timestamp(date)
            # Prior month's diffusion index (released mid-month).
            dkey = ts + pd.offsets.MonthEnd(0) - pd.DateOffset(months=1)
            # nearest diffusion value <= dkey
            hist = diffusion.loc[:dkey]
            if hist.empty or pd.isna(hist.iloc[-1]):
                continue
            risk_on = hist.iloc[-1] >= 0.5

            mrow = mom12.loc[date]
            if mrow.isna().any():
                continue

            row = pd.Series(0.0, index=self.investable)
            if risk_on:
                pick = self.risk_on[0] if mrow[self.risk_on[0]] >= mrow[self.risk_on[1]] else self.risk_on[1]
            else:
                pick = self.risk_off[0] if mrow[self.risk_off[0]] >= mrow[self.risk_off[1]] else self.risk_off[1]
            row[pick] = 1.0
            B.loc[date] = row

        weight_sums = B.sum(axis=1)
        nonzero = weight_sums > 1e-12
        bad = nonzero & ~np.isclose(weight_sums.values, 1.0, atol=1e-6)
        if bad.any():
            raise RuntimeError(f"Monthly GGCE weights do not sum to 1.0. First bad date: {B.index[bad][0]}")

        return B

    # --------------------------------------------------------
    # DAILY EXECUTION
    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily: pd.DataFrame, initial_wealth: float = 1.0) -> AlgoResult:

        monthly_weights = self._compute_monthly_weights(prices_daily)

        start_date = self.compute_valid_start_date(prices_daily)
        self._start_date = start_date

        px = prices_daily[self.investable].loc[start_date:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)

        combined_index = monthly_weights.index.union(px.index).sort_values()

        # Convention A (fix 2026-11-14, Pattern-B double-lag, cf. #81/PR #83):
        # B_d holds the weights DECIDED at each month-end close. Do NOT
        # shift here — AlgoResult._recalculate and the runner each apply
        # B.shift(1) once, supplying the one-day execution lag. The
        # pre-#102 inner .shift(1) double-lagged every monthly rebalance
        # by a trading day (decision first held t+2, not t+1). This also
        # fixes the ggce sleeve inside strategy_ensemble_goc.py, which
        # blends res.r directly: res.r is now honest.
        B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)

        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-6)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(f"Daily GGCE weights do not sum to 1.0. First bad date: {bad_dates[0]}")

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)


# ============================================================
# MAIN
# ============================================================
def main():
    from utils_plotting import compute_stats

    cfg = GGCE_MODE_REGISTRY["ggce_standard"]
    universe = cfg["risk_on"] + cfg["risk_off"]

    print("\n>>> Running: ggce_standard")
    prices = yf.download(universe, start="2010-01-01", auto_adjust=True)["Close"]
    if isinstance(prices.columns, pd.MultiIndex):
        prices.columns = prices.columns.get_level_values(-1)
    prices = prices.ffill()

    algo = GlobalGrowthCycleEnhanced.from_registry("ggce_standard")
    res = algo.run(prices)

    active = res.B.sum(axis=1) > 1e-12
    first_active = active[active].index[0]
    rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).loc[first_active:]
    equity = (1 + rets).cumprod()
    stats = compute_stats(equity)
    print(
        f"Window: {equity.index[0].date()} -> {equity.index[-1].date()} | "
        f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
        f"MaxDD: {stats['MaxDD']:.2%} | Vol: {stats['Vol']:.2%}"
    )
    w = res.B.loc[first_active:]
    print(f"Time risk-on: {((w['SPY'] + w['VXUS']) > 0.5).mean():.1%}")


if __name__ == "__main__":
    main()
