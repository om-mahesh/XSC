#!/usr/bin/env python3
"""Download and extract UCI HAR dataset."""
from __future__ import annotations

import argparse
import urllib.error
import urllib.request
import zipfile
from pathlib import Path


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--url",
        default="https://archive.ics.uci.edu/ml/machine-learning-databases/00240/UCI%20HAR%20Dataset.zip",
    )
    ap.add_argument(
        "--out-dir",
        type=Path,
        default=Path("benchmarks/datasets/uci_har/raw"),
    )
    args = ap.parse_args()

    args.out_dir.mkdir(parents=True, exist_ok=True)
    zip_path = args.out_dir / "uci_har.zip"
    candidates = [
        args.url,
        # Public mirrors used only when UCI host is flaky.
        "https://github.com/guillaume-chevalier/LSTM-Human-Activity-Recognition/raw/master/data/UCI%20HAR%20Dataset.zip",
        "https://raw.githubusercontent.com/guillaume-chevalier/LSTM-Human-Activity-Recognition/master/data/UCI%20HAR%20Dataset.zip",
    ]
    last_err = None
    for url in candidates:
        try:
            print(f"Downloading {url} -> {zip_path}")
            urllib.request.urlretrieve(url, zip_path)
            print("Download succeeded.")
            break
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError) as exc:
            last_err = exc
            print(f"Download failed for {url}: {exc}")
    else:
        raise SystemExit(f"All download URLs failed: {last_err}")

    print(f"Extracting {zip_path}")
    with zipfile.ZipFile(zip_path, "r") as zf:
        zf.extractall(args.out_dir)
    print("Done.")


if __name__ == "__main__":
    main()
