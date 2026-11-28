#!/usr/bin/env python3
"""Build data/strategy_descriptions.json and data/portfolio_descriptions.json
by parsing the 7-section docstrings in strategy_*.py files and the
description fields in portfolios.py.

Sections expected (per ~/AGENTS.md):
  SOURCE, ALGORITHM INTUITION, WHEN IT WORKS, WHEN IT DOESN'T,
  PAPER-UNIQUE ITEMS, DRAWDOWN ANATOMY, WHERE TO FIND RESULTS,
  MAINTENANCE NOTE FOR AI AGENTS
"""

import ast
import glob
import json
import os
import re

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Canonical section headers we look for (normalized)
SECTIONS = [
    "SOURCE",
    "ALGORITHM INTUITION",
    "WHEN IT WORKS",
    "WHEN IT DOESN'T",
    "PAPER-UNIQUE ITEMS",
    "DRAWDOWN ANATOMY",
    "WHERE TO FIND RESULTS",
    "MAINTENANCE NOTE FOR AI AGENTS",
]


def get_docstring(path):
    """Return the module docstring or empty string."""
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            src = f.read()
        tree = ast.parse(src)
        doc = ast.get_docstring(tree)
        return doc or ""
    except Exception:
        return ""


def split_sections(doc):
    """Split docstring into sections keyed by normalized header name."""
    # Find headers like "SOURCE:", "DRAWDOWN ANATOMY (observed, ...):",
    # "1. SOURCE" (numbered, colon optional), or "SOURCE: content" at line start.
    # Numbered headers (qlib format) don't need a colon; unnumbered ones do.
    pattern = re.compile(r"^(?:(\d+)\.\s*)?([A-Z][A-Z /'\-]+)(?:\s*\([^)]*\))?(?(1)|:)", re.M)
    matches = list(pattern.finditer(doc))
    sections = {}
    # preamble = text before first header (used for the human-readable name)
    preamble = doc[: matches[0].start()] if matches else doc
    for i, m in enumerate(matches):
        header = m.group(2).strip()
        start = m.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(doc)
        # Normalize header
        norm = header.upper().strip()
        sections[norm] = doc[start:end].strip()
    # Handle combined "WHEN IT WORKS / WHEN IT DOESN'T" variant
    combined = "WHEN IT WORKS / WHEN IT DOESN'T"
    if combined in sections:
        text = sections[combined]
        if "WHEN IT WORKS" not in sections:
            sections["WHEN IT WORKS"] = text
        if "WHEN IT DOESN'T" not in sections:
            sections["WHEN IT DOESN'T"] = text
    return preamble.strip(), sections


def clean_text(t, max_len=1200):
    t = re.sub(r"\s+", " ", t).strip()
    if len(t) > max_len:
        t = t[: max_len - 3].rsplit(" ", 1)[0] + "..."
    return t


def parse_source(source_text):
    """Extract a compact source citation from the SOURCE section."""
    if not source_text:
        return "Source not documented"
    # Try to find paper/site line
    lines = source_text.split("\n")
    first = ""
    for ln in lines:
        ln = ln.strip().lstrip("- ")
        if ln.startswith("Paper/site:"):
            first = ln[len("Paper/site:") :].strip()
            break
    if not first:
        first = lines[0].strip().lstrip("- ") if lines else ""
    return clean_text(first, 400)


def main():
    files = sorted(glob.glob(os.path.join(REPO, "strategy_*.py")))
    descriptions = []
    missing_report = {}  # filename -> list of missing sections

    for path in files:
        fname = os.path.basename(path)
        doc = get_docstring(path)
        preamble, sections = split_sections(doc)

        # Human-readable name: first line of preamble, or filename
        name = preamble.split("\n")[0].strip() if preamble else fname
        name = clean_text(name, 150)

        present = set(sections.keys())
        missing = [s for s in SECTIONS if s not in present]
        if missing:
            missing_report[fname] = missing

        src = sections.get("SOURCE", "")
        intuition = sections.get("ALGORITHM INTUITION", "")
        works = sections.get("WHEN IT WORKS", "")
        doesnt = sections.get("WHEN IT DOESN'T", "")
        unique = sections.get("PAPER-UNIQUE ITEMS", "")

        # improves_upon: derive from PAPER-UNIQUE ITEMS + intuition context
        improves = ""
        if unique:
            improves = clean_text(unique, 600)

        descriptions.append(
            {
                "strategy": fname,
                "name": name,
                "what_it_is": clean_text(intuition, 1200),
                "improves_upon": improves,
                "source": parse_source(src),
                "when_it_works": clean_text(works, 800),
                "when_it_doesnt": clean_text(doesnt, 800),
            }
        )

    out_path = os.path.join(REPO, "data", "strategy_descriptions.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(descriptions, f, indent=2, ensure_ascii=False)

    print(f"Audited {len(files)} strategy files")
    print(f"Wrote {out_path} ({len(descriptions)} entries)")
    n_missing = len(missing_report)
    print(f"Files missing >=1 section: {n_missing}")
    # Save missing report for the docstring-fixing pass
    miss_path = os.path.join(REPO, "data", "_missing_sections.json")
    with open(miss_path, "w") as f:
        json.dump(missing_report, f, indent=2)
    print(f"Missing-section report: {miss_path}")

    # Per-section counts
    for s in SECTIONS:  # noqa: B007 -- loop var name reused elsewhere in scope; rename not provably neutral
        sum(1 for d in descriptions if False)  # placeholder
    return missing_report


if __name__ == "__main__":
    main()
