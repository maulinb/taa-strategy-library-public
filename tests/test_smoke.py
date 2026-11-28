#!/usr/bin/env python3
"""Smoke test: every strategy file must be discoverable by the runner.

Mirrors run_all_strategies.py's planning-phase discovery:
  - import the module (ensure_cache stubbed, no network)
  - enumerate Algo subclasses (+ duck-typed run/required_tickers classes),
    excluding parent classes (with the #64 registry-class exception)
  - for each class: from_registry() must construct for the registry's modes,
    or cls() must construct (the runner's fallback)

The previous version of this test required a module-level MODE_REGISTRY
with a "tickers" key per mode — 693 false failures, because the runner
accepts custom-named registries (*REGISTRY), class-valued registries, and
find_tickers fallbacks. This version tests the runner's actual contract.

Import failures from missing optional third-party deps (torch, xgboost,
...) are recorded as SKIPPED, not failures — the import gate
(test_import_gate.py), which installs full requirements, is the authority
on imports. This test runs with only pandas/numpy/scipy/pytest.

Run: python3 tests/test_smoke.py
Exit 0 = all pass. Any failure prints the file and the error, exit 1.
"""

import glob
import importlib.util
import inspect
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "data"))

# --- Stub ensure_cache BEFORE importing any strategy (same as import gate) --
import data.ensure_cache as _ec


def _stub_ensure_cache(name, builders=None, fatal=True):
    registry = builders if builders is not None else _ec.BUILDERS
    if name not in registry and name not in _ec.MANUAL_STEPS:
        raise FileNotFoundError(
            f"Data cache not found: {name}, and no builder is registered for it in data/ensure_cache.py."
        )
    return os.path.join(_ec.HERE, name)


_ec.ensure_cache = _stub_ensure_cache
sys.modules.setdefault("ensure_cache", _ec)

from algo import Algo  # noqa: E402  (needs the stub above in place)

# Optional third-party deps whose absence is environmental, not a bug.
# (The import gate, with full requirements.txt, is the authority on these.)
# Includes the lightweight requirements.txt deps (requests, lxml, xlrd) that
# the smoke CI job does not install — a strategy importing them at module
# level would otherwise fail here despite being fully declared.
# NOTE (Oct 15, 2026): Maulin directed "don't skip" -- CI now installs the
# full requirements.txt, so torch/xgboost/cvxpy/lxml/requests/xlrd are NOT
# optional. Only deps genuinely absent from requirements.txt remain here.
OPTIONAL_DEPS = {"finrl", "qlib", "stable_baselines3"}


def _is_optional_dep_error(e):
    """True if the exception is a missing optional third-party dep."""
    if isinstance(e, (ImportError, ModuleNotFoundError)):
        name = getattr(e, "name", "") or ""
        if not name and e.args:
            # "No module named 'xgboost'" / "xgboost not installed"
            import re as _re

            m = _re.search(r"[Nn]o module named '([\w]+)'", str(e.args[0]))
            if m:
                name = m.group(1)
            else:
                for dep in OPTIONAL_DEPS:
                    if dep in str(e.args[0]).lower():
                        return True
        return name.split(".")[0] in OPTIONAL_DEPS
    return False


def _is_data_unavailable_error(e):
    """True if construction failed only because a data file/cache is missing.

    The smoke test stubs ensure_cache (no network), so strategies that need
    FRED/SPF/OECD/etc. data at construction time raise loud ValueErrors or
    FileNotFoundErrors. That is correct fail-loudly behavior, not a code bug —
    the real runner builds these caches. Record as skipped (environmental).
    """
    if isinstance(e, FileNotFoundError):
        return True
    if isinstance(e, OSError) and getattr(e, "errno", None) == 2:
        return True
    if isinstance(e, ValueError):
        msg = str(e).lower()
        if "unavailable" in msg:
            return True
        if "needs" in msg and "data" in msg:
            return True
    return False


def _registry_for_class(mod, cls):
    """Mirror of run_all_strategies.registry_for_class (planning logic)."""
    if not hasattr(cls, "from_registry"):
        return None
    try:
        src = inspect.getsource(cls.from_registry)
    except (OSError, TypeError):
        src = ""
    regs = [
        (n, getattr(mod, n))
        for n in dir(mod)
        if "REGISTRY" in n and isinstance(getattr(mod, n), dict) and getattr(mod, n)
    ]
    for name, reg in regs:
        if name in src:
            return name, reg
    for name, reg in regs:
        vals = list(reg.values())
        if vals and all(inspect.isclass(v) for v in vals):
            if cls in vals:
                return name, reg
            continue
        try:
            cls.from_registry(next(iter(reg)))
            return name, reg
        except Exception:
            continue
    return None


def main():
    files = sorted(glob.glob(os.path.join(HERE, "strategy_*.py")))
    print(
        f"Smoke test: checking runner-discoverability of {len(files)} "
        f"strategy files (ensure_cache stubbed, no network)..."
    )
    failures = []
    skipped = []
    checked = 0
    planned = 0

    for f in files:
        mod_name = os.path.basename(f)[:-3]
        try:
            spec = importlib.util.spec_from_file_location(mod_name, f)
            m = importlib.util.module_from_spec(spec)
            sys.modules[mod_name] = m
            spec.loader.exec_module(m)
        except ModuleNotFoundError as e:
            missing = (e.name or "").split(".")[0]
            sys.modules.pop(mod_name, None)  # don't leave a partial module
            if missing in OPTIONAL_DEPS:
                skipped.append((mod_name, f"optional dep missing: {missing}"))
                continue
            failures.append((mod_name, f"import failed: {e}"))
            continue
        except Exception as e:
            sys.modules.pop(mod_name, None)  # don't leave a partial module
            failures.append((mod_name, f"import failed: {type(e).__name__}: {e}"))
            continue

        # Same class enumeration as the runner's planning loop.
        _found = [
            c
            for _, c in inspect.getmembers(m, inspect.isclass)
            if getattr(c, "__module__", "") == mod_name
            and ((issubclass(c, Algo) and c is not Algo) or (hasattr(c, "run") and hasattr(c, "required_tickers")))
        ]
        _registry_classes = set()
        for _rn in dir(m):
            if "REGISTRY" in _rn:
                _r = getattr(m, _rn)
                if isinstance(_r, dict) and _r:
                    _vals = list(_r.values())
                    if _vals and all(inspect.isclass(_v) for _v in _vals):
                        _registry_classes.update(_vals)
        _parents = set()
        for c in _found:
            for o in _found:
                if o is not c and issubclass(o, c):
                    if c not in _registry_classes:
                        _parents.add(c)
        classes = [c for c in _found if c not in _parents]
        if not classes:
            # Legitimate: helper/shared modules with no runnable Algo.
            checked += 1
            continue

        for cls in classes:
            reg = _registry_for_class(m, cls)
            if reg:
                reg_name, reg_dict = reg
                reg_vals = list(reg_dict.values())
                is_class_registry = reg_vals and all(inspect.isclass(v) for v in reg_vals)
                # Check the first applicable mode (full mode sweep is the
                # full run's job; the import gate covers the rest).
                tried = False
                for mode in reg_dict:
                    if is_class_registry and reg_dict[mode] is not cls:
                        continue
                    try:
                        if cls.__name__ in ("RiskAdjustedAllocation", "BondUI1"):
                            cls.from_registry(mode, ue_rate=4.0)
                        else:
                            cls.from_registry(mode)
                    except Exception as e:
                        if _is_optional_dep_error(e):
                            skipped.append((mod_name, f"{cls.__name__}: optional dep missing at construction: {e}"))
                        elif _is_data_unavailable_error(e):
                            skipped.append(
                                (mod_name, f"{cls.__name__}: data unavailable at construction (no network in CI): {e}")
                            )
                        else:
                            failures.append(
                                (
                                    mod_name,
                                    f"{cls.__name__}.from_registry('{mode}'): {type(e).__name__}: {str(e)[:120]}",
                                )
                            )
                    tried = True
                    planned += 1
                    break
                if not tried:
                    failures.append((mod_name, f"{cls.__name__}: registry {reg_name} has no mode for this class"))
            else:
                try:
                    cls()
                except Exception as e:
                    if _is_optional_dep_error(e):
                        skipped.append((mod_name, f"{cls.__name__}(): optional dep missing at construction: {e}"))
                    elif _is_data_unavailable_error(e):
                        skipped.append(
                            (mod_name, f"{cls.__name__}(): data unavailable at construction (no network in CI): {e}")
                        )
                    else:
                        failures.append((mod_name, f"{cls.__name__}(): construct: {type(e).__name__}: {str(e)[:120]}"))
                    continue
                planned += 1
        checked += 1

    print(f"Imported OK: {checked}/{len(files)} ({len(skipped)} skipped: optional dep missing)")
    print(f"Runner-discoverable algos: {planned}")
    if skipped:
        print(f"\nSkipped ({len(skipped)}):")
        for mod, reason in skipped[:10]:
            print(f"  {mod}: {reason}")
        if len(skipped) > 10:
            print(f"  ... and {len(skipped) - 10} more")
    if failures:
        print(f"\n{len(failures)} FAILURE(S):")
        for mod, err in failures:
            print(f"  {mod}: {err}")
        sys.exit(1)
    print("All strategy smoke tests passed.")


if __name__ == "__main__":
    main()
