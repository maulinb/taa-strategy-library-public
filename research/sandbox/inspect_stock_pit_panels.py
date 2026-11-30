"""Inspect the tracked stock PIT pickle schema without exposing observations."""
from __future__ import annotations

import pickle
import sys
from pathlib import Path

import pandas as pd


def describe(value, label="root", depth=0):
    prefix = "  " * depth
    print(f"{prefix}{label}: {type(value).__name__}")
    if isinstance(value, pd.DataFrame):
        print(f"{prefix}  shape={value.shape}")
        print(f"{prefix}  columns={list(value.columns)[:80]}")
        if len(value.index):
            try:
                print(f"{prefix}  index_min={value.index.min()} index_max={value.index.max()}")
            except Exception:
                pass
        print(f"{prefix}  dtype_counts={value.dtypes.astype(str).value_counts().to_dict()}")
    elif isinstance(value, pd.Series):
        print(f"{prefix}  shape={value.shape} name={value.name!r}")
        print(f"{prefix}  dtype={value.dtype}")
    elif isinstance(value, dict):
        print(f"{prefix}  keys_sample={list(value.keys())[:8]}")
        if depth < 4:
            for key, child in list(value.items())[:3]:
                describe(child, repr(key), depth + 1)
    elif isinstance(value, (list, tuple)):
        print(f"{prefix}  length={len(value)}")
        if depth < 2 and value:
            describe(value[0], "first_item", depth + 1)
    else:
        print(f"{prefix}  repr={repr(value)[:240]}")


def inspect_file(path: str) -> None:
    file_path = Path(path)
    print(f"\nFILE={file_path} bytes={file_path.stat().st_size:,}")
    if file_path.suffix.lower() in {".parquet", ".pq"}:
        value = pd.read_parquet(file_path)
    elif file_path.suffix.lower() in {".pkl", ".pickle"}:
        with file_path.open("rb") as handle:
            value = pickle.load(handle)
    else:
        value = pd.read_csv(file_path, nrows=5)
    describe(value)
    if isinstance(value, dict) and isinstance(value.get("entries"), dict):
        print("  share-panel candidates:")
        shown = 0
        for cache_key, entry in value["entries"].items():
            if not isinstance(entry, dict):
                continue
            for field, panel in entry.items():
                if "share" in str(field).lower() and isinstance(panel, pd.DataFrame):
                    print(f"    cache_field={field!r} cache_key={str(cache_key)[:180]}")
                    describe(panel, label="shares_panel", depth=2)
                    shown += 1
                    if shown >= 3:
                        return


if __name__ == "__main__":
    paths = sys.argv[1:] or ["data/stock_pit_panels.pkl"]
    for path in paths:
        inspect_file(path)
