#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Lu, Rojas, Yeung & Convery (2025), "TrendFolios," arXiv:2506.09330
  - URL: https://arxiv.org/abs/2506.09330
  - Status: labeled reconstruction
  - What we implemented: Per asset: momentum (12-1) + trend-following signals fused with inverse-tracking-error weighting.
  - Our deviations: ETF implementation; some parameters approximated.
  - Validation: Ours 7.29%/0.67/-29.10% (2010-06-30→2026-10-12), -2.46pp/yr vs 60/40 (re-run 2026-10-12 after Convention-A timing fix; paper claims +3.14%/yr, IR 0.28-0.34 — not replicated)

TrendFolios (2025) — MOMENTUM + TREND-FOLLOWING FUSION WITH
INVERSE-TRACKING-ERROR WEIGHTING
------------------------------------------------------------------
Lu, Rojas, Yeung & Convery (2025), "TrendFolios: A Portfolio
Construction Framework for Utilizing Momentum and Trend-Following
in a Multi-Asset Portfolio," arXiv:2506.09330.

PAPER RULES (as described):
  Per asset, compute TWO signals:
    (a) momentum (Moskowitz 2012-style): 12-1 time-series momentum
        (12-month return skipping the most recent month);
    (b) trend-following (Faber-style): short-term return vs rolling
        mean scaled by volatility — implemented here as the classic
        Faber rule, price above its 10-month SMA.
  MAJORITY-VOTE FUSION: include an asset only when BOTH signals agree
  (bullish). Excluded sleeves go to cash (BIL).
  WEIGHTING: included assets are weighted by INVERSE TRACKING ERROR to
  the benchmark (not inverse volatility) — tracking error = stdev of
  (asset return - benchmark return) over the trailing 36 months — so
  each asset contributes equal relative risk vs the benchmark.

WHAT IS OURS (adaptations, flagged):
  - Universe fixed to SPY/EFA/TLT/IEF/GLD/DBC + BIL cash (the paper
    tests sleeves; this is our ETF implementation).
  - Benchmark = 60/40 SPY/AGG, monthly-rebalanced (the paper's
    reference is a 60/40 portfolio).
  - Faber trend implemented as price > 10m SMA of month-end closes
    (the paper's "short-term return vs rolling mean scaled by vol"
    reduces to the same bullish/bearish vote in our implementation).
  - Monthly signals on month-end closes; positions applied to the
    NEXT month (no lookahead). 12-1 momentum uses closes through
    month-end T-1 (skip-month built in).

CITATIONS:
  - Lu et al. (2025), arXiv:2506.09330.
  - Paper result (1997-2023): combined 60/30/10 portfolio +3.14%/yr
    excess vs 60/40, information ratios 0.28-0.34.

MODES:
  trendfolios_fusion: majority-vote fusion + inverse-tracking-error
  weighting described above.

ALGORITHM INTUITION:
  Bets that price above its long moving average signals a durable uptrend worth riding, and price below signals a downtrend worth avoiding. The moving average is a low-pass filter: it ignores noise and reacts only to sustained moves.

WHEN IT WORKS:
  Long, smooth trends in either direction — extended bull markets (2013-2021) where it stays invested, and prolonged bears (2008, 2022) where it exits and avoids the worst. Simple, robust, hard to overfit.

WHEN IT DOESN'T:
  Sideways, choppy markets — the classic whipsaw: price oscillates around the average, generating repeated false exit/re-entry signals. 2015-2016 and 2018 saw multiple whipsaws. Slow to re-enter after V-shaped recoveries (2020 rebound).

PAPER-UNIQUE ITEMS:
  No documented deviations — implemented per source spec. Replication status: unmapped.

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
    "yahoo": ["AGG", "BIL", "DBC", "EFA", "GLD", "IEF", "SPY", "TLT"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# MODE REGISTRY
# ============================================================
TRENDFOLIOS_MODE_REGISTRY = {
    "trendfolios_fusion": {
        "tickers": {"cash": "BIL", "bench_equity": "SPY", "bench_bond": "AGG"},
        "label": "TrendFolios (momentum + trend fusion, inv-track-err weight)",
        "universe": ["SPY", "EFA", "TLT", "IEF", "GLD", "DBC"],
        "benchmark": {"bench_equity": 0.60, "bench_bond": 0.40},
        "mom_lookback": 12,  # 12-1 momentum
        "sma_months": 10,  # Faber trend
        "te_months": 36,  # tracking-error window
        "citation": (
            "Lu, Rojas, Yeung & Convery (2025), arXiv:2506.09330: "
            "include an asset only when 12-1 momentum AND price>10m "
            "SMA agree; weight by inverse 36m tracking error to 60/40."
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"TrendFolios": ["trendfolios_fusion"]}


# ============================================================
# TRENDFOLIOS
# ============================================================
class TrendFolios(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "TrendFolios":
        key = mode.lower()
        if key not in TRENDFOLIOS_MODE_REGISTRY:
            raise ValueError(f"Unknown TrendFolios mode: {mode}")
        cfg = TRENDFOLIOS_MODE_REGISTRY[key].copy()
        return TrendFolios(
            funds=list(cfg["universe"]),
            benchmark=cfg["benchmark"],
            mom_lookback=cfg["mom_lookback"],
            sma_months=cfg["sma_months"],
            te_months=cfg["te_months"],
            mode=key,
            config=cfg,
            **kwargs,
        )

    def __init__(
        self,
        funds,
        benchmark=None,
        mom_lookback=12,
        sma_months=10,
        te_months=36,
        mode="trendfolios_fusion",
        config=None,
        **kwargs,
    ):
        # Need: 12m momentum + 36m tracking error + 1m buffer
        super().__init__(min_history_months=te_months + 2, **kwargs)
        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.funds = list(funds)
        self.cash = tickers["cash"]
        # benchmark map is keyed by role; resolve roles to tickers here
        _bm = benchmark if benchmark is not None else {"bench_equity": 0.60, "bench_bond": 0.40}
        self.benchmark = {tickers[r]: w for r, w in dict(_bm).items()}
        self.mom_lookback = int(mom_lookback)
        self.sma_months = int(sma_months)
        self.te_months = int(te_months)
        self.mode = mode

        self.bench_tickers = [t for t in self.benchmark if t not in self.funds and t != self.cash]
        self.required = list(self.funds) + [self.cash] + self.bench_tickers
        self.investable = sorted(set(self.funds + [self.cash]))

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.required if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")

        prices_m = prices_daily[self.required].groupby(prices_daily.index.to_period("M")).tail(1)

        need = self.te_months + 2
        valid_dates = []
        for asset in self.required:
            s = prices_m[asset].dropna()
            if len(s) < need:
                raise ValueError(f"{asset} has only {len(s)} monthly observations; at least {need} required.")
            valid_dates.append(s.index[need - 1])

        return max(valid_dates)

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        cols = self.required
        prices_m = prices_daily[cols].groupby(prices_daily.index.to_period("M")).tail(1)

        P = prices_m[self.funds]
        # (a) 12-1 momentum: 11m return ending one month ago
        mom = P.pct_change(self.mom_lookback - 1).shift(1)
        # (b) Faber trend: price > 10m SMA
        sma = P.rolling(self.sma_months).mean()
        trend = P > sma

        # Benchmark monthly returns (60/40 SPY/AGG)
        r_m = prices_m.pct_change()
        bench_r = sum(w * r_m[t] for t, w in self.benchmark.items())

        # Tracking error: stdev(asset - benchmark) over trailing 36m
        te = r_m[self.funds].sub(bench_r, axis=0).rolling(self.te_months).std()

        B = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)

        for date in prices_m.index:
            if mom.loc[date].isna().any() or te.loc[date].isna().any() or trend.loc[date].isna().any():
                continue  # warmup: no position
            # Majority-vote fusion: BOTH signals must agree (bullish)
            included = [a for a in self.funds if mom.loc[date, a] > 0 and bool(trend.loc[date, a])]
            row = pd.Series(0.0, index=self.investable)
            if not included:
                row[self.cash] = 1.0
            else:
                inv_te = pd.Series({a: 1.0 / te.loc[date, a] for a in included})
                # Guard against zero/NaN tracking error
                inv_te = inv_te.replace([np.inf, -np.inf], np.nan).fillna(0.0)
                if inv_te.sum() <= 0:
                    row[self.cash] = 1.0
                else:
                    w = inv_te / inv_te.sum()
                    for a in included:
                        row[a] = w[a]
            B.loc[date] = row

        weight_sums = B.sum(axis=1)
        nonzero = weight_sums > 1e-12
        bad = nonzero & ~np.isclose(weight_sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"Monthly TrendFolios weights do not sum to 1.0. First bad date: {B.index[bad][0]}")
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
        B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)
        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(f"Daily TrendFolios weights do not sum to 1.0. First bad date: {bad_dates[0]}")

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        # strip_until_all_tickers_valid uses S.columns; ensure AGG present
        missing = [a for a in self.required if a not in S_clean.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")
        return self.run_daily_direct(S_clean)


# ============================================================
# MAIN
# ============================================================
def main():
    from utils_plotting import compute_stats

    for mode in TRENDFOLIOS_MODE_REGISTRY:
        algo = TrendFolios.from_registry(mode)
        universe = algo.required
        tk = TRENDFOLIOS_MODE_REGISTRY[mode]["tickers"]

        print(f"\n>>> Running: {mode}")
        prices = yf.download(universe, start="2005-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        res = algo.run(prices)

        active = res.B.sum(axis=1) > 1e-12
        first_active = active[active].index[0]
        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).loc[first_active:]
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)

        # 60/40 benchmark (monthly-rebalanced SPY/AGG) for excess/IR
        px = prices.loc[first_active:].sort_index()
        px_m = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1)
        r_m = px_m.pct_change()
        bench_m = 0.6 * r_m[tk["bench_equity"]] + 0.4 * r_m[tk["bench_bond"]]
        bench_m.index = bench_m.index.to_period("M")
        strat_m = rets.groupby(rets.index.to_period("M")).apply(lambda x: (1 + x).prod() - 1)
        common = strat_m.index.intersection(bench_m.index)
        strat_m = strat_m.loc[common]
        bench_m = bench_m.loc[common]
        valid = bench_m.notna() & strat_m.notna()
        strat_m = strat_m.loc[valid]
        bench_m = bench_m.loc[valid]
        bench_eq = (1 + bench_m).cumprod()
        yrs = (bench_eq.index[-1].to_timestamp() - bench_eq.index[0].to_timestamp()).days / 365.25
        bench_cagr = (bench_eq.iloc[-1] / bench_eq.iloc[0]) ** (1 / yrs) - 1
        excess = strat_m - bench_m
        te = excess.std() * np.sqrt(12)
        ir = (excess.mean() * 12) / te if te > 0 else np.nan

        print(
            f"Window: {equity.index[0].date()} -> {equity.index[-1].date()} | "
            f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
            f"MaxDD: {stats['MaxDD']:.2%}"
        )
        print(
            f"60/40 CAGR: {bench_cagr:.2%} | Excess: "
            f"{stats['CAGR'] - bench_cagr:+.2%}/yr | IR: {ir:.2f} "
            f"(paper: +3.14%/yr, IR 0.28-0.34)"
        )


if __name__ == "__main__":
    main()
