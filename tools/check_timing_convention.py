#!/usr/bin/env python3
"""Timing-convention test for strategy weight frames.

Repo convention under test
--------------------------
``B`` is ambiguous unless the strategy says which date it belongs to:

* ``signal-date``: ``B.loc[t]`` is the target decided at the close of ``t``.
  It must not earn the return that ends at ``t``.  Use runner-style
  ``B.shift(1)`` before multiplying by daily price relatives ``X - 1``.
* ``holdings-date``: ``B.loc[t]`` is already the portfolio held during
  ``t``.  ``AlgoResult`` may apply it on day ``t``.  The runner shift is
  still look-ahead-safe for these files, but it adds one extra day of lag.

This is a static source test in the style of the other ``test_*.py``
harnesses.  It does not import or run the strategies (several of those
imports download data); it inspects how the returned ``B`` is built.

Run from the repo root:

    python test_timing_convention.py

It can also read one or more local source copies:

    python test_timing_convention.py \
        --source-dir . --out timing_classification.csv
"""

import argparse
import ast
import csv
import os
import re
import sys
from pathlib import Path

os.environ.setdefault("MPLBACKEND", "Agg")

import pandas as pd

MANDATORY_FILES = [
    "strategy_faa2.py",
    "strategy_gem4.py",
    "strategy_laa2.py",
    "strategy_gtaa4.py",
    "strategy_vaa8.py",
    "strategy_daa3.py",
    "strategy_haa3.py",
]

SIGNAL_DATE = "signal-date"
HOLDINGS_DATE = "holdings-date"
UNCLEAR = "unclear"

RUNNER_APPLICATION = "B.shift(1).fillna(0) * (X - 1)"


# ---------------------------------------------------------------------------
# Small source helpers
# ---------------------------------------------------------------------------


def _line_evidence(lines, lineno, limit=180):
    """Return one compact ``L<line>: <source>`` evidence string."""
    if lineno is None or lineno < 1 or lineno > len(lines):
        return ""
    text = " ".join(lines[lineno - 1].strip().split())
    return f"L{lineno}: {text[:limit]}"


def _find_line(lines, needle, start=1, end=None):
    end = end or len(lines)
    for lineno in range(start, min(end, len(lines)) + 1):
        if needle in lines[lineno - 1]:
            return lineno
    return None


def _source_segment(source, node):
    try:
        return ast.get_source_segment(source, node) or ""
    except Exception:
        return ""


def _call_name(call):
    func = call.func
    if isinstance(func, ast.Name):
        return func.id
    if isinstance(func, ast.Attribute):
        return func.attr
    return ""


def _is_algo_result_call(node):
    return isinstance(node, ast.Call) and _call_name(node) == "AlgoResult"


def _weights_expr(call):
    """Second positional argument (or B=...) of an AlgoResult call."""
    for keyword in call.keywords:
        if keyword.arg == "B":
            return keyword.value
    if len(call.args) >= 2:
        return call.args[1]
    return None


def _assignments(method):
    """Map simple variable names to their assignment nodes in a method."""
    out = {}
    for node in ast.walk(method):
        targets = []
        value = None
        if isinstance(node, ast.Assign):
            targets = node.targets
            value = node.value
        elif isinstance(node, ast.AnnAssign) and node.value is not None:
            targets = [node.target]
            value = node.value
        for target in targets:
            if isinstance(target, ast.Name):
                out.setdefault(target.id, []).append((node, value))
    return out


def _expr_uses_shift(expr_source, variable=None):
    if variable:
        pattern = rf"\b{re.escape(variable)}\b[^\n;]*\.shift\(\s*1\s*\)"
        if re.search(pattern, expr_source):
            return True
    return ".shift(1)" in expr_source


def _method_result_calls(method):
    return [node for node in ast.walk(method) if _is_algo_result_call(node)]


# ---------------------------------------------------------------------------
# Classification
# ---------------------------------------------------------------------------


def _classify_method(source, lines, method):
    """Classify one method by the B it puts into AlgoResult.

    Returns (classification, returned_B, evidence, note).  The test is
    deliberately conservative: an internally shifted *return calculation*
    does not make the returned frame holdings-date if the frame itself is
    returned unshifted.
    """
    evidence = []
    note = ""
    calls = _method_result_calls(method)
    if not calls:
        return UNCLEAR, "", [_line_evidence(lines, method.lineno)], "method does not construct AlgoResult directly"

    assignments = _assignments(method)
    classifications = []
    returned_names = []

    for call in calls:
        expr = _weights_expr(call)
        if expr is None:
            classifications.append(UNCLEAR)
            evidence.append(_line_evidence(lines, call.lineno))
            continue

        expr_source = _source_segment(source, expr)
        call_evidence = _line_evidence(lines, call.lineno)

        # Empty-frame abort returns are not a portfolio weight frame.
        if isinstance(expr, ast.Call) and _call_name(expr) == "DataFrame" and not expr.args and not expr.keywords:
            continue

        # Direct holdings-date forms: AlgoResult(X, B.shift(1), ...) or a
        # chained monthly -> ffill -> shift(1) expression.
        if _expr_uses_shift(expr_source):
            classifications.append(HOLDINGS_DATE)
            evidence.append(call_evidence)
            continue

        # Unwrap simple slices/accessors such as B_d.loc[start:] / B_d.iloc[1:].
        base_expr = expr
        while isinstance(base_expr, (ast.Subscript, ast.Attribute)):
            base_expr = base_expr.value
        if not isinstance(base_expr, ast.Name):
            # A computed expression with no visible shift is not enough
            # evidence to call it holdings-date.
            classifications.append(UNCLEAR)
            evidence.append(call_evidence)
            continue

        var = base_expr.id
        returned_names.append(var)
        var_assignments = assignments.get(var, [])
        assignment_sources = [_source_segment(source, value) for _, value in var_assignments]
        "\n".join(assignment_sources)

        # The returned variable itself was shifted, in one statement or in
        # a chained monthly-weights expansion.
        shifted_assignment = any(_expr_uses_shift(text, var) or ".shift(1)" in text for text in assignment_sources)
        if shifted_assignment:
            classifications.append(HOLDINGS_DATE)
            for node, _ in var_assignments:
                if ".shift(1)" in _source_segment(source, assignments[var][0][1]):
                    pass
                evidence.append(_line_evidence(lines, node.lineno))
            continue

        # GTAA-style: an intermediate target frame is shifted by one
        # *monthly* row and the daily loop copies that intermediate into
        # the returned frame.  The new month-end signal is deliberately
        # not in B on its own signal date.
        intermediate_shift = False
        for other_var, other_assignments in assignments.items():
            if other_var == var:
                continue
            for node, value in other_assignments:
                value_source = _source_segment(source, value)
                if ".shift(1)" in value_source and other_var in _source_segment(source, method):
                    # Only count it if the shifted intermediate is read
                    # while filling the returned frame.
                    method_source = _source_segment(source, method)
                    fill_pattern = rf"{re.escape(other_var)}\.loc\["
                    if re.search(fill_pattern, method_source):
                        intermediate_shift = True
                        evidence.append(_line_evidence(lines, node.lineno))
                        break
            if intermediate_shift:
                break
        if intermediate_shift:
            classifications.append(HOLDINGS_DATE)
            evidence.append(call_evidence)
            note = "monthly target frame is shifted before daily fill"
            continue

        # A reindex/ffill expansion of monthly weights, with no shift in
        # any assignment to the returned variable, is signal-date.
        if any(".reindex(" in text and "ffill" in text for text in assignment_sources):
            classifications.append(SIGNAL_DATE)
            for node, _ in var_assignments:
                evidence.append(_line_evidence(lines, node.lineno))
            evidence.append(call_evidence)
            continue

        # Signal-date forms: monthly weights are reindexed/ffilled onto
        # the daily index with no shift, or a daily loop writes the new
        # target/shares into the returned frame on the signal date.
        method_source = _source_segment(source, method)
        signal_patterns = [
            rf"\b{re.escape(var)}\b[^\n;]*\.reindex\([^\n;]*ffill",
            rf"\b{re.escape(var)}\b[^\n;]*\.reindex\([^\n;]*method\s*=\s*['\"]ffill",
            rf"\b{re.escape(var)}\.loc\[[^\]]+\]\s*=",
            rf"\b{re.escape(var)}\.iloc\[[^\]]+\]\s*=",
        ]
        if any(re.search(pattern, method_source, flags=re.S) for pattern in signal_patterns):
            classifications.append(SIGNAL_DATE)
            for node, _ in var_assignments:
                evidence.append(_line_evidence(lines, node.lineno))
            evidence.append(call_evidence)
            continue

        classifications.append(UNCLEAR)
        evidence.append(call_evidence)

    # Evidence should point at the actual construction, not only the call.
    # Add the first shifted/ffill construction line in the method if the
    # AST evidence above only captured the AlgoResult call.
    method_source = _source_segment(source, method)
    for needle in (".shift(1)", "method='ffill'", 'method="ffill"', ".ffill()"):
        lineno = _find_line(lines, needle, method.lineno, getattr(method, "end_lineno", len(lines)))
        if lineno:
            item = _line_evidence(lines, lineno)
            if item not in evidence:
                evidence.append(item)
            break

    if classifications and all(c == HOLDINGS_DATE for c in classifications):
        classification = HOLDINGS_DATE
    elif classifications and all(c == SIGNAL_DATE for c in classifications):
        classification = SIGNAL_DATE
    else:
        classification = UNCLEAR
        if len(set(classifications)) > 1:
            note = (note + " mixed AlgoResult weight constructions").strip()

    return classification, ",".join(sorted(set(returned_names))), [item for item in evidence if item], note


def _classify_class(source, lines, class_node):
    """Classify the primary run path of one class."""
    methods = {}
    for node in class_node.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            methods[node.name] = node

    _source_segment(source, class_node)
    bases = []
    for base in class_node.bases:
        bases.append(_source_segment(source, base))
    inherits_algo = any(base.strip().endswith("Algo") for base in bases)

    if "run_daily_direct" in methods:
        method = methods["run_daily_direct"]
        classification, returned_b, evidence, note = _classify_method(source, lines, method)
        return classification, f"{class_node.name}.run_daily_direct", returned_b, evidence, note

    if "run" in methods:
        method = methods["run"]
        run_source = _source_segment(source, method)
        if "run_daily_direct" in run_source:
            return (
                UNCLEAR,
                f"{class_node.name}.run",
                "",
                [_line_evidence(lines, method.lineno)],
                "run() delegates to a run_daily_direct not present here",
            )
        if _method_result_calls(method):
            classification, returned_b, evidence, note = _classify_method(source, lines, method)
            return classification, f"{class_node.name}.run", returned_b, evidence, note
        if "super().run" in run_source or "Algo.weights" in run_source:
            return (
                HOLDINGS_DATE,
                f"{class_node.name}.run",
                "B",
                [_line_evidence(lines, method.lineno)],
                "delegates to Algo.run/Algo.weights",
            )
        return (
            UNCLEAR,
            f"{class_node.name}.run",
            "",
            [_line_evidence(lines, method.lineno)],
            "custom run() returns no directly inspected AlgoResult B",
        )

    if inherits_algo:
        return (
            HOLDINGS_DATE,
            f"{class_node.name} (Algo.run)",
            "B",
            [_line_evidence(lines, class_node.lineno)],
            "no run override; Algo.weights writes B before step()",
        )

    return UNCLEAR, class_node.name, "", [_line_evidence(lines, class_node.lineno)], "no Algo run path found"


def classify_file(path):
    source = Path(path).read_text(encoding="utf-8", errors="replace")
    lines = source.splitlines()
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        return {
            "file": Path(path).name,
            "classification": UNCLEAR,
            "primary_method": "",
            "returned_B": "",
            "evidence": f"SyntaxError at parse: {exc}",
            "standalone_algoresult": "do not rely on it until resolved",
            "runner_application": RUNNER_APPLICATION,
            "notes": "source did not parse",
        }

    class_nodes = [node for node in tree.body if isinstance(node, ast.ClassDef)]
    # Module-level AlgoResult construction (a few older files build a
    # result outside a class) is a fallback, not the primary path.
    results = []
    for class_node in class_nodes:
        bases = [_source_segment(source, base) for base in class_node.bases]
        has_daily = any(
            isinstance(node, ast.FunctionDef) and node.name == "run_daily_direct" for node in class_node.body
        )
        if any(base.strip().endswith("Algo") for base in bases) or has_daily:
            results.append(_classify_class(source, lines, class_node))

    if not results:
        return {
            "file": Path(path).name,
            "classification": UNCLEAR,
            "primary_method": "",
            "returned_B": "",
            "evidence": _line_evidence(lines, 1),
            "standalone_algoresult": "do not rely on it until resolved",
            "runner_application": RUNNER_APPLICATION,
            "notes": "no Algo subclass or run_daily_direct class found",
        }

    classifications = [item[0] for item in results]
    if all(c == HOLDINGS_DATE for c in classifications):
        classification = HOLDINGS_DATE
    elif all(c == SIGNAL_DATE for c in classifications):
        classification = SIGNAL_DATE
    else:
        classification = UNCLEAR

    evidence = []
    methods = []
    returned = []
    notes = []
    for _, method, returned_b, ev, note in results:
        methods.append(method)
        if returned_b:
            returned.append(returned_b)
        evidence.extend(ev)
        if note:
            notes.append(note)
    if len(set(classifications)) > 1:
        notes.append("classes in this file do not share one B convention")

    if classification == SIGNAL_DATE:
        standalone = "UNSAFE: AlgoResult applies the signal-date target same-day"
    elif classification == HOLDINGS_DATE:
        standalone = "timing-consistent: B is already held during the day"
    else:
        standalone = "do not rely on it until B construction is resolved"

    return {
        "file": Path(path).name,
        "classification": classification,
        "primary_method": "; ".join(methods),
        "returned_B": ",".join(sorted(set(returned))),
        "evidence": " | ".join(dict.fromkeys(evidence)),
        "standalone_algoresult": standalone,
        "runner_application": RUNNER_APPLICATION,
        "notes": "; ".join(dict.fromkeys(notes)),
    }


# ---------------------------------------------------------------------------
# Synthetic timing assertion
# ---------------------------------------------------------------------------


def assert_runner_shift_is_safe():
    """A target decided at close t must not earn the return ending at t."""
    idx = pd.to_datetime(["2026-01-01", "2026-01-02", "2026-01-05"])
    # The signal date (Jan 2) itself rises 10%; the next day is flat.
    X = pd.DataFrame({"AAA": [1.00, 1.10, 1.00]}, index=idx)
    B = pd.DataFrame({"AAA": [0.00, 1.00, 1.00]}, index=idx)

    same_day = ((X - 1) * B).sum(axis=1)
    runner = ((X - 1) * B.shift(1).fillna(0)).sum(axis=1)

    assert abs(same_day.iloc[1] - 0.10) < 1e-12, "synthetic same-day check failed"
    assert abs(runner.iloc[1] - 0.00) < 1e-12, "runner shift earned the signal-day return"
    assert B.shift(1).fillna(0).iloc[1, 0] == 0.00
    print("Synthetic timing check: PASS (signal-date B earns 0.00 on its signal date under B.shift(1))")


# ---------------------------------------------------------------------------
# Main, in the repo's other test_*.py harness style
# ---------------------------------------------------------------------------


def collect_strategy_files(source_dirs):
    found = {}
    for source_dir in source_dirs:
        root = Path(source_dir)
        if not root.exists():
            continue
        for path in sorted(root.rglob("strategy_*.py")):
            # First source dir wins; this lets a caller put the repo root
            # ahead of cached copies without double-counting a file.
            found.setdefault(path.name, path)
    return [found[name] for name in sorted(found)]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--source-dir",
        action="append",
        default=None,
        help="local directory to read strategy_*.py from (repeatable); "
        "default: this file's directory and the current directory",
    )
    parser.add_argument("--out", default="timing_classification.csv", help="CSV classification table to write")
    parser.add_argument(
        "--known-file-list",
        default=None,
        help="optional text file of strategy filenames known to exist; files not found locally are reported as unclear",
    )
    args = parser.parse_args(argv)

    if args.source_dir:
        source_dirs = args.source_dir
    else:
        source_dirs = [str(Path(__file__).resolve().parent), os.getcwd()]

    files = collect_strategy_files(source_dirs)
    print(f"Reading {len(files)} local strategy files from: " + ", ".join(source_dirs))

    missing = [name for name in MANDATORY_FILES if name not in {path.name for path in files}]
    if missing:
        print("FAIL: mandatory strategy files not found locally: " + ", ".join(missing))
        print("Run from the repo root, or pass --source-dir for each local copy.")
        return 2

    assert_runner_shift_is_safe()

    rows = [classify_file(path) for path in files]

    if args.known_file_list:
        known = {
            line.strip()
            for line in Path(args.known_file_list).read_text().splitlines()
            if line.strip().startswith("strategy_")
        }
        found_names = {path.name for path in files}
        for name in sorted(known - found_names):
            rows.append(
                {
                    "file": name,
                    "classification": UNCLEAR,
                    "primary_method": "not examined locally",
                    "returned_B": "",
                    "evidence": "known-file list; local source unavailable in this run",
                    "standalone_algoresult": "do not rely on it until resolved",
                    "runner_application": RUNNER_APPLICATION,
                    "notes": "not classified from source in this run",
                }
            )
        rows.sort(key=lambda row: row["file"])

    for row in rows:
        assert row["classification"] in (SIGNAL_DATE, HOLDINGS_DATE, UNCLEAR)
        assert row["runner_application"] == RUNNER_APPLICATION

    counts = pd.Series([row["classification"] for row in rows]).value_counts()
    print("\nTiming classification")
    print("---------------------")
    width = max(len(row["file"]) for row in rows)
    for row in rows:
        print(f"{row['file']:<{width}}  {row['classification']:<14}  {row['primary_method']}")
    print(
        "\nCounts: " + ", ".join(f"{name}={int(counts.get(name, 0))}" for name in (SIGNAL_DATE, HOLDINGS_DATE, UNCLEAR))
    )

    unsafe = [row["file"] for row in rows if row["classification"] == SIGNAL_DATE]
    if unsafe:
        print("\nAlgoResult standalone is UNSAFE for signal-date files:")
        for name in unsafe:
            print(f"  - {name}")

    out_path = Path(args.out)
    with out_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    print(f"\nSaved {out_path} ({len(rows)} rows)")
    print("PASS timing convention test (static classification; no strategy code was executed)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
