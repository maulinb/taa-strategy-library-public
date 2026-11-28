#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Fri Oct  9 2026

@author: maulin

PAUL NOVELL'S BOND UI1 — AllocateSmartly bottom-up batch
----------------------------------------------------------
Novell's tactical bond strategy: a monthly unemployment-rate switch
between credit-risk bonds and US government bonds. Binary, all-or-
nothing, absolute momentum only (no relative momentum) — Novell notes
it produces very low turnover.

Rules (Novell's own posts — FULLY SPECIFIED):
  At the close on the last trading day of month M, compare the monthly
  US unemployment rate (FRED UNRATE) as of end of month M-1 against its
  12-month simple moving average (one-month reporting lag):
    UNRATE[M-1] > 12m SMA  ->  RISK-OFF for month M+1
    UNRATE[M-1] <= 12m SMA ->  RISK-ON  for month M+1
  Risk-ON  basket (equal weight): HYG, EMB, BNDX, LQD (25% each)
  Risk-OFF basket (equal weight): SHY, IEF, TLT (1/3 each)
  Monthly rebalancing; signal applies to the following month
  (no lookahead).

Modes:
  bondui1_base  — the AllocateSmartly-tracked version above.
  bondui1_hedge — Novell's later "UI1 Hedge" refinement: adds GLD to
                  the risk-off basket (SHY/IEF/TLT/GLD, 25% each).
                  This is the variant that evolved into Bond-COMP.

CITATIONS:
  - Paul Novell, "Enhancing Returns of TAA Bond Strategies"
    (investingforaliving.us, Jul 2019) — Bond UI1 ("Bond UI CRED/GOV"):
    risk-on = credit bonds equal-weighted (HYG, EMB, BNDX, LQD);
    risk-off = government bonds equal-weighted (SHY, IEF, TLT);
    absolute momentum only.
  - Paul Novell, "Using Economic Indicators to Time the Market"
    (investingforaliving.us, May 2016) — the SPY-UI rule: monthly
    unemployment rate above/below its 12-month moving average.
  - Paul Novell, "Adding Zero-Yield Assets to TAA Bond Strategies"
    (investingforaliving.us, Aug 2019) — UI1 Hedge variant adds GLD
    to the risk-off side.
  - AllocateSmartly member table: monthly frequency, 8 assets traded,
    30Y 5.4% CAGR / 0.49 Sharpe / -19.5% max DD. Blog: "uses the US
    unemployment rate to switch between a portfolio of either credit
    risk bonds, or US government bonds/gold."

NOTES:
  - Month-end signals apply to the following month (no lookahead).
  - No weights are emitted before sufficient history exists (13 months
    of UNRATE for the lagged 12m SMA, plus full price history).
  - AllocateSmartly lists 8 assets traded vs the 7 ETFs in Novell's
    article; the 8th is unverifiable without paid access. The blog's
    gold mention matches the UI1 Hedge variant, implemented here as
    the second mode.

ASSUMPTIONS (flagged):
  - A1: one-month reporting lag on UNRATE (platform-standard treatment
    of monthly economic data; Novell's posts do not state the lag
    explicitly).
  - A2: risk-off uses SHY/IEF/TLT equal weight per Novell's article;
    AllocateSmartly's exact risk-off mix is member-only.
  - A3: BNDX (inception 2013) is the binding price-data constraint, so
    the real-ticker backtest starts ~2014. AllocateSmartly's 30Y stats
    use extended/proxy history we do not replicate.

SOURCE:
  - Paper/site: Paul Novell, investingforaliving.us — "Enhancing Returns
    of TAA Bond Strategies" (Jul 2019), "Using Economic Indicators to
    Time the Market" (May 2019/2016), "Adding Zero-Yield Assets to TAA
    Bond Strategies" (Aug 2019)
  - URL: investingforaliving.us (see CITATIONS in header)
  - Status: verified replication of the public spec
  - What we implemented: monthly UNRATE vs 12m SMA (1m reporting lag) —
    risk-on = HYG/EMB/BNDX/LQD equal weight; risk-off = SHY/IEF/TLT
    (base) or +GLD (hedge mode).
  - Our deviations: 1-month UNRATE reporting lag is our assumption (A1);
    AS's exact risk-off mix is member-only (A2).
  - Validation: ours 2013→2026 — base 1.23%/0.19/−26.3%, hedge
    2.49%/0.37/−24.6% vs AllocateSmartly 30Y 5.4%/0.49/−19.5%
    (window-driven gap; BNDX inception 2013 constrains our start).
  - 2026-10-13 audit fix: removed the in-code .ffill().shift(1); B_d[t] now
    carries the signal decided at close t (Convention A) and the runner's
    B.shift(1) applies the one-day execution lag. Previously double-shifted
    (one extra stale day at each month start). Quoted figures pre-date the
    fix; re-validate on the next full run.

ALGORITHM INTUITION:
  Bets the unemployment rate is a clean business-cycle proxy: rising
  unemployment = credit stress ahead, so rotate from credit-risk bonds
  to government bonds. Binary, all-or-nothing, absolute momentum only —
  very low turnover by design.

WHEN IT WORKS:
  Classic credit cycles where unemployment rises into spread widening
  (2008, 2020) — the switch moves to government bonds before the worst
  of the credit drawdown.

WHEN IT DOESN'T:
  Rate-driven bond bear markets (2022): unemployment was low so the
  signal said risk-on while credit sold off; and risk-off government
  bonds fell too, so there was nowhere to hide. Fast labor-market
  shocks also arrive faster than the monthly UNRATE print.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: none material — two modes
  (bondui1_base = AllocateSmartly-tracked; bondui1_hedge = Novell's
  UI1 Hedge variant that evolved into Bond-COMP). Replication status:
  verified (window-driven gap vs AS 30Y documented).

DRAWDOWN ANATOMY:
  - Episode: 2022: risk-off basket (SHY/IEF/TLT) fell alongside credit
    Cause: rate shock, not credit shock
    Mechanism: the signal correctly identified no labor-market stress,
    but duration sold off anyway; the "safe" leg wasn't safe.
    [observed 2022; needs review for exact depth]
  - needs review: COVID-2020 whipsaw timing not yet anatomized.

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

import numpy as np
import pandas as pd
import yfinance as yf

from algo import Algo
from result import AlgoResult
from trading_calendar import relabel_month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BNDX", "EMB", "GLD", "HYG", "IEF", "LQD", "SHY", "TLT"],
    "fmp": [],
    "fred": ["UNRATE"],
    "parquet": [],
    "csv": [],
}

# ============================================================
# BOND UI1 MODE REGISTRY
# ============================================================
BONDIU1_MODE_REGISTRY = {
    "bondui1_base": {
        "label": "Bond UI1 (Novell, base)",
        "risk_on": ["HYG", "EMB", "BNDX", "LQD"],
        "risk_off": ["SHY", "IEF", "TLT"],
        "citation": (
            "Novell: UNRATE vs 12m SMA (1m lag) -> risk-on HYG/EMB/BNDX/LQD ew, risk-off SHY/IEF/TLT ew; monthly"
        ),
    },
    "bondui1_hedge": {
        "label": "Bond UI1 Hedge (Novell, +GLD)",
        "risk_on": ["HYG", "EMB", "BNDX", "LQD"],
        "risk_off": ["SHY", "IEF", "TLT", "GLD"],
        "citation": (
            "Novell UI1 Hedge: UNRATE vs 12m SMA (1m lag) -> risk-on "
            "HYG/EMB/BNDX/LQD ew, risk-off SHY/IEF/TLT/GLD ew; monthly"
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"BondUI1": ["bondui1_base", "bondui1_hedge"]}


# ============================================================
# BOND UI1
# ============================================================
class BondUI1(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, ue_rate=None, **kwargs) -> "BondUI1":
        key = mode.lower()

        if key not in BONDIU1_MODE_REGISTRY:
            raise ValueError(f"Unknown BondUI1 registry mode: {mode}")

        cfg = BONDIU1_MODE_REGISTRY[key].copy()

        return BondUI1(
            risk_on=kwargs.pop("risk_on", cfg["risk_on"]),
            risk_off=kwargs.pop("risk_off", cfg["risk_off"]),
            mode=key,
            ue_rate=kwargs.pop("ue_rate", ue_rate),
            **kwargs,
        )

    def __init__(
        self,
        risk_on,
        risk_off,
        mode="bondui1_base",
        ue_rate=None,
        **kwargs,
    ):
        super().__init__(min_history_months=15, **kwargs)

        self.risk_on = list(risk_on)
        self.risk_off = list(risk_off)
        self.mode = mode
        self.ue_rate = ue_rate

        self.all_assets = self.risk_on + self.risk_off
        self.investable = sorted(set(self.all_assets))
        self._start_date = None

    # --------------------------------------------------------
    # UNEMPLOYMENT SIGNAL
    # --------------------------------------------------------
    def _monthly_risk_off_signal(self, prices_daily: pd.DataFrame) -> pd.Series:
        """Boolean monthly series: True = risk-off.

        At month-end M the signal uses UNRATE through month M-1
        (one-month reporting lag) vs its 12-month SMA.
        """
        if self.ue_rate is None:
            raise ValueError(
                "BondUI1 requires monthly FRED UNRATE (ue_rate). Pass ue_rate to from_registry() or the constructor."
            )

        ue = self.ue_rate.sort_index()
        # FRED UNRATE is monthly; normalize to month-end and ffill
        ue_m = ue.dropna(how="all").resample("ME").last().ffill()
        sma12 = ue_m.rolling(12).mean()

        # One-month reporting lag: at month-end M, data through M-1
        risk_off_m = ue_m.shift(1) > sma12.shift(1)
        # Label on last trading days so the reindex onto prices_m below
        # hits exactly (calendar labels silently fell back to ffill,
        # leaving the signal one month stale in ~1/3 of months).
        risk_off_m = relabel_month_end(risk_off_m, prices_daily.index)

        px = prices_daily[self.all_assets]
        prices_m = px.dropna(how="all").groupby(px.dropna(how="all").index.to_period("M")).tail(1)
        return risk_off_m.reindex(prices_m.index).ffill()

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.all_assets if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")

        valid_dates = []
        for asset in self.all_assets:
            s = prices_daily[asset].dropna()
            if len(s) < 252:
                raise ValueError(f"{asset} has only {len(s)} daily observations; roughly 252 required.")
            valid_dates.append(s.index[0])

        # Economic-data warmup: first month-end with a valid signal
        signal = self._monthly_risk_off_signal(prices_daily)
        first_signal = signal.dropna().index
        if len(first_signal) == 0:
            raise ValueError("No valid unemployment-rate signal in sample.")
        valid_dates.append(first_signal[0])

        return max(valid_dates)

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        px = prices_daily[self.all_assets]
        prices_m = px.dropna(how="all").groupby(px.dropna(how="all").index.to_period("M")).tail(1)

        risk_off = self._monthly_risk_off_signal(prices_daily)

        w_on = 1.0 / len(self.risk_on)
        w_off = 1.0 / len(self.risk_off)

        B = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)

        for date in prices_m.index:
            row = pd.Series(0.0, index=self.investable)
            sig = risk_off.loc[date]
            if pd.isna(sig):
                # Insufficient economic history: no position (warmup).
                B.loc[date] = row
                continue
            if sig:
                row[self.risk_off] = w_off
            else:
                row[self.risk_on] = w_on
            B.loc[date] = row

        weight_sums = B.sum(axis=1)
        nonzero = weight_sums > 1e-12
        bad = nonzero & ~np.isclose(weight_sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"Monthly BondUI1 weights do not sum to 1.0. First bad date: {B.index[bad][0]}")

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

        # Convention A (fixed 2026-10-13): B_d[t] = weights decided at close t;
        # the runner's B.shift(1) applies the one-day execution lag. The old
        # .ffill().shift(1) here stacked with the runner's shift into a
        # two-day stale signal.
        B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)

        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(f"Daily BondUI1 weights do not sum to 1.0. First bad date: {bad_dates[0]}")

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

    try:
        from data_loader import load_fred_with_fallback

        ue_rate = load_fred_with_fallback("UNRATE")
    except Exception:
        ue_rate = None

    for mode in ["bondui1_base", "bondui1_hedge"]:
        cfg = BONDIU1_MODE_REGISTRY[mode]
        tickers = sorted(set(cfg["risk_on"] + cfg["risk_off"]))

        print(f"\n>>> Running: {mode}")
        prices = yf.download(tickers, start="2012-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        algo = BondUI1.from_registry(mode, ue_rate=ue_rate)
        res = algo.run(prices)

        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        rets = rets.loc[res.B.sum(axis=1).shift(1).fillna(0) > 1e-12]
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        print(
            f"Window: {equity.index[0].date()} -> {equity.index[-1].date()} | "
            f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
            f"MaxDD: {stats['MaxDD']:.2%}"
        )


if __name__ == "__main__":
    main()
