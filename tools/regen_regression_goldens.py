#!/usr/bin/env python3
"""Regenerate the regression goldens from the frozen fixtures.

Runs the 17 strategies through tests/test_regression.py's own machinery
(build_panel + run_one + compute_stats) against the frozen panel and the
frozen PIT/FRED inputs, and writes tests/fixtures/regression_20261108.json.

The old file (regression_20261015.json) is NOT overwritten: its "note"
fields are carried into the new file, and the sentiment_vote error entry
is carried over unchanged (it is excluded from the checks). Every entry's
actual_start/actual_end come from the run itself.

This is a legitimate re-baseline under AGENT_PROCEDURES section 4.3, not a
silent regen: the old goldens encoded (a) a lazy harness bug (150-ticker
cols collapsing lazy history to 155 days), (b) a panel that drifted with
the live price file and Yahoo adjustments, and (c) post-fixture code
changes (month-end timing in commdual/sepplucic/gem/haa, PANEL_UNIVERSE).
The new goldens are pinned to the frozen fixtures, so they reproduce
identically locally and in CI. Run the test after regenerating:
    python3 tests/test_regression.py

Usage:
    python3 tools/regen_regression_goldens.py
"""

import importlib
import json
import os
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "tests"))
os.chdir(REPO)

import pandas as pd  # noqa: E402
import test_regression as tr  # noqa: E402

from utils_plotting import compute_stats  # noqa: E402

FIXTURES = REPO / "tests" / "fixtures"
OLD_PATH = FIXTURES / "regression_20261015.json"
NEW_PATH = FIXTURES / "regression_20261108.json"


def _write_json_strict(path, obj):
    """Write JSON via temp file + strict-parse verify + os.replace."""
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=path.name + ".", suffix=".tmp")
    try:
        with os.fdopen(fd, "w") as f:
            json.dump(obj, f, indent=2)
            f.write("\n")
        with open(tmp) as f:
            json.load(f)  # strict-parse verify
        os.replace(tmp, path)
    except Exception:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def main():
    old = json.loads(OLD_PATH.read_text())
    window = old["window"]
    assert window == {"start": "2008-01-01", "end": "2024-12-31"}, window

    tr._ensure_frozen_fixtures()

    keys = [k for k, v in old["strategies"].items() if "error" not in v]
    self_loading_keys, panel_keys = [], []
    for key in keys:
        mod_name, mode = key.split(":", 1)
        cls = getattr(importlib.import_module(mod_name), tr.CLASS_MAP[key])
        algo = cls.from_registry(mode)
        tk = tr._strategy_tickers(algo, cls)
        is_pit = bool(getattr(algo, "PIT_MANAGED_UNIVERSE", False))
        (panel_keys if (tk or is_pit) else self_loading_keys).append(key)
    print(f"self-loading: {len(self_loading_keys)}, panel: {len(panel_keys)}")

    actuals = {}
    for key in self_loading_keys:
        mod_name, mode = key.split(":", 1)
        cls = getattr(importlib.import_module(mod_name), tr.CLASS_MAP[key])
        algo = cls.from_registry(mode)
        equity = tr.run_self_loading(algo).loc[: window["end"]]
        actuals[key] = equity
    prices, specs = tr.build_panel(old, panel_keys)
    print(f"panel: {prices.shape} (frozen: {tr.FROZEN_PANEL.exists()})")
    for key in panel_keys:
        algo, tk, is_pit = specs[key]
        actuals[key] = tr.run_one(algo, tk, prices, window["end"])

    new_strategies = {}
    for key in keys:
        equity = actuals[key]
        stats = compute_stats(equity)
        exp = old["strategies"][key]
        new_strategies[key] = {
            "cagr": float(stats["CAGR"]),
            "sharpe": float(stats["Sharpe"]),
            "maxdd": float(stats["MaxDD"]),
            "final_equity": float(equity.iloc[-1]),
            "trading_days": int(len(equity)),
            "actual_start": str(pd.Timestamp(equity.index[0]).date()),
            "actual_end": str(pd.Timestamp(equity.index[-1]).date()),
            "note": exp.get("note", ""),
        }
        d = new_strategies[key]
        print(
            f"{key}: cagr {exp['cagr']:.6f}->{d['cagr']:.6f} "
            f"sharpe {exp['sharpe']:.6f}->{d['sharpe']:.6f} "
            f"maxdd {exp['maxdd']:.6f}->{d['maxdd']:.6f} "
            f"final {exp['final_equity']:.6f}->{d['final_equity']:.6f} "
            f"td {exp['trading_days']}->{d['trading_days']}"
        )
    # Carry the excluded entry over unchanged.
    for key, val in old["strategies"].items():
        if "error" in val:
            new_strategies[key] = val

    new = {
        "window": window,
        "created": "2026-11-08",
        "generated_by": "tools/regen_regression_goldens.py",
        "frozen_manifest": "tests/fixtures/regression_fixtures_manifest.json",
        "rebased_from": "regression_20261015.json",
        "n_strategies": len(new_strategies),
        "n_succeeded": len(keys),
        "strategies": new_strategies,
    }
    _write_json_strict(NEW_PATH, new)
    print(f"wrote {NEW_PATH} ({len(keys)} goldens + {len(new_strategies) - len(keys)} carried error entries)")


if __name__ == "__main__":
    main()
