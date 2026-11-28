#!/usr/bin/env python3
"""CI test for research/sandbox/sandbox_strategy_eskewmom.py
(Expected Skewness & Momentum, MAX variant — Jacobs, Regele & Weber 2016).

Covers generic gates (import, registry, DATA_SOURCES, docstring) plus a
strategy-specific smoke run of one mode (eskew_reg_ew) with structural
assertions, and a run of the enhanced/weakened pair to confirm the
documented inversion ordering (enhanced < weakened) still holds.

Run: python3 tests/test_eskewmom.py
Exit 0 = pass. Any failure prints the error, exit 1.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "research", "sandbox"))

import sandbox_strategy_eskewmom as m


def _find_registry():
    for attr in dir(m):
        if attr == "MODE_REGISTRY" or (attr.endswith("_REGISTRY") and attr.isupper()):
            reg = getattr(m, attr)
            if isinstance(reg, dict) and reg:
                return attr, reg
    return None, None


def _find_algo_class():
    import inspect

    from algo import Algo

    cands = [getattr(m, attr) for attr in dir(m)]
    cands = [o for o in cands if inspect.isclass(o) and issubclass(o, Algo) and o is not Algo]
    if not cands:
        return None
    local = [c for c in cands if c.__module__ == m.__name__]
    pool = local or cands
    return pool[0]


def main():
    failures = []

    # --- Generic gate 1: registry exists and is non-empty ---
    reg_name, reg = _find_registry()
    if reg is None:
        failures.append("no MODE_REGISTRY (or *_REGISTRY) found")
        print("FAIL: no registry")
        return 1
    print(f"registry {reg_name}: {len(reg)} modes")
    expected_modes = {"eskew_enh_ew", "eskew_enh_vw", "eskew_weak_ew", "eskew_reg_ew"}
    if set(reg) != expected_modes:
        failures.append(f"registry modes {sorted(reg)} != expected {sorted(expected_modes)}")
    # Modes are never collapsed: each mode carries its own tickers dict.
    for mode, cfg in reg.items():
        if "tickers" not in cfg or "universe" not in cfg.get("tickers", {}):
            failures.append(f"mode {mode} lacks tickers.universe in registry")
        if cfg.get("weighting") not in ("ew", "vw"):
            failures.append(f"mode {mode} has no valid weighting")
    print("registry: 4 modes, each with tickers.universe + weighting")

    # --- Generic gate 2: every mode constructs ---
    cls = _find_algo_class()
    if cls is None:
        failures.append("no Algo subclass found")
    else:
        for mode in reg:
            try:
                _cls = cls
                if hasattr(_cls, "from_registry"):
                    _cls.from_registry(mode)
                else:
                    _cls()
                print(f"{mode}: constructed OK")
            except Exception as e:
                failures.append(f"mode {mode} failed to construct: {e}")

    # --- Generic gate 3: DATA_SOURCES declared ---
    if not hasattr(m, "DATA_SOURCES"):
        failures.append("DATA_SOURCES not declared (declare-then-use)")
    else:
        print("DATA_SOURCES: declared")

    # --- Generic gate 4: ticker-declaration consistency ---
    # SELF_LOADING strategies are exempt (runner injects nothing; the
    # module loads its own PIT panel).
    if cls is not None and getattr(cls, "SELF_LOADING", False):
        print("ticker-declaration gate: skipped (SELF_LOADING)")

    # --- Generic gate 5: 7-section docstring ---
    doc = m.__doc__ or ""
    sections = [
        "SOURCE",
        "ALGORITHM INTUITION",
        "WHEN IT WORKS",
        "PAPER-UNIQUE ITEMS",
        "DRAWDOWN ANATOMY",
        "WHERE TO FIND RESULTS",
        "MAINTENANCE NOTE",
    ]
    missing = [s for s in sections if s not in doc]
    if missing:
        failures.append(f"docstring missing sections: {missing}")
    else:
        print("docstring: all 7 sections present")
    if "[TO BE FILLED" in doc:
        failures.append("docstring still carries a TO BE FILLED placeholder")

    if failures:
        print("FAILURES:")
        for f in failures:
            print(f"  - {f}")
        return 1

    # --- Strategy-specific smoke run ---
    # Full run of the benchmark mode; structural assertions only (no
    # golden file: the panel grows monthly and figures drift with data).
    res = m.run_mode("eskew_reg_ew")
    st = res.stats
    print(
        f"smoke eskew_reg_ew: formations={res.n_formations} "
        f"months={st['n']} avg_mo={st['avg_mo'] * 100:+.2f}% "
        f"avg long/short={res.avg_long_n:.1f}/{res.avg_short_n:.1f}"
    )
    if res.n_formations < 100:
        failures.append(f"too few formations: {res.n_formations}")
    if st["n"] < 100:
        failures.append(f"too few hold months: {st['n']}")
    if not (res.equity.notna().all() and (res.equity > 0).all()):
        failures.append("degenerate equity in eskew_reg_ew")
    if not (10 <= res.avg_long_n <= 30 and 10 <= res.avg_short_n <= 30):
        failures.append(f"implausible leg sizes: {res.avg_long_n:.1f} / {res.avg_short_n:.1f} (expect ~19 each)")

    # Documented inversion ordering: enhanced must earn less than weakened
    # on this universe/window (paper says the opposite). If data updates
    # flip it, the verdict in the docstring/spec needs review — fail loudly.
    enh = m.run_mode("eskew_enh_ew")
    weak = m.run_mode("eskew_weak_ew")
    print(
        f"inversion check: enhanced avg_mo={enh.stats['avg_mo'] * 100:+.2f}% "
        f"vs weakened avg_mo={weak.stats['avg_mo'] * 100:+.2f}%"
    )
    if not (enh.stats["avg_mo"] < weak.stats["avg_mo"]):
        failures.append(
            "inversion ordering broken: enhanced >= weakened — the documented honest-NEGATIVE verdict needs review"
        )

    if failures:
        print("FAILURES:")
        for f in failures:
            print(f"  - {f}")
        return 1

    print("ALL ESKEWMOM TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
