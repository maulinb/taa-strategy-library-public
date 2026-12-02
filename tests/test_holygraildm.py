#!/usr/bin/env python3
"""CI test for strategy_holygraildm.py (Holy Grail Dual Momentum —
Hentea 2020 via Schwoerer, BestFolio; LABELED RECONSTRUCTION, fund
list inferred from categories — see the strategy docstring D0/D1).

Validates:
  - Both modes construct via from_registry()
  - DATA_SOURCES declared and SELF_LOADING set (declare-then-use compliance)
  - from_registry() copies the registry entry (no aliasing)
  - The headline mode runs end-to-end on data/taa_prices.csv
  - Headline results are sane (SANE-BOUNDS checks only — never exact
    values, which drift as data updates)

Run: python3 tests/test_holygraildm.py
Exit 0 = pass. Any failure prints the error, exit 1.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np
import pandas as pd
import pytest

import strategy_holygraildm as hg


def test_monthly_returns_do_not_forward_fill_missing_prices():
    prices = pd.DataFrame(
        {"ASSET": [100.0, np.nan, 121.0, 133.1]},
        index=pd.date_range("2020-01-31", periods=4, freq="ME"),
    )
    got = hg._monthly_returns(prices)["ASSET"]
    assert got.iloc[0] == 0.0
    assert got.iloc[1] == 0.0
    assert got.iloc[2] == 0.0
    assert got.iloc[3] == pytest.approx(0.10)


def test_gold_chain_link_preserves_returns_and_no_preinception_fill():
    idx = pd.date_range("2004-11-17", periods=4, freq="D")
    prices = pd.DataFrame(
        {
            "GC=F": [np.nan, 110.0, 121.0, 133.1],
            "GLD": [np.nan, np.nan, 200.0, 220.0],
        },
        index=idx,
    )
    gold = hg._splice_gold_prices(prices)
    assert pd.isna(gold.iloc[0])
    assert gold.iloc[1] == pytest.approx(200.0 * 110.0 / 121.0)
    assert gold.pct_change(fill_method=None).iloc[2] == pytest.approx(0.10)
    assert gold.loc[idx[2]:].equals(prices["GLD"].loc[idx[2]:])


def main():
    test_monthly_returns_do_not_forward_fill_missing_prices()
    test_gold_chain_link_preserves_returns_and_no_preinception_fill()
    print("monthly missing-price + gold-chain tests: OK")
    # 1. Registry + construction
    assert hasattr(hg, "MODE_REGISTRY"), "MODE_REGISTRY missing"
    modes = list(hg.MODE_REGISTRY.keys())
    assert set(modes) == {"schwoerer", "hentea", "schwoerer_ext_gcf"}, f"unexpected modes: {modes}"
    for mode in modes:
        algo = hg.HolyGrailDmAlgo.from_registry(mode)
        print(f"{mode}: constructed OK")

    # 2. Declare-then-use compliance
    assert hasattr(hg, "DATA_SOURCES"), "DATA_SOURCES missing"
    assert hg.DATA_SOURCES.get("csv") == ["taa_prices.csv"], (
        f"DATA_SOURCES csv unexpected: {hg.DATA_SOURCES.get('csv')}"
    )
    assert getattr(hg.HolyGrailDmAlgo, "SELF_LOADING", False) is True, (
        "SELF_LOADING must be True (self-loads taa_prices.csv)"
    )

    # 3. from_registry copies (mutating an algo's config must not touch
    # the shared registry entry).
    algo = hg.HolyGrailDmAlgo.from_registry("schwoerer")
    algo.cfg["tickers"]["us_large"] = "XXX"
    assert hg.MODE_REGISTRY["schwoerer"]["tickers"]["us_large"] == "SPY", "from_registry aliased the registry entry"
    print("from_registry copy isolation: OK")

    # 4. End-to-end run on the headline mode; sanity-check results
    # (SANE-BOUNDS only — validated numbers are schwoerer 11.29% /
    # 0.801 / -16.69% on the Oct 2026 vintage; bounds below are wide
    # enough to absorb data-vintage drift).
    algo = hg.HolyGrailDmAlgo.from_registry("schwoerer")
    res = algo.run(None)
    rets = res.returns.dropna()
    assert len(rets) > 200, f"return series too short: {len(rets)}"
    eq = (1 + rets).cumprod()
    yrs = len(rets) / 12
    cagr = eq.iloc[-1] ** (1 / yrs) - 1
    assert 0.05 < cagr < 0.20, f"CAGR out of sane range: {cagr:.2%}"
    tb = res.tbill_mret.reindex(rets.index).fillna(0)
    ex = rets - tb
    vol = ex.std(ddof=1) * np.sqrt(12)
    sharpe = (ex.mean() * 12) / vol if vol > 0 else np.nan
    assert 0.3 < sharpe < 1.5, f"Sharpe out of sane range: {sharpe:.2f}"
    maxdd = (eq / eq.cummax() - 1).min()
    assert -0.6 < maxdd < 0, f"MaxDD out of sane range: {maxdd:.2%}"
    assert eq.notna().all() and (eq > 0).all(), "degenerate equity!"
    print(f"schwoerer run OK: N={len(rets)}m CAGR={cagr:.2%} Sharpe(excess)={sharpe:.3f} MaxDD={maxdd:.2%}")

    # 5. Second mode runs end-to-end too (no exact-value assertion).
    algo2 = hg.HolyGrailDmAlgo.from_registry("hentea")
    res2 = algo2.run(None)
    eq2 = (1 + res2.returns.dropna()).cumprod()
    assert len(eq2) == len(eq), "hentea window differs from schwoerer"
    assert eq2.notna().all() and (eq2 > 0).all(), "hentea degenerate equity!"
    print("hentea run OK")

    # 6. Gold-chain extension is a separate, labeled mode. After the
    # first common held month (which has a different initial-entry cost
    # because the extension begins earlier), it must match the original
    # GLD mode exactly: the chain is GLD from the seam onward.
    ext = hg.HolyGrailDmAlgo.from_registry("schwoerer_ext_gcf").run(None)
    ext_rets = ext.returns.dropna()
    common = rets.index.intersection(ext_rets.index)
    assert len(common) > 200, "extension/original overlap unexpectedly short"
    assert ext_rets.index[0] < rets.index[0], "gold chain did not extend the start"
    np.testing.assert_allclose(
        ext_rets.reindex(common).iloc[1:].to_numpy(),
        rets.reindex(common).iloc[1:].to_numpy(),
        rtol=0.0,
        atol=1e-12,
    )
    print(f"schwoerer_ext_gcf run OK; overlap matches after initial common month ({len(common)} months)")

    print("ALL HOLYGRAILDM TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
