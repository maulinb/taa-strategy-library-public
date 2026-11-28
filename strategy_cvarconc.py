#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Boudt et al 2012 (2012), "Asset Allocation with CVaR Budgets (SSRN 1885293)"
  - URL: https://ssrn.com/abstract=1885293
  - Local PDF: docs/literature/ssrn-1885293-cvar-budgets.pdf (manually downloaded by Maulin 2026-10-11)
  - Status: verified replication
  - What we implemented: Minimize MAX CVaR contribution; quarterly; 60m window
  - Our deviations: none
  - Validation: Ours (cvar_conc): 4.73% / 0.58 / -28.36%
    (V1 runner-convention, 2006-02-28->2026-10-14, taa_prices.csv);
    cvar_conc_erc: 4.89% / 0.61 / -30.90% (same window). Re-measured
    2026-10-15 after #175 (ERC mode implemented; was byte-identical).
  - 2026-10-12: execution timing standardized to Convention A (t+1).
    main() now shifts B (was 1-day lookahead: 4.68%/0.58/-28.72%
    unshifted). Estimation window now ends WITH the decision month
    (was one month stale); measured impact ~nil — the SLSQP optimum
    sits at its bounds so the window shift moves weights by <3e-4.

Minimum CVaR Concentration (Boudt, Carl & Peterson, 2012)
=========================================================
From: "Asset Allocation with Conditional Value-at-Risk Budgets"
SSRN-id18852931

Rule: Minimize the LARGEST CVaR risk contribution in the portfolio.
  min_w max_i [ CVaR_contribution_i ]

CVaR contribution of asset i:
  C_i = w_i * E[r_i | portfolio loss > VaR]

This forces diversification of TAIL RISK — no single asset can dominate
the downside. Different from:
- Min CVaR: minimize total portfolio CVaR
- Risk Parity: equalize (not minimize max) contributions

Paper test: bonds, commodities, equities, real estate (1984-2010)
Result: "attractive compromise between min-CVaR (good risk-adjusted)
         and equal-weight (good return, low turnover)"

Modes:
  cvar_conc      - Minimize max CVaR contribution (quarterly rebalance)
  cvar_conc_erc  - Minimize max CVaR contribution with equal-risk target

ALGORITHM INTUITION:
  Bets that explicitly constraining drawdown (CDaR, CVaR limits) or sizing by Kelly/drawdown produces better long-run outcomes than unconstrained optimization. Directly targets the thing investors actually fear: large losses.

WHEN IT WORKS:
  Crash-prone markets where the drawdown constraint binds early and preserves capital — 2008, 2020. The constraint forces de-risking before losses compound. Validated: Ours (cvar_conc): 4.73% / 0.58 / -28.36% (2006-02-28->2026-10-14); the 4.44%/0.50/-39.26% figure from the Oct-9 build predates the Convention-A timing fix and is superseded.

WHEN IT DOESN'T:
  Strong bull markets where the constraint never binds — you're paying for insurance you don't use, trailing unconstrained portfolios. Can also be slow to re-risk after the constraint triggers, missing rebounds.

PAPER-UNIQUE ITEMS:
  No documented deviations — implemented per source spec. Replication status: verified.
  Optimizer-failure contract (issue #23): _optimize_weights returns None
  on failure instead of silently returning equal weights; the caller counts
  the failure, carries the prior month's weights (forward-fill), and raises
  if the first rebalance fails or >25% of rebalances fail (OPT_FAIL_MAX_RATE).
  res.opt_failures / res.opt_failure_dates record the count and dates.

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

import logging

import numpy as np
import pandas as pd
import yfinance as yf
from scipy.optimize import minimize

from algo import Algo
from result import AlgoResult
from trading_calendar import month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["AGG", "DBC", "SPY", "VNQ"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

logger = logging.getLogger(__name__)

CITATIONS = {
    "CVaRConc": (
        "Boudt, Carl & Peterson (2012) Asset Allocation with Conditional Value-at-Risk Budgets, SSRN 1885293."
    ),
}

ASSUMPTIONS = [
    "A1: CVaR at 95% (alpha=0.05).",
    "A2: Quarterly rebalance; 60m estimation window.",
    "A3: Universe: SPY (equity), AGG (bonds), DBC (commodities), VNQ (RE).",
    "A4: Objective: minimize max CVaR contribution.",
]

# QF-01: optimizer-failure contract. A failed rebalance carries the prior
# quarter's weights (forward-fill) and is counted; the run raises if the
# first attempted rebalance fails (no prior weights exist) or if more
# than this share of attempted rebalances fail.
OPT_FAIL_MAX_RATE = 0.25

# Paper universe: bonds, commodities, equities, real estate
UNIVERSE = {
    "SPY": "Equities",
    "AGG": "Bonds",
    "DBC": "Commodities",
    "VNQ": "Real Estate",
}

MODE_PARAMS = {
    "cvar_conc": {"tickers": list(UNIVERSE.keys())},
    "cvar_conc_erc": {"tickers": list(UNIVERSE.keys())},
}


def cvar_contributions(weights, returns, alpha=0.05):
    """
    CVaR contribution of each asset.
    C_i = w_i * E[r_i | portfolio loss > VaR]
    """
    port_rets = (returns * weights).sum(axis=1)
    var = port_rets.quantile(alpha)
    tail_mask = port_rets <= var

    if tail_mask.sum() == 0:
        return np.zeros(len(weights))

    # Conditional expectation in tail
    tail_rets = returns[tail_mask]
    cond_exp = tail_rets.mean()

    # Contribution = w_i * E[r_i | tail]
    contributions = weights * cond_exp.values
    # CVaR contributions should sum to portfolio CVaR (as positive)
    # Convert to positive contributions to loss
    contributions = -contributions  # Make positive for losses

    return contributions


def max_cvar_concentration(weights, returns, alpha=0.05):
    """Objective: minimize the maximum CVaR contribution."""
    contribs = cvar_contributions(weights, returns, alpha)
    return np.max(contribs)


def max_cvar_erc_deviation(weights, returns, alpha=0.05):
    """Objective: minimize the maximum deviation from equal CVaR contribution.

    The equal-risk target is the mean contribution; minimizing the largest
    absolute deviation equalizes tail-risk contributions across assets
    (CVaR risk parity), rather than just minimizing the largest one.
    """
    contribs = cvar_contributions(weights, returns, alpha)
    target = np.mean(contribs)
    return np.max(np.abs(contribs - target))


class CVaRConcentration(Algo):
    """Minimum CVaR Concentration portfolio."""

    PRICE_TYPE = "absolute"

    def __init__(self, mode="cvar_conc", **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        self.tickers = list(MODE_PARAMS[mode]["tickers"])
        self.investable = list(self.tickers)
        self.all_assets = list(self.tickers)

    @classmethod
    def from_registry(cls, mode="cvar_conc", **kwargs):
        return cls(mode=mode, **kwargs)

    def _optimize_weights(self, returns):
        """Find weights minimizing max CVaR contribution (or ERC deviation).

        Returns the weight vector, or None if the optimizer fails
        (exception or unsuccessful result). The caller carries the prior
        quarter's weights and counts the failure (QF-01) — a failed
        quarter is never silently reported as an equal-weight month.
        """
        n = len(self.tickers)

        # cvar_conc_erc targets equal CVaR contributions (risk parity);
        # cvar_conc minimizes the single largest contribution.
        # (ERC logic implemented 2026-10-15 per #175; the erc mode was
        # previously byte-identical to cvar_conc.)
        objective = max_cvar_erc_deviation if self.mode == "cvar_conc_erc" else max_cvar_concentration

        # Initial: equal weight
        w0 = np.ones(n) / n

        # Constraints: sum=1, 0<=w<=1
        constraints = {"type": "eq", "fun": lambda w: np.sum(w) - 1}
        bounds = [(0, 1) for _ in range(n)]

        try:
            result = minimize(
                objective,
                w0,
                args=(returns,),
                method="SLSQP",
                bounds=bounds,
                constraints=constraints,
                options={"maxiter": 100},
            )
            if result.success:
                w = result.x
                w = np.maximum(w, 0)
                w = w / w.sum()
                return w
            logger.warning(f"[cvarconc] optimizer unsuccessful ({result.message}); no weights")
        except Exception as e:
            logger.warning(f"[cvarconc] optimizer failed ({e}); no weights")

        return None

    def run_daily_direct(self, prices_daily, initial_wealth=1.0):
        px = prices_daily[self.tickers].dropna(how="all")

        # Monthly returns for estimation
        px_m = month_end(px[px.notna().any(axis=1)], "last")
        rets_m = px_m.pct_change().dropna()

        # Quarterly rebalance
        # Rebalance months: Mar, Jun, Sep, Dec
        reb_months = [3, 6, 9, 12]

        month_ends = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).index
        Bm = pd.DataFrame(0.0, index=month_ends, columns=self.tickers)

        # QF-01: optimizer failures are counted and explicit. A failed
        # quarter leaves its Bm row at 0.0, which the 0->NaN forward-fill
        # below turns into the prior quarter's weights — never a silent
        # equal-weight month. Raise if the first attempted rebalance
        # fails (no prior weights exist) or if >OPT_FAIL_MAX_RATE of
        # attempted rebalances fail.
        attempts = 0
        failures = []
        have_prior = False
        for me in month_ends:
            me_ts = pd.Timestamp(me)
            if me_ts.month not in reb_months:
                # Not a rebalance month, hold previous
                continue

            # Estimation window: 60 months ending at me
            # Estimation window: 60 months ENDING WITH the rebalance month
            # (information available up to t, positions for t+1). iloc[a:b]
            # excludes b, so the window is iloc[start_idx:end_idx+1].
            # me_cal rolls the (possibly weekend) trading-day label to the
            # calendar month-end label carried by rets_m; without it,
            # weekend month-ends would KeyError->fallback to the prior
            # month and silently exclude the decision month's return
            # (~30% of rebalances one month stale).
            # (The old iloc[start_idx:end_idx] excluded the decision
            # month's return on ALL rebalances — one month stale;
            # fixed 2026-10-12, same convention as
            # strategy_cvar_dynamic's estimation-window fix.)
            me_cal = me_ts + pd.offsets.MonthEnd(0)
            end_idx = rets_m.index.get_loc(me_cal) if me_cal in rets_m.index else None
            if end_idx is None:
                # Find closest
                prev = rets_m.index[rets_m.index <= me_cal]
                if len(prev) == 0:
                    continue
                end_idx = rets_m.index.get_loc(prev[-1])

            start_idx = max(0, end_idx - 60)
            window = rets_m.iloc[start_idx : end_idx + 1]

            if len(window) < 24:
                # Not enough data, equal weight (data-availability
                # decision, not an optimizer failure — not counted).
                Bm.loc[me] = 1.0 / len(self.tickers)
                have_prior = True
            else:
                attempts += 1
                w = self._optimize_weights(window)
                if w is None:
                    failures.append(me)
                    if not have_prior:
                        raise RuntimeError(
                            f"[cvarconc] optimizer failed on the first attempted rebalance "
                            f"({me.date()}); no prior weights to carry (QF-01)"
                        )
                    continue  # row stays 0.0 -> forward-filled with prior weights
                Bm.loc[me] = w
                have_prior = True

        if failures:
            logger.warning(
                f"[cvarconc] optimizer failed on {len(failures)}/{attempts} rebalances "
                f"({[d.date() for d in failures]}); failed quarters carry prior weights"
            )
            if len(failures) / max(attempts, 1) > OPT_FAIL_MAX_RATE:
                raise RuntimeError(
                    f"[cvarconc] optimizer failed on {len(failures)}/{attempts} rebalances "
                    f"(>{OPT_FAIL_MAX_RATE:.0%}); failing loudly per QF-01"
                )

        # Forward fill (hold between rebalances)
        Bm = Bm.replace(0, np.nan).ffill().fillna(1.0 / len(self.tickers))
        # Normalize rows
        Bm = Bm.div(Bm.sum(axis=1), axis=0)

        combined = Bm.index.union(px.index).sort_values()
        B_d = Bm.reindex(combined).ffill().reindex(px.index).fillna(0.0)

        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        res.opt_failures = len(failures)
        res.opt_failure_dates = [d.date() for d in failures]
        return res


MODE_REGISTRY = {k: CVaRConcentration for k in MODE_PARAMS}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"CVaRConcentration": ["cvar_conc", "cvar_conc_erc"]}


def main():
    from utils_plotting import compute_stats

    tickers = list(UNIVERSE.keys())
    print(f"Downloading {tickers}...")
    px = yf.download(tickers, start="2005-01-01", auto_adjust=True)["Close"]
    if isinstance(px.columns, pd.MultiIndex):
        px.columns = px.columns.get_level_values(-1)
    px = px.ffill().dropna()
    print(f"Data: {px.index[0].date()} -> {px.index[-1].date()}")

    for mode in MODE_PARAMS:
        print(f"\nRunning {mode}...")
        algo = CVaRConcentration.from_registry(mode)
        try:
            res = algo.run_daily_direct(px)
        except Exception as e:
            print(f"{mode}: FAILED ({e})")
            import traceback

            traceback.print_exc()
            continue
        # Convention A: run_daily_direct returns B_d[t] = weights decided at
        # close t; the one-day execution lag is applied here via shift(1),
        # exactly as the library runner does. (Omitting the shift would let
        # quarterly signals earn the signal day's own return = 1-day
        # lookahead; fixed 2026-10-12.)
        port = (res.B.shift(1) * (res.X - 1)).sum(axis=1)
        equity = (1 + port).cumprod()
        first = (res.B.abs().sum(axis=1) > 1e-12).idxmax()
        equity = equity.loc[first:]
        stats = compute_stats(equity)
        print(f"{mode:15s} {stats['CAGR']:6.2%} / {stats['Sharpe']:.2f} / {stats['MaxDD']:7.2%}")

        # Show last weights
        last_w = res.B.iloc[-1]
        print(f"  Last weights: {dict(zip(last_w.index, np.round(last_w.values, 3), strict=False))}")


if __name__ == "__main__":
    main()
