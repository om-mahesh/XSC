#!/usr/bin/env python3
"""Dataset-backed end-to-end compact classifier with SC policy variants."""
from __future__ import annotations

import argparse
import csv
import time
from pathlib import Path

import numpy as np


def macro_f1(y_true: np.ndarray, y_pred: np.ndarray, n_cls: int) -> float:
    f1s = []
    for c in range(n_cls):
        tp = np.sum((y_true == c) & (y_pred == c))
        fp = np.sum((y_true != c) & (y_pred == c))
        fn = np.sum((y_true == c) & (y_pred != c))
        p = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        r = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        f1 = (2 * p * r) / (p + r) if (p + r) > 0 else 0.0
        f1s.append(f1)
    return float(np.mean(f1s))


def load_dataset(task: str, max_test: int) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    if task == "uci_har":
        p = Path("benchmarks/uci_har/processed/uci_har.npz")
        if not p.exists():
            raise FileNotFoundError(
                "Missing benchmarks/uci_har/processed/uci_har.npz (run download/preprocess first)."
            )
        d = np.load(p)
        x_train, y_train = d["x_train"], d["y_train"]
        x_test, y_test = d["x_test"], d["y_test"]
    else:
        from sklearn.datasets import load_digits  # type: ignore
        from sklearn.model_selection import train_test_split  # type: ignore

        ds = load_digits()
        x = (ds.data.astype(np.float32) / 16.0).clip(0.0, 1.0)
        y = ds.target.astype(np.int64)
        x_train, x_test, y_train, y_test = train_test_split(
            x, y, test_size=0.25, random_state=2026, stratify=y
        )

    if max_test > 0 and len(x_test) > max_test:
        x_test = x_test[:max_test]
        y_test = y_test[:max_test]
    return x_train, y_train, x_test, y_test


def build_nonnegative_prototype_model(x_train: np.ndarray, y_train: np.ndarray) -> np.ndarray:
    n_cls = int(y_train.max()) + 1
    w = np.zeros((n_cls, x_train.shape[1]), dtype=np.float32)
    for c in range(n_cls):
        idx = np.where(y_train == c)[0]
        if len(idx) == 0:
            continue
        w[c] = x_train[idx].mean(axis=0)
    # Normalize each class vector to avoid scale domination.
    den = np.maximum(w.sum(axis=1, keepdims=True), 1e-8)
    w = (w / den).clip(0.0, 1.0)
    return w


def exact_scc(bits_a: np.ndarray, bits_b: np.ndarray) -> float:
    pa = bits_a.mean()
    pb = bits_b.mean()
    pab = (bits_a & bits_b).mean()
    den = np.sqrt(max(pa * (1 - pa) * pb * (1 - pb), 1e-12))
    return float((pab - pa * pb) / den)


def vdc(n: int) -> float:
    """Van der Corput base-2 radical inverse in [0,1)."""
    x = 0.0
    denom = 1.0
    while n:
        n, r = divmod(n, 2)
        denom *= 2.0
        x += r / denom
    return x


def stochastic_dot(
    x: np.ndarray,
    w: np.ndarray,
    n_bits: int,
    policy: str,
    seed: int,
    theta: float = 0.1,
) -> float:
    rng = np.random.default_rng(seed)
    d = x.shape[0]
    acc = 0.0
    chunk = 32 if policy == "hidden" else 8
    use_shared = policy in ("fixed", "hidden", "xsc", "sobol")

    for start in range(0, n_bits, chunk):
        m = min(chunk, n_bits - start)
        if policy == "sobol":
            # Low-discrepancy driver shared by both streams (upper-bound style baseline).
            u = np.zeros((m, d), dtype=np.float32)
            for i in range(m):
                for j in range(d):
                    # Deterministic offset by feature and seed.
                    u[i, j] = float(vdc((start + i) * (d + 1) + j + seed + 1))
            xb = (u < x).astype(np.uint8)
            wb = (u < w).astype(np.uint8)
        elif use_shared:
            u = rng.random((m, d), dtype=np.float32)
            xb = (u < x).astype(np.uint8)
            wb = (u < w).astype(np.uint8)
        else:
            xb = (rng.random((m, d), dtype=np.float32) < x).astype(np.uint8)
            wb = (rng.random((m, d), dtype=np.float32) < w).astype(np.uint8)

        acc += float((xb & wb).sum())

        if policy in ("hidden", "xsc"):
            scc = abs(exact_scc(xb.ravel(), wb.ravel()))
            if scc > theta:
                use_shared = False
            else:
                use_shared = True

    # Unipolar estimator of summed products.
    return acc / float(n_bits)


def predict_policy(
    x: np.ndarray, w: np.ndarray, n_bits: int, policy: str, seed: int
) -> np.ndarray:
    n_samp = x.shape[0]
    n_cls = w.shape[0]
    out = np.zeros((n_samp, n_cls), dtype=np.float32)
    for i in range(n_samp):
        for c in range(n_cls):
            if policy == "deterministic":
                out[i, c] = float(np.dot(x[i], w[c]))
            else:
                out[i, c] = stochastic_dot(x[i], w[c], n_bits, policy, seed + i * 131 + c * 17)
    return out.argmax(axis=1)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--task", choices=["digits", "uci_har"], default="digits")
    ap.add_argument("--bits", nargs="+", type=int, default=[32, 64, 128, 256])
    ap.add_argument("--max-test", type=int, default=300)
    ap.add_argument(
        "--policies",
        default="deterministic,fixed,hidden,xsc",
        help="Comma-separated list from deterministic,fixed,hidden,xsc,sobol.",
    )
    ap.add_argument(
        "--out",
        type=Path,
        default=Path("results/task/task_inference_metrics.csv"),
    )
    args = ap.parse_args()

    x_train, y_train, x_test, y_test = load_dataset(args.task, args.max_test)
    w = build_nonnegative_prototype_model(x_train, y_train)
    n_cls = int(y_train.max()) + 1

    rows = []
    policies = [p.strip() for p in args.policies.split(",") if p.strip()]
    for bits in args.bits:
        for pol in policies:
            t0 = time.perf_counter()
            pred = predict_policy(x_test, w, bits, pol, seed=2026 + bits)
            dt = time.perf_counter() - t0
            acc = float((pred == y_test).mean())
            f1 = macro_f1(y_test, pred, n_cls=n_cls)
            rows.append(
                {
                    "task": args.task,
                    "bits": bits,
                    "policy": pol,
                    "n_test": len(y_test),
                    "accuracy": f"{acc:.6f}",
                    "macro_f1": f"{f1:.6f}",
                    "runtime_s": f"{dt:.4f}",
                }
            )
            print(
                f"task={args.task} bits={bits} policy={pol} accuracy={acc:.4f} macro_f1={f1:.4f} runtime={dt:.2f}s"
            )

    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", newline="", encoding="utf-8") as f:
        wtr = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        wtr.writeheader()
        wtr.writerows(rows)
    print(f"Wrote {args.out}")


if __name__ == "__main__":
    main()
