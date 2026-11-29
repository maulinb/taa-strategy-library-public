#!/usr/bin/env python3
"""Validate the production Buy the Dip Algo adapter on registered data.

Runs both the real-ETF and explicitly labeled simulated-extension modes.
Reports gross-of-costs performance: the captured BestFolio sandbox source
does not apply a transaction-cost model to this strategy.
"""
from __future__ import annotations

import numpy as np

from strategy_buythedip import BuyTheDip


def _metrics(equity):
    equity = equity.dropna().astype(float)
    if len(equity) < 2:
        raise ValueError("Buy the Dip validation window is too short.")
    years = (equity.index[-1] - equity.index[0]).days / 365.25
    if years <= 0 or equity.iloc[0] <= 0:
        raise ValueError("Invalid dates or starting wealth in validation equity.")
    daily_returns = equity.pct_change().dropna()
    vol = float(daily_returns.std(ddof=1) * np.sqrt(252))
    sharpe = float(daily_returns.mean() / daily_returns.std(ddof=1) * np.sqrt(252))
    drawdown = equity / equity.cummax() - 1.0
    return {
        "start": equity.index[0],
        "end": equity.index[-1],
        "observations": len(equity),
        "cagr": float((equity.iloc[-1] / equity.iloc[0]) ** (1.0 / years) - 1.0),
        "volatility": vol,
        "sharpe": sharpe,
        "maxdd": float(drawdown.min()),
        "terminal_wealth": float(equity.iloc[-1] / equity.iloc[0]),
    }


def main():
    print("BUY THE DIP — PRODUCTION ADAPTER VALIDATION")
    print("Execution: close-t decisions, Convention A / next-session returns")
    print("Costs: gross of costs (source sandbox convention); no fee is implied")
    print("Simulated extension is labeled and must not be treated as live ETF history")
    for mode in ("btd_standard", "btd_sim_ext"):
        result = BuyTheDip.from_registry(mode).run()
        production_equity = result.equity
        sandbox_equity = result.equity_sandbox
        # The sandbox and AlgoResult must produce identical wealth on the
        # overlapping reported dates; this detects a missing/double shift.
        overlap = production_equity.index.intersection(sandbox_equity.index)
        if len(overlap) != len(sandbox_equity.index) or not np.allclose(
            production_equity.loc[overlap].to_numpy(),
            sandbox_equity.loc[overlap].to_numpy(),
            rtol=1e-10,
            atol=1e-10,
        ):
            raise AssertionError(f"{mode}: AlgoResult wealth differs from sandbox wealth")
        m = _metrics(production_equity)
        occupancy = result.states.value_counts(normalize=True).sort_index()
        print(f"\n{mode}: {m['start'].date()} -> {m['end'].date()} "
              f"({m['observations']:,} observations)")
        print(f"  CAGR {m['cagr']:.2%} | vol {m['volatility']:.2%} | "
              f"Sharpe {m['sharpe']:.3f} | MaxDD {m['maxdd']:.2%}")
        print(f"  terminal wealth {m['terminal_wealth']:.3f}x | "
              f"turnover {result.turnover:.2f}x/year")
        print("  state occupancy: " + ", ".join(
            f"{state} {share:.1%}" for state, share in occupancy.items()
        ))
        print("  production/sandbox wealth parity: PASS")


if __name__ == "__main__":
    main()
