"""Count the strategy modes the runner will plan, without running anything.

Usage: python3 tools/count_modes.py
Prints the expected mode count. The number is also recorded in the README
("currently ~N modes") — when this script's output differs from the README,
update the README. The runner's final report prints the actual planned count;
compare the two as a cross-check that no strategy was silently dropped.

Mirrors the class/registry collection logic in run_all_strategies.py main().
Takes ~30s with warm caches (imports every strategy module; ensure_cache()
checks file existence only).
"""

import glob
import importlib
import inspect
import os
import sys

os.environ["MPLBACKEND"] = "Agg"
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)

import run_all_strategies as R  # noqa: E402  (safe: argparse lives in main())

Algo = R.Algo
total = 0
files = 0
failed_imports = []
standalone = 0

for fp in sorted(glob.glob(os.path.join(HERE, "strategy_*.py"))):
    mod_name = os.path.splitext(os.path.basename(fp))[0]
    try:
        mod = importlib.import_module(mod_name)
    except Exception as e:
        failed_imports.append((mod_name, f"{type(e).__name__}: {str(e)[:80]}"))
        continue
    files += 1
    found = [
        c
        for _, c in inspect.getmembers(mod, inspect.isclass)
        if getattr(c, "__module__", "") == mod_name
        and ((issubclass(c, Algo) and c is not Algo) or (hasattr(c, "run") and hasattr(c, "required_tickers")))
    ]
    parents = set()
    registry_classes = set()
    for rn in dir(mod):
        if "REGISTRY" in rn:
            r = getattr(mod, rn)
            if isinstance(r, dict) and r:
                vals = list(r.values())
                if vals and all(inspect.isclass(v) for v in vals):
                    registry_classes.update(vals)
    for c in found:
        for o in found:
            if o is not c and issubclass(o, c) and c not in registry_classes:
                parents.add(c)
    classes = [c for c in found if c not in parents]
    if os.environ.get("SKIP_LAZY", "") == "1":
        classes = [c for c in classes if c.__name__ != "LazyPortfolio"]
    if not classes:
        continue
    for cls in classes:
        reg = R.registry_for_class(mod, cls)
        if reg:
            _, reg_dict = reg
            vals = list(reg_dict.values())
            is_class_registry = vals and all(inspect.isclass(v) for v in vals)
            for mode in reg_dict:
                if is_class_registry and reg_dict[mode] is not cls:
                    continue
                total += 1
        else:
            standalone += 1
            total += 1

print(f"expected_modes={total} strategy_files={files} standalone={standalone}")
if failed_imports:
    print(f"failed_imports={len(failed_imports)}")
    for name, err in failed_imports:
        print(f"  {name}: {err}")
