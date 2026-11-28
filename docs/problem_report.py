#!/usr/bin/env python3
"""
Problem report database for the TAA strategy library.

A SQLite database tracking every issue found during audits and fresh-clone
runs: what broke, why, how it was fixed, and whether the fix verified.
The DB lives at docs/problem_reports.db so the audit history travels
with the repo (data/ is gitignored).

Usage:
    python3 docs/problem_report.py add --title "..." --category cache \\
        --severity high --description "..." --found-in "fresh-clone iter 1"
    python3 docs/problem_report.py list --status open
    python3 docs/problem_report.py update 3 --status fixed --fix-commit abc123 \\
        --root-cause "..." --fix "..."
    python3 docs/problem_report.py show 3
    python3 docs/problem_report.py stats

Categories: import, cache, builder, strategy, data, dependency, runner, docs
Severities: critical, high, medium, low

Status lifecycle (each audit iteration logs issues even if not yet fixed):
    open           - logged, still being resolved
    fix_identified - fix known; code changes logged in the ticket, pending
                     incorporation into the codebase
    verified       - fix incorporated AND verified by a run; ticket closed
    wontfix        - no longer applies or deliberately not fixed; ticket closed

Rules: every issue found in an iteration gets a ticket with a status, even
if there is no time to fix it. Tickets stay open while being resolved. When
a fix is known, log the code changes in the ticket and move it to
fix_identified pending incorporation. Only verified fixes close tickets.
"""

import argparse
import os
import sqlite3
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(HERE, "problem_reports.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS problem_reports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    category TEXT NOT NULL,
    severity TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'open',
    found_in TEXT,
    description TEXT,
    root_cause TEXT,
    fix_description TEXT,
    fix_commit TEXT,
    verified_in TEXT,
    notes TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
"""


def _conn():
    c = sqlite3.connect(DB_PATH)
    c.row_factory = sqlite3.Row
    c.executescript(SCHEMA)
    return c


def _now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def cmd_add(a):
    c = _conn()
    now = _now()
    cur = c.execute(
        """INSERT INTO problem_reports
           (title, category, severity, status, found_in, description,
            root_cause, fix_description, fix_commit, verified_in, notes,
            created_at, updated_at)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (
            a.title,
            a.category,
            a.severity,
            a.status or "open",
            a.found_in,
            a.description,
            a.root_cause,
            a.fix,
            a.fix_commit,
            a.verified_in,
            a.notes,
            now,
            now,
        ),
    )
    c.commit()
    print(f"Added problem report #{cur.lastrowid}: {a.title}")
    c.close()


def cmd_list(a):
    c = _conn()
    q = "SELECT id, title, category, severity, status, found_in FROM problem_reports"
    clauses, params = [], []
    for field in ("status", "category", "severity"):
        v = getattr(a, field)
        if v:
            clauses.append(f"{field} = ?")
            params.append(v)
    if clauses:
        q += " WHERE " + " AND ".join(clauses)
    q += " ORDER BY id"
    rows = c.execute(q, params).fetchall()
    if not rows:
        print("No problem reports match.")
        return
    print(f"{'ID':>4}  {'SEV':<8} {'STATUS':<8} {'CAT':<10}  Title")
    print("-" * 80)
    for r in rows:
        print(f"{r['id']:>4}  {r['severity']:<8} {r['status']:<8} {r['category']:<10}  {r['title']}")
    print(f"\n{len(rows)} report(s)")
    c.close()


def cmd_show(a):
    c = _conn()
    r = c.execute("SELECT * FROM problem_reports WHERE id = ?", (a.id,)).fetchone()
    if not r:
        print(f"No report #{a.id}")
        return
    for k in r.keys():
        print(f"{k}: {r[k]}")
    c.close()


def cmd_update(a):
    c = _conn()
    fields = {
        "title": a.title,
        "category": a.category,
        "severity": a.severity,
        "status": a.status,
        "found_in": a.found_in,
        "description": a.description,
        "root_cause": a.root_cause,
        "fix_description": a.fix,
        "fix_commit": a.fix_commit,
        "verified_in": a.verified_in,
        "notes": a.notes,
    }
    sets = [f"{k} = ?" for k, v in fields.items() if v is not None]
    if not sets:
        print("Nothing to update.")
        return
    vals = [v for v in fields.values() if v is not None]
    sets.append("updated_at = ?")
    vals.append(_now())
    vals.append(a.id)
    cur = c.execute(f"UPDATE problem_reports SET {', '.join(sets)} WHERE id = ?", vals)
    c.commit()
    print(f"Updated #{a.id} ({cur.rowcount} row(s))" if cur.rowcount else f"No report #{a.id}")
    c.close()


def cmd_stats(_a):
    c = _conn()
    total = c.execute("SELECT COUNT(*) FROM problem_reports").fetchone()[0]
    print(f"Total reports: {total}")
    for label, col in (("By status", "status"), ("By severity", "severity"), ("By category", "category")):
        print(f"\n{label}:")
        for val, n in c.execute(f"SELECT {col}, COUNT(*) FROM problem_reports GROUP BY {col} ORDER BY COUNT(*) DESC"):
            print(f"  {val}: {n}")
    c.close()


def main():
    p = argparse.ArgumentParser(description="Problem report database CLI")
    sub = p.add_subparsers(dest="cmd", required=True)

    pa = sub.add_parser("add", help="File a new problem report")
    pa.add_argument("--title", required=True)
    pa.add_argument(
        "--category",
        required=True,
        choices=["import", "cache", "builder", "strategy", "data", "dependency", "runner", "docs"],
    )
    pa.add_argument("--severity", required=True, choices=["critical", "high", "medium", "low"])
    pa.add_argument("--status", default="open", choices=["open", "fix_identified", "verified", "wontfix"])
    pa.add_argument("--found-in", default=None)
    pa.add_argument("--description", default=None)
    pa.add_argument("--root-cause", default=None)
    pa.add_argument("--fix", default=None, help="fix description")
    pa.add_argument("--fix-commit", default=None)
    pa.add_argument("--verified-in", default=None)
    pa.add_argument("--notes", default=None)
    pa.set_defaults(func=cmd_add)

    pl = sub.add_parser("list", help="List reports")
    pl.add_argument("--status", default=None)
    pl.add_argument("--category", default=None)
    pl.add_argument("--severity", default=None)
    pl.set_defaults(func=cmd_list)

    ps = sub.add_parser("show", help="Show one report in full")
    ps.add_argument("id", type=int)
    ps.set_defaults(func=cmd_show)

    pu = sub.add_parser("update", help="Update a report")
    pu.add_argument("id", type=int)
    pu.add_argument("--title", default=None)
    pu.add_argument("--category", default=None)
    pu.add_argument("--severity", default=None)
    pu.add_argument("--status", default=None, choices=["open", "fix_identified", "verified", "wontfix"])
    pu.add_argument("--found-in", default=None)
    pu.add_argument("--description", default=None)
    pu.add_argument("--root-cause", default=None)
    pu.add_argument("--fix", default=None)
    pu.add_argument("--fix-commit", default=None)
    pu.add_argument("--verified-in", default=None)
    pu.add_argument("--notes", default=None)
    pu.set_defaults(func=cmd_update)

    pt = sub.add_parser("stats", help="Summary counts")
    pt.set_defaults(func=cmd_stats)

    a = p.parse_args()
    a.func(a)


if __name__ == "__main__":
    main()
