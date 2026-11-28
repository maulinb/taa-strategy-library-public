#!/usr/bin/env python3
"""CI test for strategy_triggerratchet.py (Trigger Ratchet).

Root strategy — follows the generic gates of the root-strategy tests
(import, registry, Algo subclass, 7-section docstring) plus
strategy-specific smoke checks: the daily engine runs, the trigger
engages in the GFC episode, and the monthly validation harness reproduces
the article's 2008-2013 episode. Does NOT run the full retirement table
or Monte Carlo (slow); those live in the strategy file's main().

Run: python3 tests/test_triggerratchet.py
Exit 0 = pass. Any failure prints the error, exit 1.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import strategy_triggerratchet as m


def main():
    failures = []

    # --- Gate 1: registry exists, is non-empty, modes never collapsed ---
    reg = getattr(m, "MODE_REGISTRY", None)
    if not isinstance(reg, dict) or not reg:
        print("FAIL: no MODE_REGISTRY")
        return 1
    print(f"registry MODE_REGISTRY: {len(reg)} modes: {sorted(reg)}")
    for mode in ("trig_nowd", "trig_spend"):
        if mode not in reg:
            failures.append(f"required mode {mode} missing from registry")
    # every mode carries its own tickers dict (ticker-role convention)
    for mode, val in reg.items():
        if not isinstance(val.get("tickers"), dict) or not val["tickers"]:
            failures.append(f"mode {mode} has no per-mode tickers dict")

    # --- Gate 2: every mode constructs ---
    cls = m.TriggerRatchetAlgo
    for mode in reg:
        try:
            cls.from_registry(mode)
            print(f"{mode}: constructed OK")
        except Exception as e:
            failures.append(f"mode {mode} failed to construct: {e}")

    # --- Gate 3: 7-section docstring ---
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
    if "DAILY-CADENCE FLAG" not in doc:
        failures.append("docstring missing DAILY-CADENCE FLAG")

    if failures:
        print("FAILURES:")
        for f in failures:
            print(f"  - {f}")
        return 1

    # --- Smoke 1: daily engine runs; GFC episode engages; stats finite ---
    res = m._run_daily_engine("trig_nowd", lag=2)
    st = m._stats(res["returns"], res["equity_curve"])
    assert res["final_equity"] > 0 and res["final_equity"] == res["final_equity"], "degenerate equity"
    eps = [(a, b, lv) for a, b, lv in res["episodes"]]
    gfc = [e for e in eps if e[0].year == 2008 and e[2] == 3]
    if not gfc:
        failures.append(f"no L3 GFC episode in daily run: {eps}")
    else:
        print(
            f"daily trig_nowd: ${st['final']:.2f} per $1, "
            f"CAGR {st['cagr'] * 100:.2f}%, MaxDD {st['maxdd'] * 100:.2f}%, "
            f"episodes {len(eps)} (GFC L3 {gfc[0][0].date()}->"
            f"{gfc[0][1].date()})"
        )
    base = m._run_daily_engine("base_nowd", lag=2)
    bst = m._stats(base["returns"], base["equity_curve"])
    if not (st["maxdd"] > bst["maxdd"]):
        failures.append(f"trigger did not cut MaxDD vs no-trigger base ({st['maxdd']:.3f} vs {bst['maxdd']:.3f})")
    else:
        print(f"daily base_nowd: ${bst['final']:.2f} per $1, MaxDD {bst['maxdd'] * 100:.2f}% (trigger cuts drawdown)")

    # --- Smoke 2: spending mode runs, no missed payments on this window ---
    sp = m._run_daily_engine("trig_spend", lag=2)
    if sp["missed"] != 0:
        failures.append(f"trig_spend missed {sp['missed']} payments")
    else:
        print(f"daily trig_spend: ${sp['final_equity']:.2f} per $1 net of withdrawals, 0 missed payments")

    # --- Smoke 3: monthly harness loads; 2008-2013 episode reproduces ---
    monthly = m._load_monthly()
    if len(monthly) < 800:
        failures.append(f"monthly panel too short: {len(monthly)} months")
    r = m._run_monthly_engine(monthly, True, 0.0)
    eps_m = [(a, b, lv) for a, b, lv in r["episodes"]]
    m08 = [e for e in eps_m if e[0].year == 2008 and e[1].year == 2013]
    if not m08:
        failures.append(f"monthly harness: no 2008-2013 episode: {eps_m}")
    else:
        print(
            f"monthly harness: ${r['final']:,.2f} per $1 with trigger, episodes {len(eps_m)} (2008-09->2013-03 present)"
        )

    if failures:
        print("FAILURES:")
        for f in failures:
            print(f"  - {f}")
        return 1
    print("ALL TRIGGER RATCHET TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
