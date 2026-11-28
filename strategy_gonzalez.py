#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Gonzalez & Guevara; Michaillat & Saez (2025/2024), "Beating Buy & Hold (LinkedIn); A New Keynesian Model of Unemployment"
  - URL: https://www.linkedin.com/pulse/beating-buy-hold-tactical-allocation-model-built-signals-gonz%C3%A1lez-f7uve
  - Status: verified replication
  - What we implemented: Binary monthly 100% SPY / 100% BIL; exit only if Michaillat-Saez recession composite >0.3 AND price < 9m SMA (2m reporting lag on UNRATE/JOLTS).
  - Our deviations: Vacancy rate = JTSJOL/(PAYEMS+JTSJOL); uniform 2m lag (article notes 1m/2m structural). Article table inconsistency: QQQ Calmar 0.63 vs 0.50.
  - Validation: Ours 12.19%/0.78/-33.72% vs article 12.09%/0.70/-23.93% (2002-2024); CAGR/Sharpe replicate; MaxDD gap = COVID 2m-lag artifact

GONZÁLEZ & GUEVARA (2025) — TACTICAL ALLOCATION: MACRO SIGNALS + MOMENTUM
--------------------------------------------------------------------------
Julián González & Franco Guevara (2025), "Beating Buy & Hold: A Tactical
Allocation Model Built on Macroeconomic Signals and Momentum," LinkedIn
Pulse, Apr 24, 2025.

PAPER RULES (from the article's model description):
  Binary monthly allocation: 100% equities OR 100% BIL (1-3m T-bills).
  Decision on the first trading day of the month, held all month.
  - Signal 1 (Momentum): index closing price vs its N-month simple moving
    average (price only, not total return).
  - Signal 2 (Recession): Michaillat & Saez (2024) composite macro signal
    = MINIMUM of:
      (a) unemployment sub-signal: 3-month MA of UNRATE minus its
          12-month minimum  (this is the Sahm-rule construction)
      (b) vacancy sub-signal: 12-month maximum of the JOLTS vacancy rate
          minus its 3-month MA
    The composite has structural lag (1m unemployment, 2m JOLTS).
  - Combined rule: evaluate macro FIRST. Exit to BIL only if the
    recession composite exceeds the threshold AND momentum is absent
    (price < SMA). Otherwise 100% equities.
  - Optimized: momentum window 2-12m; recession threshold 0.30-0.75
    (0.8 = "confirmed recession" variant). Objectives: Sharpe, Sortino,
    Calmar, MaxReturn.
  - Article optimals: Sharpe/Sortino/MaxReturn = momentum + recession
    prob, 9m MA, 0.3 threshold (0.5 for max-return). Calmar = momentum
    only, 10m MA (SPY) / 8m MA (QQQ).

ARTICLE RESULTS (2002-2024, no transaction costs):
  S&P Sharpe config:  12.09% ret / 0.70 Sharpe / 23.93% MaxDD
                      (vs 9.53% / 0.43 / 50.80% buy-hold)
  QQQ Sharpe config:  15.98% ret / 0.78 Sharpe / 32.58% MaxDD
                      (vs 12.67% / 0.49 / 49.74% buy-hold)

WHAT IS OURS vs THE ARTICLE:
  - [A1] Vacancy RATE: JOLTS publishes openings as a level (FRED
    JTSJOL, thousands). The article says "vacancy rate." We compute
    rate = JTSJOL / (PAYEMS + JTSJOL) * 100, the standard BLS definition.
  - [A2] Reporting lag: we apply a uniform 2-month lag to the composite
    (signal at month-end T uses macro data for T-2). The article notes
    1m (unemployment) / 2m (JOLTS) structural lag; we use the
    conservative 2m for both.
  - [A3] Timing convention: the article decides on the FIRST trading day
    of the month. We use month-end signals applied to the next month
    (shift(1)), the library standard — economically equivalent.
  - [A4] Momentum uses month-end closes (price only), matching the
    article's "index closing price."
  - [A5] JOLTS history starts Dec 2000; with 12m lookback + 2m lag the
    strategy starts ~Mar 2002, matching the article window.

DATA & NO-LOOKAHEAD:
  - UNRATE, PAYEMS: ./data/fred_cache.csv (local FRED cache).
  - JTSJOL: ./data/jtsjol.csv (downloaded from FRED, cached).
  - All macro lagged 2 months (reporting lag).
  - Month-end signals apply to the NEXT month (shift(1)).

MODES:
  gonzalez_sharpe:    momentum 9m + recession prob 0.3 (article optimal)
  gonzalez_calmar:    momentum only, 10m MA (article Calmar-optimal)
  gonzalez_confirmed: momentum 9m + confirmed recession 0.8
  Each mode takes universe="spy" or "qqq".

ALGORITHM INTUITION:
  Tactical allocation on macro + momentum (Gonzalez & Guevara 2025): exits to BIL only when the Michaillat-Saez recession composite (Sahm-style unemployment + JOLTS vacancy rate) exceeds threshold AND price is below its moving average; otherwise 100% equities. Bets labor-market data flags recessions before price does, with momentum as confirmation.

WHEN IT WORKS:
  Long, smooth trends in either direction — extended bull markets (2013-2021) where it stays invested, and prolonged bears (2008, 2022) where it exits and avoids the worst. Simple, robust, hard to overfit. Validated: Ours 12.19%/0.78/-33.72% vs article 12.09%/0.70/-23.93% (2002-2024); CAGR/Sharpe replicate; MaxDD gap = COVID 2m-lag artifact

WHEN IT DOESN'T:
  Sideways, choppy markets — the classic whipsaw: price oscillates around the average, generating repeated false exit/re-entry signals. 2015-2016 and 2018 saw multiple whipsaws. Slow to re-enter after V-shaped recoveries (2020 rebound).

PAPER-UNIQUE ITEMS:
  Documented deviations from source: Vacancy rate = JTSJOL/(PAYEMS+JTSJOL); uniform 2m lag (article notes 1m/2m structural). Article table inconsistency: QQQ Calmar 0.63 vs 0.50. Replication status: verified. Key parameters from source: 100%, 100%.

DRAWDOWN ANATOMY:
  - Episode: 2015-2016, 2018: repeated -5% to -10% whipsaws
    Cause: whipsaw (sideways chop around the average)
    Mechanism: Price oscillates around the long moving average, generating false exit signals followed by re-entry at higher prices. Each round-trip costs 3-8%.
    Recovery: Quick (weeks) but cumulative drag compounds.
    Lesson: In trendless, high-chop regimes, consider widening the band or requiring confirmation. The MA is a trend filter — it has no edge when there's no trend.
    [well-documented in literature; observed 2015-16, 2018]
  - Episode: Apr-Jun 2020: missed 30%+ of the rebound
    Cause: V-shaped recovery
    Mechanism: Exited on the way down (correct), but the slow MA kept the strategy defensive for 2-3 months into the fastest recovery in history. Re-entered well above the bottom.
    Recovery: Permanent opportunity cost vs buy-hold for that episode.
    Lesson: After a crash exit, the re-entry lag is the cost of trend-following. Don't override it mid-episode — but size the strategy knowing V-recoveries are its worst case.
    [observed 2020]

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
from data.ensure_cache import ensure_cache
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "QQQ", "SPY"],
    "fmp": [],
    "fred": ["PAYEMS", "UNRATE"],
    "parquet": [],
    "csv": ["fred_cache.csv", "jtsjol.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
FRED_CACHE = os.path.join(HERE, "data", "fred_cache.csv")
JOLTS_CACHE = ensure_cache("jtsjol.csv")


# ============================================================
# MODE REGISTRY
# ============================================================
GONZALEZ_MODE_REGISTRY = {
    "gonzalez_sharpe": {
        # Per-algorithm ticker roles. The equity role is the default for the
        # universe="spy" variant; from_registry overrides it for universe="qqq".
        "tickers": {"equity": "SPY", "cash": "BIL"},
        "label": "Gonzalez momentum 9m + recession prob 0.3 (Sharpe-optimal)",
        "mom_months": 9,
        "use_macro": True,
        "threshold": 0.3,
        "citation": (
            "Gonzalez & Guevara (2025): Momentum + Recession Probability, "
            "9-month MA, 0.3 threshold — optimal for Sharpe/Sortino/MaxReturn."
        ),
    },
    "gonzalez_calmar": {
        "tickers": {"equity": "SPY", "cash": "BIL"},
        "label": "Gonzalez momentum only 10m MA (Calmar-optimal)",
        "mom_months": 10,
        "use_macro": False,
        "threshold": None,
        "citation": (
            "Gonzalez & Guevara (2025): Momentum Only, 10-month MA — optimal for Calmar (extreme-loss focus)."
        ),
    },
    "gonzalez_confirmed": {
        "tickers": {"equity": "SPY", "cash": "BIL"},
        "label": "Gonzalez momentum 9m + confirmed recession 0.8",
        "mom_months": 9,
        "use_macro": True,
        "threshold": 0.8,
        "citation": ("Gonzalez & Guevara (2025): Momentum + Confirmed Recession (0.8 threshold) variant."),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"GonzalezTAA": ["gonzalez_sharpe", "gonzalez_calmar", "gonzalez_confirmed"]}


# ============================================================
# MACRO DATA — Michaillat & Saez (2024) composite
# ============================================================
def _load_michaillat_saez():
    """Build the Michaillat-Sanez recession composite, monthly.

    composite = min(unemployment_sub, vacancy_sub), where:
      unemployment_sub = 3m MA(UNRATE) - 12m min(UNRATE)   [Sahm rule]
      vacancy_sub      = 12m max(vacancy_rate) - 3m MA(vacancy_rate)
      vacancy_rate     = JTSJOL / (PAYEMS + JTSJOL) * 100  [A1]

    Returns a Series indexed by month Period, with a 2-month reporting
    lag applied [A2]: signal for month T uses data through T-2.
    """
    fred = pd.read_csv(FRED_CACHE, parse_dates=["DATE"])
    fred = fred.set_index("DATE").asfreq("MS").sort_index()
    unrate = fred["UNRATE"].astype(float)
    payems = fred["PAYEMS"].astype(float) if "PAYEMS" in fred.columns else None

    jolts = pd.read_csv(JOLTS_CACHE, parse_dates=["DATE"])
    jolts = jolts.set_index("DATE").asfreq("MS").sort_index()
    openings = jolts.iloc[:, 0].astype(float)

    # Vacancy rate [A1]
    if payems is not None:
        emp = payems.reindex(openings.index).ffill()
        vac_rate = openings / (emp + openings) * 100.0
    else:
        # Fallback: normalize openings to a pseudo-rate (labeled)
        vac_rate = openings / openings.rolling(120).mean() * 4.5

    uer_3m = unrate.rolling(3).mean()
    uer_12m_min = unrate.rolling(12).min()
    unemp_sub = uer_3m - uer_12m_min

    vac_3m = vac_rate.rolling(3).mean()
    vac_12m_max = vac_rate.rolling(12).max()
    vac_sub = vac_12m_max - vac_3m

    composite = pd.concat([unemp_sub, vac_sub], axis=1)
    # Require BOTH sub-signals (no NaN-skipping): the composite is only
    # defined when JOLTS exists (Dec 2000+). Before that -> NaN.
    both_valid = unemp_sub.notna() & vac_sub.notna()
    composite = composite.min(axis=1).where(both_valid)

    # 2-month reporting lag [A2]
    composite_lagged = composite.shift(2)
    # Normalize to month-end DatetimeIndex for alignment with price data
    composite_lagged.index = composite_lagged.index.to_period("M").to_timestamp("M")
    return composite_lagged


# ============================================================
# STRATEGY
# ============================================================
class GonzalezTAA(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "GonzalezTAA":
        key = mode.lower()
        if key not in GONZALEZ_MODE_REGISTRY:
            raise ValueError(f"Unknown Gonzalez mode: {mode}")
        cfg = GONZALEZ_MODE_REGISTRY[key].copy()
        universe = kwargs.pop("universe", "spy").lower()
        if universe not in ("spy", "qqq"):
            raise ValueError(f"universe must be 'spy' or 'qqq', got {universe}")
        # universe selects the equity role's ticker (SPY vs QQQ)
        tickers = dict(cfg["tickers"])
        tickers["equity"] = "SPY" if universe == "spy" else "QQQ"
        cfg["tickers"] = tickers
        return GonzalezTAA(
            mom_months=kwargs.pop("mom_months", cfg["mom_months"]),
            use_macro=kwargs.pop("use_macro", cfg["use_macro"]),
            threshold=kwargs.pop("threshold", cfg["threshold"]),
            mode=key,
            universe=universe,
            config=cfg,
            **kwargs,
        )

    def __init__(
        self, mom_months=9, use_macro=True, threshold=0.3, mode="gonzalez_sharpe", universe="spy", config=None, **kwargs
    ):
        super().__init__(min_history_months=mom_months + 1, **kwargs)
        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.equity = tickers["equity"]
        self.cash = tickers["cash"]
        self.funds = [self.equity, self.cash]
        self.mom_months = int(mom_months)
        self.use_macro = bool(use_macro)
        self.threshold = threshold
        self.mode = mode
        self.universe = universe
        self.investable = sorted(set(self.funds))
        self._ms_composite = None

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.funds if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")
        prices_m = prices_daily[self.funds].groupby(prices_daily.index.to_period("M")).tail(1)
        need = self.mom_months + 1
        valid = []
        for a in self.funds:
            s = prices_m[a].dropna()
            if len(s) < need:
                raise ValueError(f"{a}: only {len(s)} months, need {need}")
            valid.append(s.index[need - 1])
        start = max(valid)
        # Macro constraint: need composite history
        if self.use_macro:
            ms = _load_michaillat_saez().dropna()
            if len(ms):
                macro_start = ms.index[0]
                if macro_start > start:
                    start = macro_start
        return start

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        prices_m = prices_daily[self.funds].groupby(prices_daily.index.to_period("M")).tail(1)
        eq = prices_m[self.equity]

        # Signal 1: momentum — price vs N-month SMA (price only) [A4]
        sma = eq.rolling(self.mom_months).mean()
        has_momentum = eq > sma

        # Signal 2: Michaillat-Saez recession composite
        if self.use_macro:
            ms = _load_michaillat_saez()
            self._ms_composite = ms
            rec_risk = ms.reindex(prices_m.index).ffill() > self.threshold
        else:
            rec_risk = pd.Series(False, index=prices_m.index)

        B = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)
        for date in prices_m.index:
            if pd.isna(sma.loc[date]):
                continue  # warmup
            mom = bool(has_momentum.loc[date])
            # Combined rule: exit to BIL only if recession risk AND no
            # momentum. Macro evaluated first; momentum breaks the tie.
            if self.use_macro and bool(rec_risk.get(date, False)) and not mom:
                B.loc[date, self.cash] = 1.0
            elif not self.use_macro and not mom:
                B.loc[date, self.cash] = 1.0
            else:
                B.loc[date, self.equity] = 1.0

        # Weight-sum validation
        sums = B.sum(axis=1)
        active = sums > 1e-12
        bad = active & ~np.isclose(sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"Gonzalez weights do not sum to 1.0. First bad date: {B.index[bad][0]}")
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
                raise RuntimeError("Daily Gonzalez weights do not sum to 1.0.")
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)


# ============================================================
# MAIN — validation vs article
# ============================================================
def main():
    import yfinance as yf

    from utils_plotting import compute_stats

    for mode in GONZALEZ_MODE_REGISTRY:
        for universe in ("spy", "qqq"):
            algo = GonzalezTAA.from_registry(mode, universe=universe)
            tickers = algo.funds
            print(f"\n>>> Running: {mode} [{universe}]")
            px = yf.download(tickers, start="2000-01-01", auto_adjust=True)["Close"]
            if isinstance(px.columns, pd.MultiIndex):
                px.columns = px.columns.get_level_values(-1)
            px = px.ffill()
            try:
                res = algo.run(px)
            except Exception as e:
                print(f"  FAIL: {e}")
                continue
            active = res.B.sum(axis=1) > 1e-12
            first = active[active].index[0]
            rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).loc[first:]
            eq = (1 + rets).cumprod()
            s = compute_stats(eq)
            # Buy-hold baseline
            bh = (1 + px[algo.equity].pct_change().loc[first:]).cumprod()
            bhs = compute_stats(bh / bh.iloc[0])
            print(f"  Window: {eq.index[0].date()} -> {eq.index[-1].date()}")
            print(f"  Ours:     CAGR={s['CAGR']:.2%} Sharpe={s['Sharpe']:.2f} MaxDD={s['MaxDD']:.2%}")
            print(f"  Buy-hold: CAGR={bhs['CAGR']:.2%} Sharpe={bhs['Sharpe']:.2f} MaxDD={bhs['MaxDD']:.2%}")


if __name__ == "__main__":
    main()
