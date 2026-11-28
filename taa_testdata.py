"""Opt-in frozen test-data mode for fast, reproducible, offline runs.

Environment variables (all optional; default behaviour is unchanged):

  TAA_DATA_DIR=/path/to/snapshot
      A frozen snapshot built by ``tools/build_testdata.py``. On
      ``activate()`` every file in the snapshot is synced into the repo's
      ``data/`` (and ``data_cache/``) folders, so strategies and
      ``ensure_cache`` find their caches already present and never rebuild.
      Saved run reports (final_summary_report.*, equity_curves.*, ...) are
      NOT synced, so data/ always holds this run's fresh outputs.
  TAA_SYNC_REPORTS=1
      Also sync the snapshot's saved run reports (old behaviour).
  TAA_OFFLINE=1
      Block outbound network (non-loopback sockets raise OSError) and make
      ``ensure_cache`` fail fast instead of launching a builder. Defaults to
      ON when TAA_DATA_DIR is set; set TAA_OFFLINE=0 to allow network.

Called once from ``run_all_strategies.main()``. Strategy files are untouched.
"""

import filecmp
import os

os.environ.setdefault("TAA_OFFLINE", "1")  # bundled data only; set TAA_OFFLINE=0 to allow network
import shutil
import socket

HERE = os.path.dirname(os.path.abspath(__file__))
# Snapshot subfolder -> repo folder
TARGETS = {"data": "data", "data_cache": "data_cache"}
_ACTIVE = False
# Run OUTPUTS saved in the snapshot (baseline copies). Syncing them into
# data/ at start-up overwrote the previous run's fresh report, so a
# validation that compared data/ to the baseline compared the baseline
# with itself (Oct 16, 2026). Skipped unless TAA_SYNC_REPORTS=1.
REPORT_PREFIXES = (
    "final_summary_report",
    "equity_curves.",
    "all_strategies_omitted",
    "data_report",
    "data_freshness_report",
    "fmp_filled_tickers",
)
REPORT_FILES = ("dashboard.html",)


# Repo-owned, git-tracked metadata that the snapshot happens to carry an
# older copy of. Syncing it overwrote the tracked file and left every
# snapshot worktree dirty (FX-TESTDATA-SYNC-01). Runs never read it.
REPO_OWNED_FILES = ("required_tickers.csv",)


def is_report(fn):
    return fn.startswith(REPORT_PREFIXES) or fn in REPORT_FILES


def data_dir():
    return os.environ.get("TAA_DATA_DIR") or None


def offline():
    v = os.environ.get("TAA_OFFLINE")
    if v is None:
        return data_dir() is not None
    return v.strip().lower() in ("1", "true", "yes", "on")


def sync_snapshot(snap, repo=HERE, verbose=True):
    """Copy snapshot files into the repo data folders when missing or different."""
    if not os.path.isdir(snap):
        raise FileNotFoundError(f"TAA_DATA_DIR={snap!r} is not a directory")
    copied = same = skipped = 0
    sync_reports = os.environ.get("TAA_SYNC_REPORTS", "").strip() == "1"
    for sub, dest_sub in TARGETS.items():
        src_root = os.path.join(snap, sub)
        if not os.path.isdir(src_root):
            continue
        for dp, _dn, fns in os.walk(src_root):
            rel = os.path.relpath(dp, src_root)
            out = os.path.normpath(os.path.join(repo, dest_sub, rel))
            os.makedirs(out, exist_ok=True)
            for fn in fns:
                if (not sync_reports and is_report(fn)) or fn in REPO_OWNED_FILES:
                    skipped += 1
                    continue
                s, d = os.path.join(dp, fn), os.path.join(out, fn)
                if os.path.exists(d) and filecmp.cmp(s, d, shallow=False):
                    same += 1
                    continue
                shutil.copy2(s, d)
                copied += 1
    if verbose:
        print(
            f"[testdata] synced snapshot {snap}: {copied} copied, "
            f"{same} already identical, {skipped} run reports left alone",
            flush=True,
        )
    return copied, same


def _block_network():
    real_connect = socket.socket.connect
    real_cx = socket.create_connection

    def _is_local(addr):
        host = addr[0] if isinstance(addr, tuple) else addr
        return isinstance(host, str) and (
            host in ("localhost", "::1") or host.startswith("127.") or host.startswith("/")
        )

    def connect(self, addr):
        if self.family == getattr(socket, "AF_UNIX", None) or _is_local(addr):
            return real_connect(self, addr)
        raise OSError(f"[testdata] network blocked (TAA_OFFLINE=1): {addr}")

    def create_connection(addr, *a, **k):
        if _is_local(addr):
            return real_cx(addr, *a, **k)
        raise OSError(f"[testdata] network blocked (TAA_OFFLINE=1): {addr}")

    socket.socket.connect = connect
    socket.create_connection = create_connection


def activate():
    """Apply TAA_DATA_DIR / TAA_OFFLINE. No-op when neither is set."""
    global _ACTIVE
    if _ACTIVE:
        return
    snap = data_dir()
    if snap:
        sync_snapshot(snap)
    if offline():
        _block_network()
        print("[testdata] offline mode: outbound network blocked, cache builders disabled", flush=True)
    _ACTIVE = True
