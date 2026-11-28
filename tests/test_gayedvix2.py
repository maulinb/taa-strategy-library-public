#!/usr/bin/env python3
"""CI test for strategy_gayedvix2.py (Gayed 2026 VIX sector rotation).

Validates:
  - All four modes + their four `_net` fee twins construct via from_registry()
  - DATA_SOURCES declared (declare-then-use compliance)
  - The headline mode (rolling72) runs end-to-end; results sane
  - The fixed-33/12 mode reproduces the paper-window validation numbers
    (near-exact: 12.72% / 0.64 / -54.22% vs paper 12.71% / 0.61 / -54.22%)
    on the `_net` twin (net of 5bp fee); the plain mode is gross

Run: python3 tests/test_gayedvix2.py
Exit 0 = pass. Any failure prints the error, exit 1.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import warnings

warnings.filterwarnings("ignore")

import pandas as pd

import strategy_gayedvix2 as gv

EXPECTED_MODES = {
    "gayedvix2_rolling72",
    "gayedvix2_rolling60",
    "gayedvix2_fixed3312",
    "gayedvix2_dollarneutral",
    "gayedvix2_rolling72_net",
    "gayedvix2_rolling60_net",
    "gayedvix2_fixed3312_net",
    "gayedvix2_dollarneutral_net",
}


def _paper_window_stats(mode):
    """CAGR/Sharpe/MaxDD/fee of res.equity over the paper window.

    Call with a `<mode>_net` twin for the net-of-5bp figures; the plain
    mode is gross (res.fee = 0). Returns (cagr, sharpe, maxdd, fee).
    """
    algo = gv.GayedVix2.from_registry(mode)
    res = algo.run(None)
    eq = res.equity.dropna().loc["2005-01-04":"2026-08-31"]
    assert len(eq) > 5000, f"equity too short: {len(eq)}"
    rets = eq.pct_change().dropna()
    yrs = (eq.index[-1] - eq.index[0]).days / 365.25
    cagr = float(eq.iloc[-1] ** (1.0 / yrs) - 1)
    bil = (
        pd.read_csv(os.path.join(gv.DATA, "taa_prices.csv"), usecols=["Date", "BIL"], parse_dates=["Date"])
        .set_index("Date")
        .sort_index()["BIL"]
        .ffill()
    )
    cash = bil.pct_change().reindex(rets.index).fillna(0.0)
    er = rets - cash
    sharpe = float(er.mean() / er.std() * (252**0.5))
    maxdd = float((eq / eq.cummax() - 1).min())
    # res.fee is a per-asset Series (the AlgoResult setter broadcasts
    # scalars); reduce it to a scalar (asserting uniformity).
    fee = res.fee
    if hasattr(fee, "unique"):
        vals = fee.unique()
        assert len(vals) == 1, f"fee Series must be uniform, got {fee.to_dict()}"
        fee = float(vals[0])
    return cagr, sharpe, maxdd, fee


def main():
    # 1. Registry + construction
    assert hasattr(gv, "MODE_REGISTRY"), "MODE_REGISTRY missing"
    modes = set(gv.MODE_REGISTRY.keys())
    assert modes == EXPECTED_MODES, f"unexpected modes: {modes}"
    for mode in sorted(modes):
        gv.GayedVix2.from_registry(mode)
        print(f"{mode}: constructed OK")

    # 2. Declare-then-use compliance
    assert hasattr(gv, "DATA_SOURCES"), "DATA_SOURCES missing"
    yahoo = set(gv.DATA_SOURCES.get("yahoo", []))
    for t in ["XLB", "XLE", "XLF", "XLI", "XLK", "XLY", "XLU", "XLP", "XLV", "^VIX", "BIL"]:
        assert t in yahoo, f"{t} missing from DATA_SOURCES['yahoo']"
    print("DATA_SOURCES: all 11 tickers declared")

    # 3. Headline mode end-to-end; sanity bounds (on the `_net` twin).
    cagr, sharpe, maxdd, fee = _paper_window_stats("gayedvix2_rolling72_net")
    assert fee == gv.COST_BPS, f"_net twin must declare the 5bp fee (got {fee})"
    assert 0.05 < cagr < 0.25, f"rolling72 CAGR out of sane range: {cagr:.2%}"
    assert 0.2 < sharpe < 2.0, f"rolling72 Sharpe out of sane range: {sharpe:.2f}"
    assert -0.75 < maxdd < -0.20, f"rolling72 MaxDD out of sane range: {maxdd:.2%}"
    print(f"gayedvix2_rolling72_net run OK: CAGR={cagr:.2%} Sharpe={sharpe:.2f} MaxDD={maxdd:.2%}")

    # 3b. Plain mode is gross: fee 0 and a higher paper-window CAGR
    # (the 5bp drag is positive on this track record).
    cagr_gross, _, _, fee_gross = _paper_window_stats("gayedvix2_rolling72")
    assert fee_gross == 0.0, f"plain mode must declare fee 0 (got {fee_gross})"
    assert cagr_gross > cagr, "gross CAGR must exceed net CAGR (fee drag > 0)"
    print(f"gayedvix2_rolling72 gross: CAGR={cagr_gross:.2%} (net {cagr:.2%})")

    # 4. Fixed 33/12 reproduces the paper-window validation (near-exact).
    cagr, sharpe, maxdd, fee = _paper_window_stats("gayedvix2_fixed3312_net")
    assert fee == gv.COST_BPS, f"_net twin must declare the 5bp fee (got {fee})"
    assert abs(cagr - 0.1272) < 0.010, f"fixed3312 CAGR drifted: {cagr:.2%}"
    assert abs(sharpe - 0.64) < 0.10, f"fixed3312 Sharpe drifted: {sharpe:.2f}"
    assert abs(maxdd + 0.5422) < 0.050, f"fixed3312 MaxDD drifted: {maxdd:.2%}"
    print(
        f"gayedvix2_fixed3312_net run OK: "
        f"CAGR={cagr:.2%} Sharpe={sharpe:.2f} MaxDD={maxdd:.2%} "
        f"(target 12.72%/0.64/-54.22%)"
    )

    print("ALL GAYEDVIX2 TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
