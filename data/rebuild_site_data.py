#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
rebuild_site_data.py — One-command regeneration of ALL website data files.

Reads data/equity_curves.parquet and rebuilds:
  - data/library_strategy_detail.json  (per-mode entries + benchmark)
  - data/library_master.json           (per-strategy ranking records)

Each entry carries a "documentation" dict (algorithm / paper_unique /
works / doesnt / deviations / source / drawdowns) in the shape the
static dashboard's documentationMarkup expects, plus a plain-language
"description" string. Documentation is PER MODE, never shared across
modes of a file: for strategy files the paper-map row matching the mode
(distinguishing-token match on the mode key; file-level docstring text
only as fallback), and for lazy portfolios the portfolio's own record
(lazy_portfolios.py description + paper-map portfolio:<name> row).
Source priority for the algorithm text: per-mode paper-map what_it_is,
then docstring ALGORITHM INTUITION, then the docs/specs/<strategy>.md
summary paragraph. This is what the strategy detail page renders as its
description (added Oct 24, 2026: previously renderDetail showed title
only, and detail entries carried no documentation at all, so mode pages
fell back to "Documentation is pending").

Mapping: parquet column "[mode_key]" bracket text → strategy file via
MODE_REGISTRY/MODE_PARAMS scan, disambiguated by the column label when
several files define the same mode key (D4: piotroski_only lives in both
strategy_piotroski.py and strategy_stockpick.py — attribute by
(file, mode), never by mode alone). Attribution: paper_algorithm_map.csv
(one row per mode — the loader keeps ALL rows per file; the base row is
the one whose algorithm prefixes the most other rows) → strategy
docstring SOURCE. Verdicts: library_ranking_prelim.csv, normalized to
the clean set {CLEAN, MINOR, MAJOR, CRITICAL, NOT-AUDITED,
BENCHMARK} — never UNKNOWN, never blank, never a process state
(SKIPPED-FORENSIC / TIMEOUT-SKIPPED remap to NOT-AUDITED with the
reason kept in the master note). Files with no audit row are
NOT-AUDITED; lazy portfolios carry CLEAN with type "lazy portfolios"
(Nov 19, 2026 direction: passive portfolios are never ACTIVE, and
the tracker verdicts them CLEAN); the SPY Buy & Hold benchmark
row carries BENCHMARK.

Lazy portfolios (files portfolios.py and strategy_lazy.py) are library
records in their own right — TAA_SITE_DESIGN.md counts library records
as strategy files + lazy portfolios, and the mode-row rule forbids
collapsing them. The master JSON therefore carries ONE record per lazy
portfolio (one row per portfolio, each with its own scalar
CAGR/Sharpe/MaxDD, its own tickers = the definition's holdings,
n_positions = len(tickers), and its own description/documentation),
never a single range row across all of them. (strategy_lazy.py broke
out the same way per issue #104, decided Nov 14, 2026: best practice
= the PR #96 portfolios.py precedent.)

Counts: master covers ONLY files with detail entries from this run
(the Oct-vintage ranking CSV enriches verdicts/notes but no longer
adds files — ranking-only files that no longer exist at root are
dropped, never preserved). Preserved old entries are dropped when
their file no longer exists at root (their modes now live under the
folded-into file, or are gone/quarantined). Both JSONs carry a
"counts" block making the accounting explicit, including the lazy
split (portfolios.py 128 + strategy_lazy.py 27 + mis-housed 6 = 161).

Lazy housing: parquet columns for lazy portfolios are bare
"Lazy: <name>" (no mode-key bracket), so the file a portfolio is
displayed under comes from data/lazy_portfolio_files.json — never
from the previous build's output and never from the fuzzy filename
fallback (which filed all 161 under strategy_lazy.py and dropped the
128 portfolios.py master records on a from-scratch rebuild, #102).
The mapping is the Nov 13 portfolios.py breakout (PR #96) as carried
in the detail JSON; update it when a portfolio moves files (#104).
A rebuild that sees a full lazy set in the parquet but houses none of
it under portfolios.py fails loudly instead of shipping that loss.

Also emitted on every rebuild:
  - data/library_lazy_detail.json: one entry per lazy portfolio,
    verdict CLEAN with type "lazy portfolios", current metrics +
    curves from the detail entries —
    the lazy detail regenerates from the current run, never pinned to
    the Oct 16 vintage the old ts-space builder produced (#101).
    Same entry shape as server/scripts/build_lazy_detail.py (the
    dynamic rescan's builder); allocation = the definition's target
    weights, CASH leg included, so the weights sum to 100%.
  - detail["specs"]: rendered Algorithm Strat HTML per strategy file
    (docs/specs/<strategy>.md via generate_dashboard.load_strategy_specs),
    for every spec on disk — not only files with run rows — so the
    newest files' detail pages show their spec section once they have
    rows (#105). The import resolves tools/generate_dashboard.py
    (issue #32) and fails loudly if it cannot be imported or renders
    nothing while spec files exist on disk (D7).

Entries whose (file, mode) are NOT in the parquet (manually-added curves)
are preserved, not dropped — except modes listed in
research/sandbox/QUARANTINE.md that are no longer in the registry:
quarantined modes stay off the site (Oct 31, 2026: without this gate
the split modes were resurrected here on every rebuild).

Preserved entries are ALSO dropped when their mode is no longer in the
current registry for their file (D5, Nov 2026 post-rerun audit): the
mode must be absent from BOTH the file's AST-scanned registry and the
runner summary CSV's modes for that file — the old gates only dropped
preserved entries whose file was gone or quarantined, so modes removed
from a surviving file's registry (defrot_ief_bil, gtaa_5_*, kda_standard,
...) were resurrected on every rebuild. Safety: files whose registry
exists but cannot be AST-parsed into a literal dict (DictComp/call-built
registries, e.g. strategy_qlib_tra_daily.py, strategy_stockmom2.py) are
exempt — their modes are invisible to the scan, so absence proves
nothing. Entries with mode None (lazy portfolios, manual file-level
entries) and the benchmark entry are never gated. The drop count is
reported in the detail counts block as dropped_not_in_registry, and
each dropped (file, mode) pair is printed.

Usage: python3 data/rebuild_site_data.py
"""

import ast
import csv
import glob
import importlib.util
import json
import os
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)  # repo root (script runs as data/rebuild_site_data.py)
from taa_common.metrics import perf_stats  # canonical stats, proposal #34

PARQUET = os.path.join(HERE, "equity_curves.parquet")
SUMMARY_CSV = os.path.join(HERE, "final_summary_report.csv")
DETAIL_JSON = os.path.join(HERE, "library_strategy_detail.json")
MASTER_JSON = os.path.join(HERE, "library_master.json")
LAZY_DETAIL_JSON = os.path.join(HERE, "library_lazy_detail.json")
LAZY_FILES_JSON = os.path.join(HERE, "lazy_portfolio_files.json")
RANKING_CSV = os.path.join(HERE, "library_ranking_prelim.csv")
PAPER_MAP = os.path.join(HERE, "paper_algorithm_map.csv")


# Columns known to be stale/broken — never build entries from these.
# (The full library re-run regenerates clean curves; these are pre-fix artifacts.)
DENYLIST = {
    "AdaptiveAssetAllocation",  # bare: pre-fix extended mode stuck in 100% SHY (1.49%)
    "AcceleratedDualMomentum",  # bare: pre-registry stale run; use classic/dynamic_bond modes
}


# ── 1. Mode-key → file index (AST scan) ────────────────────────────────────


def load_quarantined_modes():
    """(file, mode) pairs listed in research/sandbox/QUARANTINE.md.

    Parses `| strategy_<name>.py | <mode> |` table rows, skipping
    struck-through rows (promoted back). The manifest's xsmom rows carry
    a file-stem prefix (xsmom_6m_shortonly); is_quarantined() handles that.
    Missing/unreadable manifest -> empty set (preserve everything, as before).
    """
    path = os.path.join(REPO, "research", "sandbox", "QUARANTINE.md")
    pairs = set()
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                if "~~" in line:
                    continue
                m = re.match(
                    r"\s*\|\s*(strategy_[A-Za-z0-9_]+\.py)\s*\|\s*([A-Za-z0-9_]+)\s*\|",
                    line,
                )
                if m:
                    pairs.add((m.group(1), m.group(2)))
    except OSError:
        pass
    return pairs


def is_quarantined(key, quarantined, mode_index):
    """True if a preserved detail entry is a quarantined mode that is gone.

    Kept when the mode is back in the current registry (return-path lag:
    the manifest row was not removed yet) or when the entry has no mode
    key (file-level manual entries have mode None and are never listed).
    """
    file, mode = key
    if not isinstance(mode, str):
        return False
    if mode in mode_index:
        return False
    if key in quarantined:
        return True
    if file.startswith("strategy_") and file.endswith(".py"):
        stem = file[9:-3]
    else:
        stem = ""
    return bool(stem) and (file, stem + "_" + mode) in quarantined


def build_unparseable_registry_files():
    """Files whose *REGISTRY*/*PARAMS* modes the AST scan cannot see.

    A registry assigned a DictComp / call / **-unpacked dict (e.g.
    strategy_qlib_tra_daily.py, strategy_stockmom2.py) defines modes
    that never reach build_mode_index(); a file that fails to parse at
    all is likewise invisible. A plain Name alias to a literal dict
    assigned in the same file is NOT unparseable — the literal itself
    is scanned, under whichever variable name holds it. Files with no
    registry assignment at all (old-style files like strategy_kda.py)
    are NOT listed here: they have no registry for a mode to be in.
    """
    unsafe = set()
    for path in sorted(os.listdir(REPO)):
        if not path.startswith("strategy_") or not path.endswith(".py"):
            continue
        fp = os.path.join(REPO, path)
        try:
            tree = ast.parse(open(fp, encoding="utf-8").read())
        except Exception:
            unsafe.add(path)
            continue
        literal_names = set()
        registry_assigns = []
        for node in ast.walk(tree):
            value = None
            if isinstance(node, ast.Assign):
                names = [t.id for t in node.targets if isinstance(t, ast.Name)]
                value = node.value
            elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
                names = [node.target.id]
                value = node.value
            else:
                continue
            if isinstance(value, ast.Dict) and all(k is not None for k in value.keys):
                literal_names.update(names)
            if any("REGISTRY" in n or "PARAMS" in n for n in names):
                registry_assigns.append(value)
        for value in registry_assigns:
            if value is None:
                continue
            if isinstance(value, ast.Dict) and all(k is not None for k in value.keys):
                continue
            if isinstance(value, ast.Name) and value.id in literal_names:
                continue
            unsafe.add(path)
            break
    return unsafe


def is_not_in_registry(key, registry_modes_by_file, summary_modes_by_file, unparseable_registry_files):
    """True if a preserved detail entry's mode is gone from its file (D5).

    The mode must be absent from BOTH the file's current AST-scanned
    registry and the runner summary CSV's modes for that file. Never
    gated: entries with no mode key (mode None — lazy portfolios,
    manual file-level entries, the benchmark), and any mode of a file
    whose registry could not be AST-parsed into a literal dict (see
    build_unparseable_registry_files) — scan absence proves nothing
    for those files.
    """
    file, mode = key
    if not isinstance(mode, str):
        return False
    if file in unparseable_registry_files:
        return False
    if mode in registry_modes_by_file.get(file, set()):
        return False
    if mode in summary_modes_by_file.get(file, set()):
        return False
    return True


def _iter_registry_modes():
    """Yield (mode_key, file, tickers) for every *REGISTRY*/*PARAMS* dict entry in every strategy_*.py."""
    for path in sorted(os.listdir(REPO)):
        if not path.startswith("strategy_") or not path.endswith(".py"):
            continue
        fp = os.path.join(REPO, path)
        try:
            tree = ast.parse(open(fp, encoding="utf-8").read())
        except Exception:
            continue
        for node in ast.walk(tree):
            value = None
            if isinstance(node, ast.Assign):
                names = [t.id for t in node.targets if isinstance(t, ast.Name)]
                value = node.value
            elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
                names = [node.target.id]
                value = node.value
            else:
                continue
            if not any("REGISTRY" in n or "PARAMS" in n for n in names):
                continue
            if not isinstance(value, ast.Dict):
                continue
            for k, v in zip(value.keys, value.values, strict=True):
                if not isinstance(k, ast.Constant) or not isinstance(k.value, str):
                    continue
                yield k.value, path, extract_tickers(v)


def build_mode_index():
    """Scan all strategy_*.py for *REGISTRY* dicts; return {mode_key: (file, tickers)}.

    First file wins for a given mode key — that is only a fallback for
    unambiguous keys. When several files define one key, callers must
    use build_mode_file_map() + resolve_mode_file() instead (D4).
    """
    index = {}
    for mode_key, path, tickers in _iter_registry_modes():
        # first file wins for a given mode key
        if mode_key not in index:
            index[mode_key] = (path, tickers)
    return index


def build_mode_file_map():
    """{mode_key: {file: tickers}} — every file defining each mode key.

    Mode keys are NOT unique across files: piotroski_only is defined by
    both strategy_piotroski.py and strategy_stockpick.py (D4), and the
    first-file-wins index attributed the StockPick column to
    piotroski.py. Callers disambiguate with resolve_mode_file(), using
    the parquet column label.
    """
    multi = defaultdict(dict)
    for mode_key, path, tickers in _iter_registry_modes():
        multi[mode_key].setdefault(path, tickers)
    return dict(multi)


def resolve_mode_file(mode_key, label, mode_files, class_index):
    """(file, tickers) for one parquet column, attributed by (file, mode).

    The mode key alone does not identify a file (D4), so when several
    files define the key the column label disambiguates: the label stem
    is the strategy class name (StockPick, PiotroskiMomentum), matched
    against the class index first, then against the file stems. An
    unresolvable collision falls back to the first file in sorted order
    (the old behaviour) with a warning — never a silent mis-attribution
    to a different strategy's file without a trace in the log.
    """
    candidates = mode_files.get(mode_key) or {}
    if len(candidates) == 1:
        file = next(iter(candidates))
        return file, candidates[file]
    if not candidates:
        return None, []
    by_class = class_index.get((label or "").lower())
    if by_class in candidates:
        return by_class, candidates[by_class]
    norm_label = re.sub(r"[^a-z0-9]", "", (label or "").lower())
    for file in sorted(candidates):
        stem = re.sub(r"[^a-z0-9]", "", file[9:-3].lower()) if file.startswith("strategy_") else ""
        if stem and stem == norm_label:
            return file, candidates[file]
    first = sorted(candidates)[0]
    print(
        f"WARNING: mode key {mode_key!r} defined by {sorted(candidates)}; "
        f"label {label!r} matches none — attributing to {first} (first file wins)",
        file=sys.stderr,
    )
    return first, candidates[first]


def extract_tickers(node):
    """Best-effort ticker list from a registry entry AST node."""
    if isinstance(node, ast.Dict):
        out = []
        for k, v in zip(node.keys, node.values, strict=True):
            if not isinstance(k, ast.Constant):
                continue
            # known ticker-holding keys (roles vary by strategy)
            if k.value in ("tickers", "risky", "uncapped", "universe", "funds", "assets", "etfs", "holdings"):
                out.extend(node_to_list(v))
        return list(dict.fromkeys(out))
    return []


_TICKER_RE = re.compile(r"^[A-Z0-9][A-Z0-9.^_/-]{0,11}$")


def node_to_list(node, _nested=False):
    """Flatten an AST node to its string constants, recursing into nesting.

    A role -> ticker dict may hold a nested list per role (crisisrot:
    {"sectors": [...9 sector SPDRs...], "defensives": [...], "bills":
    "TBILL"}) — the old version took only the dict's string values,
    so crisisrot displayed just TBILL. Recursing into nested lists /
    dicts recovers the real tickers. Strings reached only via that
    recursion must look like tickers (tqxminimom's "universe" list
    holds descriptive labels — "NDX sleeve" — not tickers); direct
    values keep the old take-everything behaviour, so pre-existing
    entries are untouched.
    """
    if isinstance(node, (ast.List, ast.Tuple, ast.Set)):
        out = []
        for e in node.elts:
            if isinstance(e, ast.Constant) and isinstance(e.value, str):
                if not _nested or _TICKER_RE.match(e.value):
                    out.append(e.value)
            elif isinstance(e, (ast.List, ast.Tuple, ast.Set, ast.Dict)):
                out.extend(node_to_list(e, _nested=True))
        return out
    if isinstance(node, ast.Dict):
        # role -> ticker dict: take values, recursing into nested lists
        out = []
        for e in node.values:
            if isinstance(e, ast.Constant) and isinstance(e.value, str):
                if not _nested or _TICKER_RE.match(e.value):
                    out.append(e.value)
            elif isinstance(e, (ast.List, ast.Tuple, ast.Set, ast.Dict)):
                out.extend(node_to_list(e, _nested=True))
        return out
    return []


def build_class_index():
    """Map lowercase class names -> strategy file (built once)."""
    index = {}
    for path in sorted(os.listdir(REPO)):
        if not (path.startswith("strategy_") and path.endswith(".py")):
            continue
        try:
            tree = ast.parse(open(os.path.join(REPO, path), encoding="utf-8").read())
        except Exception:
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                index.setdefault(node.name.lower(), path)
    return index


# ── 2. Attribution ─────────────────────────────────────────────────────────


def load_paper_map():
    """file -> [rows] in CSV order. One row per mode — NEVER collapsed.

    The old loader kept only the last row per file (dict overwrite), so
    every mode of a multi-mode file inherited one mode's algorithm/title
    (e.g. all 10 Defensive Rotation modes showed "7-asset trend basket").
    Callers pick the base row or the mode's row from the list.
    """
    pm = defaultdict(list)
    try:
        for r in csv.DictReader(open(PAPER_MAP, encoding="utf-8")):
            f = (r.get("file") or "").strip()
            if f:
                pm[f].append(r)
    except FileNotFoundError:
        pass
    return pm


def _strip_fee_twin_marker(alg):
    """Remove a fee-twin marker from a paper-map algorithm string.

    Fee twins (Nov 20, 2026, PR #253) derive from a plain row by
    appending " (net of Nbp)" / " — net of ..." or by inserting "_net"
    into an embedded mode name (brodt). Stripping the marker recovers
    the plain row's algorithm, so a twin and its plain row compare
    equal — which is what both the base-row heuristic and the matcher
    tie-break need.
    """
    a = re.sub(r"\s*\(net of [^)]*\)", "", alg or "")
    a = re.sub(r"\s*—\s*net of .*$", "", a)
    a = a.replace("_net", "")
    return a.strip()


_FEE_TWIN_RE = re.compile(r"\(net of [^)]*\)|— net of |_net\b")


def _is_fee_twin_row(row):
    """True if a paper-map row documents a <mode>_net fee twin."""
    return bool(_FEE_TWIN_RE.search(row.get("algorithm") or ""))


def _norm_compact(text):
    """Lowercase alphanumeric-only form, for substring matching."""
    return re.sub(r"[^a-z0-9]", "", (text or "").lower())


def _mode_components(mode_key):
    """Underscore-separated components of a mode key."""
    return [p for p in (mode_key or "").lower().split("_") if p]


def paper_map_base(rows):
    """A file's base row: the row whose algorithm prefixes the most other rows' algorithms (tie: first row).

    The base row is the strategy itself ("Defensive Rotation", "VAA");
    the other rows are its modes ("Defensive Rotation: top-two 60/40").
    Fee-twin markers are stripped before comparing, so a twin never
    promotes its diagnostic row to the file base: rosaa's "(net of
    10bp)" suffixes made the TE2 momentum-only diagnostic row prefix
    its twin while the SAA/TE2/TE4 plain rows prefixed nothing, so the
    diagnostic row became the file label. With markers stripped each
    twin compares equal to its plain row and the first row wins ties,
    restoring the pre-twins base.
    """
    if not rows:
        return {}
    if len(rows) == 1:
        return rows[0]

    def alg(r):
        return _strip_fee_twin_marker((r.get("algorithm") or "").strip())

    best, best_n = rows[0], -1
    for r in rows:
        a = alg(r)
        if not a:
            continue
        n = sum(1 for o in rows if o is not r and alg(o).startswith(a))
        if n > best_n:
            best, best_n = r, n
    return best


_NUM_WORDS = {
    "one": "1",
    "two": "2",
    "three": "3",
    "four": "4",
    "five": "5",
    "six": "6",
    "seven": "7",
    "eight": "8",
    "nine": "9",
    "ten": "10",
    "twelve": "12",
}
_MATCH_STOP = {
    "the",
    "and",
    "of",
    "for",
    "with",
    "per",
    "by",
    "in",
    "on",
    "to",
    "a",
    "an",
    "lazy",
    "default",
    "strategy",
}


def _match_tokens(text):
    """Token set for mode↔row matching: lowercase alnum tokens, number words mapped to digits, stopwords dropped."""
    out = set()
    for p in re.findall(r"[a-z]+|\d+", (text or "").lower()):
        p = _NUM_WORDS.get(p, p)
        if p not in _MATCH_STOP:
            out.add(p)
    return out


def paper_map_row_for_mode(rows, mode_key):
    """(row, True) if a non-base row matches this mode key, else (base row, False).

    A row matches when the mode key shares tokens with the row's
    DISTINGUISHING tokens (its algorithm tokens minus the base row's) —
    shared generic tokens (the strategy name, the file stem) never count.
    The best score must be >= 1 and strictly better than the runner-up;
    a top-score tie is broken by _break_match_tie (net-ness, verbatim
    mode key, results_comparison citation, component substrings, fee-
    twin derivation) and only falls back to the base row when no layer
    narrows the tie to one row. Zero scores fall back to the base row
    rather than guess.
    """
    base = paper_map_base(rows)
    if len(rows) <= 1 or not mode_key:
        return base, False
    base_t = _match_tokens(base.get("algorithm"))
    mode_t = _match_tokens(mode_key)
    scored = []
    for r in rows:
        if r is base:
            continue
        d = _match_tokens(r.get("algorithm")) - base_t
        scored.append((len(mode_t & d), r))
    if not scored:
        return base, False
    scored.sort(key=lambda x: -x[0])
    best, second = scored[0][0], scored[1][0] if len(scored) > 1 else 0
    if best >= 1 and best > second:
        return scored[0][1], True
    if best >= 1:
        # Top-score tie. The fee twins (Nov 20, 2026) all share the
        # "net" token, so every _net row of a file scores the same and
        # a plain row can tie its own twin (brodt) — the token score
        # cannot see which twin is which. Break the tie with evidence
        # the tokens miss; a layer applies only when it narrows the
        # tied set to exactly one row, otherwise the set passes on.
        tied = [r for s, r in scored if s == best]
        winner = _break_match_tie(rows, tied, mode_key, base)
        if winner is not None:
            return winner, True
    return base, False


def _break_match_tie(rows, tied, mode_key, base):
    """Resolve a top-score tie in paper_map_row_for_mode, or None.

    Layers, in order (each narrows the tied set only when it leaves
    exactly one row):
    1. net-ness: a <mode>_net mode belongs to a _net row, a plain mode
       to a plain row (brodt plain modes tie with their own twin).
    2. the mode key verbatim in the row's algorithm (brodt embeds the
       mode name in parens).
    3. the mode key named in the row's results_comparison (rosaa _net
       rows cite their mode key there).
    4. mode-key components as substrings of the compacted algorithm
       (gayedvix2 dollar-neutral: "dollarneutral" never tokenizes to
       {dollar, neutral}).
    5. fee-twin derivation: for a <mode>_net mode, the twin of the
       plain row its base mode matches (matched on the plain rows
       only, so its own twin cannot steal the match). The base-row
       fallback case is correct for modes with no distinguishing
       info — they ARE the headline mode (gayedvix2 rolling72) — and
       layer 4 runs first precisely so compound-word modes like
       dollar-neutral never fall through to it.
    """
    is_net = (mode_key or "").endswith("_net")
    pool = [r for r in tied if _is_fee_twin_row(r) == is_net]
    if len(pool) == 1:
        return pool[0]
    if not pool:
        pool = list(tied)
    key = (mode_key or "").lower()
    pool2 = [r for r in pool if key and key in (r.get("algorithm") or "").lower()]
    if len(pool2) == 1:
        return pool2[0]
    if pool2:
        pool = pool2
    pat = re.compile(r"(?<![a-z0-9_])" + re.escape(key) + r"(?![a-z0-9_])") if key else None
    pool3 = [r for r in pool if pat and pat.search(r.get("results_comparison") or "")]
    if len(pool3) == 1:
        return pool3[0]
    if pool3:
        pool = pool3
    comps = _mode_components(mode_key)
    if comps:

        def _comp_score(r):
            a = _norm_compact(r.get("algorithm"))
            return sum(1 for c in comps if c in a)

        ranked = sorted(((_comp_score(r), r) for r in pool), key=lambda x: -x[0])
        if len(ranked) > 1 and ranked[0][0] > ranked[1][0]:
            return ranked[0][1]
    if is_net:
        plain = _plain_row_for_mode(rows, mode_key[: -len("_net")])
        if plain is not None:
            want = _strip_fee_twin_marker(plain.get("algorithm"))
            pool5 = [r for r in pool if _strip_fee_twin_marker(r.get("algorithm")) == want]
            if len(pool5) == 1:
                return pool5[0]
    return None


def _plain_row_for_mode(rows, base_mode):
    """The plain (non-twin) paper-map row a base mode matches, or None.

    Matches the base mode against the plain rows only, so a _net row
    can never be the answer. Falls back to the plain rows' base row
    when the token score cannot separate them (e.g. gayedvix2
    rolling72, whose plain row IS the file base row); a component-
    substring pass rescues compound-word modes (dollar-neutral) whose
    key never tokenizes to the algorithm's words.
    """
    plain_rows = [r for r in rows if not _is_fee_twin_row(r)]
    if not plain_rows:
        return None
    row, matched = paper_map_row_for_mode(plain_rows, base_mode)
    if matched:
        return row
    comps = _mode_components(base_mode)
    if comps:

        def _comp_score(r):
            a = _norm_compact(r.get("algorithm"))
            return sum(1 for c in comps if c in a)

        ranked = sorted(((_comp_score(r), r) for r in plain_rows), key=lambda x: -x[0])
        if len(ranked) > 1 and ranked[0][0] > ranked[1][0]:
            return ranked[0][1]
    return row


# ── Verdict model ──────────────────────────────────────────────────────────
# Audit verdicts are per-FILE outcomes from the paper-code-review audit
# (data/library_ranking_prelim.csv, gitignored Oct-11 vintage): CLEAN,
# MINOR, MAJOR, CRITICAL, NOT-AUDITED. Process states (SKIPPED-FORENSIC,
# TIMEOUT-SKIPPED) are NOT verdicts — an audit that never ran leaves the
# file NOT-AUDITED, with the reason kept in the master note. Files with
# no audit row are NOT-AUDITED, never UNKNOWN. Lazy portfolios are not
# audited strategies, but per the Nov 19, 2026 direction they carry
# CLEAN with type "lazy portfolios" — the same shape as
# server/scripts/build_lazy_detail.py (the dynamic rescan's builder).
# The SPY Buy & Hold benchmark row carries BENCHMARK. No record is
# ever emitted with UNKNOWN or blank.
VERDICT_AUDITED = {"CLEAN", "MINOR", "MAJOR", "CRITICAL"}
VERDICT_NOT_AUDITED = "NOT-AUDITED"
VERDICT_CLEAN = "CLEAN"
# Type tag carried by every lazy-portfolio record (detail entries,
# master rows, lazy-detail entries) — matches build_lazy_detail.py.
LAZY_TYPE = "lazy portfolios"
VERDICT_BENCHMARK = "BENCHMARK"
_PROCESS_STATE_NOTE = {
    "SKIPPED-FORENSIC": "forensic audit skipped",
    "TIMEOUT-SKIPPED": "forensic audit timed out",
}


def normalize_verdict(raw, *, is_lazy=False, is_benchmark=False):
    """Map any raw verdict to the clean set. Returns (verdict, remap_note)."""
    if is_benchmark:
        return VERDICT_BENCHMARK, ""
    if is_lazy:
        return VERDICT_CLEAN, ""
    v = (raw or "").strip().upper()
    if v in VERDICT_AUDITED or v == VERDICT_NOT_AUDITED:
        return v, ""
    if v in _PROCESS_STATE_NOTE:
        return VERDICT_NOT_AUDITED, (f"audit verdict {v} remapped to NOT-AUDITED ({_PROCESS_STATE_NOTE[v]})")
    return VERDICT_NOT_AUDITED, ""


def parse_docstring_source(path):
    """Extract algorithm/authors/year/title from docstring SOURCE block."""
    try:
        src = open(os.path.join(REPO, path), encoding="utf-8").read()[:6000]
    except Exception:
        return {}
    out = {}
    m = re.search(r"Paper/site:\s*(.+)", src)
    if m:
        paper = m.group(1).strip()
        # "Butler, Philbrick & Gordillo (2012/2015), \"Title\"" or similar
        am = re.match(r"(.+?)\s*\((\d{4}(?:/\d{4})?)\)\s*,?\s*[\"“](.+?)[\"”]", paper)
        if am:
            out["authors"] = am.group(1).strip()
            out["year"] = am.group(2).strip()
            out["title"] = am.group(3).strip()
        else:
            out["title"] = paper[:120]
    return out


# ── 2b. Docstring documentation (for dashboard descriptions) ──────────────
# Section headers appear in two styles across the library: numbered
# ("1. SOURCE" followed by a === rule) and plain ("SOURCE:", "ALGORITHM
# INTUITION:"). Both are handled; a line of only =/-/_ characters is
# never a header and is dropped from body text.

_SECTION_KEYS = (
    ("SOURCE", "source"),
    ("ALGORITHM INTUITION", "intuition"),
    ("WHEN IT WORKS / WHEN IT DOESN'T", "when"),
    ("WHEN IT WORKS", "works"),
    ("WHEN IT DOESN'T", "doesnt"),
    ("PAPER-UNIQUE ITEMS", "paper_unique"),
    ("DRAWDOWN ANATOMY", "drawdowns"),
    ("WHERE TO FIND RESULTS", "results"),
    ("MAINTENANCE NOTE", "maintenance"),
)

_FAIL_STARTS = ("fails", "doesn't", "does not", "weak", "underperforms", "struggles", "breaks down")


def _split_sections(docstring):
    """Split a module docstring into {section_key: [paragraph, ...]}."""
    sections = {}
    current = None
    buf = []
    for raw in (docstring or "").splitlines():
        line = raw.strip()
        if line and set(line) <= set("=-_"):
            continue
        header = re.sub(r"^\d+\.\s*", "", line).rstrip(":").strip().upper()
        key = None
        rest = ""
        for name, k in _SECTION_KEYS:
            if header == name:
                key = k
                break
            if header.startswith(name + ":"):
                key = k
                rest = line.split(":", 1)[1].strip()
                break
        if key is not None:
            if current is not None:
                sections[current] = buf
            current, buf = key, ([rest] if rest else [])
            continue
        if current is not None:
            buf.append(raw)
    if current is not None:
        sections[current] = buf
    out = {}
    for k, lines in sections.items():
        paras = []
        for para in "\n".join(lines).split("\n\n"):
            text = " ".join(p.strip() for p in para.splitlines()).strip()
            text = re.sub(r"^[-*]\s+", "", text)
            if text:
                paras.append(text)
        out[k] = paras
    return out


_docstring_sections_cache = {}
_spec_summary_cache = {}


def _docstring_sections(path):
    """Memoized {section_key: [paragraphs]} for one strategy file."""
    if path not in _docstring_sections_cache:
        try:
            tree = ast.parse(open(os.path.join(REPO, path), encoding="utf-8").read())
            doc = ast.get_docstring(tree) or ""
        except Exception:
            doc = ""
        _docstring_sections_cache[path] = _split_sections(doc)
    return _docstring_sections_cache[path]


def _spec_summary(path):
    """First substantive paragraph of docs/specs/<strategy>.md, or None."""
    if path in _spec_summary_cache:
        return _spec_summary_cache[path]
    result = None
    try:
        base = path[:-3] if path.endswith(".py") else path
        text = open(os.path.join(REPO, "docs", "specs", base + ".md"), encoding="utf-8").read()
    except Exception:
        _spec_summary_cache[path] = None
        return None
    para = []
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("#") or line.startswith("|"):
            if para:
                break
            continue
        if not line:
            if para:
                break
            continue
        para.append(line)
    if para:
        clean = re.sub(r"[*_`#]", "", " ".join(para)).strip()
        result = clean or None
    _spec_summary_cache[path] = result
    return result


def parse_docstring_documentation(path, paper_map_row=None, map_first=False):
    """Build the dashboard documentation dict for one strategy file/mode.

    Priority for the algorithm text: docstring ALGORITHM INTUITION, then
    paper-map what_it_is, then the spec summary paragraph. WHEN text is
    split into works/doesnt only on clear fail-marked paragraphs;
    otherwise the whole section is reported under works.
    With map_first=True the paper-map row is a confident PER-MODE match,
    so its what_it_is/base_rule/when_it_works/when_it_doesnt/deviation
    win over the (file-level) docstring, which only fills gaps and
    supplies source/drawdowns. Returns None when nothing at all was found.
    """
    sections = _docstring_sections(path)
    pm = paper_map_row or {}

    def pm_paras(col):
        val = (pm.get(col) or "").strip()
        return [val] if val else []

    intuition = sections.get("intuition") or []
    if map_first:
        algorithm = pm_paras("what_it_is") or intuition
    else:
        algorithm = intuition or pm_paras("what_it_is")
    if not algorithm:
        summary = _spec_summary(path)
        algorithm = [summary] if summary else []
    when = sections.get("when") or []
    # Distinct WHEN IT WORKS / WHEN IT DOESN'T headers win outright
    # (they must not collapse into one key, or the second overwrites
    # the first); the combined header is split only on fail-marked
    # paragraphs, and the paper map fills gaps when the docstring has
    # neither header.
    doc_works = sections.get("works") or [p for p in when if not p.lower().startswith(_FAIL_STARTS)]
    doc_doesnt = sections.get("doesnt") or [p for p in when if p.lower().startswith(_FAIL_STARTS)]
    if map_first:
        works = pm_paras("when_it_works") or doc_works
        doesnt = pm_paras("when_it_doesnt") or doc_doesnt
        paper_unique = pm_paras("base_rule") or sections.get("paper_unique") or []
        deviations = pm_paras("deviation")
    else:
        works = doc_works
        doesnt = doc_doesnt
        paper_unique = sections.get("paper_unique") or pm_paras("base_rule")
        deviations = pm_paras("deviation")
    if not works and not doesnt:
        works = pm_paras("when_it_works")
        doesnt = pm_paras("when_it_doesnt")
    doc_out = {
        "algorithm": algorithm,
        "paper_unique": paper_unique,
        "works": works,
        "doesnt": doesnt,
        "deviations": deviations,
        "source": sections.get("source") or [],
        "drawdowns": sections.get("drawdowns") or [],
    }
    if not any(doc_out.values()):
        return None
    return doc_out


# ── 2c. Lazy portfolios (per-portfolio records) ────────────────────────────
# The canonical definition lives in lazy_portfolios.py (target weights,
# rebalance period, description); the paper map's portfolio:<name> rows
# add per-portfolio notes (what_it_is / base_rule / when_it_works /
# when_it_doesnt / improves_upon / title). The documentation dict mirrors
# server/scripts/build_lazy_detail.py so the two builders agree.

# CASH is a real backtested leg, not a display-only sleeve: the 20% CASH
# leg of Stocks/Bonds 40/60 Leveraged is synthesized as a constant-1.0
# (zero-yield) price series by LazyPortfolioAlgo (lp_algo.py, D15 fix), so
# it is displayed like any other holding. (Previously CASH was excluded
# here as "synthetic", which hid the leg on the master/detail surfaces
# while the lazy detail already listed it — the D15 discrepancy.)
# The lazy-detail builder already includes CASH in its allocation/tickers.


def load_lazy_portfolios():
    """{name: definition} from lazy_portfolios.py (imported, not parsed)."""
    path = os.path.join(REPO, "lazy_portfolios.py")
    try:
        spec = importlib.util.spec_from_file_location("lazy_portfolios", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return getattr(module, "portfolios", {}) or {}
    except Exception:
        return {}


def load_lazy_portfolio_files():
    """{portfolio name: file} housing from data/lazy_portfolio_files.json.

    Lazy parquet columns are bare "Lazy: <name>" (no mode-key bracket),
    so no registry scan can house them — this mapping is the only
    repo-owned source. Missing/unreadable file -> {} (the caller falls
    back to the previous build's output, then the fuzzy match; a full
    lazy set with no portfolios.py housing fails loudly, see main()).
    """
    try:
        with open(LAZY_FILES_JSON, encoding="utf-8") as f:
            data = json.load(f)
        return dict(data.get("portfolios") or {}) or {}
    except Exception as ex:
        print(f"WARNING: could not read {LAZY_FILES_JSON}: {ex}", file=sys.stderr)
        return {}


def load_portfolio_map_rows(paper_map_lists):
    """{portfolio name: paper-map row} for file == 'portfolio:<name>'."""
    out = {}
    for f, rows in paper_map_lists.items():
        if f.startswith("portfolio:"):
            out[f[len("portfolio:") :].strip()] = paper_map_base(rows)
    return out


def portfolio_tickers(name, definitions):
    """The portfolio's holdings from its definition (CASH included: it is
    a real backtested leg — zero-yield, synthesized as 1.0 — not a
    display-only sleeve; see the D15 note above)."""
    ticks = list((definitions.get(name, {}) or {}).get("tickers") or [])
    return ticks


def portfolio_documentation(name, definitions, map_row):
    """(documentation dict, description) for one lazy portfolio.

    Description priority: lazy_portfolios.py description, then the map
    row's what_it_is, then a factual allocation sentence built from the
    definition's weights — never blank, never another portfolio's text.
    """
    definition = definitions.get(name, {}) or {}
    map_row = map_row or {}
    description = (definition.get("description") or "").strip()
    if not description:
        description = (map_row.get("what_it_is") or "").strip()
    weights = definition.get("weights") or {}
    if not description:
        alloc = ", ".join(f"{t} {w * 100:.0f}%" for t, w in weights.items())
        description = f"Static lazy portfolio ({alloc})." if alloc else "Static lazy portfolio."
    rebalance = definition.get("default_rebalance")
    base_rule = (map_row.get("base_rule") or "").strip()
    when_works = (map_row.get("when_it_works") or "").strip()
    when_doesnt = (map_row.get("when_it_doesnt") or "").strip()
    improves = (map_row.get("improves_upon") or "").strip()
    paper_unique = []
    if base_rule:
        paper_unique.append(base_rule)
    if rebalance:
        paper_unique.append(
            f"Static target weights are rebalanced every {int(rebalance)} trading days in this backtest."
        )
    doc = {
        "algorithm": [description],
        "paper_unique": paper_unique,
        "works": [when_works] if when_works else [description],
        "doesnt": [when_doesnt]
        if when_doesnt
        else [
            "As a fixed allocation, it does not adapt to changing trends "
            "or valuation regimes; each sleeve remains exposed through "
            "its own drawdowns."
        ],
        "deviations": [improves] if improves else [],
        "source": [description],
        "drawdowns": [],
    }
    return doc, description


def benchmark_documentation():
    """Documentation for the SPY Buy & Hold benchmark entry."""
    return {
        "algorithm": ["Buy and hold the S&P 500 (SPY), dividends reinvested."],
        "paper_unique": [],
        "works": ["The long-run equity benchmark: captures the full market return."],
        "doesnt": ["Rides every bear market in full; the worst drawdown in this series is about -55%."],
        "deviations": [],
        "source": ["S&P 500 buy-and-hold benchmark (dividends reinvested)."],
        "drawdowns": [],
    }


def mode_description(row, matched, mode_key, doc):
    """One-line per-mode description for a detail entry.

    A matched mode gets its own rule: the paper-map base_rule is
    per-mode (the what_it_is text is shared strategy text, so it must
    not be the description on its own). Without a base_rule the mode's
    algorithm names it in front of the shared text. A fallback mode has
    no per-mode row, so it gets the strategy text — the dedup pass below
    qualifies descriptions shared within a file with the mode key.
    """
    body = ((doc or {}).get("algorithm") or [""])[0]
    if matched:
        rule = (row.get("base_rule") or "").strip()
        if rule:
            return rule
        text = (row.get("what_it_is") or "").strip() or body
        alg = (row.get("algorithm") or "").strip()
        return f"{alg}: {text}" if alg and text else (text or body)
    return body


def disambiguate_lazy_descriptions(entries, definitions):
    """Qualify lazy descriptions shared by >1 portfolio, in place.

    Variants of one base portfolio (e.g. 'Three Fund Variation' vs
    'Three Fund 50/30/20') share a definition description; the weights
    are what distinguish them, so the shared text gets the allocation
    appended. Some variants ARE the named allocation listed twice
    (identical weights) — those still collide, so a second pass qualifies
    them by portfolio name. Mutates the entries in place (description
    and documentation.algorithm[0], which carry the same text for lazy
    portfolios). Returns the number of entries qualified.
    """
    touched = set()

    def _qualify(e, suffix):
        new_desc = f"{e['description']}{suffix}"
        e["description"] = new_desc
        doc = e.get("documentation") or {}
        if doc.get("algorithm"):
            doc["algorithm"] = [new_desc]
        touched.add(id(e))

    counts = {}
    for e in entries:
        if (e.get("label") or "").startswith("Lazy: "):
            d = e.get("description") or ""
            counts[d] = counts.get(d, 0) + 1
    for e in entries:
        if not (e.get("label") or "").startswith("Lazy: "):
            continue
        if counts.get(e.get("description") or "", 0) <= 1:
            continue
        name = (e["label"] or "")[len("Lazy:") :].strip()
        weights = (definitions.get(name, {}) or {}).get("weights") or {}
        alloc = ", ".join(f"{t} {w * 100:.0f}%" for t, w in weights.items())
        if alloc:
            _qualify(e, f" ({alloc})")
    counts = {}
    for e in entries:
        if (e.get("label") or "").startswith("Lazy: "):
            d = e.get("description") or ""
            counts[d] = counts.get(d, 0) + 1
    for e in entries:
        if not (e.get("label") or "").startswith("Lazy: "):
            continue
        if counts.get(e.get("description") or "", 0) <= 1:
            continue
        name = (e["label"] or "")[len("Lazy:") :].strip()
        _qualify(e, f" [{name}]")
    return len(touched)


def disambiguate_strategy_descriptions(entries):
    """Qualify descriptions shared by >1 mode of one file, in place.

    Matched modes can share a paper-map row (trend7/trend_basket are the
    same rule under two names) and fallback modes share the strategy
    text. Each entry is qualified by its most specific identifier that
    is unique within the group: the mode key, else the label stem (the
    class name before the bracket), else the full label. That covers
    preserved legacy curves (mode None, bare label) and two columns for
    one mode (same mode key, different labels). Only the description
    string is qualified — documentation.algorithm keeps the shared
    strategy text. Returns the number of entries qualified.
    """
    groups = defaultdict(list)
    for e in entries:
        if e.get("file") and not (e.get("label") or "").startswith("Lazy: "):
            groups[(e["file"], e.get("description") or "")].append(e)
    fixed = 0
    for (_f, desc), group in groups.items():
        if not desc or len(group) <= 1:
            continue
        mode_counts = Counter(e.get("mode") for e in group)
        stem_counts = Counter((e.get("label") or "").split(" [")[0].strip() for e in group)
        for e in group:
            if e.get("mode") and mode_counts[e["mode"]] == 1:
                q = e["mode"]
            else:
                stem = (e.get("label") or "").split(" [")[0].strip()
                if stem and stem_counts[stem] == 1:
                    q = stem
                else:
                    q = (e.get("label") or "").strip() or e.get("mode") or "?"
            e["description"] = f"{desc} [{q}]"
            fixed += 1
    return fixed


def _verdict_dist(items):
    """{verdict: count} for detail entries or master records."""
    dist = {}
    for it in items:
        v = it.get("verdict") or ""
        dist[v] = dist.get(v, 0) + 1
    return dict(sorted(dist.items()))


def parse_current_composition(text):
    """Parse the runner's Current_Composition string into current holdings.

    The runner (run_all_strategies.py::current_composition) writes the last
    period's weights as "TICKER pct%, ..." with weights in percent units,
    keeping negative (short) legs negative. "100% cash/none" means the last
    weights dict was empty or all below the 0.5% floor — the mode holds cash
    with no instrument, rendered as CASH 100% (the same CASH leg the
    lazy-detail builder uses). Tickers may contain "-" (BRK-B) or spaces
    ("BIG HiBM"), so each part splits on its LAST space. Returns a list of
    {"ticker": ..., "weight": ...} dicts (weight in percent, e.g. 100.0), or
    None when the string is empty or nothing parses. Short-only modes keep
    their negative weights here; both dashboards' holding chips only render
    positive weights, so those modes still show pending until the display
    layer learns to render shorts.
    """
    if not text or not str(text).strip():
        return None
    text = str(text).strip()
    if text == "100% cash/none":
        return [{"ticker": "CASH", "weight": 100.0}]
    holdings = []
    for part in text.split(","):
        part = part.strip()
        if not part:
            continue
        idx = part.rfind(" ")
        if idx <= 0:
            continue
        try:
            weight = float(part[idx + 1 :].rstrip("%"))
        except ValueError:
            continue
        holdings.append({"ticker": part[:idx], "weight": round(weight, 1)})
    return holdings or None


def load_ranking():
    rows = {}
    try:
        for r in csv.DictReader(open(RANKING_CSV, encoding="utf-8")):
            f = (r.get("file") or "").strip()
            if f:
                rows[f] = r
    except FileNotFoundError:
        pass
    return rows


# ── 3. Curve stats ─────────────────────────────────────────────────────────


def curve_stats(s):
    """s: pd.Series of equity values (may contain NaN). Returns dict of stats.

    Canonical stats (proposal #34, issue #34): CAGR geometric on calendar
    years, Sharpe = CAGR / Vol (RF 0), MaxDD on the native (daily) equity
    series — computed by taa_common.metrics.perf_stats on the full daily
    series, so detail/master numbers equal the runner's for the same mode.
    The month-end resample below is display only (stored equity/drawdown
    series); it no longer feeds the headline stats. Previously Sharpe was
    monthly mean/std * sqrt(12) and CAGR used month-end endpoints.
    """
    s = s.dropna()
    if len(s) < 2:
        return None
    # Canonical scalars (proposal #34): perf_stats is the single
    # implementation; utils_plotting.compute_stats delegates to it (D6
    # made this the runner's own figures on the daily curve).
    p = perf_stats(s)
    start = p["Start"]
    end = p["End"]
    if start is None or end is None:
        return None
    try:
        cagr_f, sharpe_f, maxdd_f = float(p["CAGR"]), float(p["Sharpe"]), float(p["MaxDD"])
    except (TypeError, ValueError):
        return None
    if not all(np.isfinite(v) for v in (cagr_f, sharpe_f, maxdd_f)):
        return None
    # Month-end resample for series storage only (chart data).
    me = s.resample("ME").last().dropna()
    if len(me) < 2:
        return None
    vals = me.values
    dates_ms = [int(d.value // 10**6) for d in me.index]
    equity = [[ts, round(float(v), 4)] for ts, v in zip(dates_ms, vals, strict=False)]
    roll_max = np.maximum.accumulate(vals)
    dd = (vals - roll_max) / roll_max * 100
    drawdown = [[ts, round(float(v), 2)] for ts, v in zip(dates_ms, dd, strict=False)]
    return {
        "cagr_pct": round(cagr_f * 100, 2),
        "sharpe": round(sharpe_f, 2),
        "maxdd_pct": round(maxdd_f * 100, 2),
        "start": pd.Timestamp(start).strftime("%Y-%m-%d"),
        "end": pd.Timestamp(end).strftime("%Y-%m-%d"),
        "equity": equity,
        "drawdown": drawdown,
    }


# ── 4. Main build ──────────────────────────────────────────────────────────


def _sanitize_nonfinite(o):
    """Walk parsed JSON data; convert non-finite floats to None.

    Python's json emits bare Infinity/-Infinity/NaN tokens, which are
    INVALID strict JSON (broke the dynamic dashboard's strict parser,
    Oct 18 2026). Every pipeline writing JSON for strict parsers must
    sanitize first: parse-then-walk, never regex.
    """
    if isinstance(o, float) and (o != o or o in (float("inf"), float("-inf"))):
        return None
    if isinstance(o, dict):
        return {k: _sanitize_nonfinite(v) for k, v in o.items()}
    if isinstance(o, list):
        return [_sanitize_nonfinite(v) for v in o]
    return o


def _write_json_strict(path, obj):
    obj = _sanitize_nonfinite(obj)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, allow_nan=False)
    # verify strict parse before replacing
    json.load(open(tmp, encoding="utf-8"))
    os.replace(tmp, path)


def main():
    print("=== rebuild_site_data.py ===")
    built_at = datetime.now(timezone.utc).isoformat()

    eq = pd.read_parquet(PARQUET)
    print(f"parquet: {eq.shape[0]} rows x {eq.shape[1]} cols")
    if not isinstance(eq.index, pd.DatetimeIndex):
        eq.index = pd.to_datetime(eq.index)

    # Runner summary: the authoritative (Strategy label -> file) record.
    # The registry AST scan cannot see modes defined by DictComp-built
    # registries (strategy_qlib_tra_daily.py, strategy_stockmom2.py), and
    # the fuzzy fallback then misfiles those modes under the shorter file
    # stem (qlib_tra / stockmom), leaving their real files with no site
    # entries. The summary is the runner's own attribution — consult it
    # first; the D4 registry path below only handles columns the run did
    # not produce.
    summary_file = {}
    summary_modes_by_file = defaultdict(set)
    # Current holdings: the runner's last-period composition per Strategy
    # label (Current_Composition + End from the summary CSV). Strategy
    # labels are unique in the summary, so the label is the join key —
    # (file, mode) is NOT unique there (single-mode files share mode None).
    summary_composition = {}
    try:
        for r in csv.DictReader(open(SUMMARY_CSV, encoding="utf-8")):
            lab = (r.get("Strategy") or "").strip()
            f = (r.get("File") or "").strip()
            if lab and f and lab not in summary_file:
                summary_file[lab] = f
            if lab and f:
                sm = re.search(r"\[([^\]]+)\]", lab)
                if sm:
                    summary_modes_by_file[f].add(sm.group(1))
            comp = (r.get("Current_Composition") or "").strip()
            end = (r.get("End") or "").strip()
            if lab and comp and lab not in summary_composition:
                holdings = parse_current_composition(comp)
                if holdings:
                    summary_composition[lab] = (holdings, end)
        print(f"summary: {len(summary_file)} label->file mappings")
        print(f"summary: {len(summary_composition)} labels with current composition")
    except FileNotFoundError:
        print("summary: final_summary_report.csv not found; attribution falls back to registry scan")

    mode_index = build_mode_index()
    mode_files = build_mode_file_map()
    # D5 gate inputs: per-file registry modes (inverted mode->file map),
    # per-file summary modes (above), and the files whose registry the
    # AST scan cannot see (never gated — see is_not_in_registry).
    registry_modes_by_file = defaultdict(set)
    for _mode_key, _fmap in mode_files.items():
        for _f in _fmap:
            registry_modes_by_file[_f].add(_mode_key)
    unparseable_registry_files = build_unparseable_registry_files()
    print(f"unparseable-registry files (D5 gate exempt): {len(unparseable_registry_files)}")
    n_collisions = sum(1 for v in mode_files.values() if len(v) > 1)
    print(
        f"mode index: {len(mode_index)} mode keys from registry scan "
        f"({n_collisions} {'key' if n_collisions == 1 else 'keys'} defined by >1 file; "
        "those resolve by column label, D4)"
    )
    # file -> union of tickers across all its modes (for curveless files)
    file_tickers = defaultdict(set)
    for mode_key, (path, tickers) in mode_index.items():  # noqa: B007 -- loop var name reused elsewhere in scope; rename not provably neutral
        file_tickers[path].update(tickers)
    class_index = build_class_index()
    print(f"class index: {len(class_index)} classes")
    paper_map = load_paper_map()
    ranking = load_ranking()
    lazy_definitions = load_lazy_portfolios()
    lazy_files = load_lazy_portfolio_files()
    portfolio_map = load_portfolio_map_rows(paper_map)
    print(
        f"lazy portfolios: {len(lazy_definitions)} definitions, {len(portfolio_map)} paper-map rows, {len(lazy_files)} housing entries"
    )
    disk_strategy_files = {p for p in os.listdir(REPO) if p.startswith("strategy_") and p.endswith(".py")}
    # portfolios.py is a virtual file (no .py on disk) — its 128 records
    # are real library records, so it counts as a root file here.
    root_files = disk_strategy_files | {"portfolios.py"}

    # Docstring documentation per file (memoized: one parse per file).
    # File-level documentation uses the paper map's BASE row, never the
    # last row — the old last-row-wins loader gave every mode of a
    # multi-mode file one mode's algorithm/title.
    _doc_cache = {}

    def file_documentation(path):
        if path not in _doc_cache:
            rows = paper_map.get(path) or []
            _doc_cache[path] = parse_docstring_documentation(path, paper_map_base(rows))
        return _doc_cache[path]

    # Per-mode documentation: the paper-map row matching this mode key
    # (map_first=True); the file-level docstring only fills gaps. Counters
    # feed the counts block so the match rate is visible, not silent —
    # only multi-row files are counted (single-row files trivially match).
    _mode_doc_cache = {}
    mode_matched = 0
    mode_fallback = 0

    def mode_documentation(path, mode_key):
        nonlocal mode_matched, mode_fallback
        key = (path, mode_key)
        if key not in _mode_doc_cache:
            rows = paper_map.get(path) or []
            row, matched = paper_map_row_for_mode(rows, mode_key)
            if len(rows) > 1:
                if matched:
                    mode_matched += 1
                else:
                    mode_fallback += 1
            _mode_doc_cache[key] = parse_docstring_documentation(path, row, map_first=matched)
        return _mode_doc_cache[key]

    # Load existing detail for preservation + attribution fallback
    old_detail = {}
    old_benchmark = None
    old_by_label = {}  # parquet column name -> old entry (mapping database)
    if os.path.exists(DETAIL_JSON):
        try:
            od = json.load(open(DETAIL_JSON, encoding="utf-8"))
            for e in od.get("entries", []):
                old_detail[(e.get("file"), e.get("mode"))] = e
                # index by label for column matching
                lbl = (e.get("label") or "").strip()
                if lbl:
                    old_by_label[lbl] = e
            old_benchmark = od.get("benchmark_spy")
        except Exception as ex:
            print(f"warning: could not read old detail JSON: {ex}")

    entries = []
    mapped_files = set()
    unmapped_cols = []
    preserved = 0
    dropped_quarantined = 0
    n_lazy_cols = 0

    # Quarantined modes (research/sandbox/QUARANTINE.md) are dropped from
    # the site in both build paths: stale parquet columns (which map back
    # to a file via the old detail JSON's label index) and preserved old
    # entries alike. Modes back in the registry are kept (see
    # is_quarantined).
    quarantined = load_quarantined_modes()
    print(f"quarantined modes from manifest: {len(quarantined)}")

    for col in eq.columns:
        if col in DENYLIST:
            continue
        s = eq[col]
        if s.dropna().empty:
            unmapped_cols.append((col, "empty"))
            continue
        m = re.search(r"\[([^\]]+)\]", col)
        mode_key = m.group(1) if m else None
        label = col[: m.start()].strip() if m else col.strip()

        # Benchmark: the SPY Buy & Hold column is a benchmark, not a
        # strategy — no mode key, no file. Build it explicitly (verdict
        # BENCHMARK, file None) instead of leaving it unmapped or
        # preserved with a blank verdict.
        if label == "SPY Buy & Hold":
            stats = curve_stats(s)
            if not stats:
                unmapped_cols.append((col, "too short"))
                continue
            bench_doc = benchmark_documentation()
            entries.append(
                {
                    "file": None,
                    "mode": None,
                    "label": label,
                    "algorithm": "SPY Buy & Hold (benchmark)",
                    "authors": "n/a",
                    "year": "n/a",
                    "title": "S&P 500 buy-and-hold benchmark (dividends reinvested)",
                    "verdict": VERDICT_BENCHMARK,
                    "tickers": ["SPY"],
                    "n_positions": 1,
                    "cagr_pct": stats["cagr_pct"],
                    "sharpe": stats["sharpe"],
                    "maxdd_pct": stats["maxdd_pct"],
                    "start": stats["start"],
                    "end": stats["end"],
                    "equity": stats["equity"],
                    "drawdown": stats["drawdown"],
                    "documentation": bench_doc,
                    "description": bench_doc["algorithm"][0],
                }
            )
            continue

        file, tickers = None, []
        # Primary attribution: the runner's summary CSV (see main()).
        if col.strip() in summary_file:
            file = summary_file[col.strip()]
            if mode_key and mode_key in mode_files:
                tickers = mode_files[mode_key].get(file) or []
            if not tickers and mode_key and mode_key in mode_index:
                tickers = mode_index[mode_key][1]
        if not file and mode_key and mode_key in mode_index:
            # D4: attribute by (file, mode) — the mode key alone does not
            # identify a file (piotroski_only lives in both
            # strategy_piotroski.py and strategy_stockpick.py); the column
            # label (the strategy class name) picks the file.
            file, tickers = resolve_mode_file(mode_key, label, mode_files, class_index)
        # fallback: old detail JSON mapping by exact column label
        old_mapped = old_by_label.get(col.strip())
        if not file and old_mapped:
            file = old_mapped.get("file")
            if not tickers:
                tickers = old_mapped.get("tickers") or []
        if not file:
            # fallback 1: match label to a class name (pre-built index)
            if not m:
                file = class_index.get(label.lower())
            # fallback 2: fuzzy match label to file base name
            if not file:
                base = re.sub(r"[^a-z0-9]", "", label.lower())
                for path in os.listdir(REPO):
                    if path.startswith("strategy_") and path.endswith(".py"):
                        fb = re.sub(r"[^a-z0-9]", "", path[9:-3].lower())
                        if fb and (fb in base or base in fb):
                            file = path
                            break
        # Lazy portfolios: bare "Lazy: <name>" columns carry no mode key,
        # so the housing file comes from data/lazy_portfolio_files.json
        # (the PR #96 breakout) — and it must resolve AFTER the fallbacks
        # above, because the class-index fallback assigns file
        # unconditionally when there is no bracket, which would clobber
        # this mapping (a from-scratch rebuild then filed all 161 under
        # strategy_lazy.py and dropped the 128 portfolios.py records).
        if label.startswith("Lazy: "):
            n_lazy_cols += 1
            lazy_name = label[len("Lazy:") :].strip()
            if lazy_name in lazy_files:
                file = lazy_files[lazy_name]
        if not file:
            unmapped_cols.append((col, "no file match"))
            continue
        if is_quarantined((file, mode_key), quarantined, mode_index):
            dropped_quarantined += 1
            continue
        mapped_files.add(file)

        stats = curve_stats(s)
        if not stats:
            unmapped_cols.append((col, "too short"))
            continue

        old = old_detail.get((file, mode_key))
        # Lazy portfolios: label "Lazy: <name>" — one record per portfolio,
        # documented from its own definition + paper-map portfolio row,
        # verdict CLEAN with type "lazy portfolios", tickers from the
        # definition. This covers
        # portfolios.py (128), strategy_lazy.py (27) and the mis-housed
        # ones (6) alike; the file a portfolio sits under is bookkeeping,
        # not identity.
        if label.startswith("Lazy: "):
            pf_name = label[len("Lazy:") :].strip()
            pf_doc, pf_desc = portfolio_documentation(pf_name, lazy_definitions, portfolio_map.get(pf_name))
            pf_ticks = portfolio_tickers(pf_name, lazy_definitions) or (old or {}).get("tickers") or tickers
            entries.append(
                {
                    "file": file,
                    "mode": mode_key,
                    "label": label,
                    "algorithm": label,
                    "authors": "n/a",
                    "year": "n/a",
                    "title": (portfolio_map.get(pf_name) or {}).get("title") or "",
                    "type": LAZY_TYPE,
                    "verdict": VERDICT_CLEAN,
                    "tickers": pf_ticks,
                    "n_positions": len(pf_ticks) if pf_ticks else (old or {}).get("n_positions"),
                    "cagr_pct": stats["cagr_pct"],
                    "sharpe": stats["sharpe"],
                    "maxdd_pct": stats["maxdd_pct"],
                    "start": stats["start"],
                    "end": stats["end"],
                    "equity": stats["equity"],
                    "drawdown": stats["drawdown"],
                    "documentation": pf_doc,
                    "description": pf_desc,
                }
            )
            continue

        # attribution: per-mode paper map row -> docstring -> old entry
        rows = paper_map.get(file) or []
        pm, matched = paper_map_row_for_mode(rows, mode_key)
        base_row = paper_map_base(rows)
        ds = parse_docstring_source(file)
        algorithm = pm.get("algorithm") or ds.get("title") or (old or {}).get("algorithm") or label
        # paper map 'algorithm' col is actually the strategy name; prefer docstring title
        title = pm.get("title") or base_row.get("title") or ds.get("title") or (old or {}).get("title") or ""
        authors = (
            pm.get("authors") or base_row.get("authors") or ds.get("authors") or (old or {}).get("authors") or "n/a"
        )
        year = pm.get("year") or base_row.get("year") or ds.get("year") or (old or {}).get("year") or "n/a"
        if not tickers and old:
            tickers = old.get("tickers") or []
        n_positions = (old or {}).get("n_positions")
        raw_verdict = ranking.get(file, {}).get("verdict") or (old or {}).get("verdict") or ""
        verdict, _remap = normalize_verdict(raw_verdict)
        doc = mode_documentation(file, mode_key) or file_documentation(file) or (old or {}).get("documentation")
        description = mode_description(pm, matched, mode_key, doc) or algorithm

        entries.append(
            {
                "file": file,
                "mode": mode_key,
                "label": f"{label} [{mode_key}]" if mode_key else label,
                "algorithm": algorithm,
                "authors": authors,
                "year": year,
                "title": title,
                "verdict": verdict,
                "tickers": tickers,
                "n_positions": n_positions,
                "cagr_pct": stats["cagr_pct"],
                "sharpe": stats["sharpe"],
                "maxdd_pct": stats["maxdd_pct"],
                "start": stats["start"],
                "end": stats["end"],
                "equity": stats["equity"],
                "drawdown": stats["drawdown"],
                "documentation": doc,
                "description": description,
            }
        )

    # Preserve manually-added entries not in the parquet — except modes
    # quarantined in research/sandbox/QUARANTINE.md that are no longer in
    # the registry. Without this gate the Oct 31 split modes were
    # resurrected here on every rebuild (e.g. canslim_sm). Entries whose
    # file no longer exists at root are also dropped, never preserved:
    # preservation resurrected folded-in/renamed files under dead names
    # (strategy_haacap.py, strategy_pragmatic_aa.py, ...). Entries whose
    # mode is no longer in their file's registry are likewise dropped
    # (D5 — see is_not_in_registry). Kept preserved
    # entries get the same verdict/documentation treatment as fresh ones.
    parquet_keys = {(e["file"], e["mode"]) for e in entries}
    # A label is unique per mode in the fresh set, so an old entry whose
    # label is already fresh is superseded even when its (file, mode) key
    # differs — e.g. PAABreadth [paa_sahm] now runs from strategy_paa2.py
    # (runner summary) but the old detail filed it under strategy_breadth.py;
    # preserving the stale breadth.py entry would show the mode twice.
    parquet_labels = {e.get("label") for e in entries}
    dropped_stale = 0
    dropped_not_in_registry = 0
    for key, e in old_detail.items():
        if key not in parquet_keys and e.get("label") not in parquet_labels:
            if is_quarantined(key, quarantined, mode_index):
                dropped_quarantined += 1
                continue
            efile = e.get("file")
            if efile and efile not in root_files:
                dropped_stale += 1
                continue
            # D5: a preserved mode that is no longer in its file's
            # registry (and did not run — absent from the summary CSV's
            # modes for the file) is dropped, not resurrected. Files
            # whose registry the AST scan cannot see are exempt.
            if is_not_in_registry(key, registry_modes_by_file, summary_modes_by_file, unparseable_registry_files):
                dropped_not_in_registry += 1
                print(f"dropped preserved entry not in registry (D5): {key[0]} [{key[1]}]")
                continue
            elabel = e.get("label") or ""
            if elabel.startswith("Lazy: "):
                pf_name = elabel[len("Lazy:") :].strip()
                pf_doc, pf_desc = portfolio_documentation(pf_name, lazy_definitions, portfolio_map.get(pf_name))
                e["verdict"] = VERDICT_CLEAN
                e["type"] = LAZY_TYPE
                e["documentation"] = pf_doc
                e["description"] = pf_desc
                e["algorithm"] = elabel
                pf_ticks = portfolio_tickers(pf_name, lazy_definitions)
                if pf_ticks:
                    e["tickers"] = pf_ticks
                    e["n_positions"] = len(pf_ticks)
            elif efile is None and elabel == "SPY Buy & Hold":
                bench_doc = benchmark_documentation()
                e["verdict"] = VERDICT_BENCHMARK
                e["documentation"] = bench_doc
                e["description"] = bench_doc["algorithm"][0]
                e["tickers"] = ["SPY"]
                e["n_positions"] = 1
            else:
                # Per-mode attribution, same as fresh entries: the
                # paper-map row matching this mode (not the file-level
                # last row the old loader kept), so a preserved mode
                # never keeps another mode's algorithm/title.
                rows = paper_map.get(efile) or []
                pm, matched = paper_map_row_for_mode(rows, e.get("mode"))
                base_row = paper_map_base(rows)
                ds = parse_docstring_source(efile)
                if pm.get("algorithm"):
                    e["algorithm"] = pm["algorithm"]
                new_title = pm.get("title") or base_row.get("title") or ds.get("title")
                if new_title:
                    e["title"] = new_title
                new_authors = pm.get("authors") or base_row.get("authors") or ds.get("authors")
                if new_authors:
                    e["authors"] = new_authors
                new_year = pm.get("year") or base_row.get("year") or ds.get("year")
                if new_year:
                    e["year"] = new_year
                # D4: preserved entries re-apply the ranking verdict, so
                # a verdict flip (e.g. the batch-2 CLEAN flip) reaches
                # entries with no fresh parquet row; the entry's old
                # verdict is only the fallback when its file has no
                # ranking row. (The StockPick duplicate itself is fixed
                # by the (file, mode) attribution above — the fresh row
                # now carries the stockpick.py key — this covers the
                # remaining preserved entries.)
                raw_verdict = ranking.get(efile, {}).get("verdict") or e.get("verdict") or ""
                e["verdict"], _remap = normalize_verdict(raw_verdict)
                doc = mode_documentation(efile, e.get("mode")) or file_documentation(efile) or e.get("documentation")
                if doc:
                    e["documentation"] = doc
                    e["description"] = mode_description(pm, matched, e.get("mode"), doc) or e.get("algorithm") or elabel
                elif not e.get("description"):
                    e["description"] = e.get("algorithm") or elabel
            entries.append(e)
            preserved += 1
            if e.get("file"):
                mapped_files.add(e["file"])

    # Current holdings: the runner's last-period composition per mode, from
    # the summary CSV (see summary_composition above), keyed by full
    # Strategy label. Attached here, after fresh + preserved entries are
    # assembled, so every entry with a run row gets it from one place —
    # strategy modes, lazy portfolios, and the benchmark alike. Entries
    # with no summary row (preserved modes that did not run in this
    # summary) keep no holdings, and their pages keep showing "Current
    # weights pending." — that is the honest state until the next full run.
    n_holdings = 0
    for e in entries:
        comp = summary_composition.get((e.get("label") or "").strip())
        if comp:
            e["current_holdings"], e["holdings_as_of"] = comp
            n_holdings += 1
    print(f"current holdings: {n_holdings} of {len(entries)} entries")

    # Descriptions must be per-mode, not per-file: qualify the ones that
    # still collide (lazy variants share a definition description;
    # strategy modes can share a map row or the strategy text).
    n_lazy_fixed = disambiguate_lazy_descriptions(entries, lazy_definitions)
    n_strat_fixed = disambiguate_strategy_descriptions(entries)

    # Lazy accounting, explicit: 128 portfolios.py + 27 strategy_lazy.py +
    # 6 mis-housed (5 strategy_conservative.py + 1 strategy_amp.py) = 161.
    lazy_by_file = {}
    for e in entries:
        if (e.get("label") or "").startswith("Lazy: "):
            lazy_by_file[e.get("file")] = lazy_by_file.get(e.get("file"), 0) + 1

    # ── Detail JSON ──
    detail_counts = {
        "entries": len(entries),
        "from_parquet": len(entries) - preserved,
        "preserved_non_parquet": preserved,
        "with_current_holdings": n_holdings,
        "dropped_quarantined": dropped_quarantined,
        "dropped_stale_files": dropped_stale,
        "dropped_not_in_registry": dropped_not_in_registry,
        "unmapped_parquet_columns": len(unmapped_cols),
        "per_mode_matched": mode_matched,
        "per_mode_fallback": mode_fallback,
        "descriptions_disambiguated": {"lazy": n_lazy_fixed, "strategy": n_strat_fixed},
        "lazy_total": sum(lazy_by_file.values()),
        "lazy_by_file": dict(sorted(lazy_by_file.items(), key=lambda kv: str(kv[0]))),
        "verdicts": _verdict_dist(entries),
    }
    # Algorithm Strat specs (#105): rendered HTML per strategy file for
    # every spec on disk, so the static detail pages show their section.
    # generate_dashboard.py owns the renderer and lives in tools/ (moved
    # there by issue #32 / PR #120) — resolve it from tools/, and FAIL
    # LOUDLY if it cannot be imported or renders nothing while spec
    # files exist on disk. The Nov 15 rebuild silently shipped detail
    # specs = 0 on its first run (the stale repo-root import failed and
    # only warned; D7) and needed a PYTHONPATH workaround to recover
    # them. A specs-less build must never ship silently again.
    tools_dir = os.path.join(REPO, "tools")
    if tools_dir not in sys.path:
        sys.path.insert(0, tools_dir)
    try:
        import generate_dashboard
    except ImportError as ex:
        raise SystemExit(
            f"rebuild_site_data: cannot import generate_dashboard from {tools_dir}: {ex} (issue #32)"
        ) from ex
    try:
        specs = generate_dashboard.load_strategy_specs()
    except Exception as ex:
        raise SystemExit(f"rebuild_site_data: load_strategy_specs failed: {ex}") from ex
    n_spec_files = len(glob.glob(os.path.join(REPO, "docs", "specs", "strategy_*.md")))
    if n_spec_files and not specs:
        raise SystemExit(
            "rebuild_site_data: load_strategy_specs returned 0 specs but "
            f"{n_spec_files} spec files exist under docs/specs/ (D7)"
        )
    print(f"strategy specs: {len(specs)} loaded ({n_spec_files} files on disk)")

    detail = {
        "entries": entries,
        "benchmark_spy": old_benchmark,
        "built_at": built_at,
        "counts": detail_counts,
        "specs": specs,
    }
    _write_json_strict(DETAIL_JSON, detail)
    print(
        f"detail: {len(entries)} entries ({preserved} preserved non-parquet, {dropped_quarantined} quarantined dropped, {dropped_stale} stale-file dropped, {dropped_not_in_registry} not-in-registry dropped)"
    )

    # ── Lazy detail JSON (#101) ──
    # One entry per lazy portfolio, verdict CLEAN with type
    # "lazy portfolios", current metrics + curves
    # from the detail entries just built — regenerated from the current
    # run on every rebuild, never pinned to the Oct 16 vintage. Same entry
    # shape as server/scripts/build_lazy_detail.py (the dynamic rescan's
    # builder) so the two agree; the repo file is the single source of
    # truth. Allocation = the definition's target weights, CASH leg
    # included, so the weights sum to 100%; documentation is the detail
    # entry's own record (same keys, richer paper_unique).
    lazy_entries = []
    for e in entries:
        if not (e.get("label") or "").startswith("Lazy: "):
            continue
        name = e["label"][len("Lazy:") :].strip()
        weights = (lazy_definitions.get(name, {}) or {}).get("weights") or {}
        allocation = [{"ticker": t, "weight": f"{w * 100:.1f}%"} for t, w in weights.items()]
        tickers_str = ", ".join(f"{t} {w * 100:.1f}%" for t, w in weights.items())
        rebalance = (lazy_definitions.get(name, {}) or {}).get("default_rebalance")
        lazy_entries.append(
            {
                "portfolio": name,
                "type": LAZY_TYPE,
                "verdict": VERDICT_CLEAN,
                "cagr_pct": f"{e['cagr_pct']:.2f}" if e.get("cagr_pct") is not None else None,
                "sharpe": f"{e['sharpe']:.4f}" if e.get("sharpe") is not None else None,
                "maxdd_pct": f"{e['maxdd_pct']:.2f}" if e.get("maxdd_pct") is not None else None,
                "n_tickers": len(weights) if weights else e.get("n_positions"),
                "tickers": tickers_str,
                "allocation": allocation,
                "description": e.get("description") or "",
                "start": e.get("start"),
                "end": e.get("end"),
                "equity": e.get("equity") or [],
                "drawdown": e.get("drawdown") or [],
                "documentation": e.get("documentation") or {},
                **({"rebalance_days": int(rebalance)} if rebalance else {}),
            }
        )
    lazy_entries.sort(key=lambda le: le["portfolio"].lower())
    lazy_detail = {
        "entries": lazy_entries,
        "data_as_of": max((le["end"] for le in lazy_entries if le.get("end")), default=None),
        "source": (
            "taa-repo data/rebuild_site_data.py: data/equity_curves.parquet (curves/metrics), "
            "lazy_portfolios.py (target weights/descriptions), data/paper_algorithm_map.csv "
            "(portfolio: notes)"
        ),
        "counts": {
            "entries": len(lazy_entries),
            "with_curves": sum(1 for le in lazy_entries if le.get("equity")),
            "verdicts": _verdict_dist(lazy_entries),
        },
    }
    _write_json_strict(LAZY_DETAIL_JSON, lazy_detail)
    print(f"lazy detail: {len(lazy_entries)} entries, data as of {lazy_detail['data_as_of']}")

    # From-scratch guard (#102): a full lazy set in the parquet with no
    # portfolios.py housing means the mapping file is missing/stale —
    # fail loudly instead of shipping a master without its 128 lazy
    # records (the silent failure a from-scratch rebuild used to hit).
    if n_lazy_cols >= 100 and "portfolios.py" not in lazy_by_file:
        raise SystemExit(
            "generator contract violated: "
            f"{n_lazy_cols} lazy parquet columns but no portfolios.py entries — "
            "the lazy housing map (data/lazy_portfolio_files.json) is missing or stale"
        )

    # ── Master JSON ──
    by_file = defaultdict(list)
    for e in entries:
        if e.get("file"):
            by_file[e["file"]].append(e)

    strategies = []
    ranking_rows = {}
    for r in csv.DictReader(open(RANKING_CSV, encoding="utf-8")):
        f = (r.get("file") or "").strip()
        if f:
            ranking_rows[f] = r
    # Master covers ONLY files with detail entries from this run. The
    # Oct-11 ranking CSV enriches verdicts/notes but no longer adds files:
    # the old ranking-rows union resurrected 16 files that no longer exist
    # at root (folded-in, renamed, sandbox-only). Files on disk with no
    # run rows are awaiting results, not master records.
    awaiting_results = sorted(disk_strategy_files - set(by_file))
    stale_ranking_files = sorted(set(ranking_rows) - set(by_file))
    for file in sorted(by_file):
        r = ranking_rows.get(file, {})
        modes = by_file.get(file, [])
        # ── Lazy portfolios: one master row per portfolio ──────────────
        # portfolios.py (128 static allocations) and strategy_lazy.py
        # (27 lazy portfolios) are not strategies with modes — each
        # portfolio is a library record of its own (TAA_SITE_DESIGN.md
        # "library records = strategy files + lazy portfolios"; mode-row
        # rule). A single aggregated record with range values
        # ("3.46-25.62" for portfolios.py, "5.03-22.68" for
        # strategy_lazy.py) collapses them into one range row, so emit
        # one record per detail entry instead, with the same fields as
        # every other master record. Identity comes from the entry label
        # ("Lazy: X"); tickers come from the portfolio's own definition
        # (not the stale preserved values), n_positions = len(tickers),
        # verdict CLEAN with type "lazy portfolios",
        # description/documentation from the portfolio's
        # own record. strategy_lazy.py broke out the same way per issue
        # #104 (owner decision Nov 14, 2026: best practice = the PR #96
        # portfolios.py precedent). The 6 mis-housed lazy portfolios
        # (5 under strategy_conservative.py, 1 under strategy_amp.py)
        # stay inside those files' aggregated records — re-housing them
        # is a separate item, not this issue.
        if file in ("portfolios.py", "strategy_lazy.py") and modes:
            for e in modes:
                name = (e.get("label") or "")[len("Lazy:") :].strip()
                # Documentation/description come from the detail entry
                # itself (already per-portfolio, already disambiguated) —
                # recomputing them here would reintroduce the shared text.
                pf_doc = (
                    e.get("documentation")
                    or portfolio_documentation(name, lazy_definitions, portfolio_map.get(name))[0]
                )
                pf_desc = e.get("description") or (pf_doc.get("algorithm") or [""])[0]
                pf_ticks = portfolio_tickers(name, lazy_definitions) or e.get("tickers") or []
                cagr_v = e.get("cagr_pct")
                sharpe_v = e.get("sharpe")
                maxdd_v = e.get("maxdd_pct")
                strategies.append(
                    {
                        "file": file,
                        "algorithm": e.get("label") or file,
                        "authors": "n/a",
                        "year": "n/a",
                        "title": (portfolio_map.get(name) or {}).get("title") or "",
                        "tickers": sorted(pf_ticks),
                        "n_positions": len(pf_ticks) if pf_ticks else e.get("n_positions"),
                        "cagr": f"{cagr_v:.2f}" if cagr_v is not None else None,
                        "sharpe": f"{sharpe_v:.2f}" if sharpe_v is not None else None,
                        "maxdd": f"{maxdd_v:.2f}" if maxdd_v is not None else None,
                        "period_start": e.get("start"),
                        "period_end": e.get("end"),
                        "type": LAZY_TYPE,
                        "verdict": VERDICT_CLEAN,
                        "note": r.get("note") or "",
                        "has_curves": True,
                        "documentation": pf_doc,
                        "description": pf_desc,
                    }
                )
            continue
        pm = paper_map_base(paper_map.get(file) or [])
        ds = parse_docstring_source(file)

        def rng(vals, fmt="{:.2f}"):
            vals = [v for v in vals if v is not None]
            if not vals:
                return None
            if len(vals) == 1:
                return fmt.format(vals[0])
            return f"{fmt.format(min(vals))}-{fmt.format(max(vals))}"

        tickers = sorted({t for e in modes for t in (e.get("tickers") or [])})
        if not tickers:
            tickers = sorted(file_tickers.get(file, set()))
        cagr = rng([e.get("cagr_pct") for e in modes])
        sharpe = rng([e.get("sharpe") for e in modes])
        maxdd = rng([e.get("maxdd_pct") for e in modes])
        starts = [e["start"] for e in modes if e.get("start")]
        ends = [e["end"] for e in modes if e.get("end")]
        npos = [e["n_positions"] for e in modes if e.get("n_positions") is not None]

        # verdict: ranking CSV wins; then the modes' own verdicts; never
        # UNKNOWN — genuinely unaudited files are NOT-AUDITED, and files
        # whose every mode is a lazy portfolio carry CLEAN. A process-state
        # verdict (SKIPPED-FORENSIC / TIMEOUT-SKIPPED) remaps to
        # NOT-AUDITED with the reason appended to the note. Keep explicit
        # CLEAN corrections already in master (handled below).
        is_lazy_file = bool(modes) and all((e.get("label") or "").startswith("Lazy: ") for e in modes)
        mode_verdicts = [e.get("verdict") for e in modes if e.get("verdict")]
        raw_verdict = (r.get("verdict") or "").strip() or (mode_verdicts[0] if mode_verdicts else "")
        verdict, remap_note = normalize_verdict(raw_verdict, is_lazy=is_lazy_file)
        note = r.get("note") or ""
        if remap_note:
            note = f"{note} {remap_note}".strip() if note else remap_note
        doc = file_documentation(file)
        description = ((doc or {}).get("algorithm") or [""])[0] or (
            pm.get("algorithm") or ds.get("title") or r.get("algorithm") or file
        )
        strategies.append(
            {
                "file": file,
                "algorithm": pm.get("algorithm") or ds.get("title") or r.get("algorithm") or file,
                "authors": pm.get("authors") or ds.get("authors") or r.get("authors") or "n/a",
                "year": pm.get("year") or ds.get("year") or r.get("year") or "n/a",
                "title": pm.get("title") or ds.get("title") or r.get("title") or "",
                "tickers": tickers,
                "n_positions": (f"{min(npos)}-{max(npos)}" if len(set(npos)) > 1 else npos[0] if npos else None),
                "cagr": cagr or r.get("cagr_pct") or None,
                "sharpe": sharpe or r.get("sharpe") or None,
                "maxdd": maxdd or r.get("maxdd_pct") or None,
                "period_start": min(starts) if starts else (r.get("period") or None),
                "period_end": max(ends) if ends else None,
                "verdict": verdict,
                "note": note,
                "has_curves": bool(modes),
                # Strategy-page description: file-level documentation, with
                # the plain-language description string the detail page
                # renders above the mode table (docstring intuition first).
                # For lazy files (an aggregated record by design) the
                # description falls back to the strategy name — the
                # per-portfolio descriptions live on the detail entries.
                "documentation": doc,
                "description": description,
            }
        )

    # Preserve master verdict corrections (e.g. insider/ADTS flipped to CLEAN
    # after the CSV was frozen): keep CLEAN if old master says CLEAN.
    if os.path.exists(MASTER_JSON):
        try:
            om = json.load(open(MASTER_JSON, encoding="utf-8"))
            old_v = {s["file"]: s.get("verdict") for s in om.get("strategies", [])}
            for s in strategies:
                if old_v.get(s["file"]) == "CLEAN" and s["verdict"] != "CLEAN":
                    s["verdict"] = "CLEAN"
        except Exception:
            pass

    master_counts = {
        "records": len(strategies),
        "strategy_records": sum(1 for s in strategies if s.get("file") not in ("portfolios.py", "strategy_lazy.py")),
        "lazy_portfolio_records": sum(1 for s in strategies if s.get("file") in ("portfolios.py", "strategy_lazy.py")),
        "files_on_disk": len(disk_strategy_files),
        "files_awaiting_results": awaiting_results,
        "stale_ranking_files_dropped": stale_ranking_files,
        "verdicts": _verdict_dist(strategies),
    }
    master = {
        "strategies": strategies,
        "benchmark_spy": old_benchmark,
        "built_at": built_at,
        "counts": master_counts,
    }
    _write_json_strict(MASTER_JSON, master)

    # ── Contract checks: the generator must never emit UNKNOWN/blank
    # verdicts or blank descriptions. Fail loudly instead of shipping
    # them (the Oct-11 ranking CSV is stale, so new files arrive with no
    # audit row — they must land as NOT-AUDITED, never UNKNOWN).
    bad_verdict_detail = [e for e in entries if not e.get("verdict") or e.get("verdict") == "UNKNOWN"]
    bad_verdict_master = [s for s in strategies if not s.get("verdict") or s.get("verdict") == "UNKNOWN"]
    blank_desc_detail = [e for e in entries if not (e.get("description") or "").strip()]
    blank_desc_master = [s for s in strategies if not (s.get("description") or "").strip()]
    if bad_verdict_detail or bad_verdict_master or blank_desc_detail or blank_desc_master:
        raise SystemExit(
            "generator contract violated: "
            f"detail UNKNOWN/blank verdicts={len(bad_verdict_detail)}, "
            f"master UNKNOWN/blank verdicts={len(bad_verdict_master)}, "
            f"detail blank descriptions={len(blank_desc_detail)}, "
            f"master blank descriptions={len(blank_desc_master)}"
        )

    # ── Summary ──
    print(
        f"master: {len(strategies)} records "
        f"({master_counts['strategy_records']} strategy + {master_counts['lazy_portfolio_records']} lazy portfolios)"
    )
    print(f"detail verdicts: {detail_counts['verdicts']}")
    print(f"master verdicts: {master_counts['verdicts']}")
    print(f"lazy: {detail_counts['lazy_total']} total {detail_counts['lazy_by_file']}")
    print(f"per-mode paper-map matches: {mode_matched} matched, {mode_fallback} fallback (multi-row files)")
    print(f"descriptions disambiguated: lazy {n_lazy_fixed}, strategy {n_strat_fixed}")
    print(
        f"files mapped: {len(mapped_files)}; files on disk: {len(disk_strategy_files)}; "
        f"awaiting results: {len(awaiting_results)} {awaiting_results}"
    )
    print(f"stale ranking-only files dropped: {len(stale_ranking_files)} {stale_ranking_files}")
    if unmapped_cols:
        print(f"unmapped columns: {len(unmapped_cols)}")
        for c, why in unmapped_cols[:10]:
            print(f"  - {c[:60]} ({why})")
    print("\nNull report (master):")
    for field in [
        "algorithm",
        "authors",
        "tickers",
        "verdict",
        "cagr",
        "sharpe",
        "maxdd",
        "period_start",
        "n_positions",
    ]:
        n = sum(1 for s in strategies if s.get(field) is None or s.get(field) == "" or s.get(field) == [])
        print(f"  {field}: {n} null")
    print(f"\nbuilt_at: {built_at}")
    print("done.")


if __name__ == "__main__":
    main()
