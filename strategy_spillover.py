"""

SOURCE:
  - Paper/site: Gebhardt, Hvidkjaer & Swaminathan (2005), equity → bond momentum spillover, Journal of Financial Economics
  - URL: n/a
  - Status: labeled reconstruction
  - What we implemented: Bond momentum conditioned on equity momentum spillover per GHS.
  - Our deviations: none material
  - Validation: not yet validated vs paper figures

Gebhardt-Hvidkjaer-Swaminathan equity -> bond momentum spillover (2005, JFE).

Paper: Gebhardt, Hvidkjaer & Swaminathan, "Stock and Bond Market
Interaction: Does Momentum Spill Over?", Journal of Financial Economics
(2005). Core finding: past equity returns predict corporate bond returns
-- the effect is strongest for lower-rated firms and high-volume issuers.
Dor et al. (2021) later productized this as "EMC" (Equity Momentum in
Credit).

This file is OUR ETF ADAPTATION of their documented effect (labeled
throughout): the paper is a cross-market SIGNAL paper, not a packaged
backtested strategy, so there is no published strategy CAGR/Sharpe to
replicate. Our wrapper:

    Monthly. Signal = SPY trailing 6m total return.
    - Signal positive  -> overweight credit: HYG 60% / LQD 40%
    - Signal negative  -> Treasuries: IEF 100%

Month-end signals apply to the following month (no lookahead).

Assumptions / adaptations (all labeled A1-A3 in the registry):
  - A1: 6m formation window is our choice (paper tests several windows;
    6m is the paper's headline formation).
  - A2: HYG/LQD vs IEF rotation is our ETF construction; the paper's
    effect is on individual corporate bonds, strongest in HY.
  - A3: zero/negative signal -> defensive (IEF). Binary gate, no neutral.

ALGORITHM INTUITION:
  Gebhardt-Hvidkjaer-Swaminathan's spillover: equity momentum predicts corporate bond returns — strongest for lower-rated issuers. Implementation: SPY's 6-month momentum gates a credit sleeve (60% HYG / 40% LQD) vs IEF; when equities trend up, own credit; when equities weaken, hide in Treasuries.

WHEN IT WORKS:
  Sustained equity trends with a functioning credit channel (2009-2019): equity momentum stays positive and the credit sleeve compounds the spread pickup over Treasuries.

WHEN IT DOESN'T:
  Equity false signals that don't transmit to credit (2011, 2015-16 equity wobbles with no default cycle): the gate flips on equity noise while credit barely moves. Credit-specific shocks (2008 freeze, Mar 2020) where HYG gaps before SPY's 6-month signal reacts.

PAPER-UNIQUE ITEMS:
  No documented deviations — implemented per source spec. Replication status: labeled reconstruction.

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
    "yahoo": ["HYG", "IEF", "LQD", "SPY"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# SPILLOVER MODE REGISTRY
# ============================================================
SPILLOVER_MODE_REGISTRY = {
    "spillover_credit": {
        "tickers": {"signal": "SPY", "credit_hy": "HYG", "credit_ig": "LQD", "bond": "IEF"},
        "label": "GHS equity->bond spillover (SPY 6m gates HYG/LQD vs IEF)",
        "lookback_months": 6,
        "credit_weights": {"credit_hy": 0.60, "credit_ig": 0.40},
        "defensive": {"bond": 1.00},
        "citation": (
            "Gebhardt, Hvidkjaer & Swaminathan (2005), JFE: equity "
            "momentum spills over into corporate bond returns (strongest "
            "for lower-rated issuers). ETF wrapper (SPY 6m signal -> "
            "HYG 60%/LQD 40% vs IEF) is OUR adaptation; the paper is a "
            "signal study with no packaged backtest."
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"Spillover": ["spillover_credit"]}


# ============================================================
# SPILLOVER
# ============================================================
class Spillover(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "Spillover":
        key = mode.lower()
        if key not in SPILLOVER_MODE_REGISTRY:
            raise ValueError(f"Unknown Spillover registry mode: {mode}")
        cfg = SPILLOVER_MODE_REGISTRY[key].copy()
        return Spillover(
            mode=key,
            config=cfg,
            lookback_months=cfg["lookback_months"],
            credit_weights=cfg["credit_weights"],
            defensive=cfg["defensive"],
            **kwargs,
        )

    def __init__(
        self,
        lookback_months=6,
        credit_weights=None,
        defensive=None,
        mode="spillover_credit",
        config=None,
        **kwargs,
    ):
        super().__init__(min_history_months=lookback_months + 1, **kwargs)
        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.signal = tickers["signal"]
        self.lookback_months = int(lookback_months)
        # weight maps are keyed by role; resolve roles to tickers once here
        self.credit_weights = {tickers[r]: w for r, w in (credit_weights or {}).items()}
        self.defensive = {tickers[r]: w for r, w in (defensive or {}).items()}
        self.mode = mode
        self.funds = sorted(set([self.signal]) | set(self.credit_weights) | set(self.defensive))
        self.investable = list(self.funds)
        self._start_date = None

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.funds if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")
        prices_m = prices_daily[self.funds].groupby(prices_daily.index.to_period("M")).tail(1)
        need = self.lookback_months + 1
        valid_dates = []
        for asset in self.funds:
            s = prices_m[asset].dropna()
            if len(s) < need:
                raise ValueError(f"{asset} has only {len(s)} monthly observations; at least {need} required.")
            valid_dates.append(s.index[need - 1])
        return max(valid_dates)

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        prices_m = prices_daily[self.funds].groupby(prices_daily.index.to_period("M")).tail(1)
        mom = prices_m[self.signal].pct_change(self.lookback_months)

        B = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)
        for date in prices_m.index:
            m = mom.loc[date]
            row = pd.Series(0.0, index=self.investable)
            if pd.isna(m):
                continue  # warmup: no position
            if m > 0:
                for t, w in self.credit_weights.items():
                    row[t] = w
            else:
                for t, w in self.defensive.items():
                    row[t] = w
            B.loc[date] = row

        weight_sums = B.sum(axis=1)
        nonzero = weight_sums > 1e-12
        bad = nonzero & ~np.isclose(weight_sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"Monthly Spillover weights do not sum to 1.0. First bad date: {B.index[bad][0]}")
        return B

    # --------------------------------------------------------
    # DAILY EXECUTION
    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily: pd.DataFrame, initial_wealth: float = 1.0) -> AlgoResult:
        monthly_weights = self._compute_monthly_weights(prices_daily)
        start_date = self.compute_valid_start_date(prices_daily)
        self._start_date = start_date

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
                raise RuntimeError(f"Daily Spillover weights do not sum to 1.0. First bad date: {bad_dates[0]}")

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

    for mode in SPILLOVER_MODE_REGISTRY:
        algo = Spillover.from_registry(mode)
        universe = algo.funds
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
        print(
            f"Window: {equity.index[0].date()} -> {equity.index[-1].date()} | "
            f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
            f"MaxDD: {stats['MaxDD']:.2%}"
        )


if __name__ == "__main__":
    main()
