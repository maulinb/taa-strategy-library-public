#!/usr/bin/env python3
"""Tests for strategy_btcregime (QuantConnect Bitcoin Regime promotion).

Covers: registry/mode structure and per-mode ticker roles, from_registry
.copy() isolation, self-loading declarations, cache registration, the
weekly-gate invariants (one-hot B, B constant within each week, NaN
abstention through warmup — never zero-filled), runner accounting
(B.shift(1) * (X - 1) reproduces the audited sandbox return series
EXACTLY), determinism, and standalone stats vs the validated numbers
(loose sane bounds so data-vintage drift does not flake the test).

Run: python3 tests/test_btcregime.py
Exit 0 = pass (prints ALL TESTS PASSED). Any failure raises, exit != 0.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import strategy_btcregime as sb  # noqa: E402
from strategy_btcregime import BTCREGIME_MODE_REGISTRY, MODE_REGISTRY, BtcRegime  # noqa: E402

EXPECTED_MODES = {"btcregime_qqq", "btcregime_sma50_only", "btcregime_mom20_only", "qqq_buyhold", "spygate_qqq_spy50"}


def _stats_from_returns(strat: pd.Series):
    """Sandbox-convention stats: equity from the audited return series."""
    eq = (1.0 + strat.fillna(0.0)).cumprod()
    r = eq.pct_change().dropna()
    yrs = (eq.index[-1] - eq.index[0]).days / 365.25
    cagr = float(eq.iloc[-1] ** (1 / yrs) - 1)
    sharpe = float(r.mean() / r.std() * np.sqrt(252)) if r.std() else np.nan
    maxdd = float((eq / eq.cummax() - 1).min())
    return cagr, sharpe, maxdd


def main():
    # --- registry structure -------------------------------------------
    assert MODE_REGISTRY is BTCREGIME_MODE_REGISTRY
    assert set(MODE_REGISTRY) == EXPECTED_MODES, set(MODE_REGISTRY)
    for key, cfg in MODE_REGISTRY.items():
        assert cfg["tickers"] == {"signal": "BTC-USD", "risky": "QQQ", "defense": "SHY", "benchmark": "SPY"}, key
        assert cfg["params"] == {"sma_n": 50, "roc_n": 20}, key
        a = BtcRegime.from_registry(key)
        assert a.mode == key and a.signal_kind == cfg["signal"]
        assert a.sma_n == 50 and a.roc_n == 20
    try:
        BtcRegime.from_registry("nope")
        raise AssertionError("unknown mode must raise")
    except ValueError:
        pass

    # --- from_registry .copy() isolation (bug #193/#194) ----------------
    a1 = BtcRegime.from_registry("btcregime_qqq")
    a1.config["params"]["sma_n"] = 999
    a1.tickers["risky"] = "XXX"
    a2 = BtcRegime.from_registry("btcregime_qqq")
    assert a2.sma_n == 50 and a2.tickers["risky"] == "QQQ", (
        "from_registry must copy the registry entry (incl. nested dicts)"
    )
    assert BTCREGIME_MODE_REGISTRY["btcregime_qqq"]["params"]["sma_n"] == 50

    # --- self-loading declarations --------------------------------------
    assert BtcRegime.SELF_LOADING is True
    assert sb.DATA_SOURCES["csv"] == ["taa_prices.csv"]
    assert sb.DATA_SOURCES["yahoo"] == [] and sb.DATA_SOURCES["fmp"] == []

    # --- cache registration ----------------------------------------------
    from data.ensure_cache import ensure_cache

    p = ensure_cache("taa_prices.csv")
    assert os.path.exists(p), "taa_prices.csv cache missing"

    # --- end-to-end runs, all modes --------------------------------------
    results = {}
    for key in sorted(EXPECTED_MODES):
        res = BtcRegime.from_registry(key).run()
        results[key] = res
        assert list(res.B.columns) == ["QQQ", "SHY"], key
        assert list(res.X.columns) == ["QQQ", "SHY"], key
        assert str(res.B.index.dtype) == "datetime64[ns]", key
        assert len(res.returns) > 2900, (key, len(res.returns))
        assert np.isfinite(res.equity).all() and (res.equity > 0).all(), key
        # B is one-hot where defined; NaN rows only as warmup abstention
        valid = res.B.dropna()
        assert ((valid == 0.0) | (valid == 1.0)).all().all(), key
        assert np.allclose(valid.sum(axis=1), 1.0), key
        # weekly rule: the target is constant within each calendar week
        monday = valid.index - pd.to_timedelta(valid.index.dayofweek, unit="D")
        nun = valid.groupby(monday)["QQQ"].nunique()
        assert (nun <= 1).all(), f"{key}: target changed inside a week"
        # runner accounting reproduces the audited return series EXACTLY
        pr = (res.B.shift(1) * (res.X - 1.0)).sum(axis=1)
        aligned = pr.reindex(res.returns.index)
        assert np.allclose(aligned.values, res.returns.values, atol=1e-12), f"{key}: runner != audited returns"
        eq_r = (1.0 + pr.fillna(0.0)).cumprod()
        assert np.allclose(eq_r.values, res.equity.values), key
        c, s, d = _stats_from_returns(res.returns)
        print(
            f"{key}: CAGR={c:.2%} Sharpe={s:.2f} MaxDD={d:.2%} "
            f"({res.returns.index[0].date()} -> {res.returns.index[-1].date()})"
        )

    head = results["btcregime_qqq"]
    # headline warmup: exactly 3 abstention rows before the first target
    # (BTC SMA50 calendar warmup; first valid target week starts
    # 2014-11-10, first earned return 2014-11-11)
    assert int(head.B.isna().all(axis=1).sum()) == 3
    assert head.returns.index[0] == pd.Timestamp("2014-11-11")

    # --- validated standalone numbers (2026-10-22, sane bounds) ----------
    c, s, d = _stats_from_returns(head.returns)
    assert abs(c - 0.1814) < 0.02 and abs(s - 1.42) < 0.15, (c, s)
    assert abs(d - (-0.1636)) < 0.02, d
    cb, sb_, db = _stats_from_returns(results["qqq_buyhold"].returns)
    # the gate's whole point: Sharpe above buy-and-hold, MaxDD ~halved
    assert s > sb_ + 0.3, (s, sb_)
    assert d > db + 0.10, (d, db)
    # single-condition controls sit between headline and buy-and-hold on DD
    _, _, d_sma = _stats_from_returns(results["btcregime_sma50_only"].returns)
    _, _, d_mom = _stats_from_returns(results["btcregime_mom20_only"].returns)
    assert db < d_mom < d_sma < d or db < d_sma < d, (d, d_sma, d_mom, db)
    # our SPY-gate control must NOT beat the BTC gate on Sharpe
    _, s_spy, _ = _stats_from_returns(results["spygate_qqq_spy50"].returns)
    assert s_spy < s, (s_spy, s)

    # --- determinism -------------------------------------------------------
    again = BtcRegime.from_registry("btcregime_qqq").run()
    assert np.allclose(again.returns.values, head.returns.values)
    assert np.allclose(again.equity.values, head.equity.values)

    print("ALL TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
