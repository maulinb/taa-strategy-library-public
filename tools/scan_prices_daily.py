#!/usr/bin/env python3
"""AST scan: strategy methods that accept `prices_daily` but ignore it or
replace it with disk reads.

Usage:  python tools/scan_prices_daily.py [--root .] [--markdown] [--json]

Classification per function/method that has a `prices_daily` parameter:
  IGNORED     - `prices_daily` is never read in the body.
  OVERRIDDEN  - read, but the body also reaches a disk read (directly or via
                a self./module helper) on a path not guarded by
                `if prices_daily is None` / fallback (heuristic: reported so a
                human can check).
  OK          - read and no unguarded disk read reachable.
Disk read = call to pd.read_*/read_csv/read_parquet/read_pickle/read_excel,
np.load/loadtxt, open(), ensure_cache(), load_cache()/any load_* function,
or a helper (self.X / cls.X / module function) that transitively does one.
"""

import argparse
import ast
import json
import pathlib
import sys

READ_ATTRS = {
    "read_csv",
    "read_parquet",
    "read_pickle",
    "read_excel",
    "read_feather",
    "read_hdf",
    "read_json",
    "read_table",
    "load",
    "loadtxt",
    "genfromtxt",
    "ensure_cache",
}


def call_name(node):
    f = node.func
    if isinstance(f, ast.Name):
        return None, f.id
    if isinstance(f, ast.Attribute):
        base = f.value
        b = base.id if isinstance(base, ast.Name) else None
        return b, f.attr
    return None, None


def is_direct_read(call):
    base, name = call_name(call)
    if name is None:
        return False
    if name in READ_ATTRS and name != "load":
        return True
    if name == "load" and base in ("np", "numpy", "pickle", "json", "joblib"):
        return True
    if name == "open" and base is None:
        return True
    if name.startswith("load_") or name.startswith("_load_") and base is None:
        return name.startswith("load_") or base is None
    return False


def describe(call):
    """Best-effort 'what it reads': first str constant / f-string in args."""
    for a in list(call.args) + [k.value for k in call.keywords]:
        for n in ast.walk(a):
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and n.value.strip():
                return n.value
    try:
        return ast.unparse(call)[:90]
    except Exception:
        return "?"


def guarded_by_none_check(fn, node):
    """True if `node` lies in an If branch testing prices_daily is None / not prices_daily."""
    for n in ast.walk(fn):
        if isinstance(n, (ast.If, ast.IfExp)):
            src = ast.unparse(n.test)
            if "prices_daily" in src:
                for b in ([*n.body] if isinstance(n.body, list) else [n.body]) + (
                    [*n.orelse] if isinstance(n.orelse, list) else [n.orelse]
                ):
                    for m in ast.walk(b):
                        if m is node:
                            return True
        if isinstance(n, ast.BoolOp) and "prices_daily" in ast.unparse(n):
            for m in ast.walk(n):
                if m is node:
                    return True
    return False


def scan_file(path):
    src = path.read_text(encoding="utf-8", errors="replace")
    try:
        tree = ast.parse(src)
    except SyntaxError as e:
        return [{"file": path.name, "error": str(e)}]
    # function table: (class or None, name) -> FunctionDef
    funcs = {}
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            funcs[(None, node.name)] = node
        elif isinstance(node, ast.ClassDef):
            for b in node.body:
                if isinstance(b, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    funcs[(node.name, b.name)] = b
    memo = {}

    def reads_of(key, stack=()):
        """List of (line, desc, via) disk reads reachable from function key."""
        if key in memo:
            return memo[key]
        if key in stack or key not in funcs:
            return []
        fn, out = funcs[key], []
        for c in ast.walk(fn):
            if not isinstance(c, ast.Call):
                continue
            if is_direct_read(c):
                out.append((c.lineno, describe(c), key[1]))
                continue
            base, name = call_name(c)
            tgt = None
            if base in ("self", "cls") and (key[0], name) in funcs:
                tgt = (key[0], name)
            elif base is None and (None, name) in funcs:
                tgt = (None, name)
            if tgt:
                for r in reads_of(tgt, stack + (key,)):
                    out.append(r)
        memo[key] = out
        return out

    results = []
    for (cls, name), fn in funcs.items():
        params = [a.arg for a in fn.args.args + fn.args.kwonlyargs]
        if "prices_daily" not in params:
            continue
        used = any(
            isinstance(n, ast.Name) and n.id == "prices_daily" and isinstance(n.ctx, ast.Load) for n in ast.walk(fn)
        )
        # call sites in this body that lead to disk reads
        sites = []
        for c in ast.walk(fn):
            if not isinstance(c, ast.Call):
                continue
            if used and guarded_by_none_check(fn, c):
                continue
            if is_direct_read(c):
                sites.append({"line": c.lineno, "call": ast.unparse(c.func), "reads": describe(c), "via": None})
                continue
            base, nm = call_name(c)
            tgt = (
                (cls, nm)
                if base in ("self", "cls") and (cls, nm) in funcs
                else ((None, nm) if base is None and (None, nm) in funcs else None)
            )
            if tgt and tgt != (cls, name):
                rs = reads_of(tgt)
                if rs:
                    sites.append(
                        {
                            "line": c.lineno,
                            "call": ast.unparse(c.func),
                            "reads": "; ".join(sorted({r[1] for r in rs}))[:160],
                            "via": f"{tgt[1]} (L{rs[0][0]})",
                        }
                    )
        status = "IGNORED" if not used else ("OVERRIDDEN" if sites else "OK")
        if status == "OK":
            continue
        results.append(
            {
                "file": path.name,
                "class": cls or "-",
                "method": name,
                "def_line": fn.lineno,
                "status": status,
                "sites": sites,
            }
        )
    return results


PRICE_HINTS = (
    "taa_prices",
    "TAA_PRICES",
    "OHLC",
    "ohlc",
    "_load_prices",
    "PRICE",
    "price",
    "stock_panel",
    "STOCK_PANEL",
    "_load_panel()",
    "constituent_panel",
    "sector_etfs",
)


def tier(r):
    """1 = arg never read (definitive bug); 2 = arg read but a price panel is
    re-read from disk on an unguarded path; 3 = arg read, only auxiliary
    (non-price: VIX/FRED/fundamentals/RF ...) disk data -- informational."""
    if r["status"] == "IGNORED":
        return 1
    blob = " ".join(s["reads"] + " " + s["call"] for s in r["sites"])
    return 2 if any(h in blob for h in PRICE_HINTS) else 3


def fix_for(r):
    t = tier(r)
    s = r["sites"][0] if r["sites"] else None
    helper = s["call"] if s else "the loader"
    if t == 1:
        return (
            f"Use the argument: `px = prices_daily if prices_daily is not None else {helper}(...)`"
            " and pass `px` into every downstream helper."
        )
    if t == 2:
        return (
            f"Guard `{helper}` behind `if prices_daily is None`, or derive the panel from "
            "`prices_daily` (OHLC/stock panels: accept an optional extra frame argument)."
        )
    return "Auxiliary input (not prices): OK to keep, but call through `ensure_cache` so a fresh clone works."


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--markdown", action="store_true")
    ap.add_argument("--all-methods", action="store_true", help="include helpers, not only run_* entry points")
    a = ap.parse_args()
    root = pathlib.Path(a.root)
    files = sorted(root.glob("strategy_*.py"))
    total_methods, rows = 0, []
    for f in files:
        src = f.read_text(encoding="utf-8", errors="replace")
        try:
            t = ast.parse(src)
        except SyntaxError:
            continue
        total_methods += sum(
            1
            for n in ast.walk(t)
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
            and "prices_daily" in [x.arg for x in n.args.args + n.args.kwonlyargs]
        )
        rows += scan_file(f)
    if not a.all_methods:
        rows = [r for r in rows if r["method"].startswith("run")]
    for r in rows:
        r["tier"] = tier(r)
        r["fix"] = fix_for(r)
    rows.sort(key=lambda r: (r["tier"], r["file"], r["def_line"]))
    if a.markdown:
        for t, title in (
            (1, "Tier 1 - `prices_daily` never read"),
            (2, "Tier 2 - read, but price panel re-read from disk"),
            (3, "Tier 3 - read; auxiliary (non-price) disk inputs only (informational)"),
        ):
            sel = [r for r in rows if r["tier"] == t]
            print(f"\n### {title} ({len(sel)})\n")
            print("| # | File | Class | Method (def line) | Disk-read line | Call | Reads | Suggested fix |")
            print("|---|---|---|---|---|---|---|---|")
            for i, r in enumerate(sel, 1):
                s0 = r["sites"][0] if r["sites"] else {"line": "-", "call": "-", "reads": "-", "via": None}
                via = f" (via {s0['via']})" if s0["via"] else ""
                rd = s0["reads"].replace("|", "\\|")[:110]
                print(
                    f"| {i} | `{r['file']}` | `{r['class']}` | `{r['method']}` (L{r['def_line']}) | "
                    f"L{s0['line']} | `{s0['call']}`{via} | `{rd}` | {r['fix']} |"
                )
        return
    if a.json:
        json.dump({"methods_with_prices_daily": total_methods, "flagged": rows}, sys.stdout, indent=1)
        return
    print(
        f"# tiers: 1={sum(r['tier'] == 1 for r in rows)} 2={sum(r['tier'] == 2 for r in rows)} 3={sum(r['tier'] == 3 for r in rows)}"
    )
    print(
        f"# methods with prices_daily param: {total_methods}; flagged: {len(rows)} "
        f"(IGNORED {sum(r['status'] == 'IGNORED' for r in rows)}, "
        f"OVERRIDDEN {sum(r['status'] == 'OVERRIDDEN' for r in rows)}) in "
        f"{len({r['file'] for r in rows})} files"
    )
    for r in rows:
        s = r["sites"]
        first = s[0] if s else {"line": "-", "call": "-", "reads": "(no disk read found; arg unused)", "via": None}
        print(
            f"T{r['tier']} {r['file']}:{r['def_line']} {r['class']}.{r['method']} {r['status']} "
            f"read@L{first['line']} {first['call']} -> {first['reads']}"
            + (f" via {first['via']}" if first['via'] else "")
        )
    sys.exit(1 if any(r['tier'] < 3 for r in rows) else 0)


if __name__ == "__main__":
    main()
