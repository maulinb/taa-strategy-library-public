#!/usr/bin/env python3
"""CI test for the sandbox Asym-Sticky-NCO engines.

The strategies are not promoted. There is no root strategy file.

Checks:
  - Every sticky mode constructs via from_registry without aliasing
  - DATA_SOURCES and SELF_LOADING
  - paper_author on the pinned panel matches the 2026-11-10 headline
  - Two in-process paper_author runs match to 0
  - A corrupted last month does not move earlier weights
  - Three default-thread processes, one 1-thread process, and one
    8-thread process agree to 1e-12 on the monthly-return sum for
    paper_author, the library engine, and the sandbox engine

Run: python3 tests/test_asymstickynco.py
Exit 0 = pass.
"""

import json
import os
import subprocess
import sys

# Before NumPy. The strategy does this too, but this process must not
# load a multi-thread GEMM kernel before the strategy gets a chance to.
for _thr_key in (
    "OMP_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "MKL_NUM_THREADS",
    "NUMEXPR_NUM_THREADS",
    "VECLIB_MAXIMUM_THREADS",
    "RAYON_NUM_THREADS",
):
    os.environ[_thr_key] = "1"

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "research", "sandbox"))

import sandbox_strategy_asymnco as sandbox  # noqa: E402
import sandbox_strategy_asymstickynco as m  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
# Paper Sharpe and the pinned-panel headline, 2026-11-10.
PAPER_CAGR = 0.13312393413093004
PAPER_SHARPE_EXCESS_VOL = 0.624470022880899
PAPER_MAXDD = -0.1422227228404912
CHILD = r"""
import json, sys
sys.path.insert(0, %r)
which = sys.argv[1]
if which == "paper":
    import sandbox_strategy_asymstickynco as sticky
    import numpy as np
    res = sticky.AsymStickyNCO.from_registry("paper_author").run()
    r = res.port_ret.to_numpy()
    print(json.dumps({"sw": int(res.n_switches), "rsum": float(r.sum())}))
elif which == "library":
    import sandbox_strategy_asymstickynco as sticky
    res = sticky.AsymStickyNCO.from_registry("asym_sticky_nco").run()
    r = res.port_ret.to_numpy()
    print(json.dumps({"sw": int(res.n_switches), "rsum": float(r.sum())}))
elif which == "sandbox":
    import sandbox_strategy_asymnco as box
    import numpy as np
    import pandas as pd
    px = pd.read_csv(%r, index_col=0, parse_dates=True)
    w = box.decisions_from_monthly(px[box.SECTORS], px["SPY"], px["^VIX"], px["^IRX"])
    rets = px[box.SECTORS].pct_change()
    held = []
    for i in range(len(w) - 1):
        nxt = w.index[i + 1]
        if nxt < pd.Timestamp("2020-08-01") or nxt > pd.Timestamp("2025-12-31"):
            continue
        held.append(float(np.dot(w.iloc[i].to_numpy(), rets.loc[nxt].to_numpy())))
    arr = np.asarray(held)
    print(json.dumps({"sw": 0, "rsum": float(arr.sum())}))
else:
    raise SystemExit(which)
""" % (
    os.path.join(ROOT, "research", "sandbox"),
    os.path.join(ROOT, "data", "asymstickynco_monthly.csv"),
)


def _paper_sharpe(port, rf):
    exc = port - rf.reindex(port.index)
    return float(exc.mean() / exc.std() * (12.0**0.5))


def test_modes_construct():
    expected = {
        "asym_sticky_nco",
        "kappa_in_em_intra",
        "kappa_after_em_equal",
        "kappa_after_em_intra",
        "paper_author",
        "plain_nco",
        "plain_nco_paper",
    }
    assert set(m.MODE_REGISTRY) == expected, sorted(m.MODE_REGISTRY)
    for mode in expected:
        algo = m.AsymStickyNCO.from_registry(mode)
        assert algo.config is not m.MODE_REGISTRY[mode]
        assert algo.config["tickers"] is not m.MODE_REGISTRY[mode]["tickers"]
        print(f"{mode}: constructed OK")
    assert m.DATA_SOURCES.get("csv") == ["taa_prices.csv", "asymstickynco_monthly.csv"]
    assert m.AsymStickyNCO.SELF_LOADING is True
    assert os.path.getsize(m.MONTHLY_CACHE) > 0
    box = sandbox.AsymNCO.from_registry("published")
    assert box.mode == "published"
    assert "2026-11-08" == sandbox.PRESIDENT_APPROVAL


def test_paper_author_headline_and_repeat():
    algo = m.AsymStickyNCO.from_registry("paper_author")
    res = algo.run()
    res2 = m.AsymStickyNCO.from_registry("paper_author").run()
    assert len(res.port_ret) == 65
    assert res.n_switches == 4
    eq = (1.0 + res.port_ret).cumprod()
    cagr = float(eq.iloc[-1] ** (12.0 / len(res.port_ret)) - 1.0)
    _, _, rf = m._load_monthly()
    sharpe = _paper_sharpe(res.port_ret, rf)
    maxdd = float((eq / eq.cummax() - 1.0).min())
    # Headline tolerance is 1e-8, not 1e-12: the constants were recorded
    # on the author's machine and this box's BLAS kernel leaves ~3e-9
    # of residue even with threads pinned to 1 (CAGR 5.9e-10, Sharpe
    # 2.7e-09 here). The 1e-12 bar belongs to the within-machine
    # determinism check below, not to cross-machine reproduction.
    assert abs(cagr - PAPER_CAGR) < 1e-8, cagr
    assert abs(sharpe - PAPER_SHARPE_EXCESS_VOL) < 1e-8, sharpe
    assert abs(maxdd - PAPER_MAXDD) < 1e-8, maxdd
    assert np.max(np.abs(res.port_ret.to_numpy() - res2.port_ret.to_numpy())) == 0.0
    w = res.decision_weights
    assert w.shape == (65, 11)
    assert (w.to_numpy() >= -1e-12).all()
    assert np.max(np.abs(w.sum(axis=1).to_numpy() - 1.0)) < 1e-8
    print(f"paper_author pinned: CAGR={cagr:.6%} Sharpe={sharpe:.4f} MaxDD={maxdd:.4%} switches=4")


def test_no_lookahead():
    ret, vix, rf = m._load_monthly()
    cfg = m.AsymStickyNCO.from_registry("paper_author").config
    _, _, base, _ = m._paper_walk(ret, ret["SPY"], vix, rf, cfg)
    bumped = ret.copy()
    # Touch every sector. A single name can have a zero weight, and then
    # its return does not enter the last portfolio month.
    for name in m._SECTORS:
        bumped.iloc[-1, bumped.columns.get_loc(name)] = float(bumped.iloc[-1][name]) + 0.05
    _, _, alt, _ = m._paper_walk(bumped, bumped["SPY"], vix, rf, cfg)
    assert np.max(np.abs(base.iloc[:-1].to_numpy() - alt.iloc[:-1].to_numpy())) == 0.0
    assert abs(float(base.iloc[-1] - alt.iloc[-1])) > 1e-6
    print("lookahead: earlier months unchanged")


def _child(which, nthreads):
    env = os.environ.copy()
    for key in (
        "OMP_NUM_THREADS",
        "MKL_NUM_THREADS",
        "OPENBLAS_NUM_THREADS",
        "NUMEXPR_NUM_THREADS",
        "RAYON_NUM_THREADS",
    ):
        if nthreads is None:
            env.pop(key, None)
        else:
            env[key] = str(nthreads)
    proc = subprocess.run(
        [sys.executable, "-c", CHILD, which],
        capture_output=True,
        text=True,
        env=env,
        cwd=ROOT,
        check=False,
    )
    if proc.returncode != 0:
        raise AssertionError(proc.stderr[-800:])
    return json.loads(proc.stdout.strip().splitlines()[-1])


def test_determinism_across_threads():
    for which in ("paper", "library", "sandbox"):
        runs = [_child(which, None) for _ in range(3)]
        runs.append(_child(which, 1))
        runs.append(_child(which, 8))
        base = runs[0]["rsum"]
        for run in runs[1:]:
            assert abs(run["rsum"] - base) < 1e-12, (which, base, run["rsum"])
            assert run["sw"] == runs[0]["sw"]
        print(f"{which}: 3 repeats + 1 thread + 8 threads agree ({base})")


def main():
    test_modes_construct()
    test_paper_author_headline_and_repeat()
    test_no_lookahead()
    test_determinism_across_threads()
    print("ALL TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
