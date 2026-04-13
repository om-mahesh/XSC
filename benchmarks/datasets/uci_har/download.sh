#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")"/../../.. && pwd)"
DATA_DIR="$ROOT_DIR/benchmarks/datasets/uci_har/raw"
mkdir -p "$DATA_DIR"

ZIP_URL="https://archive.ics.uci.edu/ml/machine-learning-databases/00240/UCI%20HAR%20Dataset.zip"
ZIP_PATH="$DATA_DIR/uci_har.zip"

echo "[uci_har] downloading: $ZIP_URL"
if command -v curl >/dev/null 2>&1; then
  curl -L "$ZIP_URL" -o "$ZIP_PATH"
elif command -v wget >/dev/null 2>&1; then
  wget -O "$ZIP_PATH" "$ZIP_URL"
else
  echo "ERROR: need curl or wget to download dataset" >&2
  exit 1
fi

echo "[uci_har] unzip to $DATA_DIR"
python - "$ZIP_PATH" <<'PY'
import sys
import zipfile
from pathlib import Path

zip_path = Path(sys.argv[1])
data_dir = zip_path.parent
with zipfile.ZipFile(zip_path, "r") as zf:
    zf.extractall(data_dir)
print(f"Extracted {zip_path} -> {data_dir}")
PY

echo "[uci_har] done"
