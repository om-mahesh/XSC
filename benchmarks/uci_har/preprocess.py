#!/usr/bin/env python3
"""Preprocess UCI HAR into compact NPZ for fast inference experiments."""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np


def load_txt_matrix(path: Path) -> np.ndarray:
    return np.loadtxt(path, dtype=np.float32)


def load_txt_vector(path: Path) -> np.ndarray:
    return np.loadtxt(path, dtype=np.int64)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--raw-root",
        type=Path,
        default=Path("benchmarks/datasets/uci_har/raw/UCI HAR Dataset"),
    )
    ap.add_argument(
        "--out",
        type=Path,
        default=Path("benchmarks/uci_har/processed/uci_har.npz"),
    )
    ap.add_argument(
        "--clip-features",
        type=int,
        default=64,
        help="Use first N features for edge-feasible compact task.",
    )
    args = ap.parse_args()

    train_x = load_txt_matrix(args.raw_root / "train" / "X_train.txt")
    train_y = load_txt_vector(args.raw_root / "train" / "y_train.txt") - 1
    test_x = load_txt_matrix(args.raw_root / "test" / "X_test.txt")
    test_y = load_txt_vector(args.raw_root / "test" / "y_test.txt") - 1

    n = min(args.clip_features, train_x.shape[1])
    train_x = train_x[:, :n]
    test_x = test_x[:, :n]

    # Min-max normalize to [0,1] for unipolar SC mapping.
    mn = train_x.min(axis=0, keepdims=True)
    mx = train_x.max(axis=0, keepdims=True)
    den = np.where((mx - mn) > 1e-8, (mx - mn), 1.0)
    train_x = (train_x - mn) / den
    test_x = (test_x - mn) / den
    train_x = np.clip(train_x, 0.0, 1.0)
    test_x = np.clip(test_x, 0.0, 1.0)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        args.out,
        x_train=train_x.astype(np.float32),
        y_train=train_y.astype(np.int64),
        x_test=test_x.astype(np.float32),
        y_test=test_y.astype(np.int64),
    )
    print(
        f"Wrote {args.out} with train={train_x.shape} test={test_x.shape} classes={int(train_y.max()+1)}"
    )


if __name__ == "__main__":
    main()
