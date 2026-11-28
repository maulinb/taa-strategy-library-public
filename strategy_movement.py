#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Fri Oct  9 2026

@author: maulin

MOVEMENT CAPITAL'S COMPOSITE STRATEGY — AllocateSmartly bottom-up batch
---------------------------------------------------------------------------
Balances dynamic "strategy risk" with passive "asset risk": 25% each in
four sleeves — two tactical, two buy-and-hold.

Rules (AllocateSmartly's public specification — FULLY SPECIFIED):
  At the close on the last trading day of month M (1-month lag on all
  economic data), set the next month's allocation:

  1. Trend-Following (25%): dual momentum. For SPY and EFA, momentum =
     average of 3/6/9/12/15-month total returns. Compare the winner's
     momentum to SHV's momentum (same average). If winner > SHV ->
     25% to winner, else 25% to IEF.
  2. Macroeconomic (25%): 3 GTT indicators — Real Retail & Food Service
     Sales YoY<0, Industrial Production YoY<0, UNRATE>12m SMA. If 2+
     signal recession -> 25% to IEF, else 12.5% SPY + 12.5% EFA.
  3. Passive Stocks (25%): 12.5% SPY + 12.5% EFA (static).
  4. Passive Bonds (25%): 12.5% IEF + 12.5% TIP (static).
  Rebalanced monthly; positions held until the following month-end.

CITATIONS:
  - AllocateSmartly, "Movement Capital's Composite Strategy: Balancing
    Strategy and Asset Risk":
    https://allocatesmartly.com/movement-capitals-composite-strategy-balancing-strategy-and-asset-risk/
    (rules above; 1970 backtest, net of costs; "maintaining returns
    while managing losses")
  - Movement Capital: https://movement.capital

NOTES:
  - AllocateSmartly's test is a simplified version of Movement
    Capital's actual strategy (weekly rebalancing, Vanguard ETFs),
    built in consultation with the author.
  - Month-end signals apply to the following month (no lookahead).
  - No weights are emitted before sufficient history exists.

ASSUMPTIONS (flagged):
  - A1: 1-month reporting lag on all economic data (AllocateSmartly's
    platform standard; SPY-COMP post states it explicitly).
  - A2: recession definitions per GTT: RRSFS YoY<0, INDPRO YoY<0,
    UNRATE above 12m SMA.
  - A3: SHV momentum uses the same 3/6/9/12/15m average as SPY/EFA.
  - A4: real-ticker start ~2003 (TIP inception) vs AS 1970 backtest.

SOURCE:
  - Paper/site: AllocateSmartly, "Movement Capital's Composite Strategy: Balancing Strategy and Asset Risk" (bottom-up batch; a simplified version of Movement Capital's actual strategy, built in consultation with the author)
  - URL: https://allocatesmartly.com/movement-capitals-composite-strategy-balancing-strategy-and-asset-risk/
  - Status: verified replication (rules fully specified on the page)
  - What we implemented: Four 25% sleeves rebalanced monthly: (1) Trend — dual momentum on SPY/EFA (avg of 3/6/9/12/15m returns) vs SHV, winner or IEF; (2) Macro — 3 GTT recession indicators (RRSFS YoY<0, INDPRO YoY<0, UNRATE>12m SMA) with 1-month reporting lag, 2+ -> IEF else 12.5% SPY+12.5% EFA; (3) Passive stocks 12.5% SPY+12.5% EFA; (4) Passive bonds 12.5% IEF+12.5% TIP.
  - Our deviations: Real tickers from ~2003 (AS backtest from 1970 with stand-ins); monthly (actual strategy rebalances weekly).
  - Validation: AS reports 1970 backtest net of costs ("maintaining returns while managing losses"); our window is real-ticker-constrained — compare directionally.
  - NOTE 2026-10-13: removed internal .shift(1) in run_daily_direct (was double-lagging every monthly rebalance by a day under the runner's B.shift(1); B is now decision-aligned per Convention A). main() now uses B.shift(1).

ALGORITHM INTUITION:
  Bets on balancing "strategy risk" against "asset risk": half the portfolio is tactical (trend + macro sleeves that de-risk into stress), half is permanently invested (stocks + bonds that capture the long-run premia). The tactical half trims the left tail; the passive half guarantees participation. Diversification across decision logics, not just assets.

WHEN IT WORKS:
  When the tactical sleeves agree with the cycle — trend exits equities before prolonged bears, the macro sleeve catches recessions via the GTT indicators — while the passive half compounds through bulls. The 50% passive floor prevents the all-to-cash whipsaw of pure timing.

WHEN IT DOESN'T:
  The passive 50% means it always takes half the drawdown — in 2008/2020/2022 it fell meaningfully despite the tactical sleeves working. The macro sleeve's 1-month data lag makes it late to fast shocks, and dual momentum whipsaws in choppy markets, so the tactical half can subtract value in trendless years.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: monthly rebalance (actual: weekly); real tickers from ~2003 (AS: 1970 with stand-ins/Vanguard funds). Replication status: verified on published rules. Key parameters from source: 25% x 4 sleeves; 3/6/9/12/15m momentum average; 2-of-3 GTT recession rule; 1-month econ lag.

DRAWDOWN ANATOMY:
  - Episode: 2008: passive half took the full hit
    Cause: correlated crash (tactical sleeves helped, passive didn't)
    Mechanism: The trend sleeve rotated toward IEF and the macro sleeve flagged recession, but the 50% passive stocks/bonds sleeves rode SPY/EFA down ~40%. The composite's drawdown is structurally floored at roughly half the market's.
    Recovery: With the market; the passive half captured the full rebound.
    Lesson: This strategy caps timing regret, not drawdowns — expect ~half the equity market's worst drawdown by construction.
    [inferred from sleeve construction; needs review]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific: none — see paper map and full library run
  - Plots: plots/ (dashboard PNGs named by strategy)

  - pandas 3 compatibility (2026-11-16): the trend-sleeve winner
    idxmax(axis=1) is computed only on rows with at least one valid
    momentum (pandas 3 raises on all-NaN rows; pandas 2 returned NaN).
    Semantics-preserving; no logic change.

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
    "yahoo": ["EFA", "IEF", "SHV", "SPY", "TIP"],
    "fmp": [],
    "fred": ["INDPRO", "RRSFS", "UNRATE"],
    "parquet": [],
    "csv": [],
}

# ============================================================
# MOVEMENT COMPOSITE MODE REGISTRY
# ============================================================
MOVEMENT_MODE_REGISTRY = {
    "movement_composite": {
        "label": "Movement Capital Composite (standard)",
        # Per-algorithm ticker roles — the single place to update tickers.
        # The sleeve lists (trend_universe/stocks/bonds) are role-less
        # universes and stay out of the tickers dict.
        "tickers": {"trend_cash_proxy": "SHV", "trend_safe": "IEF"},
        "trend_universe": ["SPY", "EFA"],
        "stocks": ["SPY", "EFA"],
        "bonds": ["IEF", "TIP"],
        "mom_windows": [3, 6, 9, 12, 15],
        "citation": (
            "Movement Capital via AllocateSmartly: 25% trend "
            "(dual mom SPY/EFA vs SHV -> winner or IEF), 25% macro "
            "(2+ of 3 GTT recession -> IEF else SPY/EFA), 25% SPY/EFA, "
            "25% IEF/TIP; monthly"
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"MovementComposite": ["movement_composite"]}


# ============================================================
# MOVEMENT CAPITAL COMPOSITE
# ============================================================
class MovementComposite(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, econ=None, **kwargs) -> "MovementComposite":
        key = mode.lower()

        if key not in MOVEMENT_MODE_REGISTRY:
            raise ValueError(f"Unknown MovementComposite registry mode: {mode}")

        cfg = MOVEMENT_MODE_REGISTRY[key].copy()

        if econ is None:
            try:
                from data_loader import load_fred_with_fallback

                econ = {}
                for sid in ["RRSFS", "INDPRO", "UNRATE"]:
                    s = load_fred_with_fallback(sid)
                    if s is None or s.dropna().empty:
                        raise ValueError(f"FRED {sid} unavailable")
                    econ[sid] = s
            except Exception as e:
                raise ValueError(f"MovementComposite needs FRED data: {e}") from e

        return MovementComposite(
            trend_universe=kwargs.pop("trend_universe", cfg["trend_universe"]),
            stocks=kwargs.pop("stocks", cfg["stocks"]),
            bonds=kwargs.pop("bonds", cfg["bonds"]),
            mom_windows=kwargs.pop("mom_windows", cfg["mom_windows"]),
            mode=key,
            econ=econ,
            config=cfg,
            **kwargs,
        )

    def __init__(
        self,
        trend_universe=("SPY", "EFA"),
        stocks=("SPY", "EFA"),
        bonds=("IEF", "TIP"),
        mom_windows=(3, 6, 9, 12, 15),
        mode="movement_composite",
        econ=None,
        config=None,
        **kwargs,
    ):
        super().__init__(min_history_months=18, **kwargs)

        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.trend_cash_proxy = tickers["trend_cash_proxy"]
        self.trend_safe = tickers["trend_safe"]

        self.trend_universe = list(trend_universe)
        self.stocks = list(stocks)
        self.bonds = list(bonds)
        self.mom_windows = list(mom_windows)
        self.mode = mode
        self.econ = econ or {}

        self.all_assets = sorted(
            set(self.trend_universe + [self.trend_cash_proxy, self.trend_safe] + self.stocks + self.bonds)
        )
        self.investable = self.all_assets
        self._start_date = None

    # --------------------------------------------------------
    # MACRO RECESSION COUNT (monthly, 1-month lag)
    # --------------------------------------------------------
    def _monthly_recession_count(self, prices_m: pd.DataFrame) -> pd.Series:
        """Number of GTT indicators (0-3) signaling recession each month."""
        for k in ("RRSFS", "INDPRO", "UNRATE"):
            if k not in self.econ or self.econ[k] is None:
                raise ValueError(f"MovementComposite missing FRED: {k}")

        rrsfs = self.econ["RRSFS"].sort_index().resample("ME").last().ffill()
        indpro = self.econ["INDPRO"].sort_index().resample("ME").last().ffill()
        unrate = self.econ["UNRATE"].sort_index().resample("ME").last().ffill()

        # 1-month reporting lag
        rrsfs_lag = rrsfs.shift(1)
        indpro_lag = indpro.shift(1)
        unrate_lag = unrate.shift(1)

        sig_rrsfs = (rrsfs_lag / rrsfs_lag.shift(12) - 1) < 0
        sig_indpro = (indpro_lag / indpro_lag.shift(12) - 1) < 0
        sig_unrate = unrate_lag > unrate_lag.rolling(12).mean()

        idx = prices_m.index
        count = (
            sig_rrsfs.reindex(idx).ffill().fillna(False).astype(int)
            + sig_indpro.reindex(idx).ffill().fillna(False).astype(int)
            + sig_unrate.reindex(idx).ffill().fillna(False).astype(int)
        )
        # Warmup: need 13 months of lagged data for YoY/SMA
        valid_from = max(
            rrsfs.dropna().index[13] if len(rrsfs.dropna()) > 13 else idx[-1],
            indpro.dropna().index[13] if len(indpro.dropna()) > 13 else idx[-1],
        )
        count[idx < valid_from] = -1  # -1 = insufficient history
        return count

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.all_assets if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")

        need_months = max(self.mom_windows) + 2
        valid_dates = []
        for asset in self.all_assets:
            s = prices_daily[asset].dropna()
            if len(s) < need_months * 21:
                raise ValueError(f"{asset} has only {len(s)} daily observations; roughly {need_months * 21} required.")
            valid_dates.append(s.index[need_months * 21 - 1])

        return max(valid_dates)

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        px = prices_daily[self.all_assets]
        prices_m = px.dropna(how="all").groupby(px.dropna(how="all").index.to_period("M")).tail(1)

        # --- Sleeve 1: Trend (dual momentum) ---
        mom = {}
        for a in self.trend_universe + [self.trend_cash_proxy]:
            prices_m[a].pct_change()
            # average of 3/6/9/12/15m total returns
            tot = pd.Series(0.0, index=prices_m.index)
            n_valid = pd.Series(0, index=prices_m.index)
            for w in self.mom_windows:
                tr = prices_m[a].pct_change(w)
                tot = tot.add(tr.fillna(0.0))
                n_valid = n_valid.add(tr.notna().astype(int))
            mom[a] = tot / n_valid.replace(0, np.nan)

        mom_df = pd.DataFrame(mom)
        # pandas 3: idxmax(axis=1) raises on all-NaN rows (warmup months
        # where no momentum window is valid yet) instead of returning NaN
        # as pandas 2 did. Compute only on rows with at least one valid
        # momentum; leave NaN elsewhere (trend_valid below gates those
        # months out, as before).
        winner = pd.Series(np.nan, index=prices_m.index, dtype=object)
        _valid = mom_df[self.trend_universe].notna().any(axis=1)
        winner.loc[_valid] = mom_df.loc[_valid, self.trend_universe].idxmax(axis=1)
        winner_mom = mom_df[self.trend_universe].max(axis=1)
        shv_mom = mom_df[self.trend_cash_proxy]
        trend_pick = pd.Series(
            np.where(winner_mom > shv_mom, winner, self.trend_safe),
            index=prices_m.index,
        )
        trend_valid = winner_mom.notna() & shv_mom.notna()

        # --- Sleeve 2: Macro ---
        rec_count = self._monthly_recession_count(prices_m)
        macro_recession = rec_count >= 2
        macro_valid = rec_count >= 0

        B = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)

        for date in prices_m.index:
            row = pd.Series(0.0, index=self.investable)
            if not (trend_valid.loc[date] and macro_valid.loc[date]):
                # Insufficient history: no position (warmup).
                B.loc[date] = row
                continue

            # Sleeve 1: Trend (25%)
            row[trend_pick.loc[date]] += 0.25
            # Sleeve 2: Macro (25%)
            if macro_recession.loc[date]:
                row[self.trend_safe] += 0.25
            else:
                for s in self.stocks:
                    row[s] += 0.25 / len(self.stocks)
            # Sleeve 3: Passive stocks (25%)
            for s in self.stocks:
                row[s] += 0.25 / len(self.stocks)
            # Sleeve 4: Passive bonds (25%)
            for b in self.bonds:
                row[b] += 0.25 / len(self.bonds)

            B.loc[date] = row

        weight_sums = B.sum(axis=1)
        nonzero = weight_sums > 1e-12
        bad = nonzero & ~np.isclose(weight_sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(
                f"Monthly MovementComposite weights do not sum to 1.0. First bad date: {B.index[bad][0]}"
            )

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

        # Convention A: B_d is decision-aligned (B_d[M] = signal decided at
        # month-end M's close). The runner applies B.shift(1), so the
        # signal earns returns from the next trading day. (An extra
        # .shift(1) here would double-lag every rebalance by a day.)
        B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)

        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(f"Daily MovementComposite weights do not sum to 1.0. First bad date: {bad_dates[0]}")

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

    for mode in ["movement_composite"]:
        cfg = MOVEMENT_MODE_REGISTRY[mode]
        tickers = sorted(
            set(
                cfg["trend_universe"]
                + [cfg["tickers"]["trend_cash_proxy"], cfg["tickers"]["trend_safe"]]
                + cfg["stocks"]
                + cfg["bonds"]
            )
        )

        print(f"\n>>> Running: {mode}")
        prices = yf.download(tickers, start="2003-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        algo = MovementComposite.from_registry(mode)
        res = algo.run(prices)

        active = res.B.sum(axis=1) > 1e-12
        first_active = active[active].index[0]
        # Runner convention: B is decision-aligned; shift(1)
        # for next-day execution (same-day = 1-day lookahead).
        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).loc[first_active:]
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        print(
            f"Window: {equity.index[0].date()} -> {equity.index[-1].date()} | "
            f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
            f"MaxDD: {stats['MaxDD']:.2%}"
        )


if __name__ == "__main__":
    main()
