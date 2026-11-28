#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Dual Momentum Systems (2022), "GPMv"
  - URL: dualmomentumsystems.com
  - Saved: docs/literature/web/gpmv-dualmomentum/paper-page.pdf (PDF snapshot, 2026-10-17)
  - Status: labeled reconstruction
  - What we implemented: GPM engine on long mutual-fund proxies; n_eff=n+1 (risk-on lean).
  - Our deviations: Source verified; exact tweak mechanics likely (proprietary site variant).
  - Validation: Ours 5.85%/0.6525/-16.84% (GPMv, 2010-11-01→2026-10-08) vs SPY B&H 11.85%/0.60/−50.7%, SPY-200D 9.79%/0.78/−24.4% (same window); no paper figure on file
  - FIX 2026-11-14 (#14, MONTHEND): month-ends moved from calendar month-ends
    (`resample("ME").last()`) to last trading days (`trading_calendar.month_end(..., "last")`).
    The old daily loop skipped every rebalance whose calendar month-end had no panel row
    (56 of 343 months, 16%). Runner trial, frozen Nov 10, 2026 snapshot: gpmv 6.35% -> 8.01%
    CAGR / 0.66 -> 0.87 Sharpe / -16.84% -> -13.58% MaxDD (2007-05-30 -> 2026-11-10). Signals
    verified bit-identical (max abs diff 0.00e+00); the move is the restored rebalances,
    concentrated in skipped-month follow-ons (2002-07 +8.4pp, 2011-08 +7.3pp). The standalone
    Oct-08 validation figures above are pre-fix; re-measure at the next validation run.

GPMv – Generalized Protective Momentum with Long-History Proxies (≈1990–2026)
- Based on Keuning & Keller GPM, with DualMomentumSystems GPMv tweaks
- Uses Vanguard/Fidelity/T. Rowe mutual funds as long-history proxies
- Daily Price Drift + Monthly Rebalancing

ALGORITHM INTUITION:
  Generalized Protective Momentum run on long-history mutual-fund proxies (back to ~1990), with Dual Momentum Systems' GPMv tweaks — a slight risk-on lean (n_eff = n+1). A labeled reconstruction: the site's exact tweak mechanics are proprietary.

WHEN IT WORKS:
  Same regimes as GPM — dispersed momentum leadership with the breadth crash filter; the long proxies let it cover 1990s regimes too.

WHEN IT DOESN'T:
  Same failure modes as GPM — correlated crashes where the breadth filter triggers late; the risk-on lean costs a bit more in drawdowns.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: Source verified; exact tweak mechanics likely (proprietary site variant). Replication status: likely.

DRAWDOWN ANATOMY:
  N/A — infrastructure/analysis tooling, not an investable strategy.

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
from utils_plotting import plot_standard_dashboard

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": [
        "BIL",
        "OTCFX",
        "PRNEX",
        "SPY",
        "VBMFX",
        "VEURX",
        "VFINX",
        "VFISX",
        "VFITX",
        "VGPMX",
        "VGSIX",
        "VIMSX",
        "VPACX",
        "VUSTX",
        "VWEHX",
    ],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# GPMV MODE REGISTRY
# ============================================================
GPMV_MODE_REGISTRY = {
    "gpmv": {
        "label": "Generalized Protective Momentum Variant",
        "tickers": {"cash": "BIL"},
        "citation": "Generalized Protective Momentum Variant strategy.",
    },
}

MODE_REGISTRY = GPMV_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"GeneralizedProtectiveMomentumVariant": ["gpmv"]}


class GeneralizedProtectiveMomentumVariant(Algo):
    @staticmethod
    def from_registry(mode: str, **kwargs) -> "GeneralizedProtectiveMomentumVariant":
        key = mode.lower()
        if key not in GPMV_MODE_REGISTRY:
            raise ValueError(f"Unknown GPMV registry mode: {mode}")
        cfg = GPMV_MODE_REGISTRY[key].copy()
        return GeneralizedProtectiveMomentumVariant(config=cfg, **kwargs)

    def __init__(self, risk_assets=None, cp_assets=None, **kwargs):
        # 12 months of history required for 12m momentum & correlation
        super().__init__(min_history_months=12, **kwargs)

        # GPMv risk universe using long-history mutual fund proxies
        # Conceptual mapping:
        # US Large (SPY)        -> VFINX (Vanguard 500 Index, 1992)
        # US Tech/Growth (QQQ)  -> OTCFX (Fidelity OTC, 1984)
        # US Mid (IWR)          -> VIMSX (Vanguard Mid-Cap Index, 1998)
        # Europe (VGK)          -> VEURX (Vanguard European Index, 1990)
        # Pacific (VPL)         -> VPACX (Vanguard Pacific Index, 1990)
        # REITs (VNQ)           -> VGSIX (Vanguard REIT Index, 1996)
        # Commodities (DBC)     -> PRNEX (T. Rowe Price New Era, 1969)
        # Precious Metals (GLD) -> VGPMX (Vanguard Precious Metals, 1984)
        # High Yield (HYG)      -> VWEHX (Vanguard High-Yield Corporate, 1978)
        # IG Bonds (LQD)        -> VBMFX (Vanguard Total Bond Market, 1986)
        # Long Treas (TLT)      -> VUSTX (Vanguard Long-Term Treasury, 1986)
        self.risk_assets = risk_assets or [
            "VFINX",  # US large cap
            "OTCFX",  # US growth/tech proxy
            "VIMSX",  # US mid cap
            "VEURX",  # Europe
            "VPACX",  # Pacific
            "VGSIX",  # REITs
            "PRNEX",  # Commodities / natural resources
            "VGPMX",  # Precious metals
            "VWEHX",  # High yield bonds
            "VBMFX",  # Total bond market
            "VUSTX",  # Long-term Treasuries
        ]

        # Safety assets (proxies):
        # VGIT -> VFITX (Intermediate Treasuries, 1991)
        # VGSH / BIL -> VFISX (Short Treasuries / T-Bills, 1970s)
        self.cp_core = ["VFITX", "VFISX"]
        self.cp_extra = "VFISX"  # acts as BIL-like extra safety when both core are weak
        self.cp_assets = cp_assets or (self.cp_core + [self.cp_extra])

        self.tickers = list(dict.fromkeys(self.risk_assets + self.cp_assets))

    def _compute_scores(self, prices_m: pd.DataFrame):
        """
        Calculates:
        - Ensemble Momentum (r_avg): average of 1, 3, 6, 12-month returns
        - Correlation (ci): to equal-weighted risk universe over 12 months
        - GPMv score (zi): r_avg * (1 - ci)
        """
        # Ensemble Momentum (ri): average of 1, 3, 6, 12-month returns
        r_components = [prices_m.pct_change(i) for i in [1, 3, 6, 12]]
        r_avg = pd.concat(r_components, axis=1).T.groupby(level=0).mean().T

        # Correlation (ci) to equal-weighted risk universe over 12 months
        returns_m = prices_m.pct_change().fillna(0)
        ew_risk = returns_m[self.risk_assets].mean(axis=1)
        ci = prices_m.copy()
        for col in prices_m.columns:
            ci[col] = returns_m[col].rolling(12).corr(ew_risk)

        # GPMv score
        zi = r_avg * (1 - ci)
        return zi, r_avg

    def run(self, S: pd.DataFrame) -> AlgoResult:
        # Ensure all tickers valid from a common start
        S_clean, first_valid = self.strip_until_all_tickers_valid(S)

        # Monthly prices (month-end, last TRADING day — §2.2; the old
        # resample("ME").last() labelled months with calendar month-ends,
        # so the daily loop's `date in B_m.index` silently skipped the
        # rebalances whose calendar month-end had no panel row (56 of 343
        # months, measured 2026-11-14).
        prices_m = month_end(S_clean[S_clean.notna().any(axis=1)], "last")

        # GPMv scores and ensemble momentum
        zi, r_avg = self._compute_scores(prices_m)

        # Daily gross returns
        X_daily = (S_clean / S_clean.shift(1)).fillna(1.0)

        # Monthly target weights
        B_m = pd.DataFrame(np.nan, index=prices_m.index, columns=S_clean.columns)

        U = len(self.risk_assets)  # 11 in this proxy universe

        for date in zi.index:
            if zi.loc[date].isna().any():
                continue

            # n = number of risk assets with zi > 0
            n = (zi.loc[date, self.risk_assets] > 0).sum()

            # GPMv tweak: add 1 to positive count to lean slightly more risk-on
            n_eff = n + 1

            # Safety asset selection with cp_extra behavior:
            # If both core CP assets have negative momentum -> use cp_extra
            cp_mom = r_avg.loc[date, self.cp_core]
            if (cp_mom <= 0).all():
                best_cp = self.cp_extra
            else:
                best_cp = zi.loc[date, self.cp_assets].idxmax()

            if n_eff <= 6:
                # 100% crash protection
                B_m.loc[date, best_cp] = 1.0
            else:
                # GPMv: use 11 instead of 12 (EM removed), still scale over 6
                cp_pct = (U - n_eff) / 6.0
                cp_pct = max(0.0, min(1.0, cp_pct))  # clamp to [0,1]
                B_m.loc[date, best_cp] = cp_pct

                # Remaining in top 3 risk assets, equal weight
                top3 = zi.loc[date, self.risk_assets].nlargest(3).index
                if cp_pct < 1.0:
                    B_m.loc[date, top3] = (1 - cp_pct) / 3.0

        # Expand to daily weights with price drift
        B_d = pd.DataFrame(np.nan, index=S_clean.index, columns=S_clean.columns)
        curr_w = pd.Series(0.0, index=S_clean.columns)

        # Start fully in first core CP asset (VFITX by default)
        curr_w[self.cp_core[0]] = 1.0

        for t in range(len(S_clean)):
            date = S_clean.index[t]

            if t > 0:
                # Let weights drift with returns
                curr_w = curr_w * X_daily.iloc[t]
                if curr_w.sum() > 0:
                    curr_w /= curr_w.sum()

            # Rebalance at month-end when a new monthly target exists
            if date in B_m.index and B_m.loc[date].sum() > 0:
                curr_w = B_m.loc[date]

            B_d.loc[date] = curr_w

        res = AlgoResult(X_daily, B_d)
        res.start_date = first_valid
        return res


def main():
    gpmv = GeneralizedProtectiveMomentumVariant()
    print(f"Downloading data for {len(gpmv.tickers)} assets...")
    prices = yf.download(gpmv.tickers + ["SPY"], start="1990-01-01")["Close"].ffill()

    # Run Strategy
    res = gpmv.run(prices)

    # Calculate Results for Plotting
    daily_rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
    equity = (1 + daily_rets).cumprod()

    benchmark = (prices["SPY"].pct_change().fillna(0) + 1).cumprod()
    benchmark = benchmark.reindex(equity.index)
    benchmark = benchmark / benchmark.iloc[0]

    # Generate dm3-Style Plots
    print("\nGenerating Dashboard...")
    plot_standard_dashboard(
        equity=equity,
        benchmark=benchmark,
        port_rets=daily_rets,
        weights=res.B,
        title="GPMv – Generalized Protective Momentum (Long-History Proxies)",
    )

    # Performance Summary
    print("\n" + "=" * 70)
    print("GPMv PERFORMANCE SUMMARY")
    print("=" * 70)
    print(f"Period:      {equity.index[0].date()} → {equity.index[-1].date()}")
    print(f"Final Value: {equity.iloc[-1]:.2f}x")

    # CAGR
    days = (equity.index[-1] - equity.index[0]).days
    years = days / 365.25
    cagr = (equity.iloc[-1] / equity.iloc[0]) ** (1 / years) - 1
    print(f"CAGR:        {cagr * 100:.2f}%")

    # Max Drawdown
    max_dd = (equity / equity.cummax() - 1).min() * 100
    print(f"Max DD:      {max_dd:.2f}%")
    print("=" * 70)


if __name__ == "__main__":
    main()
