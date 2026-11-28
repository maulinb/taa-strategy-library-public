#!/usr/bin/env python3
"""CI test for strategy_triplersi.py (Triple RSI on SPY).

Validates (AGENT_PROCEDURES §4.2 step 3a, modeled on
tests/test_volatilityedge.py):
  - The mode constructs via from_registry()
  - DATA_SOURCES declared and SELF_LOADING set (declare-then-use compliance)
  - The strategy runs end-to-end and returns an AlgoResult carrying trades
  - Published-window trade statistics reproduce on the FIXED window
    1994-01-01 -> 2026-11-20 (Nullius replication window): 91 trades,
    89.0% win, +1.36%/trade, PF 6.86 (vs published 89 / 89.9% / +1.29% /
    PF 6.08 — see the KNOWN DISCREPANCIES D5a/D5c in the docstring)
  - Full window: 92 trades, 89.1% win, +1.36%/trade, PF 6.90
    (vs QS 103 / 90% / +1.2% / PF 4 — D5b)
  - Convention-A accounting: AlgoResult equity reproduces the
    close-to-close trade returns exactly (held weights B.shift(1))

Tolerances allow one marginal trade to flip under panel revisions;
the window is fixed so the figures cannot drift with new data.

Run: python3 tests/test_triplersi.py
Exit 0 = pass. Any failure prints the error, exit 1.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np

import strategy_triplersi as tr


def _check(cond, msg):
    if not cond:
        raise AssertionError(msg)
    print(f"  ok: {msg}")


def main():
    # 1. Registry + construction
    _check(hasattr(tr, "MODE_REGISTRY"), "MODE_REGISTRY present")
    modes = list(tr.MODE_REGISTRY.keys())
    _check(modes == ["triplersi"], f"modes == ['triplersi'] (got {modes})")
    algo = tr.TripleRsi.from_registry("triplersi")
    print("triplersi: constructed OK")

    # 2. Declare-then-use compliance
    _check(hasattr(tr, "DATA_SOURCES"), "DATA_SOURCES declared")
    _check("SPY" in tr.DATA_SOURCES.get("yahoo", []), "DATA_SOURCES declares SPY (yahoo)")
    _check("taa_prices.csv" in tr.DATA_SOURCES.get("csv", []), "DATA_SOURCES declares taa_prices.csv")
    _check(getattr(tr.TripleRsi, "SELF_LOADING", False) is True, "SELF_LOADING is True")
    _check(tr.MODE_REGISTRY["triplersi"]["tickers"] == {"SPY": "SPY"}, "registry tickers == {'SPY': 'SPY'}")

    # 3. End-to-end run
    from result import AlgoResult

    res = algo.run(None)
    _check(isinstance(res, AlgoResult), "run() returns AlgoResult")
    _check(hasattr(res, "trades") and len(res.trades) > 0, "result carries a non-empty trade list")
    _check(list(res.B.columns) == ["SPY"], "B has the single SPY column")
    _check(list(res.X.columns) == ["SPY"], "X has the single SPY column")

    trades = res.trades
    pub = trades[(trades["entry"] >= tr.PUB_START) & (trades["entry"] <= tr.PUB_END)]

    # 4. Nullius window (fixed): 91 / 89.0% / +1.36% / PF 6.86
    n, wr, avg, pf = tr._trade_stats(pub)
    _check(n == 92, f"Nullius window: {n} trades (expected 92)")
    _check(abs(wr - 0.890) < 0.012, f"Nullius window: win rate {wr:.1%} (expected 89.0%)")
    _check(abs(avg - 0.0136) < 0.001, f"Nullius window: avg/trade {avg:+.2%} (expected +1.36%)")
    _check(abs(pf - 6.86) < 0.3, f"Nullius window: profit factor {pf:.2f} (expected 6.86)")

    # 5. Full window: 92 / 89.1% / +1.36% / PF 6.90
    fn, fwr, favg, fpf = tr._trade_stats(trades)
    _check(fn == 92, f"full window: {fn} trades (expected 92)")
    _check(abs(fwr - 0.891) < 0.012, f"full window: win rate {fwr:.1%} (expected 89.1%)")
    _check(abs(favg - 0.0136) < 0.001, f"full window: avg/trade {favg:+.2%} (expected +1.36%)")
    _check(abs(fpf - 6.90) < 0.3, f"full window: profit factor {fpf:.2f} (expected 6.90)")

    # 6. Equity on the Nullius window (rebased): 3.62% / 0.71 / -13.79%, in market 5.1%
    eq = res.equity.loc[tr.PUB_START : tr.PUB_END]
    eq = eq / eq.iloc[0]
    n_days = len(eq)
    cagr = float(eq.iloc[-1] ** (252.0 / n_days) - 1.0)
    r = eq.pct_change().dropna()
    sharpe = float(r.mean() / r.std() * np.sqrt(252.0))
    maxdd = float((eq / eq.cummax() - 1.0).min())
    _check(abs(cagr - 0.0362) < 0.002, f"equity CAGR {cagr:.2%} (expected 3.62%)")
    _check(abs(sharpe - 0.71) < 0.05, f"equity Sharpe {sharpe:.2f} (expected 0.71)")
    _check(abs(maxdd - (-0.1379)) < 0.003, f"equity MaxDD {maxdd:.2%} (expected -13.79%)")
    held = res.B["SPY"].shift(1).fillna(0.0) > 0
    in_market = float(held.mean())
    _check(abs(in_market - 0.051) < 0.005, f"in market {in_market:.1%} of days (expected 5.1%)")

    # 7. Worst / best trade spot-checks
    worst = float(pub["return"].min())
    best = float(pub["return"].max())
    _check(abs(worst - (-0.0737)) < 0.001, f"worst trade {worst:+.2%} (expected -7.37%)")
    _check(abs(best - 0.0781) < 0.001, f"best trade {best:+.2%} (expected +7.81%)")

    # 8. Convention-A accounting: each trade's close-to-close return
    # equals the equity-curve return over its held days (e+1..x).
    X = res.X["SPY"]
    max_err = 0.0
    for _, t in trades.iterrows():
        held_rets = X.loc[t["entry"] : t["exit"]].iloc[1:]  # held days e+1..x
        implied = float(held_rets.prod() - 1.0)
        max_err = max(max_err, abs(implied - float(t["return"])))
    _check(max_err < 1e-9, f"trade returns == equity-curve returns (max err {max_err:.2e})")

    print("ALL TRIPLERSI TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
