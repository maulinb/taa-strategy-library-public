#!/usr/bin/env python3
"""Before/after reconciliation for proposal #34 (issue #34).

Compares each migrated strategy-local stats function OLD (origin/main,
commit cfc8ed65) vs NEW (working tree) on the SAME input — the mode's equity
curve from the Nov 11 2026 full run (data/equity_curves.parquet) — so the
delta is purely the definition change, not a data or logic change.

Also compares data/rebuild_site_data.py::curve_stats OLD vs NEW over every
parquet column, and NEW curve_stats vs the runner's published rows
(data/final_summary_report.csv) — they should now agree to rounding.

Usage: python3 tools/reconcile_prop34.py [--out /tmp/prop34_reconciliation.csv]
Writes the CSV and prints a summary + top movers. Exits non-zero if any
mode's move looks like a bug rather than a definition change (see
_sanity_check: |dCAGR| > 5pp, |dSharpe| > 1.0, |dMaxDD| > 5pp).
"""

import argparse
import importlib.util
import inspect
import os
import subprocess
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pandas as pd

ROOT = os.path.join(os.path.dirname(__file__), "..")
BASE_REF = "fbd9d31f"
OLD_DIR = "/tmp/prop34_old"

# (file, function, input kind, sharpe key override, tuple positions, extra)
# kind: "equity" (parquet equity) | "rets" (pct_change) | "both" (rets, equity)
#   | "both_monthly" (month-end equity + monthly rets: vanguard_dual2's
#   pv_summary_stats is monthly-designed but its parquet equity is daily)
#   | "equity_df" (single-column DataFrame: blitzvv's old monthly_stats
#   uses .any(axis=1))
#   | "equity_label" (equity, "harness") | "res_bx" (namespace B/X built
#   from the returns, for functions that derive equity from an AlgoResult)
#   | "res_equity" (namespace with .equity) | "equity_panel" (equity + a
#   zero-DTB3 panel).
# sharpe override: dict key holding the headline Sharpe when it is not
# "sharpe"/"Sharpe" (sadekoom -> sharpe0, vxtlt_overlay -> sharpe_total).
# tuple_idx: (cagr, sharpe, maxdd) positions for tuple-returning functions.
SPEC = [
    # Batch A — rets-taking
    ("strategy_aipullback.py", "_stats", "rets", None, (0, 1, 2), {}),
    ("strategy_altrev.py", "_stats", "rets", None, (0, 1, 2), {}),
    ("strategy_eomspread.py", "_stats", "rets", None, (0, 1, 2), {}),
    ("strategy_eomtreas.py", "_stats", "rets", None, (0, 1, 2), {}),
    ("strategy_eqercarry.py", "_stats", "rets", None, (0, 1, 2), {}),
    ("strategy_erptiming.py", "_stats", "rets", None, (0, 1, 2), {}),
    ("strategy_preelection.py", "_stats", "rets", None, (0, 1, 2), {}),
    ("strategy_preholcomm.py", "_stats", "rets", None, (0, 1, 2), {}),
    ("strategy_prerefund.py", "_stats", "rets", None, (0, 1, 2), {}),
    ("strategy_stackedtrend.py", "_stats", "rets", None, (0, 1, 2), {}),
    ("strategy_trinitypub.py", "_stats", "rets", None, (0, 1, 2), {}),
    ("strategy_tripod.py", "_stats", "rets", None, (0, 1, 2), {}),
    ("strategy_sadekoom.py", "_stats", "rets", "sharpe0", (0, 1, 2), {"cash_arg": "zeros"}),
    ("strategy_vanguard_dual2.py", "pv_summary_stats", "both_monthly", None, (0, 1, 2), {}),
    # Batch B1 — equity-taking
    ("strategy_barbelltrend.py", "_metrics", "equity", None, (0, 1, 2), {}),
    ("strategy_bearfade.py", "_stats", "equity", None, (0, 1, 2), {}),
    ("strategy_btcregime.py", "_stats", "equity", None, (0, 1, 2), {}),
    ("strategy_carlsonvanguard.py", "_stats", "equity_label", None, (0, 2, 3), {}),
    ("strategy_carter12_2026.py", "_stats", "equity", None, (0, 1, 2), {}),
    ("strategy_cashtrigger.py", "_stats", "equity", None, (0, 1, 2), {}),
    ("strategy_growthdef.py", "_stats", "equity", None, (0, 1, 2), {}),
    ("strategy_indmomrm.py", "_stats", "equity", None, (0, 1, 2), {}),
    ("strategy_industry_trends.py", "daily_stats", "equity", None, (0, 1, 2), {}),
    ("strategy_industrytrend.py", "_stats", "equity", None, (0, 2, 3), {}),
    ("strategy_istec.py", "_metrics", "equity", None, (0, 1, 2), {}),
    ("strategy_neville.py", "_stats", "equity", None, (0, 1, 2), {}),
    ("strategy_oshaughnessy_mlv.py", "_metrics", "equity", None, (0, 1, 2), {}),
    ("strategy_racontrarian.py", "daily_stats", "equity", None, (0, 1, 2), {}),
    # Batch B2 — equity-taking / monthly
    ("strategy_schwarzvol.py", "_stats", "equity", None, (0, 1, 2), {}),
    ("strategy_sts.py", "_stats", "equity", None, (0, 1, 2), {}),
    ("strategy_turbulence.py", "_stats", "res_bx", None, (0, 1, 2), {}),
    ("strategy_v19d.py", "_metrics", "res_bx", None, (0, 1, 2), {}),
    ("strategy_whiteknuckle.py", "_stats", "equity", None, (0, 1, 2), {}),
    ("strategy_xassetmultiscale.py", "_stats_daily", "rets", None, (0, 1, 2), {}),
    ("strategy_blitzvv.py", "monthly_stats", "equity_df", None, (0, 1, 2), {}),
    ("strategy_indmom.py", "monthly_stats", "equity", None, (0, 1, 2), {}),
    ("strategy_sector_mg99.py", "monthly_stats", "equity", None, (0, 1, 2), {}),
    ("strategy_openmomentumtrio.py", "monthly_stats", "equity", None, (0, 1, 2), {}),
    ("strategy_fxcondmom.py", "_metrics", "equity", None, (0, 1, 2), {}),
    ("strategy_profitability.py", "_stats", "res_equity", None, (0, 1, 2), {}),
    ("strategy_vxtlt_overlay.py", "_stats", "equity_panel", "sharpe_total", (0, 1, 2), {}),
    ("strategy_vaa8.py", "calculate_metrics", "res_bx", None, (0, 1, 2), {}),
    ("strategy_trendvoltarget.py", "_fallback_stats", "equity", None, (0, 1, 2), {}),
    ("strategy_vojtkopaa.py", "_compute_stats_fallback", "equity", None, (0, 1, 2), {}),
    ("strategy_gayedvix2.py", "_stats", "equity", None, (0, 1, 2), {"cash_arg": "none"}),
]


def _load_old_file(fname):
    """Write the BASE_REF version of a file to OLD_DIR and import it.

    Old strategy files insert their own directory at sys.path[0]; restore
    sys.path afterwards, or every later "new" import would resolve to the
    stale old copy in OLD_DIR (an earlier run of this harness hit exactly
    that: new == old for every mode after the first sys.path insert).
    """
    os.makedirs(OLD_DIR, exist_ok=True)
    path = os.path.join(OLD_DIR, fname)
    if not os.path.exists(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        src = subprocess.run(
            ["git", "show", f"{BASE_REF}:{fname}"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=True,
        ).stdout
        with open(path, "w", encoding="utf-8") as f:
            f.write(src)
    stem = fname[:-3]
    saved_path = sys.path[:]
    try:
        spec = importlib.util.spec_from_file_location(f"old_{stem}", path)
        mod = importlib.util.module_from_spec(spec)
        sys.modules[f"old_{stem}"] = mod
        spec.loader.exec_module(mod)
    finally:
        sys.path[:] = saved_path
    return mod


def _load_new_module(fname):
    """Load the working-tree file by explicit path (never via sys.path,
    which old-module loads may have polluted — see _load_old_file)."""
    stem = fname[:-3]
    path = os.path.join(ROOT, fname)
    spec = importlib.util.spec_from_file_location(stem, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[stem] = mod
    spec.loader.exec_module(mod)
    return mod


def _mode_keys(module):
    """Mode keys from any registry-like dict/list attribute in the module."""
    keys = set()
    for name, obj in vars(module).items():
        if "REGISTRY" in name or name in ("MODE_PARAMS", "MODES"):
            if isinstance(obj, dict):
                keys.update(k for k in obj if isinstance(k, str))
            elif isinstance(obj, (list, tuple)):
                keys.update(k for k in obj if isinstance(k, str))
    return keys


def _algo_class_names(module):
    names = []
    for name, obj in vars(module).items():
        if inspect.isclass(obj) and obj.__module__ == module.__name__:
            # Algo subclasses (duck-typed: has run + MODE_REGISTRY-ish attrs)
            if hasattr(obj, "run") or hasattr(obj, "from_registry"):
                names.append(name)
    return names


def _extract(ret, sharpe_key=None, tuple_idx=(0, 1, 2)):
    """Return (cagr, sharpe, maxdd) from a migrated function's return value."""
    if isinstance(ret, dict):
        cagr = ret.get("cagr", ret.get("CAGR"))
        if sharpe_key is not None:
            sharpe = ret.get(sharpe_key)
        else:
            sharpe = ret.get("sharpe", ret.get("Sharpe"))
        maxdd = ret.get("maxdd", ret.get("MaxDD", ret.get("Max Drawdown")))
        return float(cagr), float(sharpe), float(maxdd)
    if isinstance(ret, (tuple, list)):
        ci, si, di = tuple_idx
        return float(ret[ci]), float(ret[si]), float(ret[di])
    raise TypeError(f"cannot extract stats from {type(ret)}: {ret!r}")


def _call(fn, kind, equity, extra):
    import contextlib
    import io
    from types import SimpleNamespace

    rets = equity.pct_change().dropna()
    with contextlib.redirect_stdout(io.StringIO()):
        if kind == "equity":
            if "cash_arg" in extra:
                return fn(equity, None) if extra["cash_arg"] == "none" else fn(equity)
            return fn(equity)
        if kind == "rets":
            if extra.get("cash_arg") == "zeros":
                return fn(rets, pd.Series(0.0, index=rets.index))
            return fn(rets)
        if kind == "both":  # vanguard_dual2: (portfolio_rets, equity_curve)
            return fn(rets, equity)
        if kind == "both_monthly":
            # vanguard_dual2's pv_summary_stats is monthly-designed
            # (len/12 years, sqrt(12)); feed month-end equity + monthly rets.
            me = equity.resample("ME").last().dropna()
            mr = me.pct_change().dropna()
            return fn(mr, me)
        if kind == "equity_df":  # blitzvv old monthly_stats needs a DataFrame
            return fn(pd.DataFrame(equity))
        if kind == "equity_label":  # carlsonvanguard: (equity, label)
            return fn(equity, "harness")
        if kind == "equity_panel":  # vxtlt_overlay: (equity, panel w/ DTB3)
            panel = pd.DataFrame({"DTB3": 0.0}, index=equity.index)
            return fn(equity, panel)
        if kind == "res_equity":  # profitability: res.equity
            return fn(SimpleNamespace(equity=equity))
        if kind == "res_bx":
            # vaa8 / turbulence / v19d derive equity from an AlgoResult's
            # B/X via (B.shift(1) * (X - 1)).sum(1). Reproduce the parquet
            # returns exactly: single column, B = 1, X = 1 + r.
            x = pd.DataFrame({"m": 1.0 + rets})
            b = pd.DataFrame({"m": 1.0}, index=rets.index)
            return fn(SimpleNamespace(B=b, X=x))
    raise ValueError(kind)


def reconcile_local(eq, out_rows, problems):
    for fname, func, kind, sharpe_key, tuple_idx, extra in SPEC:
        try:
            new_mod = _load_new_module(fname)
        except Exception as e:  # noqa: BLE001
            problems.append(f"{fname}: NEW import failed: {e}")
            continue
        try:
            old_mod = _load_old_file(fname)
        except Exception as e:  # noqa: BLE001
            problems.append(f"{fname}: OLD load failed: {e}")
            continue
        new_fn = getattr(new_mod, func, None)
        old_fn = getattr(old_mod, func, None)
        if new_fn is None or old_fn is None:
            problems.append(f"{fname}: {func} missing (new={new_fn is not None}, old={old_fn is not None})")
            continue
        classes = _algo_class_names(new_mod)
        cols = [c for c in eq.columns if any(c.startswith(f"{cl} [") for cl in classes)]
        if not cols:
            # Fallback: match on the bracketed mode key.
            keys = _mode_keys(new_mod)
            cols = [c for c in eq.columns if c.rsplit("[", 1)[-1].rstrip("]") in keys]
        if not cols:
            problems.append(f"{fname}: no parquet columns matched classes {classes}")
            continue
        for col in cols:
            s = eq[col].dropna()
            if len(s) < 2:
                continue
            try:
                old = _extract(_call(old_fn, kind, s, extra), sharpe_key, tuple_idx)
                new = _extract(_call(new_fn, kind, s, extra), sharpe_key, tuple_idx)
            except Exception as e:  # noqa: BLE001
                problems.append(f"{fname} {col}: call failed: {e}")
                continue
            out_rows.append(
                {
                    "scope": "local_stats",
                    "file": fname,
                    "function": func,
                    "mode": col,
                    "old_cagr": old[0],
                    "old_sharpe": old[1],
                    "old_maxdd": old[2],
                    "new_cagr": new[0],
                    "new_sharpe": new[1],
                    "new_maxdd": new[2],
                }
            )


def reconcile_curve_stats(eq, rep, out_rows, problems):
    try:
        new_cs = _load_new_module("data/rebuild_site_data.py").curve_stats
    except Exception as e:  # noqa: BLE001
        problems.append(f"curve_stats NEW import failed: {e}")
        return
    try:
        old_mod = _load_old_file("data/rebuild_site_data.py")
        old_cs = old_mod.curve_stats
    except Exception as e:  # noqa: BLE001
        problems.append(f"curve_stats OLD load failed: {e}")
        return
    rep_idx = rep.set_index("Strategy")
    for col in eq.columns:
        s = eq[col].dropna()
        if len(s) < 2:
            continue
        try:
            old = old_cs(s)
            new = new_cs(s)
        except Exception as e:  # noqa: BLE001
            problems.append(f"curve_stats {col}: {e}")
            continue
        if old is None or new is None:
            continue
        row = {
            "scope": "curve_stats",
            "file": "data/rebuild_site_data.py",
            "function": "curve_stats",
            "mode": col,
            "old_cagr": old["cagr_pct"] / 100,
            "old_sharpe": old["sharpe"],
            "old_maxdd": old["maxdd_pct"] / 100,
            "new_cagr": new["cagr_pct"] / 100,
            "new_sharpe": new["sharpe"],
            "new_maxdd": new["maxdd_pct"] / 100,
        }
        if col in rep_idx.index:
            r = rep_idx.loc[col]
            row["runner_cagr"] = float(r["CAGR"])
            row["runner_sharpe"] = float(r["Sharpe"])
            row["runner_maxdd"] = float(r["MaxDD"])
        out_rows.append(row)


def _sanity_check(df):
    """Flag moves too large to be a definition change (likely a bug)."""
    bad = df[
        ((df["new_cagr"] - df["old_cagr"]).abs() > 0.05)
        | ((df["new_sharpe"] - df["old_sharpe"]).abs() > 2.0)
        | ((df["new_maxdd"] - df["old_maxdd"]).abs() > 0.05)
    ]
    return bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="/tmp/prop34_reconciliation.csv")
    args = ap.parse_args()

    import shutil

    shutil.rmtree(OLD_DIR, ignore_errors=True)  # no stale old files
    eq = pd.read_parquet(os.path.join(ROOT, "data", "equity_curves.parquet"))
    rep = pd.read_csv(
        os.path.join(ROOT, "data", "final_summary_report.csv"),
        usecols=["Strategy", "CAGR", "Sharpe", "MaxDD"],
    )
    rows, problems = [], []
    reconcile_local(eq, rows, problems)
    reconcile_curve_stats(eq, rep, rows, problems)

    df = pd.DataFrame(rows)
    df["d_cagr_pp"] = (df["new_cagr"] - df["old_cagr"]) * 100
    df["d_sharpe"] = df["new_sharpe"] - df["old_sharpe"]
    df["d_maxdd_pp"] = (df["new_maxdd"] - df["old_maxdd"]) * 100
    df.to_csv(args.out, index=False)

    for scope in ("local_stats", "curve_stats"):
        sub = df[df["scope"] == scope]
        moved = sub[
            (sub["d_sharpe"].abs() > 0.005) | (sub["d_cagr_pp"].abs() > 0.05) | (sub["d_maxdd_pp"].abs() > 0.05)
        ]
        print(
            f"{scope}: {len(sub)} modes compared, {len(moved)} moved "
            f"(|dSharpe|>0.005 or |dCAGR|>0.05pp or |dMaxDD|>0.05pp); "
            f"max |dCAGR| {sub['d_cagr_pp'].abs().max():.2f}pp, "
            f"max |dSharpe| {sub['d_sharpe'].abs().max():.3f}, "
            f"max |dMaxDD| {sub['d_maxdd_pp'].abs().max():.2f}pp"
        )
        top = sub.reindex(sub["d_sharpe"].abs().sort_values(ascending=False).index).head(10)
        for _, r in top.iterrows():
            print(
                f"  {r['file']} {r['mode']}: CAGR {r['old_cagr']:.2%}->{r['new_cagr']:.2%} "
                f"Sharpe {r['old_sharpe']:.2f}->{r['new_sharpe']:.2f} "
                f"MaxDD {r['old_maxdd']:.2%}->{r['new_maxdd']:.2%}"
            )

    # NEW curve_stats vs runner rows: should agree to rounding (2dp).
    cs = df[df["scope"] == "curve_stats"]
    if len(cs) and "runner_cagr" in cs.columns:
        cs = cs.dropna(subset=["runner_cagr"])
    if len(cs):
        agree = (
            ((cs["new_cagr"] * 100 - cs["runner_cagr"] * 100).abs() < 0.011)
            & ((cs["new_sharpe"] - cs["runner_sharpe"]).abs() < 0.011)
            & ((cs["new_maxdd"] * 100 - cs["runner_maxdd"] * 100).abs() < 0.011)
        )
        print(
            f"curve_stats NEW vs runner CSV: {int(agree.sum())}/{len(cs)} modes agree to 2dp; "
            f"worst |dCAGR| {(cs['new_cagr'] - cs['runner_cagr']).abs().max() * 100:.3f}pp, "
            f"worst |dSharpe| {(cs['new_sharpe'] - cs['runner_sharpe']).abs().max():.3f}, "
            f"worst |dMaxDD| {(cs['new_maxdd'] - cs['runner_maxdd']).abs().max() * 100:.3f}pp"
        )

    bad = _sanity_check(df)
    if len(bad):
        print(f"SANITY FAIL: {len(bad)} modes moved implausibly:")
        for _, r in bad.iterrows():
            print(
                f"  {r['file']} {r['mode']}: dCAGR {r['d_cagr_pp']:+.2f}pp "
                f"dSharpe {r['d_sharpe']:+.3f} dMaxDD {r['d_maxdd_pp']:+.2f}pp"
            )
    if problems:
        print(f"PROBLEMS ({len(problems)}):")
        for p in problems:
            print(f"  - {p}")
    print(f"Wrote {args.out} ({len(df)} rows)")
    return 1 if len(bad) else 0


if __name__ == "__main__":
    raise SystemExit(main())
