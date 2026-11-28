#!/usr/bin/env python3
"""CI-style test for research/sandbox/sandbox_strategy_vermeulen_100d.py
(Vermeulen ACS ladder at the 100-day horizon, sandbox, Nov 2026).

Validates:
  - The four real-ETF modes construct via from_registry() and the
    declared MODES match the registry.
  - DATA_SOURCES declared and SELF_LOADING set (declare-then-use).
  - The control modes reproduce the 2026-11-22 horizon-sweep figures
    exactly (frozen Nov 19, 2026 panel): v150_spy published window
    13.06% / 0.92 / -22.43%, v150_spy_asymexit20 published 11.54% /
    0.90 / -19.39%, v100_spy published 10.82% / 0.80 / -21.30%.
  - The new mode v100_spy_asymexit20 runs end-to-end and reproduces
    its graded figures (published 10.84% / 0.86 / -20.96%).
  - The proxy grading modes run through the sibling class, the
    controls reproduce the trial / from-1995 slice figures, and the
    new p_spx_100d_asymexit20 reproduces its graded figures
    (pre-2008 6.36% / 0.61 / -24.82%; overlap 10.31% / 0.86 / -20.58%).
  - Runner contract: B rows sum to 1 and B is trimmed to the first
    selection date (no zero-filled warmup).
  - Hybrid extension (2026-11-24): the ten hybrid modes (5 real +
    5 proxy) construct via VermeulenACSHybrid.from_registry(),
    reproduce their graded figures, and satisfy the combiners'
    structural invariants (H1 = exact mean of the parents' B;
    H2 rung = max of the parents' rungs; H3/H4 state-machine
    transition rules; H5 equity weight never exceeds H1's).
  - Exit-combo extension (2026-11-24): the 32 exit-combo modes
    (8 combos x 2 bases x 2 panels) construct via
    VermeulenACSExitCombo.from_registry(), reproduce their
    graded figures (real published window; proxy pre-2008 and
    full-1987 windows), keep the B contract, and satisfy the
    state-machine invariants (X6 equity weights in {0, 0.5, 1};
    X2/X5 hold equity at a decision date only when the equity
    rung passes BOTH the 100d and 150d tests there — for X2,
    on continuation dates).

Run: python3 tests/test_vermeulen_100d.py
Exit 0 = pass. Any failure prints the error, exit 1.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "research", "sandbox"))

import sandbox_strategy_vermeulen_100d as v100  # noqa: E402

PUBLISHED_START = "2008-01-31"
PUBLISHED_END = "2026-08-31"

REAL_EXPECTED_PUBLISHED = {
    "v100_spy": (0.1082, 0.80, -0.2130),
    "v100_spy_asymexit20": (0.1084, 0.86, -0.2096),
    "v150_spy": (0.1306, 0.92, -0.2243),
    "v150_spy_asymexit20": (0.1154, 0.90, -0.1939),
}

PROXY_EXPECTED = {
    # mode: {window: (cagr, sharpe, maxdd)} — proxy conventions
    "p_spx_100d": {"pre2008": (0.0659, 0.57, -0.2095)},
    "p_spx_100d_asymexit20": {
        "pre2008": (0.0636, 0.61, -0.2482),
        "overlap": (0.1031, 0.86, -0.2058),
    },
    "p_spx_150d": {
        "pre2008": (0.1119, 0.88, -0.2025),
        "overlap": (0.0987, 0.76, -0.2011),
    },
}

HYBRID_REAL_EXPECTED_PUBLISHED = {
    "v100150_blend5050": (0.1202, 0.90, -0.1960),
    "v100150_agreement": (0.1035, 0.78, -0.2158),
    "v100150_fastin_slowout": (0.1256, 0.90, -0.2556),
    "v100150_slowin_fastout": (0.1170, 0.85, -0.2021),
    "v100150_blend5050_asymexit20": (0.0822, 0.72, -0.1839),
}

EXIT_REAL_EXPECTED_PUBLISHED = {
    "v150_spy_exit50d": (0.0941, 0.71, -0.2353),
    "v150_spy_exiteither100": (0.1112, 0.81, -0.2243),
    "v150_spy_exitslope": (0.1268, 0.85, -0.2243),
    "v150_spy_exitconfirm2": (0.1244, 0.81, -0.3372),
    "v150_spy_exithyst": (0.1115, 0.82, -0.2243),
    "v150_spy_exitstaged": (0.1215, 0.89, -0.2243),
    "v150_spy_exitvix": (0.1205, 0.86, -0.2243),
    "v150_spy_exitdd10": (0.1306, 0.92, -0.2243),
    "v100_spy_exit50d": (0.0873, 0.68, -0.2473),
    "v100_spy_exiteither100": (0.1075, 0.80, -0.2130),
    "v100_spy_exitslope": (0.1091, 0.75, -0.3372),
    "v100_spy_exitconfirm2": (0.1108, 0.75, -0.3372),
    "v100_spy_exithyst": (0.1102, 0.82, -0.2130),
    "v100_spy_exitstaged": (0.1218, 0.90, -0.2104),
    "v100_spy_exitvix": (0.1034, 0.77, -0.2130),
    "v100_spy_exitdd10": (0.1082, 0.80, -0.2130),
}

EXIT_PROXY_EXPECTED = {
    # mode: {window: (cagr, sharpe, maxdd)} — proxy conventions;
    # windows: pre2008 = 1995->2007, full1987 = 1987-03-02->2026-11-19
    "p_spx_150d_exit50d": {"pre2008": (0.1072, 0.91, -0.1384), "full1987": (0.0812, 0.69, -0.2322)},
    "p_spx_150d_exiteither100": {"pre2008": (0.0973, 0.79, -0.2025), "full1987": (0.0814, 0.65, -0.3324)},
    "p_spx_150d_exitslope": {"pre2008": (0.1309, 0.96, -0.2025), "full1987": (0.1053, 0.77, -0.3324)},
    "p_spx_150d_exitconfirm2": {"pre2008": (0.1253, 0.91, -0.1934), "full1987": (0.0946, 0.67, -0.3392)},
    "p_spx_150d_exithyst": {"pre2008": (0.0865, 0.73, -0.2112), "full1987": (0.0793, 0.64, -0.3324)},
    "p_spx_150d_exitstaged": {"pre2008": (0.0995, 0.82, -0.2025), "full1987": (0.0854, 0.68, -0.3324)},
    "p_spx_150d_exitvix": {"pre2008": (0.1092, 0.86, -0.2025), "full1987": (0.0861, 0.67, -0.3324)},
    "p_spx_150d_exitdd10": {"pre2008": (0.1119, 0.88, -0.2025), "full1987": (0.0910, 0.70, -0.3324)},
    "p_spx_100d_exit50d": {"pre2008": (0.0711, 0.64, -0.1740), "full1987": (0.0726, 0.63, -0.2470)},
    "p_spx_100d_exiteither100": {"pre2008": (0.0659, 0.57, -0.2095), "full1987": (0.0750, 0.61, -0.3324)},
    "p_spx_100d_exitslope": {"pre2008": (0.1051, 0.81, -0.2025), "full1987": (0.0896, 0.66, -0.3392)},
    "p_spx_100d_exitconfirm2": {"pre2008": (0.0969, 0.73, -0.1934), "full1987": (0.0838, 0.61, -0.3392)},
    "p_spx_100d_exithyst": {"pre2008": (0.0739, 0.64, -0.2050), "full1987": (0.0753, 0.61, -0.3324)},
    "p_spx_100d_exitstaged": {"pre2008": (0.0873, 0.73, -0.2025), "full1987": (0.0822, 0.66, -0.3324)},
    "p_spx_100d_exitvix": {"pre2008": (0.0659, 0.57, -0.2095), "full1987": (0.0736, 0.59, -0.3324)},
    "p_spx_100d_exitdd10": {"pre2008": (0.0659, 0.57, -0.2095), "full1987": (0.0754, 0.61, -0.3324)},
}

HYBRID_PROXY_EXPECTED = {
    # mode: {window: (cagr, sharpe, maxdd)} — proxy conventions
    "p_spx_100150_blend5050": {
        "pre2008": (0.0892, 0.75, -0.2025),
        "overlap": (0.0978, 0.78, -0.2088),
    },
    "p_spx_100150_agreement": {
        "pre2008": (0.0819, 0.70, -0.2050),
        "overlap": (0.0863, 0.70, -0.2165),
    },
    "p_spx_100150_fastin_slowout": {
        "pre2008": (0.1005, 0.80, -0.2238),
        "overlap": (0.0985, 0.76, -0.2237),
    },
    "p_spx_100150_slowin_fastout": {
        "pre2008": (0.1018, 0.83, -0.2025),
        "overlap": (0.0857, 0.68, -0.3086),
    },
    "p_spx_100150_blend5050_asymexit20": {
        "pre2008": (0.0759, 0.77, -0.1444),
        "overlap": (0.0693, 0.66, -0.1893),
    },
}


def _close(got, target, tol_cagr=0.0015, tol_sharpe=0.02, tol_dd=0.0015):
    return (
        abs(got[0] - target[0]) <= tol_cagr
        and abs(got[1] - target[1]) <= tol_sharpe
        and abs(got[2] - target[2]) <= tol_dd
    )


def main():
    # 1. Registry + declaration
    assert list(v100.MODE_REGISTRY) == [
        "v100_spy",
        "v100_spy_asymexit20",
        "v150_spy",
        "v150_spy_asymexit20",
    ], f"unexpected modes: {list(v100.MODE_REGISTRY)}"
    assert v100.MODES == {
        "VermeulenACS100d": list(v100.MODE_REGISTRY),
        "VermeulenACSHybrid": list(v100.HYBRID_MODE_REGISTRY) + list(v100.PROXY_HYBRID_MODE_REGISTRY),
        "VermeulenACSExitCombo": list(v100.EXIT_MODE_REGISTRY) + list(v100.PROXY_EXIT_MODE_REGISTRY),
    }
    assert v100.VermeulenACS100d.SELF_LOADING is True
    assert v100.DATA_SOURCES["csv"] == ["taa_prices.csv"]
    assert os.path.exists(v100.PRICES_PATH), "taa_prices.csv missing"

    # 2. Real-ETF modes: construction, run, figures, B contract
    for mode, target in REAL_EXPECTED_PUBLISHED.items():
        algo = v100.VermeulenACS100d.from_registry(mode)
        res = algo.run()
        pub = v100._window_stats_real(res.equity, PUBLISHED_START, PUBLISHED_END)
        assert _close(pub, target), f"{mode} published {pub} != {target}"
        row_sums = res.B.sum(axis=1)
        assert ((row_sums - 1.0).abs() < 1e-9).all(), f"{mode}: B rows do not sum to 1"
        assert res.B.index.min() == algo._last_rung.index.min(), f"{mode}: B not trimmed to first selection"
        print(f"  {mode}: published {pub[0]:+.2%}/{pub[1]:.2f}/{pub[2]:.2%} OK")

    # 3. Proxy grading modes through the sibling class
    for mode, windows in PROXY_EXPECTED.items():
        if mode in v100.PROXY_NEW_CONFIGS:
            algo = v100.VermeulenProxyHorizons(mode=mode, config=v100.PROXY_NEW_CONFIGS[mode])
        else:
            algo = v100.VermeulenProxyHorizons.from_registry(mode)
        eq = algo.run().equity
        got = {
            "pre2008": v100._window_stats_proxy(eq, v100.W1995_START, v100.PRE2008_END),
            "overlap": v100._window_stats_proxy(eq, v100.OVERLAP_START, PUBLISHED_END),
        }
        for win, target in windows.items():
            assert _close(got[win], target), f"{mode} {win} {got[win]} != {target}"
            print(f"  {mode} {win}: {got[win][0]:+.2%}/{got[win][1]:.2f}/{got[win][2]:.2%} OK")

    # 4. Hybrid modes: figures, B contract, combiner invariants
    import numpy as np

    for panel, registry, hier in [
        ("real", v100.HYBRID_MODE_REGISTRY, v100.HIERARCHY_SPY),
        ("proxy", v100.PROXY_HYBRID_MODE_REGISTRY, ["SPX", "LTT", "DXY", "IDXY", "BIL"]),
    ]:
        B100, B150, _ = v100._parent_frames(panel, hier)
        r100 = v100._rung_index(B100, hier)
        r150 = v100._rung_index(B150, hier)
        results = {}
        for mode in registry:
            algo = v100.VermeulenACSHybrid.from_registry(mode)
            res = algo.run()
            results[mode] = res
            row_sums = res.B.sum(axis=1)
            assert ((row_sums - 1.0).abs() < 1e-9).all(), f"{mode}: B rows do not sum to 1"
            assert res.B.index.min() == B100.index.min(), f"{mode}: B not trimmed to first both-invested date"
        # H1 is exactly the mean of the parents' decision weights
        h1 = results[[m for m in registry if m.endswith("blend5050")][0]].B
        assert np.allclose(h1.to_numpy(), (0.5 * B100 + 0.5 * B150).to_numpy()), f"{panel}: H1 != mean of parents"
        # H2 rung = max (safer) of the parents' rungs, every day
        h2 = results[[m for m in registry if m.endswith("_agreement")][0]].B
        assert (v100._rung_index(h2, hier) == np.maximum(r100, r150)).all(), f"{panel}: H2 rung != max(parents)"
        # H3/H4 state machines: a move to a riskier rung adopts the
        # entry parent's rung that day; a move to a safer rung
        # adopts the exit parent's rung that day.
        for suffix, entry_r, exit_r in [
            ("fastin_slowout", r100, r150),
            ("slowin_fastout", r150, r100),
        ]:
            h = v100._rung_index(results[[m for m in registry if m.endswith(suffix)][0]].B, hier)
            d = h.diff().fillna(0)
            for t in h.index[d < 0]:  # moved riskier -> entry parent's rung
                assert h.at[t] == entry_r.at[t], f"{panel} {suffix}: riskier move at {t} != entry parent rung"
            for t in h.index[d > 0]:  # moved safer -> exit parent's rung
                assert h.at[t] == exit_r.at[t], f"{panel} {suffix}: safer move at {t} != exit parent rung"
        # H5 never holds more equity than H1, and parks the
        # difference in the terminal cash rung
        h5 = results[[m for m in registry if m.endswith("blend5050_asymexit20")][0]].B
        assert (h5[hier[0]] <= h1[hier[0]] + 1e-12).all(), f"{panel}: H5 equity weight exceeds H1"
        assert (h5[hier[-1]] >= h1[hier[-1]] - 1e-12).all(), f"{panel}: H5 cash weight below H1"
        print(f"  hybrids {panel}: invariants OK")

    for mode, target in HYBRID_REAL_EXPECTED_PUBLISHED.items():
        res = v100.VermeulenACSHybrid.from_registry(mode).run()
        pub = v100._window_stats_real(res.equity, PUBLISHED_START, PUBLISHED_END)
        assert _close(pub, target), f"{mode} published {pub} != {target}"
        print(f"  {mode}: published {pub[0]:+.2%}/{pub[1]:.2f}/{pub[2]:.2%} OK")

    for mode, windows in HYBRID_PROXY_EXPECTED.items():
        eq = v100.VermeulenACSHybrid.from_registry(mode).run().equity
        got = {
            "pre2008": v100._window_stats_proxy(eq, v100.W1995_START, v100.PRE2008_END),
            "overlap": v100._window_stats_proxy(eq, v100.OVERLAP_START, PUBLISHED_END),
        }
        for win, target in windows.items():
            assert _close(got[win], target), f"{mode} {win} {got[win]} != {target}"
            print(f"  {mode} {win}: {got[win][0]:+.2%}/{got[win][1]:.2f}/{got[win][2]:.2%} OK")

    # 5. Exit-combo modes: figures, B contract, state invariants
    for mode, target in EXIT_REAL_EXPECTED_PUBLISHED.items():
        algo = v100.VermeulenACSExitCombo.from_registry(mode)
        res = algo.run()
        pub = v100._window_stats_real(res.equity, PUBLISHED_START, PUBLISHED_END)
        assert _close(pub, target), f"{mode} published {pub} != {target}"
        row_sums = res.B.sum(axis=1)
        assert ((row_sums - 1.0).abs() < 1e-9).all(), f"{mode}: B rows do not sum to 1"
        assert set(algo._eq_weight.unique()) <= {0.0, 0.5, 1.0}, f"{mode}: equity weights outside {{0, 0.5, 1}}"
        print(f"  {mode}: published {pub[0]:+.2%}/{pub[1]:.2f}/{pub[2]:.2%} OK")

    for mode, windows in EXIT_PROXY_EXPECTED.items():
        algo = v100.VermeulenACSExitCombo.from_registry(mode)
        res = algo.run()
        row_sums = res.B.sum(axis=1)
        assert ((row_sums - 1.0).abs() < 1e-9).all(), f"{mode}: B rows do not sum to 1"
        got = {
            "pre2008": v100._window_stats_proxy(res.equity, v100.W1995_START, v100.PRE2008_END),
            "full1987": v100._window_stats_proxy(res.equity, "1987-03-02", v100.FULL_END),
        }
        for win, target in windows.items():
            assert _close(got[win], target), f"{mode} {win} {got[win]} != {target}"
            print(f"  {mode} {win}: {got[win][0]:+.2%}/{got[win][1]:.2f}/{got[win][2]:.2%} OK")

    # X6 staged: the equity weight actually uses the 0.5 step on
    # both panels/bases (otherwise the mode is mis-wired).
    for mode in ["v150_spy_exitstaged", "v100_spy_exitstaged", "p_spx_150d_exitstaged", "p_spx_100d_exitstaged"]:
        algo = v100.VermeulenACSExitCombo.from_registry(mode)
        algo.run()
        assert (algo._eq_weight == 0.5).any(), f"{mode}: staged half-step never used"
    # X2/X5: equity is held at a decision date only if the equity
    # rung passes BOTH parents' tests there (X2: on continuation
    # dates; X5: on every held date, entries included). A parent
    # holds the equity rung at t iff the rung passes its test.
    for panel, registry, hier in [
        ("real", v100.EXIT_MODE_REGISTRY, v100.HIERARCHY_SPY),
        ("proxy", v100.PROXY_EXIT_MODE_REGISTRY, ["SPX", "LTT", "DXY", "IDXY", "BIL"]),
    ]:
        B100, B150, _ = v100._parent_frames(panel, hier)
        eq = hier[0]
        for mode in registry:
            if not (mode.endswith("exithyst") or mode.endswith("exiteither100")):
                continue
            algo = v100.VermeulenACSExitCombo.from_registry(mode)
            algo.run()
            w = algo._eq_weight
            b100 = B100[eq].reindex(w.index, method="ffill")
            b150 = B150[eq].reindex(w.index, method="ffill")
            for i, t in enumerate(w.index):
                if w.iloc[i] <= 0:
                    continue
                if mode.endswith("exiteither100") and (i == 0 or w.iloc[i - 1] <= 0):
                    continue  # X2 entries follow the base rule alone
                assert b100.at[t] > 0 and b150.at[t] > 0, f"{mode}: equity held at {t} without both tests passing"
        print(f"  exit-combo invariants {panel}: OK")

    print("test_vermeulen_100d: ALL PASS")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except AssertionError as exc:
        print(f"test_vermeulen_100d: FAIL — {exc}")
        sys.exit(1)
