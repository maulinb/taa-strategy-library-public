"""Frozen panel for the 9 Nov 2026 promotions.

The review's /workspace/testdata_snapshot is not on this machine.
tests/fixtures/promote_nov9/ is a frozen Yahoo adjusted-close panel
(through 2026-10-30) plus FRED DFF and DTB3 (through 2026-11-06).
Comparisons set TAA_OFFLINE=1 and read only these files.
"""

from __future__ import annotations

import os

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
FIX = os.path.join(HERE, "fixtures", "promote_nov9")


def load_panel() -> pd.DataFrame:
    prices = pd.read_parquet(os.path.join(FIX, "prices.parquet"))
    prices.index = pd.to_datetime(prices.index).tz_localize(None)
    fred = pd.read_csv(os.path.join(FIX, "fred.csv"), index_col=0, parse_dates=True)
    fred.index = pd.to_datetime(fred.index).tz_localize(None)
    panel = prices.copy()
    for col in ("DFF", "DTB3"):
        series = fred[col].sort_index()
        panel[col] = series.reindex(panel.index.union(series.index)).sort_index().ffill().reindex(panel.index)
    return panel


def place_self_loader_caches() -> None:
    """Write the gitignored data/ caches the folded strategies read.

    fred_cache.csv (SACEMS cash leg) and vix_cache.csv (variable lookback)
    are not committed. The bytes come from the frozen fixture.

    2026-11-10: fred_cache.csv is MERGED, not overwritten. The fixture
    holds only DFF/DTB3; a plain overwrite destroyed the real FRED cache
    (UNRATE + 22 series) and the next runner trial omitted LAA2
    (UNRATE unavailable at plan time, refilled too late by freshness).
    The fixture's columns win on their own dates; every other series
    and date is preserved.
    """
    data = os.path.join(ROOT, "data")
    os.makedirs(data, exist_ok=True)
    fred = pd.read_csv(os.path.join(FIX, "fred.csv"), index_col=0, parse_dates=True)
    fred.index = pd.to_datetime(fred.index)
    target = os.path.join(data, "fred_cache.csv")
    if os.path.exists(target):
        existing = pd.read_csv(target, index_col=0, parse_dates=True)
        existing.index = pd.to_datetime(existing.index)
        merged = existing.copy()
        for col in fred.columns:
            overlap = fred.index.intersection(merged.index)
            merged.loc[overlap, col] = fred.loc[overlap, col]
            missing = fred.loc[~fred.index.isin(merged.index), col]
            if len(missing):
                merged = pd.concat([merged, missing.to_frame()]).sort_index()
        merged.index.name = existing.index.name
        merged.to_csv(target)
    else:
        fred.to_csv(target)
    fred.to_csv(os.path.join(data, "litscan_20261108_fred.csv"))
    prices = pd.read_parquet(os.path.join(FIX, "prices.parquet"))
    vix = prices["^VIX"].dropna().rename("^VIX").reset_index()
    vix.columns = ["Date", "^VIX"]
    vix.to_csv(os.path.join(data, "vix_cache.csv"), index=False)


def assert_close(tag: str, result, *, net=None) -> None:
    """Equity and weights match the sandbox capture to 1e-9."""
    expected_dir = os.path.join(FIX, "expected")
    got_b = result.B.copy()
    got_b.index = pd.to_datetime(got_b.index).tz_localize(None)
    exp_b = pd.read_parquet(os.path.join(expected_dir, f"{tag}_B.parquet"))
    exp_b.index = pd.to_datetime(exp_b.index).tz_localize(None)
    got_b, exp_b = got_b.align(exp_b, join="outer", axis=None)
    if list(got_b.columns) != list(exp_b.columns):
        raise AssertionError(f"{tag} columns {list(got_b.columns)} != {list(exp_b.columns)}")
    b_diff = (got_b.astype(float) - exp_b.astype(float)).abs()
    # NaN equals NaN: a pair of missing weights is not a difference.
    b_diff = b_diff.where(~(got_b.isna() & exp_b.isna()), 0.0)
    b_max = float(b_diff.max().max())
    if not (b_max <= 1e-9):
        raise AssertionError(f"{tag} weights max abs diff {b_max}")

    got_eq = pd.Series(result.equity, index=pd.to_datetime(result.B.index).tz_localize(None), name="equity")
    exp_eq = pd.read_parquet(os.path.join(expected_dir, f"{tag}_equity.parquet"))["equity"]
    exp_eq.index = pd.to_datetime(exp_eq.index).tz_localize(None)
    both = pd.concat([got_eq.rename("g"), exp_eq.rename("e")], axis=1)
    eq_diff = (both["g"] - both["e"]).abs()
    eq_diff = eq_diff.where(~(both["g"].isna() & both["e"].isna()), 0.0)
    eq_max = float(eq_diff.max())
    if not (eq_max <= 1e-9):
        raise AssertionError(f"{tag} equity max abs diff {eq_max}")
    print(f"{tag}: weights {b_max:.3e} equity {eq_max:.3e}")

    if net is not None:
        got_net = pd.Series(net.to_numpy(), index=pd.to_datetime(net.index).tz_localize(None))
        exp_net = pd.read_parquet(os.path.join(expected_dir, f"{tag}_net.parquet"))["net"]
        exp_net.index = pd.to_datetime(exp_net.index).tz_localize(None)
        nb = pd.concat([got_net.rename("g"), exp_net.rename("e")], axis=1)
        n_diff = (nb["g"] - nb["e"]).abs()
        n_diff = n_diff.where(~(nb["g"].isna() & nb["e"].isna()), 0.0)
        n_max = float(n_diff.max())
        if not (n_max <= 1e-9):
            raise AssertionError(f"{tag} net returns max abs diff {n_max}")
        print(f"{tag}: net {n_max:.3e}")
