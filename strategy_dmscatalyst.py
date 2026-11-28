#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Randy Harris / Dual Momentum Systems (2026), "Catalyst: Macro Regime ETF Strategy"
  - URL: https://dualmomentumsystems.com/strategies/catalyst
  - Saved: docs/literature/web/dmscatalyst-dualmomentum/paper-page.pdf (PDF snapshot, 2026-10-17)
  - Status: verified replication
  - What we implemented: Monthly: growth=IWB vs 8m SMA; inflation=5Y breakeven vs 2% + 3m direction; 6-regime table -> XLE / XLE+QQQ / QQQ / SGOL+PDBC+DBMF / +CAOS / CAOS; 15% XLE circuit breaker (dormant); rebalance on regime change or 10pp dri
  - Our deviations: Real-ETF window from CAOS inception (2023); DMS 2003 start uses proxies. Breakeven via fredgraph.csv (FRED API unreliable).
  - Validation: Ours 21.99%/1.49/-14.34% (2023-04-03->2026-10-09) vs DMS 23.9%/-14.4% (May 2003->Oct 2026): MaxDD exact to 0.06pp; CAGR close despite 3.5Y vs 23Y window
  - 2026-11-14 (#6, warmup-guard fix): the `pd.isna(gu)` warmup guard
    could never fire (a comparison against NaN is False, never NaN),
    so the first 7 months ran on a false "growth down" default. The
    guard now tests the inputs (8m SMA / breakeven / 3m-ago breakeven
    undefined -> zero weights). Runner trial, frozen Nov 10, 2026
    snapshot, before -> after: 19.92%/1.33/-14.34%
    (2023-03-31->2026-11-10) -> 21.98%/1.36/-14.34%
    (2023-10-31->2026-11-10). NOTE: the #6 investigation predicted
    standalone Catalyst would be unaffected — wrong: the stripped
    panel starts at CAOS inception (2023-03-06), so the SMA is
    undefined for the first 7 months on every path, not just in the
    blends. MaxDD unchanged.
    SHORT HISTORY: window 2023-10-31->2026-11-10 (37 months); Sharpe
    1.36 not meaningful (SE ~ 0.80, 95% CI includes zero);
    bull-market-only window, no stress episode; not comparable to
    DMS's 2003-2026 proxy-history figures.

Created on Oct 9 2026

@author: maulin

DMS CATALYST — Randy Harris / Dual Momentum Systems
-----------------------------------------------------
Macro-regime strategy. At each month-end, classifies the economy on
two axes and concentrates into the asset built for that regime
(no cash sleeve, 1-2 positions):

  Growth axis: IWB month-end close vs 8-month SMA (monthly).
    Above -> growth Up; below -> growth Down.
  Inflation axis: 5Y breakeven (FRED T5YIE) vs Fed 2% target (level),
    and vs 3 months ago (direction).

  Allocation:
    Up   + Above 2% + Rising  -> XLE 100%
    Up   + Above 2% + Falling -> XLE 50% / QQQ 50%
    Up   + Below 2% (either)  -> QQQ 100%
    Down + Above 2% + Rising  -> SGOL 1/3 / PDBC 1/3 / DBMF 1/3
    Down + Above 2% + Falling -> SGOL 17% / PDBC 17% / DBMF 17% / CAOS 49%
    Down + Below 2% (either)  -> CAOS 100%

  Circuit breaker: while holding XLE outright, a 15% fall from the
    stretch high moves to CAOS; re-enter within 10% of the high.
    (Never triggered in DMS's 23Y history; implemented but dormant.)
  Rebalance only on regime change or when a position drifts >10pp
    from target; holdings otherwise drift.
  Signals apply to the following month (no lookahead).

CITATIONS:
  - Dual Momentum Systems, "Catalyst: Macro Regime ETF Strategy":
    https://dualmomentumsystems.com/strategies/catalyst
  - DMS reports (May 2003 -> Oct 2026, net of friction):
    Catalyst 23.9% CAGR / -14.4% MaxDD / UPI 4.85

ASSUMPTIONS / NOTES:
  - A1: breakeven = FRED T5YIE month-end via fredgraph.csv
    (pandas_datareader/FRED API unreliable in this env).
  - A2: real-ETF window only (CAOS 2021, DBMF 2019, PDBC 2014
    constrain start); DMS's 2003 start uses reconstructed proxies.
  - A3: 10pp drift check evaluated at month-ends.
  - A4: circuit breaker tracked per XLE holding stretch; dormant
    historically per DMS.

ALGORITHM INTUITION:
  Bets that the macroeconomic regime (growth × inflation, Fed policy stance) determines which assets outperform, and that positioning for the current regime beats static allocation. Different assets win in different macro environments.

WHEN IT WORKS:
  Clear macro regimes — disinflationary growth (stocks), stagflation (commodities/gold), deflationary busts (bonds). 2021-2022 inflation regime rewarded macro-aware rotation. Validated: Ours 21.99%/1.49/-14.34% (2023-04-03->2026-10-09) vs DMS 23.9%/-14.4% (May 2003->Oct 2026): MaxDD exact to 0.06pp; CAGR close despite 3.5Y vs 23Y window

WHEN IT DOESN'T:
  Regime identification is hard in real time — data lags, revisions, and false signals. Transitional periods where the regime is ambiguous cause whipsaws. Many macro-regime models are reconstructions with lookahead risk in the regime dating.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: Real-ETF window from CAOS inception (2023); DMS 2003 start uses proxies. Breakeven via fredgraph.csv (FRED API unreliable). Replication status: verified. Key parameters from source: 2%, 15%.

DRAWDOWN ANATOMY:
  - Episode: 2021-2022: inflation regime surprise
    Cause: regime change (misidentified)
    Mechanism: Models positioned for continued disinflation were wrong-footed by the fastest inflation spike in 40 years. Regime dating in real time lagged the market by months.
    Recovery: After regime reclassification, typically 6-12 months.
    Lesson: Macro-regime models are only as good as their real-time regime identification — which is the hard part. Be skeptical of backtests with clean regime labels; real-time dating is noisy and lagged.
    [observed 2021-2022; lookahead risk in regime dating is well-documented]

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
    "yahoo": ["CAOS", "DBMF", "IWB", "PDBC", "QQQ", "SGOL", "XLE"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["data/fred_t5yie.csv"],
}

# ============================================================
# DMS CATALYST MODE REGISTRY
# ============================================================
CATALYST_MODE_REGISTRY = {
    "catalyst_base": {
        "label": "DMS Catalyst (base, unleveraged)",
        "tickers": {
            "growth": "IWB",  # growth axis: vs 8m SMA
            "energy": "XLE",
            "tech": "QQQ",
            "gold": "SGOL",
            "commodities": "PDBC",
            "managed_futures": "DBMF",
            "tail_hedge": "CAOS",
        },
        "growth_sma_m": 8,
        "breakeven_target": 2.0,
        "breakeven_dir_m": 3,
        "drift_tol": 0.10,
        "breaker_drop": 0.15,
        "breaker_reentry": 0.10,
        "citation": (
            "Dual Momentum Systems; IWB vs 8m SMA growth axis; 5Y "
            "breakeven vs 2% + 3m direction inflation axis; 6-regime "
            "allocation table (XLE/QQQ/SGOL/PDBC/DBMF/CAOS)"
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"DMSCatalyst": ["catalyst_base"]}

BREAKEVEN_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=T5YIE"


# ============================================================
# DMS CATALYST
# ============================================================
class DMSCatalyst(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "DMSCatalyst":
        key = mode.lower()
        if key not in CATALYST_MODE_REGISTRY:
            raise ValueError(f"Unknown DMSCatalyst registry mode: {mode}")
        cfg = CATALYST_MODE_REGISTRY[key].copy()
        return DMSCatalyst(
            growth_sma_m=kwargs.pop("growth_sma_m", cfg["growth_sma_m"]),
            breakeven_target=kwargs.pop("breakeven_target", cfg["breakeven_target"]),
            breakeven_dir_m=kwargs.pop("breakeven_dir_m", cfg["breakeven_dir_m"]),
            drift_tol=kwargs.pop("drift_tol", cfg["drift_tol"]),
            mode=key,
            config=cfg,
            **kwargs,
        )

    def __init__(
        self,
        growth_sma_m=8,
        breakeven_target=2.0,
        breakeven_dir_m=3,
        drift_tol=0.10,
        breaker_drop=0.15,
        breaker_reentry=0.10,
        mode="catalyst_base",
        config=None,
        breakeven_series=None,
        **kwargs,
    ):
        super().__init__(**kwargs)
        self.config = config if config is not None else {}
        self.tickers_cfg = self.config["tickers"]
        self.growth_ticker = self.tickers_cfg["growth"]
        self.energy_ticker = self.tickers_cfg["energy"]
        self.tail_ticker = self.tickers_cfg["tail_hedge"]
        self.growth_sma_m = int(growth_sma_m)
        self.breakeven_target = float(breakeven_target)
        self.breakeven_dir_m = int(breakeven_dir_m)
        self.drift_tol = float(drift_tol)
        self.breaker_drop = float(breaker_drop)
        self.breaker_reentry = float(breaker_reentry)
        self.mode = mode
        self._breakeven_series = breakeven_series

        self.investable = sorted(
            {
                self.tickers_cfg["energy"],
                self.tickers_cfg["tech"],
                self.tickers_cfg["gold"],
                self.tickers_cfg["commodities"],
                self.tickers_cfg["managed_futures"],
                self.tickers_cfg["tail_hedge"],
            }
        )
        self.all_assets = sorted(set(self.investable) | {self.growth_ticker})

    # --------------------------------------------------------
    # 5Y BREAKEVEN (FRED direct CSV)
    # --------------------------------------------------------
    def _load_breakeven(self):
        if self._breakeven_series is not None:
            return self._breakeven_series
        import taa_testdata

        cache_path = "data/fred_t5yie.csv"
        if taa_testdata.offline():
            # FX-T5YIE-01: offline/snapshot mode reads the cache this
            # method writes on live runs instead of fetching fredgraph.csv.
            df = pd.read_csv(cache_path, index_col=0, parse_dates=True)
            s = pd.to_numeric(df.iloc[:, 0], errors="coerce").dropna()
            return s[s.index <= pd.Timestamp.today()]
        df = pd.read_csv(BREAKEVEN_URL, index_col=0, parse_dates=True)
        s = pd.to_numeric(df.iloc[:, 0], errors="coerce").dropna()
        s = s[s.index <= pd.Timestamp.today()]
        s.to_csv(cache_path, header=True)
        return s

    # --------------------------------------------------------
    # REGIME ALLOCATION TABLE
    # --------------------------------------------------------
    def _allocation(self, growth_up, level_high, rising):
        t = self.tickers_cfg  # ticker roles from registry; no literals in logic
        if growth_up:
            if level_high:
                if rising:
                    return {t["energy"]: 1.0}  # Reflation
                return {t["energy"]: 0.5, t["tech"]: 0.5}  # Cooling
            return {t["tech"]: 1.0}  # Goldilocks
        else:
            if level_high:
                if rising:
                    return {t["gold"]: 1 / 3, t["commodities"]: 1 / 3, t["managed_futures"]: 1 / 3}  # Stagflation
                return {
                    t["gold"]: 0.17,
                    t["commodities"]: 0.17,
                    t["managed_futures"]: 0.17,
                    t["tail_hedge"]: 0.49,
                }  # Fading inflation
            return {t["tail_hedge"]: 1.0}  # Disinflation

    # --------------------------------------------------------
    # MONTHLY WEIGHTS (regime + drift + circuit breaker)
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        px = prices_daily[self.all_assets]
        prices_m = px.dropna(how="all").groupby(px.dropna(how="all").index.to_period("M")).tail(1)
        mret = prices_m.pct_change().fillna(0.0)

        # Growth axis: IWB vs 8m SMA of monthly closes.
        iwb = prices_m[self.growth_ticker]
        sma8 = iwb.rolling(self.growth_sma_m).mean()
        growth_up = iwb > sma8

        # Inflation axis: T5YIE month-end vs 2% and vs 3m ago.
        be = self._load_breakeven()
        be_m = be.dropna(how="all").groupby(be.dropna(how="all").index.to_period("M")).tail(1)
        be_m = be_m.reindex(prices_m.index).ffill()
        level_high = be_m > self.breakeven_target
        rising = be_m > be_m.shift(self.breakeven_dir_m)
        be_m_shifted = be_m.shift(self.breakeven_dir_m)

        B = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)

        holdings = None
        prev_key = None
        xle_high = np.nan  # circuit-breaker stretch high
        breaker_on = False

        for date in prices_m.index:
            gu = growth_up.loc[date]
            lh = level_high.loc[date]
            rs = rising.loc[date]
            # Warmup: test the INPUTS, not the booleans. A comparison
            # against NaN is False, never NaN, so `pd.isna(gu)` could
            # never fire and the first 7 months ran on a false "growth
            # down" default (fixed 2026-11-14, #6). The 8m SMA must be
            # defined, and the breakeven level and its 3-month-ago
            # value must exist; otherwise emit zero weights.
            if pd.isna(sma8.loc[date]) or pd.isna(be_m.loc[date]) or pd.isna(be_m_shifted.loc[date]):
                B.loc[date] = 0.0  # warmup
                continue

            tgt_dict = self._allocation(bool(gu), bool(lh), bool(rs))
            key = (bool(gu), bool(lh), bool(rs))
            target = pd.Series(0.0, index=self.investable)
            for k, v in tgt_dict.items():
                target[k] = v

            # Circuit breaker: outright energy position only.
            xle_only = set(tgt_dict) == {self.energy_ticker}
            if xle_only and holdings is not None:
                prices_m[self.energy_ticker].loc[:date]
                # Stretch high since regime began.
                if prev_key != key:
                    xle_high = prices_m[self.energy_ticker].loc[date]
                    breaker_on = False
                else:
                    xle_high = max(xle_high, prices_m[self.energy_ticker].loc[date])
                dd = prices_m[self.energy_ticker].loc[date] / xle_high - 1.0
                if not breaker_on and dd <= -self.breaker_drop:
                    breaker_on = True
                elif breaker_on and prices_m[self.energy_ticker].loc[date] >= xle_high * (1 - self.breaker_reentry):
                    breaker_on = False
            else:
                breaker_on = False
            if breaker_on:
                target = pd.Series(0.0, index=self.investable)
                target[self.tail_ticker] = 1.0

            if holdings is None:
                holdings = target.copy()
            else:
                holdings = holdings * (1.0 + mret.loc[date][self.investable])
                s = holdings.sum()
                if s > 0:
                    holdings = holdings / s
                drift = (holdings - target).abs().max()
                if key != prev_key or drift > self.drift_tol:
                    holdings = target.copy()

            B.loc[date] = holdings
            prev_key = key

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

        first_active = (monthly_weights.sum(axis=1) > 1e-12).idxmax()
        px = prices_daily[self.investable].loc[first_active:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)

        combined_index = monthly_weights.index.union(px.index).sort_values()
        # Convention A (timing-standardization workstream, batch 1/3):
        # B_d[t] = target weights decided at close t; the runner's
        # B.shift(1) applies the one-day execution lag. (The pre-2026-10-12
        # inner .shift(1) double-lagged signals to t+2 in the runner.)
        B_d = (
            monthly_weights.reindex(combined_index)
            .ffill()
            .reindex(px.index)
            .fillna(0.0)
            .reindex(columns=self.investable)
        )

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

    mode = "catalyst_base"
    cfg = CATALYST_MODE_REGISTRY[mode]
    t = cfg["tickers"]
    tickers = [t["growth"], t["energy"], t["tech"], t["gold"], t["commodities"], t["managed_futures"], t["tail_hedge"]]

    print(f"\n>>> Running: {mode}")
    prices = yf.download(tickers, start="2014-01-01", auto_adjust=True)["Close"]
    if isinstance(prices.columns, pd.MultiIndex):
        prices.columns = prices.columns.get_level_values(-1)
    prices = prices.ffill()

    algo = DMSCatalyst.from_registry(mode)
    res = algo.run(prices)

    # Convention A: B_d[t] = weights decided at close t (run_daily_direct
    # no longer shifts internally); apply the runner's one-day lag here.
    rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1)
    equity = (1 + rets).cumprod()
    first = (res.B.sum(axis=1) > 1e-12).idxmax()
    equity = equity.loc[first:]
    stats = compute_stats(equity)
    print(f"  window {equity.index[0].date()} -> {equity.index[-1].date()}")
    print(
        f"  CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
        f"MaxDD: {stats['MaxDD']:.2%} | Vol: {stats['Vol']:.2%} | "
        f"$1 -> ${equity.iloc[-1]:.2f}"
    )
    # Regime diagnostics.
    Bm = res.B.groupby(res.B.index.to_period("M")).tail(1)
    regimes = Bm.idxmax(axis=1).value_counts()
    print("  dominant holdings (months):", regimes.to_dict())


if __name__ == "__main__":
    main()
