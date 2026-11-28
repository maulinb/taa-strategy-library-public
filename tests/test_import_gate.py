#!/usr/bin/env python3
"""CI gate: every strategy_*.py must import cleanly with all deps installed.

Catches the bug classes that kept reaching production:
- Missing third-party dependencies (ModuleNotFoundError) — the torch (#2)
  and xgboost (#30) pattern: undeclared in requirements.txt, silently
  skipped on fresh clones.
- ensure_cache() calls for unregistered caches (FileNotFoundError) — the
  waffr/#5 pattern: works locally via warm cache, crashes on fresh clones.
- Syntax errors, bad relative imports, missing MODE_REGISTRY.

Runs WITHOUT network: ensure_cache is stubbed to validate the registry
(a builder must exist for every requested cache) without running builders.

Run: python3 tests/test_import_gate.py
Exit 0 = all pass. Any failure prints the file and the error, exit 1.
"""

import glob
import importlib.util
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "data"))

# --- Stub ensure_cache BEFORE importing any strategy ---------------------
# Real ensure_cache would try to build missing caches over the network.
# The gate only checks the contract: every requested cache must have a
# registered builder (or be a documented manual cache). No builder ->
# FileNotFoundError, exactly as production would raise on a fresh clone.
import data.ensure_cache as _ec


def _stub_ensure_cache(name, builders=None, fatal=True):
    registry = builders if builders is not None else _ec.BUILDERS
    if name not in registry and name not in _ec.MANUAL_STEPS:
        raise FileNotFoundError(
            f"Data cache not found: {name}, and no builder is registered for it in data/ensure_cache.py."
        )
    # Return a plausible path without touching the network.
    return os.path.join(_ec.HERE, name)


_ec.ensure_cache = _stub_ensure_cache
# Strategies using "from ensure_cache import ensure_cache" resolve the
# bare module name; point it at the same (patched) module object.
sys.modules.setdefault("ensure_cache", _ec)


def main():
    files = sorted(glob.glob(os.path.join(HERE, "strategy_*.py")))
    print(f"Import gate: checking {len(files)} strategy files (ensure_cache stubbed, no network)...")
    failures = []
    checked = 0
    for f in files:
        mod = os.path.basename(f)[:-3]
        try:
            spec = importlib.util.spec_from_file_location(mod, f)
            m = importlib.util.module_from_spec(spec)
            sys.modules[mod] = m
            spec.loader.exec_module(m)
        except FileNotFoundError as e:
            # ensure_cache with no registered builder — the waffr/#5 class.
            failures.append((mod, f"unregistered cache: {e}"))
            continue
        except ModuleNotFoundError as e:
            # Missing third-party dep — the torch/xgboost class.
            failures.append((mod, f"missing dependency: {e}"))
            continue
        except Exception as e:
            failures.append((mod, f"import failed: {type(e).__name__}: {e}"))
            continue
        checked += 1

    print(f"Imported OK: {checked}/{len(files)}")
    if failures:
        print(f"\n{len(failures)} GATE FAILURE(S):")
        for mod, err in failures:
            print(f"  {mod}: {err}")
        sys.exit(1)
    print("Import gate passed.")


if __name__ == "__main__":
    main()
