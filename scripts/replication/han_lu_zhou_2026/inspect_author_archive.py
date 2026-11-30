"""Extract the verified Han-Lu-Zhou archive and summarize MATLAB contents."""
from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

import py7zr
from scipy.io import loadmat

ARCHIVE_NAME = "Codes-1.7z"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--data-dir", type=Path, default=Path("data/han_lu_zhou_2026")
    )
    args = parser.parse_args()
    archive = args.data_dir / ARCHIVE_NAME
    if not archive.is_file():
        raise FileNotFoundError(
            f"Verified archive not found: {archive}. Run download_author_archive.py first."
        )

    extracted = args.data_dir / "extracted"
    extracted.mkdir(parents=True, exist_ok=True)
    with py7zr.SevenZipFile(archive, mode="r") as bundle:
        bundle.extractall(path=extracted)

    source_copy = args.data_dir / "author_source"
    source_copy.mkdir(parents=True, exist_ok=True)
    for source_path in extracted.rglob("*.m"):
        destination = source_copy / source_path.relative_to(extracted)
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source_path, destination)

    extracted_files = [
        {
            "path": str(file.relative_to(extracted)),
            "suffix": file.suffix.lower(),
            "size_bytes": file.stat().st_size,
        }
        for file in sorted(extracted.rglob("*"))
        if file.is_file()
    ]
    report = []
    for mat_path in sorted(extracted.rglob("*.mat")):
        variables = loadmat(mat_path, squeeze_me=True, struct_as_record=False)
        summary = {}
        for key, value in variables.items():
            if key.startswith("__"):
                continue
            shape = getattr(value, "shape", None)
            entry = {
                "shape": list(shape) if shape is not None else None,
                "dtype": str(getattr(value, "dtype", type(value).__name__)),
            }
            if key in {"varnames", "date"}:
                entry["preview"] = [str(item) for item in value.reshape(-1)[:16]]
                entry["tail"] = [str(item) for item in value.reshape(-1)[-3:]]
            summary[key] = entry
        report.append({"file": str(mat_path.relative_to(extracted)), "variables": summary})

    if not report:
        raise RuntimeError("No MATLAB .mat files found in the authors' archive.")
    output = args.data_dir / "archive_inventory.json"
    inventory = {"files": extracted_files, "matlab_data": report}
    output.write_text(json.dumps(inventory, indent=2), encoding="utf-8")
    print(json.dumps(inventory, indent=2))
    print(f"Inventory written to {output}")


if __name__ == "__main__":
    main()
