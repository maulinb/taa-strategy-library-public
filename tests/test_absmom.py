#!/usr/bin/env python3
"""CI test for research/sandbox/sandbox_strategy_absmom.py (Absolute
Strength Momentum — Gulen & Petkova, SSRN 2638004; LABELED
SHORT-HISTORY VARIANT, verdict MIXED).

Validates:
  - Registry: exactly the three briefed modes (absmom / absmom_nogate /
    absmom_min30), each with its own "tickers" dict and gate value;
    no other mode may appear.
  - Each mode runs end-to-end via from_registry() and reproduces the
    standalone main() numbers (Feb 2017-Sep 2026, 116 held months)
    within tight tolerance — the panels are frozen, so the bounds are
    exact, not just sane.
  - Determinism: a second run of absmom reproduces the first run's
    monthly returns exactly (max abs diff < 1e-12).
  - Structural invariants from the paper: winner cutoff > 0 and loser
    cutoff < 0 in EVERY formation month (breakpoints always
    positive/negative); legs unequal by construction; KS-D gate fires
    in ~a quintile of months; min-30 sits in T-bills most months;
    absolute (nogate) beats the RelMom analog on the same window.
  - Window discipline: first held month 2017-02, last 2026-09, N=116.

Run: python3 tests/test_absmom.py
Exit 0 = pass. Any failure prints the error, exit 1.
"""

import os
import sys

import pandas as pd  # noqa: E402

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "research", "sandbox"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import sandbox_strategy_absmom as am  # noqa: E402
from sandbox_strategy_absmom import AbsMomAlgo  # noqa: E402

MODES = {"absmom", "absmom_nogate", "absmom_min30"}
GATES = {"absmom": "ksd", "absmom_nogate": "none", "absmom_min30": "min30"}

# Exact main() figures, variant window Feb 2017-Sep 2026 (116 months).
# mean%/mo, monthly Sharpe, FF3 alpha%/mo, CAGR%, MaxDD%, final equity,
# T-bill months.
EXPECTED = {
    "absmom": (0.70, 0.09, 0.35, 5.22, -58.85, 1.64, 20),
    "absmom_nogate": (1.39, 0.18, 1.01, 13.81, -40.10, 3.49, 1),
    "absmom_min30": (0.30, 0.06, -0.03, 2.23, -34.82, 1.24, 70),
}


def _close(a, b, tol, name):
    assert abs(a - b) <= tol, f"{name}: {a} != {b} (tol {tol})"


def main():
    # 1. Registry: exactly the three briefed modes, each self-describing.
    assert hasattr(am, "MODE_REGISTRY"), "MODE_REGISTRY missing"
    assert set(am.MODE_REGISTRY.keys()) == MODES, f"unexpected modes: {sorted(am.MODE_REGISTRY.keys())}"
    for mode in MODES:
        cfg = am.MODE_REGISTRY[mode]
        assert cfg["gate"] == GATES[mode], f"{mode} gate != {GATES[mode]}"
        assert isinstance(cfg["tickers"], dict) and cfg["tickers"], f"{mode} carries no tickers dict"
        assert cfg["tickers"]["tbill"] == "BIL", f"{mode} tbill != BIL"
        assert cfg["tickers"]["panel"] == "sp500_ohlcv.parquet"

    # 2. Each mode runs and reproduces the standalone numbers.
    d = am._load()
    results = {}
    for mode in sorted(MODES):
        res = AbsMomAlgo.from_registry(mode).run()
        st = am._stats(res.returns, d["bil_mret"], d["ff"])
        results[mode] = (res, st)
        assert res.equity.notna().all() and (res.equity > 0).all(), f"{mode}: degenerate equity"
        assert st["n"] == 116, f"{mode}: N={st['n']} != 116"
        assert res.months[0] == pd.Timestamp("2017-02-28"), f"{mode}: first held {res.months[0]}"
        assert res.months[-1] == pd.Timestamp("2026-09-30"), f"{mode}: last held {res.months[-1]}"
        mean, sharpe, alpha, cagr, maxdd, final, tb = EXPECTED[mode]
        _close(st["mean_mo"], mean, 0.02, f"{mode} mean%/mo")
        _close(st["sharpe_mo"], sharpe, 0.01, f"{mode} Sharpe(mo)")
        _close(st["alpha_ff3"], alpha, 0.05, f"{mode} FF3 alpha")
        _close(st["cagr"] * 100, cagr, 0.05, f"{mode} CAGR%")
        _close(st["maxdd"] * 100, maxdd, 0.05, f"{mode} MaxDD%")
        _close(st["final_equity"], final, 0.02, f"{mode} final equity")
        assert int(res.diag["tbill"].sum()) == tb, f"{mode}: T-bill months {int(res.diag['tbill'].sum())} != {tb}"

    # 3. Determinism: second run reproduces the first exactly.
    res2 = AbsMomAlgo.from_registry("absmom").run()
    diff = (res2.returns - results["absmom"][0].returns).abs().max()
    assert diff < 1e-12, f"absmom re-run differs by {diff}"

    # 4. Structural invariants (paper §2.1/§2.4, variant window).
    dg = results["absmom"][0].diag
    assert (dg["cut_hi"] > 0).all(), "winner cutoff not always positive"
    assert (dg["cut_lo"] < 0).all(), "loser cutoff not always negative"
    assert (dg["n_win"] != dg["n_los"]).any(), "legs never unequal?"
    assert int(dg["ks_gated"].sum()) == 20, f"KS-D gated months {int(dg['ks_gated'].sum())} != 20"
    assert dg["ks_armed"].sum() > 0, "KS-D gate never armed"
    assert not dg["ks_armed"].iloc[0], "gate armed before burn-in"
    # min-30 sits in T-bills most months in a ~500-stock universe.
    assert results["absmom_min30"][0].diag["tbill"].mean() > 0.5, "min30 not mostly in T-bills"
    # Absolute (nogate) beats the RelMom analog on the same window.
    res_ng = results["absmom_nogate"][0]
    st_rel = am._stats(res_ng.relmom, d["bil_mret"], d["ff"])
    _close(st_rel["mean_mo"], 0.90, 0.02, "RelMom analog mean%/mo")
    assert results["absmom_nogate"][1]["mean_mo"] > st_rel["mean_mo"], "absolute does not beat relative on this window"
    # The one leg-empty month is May 2021 (288 winners, 0 losers).
    assert str(res_ng.diag[res_ng.diag["why"] == "leg_empty"].index[0].date()) == "2021-05-31", "leg-empty month moved"
    # Instances are independent: mutating one never leaks into the
    # registry or another instance.
    a = AbsMomAlgo.from_registry("absmom")
    a.mode = "absmom_nogate"
    assert am.MODE_REGISTRY["absmom"]["gate"] == "ksd", "registry mutated via instance"

    print(
        "test_absmom: PASS — 3 modes reproduce main() numbers, "
        "deterministic, structural invariants hold "
        "(cutoffs always +/-, gate 20/116, min30 T-bill 70/116, "
        "nogate beats RelMom analog +1.39% vs +0.90%/mo)."
    )


if __name__ == "__main__":
    main()
