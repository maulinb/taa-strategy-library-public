#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Dual Momentum Systems (Randy) (2021), "The Russell (DMS fact sheet)"
  - URL: —
  - Status: labeled reconstruction
  - What we implemented: Best of IWB/IWP/IWM by momentum; negative momentum → TLT; Smart Leverage 2x after outsized drawdown.
  - Our deviations: 'Best performer' = 12m return assumed; 'positive momentum' = >0 assumed; 'outsized drawdown' = 20% below 252d high assumed.
  - Validation: Ours 9.20%/0.49/-36.72% (2008-02-25→2026-10-08); Sep2026 ours -5.21% vs Scoreboard -5.30%; YTD2026 ours 9.20% vs Scoreboard -0.20% — Sep ✓ but YTD gap UNEXPLAINED (+9.2% vs −0.2%)

Created on Fri Oct  9 05:48:00 2026

@author: maulin

THE RUSSELL (DMS) — BestFolio September 2026 scoreboard
---------------------------------------------------------
Dual Momentum Systems (Randy, dualmomentumsystems.com), Antonacci-inspired
USA momentum rotation. "Goes into either Russell 1000, MidCap Growth, or
2000, with Smart Leverage into 2X ETFs; Long Term Treasuries when markets
are going down."

Rules (from the DMS strategy fact sheet, Sep 2021):
  Universe: IWB (Russell 1000), IWP (Russell MidCap Growth), IWM
    (Russell 2000).
  Each month, invest in the best performer of the three.
  When these markets aren't experiencing positive momentum -> 100% TLT
    (Long Term Treasuries).
  Smart Leverage: after an outsized drawdown in the markets, go into the
    2X leveraged version of the selected index and hold it until the
    strategy has a natural change of investment:
      IWB -> SSO (2X S&P 500), IWP -> QLD (2X Nasdaq-100),
      IWM -> UWM (2X Russell 2000).

ASSUMPTIONS (fact sheet leaves the parameters unspecified):
  - "Best performer" = highest trailing 12-month total return
    (Antonacci/DMS dual-momentum convention).
  - "Positive momentum" = 12-month total return > 0 (vs zero, not vs
    T-bills).
  - "Outsized drawdown" = selected index more than 20% below its trailing
    252-day high at the signal date -> hold the 2X version; otherwise the
    1X version. Re-evaluated monthly (the 2X position persists while the
    same index remains selected and in drawdown, matching "hold until a
    natural change of investment").

CITATIONS:
  - Dual Momentum Systems, "The Russell" fact sheet (Sep 2021):
    https://www.docdroid.net/file/download/QtkTKyc/dms-strategies-2021-september-pdf.pdf
  - BestFolio TAA Scoreboard Sep 2026:
    https://bestfolio.app/blog/taa-scoreboard-2026-09
    (The Russell (DMS): -5.3% Sep, -0.2% YTD, +2.1% 1Y)

NOTES:
  - Monthly signals on month-end closes; positions applied to the NEXT month
    (no lookahead).
  - Also ships a no-leverage variant (1X only) for comparison.
  - SSO starts Jun 2006, QLD Jun 2006, UWM Jan 2007 -> smart-leverage
    signals before that fall back to the 1X fund (documented in code).

ALGORITHM INTUITION:
  Rotates among Russell indexes (IWB/IWP/IWM) on 12-month momentum — best performer wins; negative momentum → TLT. After an outsized drawdown (20% below the 252-day high), Smart Leverage deploys 2x on the rebound.

WHEN IT WORKS:
  Clean index leadership trends plus V-shaped recoveries — momentum picks the leading Russell index and Smart Leverage rides the snapback.

WHEN IT DOESN'T:
  Grinding bears with repeated whipsaws — the leverage trigger can deploy into a dead-cat bounce; 2022-style episodes where TLT (the fallback) falls alongside equities.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: 'Best performer' = 12m return assumed; 'positive momentum' = >0 assumed; 'outsized drawdown' = 20% below 252d high assumed. Replication status: likely.

DRAWDOWN ANATOMY:
  - Episode: Post-crash: slow re-risk misses rebound (e.g., Apr-Jun 2020)
    Cause: V-shaped recovery
    Mechanism: The drawdown constraint triggers de-risking correctly, but the re-risking rule is conservative by design — it waits for drawdown to repair before adding back. In V-recoveries, this means missing the fastest gains.
    Recovery: Gradual; the constraint relaxes as the portfolio recovers.
    Lesson: Drawdown control is asymmetric by design: fast out, slow back in. Accept the re-entry lag as the price of protection, or pair with a faster re-risk signal.
    [inferred from strategy type; observed 2020 across CDaR strategies]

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

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["IWB", "IWM", "IWP", "QLD", "SSO", "TLT", "UWM"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# THE RUSSELL (DMS) MODE REGISTRY
# ============================================================
RUSSELLDMS_MODE_REGISTRY = {
    "russell_standard": {
        "tickers": {"defensive": "TLT"},
        "label": "The Russell (DMS, smart leverage 2X)",
        "funds": ["IWB", "IWP", "IWM"],
        "lev_map": {"IWB": "SSO", "IWP": "QLD", "IWM": "UWM"},
        "mom_months": 12,
        "dd_lookback_days": 252,
        "dd_trigger": 0.20,
        "use_leverage": True,
        "citation": (
            "Dual Momentum Systems; best of IWB/IWP/IWM by 12m momentum, "
            "TLT when not positive, 2X smart leverage after 20% drawdown"
        ),
    },
    # Removed 2026-10-09 (Round-2 Repair 3.5): "russell_no_leverage" was
    # removed from the registry after the leverage diagnostic counted
    # 0 leverage months on real yfinance data (2005-2026, see
    # russell_diagnostic_output.txt in the repair package): standard and
    # no-leverage monthly weights were identical, so the pair reported
    # one backtest twice. russell_standard (with its wired use_leverage
    # logic intact) is the sole registry entry; re-add a 1X alias only
    # if the trigger is redesigned and actually fires.
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"RussellDMS": ["russell_standard"]}


# ============================================================
# THE RUSSELL (DMS)
# ============================================================
class RussellDMS(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "RussellDMS":
        key = mode.lower()

        if key not in RUSSELLDMS_MODE_REGISTRY:
            raise ValueError(f"Unknown Russell DMS registry mode: {mode}")

        cfg = RUSSELLDMS_MODE_REGISTRY[key].copy()

        return RussellDMS(
            funds=kwargs.pop("funds", cfg["funds"]),
            lev_map=kwargs.pop("lev_map", cfg["lev_map"]),
            mom_months=kwargs.pop("mom_months", cfg["mom_months"]),
            dd_lookback_days=kwargs.pop("dd_lookback_days", cfg["dd_lookback_days"]),
            dd_trigger=kwargs.pop("dd_trigger", cfg["dd_trigger"]),
            use_leverage=kwargs.pop("use_leverage", cfg["use_leverage"]),
            mode=key,
            config=cfg,
            **kwargs,
        )

    def __init__(
        self,
        funds,
        lev_map=None,
        mom_months=12,
        dd_lookback_days=252,
        dd_trigger=0.20,
        use_leverage=True,
        mode="russell_standard",
        config=None,
        **kwargs,
    ):
        super().__init__(min_history_months=mom_months + 2, **kwargs)

        self.config = config if config is not None else {}
        self.funds = list(funds)
        self.lev_map = dict(lev_map or {})
        self.defensive = self.config["tickers"]["defensive"]
        self.mom_months = int(mom_months)
        self.dd_lookback_days = int(dd_lookback_days)
        self.dd_trigger = float(dd_trigger)
        self.use_leverage = bool(use_leverage)
        self.mode = mode

        self.investable = sorted(set(self.funds) | set(self.lev_map.values()) | {self.defensive})
        self._start_date = None

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.funds + [self.defensive] if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")

        need = self.mom_months + 1
        valid_dates = []
        for asset in self.funds + [self.defensive]:
            s = prices_daily[asset].dropna()
            if len(s) < need * 21:
                raise ValueError(f"{asset} has only {len(s)} daily observations; at least {need * 21} required.")
            valid_dates.append(s.index[need * 21 - 1])

        return max(valid_dates)

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        prices_m = prices_daily[self.funds].groupby(prices_daily.index.to_period("M")).tail(1)

        mom = prices_m.pct_change(self.mom_months)
        month_ends = prices_m.index

        # Drawdown vs trailing 252-day high for each 1X fund (daily)
        roll_high = prices_daily[self.funds].rolling(self.dd_lookback_days).max()
        dd = prices_daily[self.funds] / roll_high - 1.0
        dd_m = dd.reindex(month_ends)

        B = pd.DataFrame(np.nan, index=month_ends, columns=self.investable)

        for date in month_ends:
            mrow = mom.loc[date].dropna()
            if mrow.empty:
                continue
            best = mrow.idxmax()
            if mrow[best] <= 0:
                B.loc[date, self.defensive] = 1.0
                continue

            hold = best
            if self.use_leverage:
                d = dd_m.loc[date, best]
                lev = self.lev_map.get(best)
                # Smart leverage: 2X version after an outsized drawdown.
                # Falls back to 1X if the leveraged fund has no data yet
                # (pre-inception) at this date.
                if (
                    pd.notna(d)
                    and d <= -self.dd_trigger
                    and lev is not None
                    and lev in prices_daily.columns
                    and pd.notna(prices_daily[lev].loc[:date].iloc[-1])
                ):
                    hold = lev
            B.loc[date, hold] = 1.0

        return B

    # --------------------------------------------------------
    # DAILY EXECUTION
    # --------------------------------------------------------
    def run_daily_direct(
        self,
        prices_daily: pd.DataFrame,
        initial_wealth: float = 1.0,
    ) -> AlgoResult:

        monthly_weights = self._compute_monthly_weights(prices_daily)

        start_date = self.compute_valid_start_date(prices_daily)
        self._start_date = start_date

        px = prices_daily[self.investable].loc[start_date:].sort_index()
        X_d = px.pct_change().add(1.0).fillna(1.0)

        combined_index = monthly_weights.index.union(px.index).sort_values()

        # A decided month holds 0 in every unlisted column; otherwise the

        # ffill below carries last month's weights into it (sum > 1).

        _decided = monthly_weights.notna().any(axis=1)

        monthly_weights = monthly_weights.copy()

        monthly_weights.loc[_decided] = monthly_weights.loc[_decided].fillna(0.0)

        B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)

        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(f"Daily Russell DMS weights do not sum to 1.0. First bad date: {bad_dates[0]}")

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

    for mode in ["russell_standard"]:
        cfg = RUSSELLDMS_MODE_REGISTRY[mode]
        tickers = sorted(set(cfg["funds"]) | set(cfg["lev_map"].values()) | {cfg["tickers"]["defensive"]})

        print(f"\n>>> Running: {mode}")
        prices = yf.download(tickers, start="2000-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        algo = RussellDMS.from_registry(mode)
        res = algo.run(prices)

        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        print(f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | MaxDD: {stats['MaxDD']:.2%}")


if __name__ == "__main__":
    main()
