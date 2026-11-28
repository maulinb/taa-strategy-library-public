#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Fri Oct  9 2026

@author: maulin

SOURCE:
  - Paper/site: AllocateSmartly, "Meb Faber's 'Tactical Yield', Simple
    and Intuitive" (+ Meb Faber, "T-Bills and Chill... Most of the Time")
  - URL: https://allocatesmartly.com/meb-fabers-tactical-yield-simple-and-intuitive/
  - Local PDF: docs/literature/priority/allocatesmartly-faber-tactical-yield.pdf
  - Status: verified replication (rules fully specified by
    AllocateSmartly; yield-series proxies are our spec — see ASSUMPTIONS)
  - What we implemented: monthly term premium (GS10-TB3MS) and credit
    premium (BAA-TB3MS); premium in top half of its expanding history
    through month M -> 50% IEF / 50% LQD respectively for month M+1;
    remainder in BIL.
  - Our deviations: BAA (Moody's seasoned) as the IG credit-yield proxy
    (AS's exact series undisclosed); BIL as cash; real-ticker start
    ~2002 (IEF/LQD inception) vs AS 1930 spliced backtest.
  - Validation: see WHERE TO FIND RESULTS.

MEB FABER'S TACTICAL YIELD — AllocateSmartly bottom-up batch
--------------------------------------------------------------
Faber's yield-premium bond timing: each month measure two yield
premiums and allocate 50% to the corresponding bond fund when its
premium sits in the top half of its own history (expanding window,
no lookahead). Unallocated funds sit in cash (BIL).

Rules (AllocateSmartly's public specification — FULLY SPECIFIED):
  At the close on the last trading day of month M:
    Term premium   = 10Y Treasury yield  - 3M Treasury yield
    Credit premium = IG corporate yield  - 3M Treasury yield
    If term premium   is in the top half of its history through M
        -> 50% to US Treasuries (IEF) for month M+1
    If credit premium is in the top half of its history through M
        -> 50% to US corporate bonds (LQD) for month M+1
    Remainder -> cash (BIL). Rebalanced monthly; positions held until
    the end of the following month.

CITATIONS:
  - AllocateSmartly, "Meb Faber's 'Tactical Yield', Simple and
    Intuitive": https://allocatesmartly.com/meb-fabers-tactical-yield-simple-and-intuitive/
    (rules quoted above; backtest from 1930 vs 50% IEF / 50% LQD
    benchmark, net of costs)
  - Meb Faber, "T-Bills and Chill... Most of the Time" (source paper).

NOTES:
  - "Top half of history" = premium >= its expanding median through
    month M (rank >= 0.5). Strictly no lookahead: only data through
    the signal month is used.
  - Month-end signals apply to the following month (no lookahead).
  - No weights are emitted before sufficient premium history exists.

ASSUMPTIONS (flagged):
  - A1: corporate yield = Moody's seasoned Baa (FRED BAA, monthly),
    the broadest long-history investment-grade proxy for LQD's
    universe; falls back to Moody's AAA. (ICE BofA IG effective yield
    was unusable — FRED served only ~2 years.) AllocateSmartly's exact
    series is undisclosed.
  - A2: 10Y = FRED GS10, 3M = FRED TB3MS (monthly). Month-M values
    are treated as observable at month-M close (they summarize yields
    already observed during the month).
  - A3: cash = BIL (3M T-bill ETF). The spec says "cash"; BIL is the
    project's standard cash proxy.
  - A4: real-ticker start ~2002 (IEF/LQD inception) vs
    AllocateSmartly's 1930 backtest (spliced yields + proxy returns).

ALGORITHM INTUITION:
  Bets that bond returns are forecastable from carry (term/credit spreads), trend (bond momentum), or equity-gated regimes (flight-to-safety). Duration is the lever: long duration when conditions favor bonds, short when they don't.

WHEN IT WORKS:
  Clear rate regimes — falling-rate environments (2008, 2019-2020) where long duration pays massively. Equity-hedge variants capture the flight-to-safety bid during equity stress. Validated: Ours 3.72%/0.72/-17.54% (tacticalyield_standard, 2007-06-01→2026-10-09) vs AS: no hard numbers in text (charts only); qualitative 'bond-like returns at substantially less risk' — consistent

WHEN IT DOESN'T:
  Rising-rate shocks (2022) — the worst bond bear market in history broke most bond-timing models that assumed bonds hedge equities. Bond momentum specifically has been in drawdown since the early 2000s per Hoffstein's own caveat.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: A1: IG corp yield = Moody's Baa (FRED BAA); ICE BofA IG series unusable via FRED API; A2: month-M yields treated as observable at month-M close; A3: cash = BIL; A4: real-ticker start 2007 (BIL) vs AS 1930 backtest. Replication status: verified. Key parameters from source: 50%, 50%.

DRAWDOWN ANATOMY:
  - Episode: 2022: -15% to -30% (worst bond bear market in history)
    Cause: regime change
    Mechanism: Models trained on 40 years of falling rates had no precedent for rapid hiking. Duration — normally the return engine — became the loss engine. Bond momentum's post-2000 drawdown (per Hoffstein) deepened.
    Recovery: Multi-year; dependent on rate cycle.
    Lesson: Bond-timing models carry 40 years of falling-rate bias. Stress-test against rising-rate regimes explicitly; the 2022 episode broke assumptions baked into most calibrations.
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

import numpy as np
import pandas as pd
import yfinance as yf

from algo import Algo
from result import AlgoResult
from trading_calendar import month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "IEF", "LQD"],
    "fmp": [],
    "fred": ["AAA", "BAA", "GS10", "TB3MS"],
    "parquet": [],
    "csv": [],
}

# ============================================================
# TACTICAL YIELD MODE REGISTRY
# ============================================================
TACTICALYIELD_MODE_REGISTRY = {
    "tacticalyield_standard": {
        "tickers": {"treasury": "IEF", "corporate": "LQD", "cash": "BIL"},
        "label": "Tactical Yield (Faber, standard)",
        "sleeve": 0.5,
        "cutoff": 0.5,
        "citation": (
            "Faber via AllocateSmartly: term premium (10Y-3M) top-half "
            "-> 50% IEF; credit premium (IG-3M) top-half -> 50% LQD; "
            "rest BIL; monthly"
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"TacticalYield": ["tacticalyield_standard"]}


# ============================================================
# TACTICAL YIELD
# ============================================================
class TacticalYield(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, fred=None, **kwargs) -> "TacticalYield":
        key = mode.lower()

        if key not in TACTICALYIELD_MODE_REGISTRY:
            raise ValueError(f"Unknown TacticalYield registry mode: {mode}")

        cfg = TACTICALYIELD_MODE_REGISTRY[key].copy()

        if fred is None:
            # Self-contained: fetch the three FRED yield series.
            try:
                from data_loader import load_fred_with_fallback

                corp = load_fred_with_fallback("BAA")
                if corp is None or corp.dropna().empty:
                    corp = load_fred_with_fallback("AAA")
                fred = {
                    "GS10": load_fred_with_fallback("GS10"),
                    "TB3MS": load_fred_with_fallback("TB3MS"),
                    "CORP": corp,
                }
            except Exception as e:
                raise ValueError(f"TacticalYield needs FRED yields: {e}") from e

        return TacticalYield(
            sleeve=cfg["sleeve"],
            cutoff=cfg["cutoff"],
            mode=key,
            config=cfg,
            fred=fred,
            **kwargs,
        )

    def __init__(
        self,
        sleeve=0.5,
        cutoff=0.5,
        mode="tacticalyield_standard",
        fred=None,
        config=None,
        **kwargs,
    ):
        super().__init__(min_history_months=15, **kwargs)

        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.treasury = tickers["treasury"]
        self.corporate = tickers["corporate"]
        self.cash = tickers["cash"]
        self.sleeve = float(sleeve)
        self.cutoff = float(cutoff)
        self.mode = mode
        self.fred = fred or {}

        self.all_assets = [self.treasury, self.corporate, self.cash]
        self.investable = sorted(set(self.all_assets))
        self._start_date = None

    # --------------------------------------------------------
    # YIELD PREMIUMS (monthly, no lookahead)
    # --------------------------------------------------------
    def _monthly_premiums(self) -> pd.DataFrame:
        """Month-end term and credit premiums over full FRED history.

        1-month publication lag: the month-M FRED print is published in
        early M+1, so the signal at month-end M uses the M-1 print.
        (Fixed Oct 13 2026; same treatment as strategy_sentinel.py [A4]
        and strategy_stress_ensemble.py.)"""
        for k in ("GS10", "TB3MS", "CORP"):
            if k not in self.fred or self.fred[k] is None:
                raise ValueError(f"TacticalYield missing FRED series: {k}")

        gs10 = month_end(self.fred["GS10"].sort_index(), "last").ffill().shift(1)
        tb3m = month_end(self.fred["TB3MS"].sort_index(), "last").ffill().shift(1)
        corp = month_end(self.fred["CORP"].sort_index(), "last").ffill().shift(1)

        idx = gs10.index.union(tb3m.index).union(corp.index).sort_values()
        out = pd.DataFrame(index=idx)
        out["term"] = gs10.reindex(idx).ffill() - tb3m.reindex(idx).ffill()
        out["credit"] = corp.reindex(idx).ffill() - tb3m.reindex(idx).ffill()
        return out.dropna()

    @staticmethod
    def _expanding_top_half_flag(premium: pd.Series, cutoff: float, min_history: int = 12) -> pd.Series:
        """True where premium is in the top half of its expanding history.

        rank[t] = P(premium[:t] <= premium[t]); flag = rank >= cutoff.
        NaN until min_history observations exist (warmup: no signal).
        """
        vals = premium.values
        n = len(vals)
        ranks = np.full(n, np.nan)
        for i in range(min_history - 1, n):
            hist = vals[: i + 1]
            ranks[i] = (hist <= vals[i]).mean()
        flag = pd.Series(ranks >= cutoff, index=premium.index, dtype="boolean")
        flag[pd.Series(ranks, index=premium.index).isna()] = pd.NA
        return flag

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

        prem = self._monthly_premiums()
        term_flag = self._expanding_top_half_flag(prem["term"], self.cutoff)
        first_signal = term_flag.dropna().index
        if len(first_signal) == 0:
            raise ValueError("No valid premium history in sample.")
        valid_dates.append(first_signal[0])

        return max(valid_dates)

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        px = prices_daily[self.all_assets]
        prices_m = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1)

        prem = self._monthly_premiums()
        # FX-TACYLD-01: FRED monthly rows are dated the 1st of the month, so
        # an exact-date reindex onto last-trading-day labels matched nothing
        # (all flags NaN -> zero weights -> 0% CAGR). Align by calendar month.
        pidx = prices_m.index.to_period("M")

        def _by_month(flag):
            f = flag.groupby(flag.index.to_period("M")).last()
            return pd.Series(f.reindex(pidx).to_numpy(), index=prices_m.index).ffill()

        term_flag = _by_month(self._expanding_top_half_flag(prem["term"], self.cutoff))
        credit_flag = _by_month(self._expanding_top_half_flag(prem["credit"], self.cutoff))

        B = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)

        for date in prices_m.index:
            row = pd.Series(0.0, index=self.investable)
            tf, cf = term_flag.loc[date], credit_flag.loc[date]
            if pd.isna(tf) or pd.isna(cf):
                # Insufficient premium history: no position (warmup).
                B.loc[date] = row
                continue
            if tf:
                row[self.treasury] = self.sleeve
            if cf:
                row[self.corporate] = self.sleeve
            row[self.cash] = 1.0 - row[self.treasury] - row[self.corporate]
            B.loc[date] = row

        weight_sums = B.sum(axis=1)
        nonzero = weight_sums > 1e-12
        bad = nonzero & ~np.isclose(weight_sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"Monthly TacticalYield weights do not sum to 1.0. First bad date: {B.index[bad][0]}")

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

        # Convention A: B_d[t] = decision at t; the runner's B.shift(1)
        # applies the one-day execution lag. (Fixed Oct 13 2026: was
        # pre-shifted, which the runner then shifted a second day.)
        B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)

        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(f"Daily TacticalYield weights do not sum to 1.0. First bad date: {bad_dates[0]}")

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

    for mode in ["tacticalyield_standard"]:
        cfg = TACTICALYIELD_MODE_REGISTRY[mode]
        tk = cfg["tickers"]
        tickers = sorted({tk["treasury"], tk["corporate"], tk["cash"]})

        print(f"\n>>> Running: {mode}")
        prices = yf.download(tickers, start="2002-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        algo = TacticalYield.from_registry(mode)
        res = algo.run(prices)

        active = res.B.sum(axis=1) > 1e-12
        first_active = active[active].index[0]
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
