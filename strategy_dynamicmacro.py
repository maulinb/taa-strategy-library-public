#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Bill Sadek / BestFolio (2026), "Dynamic Macro Allocation (BestFolio card — rules NOT public)"
  - URL: https://bestfolio.app/strategies/dynamic-macro-allocation
  - Status: labeled reconstruction
  - What we implemented: RECONSTRUCTION: 4 macro regimes (growth × inflation) over SPY/TLT/GLD/DBC/SHY; month-end signals.
  - Our deviations: Rules not public — the entire rule set is a generic macro-regime reconstruction. DO NOT attribute to Sadek.
  - Validation: RECONSTRUCTION ONLY — Sadek's rules not public; ours −2.37% Sep/−1.73% YTD vs scoreboard +3.3%/+16.8%. DO NOT attribute these numbers to Sadek.
  - _ext mode (Nov 25, 2026; low-drawdown audit §3): dynamicmacro_reconstruction_ext —
    same rules; DBC leg chain-linked from PCRIX (PIMCO CommodityRealReturn,
    2002-07-01) at DBC's first valid date 2006-02-06 (PROXY, different
    index: PCRIX tracks the Bloomberg Commodity index vs DBC's DBIQ
    Optimum Yield index — never called a splice). Measured overlap cost
    PCRIX vs DBC −0.53pp/yr (2006–2026, audit §3.2; tracking error
    10.3%/yr). Earliest start 2005-09-02 (GLD 2004-11-18 + 200d SMA) per
    the audit estimate; trial track starts 2005-08-24 (the runner's
    ffill'd panel counts holiday rows toward the 200-day warmup, so the
    track starts 9 days before the raw-CSV estimate). Trial (Nov 25,
    2026): full window 2005-08-24→2026-11-23, 8.55%/0.84/−20.80%/−16.87%
    (CAGR/Sharpe/MaxDD-d/MaxDD-m). KNOWN DISCREPANCY: overlap-window
    dCAGR +0.0250pp (orig 7.73% vs _ext 7.76%), 13 divergent days, first
    2006-11-13. Mechanism (verified): the 200d SMA / 60d gauge windows
    reach into the pre-seam PCRIX leg, so the Sep–Oct 2006 regime calls
    differ — original (False,False) 60% TLT/40% SHY (its SPY history
    starts Feb 2006, SMA not yet valid), _ext (True,False) 60% SPY/40%
    TLT; Nov 2006 onward both 60% SPY/40% TLT. The _ext's Sep–Oct 2006
    calls are the honest longer-history calls; resetting them would
    falsify the _ext. The extension keeps the do-not-attribute label:
    nothing is attributed to Sadek.

Created on Fri Oct  9 2026

@author: maulin

DYNAMIC MACRO ALLOCATION — BestFolio TAA Scoreboard September 2026 batch
--------------------------------------------------------------------------
Bill Sadek (BestFolio adaptation).

*** RULES NOT PUBLIC — RECONSTRUCTION, NOT SADEK'S STRATEGY ***
The BestFolio strategy card's methodology section is not publicly
accessible (verified Oct 9 2026: card page is JS-gated; no blog post,
paper, or third-party source documents the rule set). Everything below
is a best-effort RECONSTRUCTION of a generic "dynamic macro allocation"
archetype. DO NOT treat backtests of this file as Sadek's strategy.
The only verified facts: it is a BestFolio adaptation by Bill Sadek, it
is tactical with an exit to cash/bonds when trends turn, and the Sep
2026 scoreboard prints +3.3% month / +16.8% YTD / +23.4% 1Y.

RECONSTRUCTION (every line an ASSUMPTION):
  Monthly macro-regime rotation over SPY / TLT / GLD / DBC / SHY.
  Regime inputs (borrowed macro pair, documented):
    g = 1 if SPY close > its 200-day SMA (growth on), else 0.
    i = 1 if inflation gauge > 2.0% AND rising vs 60 trading days ago
        (inflation on), else 0. Gauge = FRED T5YIE from 2003, CPI YoY
        before 2003 (same construction as Inflation Compass).
  Regime allocations:
    (g=1, i=1) reflation      -> 40% SPY / 30% DBC / 30% GLD
    (g=1, i=0) goldilocks     -> 60% SPY / 40% TLT
    (g=0, i=1) stagflation    -> 30% GLD / 30% DBC / 40% SHY
    (g=0, i=0) deflation scare-> 60% TLT / 40% SHY
  Decided at month-end, held the next month.

CITATIONS:
  - BestFolio strategy card (methodology NOT public):
    https://bestfolio.app/strategies/dynamic-macro-allocation
  - Batch post: https://bestfolio.app/blog/taa-scoreboard-2026-09

NOTES:
  - Monthly signals on month-end closes; positions applied to the NEXT month
    (no lookahead).

ALGORITHM INTUITION:
  Bets that the macroeconomic regime (growth × inflation, Fed policy stance) determines which assets outperform, and that positioning for the current regime beats static allocation. Different assets win in different macro environments.

WHEN IT WORKS:
  Clear macro regimes — disinflationary growth (stocks), stagflation (commodities/gold), deflationary busts (bonds). 2021-2022 inflation regime rewarded macro-aware rotation. Validated: RECONSTRUCTION ONLY — Sadek's rules not public; ours −2.37% Sep/−1.73% YTD vs scoreboard +3.3%/+16.8%. DO NOT attribute these numbers to Sadek.

WHEN IT DOESN'T:
  Regime identification is hard in real time — data lags, revisions, and false signals. Transitional periods where the regime is ambiguous cause whipsaws. Many macro-regime models are reconstructions with lookahead risk in the regime dating.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: Rules not public — the entire rule set is a generic macro-regime reconstruction. DO NOT attribute to Sadek. Replication status: assumed.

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
from taa_common.ext_splice import scope_like_runner, splice_and_scope

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["DBC", "GLD", "PCRIX", "SHY", "SPY", "TLT"],
    "fmp": [],
    "fred": ["CPIAUCSL", "T5YIE"],
    "parquet": [],
    "csv": [],
}

# ============================================================
# DYNAMIC MACRO MODE REGISTRY
# ============================================================
DYNAMICMACRO_MODE_REGISTRY = {
    "dynamicmacro_reconstruction": {
        "label": "Dynamic Macro Allocation (RECONSTRUCTION — rules not public)",
        "tickers": {
            "growth": "SPY",  # growth axis: 200d SMA signal
            "equity": "SPY",  # equity sleeve in the regime table
            "commodity": "DBC",  # commodities sleeve
            "gold": "GLD",  # gold sleeve
            "bond_long": "TLT",  # long Treasury sleeve
            "bond_short": "SHY",  # short Treasury sleeve
        },
        "growth_sma_days": 200,
        "level_threshold": 2.0,
        "momentum_days": 60,
        # (growth_up, inflation_on) -> holdings. ALL ASSUMED. Role-keyed;
        # resolved to tickers in __init__.
        "positions": {
            (True, True): {"equity": 0.40, "commodity": 0.30, "gold": 0.30},
            (True, False): {"equity": 0.60, "bond_long": 0.40},
            (False, True): {"gold": 0.30, "commodity": 0.30, "bond_short": 0.40},
            (False, False): {"bond_long": 0.60, "bond_short": 0.40},
        },
        "citation": (
            "RECONSTRUCTION ONLY — Bill Sadek's actual rules are not "
            "public. Generic macro-regime rotation; do not attribute "
            "results to Sadek."
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"DynamicMacroAllocation": ["dynamicmacro_reconstruction", "dynamicmacro_reconstruction_ext"]}


# --- Low-drawdown extension (Nov 25, 2026; audit §3) ---
# dynamicmacro_reconstruction_ext: same rules; the DBC leg is chain-linked
# from PCRIX at 2006-02-06 (PROXY, different index). Overlap window
# reproduces the original to the digit. Earliest honest start 2005-09-02.
# Keeps the do-not-attribute label: nothing is attributed to Sadek.
_DYNAMICMACRO_EXT = dict(DYNAMICMACRO_MODE_REGISTRY["dynamicmacro_reconstruction"])
_DYNAMICMACRO_EXT["label"] = "Dynamic Macro Allocation (RECONSTRUCTION — rules not public) [extended: DBC<-PCRIX proxy]"
_DYNAMICMACRO_EXT["_ext_splice"] = {"DBC": "PCRIX"}
DYNAMICMACRO_MODE_REGISTRY["dynamicmacro_reconstruction_ext"] = _DYNAMICMACRO_EXT
del _DYNAMICMACRO_EXT


def _fred_series(series_id, start=None, end=None):
    """FRED series via pandas_datareader; in offline/snapshot mode
    (TAA_OFFLINE / TAA_DATA_DIR) read the local caches instead
    (FX-T5YIE-01): T5YIE from data/fred_t5yie.csv (daily), anything else
    from data/fred_cache.csv. Live behaviour is unchanged."""
    import taa_testdata

    if taa_testdata.offline():
        if series_id == "T5YIE":
            s = pd.read_csv("data/fred_t5yie.csv", index_col=0, parse_dates=True).iloc[:, 0]
        else:
            s = pd.read_csv("data/fred_cache.csv", index_col=0, parse_dates=True)[series_id]
        s = pd.to_numeric(s, errors="coerce").dropna()
        s.index = pd.to_datetime(s.index)
        if start is not None:
            s = s[s.index >= pd.Timestamp(start)]
        if end is not None:
            s = s[s.index <= pd.Timestamp(end)]
        return s.rename(series_id)
    from pandas_datareader import data as pdr

    return pdr.DataReader(series_id, "fred", start=start, end=end)[series_id]


# ============================================================
# DYNAMIC MACRO ALLOCATION (RECONSTRUCTION)
# ============================================================
class DynamicMacroAllocation(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "DynamicMacroAllocation":
        key = mode.lower()

        if key not in DYNAMICMACRO_MODE_REGISTRY:
            raise ValueError(f"Unknown Dynamic Macro registry mode: {mode}")

        cfg = DYNAMICMACRO_MODE_REGISTRY[key].copy()

        return DynamicMacroAllocation(
            mode=key,
            config=cfg,
            **cfg,
            **kwargs,
        )

    def __init__(
        self,
        growth_sma_days=200,
        level_threshold=2.0,
        momentum_days=60,
        inflation_gauge=None,
        mode="dynamicmacro_reconstruction",
        config=None,
        **kwargs,
    ):
        # _ext chain-link map (None for originals): {"real": "proxy"}.
        # Popped before super().__init__ so it never lands in self.kwargs
        # (from_registry passes the whole registry cfg as **cfg).
        self._ext_splice_map = kwargs.pop("_ext_splice", None)
        super().__init__(min_history_months=12, **kwargs)

        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.growth_ticker = tickers["growth"]
        # positions are role-keyed weights; resolve to tickers.
        self.positions = {
            k: {tickers[role]: w for role, w in pos.items()} for k, pos in kwargs.pop("positions", {}).items()
        }
        self.growth_sma_days = int(growth_sma_days)
        self.level_threshold = float(level_threshold)
        self.momentum_days = int(momentum_days)
        self.inflation_gauge = inflation_gauge
        self.mode = mode

        self.investable = sorted({t for pos in self.positions.values() for t in pos} | {self.growth_ticker})
        self._start_date = None

    def prepare_panel(self, panel: pd.DataFrame) -> pd.DataFrame:
        """Panel contract (Nov 25, 2026): _ext modes chain-link the DBC leg
        from PCRIX, then restrict to the investable set and trim to the
        common valid period (run() blanket-strips, so the panel must be
        column-scoped or the module trim re-binds the mode). Originals keep
        the runner's exact panel: rows trimmed on the investable set, all
        columns kept (instance-tickers scoping, no column scope)."""
        ext = getattr(self, "_ext_splice_map", None)
        if ext:
            return splice_and_scope(panel, ext, self.investable)
        return scope_like_runner(panel, self.investable, column_scope=False)

    # --------------------------------------------------------
    # INFLATION GAUGE (same construction as Inflation Compass)
    # --------------------------------------------------------
    @staticmethod
    def fetch_inflation_gauge(start="1998-01-01", end=None) -> pd.Series:
        t5yie = _fred_series("T5YIE", start=start, end=end)
        t5yie.index = pd.to_datetime(t5yie.index)

        cpi = _fred_series("CPIAUCSL", start="1995-01-01", end=end)
        cpi.index = pd.to_datetime(cpi.index)
        cpi_yoy = cpi / cpi.shift(12) * 100 - 100

        daily_idx = pd.date_range(start, end or pd.Timestamp.today(), freq="B")
        gauge = pd.Series(np.nan, index=daily_idx)
        gauge.loc[:] = cpi_yoy.reindex(daily_idx, method="ffill")
        t5 = t5yie.reindex(daily_idx)
        use_t5 = t5.index >= pd.Timestamp("2003-01-01")
        gauge.loc[use_t5] = t5.loc[use_t5]
        return gauge.dropna()

    def _get_gauge(self, prices_daily: pd.DataFrame) -> pd.Series:
        if self.inflation_gauge is not None:
            return self.inflation_gauge
        start = prices_daily.index[0] - pd.Timedelta(days=400)
        return self.fetch_inflation_gauge(
            start=start.strftime("%Y-%m-%d"),
            end=prices_daily.index[-1].strftime("%Y-%m-%d"),
        )

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.investable if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")

        gauge = self._get_gauge(prices_daily)

        firsts = []
        for a in self.investable:
            s = prices_daily[a].dropna()
            firsts.append(s.index[max(0, self.growth_sma_days - 1)])
        firsts.append(gauge.dropna().index[min(len(gauge.dropna()) - 1, self.momentum_days)])
        return max(firsts)

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        gauge = self._get_gauge(prices_daily)

        growth_px = prices_daily[self.growth_ticker]
        sma = growth_px.rolling(self.growth_sma_days).mean()
        growth_up = growth_px > sma

        level = gauge > self.level_threshold
        rising = gauge > gauge.shift(self.momentum_days)

        sig = pd.DataFrame({"growth_up": growth_up, "infl_on": level & rising}).dropna()
        month_ends = (
            sig[sig.notna().any(axis=1)].groupby(sig[sig.notna().any(axis=1)].index.to_period("M")).tail(1).index
        )
        sig_m = sig.loc[month_ends]

        holdings = sorted({t for pos in self.positions.values() for t in pos})
        B = pd.DataFrame(0.0, index=sig_m.index, columns=holdings)

        for date in sig_m.index:
            g = bool(sig_m.loc[date, "growth_up"])
            i = bool(sig_m.loc[date, "infl_on"])
            pos = self.positions[(g, i)]
            row = pd.Series(0.0, index=holdings)
            for t, w in pos.items():
                row[t] = w
            B.loc[date] = row

        weight_sums = B.sum(axis=1)
        bad = ~np.isclose(weight_sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"Monthly Dynamic Macro weights do not sum to 1.0. First bad date: {B.index[bad][0]}")

        return B

    # --------------------------------------------------------
    # DAILY EXECUTION
    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily: pd.DataFrame, initial_wealth: float = 1.0) -> AlgoResult:

        monthly_weights = self._compute_monthly_weights(prices_daily)

        start_date = self.compute_valid_start_date(prices_daily)
        self._start_date = start_date

        holdings = list(monthly_weights.columns)
        px = prices_daily[holdings].loc[start_date:].sort_index()
        X_d = px.pct_change().add(1.0).fillna(1.0)

        combined_index = monthly_weights.index.union(px.index).sort_values()

        B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)

        B_d = B_d.fillna(0.0).reindex(columns=holdings)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(f"Daily Dynamic Macro weights do not sum to 1.0. First bad date: {bad_dates[0]}")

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

    print("NOTE: reconstruction only — Sadek's actual rules are not public.")
    for mode in ["dynamicmacro_reconstruction"]:
        cfg = DYNAMICMACRO_MODE_REGISTRY[mode]
        tickers = sorted(set(cfg["tickers"].values()))

        print(f"\n>>> Running: {mode}")
        prices = yf.download(tickers, start="2004-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        gauge = DynamicMacroAllocation.fetch_inflation_gauge(start="2004-01-01")
        algo = DynamicMacroAllocation.from_registry(mode, inflation_gauge=gauge)
        res = algo.run(prices)

        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        print(f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | MaxDD: {stats['MaxDD']:.2%}")


if __name__ == "__main__":
    main()
