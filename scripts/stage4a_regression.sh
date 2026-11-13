#!/usr/bin/env bash
# Stage 4A regression: one test file per subprocess, serial, no xdist.
set -u
cd /d/Unsupervised
LOG="$1"
PY=".venv/Scripts/python.exe"
export TMPDIR=/d/tmp TMP=/d/tmp TEMP=/d/tmp
# Deliberate file order; Stage 4A tests already run and recorded.
FILES=(
  tests/test_aggregation_contracts.py
  tests/test_cleaned_profile.py
  tests/test_clustering_synthetic.py
  tests/test_core3_tenure_hybrid.py
  tests/test_core6_bias_assessment.py
  tests/test_fi_heterogeneity.py
  tests/test_fi_option_b_c_design.py
  tests/test_fi_option_b_c_refinement.py
  tests/test_fi_option_b_matrix.py
  tests/test_fi_option_b_mbkm.py
  tests/test_fi_option_b_mbkm_notebook.py
  tests/test_fi_option_c.py
  tests/test_fi_option_c_hdbscan_8k.py
  tests/test_fi_option_c_hdbscan_8k_audit.py
  tests/test_fi_option_c_policy_a.py
  tests/test_fi_option_c_readiness_audit.py
  tests/test_fi_research_consolidation.py
  tests/test_final_outputs.py
  tests/test_general_clustering_matrices.py
  tests/test_general_clustering_readiness.py
  tests/test_general_clustering_split.py
  tests/test_general_clustering_stage2b.py
  tests/test_optimization/test_ga.py
  tests/test_optimization/test_objective.py
  tests/test_optimization/test_pso.py
  tests/test_optimization/test_refinement.py
  tests/test_optimization/test_stage3_integration.py
  tests/test_specialist_cohort_reconciliation.py
  tests/test_stage2_1_contracts.py
  tests/test_stage2_2_contracts.py
  tests/test_stage2_mbkm_baseline.py
  tests/test_stage4_preprocessing.py
  tests/test_validation_contracts.py
)
printf "# Continued serial regression at %s\n" "$(date -u +%Y-%m-%dT%H:%M:%SZ)" >> "$LOG"
total=${#FILES[@]}
i=0
for f in "${FILES[@]}"; do
  i=$((i+1))
  start=$(date +%s)
  out=$("$PY" -m pytest "$f" -q --no-header --tb=line -p no:cacheprovider 2>&1)
  rc=$?
  end=$(date +%s)
  summary=$(printf "%s\n" "$out" | tail -2 | head -1 | tr -d '\r')
  # Collect last few error lines on failure
  if [ "$rc" -ne 0 ]; then
    fail_lines=$(printf "%s\n" "$out" | grep -E "^(FAILED|ERROR)" | head -5)
    printf "[%d/%d rc=%d] %s (%ss): %s\n" "$i" "$total" "$rc" "$f" "$((end-start))" "$summary" >> "$LOG"
    printf "%s\n" "$fail_lines" | sed 's/^/        /' >> "$LOG"
  else
    printf "[%d/%d rc=0] %s (%ss): %s\n" "$i" "$total" "$f" "$((end-start))" "$summary" >> "$LOG"
  fi
done
printf "# finished: %s\n" "$(date -u +%Y-%m-%dT%H:%M:%SZ)" >> "$LOG"
