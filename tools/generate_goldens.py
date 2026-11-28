#!/usr/bin/env python3
"""Generate golden expected outputs for per-strategy CI regression tests.

For each strategy, loads tests/fixtures/market_panel.parquet (2018-2022,
regime-rich window), runs the headline mode (first in registry), and records:
  - CAGR, Sharpe, MaxDD, final equity, n_periods

Writes tests/fixtures/expected/<short>.json (e.g., gem4.json).

Strategies that can't run on the fixture (missing tickers, SELF_LOADING,
insufficient history, errors) are SKIPPED with a logged reason — not failures.

Deterministic: numpy/pandas seeds fixed; strategies must not depend on
unseeded randomness for golden stability.

Usage:
  python3 tools/generate_goldens.py [--strategy strategy_foo] [--all]
  python3 tools/generate_goldens.py --strategy strategy_gem4  # regenerate one

After regenerating a golden for a legitimate logic change, document the
change in the commit message (see AGENT_PROCEDURES.md §4.3).
"""

import argparse
import glob
import importlib.util
import json
import os
import sys

import numpy as np
import pandas as pd

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)

FIXTURE = os.path.join(REPO, "tests", "fixtures", "market_panel.parquet")
EXPECTED_DIR = os.path.join(REPO, "tests", "fixtures", "expected")

# Fixed seeds for determinism
np.random.seed(42)


def load_fixture():
    df = pd.read_parquet(FIXTURE)
    # Ensure datetime index, sorted, no tz
    df.index = pd.to_datetime(df.index).tz_localize(None)
    return df.sort_index()


def find_registry(mod):
    for attr in dir(mod):
        if attr == "MODE_REGISTRY" or (attr.endswith("_REGISTRY") and attr.isupper()):
            reg = getattr(mod, attr)
            if isinstance(reg, dict) and reg:
                return attr, reg
    return None, None


def find_algo_class(mod):
    import inspect

    from algo import Algo

    for attr in dir(mod):
        obj = getattr(mod, attr)
        if inspect.isclass(obj) and issubclass(obj, Algo) and obj is not Algo:
            return obj
    return None


def compute_metrics(equity):
    """CAGR, Sharpe, MaxDD, final value, n periods from an equity series."""
    eq = pd.Series(equity).dropna()
    if len(eq) < 30:
        raise ValueError(f"equity too short: {len(eq)}")
    # Daily frequency for the fixture
    n = len(eq)
    years = n / 252
    cagr = (eq.iloc[-1] / eq.iloc[0]) ** (1 / years) - 1
    rets = eq.pct_change().dropna()
    sharpe = (rets.mean() / rets.std() * np.sqrt(252)) if rets.std() > 0 else 0.0
    maxdd = (eq / eq.cummax() - 1).min()
    return {
        "cagr": float(cagr),
        "sharpe": float(sharpe),
        "maxdd": float(maxdd),
        "final_equity": float(eq.iloc[-1]),
        "n_periods": int(n),
    }


def generate_one(mod_name, panel):
    """Run headline mode, return (golden_dict, skip_reason)."""
    spec = importlib.util.spec_from_file_location(mod_name, os.path.join(REPO, f"{mod_name}.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    # Skip SELF_LOADING (they ignore the panel)
    cls = find_algo_class(mod)
    if cls is None:
        return None, "no Algo subclass"
    if getattr(cls, "SELF_LOADING", False):
        return None, "SELF_LOADING (ignores panel)"

    reg_name, reg = find_registry(mod)
    if reg is None:
        return None, "no registry"
    mode = list(reg.keys())[0]

    # Check required tickers are in the panel
    try:
        algo = cls.from_registry(mode) if hasattr(cls, "from_registry") else cls()
    except Exception as e:
        return None, f"construction failed: {e}"

    required = set()
    if hasattr(algo, "required_tickers"):
        try:
            required = set(algo.required_tickers() or [])
        except Exception:
            pass
    # Also check DATA_SOURCES yahoo tickers
    ds = getattr(mod, "DATA_SOURCES", {})
    if isinstance(ds, dict):
        required |= set(ds.get("yahoo", []))

    missing = [t for t in required if t not in panel.columns]
    if missing:
        return None, f"missing tickers: {missing[:5]}"

    # Run
    try:
        # Subset panel to available tickers (strategies handle NaN)
        res = algo.run(panel)
    except Exception as e:
        return None, f"run failed: {type(e).__name__}: {str(e)[:100]}"

    # Extract equity
    equity = getattr(res, "equity", None)
    if equity is None:
        return None, "no equity in result"
    try:
        metrics = compute_metrics(equity)
    except Exception as e:
        return None, f"metrics failed: {e}"

    golden = {
        "strategy": mod_name,
        "mode": mode,
        "fixture": "market_panel.parquet (2018-2022)",
        "generated": pd.Timestamp.now().strftime("%Y-%m-%d"),
        **metrics,
    }
    return golden, None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--strategy", help="single strategy (e.g. strategy_gem4)")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--strategy-list", help="file with one strategy module per line")
    ap.add_argument("--workers", type=int, default=1, help="parallel workers (uses multiprocessing)")
    args = ap.parse_args()

    if args.strategy:
        mods = [args.strategy]
    elif args.strategy_list:
        with open(args.strategy_list) as f:
            mods = [l.strip() for l in f if l.strip()]
    elif args.all:
        mods = sorted(os.path.splitext(os.path.basename(p))[0] for p in glob.glob(os.path.join(REPO, "strategy_*.py")))
    else:
        ap.error("pass --strategy <mod>, --strategy-list <file>, or --all")

    os.makedirs(EXPECTED_DIR, exist_ok=True)

    if args.workers > 1:
        from multiprocessing import Pool

        # Load panel once per worker via initializer
        with Pool(args.workers) as pool:
            results = pool.map(_generate_one_star, [(m,) for m in mods])
        ok = sum(1 for r, _ in results if r)
        skipped = len(results) - ok
        print(f"\nDone: {ok} goldens generated, {skipped} skipped")
    else:
        panel = load_fixture()
        print(f"fixture: {panel.shape}, {panel.index[0].date()} to {panel.index[-1].date()}")
        _run_sequential(mods, panel)


def _generate_one_star(args):
    """Multiprocessing helper: (mod_name,) -> (golden_dict_or_None, reason)."""
    mod_name = args[0]
    # Each worker loads the panel once (cached in process)
    global _PANEL
    try:
        _PANEL
    except NameError:
        _PANEL = load_fixture()
    try:
        golden, reason = generate_one(mod_name, _PANEL)
    except Exception as e:
        golden, reason = None, f"unexpected: {type(e).__name__}: {str(e)[:80]}"
    if golden:
        short = mod_name.replace("strategy_", "")
        path = os.path.join(EXPECTED_DIR, f"{short}.json")
        with open(path, "w") as f:
            json.dump(golden, f, indent=1)
    return golden, reason


def _run_sequential(mods, panel):
    ok, skipped = 0, 0
    skip_reasons = {}
    for mod_name in mods:
        try:
            golden, reason = generate_one(mod_name, panel)
        except Exception as e:
            golden, reason = None, f"unexpected: {type(e).__name__}: {str(e)[:80]}"
        if golden:
            short = mod_name.replace("strategy_", "")
            path = os.path.join(EXPECTED_DIR, f"{short}.json")
            with open(path, "w") as f:
                json.dump(golden, f, indent=1)
            ok += 1
            if ok <= 5 or ok % 50 == 0:
                print(f"  OK {mod_name} [{golden['mode']}]: CAGR={golden['cagr']:.2%} Sharpe={golden['sharpe']:.2f}")
        else:
            skipped += 1
            skip_reasons[reason.split(":")[0]] = skip_reasons.get(reason.split(":")[0], 0) + 1

    print(f"\nDone: {ok} goldens generated, {skipped} skipped")
    print("Skip reasons:")
    for r, c in sorted(skip_reasons.items(), key=lambda x: -x[1])[:10]:
        print(f"  {r}: {c}")


if __name__ == "__main__":
    main()
