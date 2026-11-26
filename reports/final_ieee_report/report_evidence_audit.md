# SchemeMatch IEEE Report — Evidence Audit

**Prepared:** 2026-11-18. **Repository:** `D:\Unsupervised` at HEAD `ff3c0fa` (branch `master`, verified from `.git/HEAD` and `.git/logs/HEAD`).
**Method:** read-only inspection via file listing and staging. No repository file was modified, staged in git, or committed. No model was fitted or predicted. No Holdout feature data was opened. Backend and frontend code were executed **only on sandbox copies** (fresh SQLite database in a temporary folder) to verify behaviour.

Status vocabulary used below: **Verified** (implemented and checked in this audit) · **Implemented, not independently verified** (project records only) · **Partial** · **Planned** · **Not implemented** · **Contradicted** (project claim not reproduced).

## 1. Evidence matrix

| Report topic | Evidence path(s) | Implemented functionality | Verification evidence | Status |
|---|---|---|---|---|
| Data integration | `README.md`; `reports/integration/stage2_2_promotion_report.md` | 712,651 × 200 master, Stage 2.2 promoted with SHA archive | README states 69/69 tests passing; not re-run | Implemented, not independently verified |
| Population scopes | `reports/general_clustering/stage1a_scope_counts.csv`; `readiness/population_scope_reconciliation.csv` | 4 exclusive scopes, priority FI → NON_MARKET → GENERAL_CORE3 → OUT | Counts sum to 712,651; weighted sum matches total | Verified (from records) |
| Cohorts / selection bias | `readiness/core3_core6_cohort_reconciliation.csv`; `preprocessing/core3_selection_bias_assessment.md`; `*/weighted_coverage.csv` | CORE_3 689,744; CORE_6 667,520; nested; bias assessment | Reconciliation file flags all `matches_expected=True` | Verified (from records) |
| Feature definitions | `readiness/core3_feature_manifest.csv`, `core6_feature_manifest.csv`; `stage1b_matrix_preparation_v1.md` | 6 numeric features; log1p / sqrt / signed_log1p + RobustScaler fit on Discovery | Manifest text quoted in Table II | Verified (from records) |
| Splits / Holdout seal | `stage1a_split_counts.csv`; `stage1b_row_counts_reconciliation.csv` | 70/15/15; Holdout matrices "not built" | Row-count reconciliation; stage reports assert seal | Verified (from records) |
| MiniBatch K-Means baseline | `src/schememmatch/clustering.py`; `baselines/stage2_minibatch_kmeans_baseline_v1.md`; `stage2_k_selection_summary.csv` | 70 fits, multi-seed ARI, frozen-centroid Validation | Metrics CSV; Stage 2B diagnostics | Verified (from records); runs are patience-terminated, not tolerance-converged |
| PSO / GA | `src/optimization/{pso,ga,objective,refinement}.py`; `optimization/stage3_pso_ga_optimization_v1.md` | Centroid search on 15k sample + MBKM refinement | Per-run table; stability CSV | Verified (from records); all searches stopped at max_iter |
| Optuna/TPE | `optimization/tpe/stage4a_tpe_minibatch_optimization_v1.md`; `stage4a_four_way_comparison.csv`; closure audit | 50 trials/track; 5-parameter space | 62/100 trials penalized by MemoryError (closure audit) | Verified (from records) |
| Mixed representation | `stage4b_phase2/p2_dv/v2/p2_dv_representation_manifest_v2.json`; `p2_dv_validation_report_v2.md`; `stage4b_phase1/stage4b_categorical_feature_manifest_v1.csv` | 11 features, categorical indices [6..10], frozen vocabulary | Validation report: PASS | Verified (from records) |
| K-Prototypes pilot | `p2_bench/*_result.json`, `*_report.md`, `resource_monitor.json` | One 10k-row Discovery fit, k=4, Cao, max_iter=10 | iteration_limit_reached=true; exit code null; peak memory unavailable | Partial (feasibility only; not converged) |
| Process telemetry | `src/schememmatch/process_telemetry.py`; `p2_bench_provenance_telemetry_remediation_v1.md`; commit `ff3c0fa` | Supervisor + PSAPI working-set telemetry | Report states 32 passed / 0 failed / 0 skipped; not re-run | Implemented, not independently verified; **not integrated** into any runner |
| FI specialist segmentation | `reports/research/financial_intermediation_executive_summary.md` | Option B MBKM k=3; Option C Gower+HDBSCAN on 8k sample | Summary tables | Verified (from records) |
| Scheme catalogue | `backend/backend/app/seed/schemes_data.py` | 18 schemes (16 Central, 2 State), 1 source each, 1–4 documents | Parsed in sandbox: counts, dates 2022-11-01..2024-07-01, 16 domains | Verified (code); citations **not** re-verified against official documents |
| Eligibility rules | `seed/rules_data.py`; `rules/engine.py`, `operators.py`, `types.py` | 37 rules (35 mandatory); 14 operators defined, 7 used; 3-state resolution | Parsed in sandbox; diagnostic tests pass | Verified, with encoding gaps (§3) |
| Matching / ranking | `services/eligibility_service.py::get_recommendations` | Sort by status then passed-count; no similarity score | Code read; sandbox run | Verified |
| Database | `models/*.py`; shipped `schemematch.db` | 13 tables (README says 12) | Shipped DB inspected read-only: 13 tables, **all empty** | Verified (schema); shipped DB not seeded |
| Backend API | `api/*.py`, `main.py` | Auth, profiles, schemes, eligibility, integration, admin | Sandbox: health OK, 18 schemes via API, login OK, recommendations for 5 profiles | Verified (sandbox) |
| Backend tests | `backend/backend/tests/*.py`; `backend/docs/TEST_REPORT.md` | 4 modules | As shipped: SyntaxError at `test_rule_engine.py:62`; 3/4 modules fail collection; catalogue 3 passed. Diagnostic copy with 1-line fix: 17/17 passed | **Contradicted** (TEST_REPORT claims 100% pass) |
| Frontend | `backend/frontend/src/**` | React 18 + TS + Vite + Tailwind, 5 views | `tsc && vite build` succeeded in sandbox; bundle names identical to committed `dist/` | Verified (builds) |
| Frontend ↔ API | `src/services/api.ts`; pages | Pages import bundled `defaultSchemes`/scenarios; only criterion modal calls API | Playwright run: only request = `GET /api/eligibility/criterion-results/101` → **401** | Not implemented (UI uses static data) |
| ML ↔ application integration | `api/integration.py`; `services/member1_adapter.py`; `schemas/member1.py`; `docs/MEMBER1_INTEGRATION_CONTRACT.md` | Ingest endpoint creates immutable profile version | Sandbox POST with synthetic payload → HTTP 200 | Partial: endpoint works; no exporter from pipeline; semantics mismatch (§3) |
| Deployment | — | No deployment configuration found | — | Not implemented |

## 2. Numbers used in the paper and their sources

| Value in paper | Source file |
|---|---|
| 712,651 × 200 | `README.md` (Stage 2.2 section) |
| 25,897 / 4,466 / 679,959 / 2,329 and percentages | `stage1a_scope_counts.csv` |
| 689,744 (96.79% / 96.54% wtd); 667,520 (93.67% / 92.75% wtd); 22,907; 45,131 | `core3_core6_cohort_reconciliation.csv`; `weighted_coverage.csv` files |
| ~87% SHG / ~87% NIC-K among CORE_3 exclusions | `core3_selection_bias_assessment.md` §4.2 |
| 475,971 / 101,994 / 101,994; 463,255 / 99,255 / 99,373 | `stage1a_split_counts.csv`; `stage1b_row_counts_reconciliation.csv` |
| Stage 2 silhouettes / ARIs / min-cluster 18,884 | `stage2_k_selection_summary.csv`; baseline report §§3–9 |
| Validation ARI 0.540 / 0.445; SMD 0.078 / 0.039; dominant share 36–63% | `stage2b_validation_diagnostics_v1.md` §§2, 7, 9 |
| All 70 runs STOPPED_BY_PATIENCE, max 61 iterations | Stage 2B §5 |
| PSO/GA hyperparameters, 15k sample, penalty definition | Stage 3 report §§1, 3 |
| Table IV values | `stage4a_four_way_comparison.csv` |
| GA min seed-pair ARI 0.865 | `stage3_stability_per_algo_track.csv` |
| Search closes ≈91–99.5% of the gap (GA) | Stage 3 report §9 correction note (Stage 4A closure audit) |
| TPE settings; 37/50 and 25/50 penalized trials | Stage 4A report §§2–3 |
| CORE_3 k=5 PSO profile medians | Stage 3 report §7 |
| Mixed feature order, indices, row counts | P2-DV v2 manifest and validation report |
| Categorical meanings (b2i227 registration, b2i222 computer, b2i223 internet) | `stage4b_categorical_feature_manifest_v1.csv`; `reports/audit/variable_semantic_verification.csv` |
| P2-BENCH config/cost/sizes/timings/γ | `*_result.json`, `*_report.md` |
| FI Option B/C numbers | FI executive summary |
| 32 passed telemetry tests | telemetry remediation report line 77 |
| 18 schemes, 37 rules, operator counts, dates, domains | sandbox parse of `schemes_data.py` / `rules_data.py` |
| Sandbox outcome counts (Fig. 5) | `e2e_sandbox_results.txt` (this audit, sandbox run) |

## 3. Discrepancies and risks found

1. **Backend tests do not run as shipped.** `tests/test_rule_engine.py` line 62 uses `assert X := ...` (invalid syntax). `test_evaluator.py` and `test_member1_integration.py` import from it via `backend.tests.test_rule_engine`, so they fail too. `TEST_REPORT.md`'s "PASSED (100%)" is not reproducible without a fix.
2. **Frontend is not connected to the backend.** Pages render bundled sample data (5 schemes in `defaultSchemes`; hand-written scenario cards). The criterion modal's API call has no auth token and gets 401. The admin "rule sandbox" re-implements 4 operators in the browser.
3. **No real ML → application hand-off.** No exporter exists. Seed cluster names ("Cluster 3: Rural Agro-Processing Micro Units", etc.), confidence scores and `model_version="KMeans-ASUSE2025-v1"` are illustrative. The contract also names "Agglomerative" clustering, which the pipeline does not implement.
4. **Contract semantics differ from the verified codebook.** The contract describes `b2i227`/`b2i222`/`b2i223` as assistance received, books of accounts and statutory registration. The codebook gives registration, computer use and internet use. The contract's `ownership_form` uses `PROPRIETARY_MALE/FEMALE`, while the pipeline's is gender-neutral by rule.
5. **Rule-encoding gaps.** There are no OR groups, so Stand-Up India "SC/ST or woman" is stored as two optional rules and is not enforced. `SISFS_NEW_INCORPORATION` uses `tenure_under_current_owner_at_location` as an incorporation-age proxy, contrary to the contract's own semantic rule 1. The adapter copies receipts into `annual_turnover_rs` when no previous version exists (no rule reads that field today).
6. **Sandbox outcomes vs TEST_REPORT.** Profile 1: Stand-Up India is ELIGIBLE (report: NEEDS_VERIFICATION). Profile 5: Startup India Seed Fund is ELIGIBLE (report: NEEDS_VERIFICATION). Profile 1 is ELIGIBLE for 11 of 18 schemes.
7. **Scheme freshness.** `CLCSS_TECH` is seeded as active. A news report of a Ministry of MSME circular (KNN India) states that CLCS-TUS operated until 31 Mar 2020 and accepts no new applications. The whole catalogue needs official re-verification.
8. **Shipped database is empty** (13 tables, 0 rows). It is seeded only on first application start.
9. **README table count** says 12 tables; the code defines 13.
10. **Root README** still says "Clustering is explicitly out of scope at this stage", which is out of date relative to the Stage 2–4B reports.

## 4. Claim classification used in the paper

- **Implemented and verified:** data scopes/cohorts/splits (records reconcile); backend rule engine and API (sandbox); frontend build; ingestion endpoint (synthetic payload).
- **Implemented, not independently verified:** 69/69 data tests; 32/32 telemetry tests; all model metrics (taken from the project's own reports, with SHA records).
- **Partially implemented:** K-Prototypes (one non-converged pilot); ML–application integration (endpoint only); scheme verification (citations recorded, not re-verified).
- **Planned:** TPE-K-Prototypes, candidate-model comparison, Holdout evaluation, exporter, client–API binding, OR rule groups, deployment.
- **Not implemented:** end-to-end flow with real segment outputs; deployment; similarity-based ranking.

## 5. Placeholders left in the paper

- Co-author name(s): `[Co-author name(s) — VERIFY FROM PROJECT RECORDS]`
- Supervisor name/title: two `[... — VERIFY FROM PROJECT RECORDS]` placeholders (author block and Acknowledgment).
- The first author's name (Banda Venkata Sai Aryan) comes from the user's own profile and matches the git author "Aryan". The department and institution likewise come from the user's profile. Both should be confirmed before submission.

## 6. Access boundaries respected

No Holdout features, hashes or derived values were accessed. Holdout **key counts** appear only as already recorded in reconciliation reports. No `.joblib` was deserialized. P2-BENCH was not rerun. No benchmark or model fit was executed. Sandbox execution was limited to the backend web application, its unit tests and the frontend build.
