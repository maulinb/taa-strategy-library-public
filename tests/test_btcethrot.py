#!/usr/bin/env python3
"""CI test for strategy_btcethrot.py (AlphaPilot BTC/ETH Rotation Long-Short).

Validates:
  - The mode constructs via from_registry()
  - DATA_SOURCES declared and SELF_LOADING set (declare-then-use compliance)
  - The strategy runs end-to-end on the repo panel (BTC-USD/ETH-USD spot closes)
  - Published-window figures (Mar 23, 2025 -> Nov 18, 2026) reproduce
    within tolerance: total / CAGR / Sharpe / MaxDD, monthly extremes,
    state mix, leader switches, trade count, benchmark
  - The runner contract holds: run() returns an AlgoResult with
    decision-date B and price-relative X, fee declared, and the
    runner's (B.shift(1) * (X-1)) rebuild matches the result equity

Run: python3 tests/test_btcethrot.py
Exit 0 = pass. Any failure prints the error, exit 1.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import strategy_btcethrot as bt
from run_all_strategies import _apply_declared_fee, _portfolio_returns
from taa_common.metrics import perf_stats

# Published window (fixed — these figures do not drift as new data arrives).
START, PUB_END = bt.START, bt.PUB_END

# Published-window targets (promoted file, canonical/runner stats).
# Total +362.2% / CAGR 151.97% / Sharpe 2.96 / MaxDD -32.47%.
# Tolerances are loose enough for Yahoo data revisions, tight enough
# to catch a rule or execution change.
TGT_TOTAL = 3.622
TGT_CAGR = 1.5197
TGT_SHARPE = 2.96
TGT_MAXDD = -0.3247
TGT_BEST_MONTH = 0.326
TGT_WORST_MONTH = -0.194


def _close(name, got, want, tol):
    assert abs(got - want) <= tol, f"{name}: got {got:.4f}, want {want:.4f} +/- {tol}"


def main():
    # 1. Registry + construction
    assert hasattr(bt, "BTCETHROT_MODE_REGISTRY"), "BTCETHROT_MODE_REGISTRY missing"
    assert hasattr(bt, "MODE_REGISTRY"), "MODE_REGISTRY missing"
    modes = list(bt.BTCETHROT_MODE_REGISTRY.keys())
    assert modes == ["btcethrot"], f"unexpected modes: {modes}"
    for mode in modes:
        algo = bt.BtcEthRot.from_registry(mode)
        print(f"{mode}: constructed OK")

    # 2. Declare-then-use compliance
    assert hasattr(bt, "DATA_SOURCES"), "DATA_SOURCES missing"
    assert getattr(bt.BtcEthRot, "SELF_LOADING", False) is True, (
        "SELF_LOADING must be True (self-loads data/taa_prices.csv)"
    )
    assert "taa_prices.csv" in bt.DATA_SOURCES.get("csv", []), "DATA_SOURCES must declare csv: [taa_prices.csv]"
    assert bt.MODES == {"BtcEthRot": ["btcethrot"]}, f"MODES wrong: {bt.MODES}"

    # 3. End-to-end run on the headline mode
    algo = bt.BtcEthRot.from_registry("btcethrot")
    res = algo.run(None)
    assert hasattr(res, "B") and hasattr(res, "X"), "result must expose B and X"
    assert res.B.shape == res.X.shape, f"B/X shape mismatch: {res.B.shape} vs {res.X.shape}"
    assert list(res.B.columns) == ["BTC-USD", "ETH-USD"], f"B columns wrong: {list(res.B.columns)}"
    assert not res.B.isna().any().any(), "B must have no NaN (no zero-fill through warmup)"
    # AlgoResult stores a scalar fee as a per-column Series.
    assert (res.fee == 0.0003).all(), f"fee must be 0.03% per column, got {res.fee.to_dict()}"
    eq = res.equity.dropna()
    assert len(eq) > 500, f"equity too short: {len(eq)}"
    assert eq.index[0].date().isoformat() == "2025-03-23", f"equity starts {eq.index[0].date()}"
    print(f"run OK: equity {eq.index[0].date()} -> {eq.index[-1].date()}, {len(eq)} rows")

    # 4. Runner contract: rebuild returns from B/X and compare to res.equity.
    # The runner computes (B.shift(1) * (X-1)).sum() net of the declared fee
    # via to_rebalance; AlgoResult.equity must match that rebuild.
    rets = _portfolio_returns(res.B, res.X)
    rets = _apply_declared_fee(rets, res.B, res.X, res.fee)
    eq_rebuilt = (1 + rets).cumprod()
    eq_rebuilt = eq_rebuilt / eq_rebuilt.iloc[0]
    eq_n = eq / eq.iloc[0]
    common = eq_n.index.intersection(eq_rebuilt.index)
    max_diff = (eq_n.loc[common] - eq_rebuilt.loc[common]).abs().max()
    assert max_diff < 1e-9, f"runner rebuild differs from AlgoResult equity: max|diff|={max_diff}"
    print(f"runner contract OK: max|runner-equity - AlgoResult-equity| = {max_diff:.2e}")

    # 5. Published-window figures (canonical stats on the AlgoResult equity).
    pub = eq_n.loc[START:PUB_END]
    pub = pub / pub.iloc[0]
    s = perf_stats(pub)
    print(
        f"published window {START} -> {PUB_END}: total={pub.iloc[-1] - 1:+.1%} "
        f"CAGR={s['CAGR']:.2%} Sharpe={s['Sharpe']:.2f} MaxDD={s['MaxDD']:.2%}"
    )
    _close("total", pub.iloc[-1] - 1, TGT_TOTAL, 0.03)
    _close("CAGR", s["CAGR"], TGT_CAGR, 0.03)
    _close("Sharpe", s["Sharpe"], TGT_SHARPE, 0.20)
    _close("MaxDD", s["MaxDD"], TGT_MAXDD, 0.01)

    # 6. Monthly extremes, state mix, leader switches, trade count.
    mo = pub.resample("ME").last().pct_change().dropna()
    _close("best month", mo.max(), TGT_BEST_MONTH, 0.01)
    _close("worst month", mo.min(), TGT_WORST_MONTH, 0.01)
    state = res.state.loc[START:PUB_END]
    assert abs(float((state == "long").mean()) - 0.59) <= 0.02, "long share off"
    assert abs(float((state == "short").mean()) - 0.41) <= 0.02, "short share off"
    assert float((state == "cash").mean()) == 0.0, "cash share must be 0 in-window"
    assert res.switches == 26, f"leader switches: {res.switches}, want 26"
    leg_trades = int((res.B.loc[START:PUB_END].diff().abs() > 1e-12).sum().sum())
    assert leg_trades + 1 == 101, f"trade count: {leg_trades} leg-trades + entry != 101"
    print(
        f"months best {mo.max():+.1%} / worst {mo.min():+.1%}; "
        f"states long {(state == 'long').mean():.0%} / short {(state == 'short').mean():.0%} / "
        f"cash {(state == 'cash').mean():.0%}; switches {res.switches}; "
        f"leg-trades {leg_trades} + entry = 101"
    )

    # 7. Benchmark cross-check: equal-weight BTC/ETH B&H must match the
    # page's -17.1% (confirms the data series and window).
    panel = bt._load_panel()
    ew = 1.0 + panel[bt.COINS].pct_change(fill_method=None).mean(axis=1).fillna(0.0)
    ew = ew.cumprod().loc[START:PUB_END]
    ew = ew / ew.iloc[0]
    _close("EW benchmark total", ew.iloc[-1] - 1, -0.171, 0.01)
    print(f"benchmark EW B&H total={ew.iloc[-1] - 1:+.1%} (page -17.1%)")

    # 8. Sanity bounds on the full panel (figures drift as data updates,
    # so only bounds, not exact values).
    full = eq_n
    sf = perf_stats(full)
    assert 1.0 < sf["CAGR"] < 2.5, f"full-panel CAGR out of sane range: {sf['CAGR']:.2%}"
    assert 1.0 < sf["Sharpe"] < 5.0, f"full-panel Sharpe out of sane range: {sf['Sharpe']:.2f}"
    assert -0.6 < sf["MaxDD"] < 0, f"full-panel MaxDD out of sane range: {sf['MaxDD']:.2%}"
    print(f"full panel sane: CAGR={sf['CAGR']:.2%} Sharpe={sf['Sharpe']:.2f} MaxDD={sf['MaxDD']:.2%}")

    print("ALL BTCETHROT TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
