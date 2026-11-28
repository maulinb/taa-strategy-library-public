#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: BestFolio Research (2024), "Composite Momentum (BestFolio card)"
  - URL: https://bestfolio.app/strategies/composite-momentum
  - Status: labeled reconstruction
  - What we implemented: SPY > 200d gate; 8m momentum top-4; else 60% IEF + 40% GLD.
  - Our deviations: Universe partly assumed (card confirms 5 of 8); Aggressive = top-3 assumed.
  - Validation: Ours 11.64%/0.7744/-26.45% (2005-09-06→2026-10-08); Sep2026 ours -0.13% vs Scoreboard 2.20%; YTD2026 ours 7.50% vs Scoreboard 8.50% — YTD close (aggressive = no gate)
  - 2026-10-13 audit fix (MINOR): removed the inner .shift(1) from
    run_daily_direct's B_d construction — combined with the library
    runner's own shift(1) it double-lagged every signal by one extra
    trading day. B_d is now Convention-A signal-date weights.
    Re-validate before quoting the figures above.
  - EXTENDED MODES 2026-11-25 (low-drawdown audit §2, batch E2; NEW modes
    only, originals unchanged): composite_standard_ext,
    composite_aggressive_ext — same-index fund splice VNQ→VGSIX (both
    MSCI US REIT). Seam: VGSIX first valid 1996-05-13; _ext window starts
    2005-08-25 (GLD 2004-11-18 + 11 month-ends; runner-verified — same
    start as the original). Measured overlap cost
    (total-return legs, 2004-09-29→2026-11-23): VGSIX trails VNQ by
    −0.10pp/yr CAGR, monthly-return corr 0.994. Runner-verified
    windows/figures (paper map): Runner-verified (FILE_FILTER trial run 2,
    Nov 25, 2026, EXIT=0, 79 runs, 0 omitted), daily leg:
    composite_standard_ext 2005-08-25→2026-11-23, 11.33%/0.86/MaxDD-d
    −24.93% (MaxDD-m −24.00%); composite_aggressive_ext same window,
    11.12%/0.75/MaxDD-d −26.47% (MaxDD-m −25.47%). Overlap = full window
    (both _ext modes start 2005-08-25, same as the originals): −0.15pp /
    −0.09pp CAGR vs the originals — PASS (bar 0.30pp); MaxDDs within
    0.03pp. The mode-level gap is the fund-level −0.10pp/yr plus a small
    weighting interaction.

Created on Fri Oct  9 05:45:00 2026

@author: maulin

COMPOSITE MOMENTUM — BestFolio September 2026 scoreboard
---------------------------------------------------------
BestFolio Research (2024; results after that are out-of-sample). A
dual-layer momentum strategy: a market-regime gate plus cross-asset
momentum rotation.

Rules (from the BestFolio card):
  At each month-end:
    1. Check SPY vs its 200-day SMA of daily closes. If SPY is below ->
       DEFENSIVE: 60% IEF + 40% GLD for the next month.
    2. If SPY is above: compute the 8-month total return for each asset;
       filter out negative-momentum assets. If no positive-momentum
       asset remains -> DEFENSIVE (60% IEF + 40% GLD).
    3. Rank the remaining assets by 8-month momentum and hold the top 4
       in equal parts (1/4 each). Rebalanced monthly.

ASSUMPTIONS (card leaves these unspecified):
  - Universe: SPY, QQQ, EFA, EEM, VNQ, GLD, TLT, IEF (8 assets). The
    card's stand-in list confirms SPY, EFA, VNQ, TLT, IEF; QQQ, EEM and
    GLD are the natural complements for a global multi-asset momentum
    pool of this size ("select top 4" implies ~8 candidates).
  - "Aggressive" variant (scoreboard row): holds the top 3 by momentum
    instead of top 4 AND skips the SPY 200-day SMA gate (always invested).
    VALIDATED 2026-10-09: top-3 WITH the gate gives YTD +2.89%, far from the
    scoreboard's +8.5%; top-3 with no gate gives YTD +7.50%, matching.
    "Aggressive" = concentration + no defensive gate.
  - Aggressive keeps the "drop negative-momentum assets" step; if no asset
    has positive 8m momentum it falls back to the defensive mix (rare edge
    case, unvalidated).

CITATIONS:
  - BestFolio Research (2024); card:
    https://bestfolio.app/strategies/composite-momentum
  - BestFolio TAA Scoreboard Sep 2026:
    https://bestfolio.app/blog/taa-scoreboard-2026-09
    (Composite Momentum Aggressive: +2.2% Sep, +8.5% YTD, +12.8% 1Y)

NOTES:
  - Monthly signals on month-end closes; positions applied to the NEXT month
    (no lookahead).

ALGORITHM INTUITION:
  Bets that price above its long moving average signals a durable uptrend worth riding, and price below signals a downtrend worth avoiding. The moving average is a low-pass filter: it ignores noise and reacts only to sustained moves.

WHEN IT WORKS:
  Long, smooth trends in either direction — extended bull markets (2013-2021) where it stays invested, and prolonged bears (2008, 2022) where it exits and avoids the worst. Simple, robust, hard to overfit. Validated: Ours 11.64%/0.7744/-26.45% (2005-09-06→2026-10-08); Sep2026 ours -0.13% vs Scoreboard 2.20%; YTD2026 ours 7.50% vs Scoreboard 8.50% — YTD close (aggressive = no gate)

WHEN IT DOESN'T:
  Sideways, choppy markets — the classic whipsaw: price oscillates around the average, generating repeated false exit/re-entry signals. 2015-2016 and 2018 saw multiple whipsaws. Slow to re-enter after V-shaped recoveries (2020 rebound).

PAPER-UNIQUE ITEMS:
  Documented deviations from source: Universe partly assumed (card confirms 5 of 8); Aggressive = top-3 assumed. Replication status: assumed. Key parameters from source: 60%, 40%.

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

import numpy as np
import pandas as pd
import yfinance as yf

from algo import Algo
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["EEM", "EFA", "GLD", "IEF", "QQQ", "SPY", "TLT", "VGSIX", "VNQ"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# COMPOSITE MOMENTUM MODE REGISTRY
# ============================================================
COMPMOM_MODE_REGISTRY = {
    "composite_standard": {
        "tickers": {
            "canary": "SPY",  # 200d SMA gate signal
            "def_bond": "IEF",  # defensive bond (60% when gate off)
            "def_gold": "GLD",  # defensive gold (40% when gate off)
        },
        "label": "Composite Momentum (Standard, top 4)",
        "funds": ["SPY", "QQQ", "EFA", "EEM", "VNQ", "GLD", "TLT", "IEF"],
        "top_n": 4,
        "mom_months": 8,
        "sma_days": 200,
        "use_sma_filter": True,
        "defensive": {"def_bond": 0.60, "def_gold": 0.40},
        "citation": ("BestFolio Research (2024); SPY 200d SMA gate -> 60% IEF + 40% GLD; else top 4 by 8m momentum"),
    },
    "composite_aggressive": {
        "tickers": {
            "canary": "SPY",
            "def_bond": "IEF",
            "def_gold": "GLD",
        },
        "label": "Composite Momentum (Aggressive, top 3, no gate)",
        "funds": ["SPY", "QQQ", "EFA", "EEM", "VNQ", "GLD", "TLT", "IEF"],
        "top_n": 3,
        "mom_months": 8,
        "sma_days": 200,
        "use_sma_filter": False,
        "defensive": {"def_bond": 0.60, "def_gold": 0.40},
        "citation": (
            "Scoreboard variant; top 3 by 8m momentum, no SPY gate (always invested). YTD +7.50% vs scoreboard +8.5%."
        ),
    },
}

# --- Low-drawdown _ext modes (Nov 25, 2026; lowdd_ext audit §2,
# batch E2) --- Same-index fund splice: VNQ→VGSIX (both track the MSCI
# US REIT index; mutual fund vs ETF). Seam: VGSIX first valid
# 1996-05-13; the _ext window starts 2005-08-25 (next binder GLD
# 2004-11-18 + 11 month-ends; runner-verified). Measured overlap cost (total-return
# legs, 2004-09-29→2026-11-23): VGSIX trails VNQ by −0.10pp/yr CAGR,
# monthly-return corr 0.994. Original modes are untouched.
_COMPMOM_EXT_BASES = {
    "composite_standard_ext": "composite_standard",
    "composite_aggressive_ext": "composite_aggressive",
}
for _ext, _base in _COMPMOM_EXT_BASES.items():
    _cfg = dict(COMPMOM_MODE_REGISTRY[_base])
    _cfg["funds"] = ["VGSIX" if f == "VNQ" else f for f in _cfg["funds"]]
    _cfg["label"] = _cfg.get("label", _base) + " [extended: VNQ→VGSIX splice]"
    COMPMOM_MODE_REGISTRY[_ext] = _cfg
del _ext, _base, _cfg, _COMPMOM_EXT_BASES

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {
    "CompositeMomentum": [
        "composite_standard",
        "composite_aggressive",
        "composite_standard_ext",
        "composite_aggressive_ext",
    ]
}


# ============================================================
# COMPOSITE MOMENTUM
# ============================================================
class CompositeMomentum(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "CompositeMomentum":
        key = mode.lower()

        if key not in COMPMOM_MODE_REGISTRY:
            raise ValueError(f"Unknown Composite Momentum registry mode: {mode}")

        cfg = COMPMOM_MODE_REGISTRY[key].copy()

        return CompositeMomentum(
            mode=key,
            config=cfg,
            **cfg,
            **kwargs,
        )

    def __init__(
        self,
        funds,
        top_n=4,
        mom_months=8,
        sma_days=200,
        use_sma_filter=True,
        defensive=None,
        mode="composite_standard",
        config=None,
        **kwargs,
    ):
        super().__init__(min_history_months=11, **kwargs)

        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.canary = tickers["canary"]
        # defensive is role-keyed weights; resolve to tickers
        self.defensive = {tickers[role]: w for role, w in (defensive or {}).items()}
        self.funds = list(funds)
        self.top_n = int(top_n)
        self.mom_months = int(mom_months)
        self.sma_days = int(sma_days)
        self.use_sma_filter = bool(use_sma_filter)
        self.mode = mode

        self.investable = sorted(set(self.funds))
        # PANEL_UNIVERSE (Nov 25, 2026; gem4/haa3 pattern): run() blanket-
        # strips the handed panel, so without this the runner's file-level
        # ticker discovery (which scans the whole file, including the
        # originals' VNQ) would re-bind the _ext modes to VNQ's 2004
        # inception. For the originals this is behavior-neutral: the
        # declared universe equals their own investable set.
        self.PANEL_UNIVERSE = set(self.investable)
        self._start_date = None

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.funds if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")

        prices_m = prices_daily[self.funds].groupby(prices_daily.index.to_period("M")).tail(1)

        need = self.mom_months + 1
        valid_dates = []
        for asset in self.funds:
            s = prices_m[asset].dropna()
            if len(s) < need:
                raise ValueError(f"{asset} has only {len(s)} monthly observations; at least {need} required.")
            valid_dates.append(s.index[need - 1])

        # Also need 200 trading days of the canary for the SMA gate
        spy = prices_daily[self.canary].dropna()
        valid_dates.append(spy.index[self.sma_days])

        return max(valid_dates)

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        prices_m = prices_daily[self.funds].groupby(prices_daily.index.to_period("M")).tail(1)

        mom = prices_m.pct_change(self.mom_months)

        # Canary vs 200-day SMA gate (daily closes, evaluated at month-end)
        if self.use_sma_filter:
            spy_sma = prices_daily[self.canary].rolling(self.sma_days).mean()
            month_ends = prices_m.index
            spy_px_m = prices_daily[self.canary].reindex(month_ends)
            spy_sma_m = spy_sma.reindex(month_ends)
            risk_on = spy_px_m > spy_sma_m
        else:
            month_ends = prices_m.index
            risk_on = pd.Series(True, index=month_ends)

        B = pd.DataFrame(0.0, index=month_ends, columns=self.investable)

        for date in month_ends:
            if pd.isna(risk_on.loc[date]) or not risk_on.loc[date]:
                for a, w in self.defensive.items():
                    B.loc[date, a] = w
                continue

            mrow = mom.loc[date].dropna()
            pos = mrow[mrow > 0].sort_values(ascending=False)
            if pos.empty:
                for a, w in self.defensive.items():
                    B.loc[date, a] = w
                continue

            top = pos.index[: self.top_n].tolist()
            w_each = 1.0 / len(top)
            for a in top:
                B.loc[date, a] = w_each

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
                raise RuntimeError(
                    f"Daily Composite Momentum weights do not sum to 1.0. First bad date: {bad_dates[0]}"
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

    for mode in ["composite_standard", "composite_aggressive"]:
        cfg = COMPMOM_MODE_REGISTRY[mode]
        tickers = sorted(set(cfg["funds"]))

        print(f"\n>>> Running: {mode}")
        prices = yf.download(tickers, start="2000-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        algo = CompositeMomentum.from_registry(mode)
        res = algo.run(prices)

        # Runner convention: B_d[t] = weights decided at close t, so the
        # one-day execution lag applies via shift(1). (Fixed 2026-10-13;
        # the pre-fix main() relied on run_daily_direct's inner shift.)
        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1)
        rets = rets[res.B.sum(axis=1) > 1e-12]
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        print(f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | MaxDD: {stats['MaxDD']:.2%}")


if __name__ == "__main__":
    main()
