#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: de Longis & Ellis (2023), macro regime tactical asset allocation
  - URL: n/a
  - Status: labeled reconstruction (the regime-classification rule is
    [OUR SPEC], not the paper's — the paper's exact rule/mapping are
    practitioner-described, not published as code; status corrected Oct 12
    2026)
  - What we implemented: Macro-regime TAA per de Longis & Ellis; T-bill variant routes defensive to BIL in rate-shock regimes.
  - Our deviations: T-bill variant is our adaptation (2022 guard).
  - Validation: T-bill variant: MaxDD -29.05%→-19.43%, Sharpe 0.99→1.09, costs 0.55pp CAGR
  - 2026-10-13 audit fix (MINOR): removed the inner .shift(1) from
    run_daily_direct's B_d construction — combined with the library
    runner's own shift(1) it double-lagged every signal by one extra
    trading day. B_d is now Convention-A signal-date weights.
    Re-validate before quoting the figures above.

de Longis & Ellis (2023) — MACRO REGIME TACTICAL ASSET ALLOCATION
------------------------------------------------------------------
de Longis, D. & Ellis, C. (2023), "Tactical Asset Allocation, Risk Premia,
and the Business Cycle: A Macro Regime Approach," Journal of Portfolio
Management 49(4).

PAPER CONCEPT (our reading):
  Classify the macro environment into 4 business-cycle regimes — recovery,
  expansion, slowdown, contraction — from leading economic indicators and
  global risk appetite, then tilt across the equity / term / credit premia
  per regime (overweight equity risk in recovery, duration in contraction,
  etc.). Long-only multi-asset version. The paper reports information
  ratios of 0.70-0.80 after transaction costs.

WHAT IS OURS vs THE PAPER:
  The paper's exact regime-classification rule and regime-to-allocation
  mapping are practitioner-described, not published as code. EVERYTHING
  below marked [OUR SPEC] is our explicit, auditable specification of
  their 4-regime concept — not the authors' published rule:
  - [OUR SPEC] Regime signals: INDPRO 3m change as the PMI proxy
    (FRED NAPM not downloadable in this environment), UNRATE 3m change,
    GS10-TB3MS 3m change (curve), BAA-GS10 6m change + level vs 36m
    median (credit spread; BAA used instead of HY OAS because the HY
    series only has ~3y of history).
  - [OUR SPEC] All numeric thresholds (0.5%, 0.10pp, 0.75pp, etc.).
  - [OUR SPEC] Priority order contraction > slowdown > recovery >
    expansion, and the exact regime -> allocation tilt table.
  - [OUR SPEC] Expansion months where SPY 63d realized vol exceeds its
    252d median are downgraded to the slowdown tilt (the paper's
    "low vol" qualifier for expansion).

DATA & NO-LOOKAHEAD:
  - Macro: ./data/fred_cache.csv (local FRED cache; no live download).
  - All monthly FRED series are lagged ONE month (reporting lag): the
    signal applied at end of month T uses macro data for month T-1,
    because UNRATE/INDPRO for month T are published in month T+1.
  - Vol signals use daily closes through month-end T (known at the close).
  - Month-end signals apply to the NEXT month (shift(1) in
    run_daily_direct), same convention as the rest of the library.

CITATIONS:
  - de Longis & Ellis (2023), JPM 49(4).
  - Paper result: IR 0.70-0.80 after costs (regime-tilted multi-asset).

MODES:
  delongis_regime: the 4-regime tilt model described above.

ALGORITHM INTUITION:
  Bets that the macroeconomic regime (growth × inflation, Fed policy stance) determines which assets outperform, and that positioning for the current regime beats static allocation. Different assets win in different macro environments.

WHEN IT WORKS:
  Clear macro regimes — disinflationary growth (stocks), stagflation (commodities/gold), deflationary busts (bonds). 2021-2022 inflation regime rewarded macro-aware rotation.

WHEN IT DOESN'T:
  Regime identification is hard in real time — data lags, revisions, and false signals. Transitional periods where the regime is ambiguous cause whipsaws. Many macro-regime models are reconstructions with lookahead risk in the regime dating.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: the regime-classification rule and
    regime-to-allocation mapping are [OUR SPEC] — the paper's exact rule is
    practitioner-described, not published as code (see "WHAT IS OURS vs
    THE PAPER" above). Replication status: labeled reconstruction.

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

import os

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
    "yahoo": ["AGG", "BIL", "IEF", "SPY", "TLT"],
    "fmp": [],
    "fred": ["BAA", "GS10", "INDPRO", "TB3MS", "UNRATE"],
    "parquet": [],
    "csv": ["fred_cache.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
FRED_CACHE = ensure_cache("fred_cache.csv")

_MACRO_CACHE = None


# ============================================================
# MODE REGISTRY
# ============================================================
DELONGIS_MODE_REGISTRY = {
    "delongis_regime": {
        "tickers": {
            "equity": "SPY",  # equity leg
            "bond": "IEF",  # intermediate Treasury leg
            "bond_long": "TLT",  # long Treasury leg
            "cash": "BIL",  # T-bill cash leg
        },
        "label": "De Longis & Ellis macro-regime TAA (4-regime tilt)",
        "universe": ["SPY", "IEF", "TLT", "BIL"],
        # [OUR SPEC] regime -> allocation tilt table (role-keyed)
        "tilts": {
            "recovery": {"equity": 0.80, "bond": 0.20, "bond_long": 0.00, "cash": 0.00},
            "expansion": {"equity": 0.60, "bond": 0.40, "bond_long": 0.00, "cash": 0.00},
            "slowdown": {"equity": 0.20, "bond": 0.50, "bond_long": 0.30, "cash": 0.00},
            "contraction": {"equity": 0.10, "bond": 0.00, "bond_long": 0.40, "cash": 0.50},
        },
        "citation": (
            "de Longis & Ellis (2023), JPM 49(4): 4 macro regimes "
            "(recovery/expansion/slowdown/contraction) with "
            "regime-dependent tilts across equity/term/credit premia. "
            "Thresholds, PMI proxy (INDPRO), spread proxy (BAA-GS10), "
            "and the tilt table are OUR specification of their concept."
        ),
    },
    "delongis_regime_tbills": {
        "tickers": {
            "equity": "SPY",
            "bond": "IEF",
            "bond_long": "TLT",
            "cash": "BIL",
        },
        "label": "De Longis & Ellis macro-regime TAA (T-bill defensive variant)",
        "universe": ["SPY", "IEF", "TLT", "BIL"],
        # [OUR SPEC] T-bill variant: slowdown/contraction route duration
        # to BIL instead of IEF/TLT (2022 guard: bonds can crash with stocks)
        "tilts": {
            "recovery": {"equity": 0.80, "bond": 0.20, "bond_long": 0.00, "cash": 0.00},
            "expansion": {"equity": 0.60, "bond": 0.40, "bond_long": 0.00, "cash": 0.00},
            "slowdown": {"equity": 0.20, "bond": 0.20, "bond_long": 0.10, "cash": 0.50},
            "contraction": {"equity": 0.10, "bond": 0.00, "bond_long": 0.20, "cash": 0.70},
        },
        "citation": (
            "de Longis & Ellis (2023), JPM 49(4). T-bill variant is OUR "
            "adaptation: routes defensive duration to 3m T-bills after "
            "the 2022 episode where bonds crashed with stocks."
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"DeLongisRegime": ["delongis_regime", "delongis_regime_tbills"]}


# ============================================================
# MACRO DATA
# ============================================================
def _load_macro():
    """Load monthly FRED series and build lagged regime signals.

    Returns a DataFrame indexed by month Period with one-month
    reporting-lagged signals (signal at month T uses data for T-1).
    """
    global _MACRO_CACHE
    if _MACRO_CACHE is not None:
        return _MACRO_CACHE

    if not os.path.exists(FRED_CACHE):
        raise FileNotFoundError(f"DeLongisRegime requires the FRED cache at {FRED_CACHE}")
    c = pd.read_csv(FRED_CACHE, index_col=0, parse_dates=True)
    need = ["INDPRO", "UNRATE", "GS10", "TB3MS", "BAA"]
    missing = [s for s in need if s not in c.columns]
    if missing:
        raise ValueError(f"FRED cache missing series: {missing}")

    m = pd.DataFrame(index=c.index)
    m["indpro"] = c["INDPRO"].ffill()
    m["unrate"] = c["UNRATE"].ffill()
    m["curve"] = c["GS10"].ffill() - c["TB3MS"].ffill()  # 10Y-3M, pp
    m["spread"] = c["BAA"].ffill() - c["GS10"].ffill()  # BAA credit spread, pp
    m.index = m.index.to_period("M")
    m = m[~m.index.duplicated(keep="last")].sort_index()

    sig = pd.DataFrame(index=m.index)
    sig["mfg_3m"] = m["indpro"].pct_change(3)  # PMI proxy: rising/falling
    sig["uer_3m"] = m["unrate"].diff(3)  # pp change; <0 = improving
    sig["curve_3m"] = m["curve"].diff(3)  # pp change; >0 = steepening
    sig["spread_6m"] = m["spread"].diff(6)  # pp change; >0 = widening
    sig["spread_wide"] = (
        m["spread"] > m["spread"].rolling(36).median() + 0.75  # [OUR SPEC]
    )
    # One-month reporting lag: FRED month-T values publish in month T+1.
    sig = sig.shift(1)

    _MACRO_CACHE = sig
    return sig


# ============================================================
# DE LONGIS & ELLIS REGIME TAA
# ============================================================
class DeLongisRegime(Algo):
    PRICE_TYPE = "absolute"

    # [OUR SPEC] regime rule table (priority order matters)
    REGIME_ORDER = ["contraction", "slowdown", "recovery", "expansion"]

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "DeLongisRegime":
        key = mode.lower()
        if key not in DELONGIS_MODE_REGISTRY:
            raise ValueError(f"Unknown DeLongis regime mode: {mode}")
        cfg = DELONGIS_MODE_REGISTRY[key].copy()
        return DeLongisRegime(
            funds=list(cfg["universe"]),
            mode=key,
            config=cfg,
            **cfg,
            **kwargs,
        )

    def __init__(self, funds, tilts=None, mode="delongis_regime", config=None, **kwargs):
        super().__init__(min_history_months=37, **kwargs)
        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.equity = tickers["equity"]
        self.funds = list(funds)
        # tilts are role-keyed; resolve to tickers
        self.tilts = {r: {tickers[role]: w for role, w in t.items()} for r, t in (tilts or {}).items()}
        self.mode = mode
        self.investable = sorted(set(self.funds))
        self._regime_series = None

    # --------------------------------------------------------
    # REGIME CLASSIFICATION  ([OUR SPEC] rule table)
    # --------------------------------------------------------
    def _compute_regime(self, prices_daily: pd.DataFrame) -> pd.Series:
        """Month-end regime labels, indexed by month Period."""
        sig = _load_macro()

        # Equity realized vol from daily prices (known at month-end close)
        spy = prices_daily[self.equity].pct_change()
        vol = spy.rolling(63).std() * np.sqrt(252)
        vol_med = vol.rolling(252).median()
        vol_m = vol.dropna(how="all").groupby(vol.dropna(how="all").index.to_period("M")).tail(1)
        vol_med_m = vol_med.dropna(how="all").groupby(vol_med.dropna(how="all").index.to_period("M")).tail(1)
        high_vol = pd.Series(False, index=vol_m.index)
        ok = vol_m.notna() & vol_med_m.notna()
        high_vol.loc[ok] = vol_m.loc[ok] > vol_med_m.loc[ok]
        high_vol.index = high_vol.index.to_period("M")

        periods = sig.index.union(high_vol.index).sort_values()
        regime = pd.Series(pd.NA, index=periods, dtype="object")

        for p in periods:
            if p not in sig.index or sig.loc[p].isna().any():
                continue
            s = sig.loc[p]
            hv = bool(high_vol.get(p, False))

            # Priority: contraction > slowdown > recovery > expansion
            if s["spread_wide"] and s["spread_6m"] > 0 and s["mfg_3m"] < 0:
                regime[p] = "contraction"
            elif (s["mfg_3m"] < -0.005 and s["spread_6m"] > 0.10) or (
                hv and not (s["mfg_3m"] > 0.005 and s["uer_3m"] < -0.05 and s["curve_3m"] > 0.10)
            ):
                # Falling manufacturing + widening spreads, or an
                # expansion that fails the paper's "low vol" qualifier.
                regime[p] = "slowdown"
            elif s["mfg_3m"] > 0.005 and s["uer_3m"] < -0.05 and s["curve_3m"] > 0.10:
                regime[p] = "recovery"
            else:
                regime[p] = "expansion"

        self._regime_series = regime
        return regime

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.funds if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")

        prices_m = prices_daily[self.funds].groupby(prices_daily.index.to_period("M")).tail(1)

        need = 13  # price history for vol signals
        price_starts = []
        for asset in self.funds:
            s = prices_m[asset].dropna()
            if len(s) < need:
                raise ValueError(f"{asset} has only {len(s)} monthly observations; at least {need} required.")
            price_starts.append(s.index[need - 1])
        price_start = max(price_starts)

        regime = self._compute_regime(prices_daily)
        macro_start = None
        for d in prices_m.index:
            r = regime.get(d.to_period("M"), pd.NA)
            if pd.notna(r):
                macro_start = d
                break
        if macro_start is None:
            raise ValueError("No month with a valid macro regime found.")

        return max(price_start, macro_start)

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        prices_m = prices_daily[self.funds].groupby(prices_daily.index.to_period("M")).tail(1)
        regime = self._compute_regime(prices_daily)

        B = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)

        for date in prices_m.index:
            r = regime.get(date.to_period("M"), pd.NA)
            row = pd.Series(0.0, index=self.investable)
            if pd.isna(r):
                continue  # warmup: no position
            tilt = self.tilts[r]
            for t, w in tilt.items():
                row[t] = w
            B.loc[date] = row

        weight_sums = B.sum(axis=1)
        nonzero = weight_sums > 1e-12
        bad = nonzero & ~np.isclose(weight_sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"Monthly DeLongis weights do not sum to 1.0. First bad date: {B.index[bad][0]}")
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

        px = prices_daily[self.investable].loc[start_date:].sort_index()
        X_d = px.pct_change().add(1.0).fillna(1.0)

        combined_index = monthly_weights.index.union(px.index).sort_values()
        # Convention A: B_d[t] = weights decided at close t; the
        # runner's B.shift(1) applies the one-day execution lag. (The
        # pre-2026-10-13 inner .shift(1) double-lagged signals to t+2
        # in the runner.)
        B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)
        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(f"Daily DeLongis weights do not sum to 1.0. First bad date: {bad_dates[0]}")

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

    for mode in DELONGIS_MODE_REGISTRY:
        cfg = DELONGIS_MODE_REGISTRY[mode]
        algo = DeLongisRegime.from_registry(mode)
        universe = algo.funds + ["AGG"]  # AGG for the 60/40 benchmark

        print(f"\n>>> Running: {mode}")
        prices = yf.download(universe, start="2005-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        res = algo.run(prices[algo.funds])

        active = res.B.sum(axis=1) > 1e-12
        first_active = active[active].index[0]
        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).loc[first_active:]
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)

        # 60/40 benchmark (monthly-rebalanced equity/AGG) for IR
        px = prices.loc[first_active:].sort_index()
        px_m = px.dropna(how="all").groupby(px.dropna(how="all").index.to_period("M")).tail(1)
        r_m = px_m.pct_change()
        bench_m = 0.6 * r_m[cfg["tickers"]["equity"]] + 0.4 * r_m["AGG"]
        bench_m.index = bench_m.index.to_period("M")
        strat_m = rets.groupby(rets.index.to_period("M")).apply(lambda x: (1 + x).prod() - 1)
        common = strat_m.index.intersection(bench_m.index)
        excess = (strat_m.loc[common] - bench_m.loc[common]).dropna()
        te = excess.std() * np.sqrt(12)
        ir = (excess.mean() * 12) / te if te > 0 else np.nan

        print(
            f"Window: {equity.index[0].date()} -> {equity.index[-1].date()} | "
            f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
            f"MaxDD: {stats['MaxDD']:.2%} | IR vs 60/40: {ir:.2f}"
        )
        if algo._regime_series is not None:
            freq = algo._regime_series.dropna().value_counts(normalize=True)
            print("Regime frequency: " + ", ".join(f"{k} {v:.1%}" for k, v in freq.items()))


if __name__ == "__main__":
    main()
