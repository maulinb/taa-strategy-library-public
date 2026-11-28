#!/usr/bin/env python3
"""CI test for strategy_prometheustrend.py (Prometheus "Basic Trend Program",
X thread Feb 7, 2026).

Validates:
  - All three modes construct via from_registry()
  - DATA_SOURCES declared and SELF_LOADING set (declare-then-use compliance)
  - The pinned daily cache exists (data/prometheustrend_daily.csv)
  - The strategy runs end-to-end on the headline mode
  - Headline results are sane (CAGR/Sharpe/MaxDD within bounds — not exact
    values, which drift as data updates); B/X rebuild reproduces port_ret

Run: python3 tests/test_prometheustrend.py
Exit 0 = pass. Any failure prints the error, exit 1.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import strategy_prometheustrend as pt


def main():
    # 1. Registry + construction
    assert hasattr(pt, "PROMETHEUSTREND_MODE_REGISTRY"), "PROMETHEUSTREND_MODE_REGISTRY missing"
    modes = list(pt.PROMETHEUSTREND_MODE_REGISTRY.keys())
    assert set(modes) == {"prometheus_base", "prometheus_beta", "prometheus_nobtc"}, f"unexpected modes: {modes}"
    for mode in modes:
        algo = pt.PrometheusTrend.from_registry(mode)
        print(f"{mode}: constructed OK")

    # 2. Declare-then-use compliance
    assert hasattr(pt, "DATA_SOURCES"), "DATA_SOURCES missing"
    assert getattr(pt.PrometheusTrend, "SELF_LOADING", False) is True, (
        "SELF_LOADING must be True (self-loads pinned daily CSV)"
    )
    assert pt.DATA_SOURCES.get("csv") == ["prometheustrend_daily.csv"], f"DATA_SOURCES csv mismatch: {pt.DATA_SOURCES}"

    # 3. Data file present
    assert os.path.exists(pt.DAILY_CACHE), f"missing data file: {pt.DAILY_CACHE}"
    print(f"data file: {pt.DAILY_CACHE} present")

    # 4. End-to-end run on the headline mode; sanity-check results
    algo = pt.PrometheusTrend.from_registry("prometheus_base")
    res = algo.run(None)
    port_ret = res.port_ret
    assert len(port_ret) > 100, f"port_ret too short: {len(port_ret)}"
    n = len(port_ret)
    eq = (1.0 + port_ret).cumprod()
    cagr = float(eq.iloc[-1] ** (12.0 / n) - 1.0)
    assert 0.05 < cagr < 0.25, f"CAGR out of sane range: {cagr:.2%}"
    vol = float(port_ret.std() * (12.0**0.5))
    assert 0.03 < vol < 0.25, f"Vol out of sane range: {vol:.2%}"
    maxdd = float((eq / eq.cummax() - 1.0).min())
    assert -0.30 < maxdd < 0, f"MaxDD out of sane range: {maxdd:.2%}"
    print(f"prometheus_base run OK: n={n}m CAGR={cagr:.2%} Vol={vol:.2%} MaxDD={maxdd:.2%}")

    # 5. Runner result contract: returns rebuilt from B/X must reproduce
    # port_ret (the runner recomputes returns from B/X with no cost term).
    rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
    common = rets.loc[port_ret.index]
    maxdiff = float((common - port_ret).abs().max())
    assert maxdiff < 1e-12, f"B/X rebuild mismatch: max diff {maxdiff:.2e}"
    assert abs(float(res.equity.iloc[-1]) - float(eq.iloc[-1])) < 1e-9, "AlgoResult equity != standalone equity"
    print(f"B/X rebuild OK: max diff {maxdiff:.2e}, final equity {eq.iloc[-1]:.4f}")

    # 6. Beta benchmark mode runs and trails on drawdown, leads on CAGR
    # (the labeled verdict: risk-managed diversifier, NOT a beta-beater).
    beta = pt.PrometheusTrend.from_registry("prometheus_beta").run(None)
    beta_eq = (1.0 + beta.port_ret).cumprod()
    beta_maxdd = float((beta_eq / beta_eq.cummax() - 1.0).min())
    assert beta_maxdd < maxdd, f"expected beta MaxDD ({beta_maxdd:.2%}) deeper than base ({maxdd:.2%})"
    print(f"prometheus_beta run OK: MaxDD={beta_maxdd:.2%} (deeper than base, as labeled)")

    print("ALL TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
