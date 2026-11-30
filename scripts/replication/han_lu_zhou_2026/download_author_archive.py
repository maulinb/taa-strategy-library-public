"""Download and verify the authors' public Han-Lu-Zhou replication archive.

The Dataverse API is queried at runtime so the script does not hard-code a
mutable numeric file ID. The published MD5 is checked before the archive is
accepted. Extraction is deliberately separate from downloading.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import urllib.request
from pathlib import Path

DATASET_DOI = "10.7910/DVN/7APSCU"
EXPECTED_MD5 = "b490831db8e9d266ce5b50eeeb92ed7e"
FILENAME = "Codes-1.7z"
API_URL = (
    "https://dataverse.harvard.edu/api/datasets/:persistentId/"
    f"?persistentId=doi:{DATASET_DOI}"
)


def download(url: str, destination: Path) -> None:
    request = urllib.request.Request(
        url, headers={"User-Agent": "taa-strategy-library-replication/1.0"}
    )
    with urllib.request.urlopen(request, timeout=120) as response:
        destination.write_bytes(response.read())


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=Path("data/han_lu_zhou_2026"))
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)

    request = urllib.request.Request(API_URL, headers={"User-Agent": "taa-strategy-library/1.0"})
    with urllib.request.urlopen(request, timeout=30) as response:
        metadata = json.load(response)

    files = metadata["data"]["latestVersion"]["files"]
    matches = [item for item in files if item["dataFile"]["filename"] == FILENAME]
    if len(matches) != 1:
        raise RuntimeError(f"Expected one {FILENAME} in Dataverse metadata; found {len(matches)}")
    file_id = matches[0]["dataFile"]["id"]
    archive = args.output_dir / FILENAME
    download(f"https://dataverse.harvard.edu/api/access/datafile/{file_id}", archive)

    digest = hashlib.md5(archive.read_bytes()).hexdigest()
    if digest != EXPECTED_MD5:
        archive.unlink(missing_ok=True)
        raise RuntimeError(f"MD5 mismatch: expected {EXPECTED_MD5}, got {digest}")
    print(f"Verified {archive} (MD5 {digest})")
    print("Extract separately with 7-Zip; do not modify the source archive.")


if __name__ == "__main__":
    main()
