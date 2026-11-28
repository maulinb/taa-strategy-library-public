#!/usr/bin/env python3
"""Tests for strategy_etfrot (QuantifiedStrategies ETF rotation promotion).

Covers: registry/mode structure and per-mode ticker roles,
self-loading declarations, the rule's invariants (single winner at
100%, fully invested after warmup, winner = argmax trailing return),
last-trading-day month-end rebalances (the S2.2 promotion fix:
holiday month-ends such as 2004-05-31 are signal months, not cash
months), determinism, standalone stats vs the validated numbers
(full window and the endpoint-matched source window), and the
runner encoding (runner-recomputed equity == standalone net equity,
value for value).

Run: python3 tests/test_etfrot.py
"""

import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from strategy_etfrot import (  # noqa: E402
    ETFROT_MODE_REGISTRY,
    MODE_REGISTRY,
    UNIVERSE,
    Etfrot,
    _load_panel,
)
from trading_calendar import month_end  # noqa: E402


def _stats(eq):
    n = len(eq)
    yrs = n / 252.0
    cagr = float(eq.iloc[-1] ** (1 / yrs) - 1)
    r = eq.pct_change().dropna()
    sharpe = float(r.mean() / r.std(ddof=0) * math.sqrt(252))
    maxdd = float((eq / eq.cummax() - 1).min())
    return cagr, sharpe, maxdd


def main():
    # --- registry structure -------------------------------------------
    assert MODE_REGISTRY is ETFROT_MODE_REGISTRY
    assert set(MODE_REGISTRY) == {"etfrot_3m", "etfrot_1m"}
    for key, cfg in MODE_REGISTRY.items():
        assert set(cfg["tickers"].values()) == set(UNIVERSE), key
        assert cfg["tickers"]["us_equity"] == "SPY", key
        assert cfg["tickers"]["long_bonds"] == "TLT", key
        assert cfg["tickers"]["em_equity"] == "EEM", key
        a = Etfrot.from_registry(key)
        assert a.mode == key
        assert a.lookback_months == cfg["lookback_months"]
        # from_registry / __init__ must copy, never alias the registry
        assert a.config is not cfg
        assert a.config["tickers"] is not cfg["tickers"]
    assert Etfrot.from_registry("etfrot_3m").lookback_months == 3
    assert Etfrot.from_registry("etfrot_1m").lookback_months == 1
    try:
        Etfrot.from_registry("nope")
        raise AssertionError("unknown mode must raise")
    except ValueError:
        pass

    # --- self-loading declarations -------------------------------------
    assert Etfrot.SELF_LOADING is True
    import strategy_etfrot as se

    assert se.DATA_SOURCES["csv"] == ["taa_prices.csv"]
    from data.ensure_cache import ensure_cache

    p = ensure_cache("taa_prices.csv")
    assert os.path.exists(p), "taa_prices.csv cache missing"

    prices = _load_panel()
    assert list(prices.columns) == UNIVERSE
    assert str(prices.index.dtype) == "datetime64[ns]"
    assert prices["SPY"].first_valid_index() == pd.Timestamp("1993-01-29")
    assert prices["TLT"].first_valid_index() == pd.Timestamp("2002-07-30")
    assert prices["EEM"].first_valid_index() == pd.Timestamp("2003-04-14")

    head = Etfrot.from_registry("etfrot_3m").run()
    var = Etfrot.from_registry("etfrot_1m").run()

    # --- windows ---------------------------------------------------------
    assert len(head.equity) == 6061
    assert head.equity.index[0] == pd.Timestamp("2003-07-31")
    assert head.equity.index[-1] == pd.Timestamp("2026-10-22")
    assert len(var.equity) == 6105
    assert var.equity.index[0] == pd.Timestamp("2003-05-30")
    assert var.equity.index[-1] == pd.Timestamp("2026-10-22")
    for res in (head, var):
        assert np.isfinite(res.equity).all() and (res.equity > 0).all()
        assert res.B.index.equals(res.equity.index)
        assert res.X.index.equals(res.equity.index)

    # --- rule invariants on the real weights -----------------------------
    mc = month_end(prices, "last")
    for res, lb in ((head, 3), (var, 1)):
        W = res.weights
        assert list(W.columns) == UNIVERSE
        # fully invested at all times after warmup: exactly one winner
        # at 100% every day (no cash months - the S2.2 fix, see below)
        assert np.allclose(W.sum(axis=1), 1.0)
        assert (W > 1e-12).sum(axis=1).eq(1).all()
        assert set(np.unique(W.values)) <= {0.0, 1.0}
        # winner at a sampled signal month = argmax trailing return
        mom = mc / mc.shift(lb) - 1.0
        for t in (pd.Timestamp("2015-06-30"), pd.Timestamp("2020-03-31"), pd.Timestamp("2022-09-30")):
            held = W.loc[t]
            assert held.idxmax() == mom.loc[t].idxmax(), (t, lb)
            assert held.max() == 1.0
        # rebalances happen only on month-end label dates
        chg = W.diff().abs().sum(axis=1)
        chg_dates = chg.index[chg > 1e-12]
        assert len(chg_dates) > 50
        assert set(chg_dates) <= set(mc.index), "rebalance off month-end"

    # --- the S2.2 month-end fix -------------------------------------------
    # The sandbox read the raw price row on the last index date of each
    # month; in these months that date is a US holiday (all-NaN row), so
    # the sandbox invalidated the month and sat in cash. On the root
    # build every one of them is a normal invested signal month.
    for d in ("2004-05-31", "2010-05-31", "2013-03-29", "2018-03-30", "2021-05-31", "2024-03-29"):
        t = pd.Timestamp(d)
        assert head.weights.loc[t].sum() == 1.0, d
        assert var.weights.loc[t].sum() == 1.0, d

    # --- validated standalone numbers (root build, 2026-10-22) ------------
    # Sandbox (broken month-end rows): full 3m 12.92/0.75/-39.66,
    # 1m 8.99/0.57/-46.71; source window 3m 11.50/0.68, 1m 8.34/0.54.
    # Root differs only by the S2.2 month-end fix (spec S7).
    c, s, d = _stats(head.equity)
    print(f"etfrot_3m: CAGR={c:.2%} Sharpe={s:.2f} MaxDD={d:.2%}")
    assert abs(c - 0.1342) < 0.005 and abs(s - 0.77) < 0.03
    assert abs(d - (-0.3966)) < 0.005
    c2, s2, d2 = _stats(var.equity)
    print(f"etfrot_1m: CAGR={c2:.2%} Sharpe={s2:.2f} MaxDD={d2:.2%}")
    assert abs(c2 - 0.0900) < 0.005 and abs(s2 - 0.57) < 0.03
    assert abs(d2 - (-0.4679)) < 0.005
    # the paper's ordering must hold: 3m beats 1m on all three
    assert c > c2 and s > s2 and d > d2
    # endpoint-matched source window (article published 2026-03-02)
    for res, ec, es, ed in ((head, 0.1190, 0.69, -0.3966), (var, 0.0842, 0.54, -0.4679)):
        w = res.equity.loc["2006-01-01":"2026-02-27"]
        wc, ws, wd = _stats(w / w.iloc[0])
        assert abs(wc - ec) < 0.005 and abs(ws - es) < 0.03
        assert abs(wd - ed) < 0.005

    # --- runner accounting --------------------------------------------------
    # Synthetic single-column encoding: B = 1.0 on "ETFROT",
    # X = 1 + net daily return. The runner's (B.shift(1) * (X - 1))
    # reproduces the standalone net equity EXACTLY (see the in-loop
    # comment for why the shift is a no-op here).
    for res in (head, var):
        assert list(res.B.columns) == ["ETFROT"]
        assert list(res.X.columns) == ["ETFROT"]
        assert (res.B == 1.0).all().all()
        pr = (res.B.shift(1) * (res.X - 1.0)).sum(axis=1).dropna()
        eq_r = (1.0 + pr).cumprod()
        # B is the constant 1.0, so the runner's B.shift(1) is a
        # no-op except on the first row (whose NaN product sums to
        # 0.0 - and the standalone return that day is 0 anyway, no
        # executed position yet): eq_r equals the standalone equity
        # EXACTLY, value for value.
        assert len(eq_r) == len(res.equity)
        rel = float(np.abs(eq_r.values - res.equity.values).max() / res.equity.max())
        assert rel < 1e-9, f"runner accounting mismatch {rel}"

    # the two modes must DIFFER under runner accounting
    def _runner_cagr(res):
        pr = (res.B.shift(1) * (res.X - 1.0)).sum(axis=1).dropna()
        return _stats((1.0 + pr).cumprod())[0]

    assert abs(_runner_cagr(head) - _runner_cagr(var)) > 0.02

    # --- determinism -----------------------------------------------------------
    again = Etfrot.from_registry("etfrot_3m").run()
    assert np.allclose(again.equity.values, head.equity.values)
    assert np.allclose(again.weights.values, head.weights.values)

    print("ALL ETFROT TESTS PASSED")


if __name__ == "__main__":
    main()
