# XSC Artifact Reconstruction (Current)

This project is executed with a phase runner plus standalone scripts for long experiments.

## Primary run command

Windows host:

```bash
python scripts/run_all_phases.py --with-hidden-sim
```

This runs phases 0..8 and includes the full hidden-policy matrix (`id=0..23`).

## Key reproducibility outputs

- `artifact/env_manifest.json`
- `artifact/final_sanity.json`
- `gem5/results/benchmark_matrix_v2.csv`
- `gem5/results/benchmark_matrix_v2_hidden_full.csv`
- `results/phase2_hidden_baseline_report_full.csv`
- `results/estimator_precision_ablation.csv`
- `results/estimator_precision_synth.csv`
- `results/cross_platform_trend.csv`
- `results/hw_cost/block_breakdown.csv`
- `results/task/uci_har_metrics.csv`
- `results/baseline_semantic_host_check.csv`

## Optional targeted reruns

```bash
python scripts/phase3_estimator_validation.py
python scripts/phase4_target_cycles.py
python scripts/phase5_dataset_task.py
python scripts/phase6_hw_breakdown.py
python scripts/submission_readiness_audit.py
```

## Determinism and safety notes

- Outputs are written under `results/`, `gem5/results/`, and `artifact/`.
- Host semantic equivalence checks are in `results/baseline_semantic_host_check.csv`.
- Paper macros are generated into `paper/phase*_metrics.tex` and consumed by `paper/main.tex`.
