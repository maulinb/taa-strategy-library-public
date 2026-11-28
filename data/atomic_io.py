"""Tiny atomic writers for data/ builders (temp + os.replace under flock).

Mirrors data_loader.merge_into_csv / load_prices_with_fallback: write to
``{path}.tmp.{pid}``, then ``os.replace`` under an exclusive ``.lock`` flock
so concurrent builders never leave a partial CSV/parquet as the final name.

Locking note (Oct 16, 2026): ensure_cache() holds LOCK_EX on {path}.lock while
it spawns the builder as a subprocess. A blocking LOCK_EX here would then
deadlock against our own parent (the child waits forever for a lock the parent
holds while waiting for the child). So the lock is acquired non-blocking: if
it is already held, our caller is serializing this build and we proceed — the
temp+os.replace is atomic regardless.
"""

from __future__ import annotations

import errno
import fcntl
import os


def _lock_or_proceed(lock_path):
    """Return an open lock file handle, or None if the lock is already held.

    Non-blocking acquire: BlockingIOError means our caller (ensure_cache)
    already holds the exclusive lock, so we proceed without re-locking.
    """
    lock_fh = open(lock_path, "w")
    try:
        fcntl.flock(lock_fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return lock_fh
    except OSError as e:
        if e.errno in (errno.EACCES, errno.EAGAIN):
            lock_fh.close()
            return None
        lock_fh.close()
        raise


def _unlock(lock_fh):
    if lock_fh is not None:
        try:
            fcntl.flock(lock_fh, fcntl.LOCK_UN)
        finally:
            lock_fh.close()


def atomic_write_csv(df, out_path, **to_csv_kwargs):
    """Write *df* to *out_path* via pid-temp + os.replace under flock."""
    _atomic_write(df, out_path, "to_csv", to_csv_kwargs)


def atomic_write_parquet(df, out_path, **to_parquet_kwargs):
    """Write *df* to *out_path* via pid-temp + os.replace under flock."""
    _atomic_write(df, out_path, "to_parquet", to_parquet_kwargs)


def _atomic_write(df, out_path, method, kwargs):
    parent = os.path.dirname(out_path) or "."
    os.makedirs(parent, exist_ok=True)
    tmp = f"{out_path}.tmp.{os.getpid()}"
    lock_path = f"{out_path}.lock"
    lock_fh = _lock_or_proceed(lock_path)
    try:
        getattr(df, method)(tmp, **kwargs)
        os.replace(tmp, out_path)
    finally:
        _unlock(lock_fh)
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass


def atomic_write_preamble_csv(df, out_path, preamble, **to_csv_kwargs):
    """Write *preamble* then *df.to_csv* under flock (temp + os.replace).

    Used by builders that keep a comment header above the CSV body
    (e.g. data/pull_pcr.py).
    """
    parent = os.path.dirname(out_path) or "."
    os.makedirs(parent, exist_ok=True)
    tmp = f"{out_path}.tmp.{os.getpid()}"
    lock_path = f"{out_path}.lock"
    lock_fh = _lock_or_proceed(lock_path)
    try:
        with open(tmp, "w") as f:
            f.write(preamble)
            df.to_csv(f, **to_csv_kwargs)
        os.replace(tmp, out_path)
    finally:
        _unlock(lock_fh)
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass
