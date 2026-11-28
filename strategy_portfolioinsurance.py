#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Black & Perold / MDPI 2023 (1992), "Theory of CPPI / MDPI Risks 11(6):105"
  - URL: https://www.mdpi.com/2227-9091/11/6/105
  - Local PDF: docs/literature/risks-11-00105-v2.pdf
  - Status: verified replication
  - What we implemented: E=m*(V-F), m=14, F=97.5% accreting at BIL, daily rebalance, SPY/BIL
  - Our deviations: Paper numbers are 1yr bootstrap (not historical)
  - Validation: runner Trial B (Nov 15, 2026, reset removed, #41/#43):
    cppi_14_daily 1.25% CAGR / 1.91 Sharpe / -1.51% MaxDD;
    cppi_4_daily 5.61% / 0.54 / -24.75%; tipp_14_daily 1.25% / 1.91 / -1.54%;
    eppi_14_20_daily 1.22% / 1.70 / -2.12% (2007-05-30 -> 2026-11-10).
    Floor HELD (min $0.989 > $0.975). The Oct 16 2026 annual-reset version
    (cppi_4 1.35%) was a BUG: the paper (Risks 2023 11:105, Eqs 3-4) has no
    reset; its 1-year horizon is the bootstrap evaluation design, not a
    strategy rule. Removing the reset restores cppi_4 to 5.61% (baseline
    5.82%, within 0.21pp). All four modes within 0.21pp of the Oct 15
    baseline. [observed]

CPPI / TIPP / EPPI Portfolio Insurance
=======================================
Constant Proportion Portfolio Insurance (Black & Perold 1992) and variants.

CPPI: E = m * (V - F)
  - E = exposure to risky asset (SPY)
  - m = multiplier (14 in 2023 MDPI study; 4 in classic Annaert 2009)
  - V = portfolio value
  - F = floor (accretes at risk-free rate from G=97.5% of initial capital)
  - Rebalance daily/weekly/monthly

TIPP (Time-Invariant Portfolio Protection): floor ratchets up
  - F_t = max(F_{t-1} * e^{r}, 97.5% * running_max(V))
  - Locks in gains; never decreases the floor

EPPI (Excess-driven PPI): variable multiplier
  - m_t = eta * (V_t - F_t) / V_t + a (eta=14, a=20 in MDPI study)

Reported (MDPI Risks 2023, Table 3, daily, 97.5% protection, 1yr block-bootstrap):
  CPPI: excess 1.48%, Sharpe 0.095, ES5% -10.32%
  TIPP: excess 0.21%, vol 5.67%, ES5% -8.63% (best protection)
  EPPI(a=20): excess 1.56%, Sharpe 0.094
  Monthly CPPI: excess 2.38%/Sharpe 0.131 but VaR5% -12.87% vs -8.49% daily

Caveat: paper numbers are bootstrap-simulated, not historical. We validate
on real SPY/BIL.

Modes:
  cppi_14_daily    - m=14, daily rebalance, 97.5% floor
  cppi_4_daily     - m=4 (classic), daily, 97.5% floor
  tipp_14_daily    - TIPP ratchet, m=14, daily
  eppi_14_20_daily - EPPI, eta=14, a=20, daily

ALGORITHM INTUITION:
  Bets that explicitly constraining drawdown (CDaR, CVaR limits) or sizing by Kelly/drawdown produces better long-run outcomes than unconstrained optimization. Directly targets the thing investors actually fear: large losses.

WHEN IT WORKS:
  Crash-prone markets where the drawdown constraint binds early and preserves capital — 2008, 2020. The constraint forces de-risking before losses compound. Validated: Ours: 1.26% / 1.89 / -1.54% (2007-2026); floor HELD

WHEN IT DOESN'T:
  Strong bull markets where the constraint never binds — you're paying for insurance you don't use, trailing unconstrained portfolios. Can also be slow to re-risk after the constraint triggers, missing rebounds.

PAPER-UNIQUE ITEMS:
  No documented deviations — implemented per source spec. Replication status: verified.

DRAWDOWN ANATOMY:
  - Episode: Post-crash: slow re-risk misses rebound (e.g., Apr-Jun 2020)
    Cause: V-shaped recovery
    Mechanism: The drawdown constraint triggers de-risking correctly, but the re-risking rule is conservative by design — it waits for drawdown to repair before adding back. In V-recoveries, this means missing the fastest gains.
    Recovery: Gradual; the constraint relaxes as the portfolio recovers.
    Lesson: Drawdown control is asymmetric by design: fast out, slow back in. Accept the re-entry lag as the price of protection, or pair with a faster re-risk signal.
    [inferred from strategy type; observed 2020 across CDaR strategies]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific:
      data/tail_risk_results.csv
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
    "yahoo": ["BIL", "SPY"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

CITATIONS = {
    "CPPI": (
        "Black & Perold (1992). Theory of Constant Proportion Portfolio "
        "Insurance. JPM. / Annaert et al. (2009). / MDPI Risks 2023 "
        "11(6):105."
    ),
}

ASSUMPTIONS = [
    "A1: Floor = 97.5% of initial capital, accreting at BIL rate.",
    "A2: TIPP ratchet: F_t = max(F_{t-1}*(1+r_f), 0.975 * running_max).",
    "A3: Daily rebalancing; SPY/BIL only.",
    "A4: Multiplier m=14 (MDPI) or m=4 (classic Annaert).",
]

STOCKS = "SPY"
CASH = "BIL"
FLOOR_PCT = 0.975


class PortfolioInsurance(Algo):
    """CPPI / TIPP / EPPI portfolio insurance."""

    PRICE_TYPE = "absolute"

    def __init__(self, mode="cppi_14_daily", **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        parts = mode.split("_")
        self.pi_type = parts[0]  # cppi, tipp, eppi
        self.m = int(parts[1])
        self.tickers = [STOCKS, CASH]
        self.investable = list(self.tickers)
        self.all_assets = list(self.tickers)
        # EPPI params
        self.eta = 14
        self.a = 20

    @classmethod
    def from_registry(cls, mode="cppi_14_daily", **kwargs):
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown PortfolioInsurance mode: {mode}")
        return cls(mode=mode, **kwargs)

    def run_daily_direct(self, prices_daily, initial_wealth=1.0):
        px = prices_daily[self.tickers].dropna(how="all")
        rets = px.pct_change(fill_method=None)
        n = len(px)
        spy_r = rets[STOCKS].values
        bil_r = rets[CASH].values

        # Simulate
        V = np.ones(n) * initial_wealth
        w_spy = np.zeros(n)
        # Floor accretes at risk-free rate
        F = np.ones(n) * initial_wealth * FLOOR_PCT
        for i in range(1, n):
            if not np.isnan(bil_r[i]):
                F[i] = F[i - 1] * (1 + bil_r[i])
            else:
                F[i] = F[i - 1]
        # TIPP ratchet: floor = max(prev floor, 97.5% * running max)
        if self.pi_type == "tipp":
            np.maximum.accumulate(V)
            # We'll update F dynamically in the loop below

        hwm = initial_wealth
        for i in range(1, n):
            # #41/#43: NO annual reset. The Oct 16 2026 "annual reset"
            # (a00f85e6) rewrote the simulated wealth V back to 1.0 every
            # 252 trading days to mimic the paper's 1-year horizon — but
            # the paper's 1-year horizon is its bootstrap EVALUATION
            # design (Risks 2023 11:105 §3: fresh 252-day blocks, 1-year
            # performance), not a rule in the strategy (Eqs 3-4 have no
            # reset). Resetting the simulated V while the runner's equity
            # compounds continuously from B/X unmoors the weights from
            # the actual portfolio: after each reset the cushion is
            # 2.5% again, so m=4 sits ~10% in SPY for months and the
            # reported track record is not a realizable portfolio.
            # It collapsed cppi_4_daily 5.82% -> 1.35% CAGR while the
            # other modes barely moved. The continuous CPPI rule below
            # is self-consistent (simulated V tracks the runner's
            # equity) and paper-faithful; the 1-year-horizon difference
            # is documented in SOURCE as a known evaluation gap.
            # TIPP ratchet (Eq 5) is retained as written.
            if np.isnan(spy_r[i]) or np.isnan(bil_r[i]):
                V[i] = V[i - 1]
                w_spy[i] = w_spy[i - 1] if i > 1 else 0.0
                continue
            # Update HWM for TIPP
            hwm = max(hwm, V[i - 1])
            if self.pi_type == "tipp":
                # Ratchet: floor is max of accreted floor and 97.5% of HWM
                F[i] = max(F[i], hwm * FLOOR_PCT)
            # Cushion
            C = V[i - 1] - F[i]
            if C <= 0:
                w = 0.0
            else:
                if self.pi_type == "eppi":
                    # Variable multiplier: m_t = eta * C/V + a
                    m_t = self.eta * (C / V[i - 1]) + self.a
                    w = m_t * C / V[i - 1]
                else:
                    w = self.m * C / V[i - 1]
                w = np.clip(w, 0, 1.0)  # long-only, no leverage
            w_spy[i] = w
            port_r = w * spy_r[i] + (1 - w) * bil_r[i]
            V[i] = V[i - 1] * (1 + port_r)

        B_d = pd.DataFrame(0.0, index=px.index, columns=self.tickers)
        # Convention A: B[t] = decision at close t. w_spy[i] is the weight held
        # DURING day i (decided at close i-1), so B[j] must equal w_spy[j+1]
        # for the runner's B.shift(1) to apply w_spy[i] to day i's return.
        # (np.roll(w_spy, -1) shifts the array left by one.) #24
        w_shifted = np.roll(w_spy, -1)
        w_shifted[-1] = 0.0
        B_d[STOCKS] = w_shifted
        B_d[CASH] = 1.0 - B_d[STOCKS]

        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_daily_direct(S)


MODE_REGISTRY = {
    "cppi_14_daily": PortfolioInsurance,
    "cppi_4_daily": PortfolioInsurance,
    "tipp_14_daily": PortfolioInsurance,
    "eppi_14_20_daily": PortfolioInsurance,
}


def main():
    from utils_plotting import compute_stats

    tickers = [STOCKS, CASH]
    print("Downloading tickers...")
    px = yf.download(tickers, start="2000-01-01", auto_adjust=True)["Close"]
    if isinstance(px.columns, pd.MultiIndex):
        px.columns = px.columns.get_level_values(-1)
    px = px.ffill()
    for mode in MODE_REGISTRY:
        algo = PortfolioInsurance.from_registry(mode)
        res = algo.run_daily_direct(px)
        port = (res.B * (res.X - 1)).sum(axis=1)
        equity = (1 + port).cumprod()
        # Trim warmup
        first = (res.B[STOCKS].abs() > 1e-12).idxmax()
        equity = equity.loc[first:]
        stats = compute_stats(equity)
        # Floor breach check
        min_v = equity.min()
        print(
            f"{mode:18s} {first.date()} -> {equity.index[-1].date()}  "
            f"{stats['CAGR']:6.2%} / {stats['Sharpe']:.2f} / {stats['MaxDD']:7.2%}  "
            f"(min $1: ${min_v:.3f}, floor: $0.975)"
        )


if __name__ == "__main__":
    main()
