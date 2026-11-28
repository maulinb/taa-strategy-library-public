#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Run EVERYTHING in Maulin's framework in one file:
  - every strategy_*.py (every MODE_REGISTRY mode + standalone Algo subclasses)
    (incl. batches pushed Oct 2026: condvol/downsidevol, prepeak, ebp — discovered via registry_for_class())
  - every lazy portfolio in portfolios.py (via LazyPortfolioAlgo)
  - SPY buy & hold benchmark
on ONE shared price download.

Per strategy it draws the standard dashboard (utils_plotting) and records
the full summary row. Output: ./data/final_summary_report.csv
(masterRun25-style columns) + per-strategy plots in ./plots/.

Failures are NEVER silently skipped (Oct 15, 2026): every omission is
classified as legitimate (e.g. helper module with no Algo subclass,
SKIP_LAZY=1 opt-out) or unexpected (import/run/construction crash,
missing data). Unexpected omissions fail the run with a non-zero exit.
Pass --no-plots (or set SKIP_PLOTS=1) to skip dashboard PNGs; plots are on by default.
"""

import os

os.environ["MPLBACKEND"] = "Agg"
# Perf (OLPS/mlrank timeouts): single-threaded BLAS by default. Strategies
# do many small matmuls per day; multithreaded BLAS on a busy box was ~11x
# slower (olps_meta expert-mixture step 15 ms -> 1.3 ms). Must be set before
# numpy is imported. Override with TAA_BLAS_THREADS=N.
for _v in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, os.environ.get("TAA_BLAS_THREADS", "1"))
# FMP API key: read from the FMP_API_KEY environment variable (never hardcoded).
# Set it before running strategies that need FMP data, e.g.:
#   export FMP_API_KEY=your_key
# Without it, FMP-dependent builders fail loudly (see README "API keys").
import warnings

warnings.filterwarnings("ignore")

import gc
import glob
import hashlib
import importlib
import inspect
import json
import logging
import pickle
import re
import shutil
import sys
import types
from datetime import datetime, timedelta

import numpy as np
import pandas as pd

# lp_algo.py imports dash at module top for an unused dashboard helper;
# stub it so the backtest engine imports without the heavy dash dependency.
_dash_stub = types.ModuleType("dash")
_dash_stub.dcc = types.SimpleNamespace()
_dash_stub.html = types.SimpleNamespace()
_dash_stub.dash_table = types.SimpleNamespace()
_dash_dep = types.ModuleType("dash.dependencies")
_dash_dep.Input = object
_dash_dep.Output = object
sys.modules.setdefault("dash", _dash_stub)
sys.modules.setdefault("dash.dependencies", _dash_dep)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


from algo import Algo
from data.ensure_cache import BUILDERS, ensure_cache
from data_loader import load_fred_with_fallback, load_prices_with_fallback
from universe8 import LAA, get_all_known_tickers
from utils_plotting import compute_stats as _compute_stats
from utils_plotting import plot_standard_dashboard as _plot_dashboard

HERE = os.path.dirname(os.path.abspath(__file__))

# Build every registered cache up front, one future per BUILDER (#21).
# 9 builders write multiple caches each (e.g. pull_13f.py -> 2 files);
# submitting per-cache lets two threads launch the same builder concurrently,
# interleaving writes to the same files. Deduplicating by builder script
# eliminates the race. Already-built caches are a no-op (existence check
# inside ensure_cache). Manual-only caches (no builder) are NOT included;
# they are handled by documented fallbacks or committed files.
import concurrent.futures as _cf

log = logging.getLogger("run_all_strategies")

# Per-file audit columns for final_summary_report (QF-08, :799 follow-up).
_WARN_COUNT = [0]
_WARN_BY_FILE = {}
_MISSING_BY_FILE = {}


class _WarningCounter(logging.Handler):
    """Counts WARNING+ records so each strategy file's count lands in the CSV."""

    def emit(self, record):
        if record.levelno >= logging.WARNING:
            _WARN_COUNT[0] += 1


def _build_all_caches():
    """Build every registered cache up front, one future per BUILDER (#21).

    9 builders write multiple caches each (e.g. pull_13f.py -> 2 files);
    submitting per-cache lets two threads launch the same builder concurrently,
    interleaving writes to the same files. Deduplicating by builder script
    eliminates the race. Already-built caches are a no-op (existence check
    inside ensure_cache). Manual-only caches (no builder) are NOT included;
    they are handled by documented fallbacks or committed files.

    Called at the top of main(), NOT at module import time (#69): importing
    this module for its helpers (registry_for_class, etc.) must have no
    network/file side effects.
    """
    # Only prebuild caches some runnable code references (Oct 16, 2026).
    # Caches used only by quarantined strategies in research/sandbox/
    # (today the NAAIM and Piotroski F-score caches) are not part of the
    # suite; a Wayback 429 or a sandboxed import in their builders killed
    # full runs. They still build on demand via ensure_cache().
    # NB: don't write cache file names in this comment (the scan below
    # would count this file as a consumer).
    _active = _active_cache_names(BUILDERS)
    _seen_builders = {}
    for _name in sorted(BUILDERS):
        if _name in _active:
            _seen_builders.setdefault(BUILDERS[_name], _name)
    _skipped = sorted(n for n in set(BUILDERS) - _active if BUILDERS[n] not in _seen_builders)
    if _skipped:
        print(
            f"[prebuild] skipping {len(_skipped)} caches with no runnable consumer "
            f"(quarantined/unused; built on demand): {_skipped}",
            flush=True,
        )

    def _ensure_one(name):
        ensure_cache(name)
        return name

    with _cf.ThreadPoolExecutor(max_workers=4) as _ex:
        _futures = {_ex.submit(_ensure_one, n): n for n in _seen_builders.values()}
        _total = len(_futures)
        for _i, _f in enumerate(_cf.as_completed(_futures), 1):
            _built = _collect_prebuild_result(_f, _futures[_f])
            # Progress heartbeat (Oct 17, 2026): cache builds run in parallel
            # and take minutes each; show completion order as they finish.
            print(f"[prebuild] cache {_i}/{_total} ready: {_built}", flush=True)


def _collect_prebuild_result(future, name):
    """Collect one prebuild future, tolerating externally-healed caches.

    If the builder raised but the cache file now exists and is non-empty
    (e.g. it was rebuilt manually while the prebuild was running), print a
    loud warning and treat the cache as ready instead of killing the run.
    Otherwise re-raise the original error: a genuinely missing cache must
    fail loudly, never silently skip (standing rule).

    Fixed Oct 18, 2026 (issue #67): pull_brodt_factors.py crashed early in
    prebuild (missing openpyxl); the stale exception sat in its future and
    killed the full run at collection time even though the cache had been
    rebuilt and was valid.
    """
    try:
        return future.result()
    except Exception as exc:
        path = os.path.join(HERE, "data", name)
        if os.path.exists(path) and os.path.getsize(path) > 0:
            print(
                f"[prebuild] WARNING: builder for {name} failed ({exc}), "
                f"but {path} now exists (healed externally) — continuing",
                flush=True,
            )
            return name
        raise


def _active_cache_names(builders):
    """Cache names referenced by any .py outside research/ (strategies,
    shared modules, taa_common, other data/ builders), excluding the
    registry itself and the cache's own builder. Text match on the file
    name; a cache this misses is still built lazily by ensure_cache()."""
    texts = {}
    for _fp in glob.glob(os.path.join(HERE, "**", "*.py"), recursive=True):
        _rel = os.path.relpath(_fp, HERE).replace(os.sep, "/")
        if _rel.split("/")[0] in ("research", ".git", ".venv", "venv", "tests"):
            continue
        if _rel in ("data/ensure_cache.py", "data/build_all.py"):
            continue
        try:
            with open(_fp, encoding="utf-8", errors="ignore") as _fh:
                texts[_rel] = _fh.read()
        except OSError:
            continue
    active = set()
    for _name, _script in builders.items():
        _own = "data/" + os.path.basename(_script)
        if any(_name in _t for _r, _t in texts.items() if _r != _own):
            active.add(_name)
    return active


def load_stress_throttle_map():
    """Per-strategy stress-throttle lock-in (Oct 10, 2026 full-library test).

    Reads data/stress_throttle_map.csv -> {label: throttle_factor}.
    Decision rule is documented in the CSV header. Labels absent from the
    map (new strategies, lazy portfolios) default to 1.0 (throttle off).
    """
    m = {}
    p = os.path.join(HERE, "data", "stress_throttle_map.csv")
    try:
        import csv as _csv

        with open(p) as f:
            for row in _csv.DictReader((ln for ln in f if not ln.lstrip().startswith("#"))):
                try:
                    m[row["label"].strip()] = float(row["throttle"])
                except (KeyError, ValueError):
                    continue
    except FileNotFoundError:
        pass
    return m


SKIP_PLOTS = os.environ.get("SKIP_PLOTS", "0") == "1"
# STRESS_TEST=1: for each strategy, also record a stress-throttled (0.5)
# derivative version labeled "<label> [stress]". Uses stress_overlay.
STRESS_TEST = os.environ.get("STRESS_TEST", "0") == "1"

TICKER_RE = re.compile(r"^\^?[A-Z][A-Z0-9.\-^=/]{0,12}$")
SKIP_ATTRS = {"__dict__", "__weakref__", "__doc__", "__module__"}
# Oct 15, 2026 (systemic discovery fix): instance attributes that hold
# labels / names / metric strings, never holdings. gem4's label="GEM" was
# downloaded as the Goldman EM ETF (2015-09) and truncated its history.
LABEL_ATTRS = {
    "label",
    "name",
    "title",
    "mode",
    "mode_name",
    "description",
    "desc",
    "freq",
    "rebalance",
    "rebal",
    "metric",
    "kind",
    "method",
    "paper",
    "source",
    "note",
    "notes",
    "display_name",
    "short_name",
    "strategy_name",
    "benchmark_label",
}

# ──────────────────────────────────────────────────────────────────────────────
# masterRun25-style tracking + helpers
# ──────────────────────────────────────────────────────────────────────────────
_WEIGHTS_BY_EQUITY = {}
_EQUITY_BY_STRAT = {}


def _equity_fingerprint(equity):
    e = pd.Series(equity).dropna()
    if len(e) == 0:
        return None
    return (str(e.index[0]), str(e.index[-1]), len(e), round(float(e.iloc[-1] / e.iloc[0]), 8))


def plot_standard_dashboard(equity, benchmark, port_rets, weights, title=None, **kwargs):
    # same trim as record(): never plot pre-data periods
    try:
        _eq, _w = trim_to_first_position(equity, weights)
        if len(_eq) >= 2:
            equity, weights = _eq, _w
            port_rets = pd.Series(port_rets).reindex(_eq.index)
    except Exception as _e:
        log.warning("trim_to_first_position failed for %s: %s: %s", title, type(_e).__name__, _e)
    if SKIP_PLOTS:
        # still track weights for the composition column
        try:
            fp = _equity_fingerprint(equity)
            if fp is not None and weights is not None:
                # key by (title, fp): two strategies can share an equity
                # fingerprint; the label disambiguates (#68)
                _WEIGHTS_BY_EQUITY[(title, fp) if title else fp] = weights
        except Exception as _e:
            log.warning("weights tracking failed for %s: %s: %s", title, type(_e).__name__, _e)
        return None
    try:
        fp = _equity_fingerprint(equity)
        if fp is not None and weights is not None:
            _WEIGHTS_BY_EQUITY[(title, fp) if title else fp] = weights
    except Exception as _e:
        log.warning("weights tracking failed for %s: %s: %s", title, type(_e).__name__, _e)
    # Lazy (FX-LAZYIMPORT-01): matplotlib is only loaded when plotting, so
    # SKIP_PLOTS runs never import it. MPLBACKEND=Agg (set at the top of this
    # module) already covers strategies that import pyplot themselves.
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    try:
        return _plot_dashboard(equity, benchmark, port_rets, weights, title, **kwargs)
    except Exception as e:
        # Plot failures (e.g. matplotlib font raster overflow) must not
        # skip the strategy — results are what matter, plots are optional.
        print(f"  plot failed for {title}: {type(e).__name__}: {str(e)[:80]}", flush=True)
        return None
    finally:
        plt.close("all")  # utils_plotting never closes its figures;
        import gc  # without this the run OOMs after ~75 dashboards

        gc.collect()


def compute_stats(equity, strat_name=None):
    stats = _compute_stats(equity)
    try:
        fp = _equity_fingerprint(equity)
        stats["_fp"] = fp
        if strat_name:
            _EQUITY_BY_STRAT[strat_name] = pd.Series(equity).dropna()
    except Exception as _e:
        log.warning("compute_stats fingerprint failed for %s: %s: %s", strat_name, type(_e).__name__, _e)
    return stats


def _portfolio_returns(B, X, chunk_rows=1024):
    """(B.shift(1) * (X - 1)).sum(axis=1).dropna(), computed in row chunks.

    MEM-05 (Oct 17, 2026): the one-shot expression materialises the
    union-aligned copies of B and X plus three full-size temporaries (shift,
    X-1, product); for the ~3,000-column PIT stock pickers that is ~1 GB of
    transient RAM per mode. Same alignment (column union; a column missing
    on one side is NaN -> contributes 0 via the skipna sum; an all-NaN row
    sums to 0.0), same per-row reduction layout as pandas' nansum, evaluated
    chunk by chunk. Falls back to the plain expression for small or unusual
    frames.
    """
    simple = (
        not (isinstance(B, pd.DataFrame) and isinstance(X, pd.DataFrame))
        or not B.index.equals(X.index)
        or B.columns.has_duplicates
        or X.columns.has_duplicates
        or len(B) * max(len(B.columns), 1) < 2_000_000
        # float64 only: pandas evaluates float32 frames in float32, so an
        # upcast here would change results (seen: CommDualMom, ~1e-6)
        or not all(t == np.float64 for t in list(B.dtypes) + list(X.dtypes))
    )
    if simple:
        return (B.shift(1) * (X - 1)).sum(axis=1).dropna()
    cols = B.columns if B.columns.equals(X.columns) else B.columns.union(X.columns)
    Bv = B if B.columns.equals(cols) else B.reindex(columns=cols)
    Xv = X if X.columns.equals(cols) else X.reindex(columns=cols)
    bt = Bv.to_numpy(dtype="float64").T  # (ncols, nrows), like pandas' block
    xt = Xv.to_numpy(dtype="float64").T
    n = bt.shape[1]
    out = np.empty(n, dtype="float64")
    for i in range(0, n, chunk_rows):
        j = min(i + chunk_rows, n)
        prod = np.empty((bt.shape[0], j - i), dtype="float64")
        if i == 0:
            prod[:, 0] = np.nan  # shift(1): first row has no prior weight
            np.multiply(bt[:, 0 : j - 1], xt[:, 1:j] - 1, out=prod[:, 1:])
        else:
            np.multiply(bt[:, i - 1 : j - 1], xt[:, i:j] - 1, out=prod)
        np.putmask(prod, np.isnan(prod), 0.0)
        out[i:j] = np.ascontiguousarray(prod.T).sum(axis=1)
    return pd.Series(out, index=B.index).dropna()


def _append_missing_relatives(X, B, prices):
    """#106 fix (Oct 31, 2026): append price RELATIVES for B columns X lacks.

    The stress throttle may add a synthetic safe-leg column (e.g. BIL) to
    B that the strategy's X does not carry. X holds price relatives
    (~1.0) everywhere else, so the appended series must be relatives too
    (pct_change + 1, ffilled, first row 1.0) — never raw prices. The
    original #106 code concatenated raw prices (~80 for BIL), and the
    return formula (B.shift(1) * (X - 1)) then read ~79 as a ~7900%
    daily return on the cash weight: equitymf_70_30 printed CAGR=inf
    as OK in the Oct 30 run (first explosive day 2021-01-04, +552.8%).
    Columns absent from prices are left out (they contribute 0% via the
    skipna sum, the pre-#106 behavior) rather than crashing the mode.
    """
    missing = [c for c in B.columns if c not in X.columns]
    if not missing:
        return X
    add = prices.reindex(X.index)[[c for c in missing if c in prices.columns]]
    if add.empty:
        return X
    rel = add.ffill().pct_change().add(1.0).fillna(1.0)
    return pd.concat([X, rel], axis=1)


def _check_returns_sane(label, rets):
    """Fail loudly on a corrupted return series (Oct 31, 2026).

    A non-finite return or an absurd single-day move (|ret| > 5.0, i.e.
    +500% in one day — far beyond any plausible portfolio day, and below
    the smallest explosive day of the Oct 30 #106 bug) must never be
    recorded as an OK row. Raises ValueError naming the label and the
    offending observation; the runner records it as a failure, not a
    result.
    """
    r = pd.Series(rets).dropna()
    if not np.isfinite(r).all():
        bad = r[~np.isfinite(r)]
        raise ValueError(f"non-finite returns for {label} (first {bad.index[0]}: {bad.iloc[0]})")
    if len(r) and float(r.abs().max()) > 5.0:
        i = r.abs().idxmax()
        raise ValueError(f"absurd daily return for {label} ({i}: {r.loc[i]:.4f}); refusing to record")


def monthly_risk_stats(equity):
    if equity is None or len(equity) < 2:
        return np.nan, np.nan
    eq = pd.Series(equity).dropna()
    m = eq.resample("ME").last().dropna()
    if len(m) < 2:
        return np.nan, np.nan
    max_dd_m = (m / m.cummax() - 1).min()
    worst_month = m.pct_change().min()
    return max_dd_m, worst_month


def current_composition(weights, min_weight=0.005):
    if weights is None or len(weights) == 0:
        return ""
    w = weights.iloc[-1] if isinstance(weights, pd.DataFrame) else weights
    w = w[w.abs() >= min_weight].sort_values(ascending=False)
    if w.empty:
        return "100% cash/none"
    return ", ".join(f"{t} {v * 100:.1f}%" for t, v in w.items())


def compute_ytd_and_1yr(equity):
    if equity is None or len(equity) < 2:
        return np.nan, np.nan
    end_date = equity.index[-1]
    ytd_start = datetime(end_date.year, 1, 1)
    idx = equity.index[equity.index >= ytd_start]
    ytd = equity.loc[end_date] / equity.loc[idx[0]] - 1 if len(idx) else np.nan
    one_year_ago = end_date - timedelta(days=365)
    idx2 = equity.index[equity.index >= one_year_ago]
    one_year = equity.loc[end_date] / equity.loc[idx2[0]] - 1 if len(idx2) else np.nan
    return ytd, one_year


def trim_to_first_position(equity, weights):
    """Drop leading periods before the strategy first holds a position.

    Strategies often zero-fill weights (or returns) for warmup/insufficient-
    data periods, which renders as a flat line at 1.0 from the first price
    date. This trims the curve (and the weights frame) to the first date
    with a non-zero position so plots and stats never cover pre-data
    periods. Falls back to trimming a leading zero-return stretch when no
    weights frame is available. Same method is applied to every strategy
    and every plot.
    """
    eq = pd.Series(equity).dropna()
    trimmed = False
    if weights is not None and len(eq):
        try:
            # MEM-05: reduce to one row-sum Series before aligning, instead
            # of materialising reindex() + abs() copies of a wide weights
            # frame (2 x ~300 MB for the 3,000-column PIT stock pickers).
            # Same per-row sums; rows absent from weights give NaN -> False,
            # exactly as the all-NaN reindexed rows summed to 0 -> False.
            held = weights.abs().sum(axis=1).reindex(eq.index) > 1e-12
            if held.any():
                first = held.idxmax()
                eq = eq.loc[first:]
                if isinstance(weights, pd.DataFrame):
                    weights = weights.loc[first:]
                trimmed = True
        except Exception:
            pass
    if not trimmed and len(eq) > 1:
        try:
            moved = eq.pct_change().abs() > 1e-10
            if moved.any():
                eq = eq.loc[moved.idxmax() :]
        except Exception:
            pass
    return eq, weights


# ──────────────────────────────────────────────────────────────────────────────
# dynamic discovery (unchanged)
# ──────────────────────────────────────────────────────────────────────────────
def tickers_from_source(cls):
    """Tickers DEFINED in the strategy's module (Oct 15, 2026 systemic fix).

    Previously every quoted uppercase string in the class/module source was
    taken as a ticker, so labels, metric names, prints and docstrings
    ("GEM", "CAGR", ...) became real Yahoo series and truncated the common
    period. Now this reuses tools/collect_tickers.collect_file (AST): ticker
    assignments (*_TICKERS / UNIVERSE / ASSETS / RISK_ON / SAFE / CANARY ...),
    "tickers" dict entries (MODE_REGISTRY), required_tickers() returns and
    load_prices_with_fallback literals -- the same set written to
    data/required_tickers.csv, so runner and preflight agree.
    """
    try:
        path = inspect.getsourcefile(inspect.getmodule(cls) or cls)
    except (OSError, TypeError):
        path = None
    if not path:
        return set()
    return _collect_tickers_mod().source_tickers(path)


_CT_MOD = None


def _collect_tickers_mod():
    global _CT_MOD
    if _CT_MOD is None:
        import importlib.util

        _p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools", "collect_tickers.py")
        spec = importlib.util.spec_from_file_location("_collect_tickers", _p)
        _CT_MOD = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(_CT_MOD)
    return _CT_MOD


def tickers_from_source_legacy(cls):
    """Pre-Oct-15 regex discovery; kept only for TAA_DISCOVERY_DUMP diffs."""
    sources = []
    for f in (lambda: inspect.getsource(cls), lambda: inspect.getsource(inspect.getmodule(cls))):
        try:
            sources.append(f())
        except (OSError, TypeError):
            pass
    out = set()
    for src in sources:
        out |= set(re.findall(r'["\'](\^?[A-Z][A-Z0-9.\-^=/]{0,12})["\']', src))
    return out


def find_tickers(obj, _seen=None, _depth=0, _legacy=False):
    if _seen is None:
        _seen = set()
    if _depth > 5 or id(obj) in _seen:
        return set()
    _seen.add(id(obj))
    out = set()
    if isinstance(obj, str):
        if TICKER_RE.match(obj):
            out.add(obj)
        return out
    if isinstance(obj, dict):
        for k, v in obj.items():
            out |= find_tickers(k, _seen, _depth + 1, _legacy)
            out |= find_tickers(v, _seen, _depth + 1, _legacy)
        return out
    if isinstance(obj, (list, tuple, set, frozenset)):
        for v in obj:
            out |= find_tickers(v, _seen, _depth + 1, _legacy)
        return out
    if isinstance(obj, (int, float, bool, type(None))):
        return out
    if isinstance(obj, types.ModuleType) or inspect.isfunction(obj) or inspect.isclass(obj):
        return out
    try:
        d = vars(obj)
    except TypeError:
        return out
    for k, v in d.items():
        if k in SKIP_ATTRS or k.startswith("__"):
            continue
        if not _legacy and k.lstrip("_").lower() in LABEL_ATTRS:
            continue
        out |= find_tickers(v, _seen, _depth + 1, _legacy)
    return out


def registry_for_class(mod, cls):
    """Match a MODE_REGISTRY dict to a class.

    Primary: the registry name appears in from_registry's source (precise for
    multi-registry modules). Fallback: probe from_registry against the
    registry's keys — from_registry is a pure constructor (the runner calls it
    during planning anyway), so probing adds no new risk. For mode->class
    registries, require the values to reference cls exactly.
    """
    if not hasattr(cls, "from_registry"):
        return None
    try:
        src = inspect.getsource(cls.from_registry)
    except (OSError, TypeError):
        src = ""
    regs = [
        (n, getattr(mod, n))
        for n in dir(mod)
        if "REGISTRY" in n and isinstance(getattr(mod, n), dict) and getattr(mod, n)
    ]
    for name, reg in regs:
        if name in src:
            return name, reg
    probe_failures = []
    for name, reg in regs:
        vals = list(reg.values())
        if vals and all(inspect.isclass(v) for v in vals):
            if cls in vals:
                return name, reg
            continue
        try:
            cls.from_registry(next(iter(reg)))
            return name, reg
        except Exception as _e:
            # Per-registry probe miss is common for multi-registry modules;
            # keep at debug. One warning below if nothing matched.
            log.debug(
                "registry %s skipped for %s: from_registry failed: %s: %s",
                name,
                getattr(cls, "__name__", cls),
                type(_e).__name__,
                _e,
            )
            probe_failures.append(name)
            continue
    if probe_failures:
        log.warning(
            "no registry matched for %s after probing %s",
            getattr(cls, "__name__", cls),
            ",".join(probe_failures),
        )
    return None


def _write_run_provenance(path, **fields):
    """Record run provenance for the dashboard (data/run_provenance.json).

    States whether data was rebuilt/refreshed and caches rebuilt for the run
    that produced final_summary_report.csv. Best-effort: never breaks the run.
    """
    import json as _json

    try:
        prev = {}
        if os.path.exists(path):
            with open(path) as _f:
                prev = _json.load(_f)
        prev.update(fields)
        with open(path, "w") as _f:
            _json.dump(prev, _f, indent=2)
    except Exception as _e:
        print(f"(provenance write skipped: {_e})", flush=True)


def main():
    global SKIP_PLOTS  # set by --no-plots (FX-NOPLOTS-FLAG-01)
    import argparse

    # QF-08: one logging config for the library (was Python's last-resort
    # handler only), plus a counter feeding the Warnings_Logged column.
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    logging.getLogger().addHandler(_WarningCounter())
    parser = argparse.ArgumentParser(description="Run TAA strategy library")
    parser.add_argument(
        "--strategy",
        metavar="NAME",
        help="Run only one strategy (e.g., --strategy strategy_gem4). Builds only the caches that strategy needs.",
    )
    parser.add_argument("--rebuild-site", action="store_true", help="Rebuild website data files after the run.")
    parser.add_argument(
        "--skip-preflight",
        action="store_true",
        help="Skip the pre-run ticker check (also "
        "TAA_SKIP_PREFLIGHT=1). It is ON by default for "
        "full runs; single-strategy runs enable it with "
        "TAA_PREFLIGHT=1 or strict mode.",
    )
    parser.add_argument(
        "--refresh-data",
        action="store_true",
        help="Refresh stale tickers (Yahoo, FMP fallback) and "
        "caches, rebuild the static test snapshot, then "
        "exit without running strategies.",
    )
    parser.add_argument(
        "--stale-days",
        type=int,
        default=None,
        help="Trading days behind before a ticker/cache is stale (default 1; also TAA_STALE_DAYS).",
    )
    parser.add_argument(
        "--rebuild-stale-caches",
        action="store_true",
        help="Rebuild stale market-data parquets with their "
        "ensure_cache builder (old file restored on "
        "failure). Default: flag only.",
    )
    parser.add_argument(
        "--snapshot", default="/workspace/testdata_snapshot", help="Snapshot folder rebuilt by --refresh-data."
    )
    parser.add_argument(
        "--speed-run",
        "--no-taxes",
        dest="speed_run",
        action="store_true",
        help="Speed run: skip the tax-lot stats step (sets TAA_SKIP_TAX_STATS=1); Tax_* columns are blank. "
        "Default (flag off) is the full non-speed run with taxes.",
    )
    parser.add_argument(
        "--no-plots",
        dest="no_plots",
        action="store_true",
        help="Skip the dashboard PNGs (same as env SKIP_PLOTS=1); results, summary "
        "columns and equity curves are unchanged. Default (flag off): plots are drawn "
        "unless SKIP_PLOTS=1 is set.",
    )
    parser.add_argument(
        "--resume",
        action="store_true",
        help="Resume an interrupted run: skip plan entries already completed "
        "in data/checkpoint{suffix}/, after verifying the code and data "
        "vintage match the checkpoint. Aborts loudly on any mismatch — "
        "a fresh complete run is always the fallback.",
    )
    parser.add_argument(
        "--resume-allow-code-change",
        action="store_true",
        help="With --resume: tolerate a git_commit mismatch between the "
        "checkpoint and the current code (useful for debugging or when the "
        "change is known to be result-neutral, e.g. speed-only). The "
        "data vintage, plan hash, and speed-run checks still apply. Prints "
        "a loud warning naming the old and new commits.",
    )
    args = parser.parse_args()
    if args.speed_run:
        os.environ["TAA_SKIP_TAX_STATS"] = "1"
    if args.no_plots:
        # FX-NOPLOTS-FLAG-01: the module-level SKIP_PLOTS was read from the
        # env at import time; update it (and the env, for anything that
        # re-reads it) before any strategy runs.
        SKIP_PLOTS = True
        os.environ["SKIP_PLOTS"] = "1"
    if args.stale_days is not None:
        os.environ["TAA_STALE_DAYS"] = str(args.stale_days)

    # Opt-in frozen test data / offline mode (TAA_DATA_DIR, TAA_OFFLINE).
    import taa_testdata

    taa_testdata.activate()
    # Data freshness (Oct 15, 2026): tools/data_freshness.py
    sys.path.insert(0, os.path.join(HERE, "tools"))
    import data_freshness

    if args.refresh_data:
        os.chdir(HERE)
        sys.exit(data_freshness.refresh_data(rebuild_caches=args.rebuild_stale_caches, snapshot=args.snapshot))

    # Single-strategy mode: build only the caches this strategy needs
    _strategy_filter = None
    if args.strategy:
        _strategy_filter = args.strategy
        # Don't build all caches upfront; let ensure_cache build on demand
        print(f"Single-strategy mode: {_strategy_filter}", flush=True)
    else:
        _build_all_caches()  # up-front cache build (#69: no longer at import time)
    files = sorted(glob.glob(os.path.join(HERE, "strategy_*.py")))
    # --strategy NAME: run only one strategy file.
    # Retired Pragmatic AA filenames stay resolvable: both engines now
    # live in strategy_vojtkopaa.py as modes (§4.1). The output suffix
    # keeps the name that was requested.
    _STRATEGY_ALIASES = {
        "strategy_pragmaticaa": "strategy_vojtkopaa",
        "strategy_pragmatic_aa": "strategy_vojtkopaa",
    }
    if _strategy_filter:
        _requested = _strategy_filter[:-3] if _strategy_filter.endswith(".py") else _strategy_filter
        _resolved = _STRATEGY_ALIASES.get(_requested, _requested)
        if _resolved != _requested:
            print(f"Strategy alias: {_requested} -> {_resolved}", flush=True)
        _target = os.path.join(HERE, os.path.basename(_resolved) + ".py")
        files = [f for f in files if f == _target]
        if not files:
            print(f"ERROR: Strategy not found: {_strategy_filter}", flush=True)
            sys.exit(1)
        print(f"Running single strategy: {os.path.basename(_target)}", flush=True)
        # Use strategy-specific suffix so single runs don't overwrite full-run summaries
        _sname = _requested
        _shard_suffix = f".{_sname}"
        print(f"Output suffix: {_shard_suffix}", flush=True)
    # SHARD=i/n (env): run only the i-th slice of files (1-indexed).
    # Lets low-memory machines run the library in pieces; outputs get
    # a shard suffix and can be merged afterwards.
    _shard = os.environ.get("SHARD", "")
    # Don't reset if --strategy already set a suffix
    if not _strategy_filter:
        _shard_suffix = ""
    if _shard:
        try:
            _i, _n = (int(x) for x in _shard.split("/"))
            _chunk = (len(files) + _n - 1) // _n
            files = files[(_i - 1) * _chunk : _i * _chunk]
            _shard_suffix = f".shard{_i}"
            print(f"SHARD {_i}/{_n}: {len(files)} files", flush=True)
        except Exception as e:
            print(f"Ignoring bad SHARD={_shard!r}: {e}", flush=True)
    # FILE_FILTER (env): comma-separated basenames (e.g. "strategy_a.py,strategy_b.py")
    # to run only those files. Used for targeted re-runs; outputs get a ".filtered" suffix.
    # FILE_SUFFIX (env): override the output suffix (default ".filtered").
    _ff = os.environ.get("FILE_FILTER", "")
    if _ff:
        _want = {w.strip() for w in _ff.split(",") if w.strip()}
        files = [f for f in files if os.path.basename(f) in _want]
        _shard_suffix = os.environ.get("FILE_SUFFIX", ".filtered")
        print(f"FILE_FILTER: {len(files)} files", flush=True)
    print(f"Found {len(files)} strategy files", flush=True)
    if not files:
        # A typo'd SHARD (e.g. 9/4) or FILE_FILTER with no matches would
        # otherwise produce an empty "successful" run. Fail loudly. (#40)
        print("!!! No strategy files selected (check SHARD / FILE_FILTER).", flush=True)
        sys.exit(1)

    plan = []  # (file, label, algo_obj, cls, tickers_str)
    omitted = []  # (label, reason, kind) where kind is "legit" or "unexpected"

    def _omit(label, reason, legit=False):
        """Record an omission. legit=True only for intentional skips
        (helper modules, explicit env opt-outs, derivative records).
        Everything else is unexpected and fails the run at the end."""
        if not legit and not os.environ.get("FMP_API_KEY") and "FMP_API_KEY" in reason:
            # No key supplied: strategies that need FMP data are skipped, not failed.
            legit = True
            reason = "skipped (needs FMP_API_KEY): " + reason
        omitted.append((label, reason, "legit" if legit else "unexpected"))

    print(">>> Loading FRED UNRATE for RAA/LAA...", flush=True)
    ue_rate = load_fred_with_fallback("UNRATE")

    for fp in files:
        mod_name = os.path.splitext(os.path.basename(fp))[0]
        try:
            mod = importlib.import_module(mod_name)
        except Exception as e:
            # #28: FileNotFoundError/RuntimeError here almost always means
            # ensure_cache() failed at import (missing cache, no builder,
            # builder crashed). That is a data-dependency bug, NEVER a
            # quiet SKIP. All import failures are unexpected; the run
            # fails at the end unless this list is empty.
            _omit(mod_name, f"import: {type(e).__name__}: {str(e)[:120]}")
            print(f"  SKIP {mod_name}: import failed ({type(e).__name__})", flush=True)
            continue

        _found = [
            c
            for _, c in inspect.getmembers(mod, inspect.isclass)
            if getattr(c, "__module__", "") == mod_name
            and ((issubclass(c, Algo) and c is not Algo) or (hasattr(c, "run") and hasattr(c, "required_tickers")))
        ]
        # MEM-03 / resume-gap (Oct 17, 2026): a module-level alias
        # (strategy_merton_rule.py: MertonQCStyle = MertonRule1Algo) listed
        # the same class twice, so every mode ran twice under one label; the
        # second run added no new label, wrote no checkpoint record, and left
        # the record-895 hole that broke the Oct-17 resume. Dedupe by identity.
        _n_found = len(_found)
        _found = list(dict.fromkeys(_found))
        if len(_found) != _n_found:
            print(f"  note {mod_name}: {_n_found - len(_found)} aliased class name(s) deduplicated", flush=True)
        _parents = set()
        # Collect classes that are values in mode->class registries (#64).
        # A parent with its own registry modes (e.g. MLRank) must NOT be
        # dropped, or its modes silently never run.
        _registry_classes = set()
        for _rn in dir(mod):
            if "REGISTRY" in _rn:
                _r = getattr(mod, _rn)
                if isinstance(_r, dict) and _r:
                    _vals = list(_r.values())
                    if _vals and all(inspect.isclass(_v) for _v in _vals):
                        _registry_classes.update(_vals)
        for c in _found:
            for o in _found:
                if o is not c and issubclass(o, c):
                    if c not in _registry_classes:
                        _parents.add(c)
        classes = [c for c in _found if c not in _parents]
        # SKIP_LAZY=1 (env): skip lazy portfolios (for targeted strategy
        # re-runs). Preserved from the pre-consolidation bespoke block.
        if os.environ.get("SKIP_LAZY", "") == "1":
            classes = [c for c in classes if c.__name__ != "LazyPortfolio"]
        if not classes:
            # Legitimate: helper/shared modules matched by the strategy_*.py
            # glob that define no runnable Algo (e.g. shared base classes).
            _omit(mod_name, "no Algo subclass defined", legit=True)
            continue

        for cls in classes:
            reg = registry_for_class(mod, cls)
            if reg:
                reg_name, reg_dict = reg
                # For mode->class registries, only try modes mapped to this cls;
                # for config-dict registries, try all modes.
                reg_vals = list(reg_dict.values())
                is_class_registry = reg_vals and all(inspect.isclass(v) for v in reg_vals)
                for mode in reg_dict:
                    if is_class_registry and reg_dict[mode] is not cls:
                        continue
                    try:
                        if cls.__name__ in ("RiskAdjustedAllocation", "BondUI1"):
                            algo = cls.from_registry(mode, ue_rate=ue_rate)
                        else:
                            algo = cls.from_registry(mode)
                    except Exception as e:
                        _omit(f"{mod_name}.{mode}", f"from_registry: {type(e).__name__}: {str(e)[:120]}")
                        continue
                    # LABEL_FORMAT lets a class preserve a historical label
                    # scheme (e.g. lazy portfolios' "Lazy: <name>").
                    _fmt = getattr(cls, "LABEL_FORMAT", None)
                    if _fmt:
                        label = _fmt.format(cls=cls, mode=mode)
                    else:
                        label = f"{cls.__name__} [{mode}]"
                    plan.append((mod_name, label, algo, cls, ""))
            else:
                try:
                    algo = cls()
                except Exception as e:
                    _omit(f"{mod_name}.{cls.__name__}", f"construct: {type(e).__name__}: {str(e)[:120]}")
                    continue
                plan.append((mod_name, f"{cls.__name__}", algo, cls, ""))

    print(f"Planned runs: {len(plan)}  (omitted at build: {len(omitted)})", flush=True)

    # ── ticker discovery + one shared download ──
    union = set(get_all_known_tickers()) | {"SPY", "BIL", "^IRX", "^GSPC", "CASH"}
    try:
        from lazy_portfolios import portfolios as _pf

        for _k, _cfg in _pf.items():
            union |= set(_cfg["tickers"])
    except Exception as _e:
        log.warning(
            "lazy_portfolios import failed; their tickers are not in the shared download: %s: %s", type(_e).__name__, _e
        )
    # Oct 12, 2026: filter out non-ticker strings that pollute the union
    # (FRED series names, factor names, strategy names, etc.). These cause
    # Yahoo download errors and waste time.
    _NON_TICKERS = {
        # FRED series
        "DFF",
        "BAA",
        "RRSFS",
        "HOUST",
        "KCFSI",
        "TB3MS",
        "GS10",
        "DFII10",
        "DGS10",
        "DTB3",
        "UNRATE",
        "INDPRO",
        "PERMIT",
        "IPDCONGD",
        "CPIAUCSL",
        "BAMLH0A0HYM2",
        "M1346BUSM156NNBR",
        "DGS1",
        "DGS2",
        "FEDFUNDS",
        "TBILL",
        "T5YIE",
        # Factor names (Fama-French, etc.)
        "HML",
        "RMW",
        "QMJ",
        "CMA",
        "MKT-RF",
        "SMB",
        "MOM",
        "ST_REV",
        "TSMOM",
        "BM",
        "IRX",
        # Strategy/mode names that leak in
        "BLL1992",
        "RSI2",
        "DAA",
        "CAA",
        "AWEA",
        "SOP",
        "NORMAL",
        "VOL",
        "SYSTEMIC",
        "IXTSM",
        "WARMUP",
        "GTAA",
        "OOPS",
        # "GEM" is gem4's label default (label="GEM"), not a holding; the
        # real Goldman EM ETF GEM (2015-09) truncated gem4 to 2016-09-30
        # once Yahoo started returning it (Oct 15 2026).
        "GEM",
        # Metric name in source strings; Yahoo returns a real "CAGR" series
        # from 2009-07 that would truncate the common period (Oct 15 2026).
        "CAGR",
        # Day names / misc
        "W-FRI",
        "W-WED",
        "Y",
        "L1",
        "L2",
        "L3",
        "K",
        # CBOE index names (not Yahoo tickers)
        "BXMD",
        "BXY",
        "SMILE",
        "RXM",
        "CNDR",
        "LMMS",
        "BXM",
        "BXMC",
        "VXTH",
        "PUTY",
        "WPUT",
        "PPUT",
        "PUT",
        "CLLZ",
        "LOVOL",
        "SLSQP",
        "CMBO",
        "BFLY",
        "CLL",
        # Other non-tickers
        "SBG",
        "TNX",
        "VIX",
        "VIX3M",
        "SPX",
        "SCGDX",
        # Pseudo-assets (zero-yield cash legs, etc.)
        "CASH",
        # Invalid composites (also filtered by "/" check below)
        "GLD/TLT",
        "SPY/IEF",
        "VNQ/IEF",
        "IEF/TIP/BIL",
        "XLU/XLP/XLV",
        # FRED series missed earlier (Oct 15, 2026 download audit)
        "M2REAL",
        "WPSID62",
        "DGS3MO",
        "VIXCLS",
        "CPILFESL",
        "DCOILWTICO",
        "PCOPPUSDM",
        # Strategy/mode/optimizer names leaking via tickers_from_source
        "CPPI",
        "FAA",
        "HAA",
        "EAA",
        "HRP",
        "L-BFGS-B",
        "VOL-MANAGED",
        "LTDC-HRP",
        "OLPSFTL",
        "OLPSKTPTSCRP",
        "AOLNPM",
        "DLTIIT",
        # English words / misc non-tickers (Oct 15, 2026 download audit)
        "BONDS",
        "STOCKS",
        "SIMPLE",
        "YES",
        "OFF",
        "FAIL",
        "PASS",
        "MISSED",
        "BETTER",
        "WORSE",
        "HIGHER",
        "IMPROVED",
        "FLAT",
        "DAY",
        "QUARTER",
        "ANSWERS",
        "COOP",
        "SEE",
        "QTAA",
        "MISS",
        "RECESS2",
        "RECESS3",
        "RECESS4",
        "RECESS5",
        "YYYY-MM-DD",
        # Round 2 (Oct 16, 2026): more junk from download audit
        "PAYEMS",
        "TBOND",
        "KISS",
        "GSPC",
        "GDP",
        "GFC",
        "HFEA",
        "HY-IG",
        "AL",
        "CA",
        "CH",
        "FI",
        "GB",
        "JP",
        "LA",
        "LR",
        "DNS",
        "RBI",
        "ROR",
        # Oct 16, 2026 download audit (main): more junk tokens
        "D-10",
        "OK",
        "SP500",
        "NDX",
        "GSAVE",
        "ERN12",
        "MG99",
        "TCODE",
        "GPDI",
    }
    union = {t for t in union if t not in _NON_TICKERS and "/" not in t and t.strip() != ""}
    per_run_tickers = []
    # TAA_DISCOVERY_DUMP=path: write per-run old (regex) vs new (definition)
    # ticker sets as JSON and exit before downloading (audit aid).
    _dump_path = os.environ.get("TAA_DISCOVERY_DUMP")
    _dump = {}
    for _mod_name, _label, algo, cls, _ in plan:
        # Declare-then-use (Oct 17, 2026): every strategy module must declare
        # DATA_SOURCES. Undeclared modules fail loudly here instead of running
        # on discovered tickers (the JPMDuration/PMI class of bug).
        # PIT_MANAGED_UNIVERSE / SELF_LOADING strategies manage their own
        # data and are exempt (they get an SPY placeholder below).
        _ds = getattr(inspect.getmodule(cls), "DATA_SOURCES", None)
        if not isinstance(_ds, dict) and not (
            getattr(algo, "PIT_MANAGED_UNIVERSE", False) or getattr(algo, "SELF_LOADING", False)
        ):
            raise RuntimeError(
                f"{_mod_name}: missing DATA_SOURCES declaration; "
                "declare-then-use requires every strategy module to declare "
                "its data sources"
            )
        try:
            tk_obj = find_tickers(algo)
            if hasattr(algo, "required_tickers") and callable(algo.required_tickers):
                try:
                    tk_obj |= set(algo.required_tickers())
                except Exception as e:
                    # #134: don't silently ignore a defined-but-buggy method
                    print(f"WARNING: {cls.__name__} required_tickers() raised: {e}", flush=True)
            tk_src = tickers_from_source(cls)
            # Explicit DATA_SOURCES (module level): only its "yahoo" + "fmp"
            # names go to the price loader; "fred" series are read by the
            # strategy from the FRED caches and "parquet"/"csv" entries are
            # files. Object-walk names outside the declaration are dropped.
            if isinstance(_ds, dict):
                _decl = {t for k in ("yahoo", "fmp") for t in _ds.get(k, ())}
                # Filter, don't widen: a module-level declaration covers
                # every mode (lazy: all portfolios), so each run keeps only
                # its own discovered names that are declared.
                _static = _collect_tickers_mod().source_tickers(inspect.getsourcefile(cls), use_declared=False)
                tk_obj = {t for t in tk_obj if t in _decl}
                tk_src = {t for t in _static if t in _decl}
            else:
                # Exempt (PIT_MANAGED_UNIVERSE / SELF_LOADING) without a
                # declaration: trust nothing from discovery; the SPY
                # placeholder below keeps the panel non-empty.
                tk_obj, tk_src = set(), set()
        except Exception:
            tk_obj, tk_src = set(), set()
        # Declare-then-use: tickers reach this point only via DATA_SOURCES
        # declarations, so the old junk-token blocklist is dead code here
        # (verified 2026-10-17: zero declared tickers intersect it). Keep
        # only structural hygiene — "/" fragments and blanks can never be
        # valid Yahoo tickers, so this can't collide with a future symbol.
        tk_obj = {t for t in tk_obj if "/" not in t and t.strip() != ""}
        tk_src = {t for t in tk_src if "/" not in t and t.strip() != ""}
        # PIT stock-pickers manage their own universe; give them a minimal
        # panel ticker so discovery doesn't yield zero columns.
        if not (tk_obj | tk_src) and getattr(algo, "PIT_MANAGED_UNIVERSE", False):
            tk_obj = {"SPY"}
        # SELF_LOADING strategies (draft-ticket fix): they load their own
        # data and ignore the runner's panel. Give them a minimal SPY
        # placeholder so discovery doesn't yield zero columns.
        if not (tk_obj | tk_src) and getattr(algo, "SELF_LOADING", False):
            tk_obj = {"SPY"}
        # Draft-ticket fix: warn when a plan entry still resolves to 0 tickers
        # after the SPY injections above (those only fire for
        # PIT_MANAGED_UNIVERSE / SELF_LOADING, which are expected to be
        # self-sufficient). A 0-ticker strategy will fail with
        # 'insufficient data'.
        if not (tk_obj | tk_src):
            print(
                f"WARNING: {_label} ({_mod_name}): ticker discovery found "
                f"0 tickers; strategy may fail with 'insufficient data'.",
                flush=True,
            )
        per_run_tickers.append((tk_obj, tk_src))
        union |= tk_obj | tk_src
        if _dump_path:
            try:
                _lo = find_tickers(algo, _legacy=True)
                if hasattr(algo, "required_tickers") and callable(algo.required_tickers):
                    _lo |= set(algo.required_tickers())
                _lo |= tickers_from_source_legacy(cls)
            except Exception:
                _lo = set()
            # "old" = raw pre-Oct-15 discovery (no word lists), for the audit
            _lj = {""}
            _dump[_label] = {
                "module": _mod_name,
                "old": sorted(t for t in _lo if t not in _lj),
                "new": sorted(tk_obj | tk_src),
            }
    if _dump_path:
        import json as _json

        with open(_dump_path, "w") as _fh:
            _json.dump(_dump, _fh, indent=1)
        print(f"discovery dump written: {_dump_path}", flush=True)
        return
    union = sorted(t for t in union if t.upper() != "CASH")
    # Freshness preflight (Oct 15, 2026): every required ticker's last date
    # vs the latest NYSE session; > TAA_STALE_DAYS (1) behind -> Yahoo
    # top-up, FMP only for what Yahoo can't supply; delisted never
    # re-pulled. Frozen snapshot (TAA_DATA_DIR): report only.
    _fresh_rep = None
    _preflight = not args.skip_preflight and os.environ.get("TAA_SKIP_FRESHNESS") != "1"
    _panel_csv = os.path.join(HERE, "data", "taa_prices.csv")
    if _preflight and os.path.exists(_panel_csv):
        # Oct 17, 2026: cache-first data load ("update and append, never
        # rebuild"). Load the local panel, then download ONLY stale/missing
        # tickers via the freshness top-up — no blanket re-download of the
        # whole universe on every run. (Oct 12, 2026: missing tickers must
        # still be downloaded, never silently dropped — check_and_topup()
        # covers "missing" status, and the per-mode on-demand download is a
        # second safety net.)
        print(f"Loading {len(union)} tickers from cache; topping up stale/missing...", flush=True)
        prices = load_prices_with_fallback(union, force_local=True)
        prices, _fresh_rep = data_freshness.check_and_topup(prices, union)
        # Persist the top-up (incl. FMP history of delisted tickers) so the
        # next run doesn't see a delisted marker with no data behind it.
        data_freshness.persist_topup(prices, _fresh_rep, _panel_csv)
        _cache_rep = data_freshness.check_caches(rebuild=args.rebuild_stale_caches)
    else:
        # No usable cache (fresh build) or preflight skipped: full download
        # so missing tickers can't silently drop strategies.
        print(f"Downloading {len(union)} tickers once...", flush=True)
        prices = load_prices_with_fallback(union, force_local=False)
    # Run provenance (Oct 16, 2026): record whether data was rebuilt/refreshed
    # and caches rebuilt, so the dashboard can state it. Best-effort.
    try:
        _asof = str(prices.index.max().date()) if prices is not None and len(prices) else "unknown"
    except Exception:
        _asof = "unknown"
    _write_run_provenance(
        os.path.join(HERE, "data", "run_provenance.json"),
        run_started_utc=datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
        run_completed_utc=None,
        refresh_data=bool(args.refresh_data),
        rebuild_stale_caches=bool(args.rebuild_stale_caches),
        skip_preflight=bool(args.skip_preflight),
        strategy_filter=_strategy_filter,
        preflight_ran=not args.skip_preflight and os.environ.get("TAA_SKIP_FRESHNESS") != "1",
        data_asof=_asof,
    )
    # ── Preflight (Oct 15, 2026): fail loudly BEFORE running when a
    # strategy's declared tickers (find_tickers / required_tickers() /
    # REQUIRED_TICKERS) are absent or all-NaN after download + Yahoo
    # retries. Previously they surfaced mid-run as
    # "insufficient data (0 tickers)" / KeyError SKIP lines.
    _strict = os.environ.get("TAA_STRICT_TICKERS") == "1"
    _pf_on = (
        not args.skip_preflight
        and os.environ.get("TAA_SKIP_PREFLIGHT") != "1"
        and (not _strategy_filter or _strict or os.environ.get("TAA_PREFLIGHT") == "1")
    )
    if _pf_on:
        _have = {c for c in prices.columns if prices[c].notna().any()}
        _pf_missing = {}
        for (_m, _lbl, _algo, _c, _), (_tko, _tks) in zip(plan, per_run_tickers, strict=True):
            _decl = set(_tko) | set(getattr(_algo, "REQUIRED_TICKERS", ()) or ())
            if _strict:
                _decl |= set(_tks)
            _miss = sorted(t for t in _decl if t != "CASH" and t not in _have)
            if _miss:
                _pf_missing[f"{_m}:{_lbl}"] = _miss
        if _pf_missing:
            print("PREFLIGHT FAILED: required tickers missing from the price panel (after Yahoo retries):", flush=True)
            for _k, _v in sorted(_pf_missing.items()):
                print(f"  {_k} -> {_v}", flush=True)
            _all = sorted({t for v in _pf_missing.values() for t in v})
            print(
                f"PREFLIGHT: {len(_pf_missing)} runs, {len(_all)} tickers: "
                f"{_all}\nFix: python data/pull_missing_tickers.py, or "
                f"rerun with --skip-preflight to run anyway.",
                flush=True,
            )
            sys.exit(2)
        print(f"PREFLIGHT OK: all declared tickers present for {len(plan)} planned runs", flush=True)
    # BTC-USD/ETH-USD trade on weekends; their weekend bars would inject
    # zero-return days into the shared frame and dilute daily vol ~15%
    # for every strategy. Keep a clean weekday calendar (masterRun25
    # behavior); the one crypto lazy portfolio simply uses weekday closes.
    _n0 = len(prices)
    prices = prices[prices.index.dayofweek < 5]
    print(f"dropped {_n0 - len(prices)} weekend rows", flush=True)
    print(f"prices: {prices.shape} {prices.index[0].date()} -> {prices.index[-1].date()}", flush=True)
    valid60 = {c for c in prices.columns if prices[c].notna().sum() >= 60}
    print(f"{len(valid60)}/{len(prices.columns)} columns have usable data", flush=True)
    per_run_tickers = [(tk_obj | (tk_src & valid60)) for tk_obj, tk_src in per_run_tickers]

    _spy_px0 = prices["SPY"].dropna()
    benchmark = _spy_px0 / _spy_px0.iloc[0]

    # ── run bookkeeping (masterRun25 style) ──
    results_summary = {}
    strategy_tickers_audit = {}
    equity_store = {}
    _data_used = {}  # label -> file / tickers / equity last date (data report)

    # ── run checkpoint / resume (Oct 16, 2026) ──
    # Every completed plan entry is checkpointed to data/checkpoint{suffix}/
    # as it finishes, so an interrupted run can be resumed with --resume
    # instead of starting from scratch. The checkpoint records the code and
    # data vintage; --resume aborts loudly if either changed since.
    _CKPT_DIR = os.path.join(HERE, "data", f"checkpoint{_shard_suffix}")
    _CKPT_RECORDS = os.path.join(_CKPT_DIR, "records")
    _CKPT_STATE = os.path.join(_CKPT_DIR, "state.json")
    _CKPT_LOG = os.path.join(_CKPT_DIR, "completed.log")

    def _ckpt_git_commit():
        import subprocess as _sp

        try:
            r = _sp.run(["git", "rev-parse", "HEAD"], cwd=HERE, capture_output=True, text=True, timeout=10)
            return r.stdout.strip() if r.returncode == 0 else "unknown"
        except Exception:
            return "unknown"

    def _ckpt_plan_hash():
        h = hashlib.sha256()
        for _mn, _lb, _al, _cl, _ in plan:
            h.update((_lb + "\n").encode())
        return h.hexdigest()[:16]

    def _ckpt_meta():
        return {
            "started_utc": datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
            "git_commit": _ckpt_git_commit(),
            "data_as_of": str(prices.index.max().date()),
            "n_planned": len(plan),
            "plan_hash": _ckpt_plan_hash(),
            "speed_run": bool(args.speed_run),
            "shard_suffix": _shard_suffix,
        }

    def _ckpt_write_state(completed_count):
        os.makedirs(_CKPT_DIR, exist_ok=True)
        state = {
            "meta": _ckpt_meta_static,
            "completed": completed_count,
            "warn_by_file": _WARN_BY_FILE,
            "missing_by_file": {k: sorted(v) for k, v in _MISSING_BY_FILE.items()},
        }
        _tmp = _CKPT_STATE + f".tmp.{os.getpid()}"
        with open(_tmp, "w") as _f:
            json.dump(state, _f, indent=1)
        os.replace(_tmp, _CKPT_STATE)

    def _ckpt_write_record(idx, plan_label, entry_labels):
        """Persist one completed plan entry (atomic write). Called AFTER the
        state-independent work is done; state.json is bumped after this, so a
        torn record is simply re-run on resume."""
        os.makedirs(_CKPT_RECORDS, exist_ok=True)
        rec = {"plan_index": idx, "plan_label": plan_label, "entries": {}}
        for _el in entry_labels:
            _fp = results_summary[_el].get("_fp")
            _w = _WEIGHTS_BY_EQUITY.get((_el, _fp), _WEIGHTS_BY_EQUITY.get(_fp))
            rec["entries"][_el] = {
                "stats": results_summary[_el],
                "tickers": strategy_tickers_audit.get(_el, ""),
                "data_used": _data_used.get(_el, {}),
                "weights": _w,  # feeds Current_Composition at finalize
            }
        _tmp = os.path.join(_CKPT_RECORDS, f"{idx:05d}.pkl.tmp.{os.getpid()}")
        _dst = os.path.join(_CKPT_RECORDS, f"{idx:05d}.pkl")
        with open(_tmp, "wb") as _f:
            pickle.dump(rec, _f, protocol=4)
        os.replace(_tmp, _dst)
        # human-readable completion log: what finished, in order
        with open(_CKPT_LOG, "a") as _f:
            for _el in entry_labels:
                _f.write(f"{datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%SZ')}  OK  {_el}\n")

    def _ckpt_restore_record(_rec, _heavy):
        """Restore one checkpoint record into the run's bookkeeping.

        _heavy=True restores equity curves + weights into the in-memory
        stores (used at finalize, which streams them back from disk).
        _heavy=False restores only lightweight state — scalar stats,
        ticker audits, data-used — keeping RAM flat during the run
        (Oct-17 OOM fix: per-mode equity/weights live in the record)."""
        for _el, _ent in _rec["entries"].items():
            _stats = dict(_ent["stats"])
            # results_summary keeps scalar stats only; equity/weights live in
            # the heavy stores (finalize) or the record on disk (mid-run).
            _stats.pop("equity", None)
            _stats.pop("final_weights", None)
            results_summary[_el] = _stats
            if _heavy:
                _eq = _ent["stats"].get("equity")
                if _eq is not None:
                    _EQUITY_BY_STRAT[_el] = pd.Series(_eq).dropna()
                    equity_store[_el] = pd.Series(_eq).dropna()
                _w = _ent.get("weights")
                if _w is not None:
                    _fpk = _ent["stats"].get("_fp")
                    # Finalize OOM fix (Oct 17, 2026): weights frames can be
                    # tens of MB per mode (5.2GB across the library); the only
                    # finalize consumer, current_composition(), reads just the
                    # last row — keep the full frame out of RAM.
                    if isinstance(_w, pd.DataFrame) and len(_w) > 1:
                        _w = _w.iloc[[-1]]
                    _WEIGHTS_BY_EQUITY[(_el, _fpk) if _el else _fpk] = _w
            strategy_tickers_audit[_el] = _ent.get("tickers", "")
            _data_used[_el] = _ent.get("data_used", {})

    def _ckpt_load():
        """Load checkpoint for --resume. Restores results/equity/audit state
        for completed plan entries and returns their indexes. Aborts loudly
        on any vintage mismatch or missing checkpoint.

        Gap-tolerant (Oct-17 fix): a single unreadable/missing record no
        longer discards every record after it — bad records are skipped
        loudly and re-run, everything else is kept."""
        if not os.path.isfile(_CKPT_STATE):
            print(
                f"!!! --resume requested but no checkpoint found at {_CKPT_DIR}. Run without --resume for a fresh run.",
                flush=True,
            )
            sys.exit(2)
        with open(_CKPT_STATE) as _f:
            _state = json.load(_f)
        _meta = _state.get("meta", {})
        _now = _ckpt_meta()
        _problems = []
        _code_changed = str(_meta.get("git_commit")) != str(_now["git_commit"])
        if _code_changed and args.resume_allow_code_change:
            print(
                "!!! --resume-allow-code-change: ACCEPTING code change "
                f"(checkpoint={_meta.get('git_commit')!r} now={_now['git_commit']!r}).",
                flush=True,
            )
            print("!!! Data vintage, plan hash, and speed-run checks still apply.", flush=True)
        for _key in ("git_commit", "data_as_of", "plan_hash", "speed_run"):
            if _key == "git_commit" and _code_changed and args.resume_allow_code_change:
                continue
            if str(_meta.get(_key)) != str(_now[_key]):
                _problems.append(f"{_key}: checkpoint={_meta.get(_key)!r} now={_now[_key]!r}")
        if _meta.get("n_planned") != len(plan):
            _problems.append(f"n_planned: checkpoint={_meta.get('n_planned')} now={len(plan)}")
        if _problems:
            print("!!! --resume ABORTED: checkpoint vintage does not match this run:", flush=True)
            for _p in _problems:
                print(f"!!!   - {_p}", flush=True)
            print("!!! Re-run without --resume for a fresh complete run.", flush=True)
            sys.exit(2)
        _WARN_BY_FILE.update(_state.get("warn_by_file", {}))
        for _k, _v in _state.get("missing_by_file", {}).items():
            _MISSING_BY_FILE[_k] = set(_v)
        _done = set()
        _skipped = []
        # Gap-tolerant scan: load every valid record file on disk, not just
        # range(state.completed) — a kill mid-write can leave a hole with
        # valid records after it (Oct-17: record 895 missing, 896+ present).
        _rec_files = (
            sorted(_f for _f in os.listdir(_CKPT_RECORDS) if _f.endswith(".pkl") and not _f.endswith(".tmp"))
            if os.path.isdir(_CKPT_RECORDS)
            else []
        )
        # clean stale tmp files left by killed runs
        for _f in os.listdir(_CKPT_RECORDS) if os.path.isdir(_CKPT_RECORDS) else []:
            if ".tmp." in _f:
                try:
                    os.remove(os.path.join(_CKPT_RECORDS, _f))
                except OSError:
                    pass
        for _fn in _rec_files:
            try:
                _i = int(_fn[:5])
            except ValueError:
                continue
            if _i >= len(plan):
                print(f"!!! checkpoint record {_i} beyond plan length ({len(plan)}); ignoring", flush=True)
                continue
            _p = os.path.join(_CKPT_RECORDS, _fn)
            try:
                with open(_p, "rb") as _f:
                    _rec = pickle.load(_f)
            except Exception as _e:
                print(
                    f"!!! checkpoint record {_i} unreadable ({type(_e).__name__}); re-running plan entry {_i}",
                    flush=True,
                )
                _skipped.append(_i)
                continue
            if _rec.get("plan_index") != _i:
                print(f"!!! checkpoint record {_i} index mismatch; re-running plan entry {_i}", flush=True)
                _skipped.append(_i)
                continue
            _plan_label = plan[_i][1]
            if _rec.get("plan_label") != _plan_label:
                print(
                    f"!!! checkpoint record {_i} label mismatch ({_rec.get('plan_label')!r} "
                    f"vs plan {_plan_label!r}); re-running plan entry {_i}",
                    flush=True,
                )
                _skipped.append(_i)
                continue
            _ckpt_restore_record(_rec, _heavy=False)
            _done.add(_i)
        if _skipped:
            print(
                f"!!! --resume: {_skipped} checkpoint record(s) will be re-run: "
                f"{_skipped[:10]}{'...' if len(_skipped) > 10 else ''}",
                flush=True,
            )
        print(
            f">>> --resume: restored {len(_done)} checkpointed plan entries "
            f"({len(_done)}/{len(plan)}), vintage verified",
            flush=True,
        )
        return _done

    _ckpt_meta_static = _ckpt_meta()
    if args.resume:
        _resume_done = _ckpt_load()
    else:
        _resume_done = set()
        os.makedirs(_CKPT_DIR, exist_ok=True)
        with open(_CKPT_LOG, "a") as _f:
            _f.write(
                f"=== run started {_ckpt_meta_static['started_utc']} "
                f"(commit {_ckpt_meta_static['git_commit'][:8]}) ===\n"
            )
        _ckpt_write_state(0)
        print(f">>> checkpointing to {_CKPT_DIR} (--resume can continue this run)", flush=True)

    # Per-strategy stress-throttle lock-in: strategies whose Oct-10 test
    # verdict was IMPROVED (meaningful gain) run throttled by default.
    throttle_map = load_stress_throttle_map()
    n_thr = sum(1 for v in throttle_map.values() if v < 1.0)
    print(f"stress-throttle lock-in: {n_thr} labels at 0.5, {len(throttle_map) - n_thr} at 1.0", flush=True)

    def record(label, equity, port_rets, weights, tickers_str, file_tag="", algo=None):
        eq = pd.Series(equity).dropna()
        if len(eq) < 30:
            raise ValueError(f"equity too short ({len(eq)})")
        eq = eq / eq.iloc[0]
        # never show/measure pre-data periods: trim leading flat stretch
        # before the first real position (same method for every strategy)
        eq, weights = trim_to_first_position(eq, weights)
        if len(eq) < 30:
            raise ValueError(f"equity too short after trim ({len(eq)})")
        eq = eq / eq.iloc[0]
        equity_store[label] = eq
        if weights is None:
            # dashboard needs a weights frame (fractions); single 100% sleeve
            weights = pd.DataFrame(1.0, index=eq.index, columns=[label.split()[0]])
        plot_standard_dashboard(
            eq,
            benchmark.reindex(eq.index).ffill(),
            port_rets=pd.Series(port_rets).reindex(eq.index),
            weights=weights,
            title=label,
        )
        results_summary[label] = compute_stats(eq, label)
        results_summary[label]["_file"] = file_tag
        strategy_tickers_audit[label] = tickers_str
        _data_used[label] = {"file": file_tag, "tickers": tickers_str, "equity_last": eq.index[-1]}
        # Tax stats: FIFO holding-period breakdown for configurable tax display
        try:
            if os.environ.get("TAA_SKIP_TAX_STATS") != "1" and hasattr(algo, 'get_tax_stats'):
                tax = algo.get_tax_stats(weights)
                results_summary[label]["_tax"] = {
                    "lt_pct": float(tax.get("lt_pct", 0)),
                    "st_pct": float(tax.get("st_pct", 0)),
                    "annual_turnover": float(tax.get("annual_turnover", 0)),
                    "avg_holding_days": float(tax.get("avg_holding_days", 0)),
                }
        except Exception as _e:
            log.warning("tax stats skipped for %s: %s: %s", label, type(_e).__name__, _e)
        s = results_summary[label]
        print(f"  OK   {label}  CAGR={s['CAGR']:.2%} Sharpe={s['Sharpe']:.2f}", flush=True)

    def get_safe(cols):
        avail = [t for t in cols if t in prices.columns]
        return prices[avail]

    def run_algo(label, algo, cols, file_tag, tickers_str):
        sub = get_safe(cols).dropna(axis=1, how="all")
        # Opt-in PANEL_UNIVERSE: strategies whose source mentions tickers of
        # several modes (gem4: VEA/VWO/VUSTX) get only the active mode's
        # tickers, so another mode's later inception can't truncate history.
        _own = getattr(algo, "PANEL_UNIVERSE", None)
        if _own:
            sub = sub[[c for c in sub.columns if c in set(_own)]]
        if sub.shape[1] < 1 or len(prices) < 120:
            raise ValueError(f"insufficient data ({sub.shape[1]} tickers)")
        # Oct 18, 2026: strategy-declared panel contract. The strategy
        # tells the runner how to prepare its panel via Algo.prepare_panel
        # (default: trim to the common valid period). Strategies that
        # compute rolling indicators on full history override the hook to
        # keep their warmup history instead of having it trimmed away.
        sub = algo.prepare_panel(sub)
        if len(sub) < 120:
            raise ValueError(f"insufficient common history ({len(sub)} rows)")
        res = algo.run(sub)
        B = res.B
        # Stress-throttle lock-in: canonical run includes the throttle for
        # labels whose Oct-10 test showed a meaningful improvement.
        thr = throttle_map.get(label, 1.0)
        if thr < 1.0:
            from stress_overlay import apply_stress_throttle

            B = apply_stress_throttle(B, prices, throttle=thr)
            print(f"  throttle {thr} locked in for {label}", flush=True)
        X = res.X.reindex(B.index)
        # #106 (fixed Oct 31, 2026): throttle may have added a synthetic BIL
        # column (strategy had no safe leg). Append price RELATIVES so it
        # earns BIL's return; raw prices here read as ~7900% daily returns
        # (equitymf_70_30 CAGR=inf, Oct 30 run). See _append_missing_relatives.
        X = _append_missing_relatives(X, B, prices)
        # Lazy-consolidation (2026-10-15): CASH is a zero-yield pseudo-asset
        # (not downloadable). If a strategy's B references it, synthesize a
        # constant-1.0 price series so its documented weight is preserved
        # instead of silently dropping to NaN -> 0%.
        _missing_cash = [c for c in B.columns if c.upper() == "CASH" and c not in X.columns]
        for _cc in _missing_cash:
            X[_cc] = 1.0
        rets = _portfolio_returns(B, X)
        _check_returns_sane(label, rets)
        if not STRESS_TEST:
            del X, res  # MEM-05: drop our refs to the strategy's frames before record()
        if len(rets) < 30:
            raise ValueError(f"equity too short ({len(rets)})")
        record(label, (1 + rets).cumprod(), rets, B, tickers_str, file_tag, algo=algo)
        # STRESS_TEST: throttled derivative (base preserved per overlay rule)
        # — skipped for labels already locked in (they ARE the throttled run).
        if STRESS_TEST and thr >= 1.0:
            try:
                from stress_overlay import apply_stress_throttle

                Bt = apply_stress_throttle(res.B, prices, throttle=0.5)
                Xt = res.X.reindex(Bt.index)
                # #106: same synthetic-BIL fix as the canonical path above
                # (price relatives, never raw prices).
                Xt = _append_missing_relatives(Xt, Bt, prices)
                rt = (Bt.shift(1) * (Xt - 1)).sum(axis=1).dropna()
                _check_returns_sane(label + " [stress]", rt)
                if len(rt) >= 30:
                    record(label + " [stress]", (1 + rt).cumprod(), rt, Bt, tickers_str, file_tag)
            except Exception as e:
                print(f"  stress skip {label}: {type(e).__name__}", flush=True)

    # ── OOM fix (Oct 17, 2026): keep RAM flat across the run ──
    def _ckpt_release_mode_memory(entry_labels):
        """Drop a finished mode's heavy state from RAM. Its equity curve,
        weights, and full stats already live in the checkpoint record; the
        final summary streams them back from disk. Scalar stats stay."""
        for _el in entry_labels:
            _s = results_summary.get(_el)
            if isinstance(_s, dict):
                _fpk = _s.get("_fp")
                _s.pop("equity", None)
                _s.pop("final_weights", None)
                for _k in [(_el, _fpk), _fpk]:
                    if _k is not None:
                        _WEIGHTS_BY_EQUITY.pop(_k, None)
            equity_store.pop(_el, None)
            _EQUITY_BY_STRAT.pop(_el, None)

    # MEM-01 (Oct 17, 2026): finished strategy modules are tracked weakly.
    # A module still alive after its own purge is imported by a LATER
    # strategy (strategy_stockpick <- strategy_stockpick_pit, strategy_mlrank
    # <- strategy_qlib_tra, strategy_dmsblends <- dmscarrier/gpmv/...), and
    # that dependent refills its memo caches after the purge; PR #51 never
    # cleared them again, so they stayed resident for the rest of the run.
    # Every module boundary now re-sweeps all live finished modules. The
    # caches are pure memos (rebuilt on miss), so results are unchanged.
    import weakref as _weakref

    _FINISHED_MODS = _weakref.WeakValueDictionary()
    _CACHE_NAME_PARTS = ("cache", "panel", "memo", "store")

    _HEAVY_TYPES = (pd.DataFrame, pd.Series, pd.Index, np.ndarray)

    def _holds_data(_c, _depth=0):
        """True if a cache container holds data objects (frames/arrays),
        possibly one level down (tuples/dicts of frames). Counters and
        constant tables (ints/strings) are left alone: PR #51 cleared
        strategy_mlrank._FUND_PANEL_STATS = {"hits": 0, "misses": 0} to {},
        and the next build_fundamental_panels() call (strategy_qlib_tra,
        later in the run) raised KeyError('misses')."""
        _items = list(_c.values())[:8] if isinstance(_c, dict) else list(_c)[:8]
        for _it in _items:
            if isinstance(_it, _HEAVY_TYPES):
                return True
            if _depth == 0 and isinstance(_it, (dict, list, tuple, set)) and _holds_data(_it, 1):
                return True
        return False

    def _sweep_module_caches(_mod):
        _n = 0
        for _k in list(vars(_mod)):
            if not _k.startswith("_"):
                continue
            _kl = _k.lower()
            if not any(_s in _kl for _s in _CACHE_NAME_PARTS):
                continue
            try:
                _v = vars(_mod).get(_k)
                if isinstance(_v, (dict, list, set)):
                    if _v and _holds_data(_v):
                        _v.clear()
                        _n += 1
                elif hasattr(_v, "cache_clear"):
                    _v.cache_clear()
            except Exception:
                pass
        # Opt-in hook for state the name heuristic can't see.
        _hook = vars(_mod).get("_release_memory")
        if callable(_hook):
            try:
                _hook()
            except Exception as _e:
                print(f"  (_release_memory failed for {_mod.__name__}: {type(_e).__name__})", flush=True)
        return _n

    try:
        import ctypes as _ctypes

        _libc = _ctypes.CDLL("libc.so.6")
        _malloc_trim = _libc.malloc_trim
    except Exception:
        _malloc_trim = None

    def _rss_mb():
        try:
            with open("/proc/self/statm") as _f:
                return int(_f.read().split()[1]) * os.sysconf("SC_PAGE_SIZE") / 2**20
        except Exception:
            return float("nan")

    _MEM_TRACE = os.environ.get("TAA_MEM_TRACE", "0") == "1"

    def _purge_strategy_module(_mod_name):
        """Release a finished strategy's module-level state (data panels,
        speed caches). The plan is grouped by module, so this runs once per
        strategy file after its last mode. Safe: nothing later in the run
        re-imports or references the module object."""
        try:
            _r0 = _rss_mb() if _MEM_TRACE else 0.0
            _mod = sys.modules.pop(_mod_name, None)
            if _mod is not None:
                _FINISHED_MODS[_mod_name] = _mod
            _mod = None
            _refilled = 0
            # Also sweep strategy modules that are only dependencies here
            # (imported by a finished strategy but with no plan entries left,
            # e.g. strategy_stockpick under --strategy strategy_stockpick_pit).
            _cands = dict(_FINISHED_MODS.items())
            for _sn, _sm in list(sys.modules.items()):
                if (
                    _sn.startswith("strategy_")
                    and _sm is not None
                    and _sn not in _cands
                    and _purge_strategy_module.last_idx.get(_sn, -1) <= _purge_strategy_module.cur_idx
                ):
                    _cands[_sn] = _sm
            for _fname, _fmod in _cands.items():
                _c = _sweep_module_caches(_fmod)
                if _fname != _mod_name:
                    _refilled += _c
            _fmod = _sm = None
            _cands = None
            gc.collect()
            if _malloc_trim is not None:
                _malloc_trim(0)  # hand freed heap pages back to the OS
            _purge_strategy_module.n += 1
            if _MEM_TRACE:
                print(
                    f"  [mem] {_mod_name}: rss {_r0:.0f} -> {_rss_mb():.0f} MB; "
                    f"live finished modules {len(_FINISHED_MODS)}; refilled caches cleared {_refilled}",
                    flush=True,
                )
        except Exception as _e:
            print(f"  (module purge skipped for {_mod_name}: {type(_e).__name__})", flush=True)

    _purge_strategy_module.n = 0
    _purge_strategy_module.cur_idx = -1
    _purge_strategy_module.last_idx = {}
    for _pi, _pe in enumerate(plan):
        _purge_strategy_module.last_idx[_pe[0]] = _pi

    for _idx, ((mod_name, label, algo, _cls, _), tk) in enumerate(zip(plan, per_run_tickers, strict=True)):
        _w0 = _WARN_COUNT[0]
        _ftag = mod_name + ".py"
        _before = set(results_summary)
        if _idx in _resume_done:
            # Restored from checkpoint by _ckpt_load(); nothing to run.
            # (Warn counts were restored too; the finally below is a no-op.)
            pass
        else:
            try:
                # On-demand download for tickers missing from the shared frame
                # (Oct 12, 2026: user wants data made available, not strategies skipped).
                missing = [t for t in tk if t not in prices.columns]
                if missing:
                    try:
                        new_data = load_prices_with_fallback(missing, force_local=False)
                        if new_data is not None and not new_data.empty:
                            # never re-add a column the shared frame already has
                            new_data = new_data.loc[:, ~new_data.columns.isin(prices.columns)]
                            prices = pd.concat([prices, new_data], axis=1).ffill()
                            prices = prices[prices.index.dayofweek < 5]
                    except Exception as _e:
                        log.warning(
                            "on-demand download failed for %s (missing %s): %s: %s",
                            label,
                            missing,
                            type(_e).__name__,
                            _e,
                        )
                # Record tickers still absent after the download attempt
                # (Missing_Tickers column). Strict mode is opt-in: a class
                # attribute REQUIRED_TICKERS, or TAA_STRICT_TICKERS=1 to treat
                # every requested ticker as required; absent ones fail the run.
                still_missing = sorted(t for t in tk if t not in prices.columns and t != "CASH")
                if still_missing:
                    _MISSING_BY_FILE.setdefault(_ftag, set()).update(still_missing)
                    print(f"  MISSING {label}: {still_missing}", flush=True)
                required = set(getattr(algo, "REQUIRED_TICKERS", ()) or ())
                if os.environ.get("TAA_STRICT_TICKERS") == "1":
                    required |= set(tk)
                absent = sorted(required & set(still_missing))
                if absent:
                    raise RuntimeError(f"required tickers missing: {absent}")
                cols = [t for t in tk if t in prices.columns]
                run_algo(label, algo, cols, mod_name + ".py", ", ".join(sorted(tk)))
            except Exception as e:
                _omit(label, f"{type(e).__name__}: {str(e)[:140]}")
                print(f"  SKIP {label}: {type(e).__name__}: {str(e)[:100]}", flush=True)
            finally:
                _WARN_BY_FILE[_ftag] = _WARN_BY_FILE.get(_ftag, 0) + _WARN_COUNT[0] - _w0
        if _idx not in _resume_done:
            # Checkpoint what this iteration completed (nothing on SKIP: the
            # mode is re-run on --resume). State is bumped AFTER the record
            # write, so a torn record is simply re-run.
            _new_labels = [l for l in results_summary if l not in _before]
            if _new_labels:
                _ckpt_write_record(_idx, label, _new_labels)
                # OOM fix: the record is on disk; release the mode's RAM now.
                _ckpt_release_mode_memory(_new_labels)
            _ckpt_write_state(_idx + 1)
        # OOM fix: release the algo instance + class, and purge the strategy
        # module's state once its last mode is done (plan grouped by module).
        _next_mod = plan[_idx + 1][0] if _idx + 1 < len(plan) else None
        plan[_idx] = (mod_name, label, None, None, "")
        if _next_mod != mod_name:
            _purge_strategy_module.cur_idx = _idx
            _purge_strategy_module(mod_name)
        # Progress heartbeat (Oct 17, 2026): one line per 25 modes so a
        # 1,500-mode run shows where it is without scrolling OK lines.
        _done = _idx + 1
        if _done % 25 == 0 or _done == len(plan):
            _pct = _done * 100 // len(plan)
            print(f"[progress] {_done}/{len(plan)} modes ({_pct}%)", flush=True)

    # ── bespoke: DGA ── REMOVED 2026-10-15 (#66) ──
    # The bespoke block was redundant — the registry path
    # ("DividendGrowthAllocation [dga]") now loads FRED M1346BUSM156NNBR
    # and TB3MS-GS10 correctly via _default_div_yield()/_default_yield_curve()
    # (fixed 2026-10-15: FRED Series handling, tz normalization, month-end
    # labels, trailing-12m VFINX fallback). Registry output is the canonical
    # DGA; the bespoke block's VFINX monthly-ratio yield and non-resampled
    # curve are superseded.

    # ── bespoke: LAA2 ──
    _do_laa2 = not _strategy_filter or "laa2" in _strategy_filter.lower()
    if not _do_laa2:
        print("Skipping LAA2 bespoke block (single-strategy mode)", flush=True)
    else:
        try:
            from strategy_laa2 import LethargicAssetAllocation

            if ue_rate is None:
                raise ValueError("UNRATE unavailable")
            for laa_key, laa_cfg in LAA.items():
                try:
                    off = laa_cfg.get("risky", laa_cfg.get("offensive", []))
                    raw_def = laa_cfg["defensive"]
                    def_list = [raw_def] if isinstance(raw_def, str) else raw_def
                    safe_str = raw_def[0] if isinstance(raw_def, list) else raw_def
                    static_assets = laa_cfg.get("static", [])
                    lt = list(set(off + def_list + static_assets + ["VFINX", "SPY"]))
                    lp = get_safe(lt)
                    if lp.empty or len(lp) < 100:
                        raise ValueError("no data")
                    s_algo = LethargicAssetAllocation(
                        risky_assets=off, safe_asset=safe_str, pp_weights=laa_cfg.get("pp", laa_cfg.get("pp_weights"))
                    )
                    res = s_algo.run(lp, mode=laa_key, ue_rate=ue_rate)
                    _rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
                    record(
                        f"LAA {laa_cfg['label']}",
                        (1 + _rets).cumprod(),
                        _rets,
                        res.B,
                        ", ".join(lt),
                        "strategy_laa2.py",
                    )
                except Exception as e:
                    _omit(f"LAA {laa_key}", f"{type(e).__name__}: {str(e)[:140]}")
        except Exception as e:
            _omit("LAA2", f"{type(e).__name__}: {str(e)[:140]}")
        else:
            omitted[:] = [o for o in omitted if not o[0].startswith("strategy_laa2")]

    # ── bespoke: Merton QC-style (rule1) ──
    # REMOVED (Oct 15, 2026, #198): Merton rule1 now runs via its
    # module-level MERTON1_MODE_REGISTRY ("merton1_standard") after
    # promotion to MertonRule1Algo(Algo). The bespoke block is redundant
    # — registry output reproduces the strategy's model (γσ mis-scaling
    # preserved as documented, Convention-A decision-date B). See git
    # history for the removed code.

    # ── bespoke: Merton rule2 ──
    # REMOVED (Oct 15, 2026, #187): Merton rule2 now runs via its
    # module-level MERTON2_MODE_REGISTRY ("merton2_standard") after
    # promotion to MertonQCStyleAlgo(Algo). The bespoke block is redundant
    # — registry output reproduces the strategy's model (synthetic TIP,
    # Convention-A decision-date B). See git history for the removed code.
    # (Merton rule1 was also promoted 2026-10-15, #198; see its REMOVED
    # block above.)

    # ── bespoke: EAA ──
    # REMOVED (Oct 15, 2026, #65): EAA now runs via its module-level
    # MODE_REGISTRY ("EAA [standard]") after the #61 fix. The bespoke block
    # was 100% redundant (identical params verified) and produced a
    # duplicate CSV row. See git history for the removed code.

    # ── bespoke: VMM ──
    # REMOVED (Oct 15, 2026, #66): VMM now runs via its module-level
    # MODE_REGISTRY ("VolManagedAlgo [vmm]") after the ticker-discovery
    # fix (required_tickers() -> ["^GSPC"], explicit ^GSPC column
    # selection). The bespoke block was redundant — registry output is
    # bit-identical to the old bespoke ^GSPC computation — and the old
    # registry path was WRONG DATA (silently ran on BIL). See git history
    # for the removed code.

    # ── bespoke: GTT ──
    _do_gtt = not _strategy_filter or "gtt" in _strategy_filter.lower()
    if not _do_gtt:
        print("Skipping GTT bespoke block (single-strategy mode)", flush=True)
    else:
        try:
            from strategy_gtt import GTT_Strategy

            _econ = {}
            for _sid in ["RRSFS", "INDPRO", "UNRATE"]:
                _s = load_fred_with_fallback(_sid)
                if _s is None or _s.dropna().empty:
                    raise ValueError(f"FRED {_sid} unavailable")
                _econ[_sid] = _s
            g = GTT_Strategy()
            res = g.run(prices[["SPY", "BIL"]].ffill(), _econ)
            _rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
            record("GTT_Strategy", (1 + _rets).cumprod(), _rets, res.B, "SPY, BIL", "strategy_gtt.py")
            omitted[:] = [o for o in omitted if o[0] != "GTT_Strategy" and not o[0].startswith("strategy_gtt.")]
        except Exception as e:
            _omit("GTT_Strategy", f"{type(e).__name__}: {str(e)[:140]}")
            print(f"  SKIP GTT_Strategy: {type(e).__name__}: {str(e)[:100]}", flush=True)

    # ── Lazy portfolios: consolidated onto the registry path 2026-10-15 ──
    # (strategy_lazy.py / LAZY_MODE_REGISTRY). The bespoke block below was
    # removed; lazy portfolios now flow through the standard planning loop
    # above like every other strategy (VMM/EAA/merton_rule2 precedent).

    # ── SPY Buy & Hold benchmark row ──
    _spy_px = prices["SPY"].dropna()
    spy_equity = _spy_px / _spy_px.iloc[0]
    _rspy = spy_equity.pct_change().dropna()
    record("SPY Buy & Hold", spy_equity, _rspy, None, "SPY", "")

    # ── final summary table (masterRun25 columns) ──
    print("\n>>> Finalizing Performance Summary...", flush=True)
    # OOM fix (Oct 17, 2026): per-mode equity/weights were released from RAM
    # after checkpointing; stream them back from the records for the summary.
    # Every completed mode has a record (fresh run or --resume alike).
    _n_rec = 0
    if os.path.isdir(_CKPT_RECORDS):
        for _fn in sorted(os.listdir(_CKPT_RECORDS)):
            if not _fn.endswith(".pkl"):
                continue
            try:
                with open(os.path.join(_CKPT_RECORDS, _fn), "rb") as _f:
                    _ckpt_restore_record(pickle.load(_f), _heavy=True)
                _n_rec += 1
            except Exception as _e:
                print(f"!!! finalize: record {_fn} unreadable ({type(_e).__name__}); skipping", flush=True)
    print(f">>> final summary: restored {_n_rec} mode records from checkpoint", flush=True)
    df_summary = pd.DataFrame(results_summary).T
    starts, ends, ytds, one_years = [], [], [], []
    mdd_months, worst_months, compositions = [], [], []
    for strat_name, stats in results_summary.items():
        equity = _EQUITY_BY_STRAT.get(strat_name, None)
        starts.append(stats.get("Start"))
        ends.append(stats.get("End"))
        ytd, one_year = compute_ytd_and_1yr(equity)
        ytds.append(ytd)
        one_years.append(one_year)
        mdd_m, worst_m = monthly_risk_stats(equity)
        mdd_months.append(mdd_m)
        worst_months.append(worst_m)
        if strat_name == "SPY Buy & Hold":
            compositions.append("SPY 100.0%")
        else:
            compositions.append(
                current_composition(
                    _WEIGHTS_BY_EQUITY.get((strat_name, stats.get("_fp")), _WEIGHTS_BY_EQUITY.get(stats.get("_fp")))
                )
            )
    df_summary["Start"] = starts
    df_summary["End"] = ends
    df_summary["YTD"] = ytds
    df_summary["1YR"] = one_years
    df_summary["MaxMonthlyDD"] = mdd_months
    df_summary["WorstMonth"] = worst_months
    df_summary["Current_Composition"] = compositions
    benchmark_stats = compute_stats(spy_equity)
    df_summary["Benchmark_CAGR"] = benchmark_stats.get("CAGR", np.nan)
    df_summary["Benchmark_MaxDD"] = benchmark_stats.get("MaxDD", np.nan)
    df_summary["Tickers_Used"] = df_summary.index.map(strategy_tickers_audit)
    df_summary["File"] = [results_summary[i].get("_file", "") for i in df_summary.index]
    # Flatten tax stats (LT/ST split, turnover) for the CSV
    df_summary["Tax_LT_Pct"] = [results_summary[i].get("_tax", {}).get("lt_pct", np.nan) for i in df_summary.index]
    df_summary["Tax_ST_Pct"] = [results_summary[i].get("_tax", {}).get("st_pct", np.nan) for i in df_summary.index]
    df_summary["Tax_Turnover"] = [
        results_summary[i].get("_tax", {}).get("annual_turnover", np.nan) for i in df_summary.index
    ]
    df_summary["Tax_AvgHoldDays"] = [
        results_summary[i].get("_tax", {}).get("avg_holding_days", np.nan) for i in df_summary.index
    ]
    df_summary = df_summary[
        [
            "File",
            "Start",
            "End",
            "CAGR",
            "MaxDD",
            "Vol",
            "Sharpe",
            "MaxMonthlyDD",
            "WorstMonth",
            "YTD",
            "1YR",
            "Tax_LT_Pct",
            "Tax_ST_Pct",
            "Tax_Turnover",
            "Tax_AvgHoldDays",
            "Benchmark_CAGR",
            "Benchmark_MaxDD",
            "Current_Composition",
            "Tickers_Used",
        ]
    ]
    # Audit columns (appended last so existing column positions are kept)
    df_summary["Missing_Tickers"] = [" ".join(sorted(_MISSING_BY_FILE.get(f, ()))) for f in df_summary["File"]]
    df_summary["Warnings_Logged"] = [_WARN_BY_FILE.get(f, 0) for f in df_summary["File"]]
    df_summary = df_summary.reset_index().rename(columns={"index": "Strategy"})
    df_summary.index = range(1, len(df_summary) + 1)
    df_summary.index.name = "#"

    os.makedirs(os.path.join(HERE, "data"), exist_ok=True)
    out_path = os.path.join(HERE, "data", f"final_summary_report{_shard_suffix}.csv")
    df_summary.to_csv(out_path, index=False)
    print(f"\nWrote {out_path} ({len(df_summary)} runs, {len(omitted)} omitted)", flush=True)

    if equity_store:
        eq_path = os.path.join(HERE, "data", f"equity_curves{_shard_suffix}.parquet")
        pd.DataFrame(equity_store).to_parquet(eq_path)
        print(f"Wrote {eq_path} ({len(equity_store)} curves)", flush=True)
    if omitted:
        om_path = os.path.join(HERE, "data", f"all_strategies_omitted{_shard_suffix}.csv")
        pd.DataFrame(omitted, columns=["label", "reason", "kind"]).to_csv(om_path, index=False)
        print(f"Wrote {om_path}", flush=True)

    # End-of-run data report: per strategy, source(s) and last date used;
    # runs on stale data are marked STALE.
    if _data_used:
        try:
            data_freshness.run_report(
                _data_used, prices, _fresh_rep, out_path=os.path.join(HERE, "data", f"data_report{_shard_suffix}.csv")
            )
        except Exception as _e:  # noqa: BLE001
            print(f"data report failed: {type(_e).__name__}: {_e}", flush=True)

    # move dashboards from data/plots to plots/
    src_plots = os.path.join(HERE, "data", "plots")
    dst_plots = os.path.join(HERE, "plots")
    if os.path.isdir(src_plots):
        os.makedirs(dst_plots, exist_ok=True)
        for fn in os.listdir(src_plots):
            if fn.endswith(".png"):
                shutil.move(os.path.join(src_plots, fn), os.path.join(dst_plots, fn))
        print(f"Moved dashboards to {dst_plots} ({len(os.listdir(dst_plots))} PNGs)", flush=True)

    print("\n" + "=" * 100)
    print("FINAL PERFORMANCE SUMMARY TABLE")
    print("=" * 100)
    print(
        df_summary[["Strategy", "CAGR", "Sharpe", "MaxDD"]].sort_values("Sharpe", ascending=False).head(15).to_string()
    )

    # ── skip accounting: LOUD, never silent (Oct 15, 2026) ──
    n_ran = len(df_summary)
    n_legit = sum(1 for o in omitted if o[2] == "legit")
    n_unexp = sum(1 for o in omitted if o[2] != "legit")
    # Quarantined strategies: in research/sandbox/ under repair, not skipped.
    _qdir = os.path.join(HERE, "research", "sandbox")
    _quarantined = (
        sorted(f for f in os.listdir(_qdir) if f.startswith("strategy_") and f.endswith(".py"))
        if os.path.isdir(_qdir)
        else []
    )
    print("\n" + "=" * 100)
    print(
        f"RUN COMPLETENESS: {n_ran} strategies ran, {len(omitted)} omitted ({n_legit} legitimate, {n_unexp} UNEXPECTED), "
        f"{len(_quarantined)} QUARANTINED (research/sandbox/, under repair — see QUARANTINE.md)"
    )
    print("=" * 100, flush=True)
    if n_legit:
        print("Legitimate omissions (helper modules, explicit opt-outs):", flush=True)
        for label, reason, _ in omitted:
            if _ == "legit":
                print(f"  - {label}: {reason}", flush=True)
    if n_unexp:
        print("\n!!! UNEXPECTED OMISSIONS — THE RUN DID NOT COMPLETE !!!", flush=True)
        for label, reason, _ in omitted:
            if _ != "legit":
                print(f"  !!! {label}: {reason}", flush=True)
        print(
            f"\n!!! {n_unexp} strategies failed; fix the root causes and re-run. A skip-heavy run does not count.",
            flush=True,
        )
        print("!!! Exiting with status 1.", flush=True)
        sys.exit(1)

    # Optional: rebuild website data files from the fresh curves.
    # Pass --rebuild-site to run data/rebuild_site_data.py afterwards.
    # Default off so normal runs aren't slowed.
    if args.rebuild_site:
        print("\n>>> --rebuild-site: regenerating website data files...", flush=True)
        import subprocess

        r = subprocess.run(
            [sys.executable, os.path.join(HERE, "data", "rebuild_site_data.py")],
            cwd=HERE,
        )
        if r.returncode != 0:
            print("!!! rebuild_site_data.py failed", flush=True)
        else:
            print(">>> website data rebuilt.", flush=True)

    # Run provenance completion (Oct 16, 2026): stamped only on the success path.
    _write_run_provenance(
        os.path.join(HERE, "data", "run_provenance.json"),
        run_completed_utc=datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
        n_ran=n_ran,
        n_omitted=len(omitted),
        n_quarantined=len(_quarantined),
        checkpoint_resumed_n=len(_resume_done),
    )


if __name__ == "__main__":
    main()
