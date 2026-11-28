#!/usr/bin/env python3
"""CI test for research/sandbox/sandbox_strategy_profitgrowth.py
(Ahn, Black, Huang, Lord, Rizova & Saito 2026, SSRN 7549838).

Validates:
  - Registry: 6 modes (4 univariate/combo from 2026-10-24 +
    pgmom_diag + pgmom_matched from 2026-10-28), each with
    label / kind / tickers (benchmark SPY, reporting only)
  - 7-section docstring present
  - _profit_growth unit math: YoY change / book equity, PIT
    gating on acceptedDate, missing-YoY ineligibility
  - diag + matched weight construction on a synthetic panel:
    dollar-neutral (long leg sums +1, short leg -1) on every
    signal row, per-size-half diagonals form, matched deciles
    form, and the build is deterministic (re-run identical)

Run: python3 tests/test_profitgrowth.py
Exit 0 = pass. Any failure raises, exit != 0.
Does NOT load real data (synthetic panel only); the full
validation run is the strategy file's own main().
"""

import importlib.util
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

_SANDBOX = os.path.join(os.path.dirname(__file__), "..", "research", "sandbox", "sandbox_strategy_profitgrowth.py")
_spec = importlib.util.spec_from_file_location("sandbox_profitgrowth", _SANDBOX)
pg = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(pg)

EXPECTED_MODES = {"pg_top30", "pg_bottom30", "pg_longshort", "pg_combo", "pgmom_diag", "pgmom_matched"}
EXPECTED_KINDS = {
    "pg_top30": "top",
    "pg_bottom30": "bottom",
    "pg_longshort": "longshort",
    "pg_combo": "combo",
    "pgmom_diag": "diag",
    "pgmom_matched": "matched",
}


def _synthetic_panel(n_sym=60, n_days=650, seed=7):
    """Random-walk prices + full PIT membership + synthetic
    quarterly fundamentals with YoY history for every name."""
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2020-01-02", periods=n_days)
    idx = idx.astype("datetime64[ns]")
    syms = [f"S{i:03d}" for i in range(n_sym)]
    px = pd.DataFrame(
        np.exp(np.cumsum(rng.normal(0.0004, 0.012, (n_days, n_sym)), axis=0)) * 50.0, index=idx, columns=syms
    )
    member = pd.DataFrame(True, index=idx, columns=syms)
    # 12 quarters: 2019-Q4 .. 2022-Q3 (fiscal years 2019..2022).
    q_ends = pd.to_datetime(
        [
            "2019-12-31",
            "2020-03-31",
            "2020-06-30",
            "2020-09-30",
            "2020-12-31",
            "2021-03-31",
            "2021-06-30",
            "2021-09-30",
            "2021-12-31",
            "2022-03-31",
            "2022-06-30",
            "2022-09-30",
        ]
    ).astype("datetime64[ns]")
    pers = ["Q4", "Q1", "Q2", "Q3"] * 3
    fys = [2019, 2020, 2020, 2020, 2020, 2021, 2021, 2021, 2021, 2022, 2022, 2022]
    acc = (q_ends + pd.Timedelta(days=45)).values
    fund = {}
    for s in syms:
        base = rng.uniform(5e7, 2e8)
        growth = rng.uniform(-0.05, 0.10)
        opinc = base * (1.0 + growth) ** np.arange(len(q_ends)) * rng.uniform(0.85, 1.15, len(q_ends))
        be = rng.uniform(5e8, 5e9, len(q_ends))
        fund[s] = {
            "inc_dates": q_ends.values,
            "inc_acc": acc,
            "opinc": opinc.astype(float),
            "shares": np.full(len(q_ends), 1e8),
            "fy": np.array(fys),
            "per": np.array(pers),
            "bal_dates": q_ends.values,
            "bal_acc": acc,
            "be": be.astype(float),
        }
    return px, member, fund


def main():
    # 1. Registry structure -------------------------------------------
    assert hasattr(pg, "MODE_REGISTRY"), "MODE_REGISTRY missing"
    assert set(pg.MODE_REGISTRY) == EXPECTED_MODES, f"unexpected modes: {sorted(pg.MODE_REGISTRY)}"
    for mode, kind in EXPECTED_KINDS.items():
        cfg = pg.MODE_REGISTRY[mode]
        assert cfg["kind"] == kind, f"{mode}: kind {cfg['kind']}"
        assert cfg["tickers"] == {"benchmark": "SPY"}, f"{mode}: tickers {cfg.get('tickers')}"
        assert cfg["label"], f"{mode}: empty label"
        print(f"{mode}: registry OK ({kind})")

    # 2. 7-section docstring ------------------------------------------
    doc = pg.__doc__ or ""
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
    assert not missing, f"docstring missing sections: {missing}"
    for dev in ("D1", "D6", "D7", "D8"):
        assert dev in doc, f"docstring missing deviation {dev}"
    print("docstring: all 7 sections + deviations D1/D6/D7/D8 present")

    # 3. _profit_growth unit math --------------------------------------
    fd = {
        "inc_dates": np.array(["2021-03-31", "2022-03-31"], dtype="datetime64[ns]"),
        "inc_acc": np.array(["2021-05-15", "2022-05-15"], dtype="datetime64[ns]"),
        "opinc": np.array([100.0, 130.0]),
        "shares": np.array([10.0, 10.0]),
        "fy": np.array([2021, 2022]),
        "per": np.array(["Q1", "Q1"]),
        "bal_dates": np.array(["2021-03-31", "2022-03-31"], dtype="datetime64[ns]"),
        "bal_acc": np.array(["2021-05-15", "2022-05-15"], dtype="datetime64[ns]"),
        "be": np.array([1000.0, 1000.0]),
    }
    # Before the YoY quarter is announced: ineligible.
    assert pg._profit_growth(fd, pd.Timestamp("2022-05-01")) is None
    # After announcement: (130-100)/1000 = 0.03, 10 shares.
    got = pg._profit_growth(fd, pd.Timestamp("2022-05-31"))
    assert got is not None and abs(got[0] - 0.03) < 1e-12 and got[1] == 10.0, f"_profit_growth returned {got}"
    # No YoY counterpart at all: ineligible.
    fd1 = dict(fd)
    fd1["fy"] = np.array([2021, 2023])
    assert pg._profit_growth(fd1, pd.Timestamp("2023-05-31")) is None
    print("_profit_growth: YoY math + PIT gating + missing-YoY OK")

    # 4. Synthetic diag + matched builds -------------------------------
    px, member, fund = _synthetic_panel(n_sym=200)
    for kind in ("diag", "matched"):
        w, d = pg._build_weights(px, member, fund, kind)
        assert not w.empty, f"{kind}: empty weights"
        assert d["n_rebalances"] >= 10, f"{kind}: only {d['n_rebalances']} rebalances"
        pos = w.where(w > 0, 0.0).sum(axis=1)
        neg = w.where(w < 0, 0.0).sum(axis=1)
        assert np.allclose(pos, 1.0, atol=1e-9), f"{kind}: long leg sums {pos.min():.4f}..{pos.max():.4f}"
        assert np.allclose(neg, -1.0, atol=1e-9), f"{kind}: short leg sums {neg.min():.4f}..{neg.max():.4f}"
        # Determinism: rebuild and compare exactly.
        w2, _ = pg._build_weights(px, member, fund, kind)
        pd.testing.assert_frame_equal(w, w2)
        print(f"{kind}: dollar-neutral 1/-1 on every row, {d['n_rebalances']} rebalances, deterministic")
    # Diag per-half diagnostics form and are themselves 1/-1.
    _, dd = pg._build_weights(px, member, fund, "diag")
    assert dd["avg_hihi_large"] > 0 and dd["avg_hihi_small"] > 0
    assert dd["avg_groups"] >= 1.0, dd["avg_groups"]
    for gname in ("w_large", "w_small"):
        wg = dd[gname]
        assert wg is not None and not wg.empty
        pos = wg.where(wg > 0, 0.0).sum(axis=1)
        neg = wg.where(wg < 0, 0.0).sum(axis=1)
        assert np.allclose(pos, 1.0, atol=1e-9), gname
        assert np.allclose(neg, -1.0, atol=1e-9), gname
    print("diag: both size-half diagonals form, each 1/-1")
    _, dm = pg._build_weights(px, member, fund, "matched")
    assert dm["avg_deciles"] >= 5, dm["avg_deciles"]
    print(f"matched: avg {dm['avg_deciles']:.1f} momentum deciles per rebalance")

    # 5. run_mode entry points exist for the new modes ------------------
    assert callable(pg.run_mode) and callable(pg.run_mode_with_diag)
    print("run_mode / run_mode_with_diag: present")

    print("ALL PROFITGROWTH TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
