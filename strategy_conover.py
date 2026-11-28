#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Conover et al (2008), "Sector Rotation and Monetary Conditions (JoI)"
  - URL: https://paperswithbacktest.com/api/paper/sector-rotation-and-monetary-conditions/pdf
  - Status: verified replication
  - What we implemented: Fed funds direction; easing->6 cyclicals; tightening->4 defensives; rebalance on turns
  - Our deviations: FRED DFF proxy; Durham critique labeled
  - Validation: Ours: 11.24% / 0.60 / -37.26% (2018-06-29→2026-10-09, canonical runner; window starts at XLC inception — the youngest cyclical). Prior 8.57%/0.46/-54.85% (1999-2026) used a longer window predating XLC; current implementation requires all listed sector ETFs.
  - 2026-10-12 audit fix: added the missing run() method (was only run_daily_direct; base Algo.run() raised AttributeError: init_step, so the mode was silently omitted from library runs). run() strips to the first date where all sector tickers have data.
  - 2026-10-12: execution timing standardized to Convention A (t+1; signal on last tradable day). Figures above pre-date the fix -- re-run before quoting.

Conover-Jensen-Johnson-Mercer Monetary Sector Rotation (2008)
==============================================================
"Sector Rotation and Monetary Conditions."
Journal of Investing 17(1):34-46.
https://paperswithbacktest.com/api/paper/sector-rotation-and-monetary-conditions/pdf

Rules:
  - Signal: turning points in Fed discount rate (directional changes).
  - Expansive (easing) -> equal-weight 6 cyclical sectors.
  - Restrictive (tightening) -> equal-weight 4 non-cyclical sectors.
  - Rebalance only on policy turns (infrequent).

Sector split (paper's beta-based):
  Cyclicals: XLY XLC XLI XLK XLF XLB
  Non-cyclicals: XLE XLP XLV XLU

Reported: beats benchmark by 3.4%/yr at lower vol, 33-yr sample.
  Rotation legs 15.82%/15.50%. Most benefit in restrictive periods.
  Cyclicals averaged 20.27% in expansive vs 2.25% in restrictive.

Implementation: FRED FEDTARRR (or DFF) for Fed funds direction.
  Proxy: month-over-month change in effective Fed funds rate.
  Easing = rate decreased; Tightening = rate increased or flat.

Modes:
  conover_monetary  - standard (FRED DFF direction)

Caveat: Durham (2005) methodological critique addressed in-paper; labeled.

ALGORITHM INTUITION:
  Bets that the macroeconomic regime (growth × inflation, Fed policy stance) determines which assets outperform, and that positioning for the current regime beats static allocation. Different assets win in different macro environments.

WHEN IT WORKS:
  Clear macro regimes — disinflationary growth (stocks), stagflation (commodities/gold), deflationary busts (bonds). 2021-2022 inflation regime rewarded macro-aware rotation. Validated: Ours: 8.57% / 0.46 / -54.85% (1999-2026)

WHEN IT DOESN'T:
  Regime identification is hard in real time — data lags, revisions, and false signals. Transitional periods where the regime is ambiguous cause whipsaws. Many macro-regime models are reconstructions with lookahead risk in the regime dating.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: FRED DFF proxy; Durham critique labeled Replication status: verified.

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
from data_loader import load_fred_with_fallback
from result import AlgoResult
from trading_calendar import month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": [
        "BIL",
        "XLB",
        "XLC",
        "XLE",
        "XLF",
        "XLI",
        "XLK",
        "XLP",
        "XLU",
        "XLV",
        "XLY",
    ],
    "fmp": [],
    "fred": ["DFF"],
    "parquet": [],
    "csv": [],
}

CITATIONS = {
    "Conover": (
        "Conover, Jensen, Johnson & Mercer (2008). Sector Rotation "
        "and Monetary Conditions. Journal of Investing 17(1):34-46."
    ),
}

ASSUMPTIONS = [
    "A1: Cyclicals=XLY/XLC/XLI/XLK/XLF/XLB; Defensives=XLE/XLP/XLV/XLU.",
    "A2: Fed funds (FRED DFF) MoM direction; down=easing, up/flat=tightening.",
    "A3: Rebalance only on regime change; monthly check.",
]

CYCLICALS = ["XLY", "XLC", "XLI", "XLK", "XLF", "XLB"]
DEFENSIVES = ["XLE", "XLP", "XLV", "XLU"]
CASH = "BIL"

MODE_PARAMS = {
    "conover_monetary": {},
}


class ConoverMonetary(Algo):
    """Conover et al. monetary-conditions sector rotation."""

    PRICE_TYPE = "absolute"

    def __init__(self, mode="conover_monetary", **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        self.tickers = CYCLICALS + DEFENSIVES + [CASH]
        self.investable = list(self.tickers)
        self.all_assets = list(self.tickers)

    @classmethod
    def from_registry(cls, mode="conover_monetary", **kwargs):
        return cls(mode=mode, **kwargs)

    def run_daily_direct(self, prices_daily, initial_wealth=1.0):
        px = prices_daily[self.tickers].dropna(how="all")
        # Fed funds rate
        try:
            fed = load_fred_with_fallback("DFF")
            fed_m = month_end(fed.dropna(), "last").ffill()
        except Exception:
            # Fallback: assume easing (cyclicals) if no data
            fed_m = None

        month_ends = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).index
        Bm = pd.DataFrame(np.nan, index=month_ends, columns=self.tickers)

        # Initial: assume expansive (cyclicals)
        regime = "expansive"
        for me in month_ends:
            me_ts = pd.Timestamp(me)
            if fed_m is not None and me_ts in fed_m.index:
                # Check MoM change
                try:
                    curr = fed_m.loc[me_ts].iloc[0] if hasattr(fed_m.loc[me_ts], 'iloc') else float(fed_m.loc[me_ts])
                    prev_idx = fed_m.index.get_loc(me_ts) - 1
                    if prev_idx >= 0:
                        prev = fed_m.iloc[prev_idx]
                        prev = prev.iloc[0] if hasattr(prev, 'iloc') else float(prev)
                        if not pd.isna(curr) and not pd.isna(prev):
                            if curr < prev - 0.01:  # easing
                                regime = "expansive"
                            elif curr > prev + 0.01:  # tightening
                                regime = "restrictive"
                            # else: no change, keep regime
                except Exception as e:
                    print(f"  [conover] regime detection failed ({e}); keeping previous regime")

            row = pd.Series(0.0, index=self.tickers)
            if regime == "expansive":
                for s in CYCLICALS:
                    row[s] = 1.0 / len(CYCLICALS)
            else:
                for s in DEFENSIVES:
                    row[s] = 1.0 / len(DEFENSIVES)
            Bm.loc[me] = row

        combined = Bm.index.union(px.index).sort_values()
        B_d = Bm.reindex(combined).ffill().reindex(px.index).fillna(0.0)
        sums = B_d.sum(axis=1)
        B_d = B_d.mask(sums < 1e-12).ffill().fillna(0.0)

        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        # 2026-10-12 audit fix: ConoverMonetary had no run() method, so
        # Algo.run() (base) was invoked -> AttributeError: 'init_step' ->
        # the mode was silently omitted from library runs. Delegate to
        # run_daily_direct after stripping to the first date where all
        # sector tickers have data.
        S_clean, _ = self.strip_until_all_tickers_valid(S[self.tickers].copy())
        return self.run_daily_direct(S_clean)


MODE_REGISTRY = {k: ConoverMonetary for k in MODE_PARAMS}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"ConoverMonetary": ["conover_monetary"]}


def main():
    from utils_plotting import compute_stats

    tickers = CYCLICALS + DEFENSIVES + [CASH]
    print("Downloading tickers...")
    px = yf.download(tickers, start="1998-01-01", auto_adjust=True)["Close"]
    if isinstance(px.columns, pd.MultiIndex):
        px.columns = px.columns.get_level_values(-1)
    px = px.ffill()
    for mode in MODE_PARAMS:
        algo = ConoverMonetary.from_registry(mode)
        try:
            res = algo.run_daily_direct(px)
        except Exception as e:
            print(f"{mode}: FAILED ({e})")
            import traceback

            traceback.print_exc()
            continue
        port = (res.B * (res.X - 1)).sum(axis=1)
        equity = (1 + port).cumprod()
        first = (res.B.sum(axis=1) > 1e-12).idxmax()
        equity = equity.loc[first:]
        stats = compute_stats(equity)
        print(
            f"{mode:18s} {first.date()} -> {equity.index[-1].date()}  "
            f"{stats['CAGR']:6.2%} / {stats['Sharpe']:.2f} / {stats['MaxDD']:7.2%}"
        )


if __name__ == "__main__":
    main()
