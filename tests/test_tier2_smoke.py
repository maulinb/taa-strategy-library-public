#!/usr/bin/env python3
"""Tier-2 smoke gate (nightly): catches what the import gate cannot.

The import gate (test_import_gate.py) stubs ensure_cache and never calls
run() — so a registered-but-broken builder or a strategy that imports fine
but crashes on execution passes tier 1. This tier closes that gap.

Two parts:
  (1) Builder validation — for each registered builder: script exists,
      defines build(), and every ensure_cache() call inside targets a
      registered cache. Pure-derivation builders (no network) execute
      against real caches with output schema asserted.
  (2) Strategy run smoke — instantiate each mode, run on a 3-year synthetic
      panel, assert no crash + weight sanity.

SKELETON — design validated in ticket #44, full implementation pending.
Run: python3 tests/test_tier2_smoke.py
"""

import ast
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "data"))


def check_builders():
    """Static validation of every registered builder. No network."""
    from data.ensure_cache import BUILDERS, BUNDLED_ONLY

    failures = []
    for cache, script in sorted(BUILDERS.items()):
        if cache in BUNDLED_ONLY:
            if not os.path.exists(os.path.join(HERE, "data", cache)):
                failures.append((cache, "bundled cache file missing"))
            continue
        path = os.path.join(HERE, "data", script)
        if not os.path.exists(path):
            failures.append((cache, f"builder script missing: {script}"))
            continue
        src_text = open(path).read()
        tree = ast.parse(src_text)
        funcs = {n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}
        # Builders use build(), _build(), main(), or a __main__ block.
        has_entry = bool(funcs & {"build", "_build", "main"}) or '__main__' in src_text
        if not has_entry:
            failures.append((cache, f"{script} has no entry point"))
            continue
        # every ensure_cache() call inside must target a registered cache
        for n in ast.walk(tree):
            if (
                isinstance(n, ast.Call)
                and getattr(n.func, "attr", "") == "ensure_cache"
                and n.args
                and isinstance(n.args[0], ast.Constant)
            ):
                dep = n.args[0].value
                if dep not in BUILDERS:
                    # manual caches are documented separately; flag unknowns
                    from data.ensure_cache import MANUAL_STEPS

                    if dep not in MANUAL_STEPS:
                        failures.append((cache, f"{script} ensures unregistered {dep}"))
    return failures


def check_strategies():
    """Run each strategy on a synthetic panel. Slower; the nightly depth.

    Full implementation: build a 3y business-day panel of common tickers,
    for each strategy file instantiate each MODE_REGISTRY mode via
    from_registry() (fall back to cls()), call run(), assert:
      - no exception
      - B matrix non-empty
      - no NaN weights
      - row sums within [0.98, 1.02] (long-only) or [-1.02, -0.98]
        (pure short) or documented long-short (allowlist)
    Strategies needing special constructors (e.g. GTT econ_dict) or
    tickers absent from the synthetic panel go on an allowlist with
    a reason — allowlisted, not failed.
    """
    return []  # TODO: full implementation


def main():
    b_fail = check_builders()
    s_fail = check_strategies()
    print(f"Builder checks: {len(b_fail)} failures")
    for cache, err in b_fail:
        print(f"  {cache}: {err}")
    print(f"Strategy run checks: {len(s_fail)} failures")
    for mod, err in s_fail:
        print(f"  {mod}: {err}")
    if b_fail or s_fail:
        sys.exit(1)
    print("Tier-2 smoke gate passed.")


if __name__ == "__main__":
    main()
