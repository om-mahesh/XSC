PY ?= python
ROOT := ..
LOG_DIR := $(ROOT)/artifact/run_logs

.PHONY: all phase0 phase1 phase2 phase3 phase4 phase5 phase6 phase7 phase8

all: phase0 phase1 phase2 phase3 phase4 phase5 phase6 phase7 phase8

$(LOG_DIR):
	mkdir -p "$(LOG_DIR)"

phase0: | $(LOG_DIR)
	$(PY) "$(ROOT)/scripts/gen_env_manifest.py" | tee "$(LOG_DIR)/phase0.log"

phase1: | $(LOG_DIR)
	$(PY) "$(ROOT)/gem5/run_benchmark_matrix_v2.py" --modes xsc,base_ref,base_opt --range 0 23 --csv "$(ROOT)/gem5/results/benchmark_matrix_v2.csv" | tee "$(LOG_DIR)/phase1_matrix.log"
	$(PY) "$(ROOT)/scripts/validate_semantic_equivalence.py" --csv "$(ROOT)/gem5/results/benchmark_matrix_v2.csv" --out "$(ROOT)/results/baseline_semantic_checksums.csv" | tee "$(LOG_DIR)/phase1_semantic.log"

phase2: | $(LOG_DIR)
	$(PY) "$(ROOT)/scripts/phase2_hidden_policy.py" | tee "$(LOG_DIR)/phase2.log"

phase3: | $(LOG_DIR)
	$(PY) "$(ROOT)/scripts/phase3_estimator_validation.py" | tee "$(LOG_DIR)/phase3.log"

phase4: | $(LOG_DIR)
	$(PY) "$(ROOT)/scripts/phase4_target_cycles.py" | tee "$(LOG_DIR)/phase4.log"

phase5: | $(LOG_DIR)
	$(PY) "$(ROOT)/scripts/phase5_dataset_task.py" | tee "$(LOG_DIR)/phase5.log"

phase6: | $(LOG_DIR)
	$(PY) "$(ROOT)/scripts/phase6_hw_breakdown.py" | tee "$(LOG_DIR)/phase6.log"

phase7: | $(LOG_DIR)
	$(PY) "$(ROOT)/scripts/phase7_claim_audit.py" | tee "$(LOG_DIR)/phase7.log"

phase8: | $(LOG_DIR)
	$(PY) "$(ROOT)/scripts/phase8_package_artifact.py" | tee "$(LOG_DIR)/phase8.log"
