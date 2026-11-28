"""Regression test: verify strategies still produce known-good outputs.

Loads tests/fixtures/regression_20261015.json, re-runs each strategy on the
same FIXED window (2008-01-01 to 2024-12-31), and compares outputs.

The window is FIXED by design (Maulin's requirement): fixtures must never use a
rolling "present" end date, or numbers drift daily.

Tolerances:
  - CAGR / Sharpe / MaxDD: absolute diff <= 1e-4
  - final equity: absolute diff <= 1e-2
  - trading days: exact match

Frozen data (Nov 8, 2026): the test is hermetic. The price panel is read
from tests/fixtures/regression_panel.parquet (frozen 2008-2024 closes for
the 17 strategies' union tickers, built by tools/freeze_regression_fixtures.py
from the maintained local panel) instead of downloading/merging via
load_prices_with_fallback, whose output depends on the live price file and
on Yahoo's current adjustments. The FRED cache and the two PIT strategies'
inputs (fcfaristocrats_pit, fundamentals_ttm_pit, sp500_ohlcv, sector and
constituent lists) are copied from tests/fixtures/ into data/ ONLY when
absent — a live cache is never overwritten. With those fixtures present the
test makes no network calls and produces identical numbers locally and in CI.

Ticker rule: when a strategy defines required_tickers() (LazyPortfolio),
use find_tickers() + required_tickers() ONLY — do not add
tickers_from_source(), whose class-level DATA_SOURCES list (150 tickers for
LazyPortfolio) would drag every lazy mode's panel down to the latest
first-valid ticker (RSSY, 2024-05-29) and collapse its history to 155 days.

Usage:
    python3 tests/test_regression.py
    python3 -m pytest tests/test_regression.py -v
"""

import importlib
import json
import os
import sys
from pathlib import Path

REPO = Path(__file__).parent.parent
sys.path.insert(0, str(REPO))
os.chdir(REPO)

import pandas as pd

from data_loader import load_prices_with_fallback
from run_all_strategies import find_tickers, tickers_from_source
from utils_plotting import compute_stats

TOL_RATIO = 1e-4
TOL_EQUITY = 1e-2

FIXTURES_DIR = REPO / "tests" / "fixtures"
FROZEN_PANEL = FIXTURES_DIR / "regression_panel.parquet"

# Frozen inputs that live in data/ at runtime (FRED cache + the two PIT
# strategies' caches + Sepp-Lucic's price file + CommDual's daily files).
# Copied from tests/fixtures/ ONLY when absent, so a live cache is never
# overwritten and the test stays hermetic in CI, where these files do not
# exist and would otherwise be rebuilt via FMP/Yahoo (429s, partial data)
# or raise FileNotFoundError. Sizes are the frozen 2008-2024 slices (or
# the slim Sepp-Lucic column slice), not the live files.
_FROZEN_DATA_FILES = (
    "fred_cache.csv",
    "fcfaristocrats_pit.parquet",
    "fundamentals_ttm_pit.parquet",
    "fundamentals_pit_q.csv",
    "sp500_ohlcv.parquet",
    "sp500_sectors.csv",
    "sp500_constituents.csv",
    "taa_prices.csv",
    "DBA_daily.csv",
    "DBB_daily.csv",
    "DBE_daily.csv",
    "DBP_daily.csv",
)


def _ensure_frozen_fixtures():
    """Copy frozen data files into data/ when absent (never overwrite)."""
    import shutil

    data_dir = REPO / "data"
    for name in _FROZEN_DATA_FILES:
        src = FIXTURES_DIR / name
        dst = data_dir / name
        if dst.exists() and dst.stat().st_size > 0:
            continue
        if not src.exists():
            print(f"  [frozen] {name} missing from both data/ and fixtures — skipping", flush=True)
            continue
        shutil.copy2(src, dst)
        print(f"  [frozen] copied {name} into data/ (was absent)", flush=True)


def _strategy_tickers(algo, cls):
    """Tickers a strategy needs: find + required, plus class sources.

    When required_tickers() is non-empty (LazyPortfolio), its tickers are
    authoritative — tickers_from_source() is skipped, because the class-level
    DATA_SOURCES list would otherwise swamp the panel with 150 tickers and
    truncate the strategy's history to the latest first-valid ticker.
    """
    try:
        tk = find_tickers(algo)
    except Exception:
        tk = set()
    req = set()
    if hasattr(algo, "required_tickers") and callable(algo.required_tickers):
        try:
            req = set(algo.required_tickers())
        except Exception:
            pass
    tk |= req
    if not req:
        try:
            tk |= tickers_from_source(cls)
        except Exception:
            pass
    return {t for t in tk if t not in _NON_TICKERS and "/" not in t and str(t).strip() != ""}


_NON_TICKERS = {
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
    "W-FRI",
    "W-WED",
    "Y",
    "L1",
    "L2",
    "L3",
    "K",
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
    "SBG",
    "TNX",
    "VIX",
    "VIX3M",
    "SPX",
    "SCGDX",
    "CASH",
    "GLD/TLT",
    "SPY/IEF",
    "VNQ/IEF",
    "IEF/TIP/BIL",
    "ME",
    "D",
    "M",
    "A",
    "N",
    "N/A",
    "DATE",
    "Q",
    "W",
    "H",
    "S",
    "MS",
    "QS",
    "YS",
    "QE",
    "YE",
    "B",
    "C",
    "BH",
    "CB",
    "SM",
    "SMS",
}

# module -> class name mapping
CLASS_MAP = {
    "strategy_dga:dga": "DividendGrowthAllocation",
    "strategy_haa3:haa_simple_spy": "HybridAssetAllocation",
    "strategy_haa3:haa_standard": "HybridAssetAllocation",
    "strategy_gem4:gem_classic": "GEMExact",
    "strategy_merton_rule:merton1_standard": "MertonRule1Algo",
    "strategy_merton_rule2:merton2_standard": "MertonQCStyleAlgo",
    "strategy_lazy:MATANA": "LazyPortfolio",
    "strategy_lazy:S&P 500": "LazyPortfolio",
    "strategy_lazy:Total Stock Market": "LazyPortfolio",
    "strategy_commdualmom:commdual_x3_m3_dual": "CommDualMom",
    "strategy_sepplucic:sepplucic_american": "SeppLucic",
    "strategy_sepplucic:sepplucic_european": "SeppLucic",
    "strategy_sepplucic:sepplucic_tsmom": "SeppLucic",
    "strategy_fiveasset:fiveasset_standard": "FiveAssetMomentumRotation",
    "strategy_fcfaristocrats:fcfaristocrats": "FCFAristocrats",
    "strategy_accruals:accruals_long": "Accruals",
    "strategy_richman2026:richman_base": "Richman2026",
    "strategy_sentiment_canary:sentiment_vote": "SentimentCanary",
}


def load_fixture():
    # Re-baselined Nov 8, 2026 on frozen fixtures (see module docstring).
    # The Oct 15, 2026 file is kept in git history for the audit trail.
    path = REPO / "tests" / "fixtures" / "regression_20261108.json"
    with open(path) as f:
        return json.load(f)


def build_panel(fixture, keys):
    """Build the shared price panel for the given strategy keys."""
    window = fixture["window"]
    union = set()
    specs = {}
    for key in keys:
        mod_name, mode = key.split(":", 1)
        cls_name = CLASS_MAP[key]
        mod = importlib.import_module(mod_name)
        cls = getattr(mod, cls_name)
        algo = cls.from_registry(mode)
        tk = _strategy_tickers(algo, cls)
        is_pit = bool(getattr(algo, "PIT_MANAGED_UNIVERSE", False))
        if not tk and is_pit:
            tk = {"SPY"}
        specs[key] = (algo, tk, is_pit)
        union |= tk
    union = sorted(t for t in union if t.upper() != "CASH")
    if FROZEN_PANEL.exists():
        prices = pd.read_parquet(FROZEN_PANEL)
        prices = prices[[c for c in union if c in prices.columns]]
    else:
        prices = load_prices_with_fallback(union, force_local=False)
    prices = prices[prices.index.dayofweek < 5]
    prices = prices.loc[window["start"] : window["end"]]
    return prices, specs


def run_self_loading(algo):
    """For strategies that ignore the panel and load their own data."""
    res = algo.run()
    equity = res.equity
    if isinstance(equity, pd.DataFrame):
        equity = equity.iloc[:, 0]
    return equity


def run_one(algo, cols, prices, window_end):
    sub = prices[[c for c in cols if c in prices.columns]].dropna(axis=1, how="all")
    if sub.shape[1] < 1:
        raise ValueError("insufficient data (no tickers)")
    if not getattr(algo, "PIT_MANAGED_UNIVERSE", False):
        sub = sub.dropna(axis=0, how="any")
    if len(sub) < 120:
        raise ValueError(f"insufficient common history ({len(sub)} rows)")
    res = algo.run(sub)
    B = res.B
    X = res.X.reindex(B.index)
    _missing = [c for c in B.columns if c not in X.columns]
    if _missing:
        _add = prices.reindex(X.index)[[c for c in _missing if c in prices.columns]]
        if not _add.empty:
            X = pd.concat([X, _add], axis=1)
    for _cc in [c for c in B.columns if c.upper() == "CASH" and c not in X.columns]:
        X[_cc] = 1.0
    rets = (B.shift(1) * (X - 1)).sum(axis=1).dropna()
    if len(rets) < 30:
        raise ValueError(f"equity too short ({len(rets)})")
    equity = (1 + rets).cumprod()
    return equity.loc[:window_end]


def check_close(name, actual, expected, tol):
    if expected is None and actual is None:
        return True, ""
    if expected is None or actual is None:
        return False, f"{name}: expected={expected} actual={actual}"
    if abs(actual - expected) <= tol:
        return True, ""
    return False, f"{name}: expected={expected:.6f} actual={actual:.6f} diff={abs(actual - expected):.2e}"


def test_regression():
    _ensure_frozen_fixtures()
    fixture = load_fixture()
    window = fixture["window"]
    assert window["start"] == "2008-01-01" and window["end"] == "2024-12-31", f"Fixture window changed! {window}"
    strategies = fixture["strategies"]
    keys = [k for k, v in strategies.items() if "error" not in v]

    passed, failed = [], []

    # Phase 1: self-loading strategies FIRST.
    # These read from mutable shared files (taa_prices.csv, DB*_daily.csv).
    # build_panel() below downloads/merges into taa_prices.csv, which would
    # perturb their inputs. Run them before any downloads happen.
    self_loading_keys = []
    panel_keys = []
    for key in keys:
        mod_name, mode = key.split(":", 1)
        cls_name = CLASS_MAP[key]
        mod = importlib.import_module(mod_name)
        cls = getattr(mod, cls_name)
        algo = cls.from_registry(mode)
        tk = _strategy_tickers(algo, cls)
        is_pit = bool(getattr(algo, "PIT_MANAGED_UNIVERSE", False))
        if not tk and not is_pit:
            self_loading_keys.append(key)
        else:
            panel_keys.append(key)

    print(f"Phase 1: {len(self_loading_keys)} self-loading strategies (before any downloads)...")
    for key in self_loading_keys:
        expected = strategies[key]
        mod_name, mode = key.split(":", 1)
        cls = getattr(importlib.import_module(mod_name), CLASS_MAP[key])
        algo = cls.from_registry(mode)
        ok, problems, actual = _check_one(key, expected, algo, None, window, self_loading=True)
        _report(key, ok, problems, passed, failed)

    # Phase 2: panel-based strategies.
    print(f"\nPhase 2: building panel for {len(panel_keys)} strategies...")
    prices, specs = build_panel(fixture, panel_keys)
    for key in panel_keys:
        expected = strategies[key]
        algo, tk, is_pit = specs[key]
        ok, problems, actual = _check_one(key, expected, algo, tk, window, self_loading=False, prices=prices)
        _report(key, ok, problems, passed, failed)

    print(f"\n{len(passed)} passed, {len(failed)} failed out of {len(keys)}")
    # Fail loudly if any checks failed — don't silently return results.
    # (Without this assert, pytest reports PASS even when checks fail.)
    assert not failed, f"{len(failed)} regression checks failed: {[k for k, _ in failed]}"
    return passed, failed


def _check_one(key, expected, algo, tk, window, self_loading, prices=None):
    """Run one strategy and compare against fixture. Returns (ok, problems, actual)."""
    try:
        if self_loading:
            equity = run_self_loading(algo).loc[: window["end"]]
        else:
            equity = run_one(algo, tk, prices, window["end"])
        stats = compute_stats(equity)
        actual = {
            "cagr": float(stats["CAGR"]),
            "sharpe": float(stats["Sharpe"]),
            "maxdd": float(stats["MaxDD"]),
            "final_equity": float(equity.iloc[-1]),
            "trading_days": int(len(equity)),
        }
        problems = []
        for metric, tol in [
            ("cagr", TOL_RATIO),
            ("sharpe", TOL_RATIO),
            ("maxdd", TOL_RATIO),
            ("final_equity", TOL_EQUITY),
        ]:
            ok, msg = check_close(metric, actual[metric], expected[metric], tol)
            if not ok:
                problems.append(msg)
        if actual["trading_days"] != expected["trading_days"]:
            problems.append(f"trading_days: expected={expected['trading_days']} actual={actual['trading_days']}")
        return (len(problems) == 0), problems, actual
    except Exception as e:
        return False, [f"RUN ERROR: {type(e).__name__}: {str(e)[:150]}"], None


def _report(key, ok, problems, passed, failed):
    if ok:
        passed.append(key)
        print(f"  PASS {key}")
    else:
        failed.append((key, problems))
        print(f"  FAIL {key}")
        for p in problems:
            print(f"       {p}")


if __name__ == "__main__":
    passed, failed = test_regression()
    sys.exit(1 if failed else 0)
