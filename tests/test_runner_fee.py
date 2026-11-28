#!/usr/bin/env python3
"""CI test for the runner declared-fee fix (fix-triage (a), 2026-11-19).

Background: the runner computed its summary stats frictionless from B/X
and ignored ``res.fee``, so every fee-declaring strategy printed
gross-of-cost figures while ``res.equity`` (AlgoResult._recalculate) was
net. ``run_algo`` now nets the declared fee out of daily returns via
``_apply_declared_fee``, reusing the result.py convention
(``|to_rebalance(B, X)| * fee`` per rebalance, subtracted from that
day's return).

Dual modes (2026-11-20, Track 5, Maulin's direction): each fee-declaring
strategy ships BOTH variants as first-class registry modes — the plain
mode is gross (``res.fee`` = 0) and the ``<mode>_net`` twin charges the
declared fee. The runner needs no change: it applies ``res.fee`` as
declared. This file also covers the twin mechanism (registry twins exist,
construction normalizes to the base mode, ``res.fee`` is 0 / declared per
variant) for the six fee-declaring strategies, and that the two fee-0
strategies (hec, tqxminimom) carry no twins.

Validates:
  - Fee 0 / None / all-zero Series returns the input Series unchanged
    (fee-0 strategies are bit-identical to before)
  - Hand-computed fee on a flat-price flip: |dB| = 1.0 -> cost = fee
  - Per-asset Series fee charges each leg at its own rate
  - Parity with AlgoResult: runner net returns match res.r (the
    AlgoResult fee path) to 1e-12 on a moving-price case
  - Warmup NaN rows introduce no NaN returns and add no rows
  - Daily return factor is floored at 1e-10 like AlgoResult
  - A leg the fee Series does not cover (runner-added BIL/CASH)
    contributes 0, matching AlgoResult
  - Fee twins: every fee-declaring mode has a `<mode>_net` twin sharing
    the base config; construction normalizes to the base mode with
    `net_of_fee` set; plain modes declare fee 0 and net modes the
    declared fee (erptiming + finrl verified end-to-end via run())
  - Fee-0 strategies (hec, tqxminimom) have no `_net` twins

Run: python3 tests/test_runner_fee.py
Exit 0 = pass. Any failure prints the error, exit 1.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np
import pandas as pd

from result import AlgoResult
from run_all_strategies import _apply_declared_fee, _portfolio_returns


def _flat_case():
    idx = pd.bdate_range("2024-01-01", periods=4)
    B = pd.DataFrame({"A": [1.0, 0.5, 0.5, 1.0], "B": [0.0, 0.5, 0.5, 0.0]}, index=idx)
    X = pd.DataFrame(np.ones((4, 2)), index=idx, columns=["A", "B"])
    rets = _portfolio_returns(B, X)  # all 0.0 (flat prices), index rows 1..3
    return B, X, rets


def test_fee_zero_identity():
    _, _, rets = _flat_case()
    for fee in (0.0, None, pd.Series(0.0, index=["A", "B"]), {"A": 0.0, "B": 0.0}):
        out = _apply_declared_fee(rets, *_flat_case()[:2], fee)
        assert out is rets, f"fee {fee!r} must return rets unchanged"


def test_flat_flip_hand_computed():
    B, X, rets = _flat_case()
    # X flat -> to_rebalance D[t] = B[t] - B[t-1]: 01-02 |D|=1.0,
    # 01-03 0, 01-04 |D|=1.0. (rets keeps its row-0 0.0: the all-NaN
    # shifted row sums to 0.0 under skipna, so dropna drops nothing.)
    out = _apply_declared_fee(rets, B, X, 0.001)
    assert list(out.index) == list(rets.index), "index must not change"
    assert abs(out.loc["2024-01-01"] - 0.0) < 1e-15, out.loc["2024-01-01"]
    assert abs(out.loc["2024-01-02"] - (-0.001)) < 1e-15, out.loc["2024-01-02"]
    assert abs(out.loc["2024-01-03"] - 0.0) < 1e-15, out.loc["2024-01-03"]
    assert abs(out.loc["2024-01-04"] - (-0.001)) < 1e-15, out.loc["2024-01-04"]
    # Series fee, uniform and per-asset
    out_s = _apply_declared_fee(rets, B, X, pd.Series({"A": 0.001, "B": 0.001}))
    pd.testing.assert_series_equal(out, out_s)
    out_pa = _apply_declared_fee(rets, B, X, pd.Series({"A": 0.001, "B": 0.002}))
    # 01-02: 0.5*0.001 + 0.5*0.002 = 0.0015
    assert abs(out_pa.loc["2024-01-02"] - (-0.0015)) < 1e-15, out_pa.loc["2024-01-02"]


def test_parity_with_algoresult():
    rng = np.random.default_rng(11)
    idx = pd.bdate_range("2020-01-01", periods=120)
    X = pd.DataFrame(1.0 + rng.normal(0, 0.01, (120, 2)), index=idx, columns=["A", "B"]).clip(lower=0.95)
    w = rng.random((120, 2))
    w = w / w.sum(axis=1, keepdims=True)
    B = pd.DataFrame(w, index=idx, columns=["A", "B"])
    fee = 0.001
    res = AlgoResult(X.copy(), B.copy())
    res.fee = fee
    rets = _portfolio_returns(B, X)
    net = _apply_declared_fee(rets, B, X, res.fee)
    # res.r is the daily return FACTOR (1 + return), net of the same fee.
    expected = res.r.reindex(net.index) - 1.0
    pd.testing.assert_series_equal(net, expected, check_exact=False, rtol=0, atol=1e-12)


def test_warmup_nan_no_nan_no_extra_rows():
    idx = pd.bdate_range("2024-01-01", periods=5)
    B = pd.DataFrame(
        {"A": [np.nan, np.nan, 1.0, 0.5, 0.5], "B": [np.nan, np.nan, 0.0, 0.5, 0.5]},
        index=idx,
    )
    X = pd.DataFrame(np.ones((5, 2)), index=idx, columns=["A", "B"])
    rets = _portfolio_returns(B, X)
    out = _apply_declared_fee(rets, B, X, 0.001)
    assert list(out.index) == list(rets.index), "no rows may be added"
    assert np.isfinite(out).all(), "no NaN may be introduced by the fee"


def test_factor_floor():
    idx = pd.bdate_range("2024-01-01", periods=3)
    # A crashes ~100% on 01-02 while held, and B flips 100% A -> B at
    # the 01-02 close: gross -0.9999 plus 2.0 traded notional x 1% fee
    # = -1.0199, factor -0.0199 -> clipped to 1e-10 like AlgoResult.
    B = pd.DataFrame({"A": [1.0, 0.0, 0.0], "B": [0.0, 1.0, 1.0]}, index=idx)
    X = pd.DataFrame({"A": [1.0, 0.0001, 1.0], "B": [1.0, 1.0, 1.0]}, index=idx)
    rets = _portfolio_returns(B, X)
    out = _apply_declared_fee(rets, B, X, 0.01)
    assert (1.0 + out >= 1e-10).all(), "daily factor must stay >= 1e-10"
    assert out.loc["2024-01-02"] == 1e-10 - 1.0, out.loc["2024-01-02"]
    assert abs(out.loc["2024-01-03"] - 0.0) < 1e-15, out.loc["2024-01-03"]


def test_uncovered_leg_contributes_zero():
    B, X, rets = _flat_case()
    B2 = B.copy()
    B2["BIL"] = [0.0, 0.0, 0.5, 0.5]
    B2["A"] = [1.0, 0.5, 0.25, 0.5]
    B2["B"] = [0.0, 0.5, 0.25, 0.0]
    X2 = X.copy()
    X2["BIL"] = 1.0
    fee = pd.Series({"A": 0.001, "B": 0.001})  # no BIL entry, like res.fee
    out = _apply_declared_fee(rets, B2, X2, fee)
    # Only A/B legs are charged; the BIL leg is ignored, as in AlgoResult.
    out_no_bil = _apply_declared_fee(rets, B2[["A", "B"]], X2[["A", "B"]], fee)
    pd.testing.assert_series_equal(out, out_no_bil)


# ---------------------------------------------------------------------------
# Dual fee modes (2026-11-20): plain = gross, `<mode>_net` = declared fee.
# ---------------------------------------------------------------------------
# (module, class, registry attr, MODES key, {base mode: declared fee})
_FEE_STRATEGIES = [
    (
        "strategy_erptiming",
        "ERPTiming",
        "ERP_MODE_REGISTRY",
        "ERPTiming",
        {m: 0.0002 for m in ("erp_gap_binary", "erp_gap_scaled", "erp_ey_value", "erp_gap_mom")},
    ),
    (
        "strategy_rosaa",
        "Rosaa",
        "ROSAA_MODE_REGISTRY",
        "Rosaa",
        {
            m: 0.001
            for m in (
                "rosaa_saa",
                "rosaa_taa_te2",
                "rosaa_taa_te4",
                "rosaa_taa_te2_momonly",
                "rosaa_taa_te2_lowbetaonly",
                "rosaa_taa_te4_lowbetaonly",
            )
        },
    ),
    (
        "strategy_sector_miao",
        "MiaoOnlineEnsemble",
        "MIAO_MODE_REGISTRY",
        "MiaoOnlineEnsemble",
        {"miao_top1": 0.0002, "miao_longshort": 0.0002},
    ),
    (
        "strategy_gayedvix2",
        "GayedVix2",
        "GAYEDVIX2_MODE_REGISTRY",
        "GayedVix2",
        {
            m: 0.0005
            for m in (
                "gayedvix2_rolling72",
                "gayedvix2_rolling60",
                "gayedvix2_fixed3312",
                "gayedvix2_dollarneutral",
            )
        },
    ),
    (
        "strategy_brodt_regime",
        "BrodtRegimeTiming",
        "BRODT_MODE_REGISTRY",
        "BrodtRegimeTiming",
        {"brodt_top3_ew": 0.0015, "brodt_proportional": 0.0015, "brodt_longshort": 0.0015},
    ),
    (
        "strategy_finrl",
        "FinRLAlgo",
        "MODE_REGISTRY",
        "FinRLAlgo",
        {"finrl_ppo_dj": 0.001, "finrl_ppo_etf": 0.0002},
    ),
]


def _load_fee_strategy(entry):
    mod_name, cls_name, reg_attr, _, _ = entry
    mod = __import__(mod_name)
    return mod, getattr(mod, cls_name), getattr(mod, reg_attr)


def test_fee_twins_exist():
    for entry in _FEE_STRATEGIES:
        mod, cls, reg = _load_fee_strategy(entry)
        _, _, _, modes_key, fees = entry
        modes = mod.MODES[modes_key]
        assert set(modes) == set(reg), f"{cls.__name__}: MODES != registry keys"
        for base, _fee in fees.items():
            assert base in reg, f"{cls.__name__}: base mode {base} missing from registry"
            twin = base + "_net"
            assert twin in reg, f"{cls.__name__}: twin {twin} missing from registry"
            assert twin in modes, f"{cls.__name__}: twin {twin} missing from MODES"
            # Twin shares the base config exactly except the twin markers.
            twin_cfg = {k: v for k, v in reg[twin].items() if k not in ("net_of_fee", "base_mode")}
            assert twin_cfg == reg[base], f"{cls.__name__}: twin {twin} config drifted from {base}"
            assert reg[twin]["net_of_fee"] is True, f"{cls.__name__}: twin {twin} must set net_of_fee"
            assert reg[twin]["base_mode"] == base, f"{cls.__name__}: twin {twin} must point at {base}"
            assert "net_of_fee" not in reg[base], f"{cls.__name__}: base {base} must not set net_of_fee"


def test_fee_twin_construction():
    for entry in _FEE_STRATEGIES:
        mod, cls, reg = _load_fee_strategy(entry)
        _, _, _, _, fees = entry
        for base in fees:
            plain = cls.from_registry(base)
            assert plain.net_of_fee is False, f"{cls.__name__} {base}: plain must not charge a fee"
            assert plain.mode == base, f"{cls.__name__} {base}: plain mode must be {base}"
            net = cls.from_registry(base + "_net")
            assert net.net_of_fee is True, f"{cls.__name__} {base}_net: twin must charge a fee"
            # Engine sees the base mode: identical rule, only cost differs.
            assert net.mode == base, f"{cls.__name__} {base}_net: engine mode must be {base}"
            for attr in ("cfg", "config", "spec"):
                if hasattr(plain, attr) and hasattr(net, attr):
                    pc, nc = getattr(plain, attr), getattr(net, attr)
                    if isinstance(pc, dict) and isinstance(nc, dict):
                        # Brodt stores the passed registry entry (twin
                        # markers included); compare the engine keys only.
                        drop = ("net_of_fee", "base_mode")
                        pc = {k: v for k, v in pc.items() if k not in drop}
                        nc = {k: v for k, v in nc.items() if k not in drop}
                    assert pc == nc, f"{cls.__name__} {base}_net: engine {attr} must equal the base mode's"


def test_fee_zero_strategies_have_no_twins():
    # hec declares tcost_bps = 0 and tqxminimom fee_bps = 0: net == gross,
    # so no `_net` twin exists for them by design.
    import strategy_sector_hec as hec
    import strategy_tqxminimom as tqx

    assert hec.HEC_MODE_REGISTRY["hec_macro"]["tcost_bps"] == 0.0
    assert not [m for m in hec.HEC_MODE_REGISTRY if m.endswith("_net")]
    assert not [m for m in hec.MODES["HECMacroSector"] if m.endswith("_net")]
    for mode, cfg in tqx.TQXMINIMOM_MODE_REGISTRY.items():
        assert cfg.get("fee_bps", 0.0) == 0.0, f"tqx {mode}: fee_bps must be 0"
        assert not mode.endswith("_net")
    assert not [m for m in tqx.MODES["TQXMiniMom"] if m.endswith("_net")]


def _fee_scalar(fee):
    """Reduce res.fee to a scalar: the AlgoResult fee setter broadcasts
    any scalar into a per-asset Series, so `res.fee == x` is a boolean
    Series (ambiguous truth value). Assert uniformity, then return the
    single value."""
    if isinstance(fee, pd.Series):
        vals = fee.unique()
        assert len(vals) == 1, f"fee Series must be uniform, got {fee.to_dict()}"
        return float(vals[0])
    return float(fee)


def test_res_fee_per_mode_erptiming_finrl():
    # End-to-end res.fee check on the two cheapest strategies (monthly
    # CSV / local weight parquets; no heavy fits). The other four files'
    # fee lines are covered by the post-change runner trials.
    import strategy_erptiming as erp
    import strategy_finrl as finrl

    for base, fee in _FEE_STRATEGIES[0][4].items():
        assert _fee_scalar(erp.ERPTiming.from_registry(base).run().fee) == 0.0, f"erptiming {base} must be gross"
        assert _fee_scalar(erp.ERPTiming.from_registry(base + "_net").run().fee) == fee, (
            f"erptiming {base}_net must declare {fee}"
        )
    for base, fee in _FEE_STRATEGIES[5][4].items():
        assert _fee_scalar(finrl.FinRLAlgo.from_registry(base).run().fee) == 0.0, f"finrl {base} must be gross"
        assert _fee_scalar(finrl.FinRLAlgo.from_registry(base + "_net").run().fee) == fee, (
            f"finrl {base}_net must declare {fee}"
        )


if __name__ == "__main__":
    tests = [
        test_fee_zero_identity,
        test_flat_flip_hand_computed,
        test_parity_with_algoresult,
        test_warmup_nan_no_nan_no_extra_rows,
        test_factor_floor,
        test_uncovered_leg_contributes_zero,
        test_fee_twins_exist,
        test_fee_twin_construction,
        test_fee_zero_strategies_have_no_twins,
        test_res_fee_per_mode_erptiming_finrl,
    ]
    failed = 0
    for t in tests:
        try:
            t()
            print(f"PASS {t.__name__}")
        except Exception as e:
            failed += 1
            print(f"FAIL {t.__name__}: {type(e).__name__}: {e}")
    print(f"{len(tests) - failed}/{len(tests)} passed")
    sys.exit(1 if failed else 0)
