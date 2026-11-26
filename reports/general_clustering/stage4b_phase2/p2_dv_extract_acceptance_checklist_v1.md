# P2-DV Split-Only Categorical Extract Acceptance Checklist

**Use:** Complete only after a provider supplies the two requested extracts and provenance report.  
**Current status:** NOT STARTED — no extracts received or accessed.  
**Authorization:** This checklist does not authorize data access, extraction, or representation construction. A separate explicit task authorization is required before Member 1 opens or validates delivered data.

## A. Handover package completeness

- [ ] Provider supplied `discovery_categorical_v1.parquet`.
- [ ] Provider supplied `validation_categorical_v1.parquet`.
- [ ] Provider supplied a provenance report identifying the responsible preparation process and source.
- [ ] Provider documented the exact retrieval mechanism and split-boundary enforcement for each file.
- [ ] Provider supplied Discovery and Validation output checksums only.
- [ ] Provenance contains no Holdout rows, keys, assignments, counts, distributions, hashes, or other Holdout-derived information.

**If any item is missing:** Reject the handover as incomplete. Do not open the data until access has separate authorization.

## B. Source-access safety gate

Review the provider's evidence before opening either extract:

- [ ] Each split is already physically/source-restricted or retrieved through an existing row-addressable mechanism that guarantees target-only payload access.
- [ ] Discovery retrieval did not scan or read Holdout records or keys.
- [ ] Validation retrieval did not scan or read Holdout records or keys.
- [ ] Lookups were restricted to the corresponding approved split key allowlist.
- [ ] No full-population table was materialized before filtering.
- [ ] No full raw CSV scan occurred.
- [ ] No index was created by scanning the full raw CSV or canonical master.
- [ ] Stage 1A split manifest was not opened or queried.
- [ ] No Holdout-derived information appears in the extract or provider report.

**Gate result:** [ ] PASS — proceed only under separate explicit acceptance authorization.  [ ] FAIL — stop and report the source-access blocker.

## C. Schema and split count checks

Check each split file independently. Required columns in exact order:

1. `establishment_key`
2. `ownership_form`
3. `nic_section`
4. `b2i227`
5. `b2i222`
6. `b2i223`

### Discovery file

- [ ] Exact six columns; no extras or omissions.
- [ ] Actual row count is 463,255.
- [ ] `establishment_key` uses exact string dtype/values per provider serialization contract.
- [ ] All five categorical fields are string-valued nominal categories.

### Validation file

- [ ] Exact six columns; no extras or omissions.
- [ ] Actual row count is 99,255.
- [ ] `establishment_key` uses exact string dtype/values per provider serialization contract.
- [ ] All five categorical fields are string-valued nominal categories.

Record actual counts and dtype evidence in the acceptance record. Do not combine the two files before independent validation.

## D. Key integrity and split isolation

Perform these checks separately for Discovery and Validation, using the corresponding approved split allowlist only after that access is explicitly authorized:

- [ ] Every key is an exact, non-empty string; no whitespace-only keys.
- [ ] Keys were not cast, stripped, normalized, reconstructed, or otherwise changed.
- [ ] No duplicate key exists within the extract.
- [ ] Extract key membership exactly matches that split's approved allowlist.
- [ ] No missing or additional keys.
- [ ] Row count agrees with the split-specific expected count.
- [ ] Categorical-to-key association is one-to-one and original row ordering is preserved where required.
- [ ] Discovery and Validation keys/rows remain separate; no cross-split mixing occurred.
- [ ] No Holdout key is read, compared, joined, queried, hashed, or reported.

Never place keys among the eleven mixed model features. Keep each key sidecar separate.

## E. Categorical semantics and vocabulary

Check mapping provenance against `reports/general_clustering/stage4b_phase1/stage4b_categorical_feature_manifest_v1.csv`, the Phase 1 audit report, and the approved NIC crosswalk:

- [ ] `ownership_form` is derived from `b2i204` using the documented gender-neutral mapping (codes 1/2/3 → `PROPRIETARY`; remaining documented codes retain their approved named labels).
- [ ] `nic_section` is derived from `b2i202a` through the documented NIC-2008 division-to-section crosswalk.
- [ ] `b2i227` uses the documented registration semantics (1 = Yes; 2 = No).
- [ ] `b2i222` uses the documented computer-use semantics (1 = Yes; 2 = No).
- [ ] `b2i223` uses the documented internet-use semantics (1 = Yes; 2 = No).
- [ ] Numeric-looking codes remain nominal strings; no ordinal interpretation or numeric arithmetic was applied.
- [ ] No category was invented, automatically pooled, or silently recoded.
- [ ] `b2i209`, `b2i210`, sensitive/contextual attributes, administrative fields, and `mlt` are absent.
- [ ] No category value is missing, empty, invalid, or outside the approved Phase 1 mapping.
- [ ] Missing/invalid values cause rejection and review; no imputation or fallback is used.

### Frozen Discovery vocabulary and Validation check

- [ ] Build the accepted categorical vocabulary from valid observed Discovery values under the Phase 1 mapping only.
- [ ] Do not add categories based on Validation observations.
- [ ] Validate Validation against the frozen Discovery vocabulary independently, feature by feature.
- [ ] Reject any unknown Validation category and report only the feature and unseen category needed for review; do not encode, pool, or silently accept it.
- [ ] Do not inspect Holdout to explain an unknown category.

## F. Numerical input and mixed representation checks (later authorized P2-DV step)

Only after the categorical extracts pass the source and data acceptance gates, and only under separate explicit authorization:

- [ ] Use the existing Stage 1B CORE6 split-specific numerical matrices without refitting or changing transformations/scalers.
- [ ] Verify six ordered numerical features, `float64` dtype, and finite values.
- [ ] Verify CORE6 Discovery-fitted scaler provenance, frozen Validation application, and signed-log1p GVA metadata.
- [ ] Join each split independently by its exact-string key sidecar and verify one-to-one alignment.
- [ ] Construct separate representations in the exact 11-feature order from the committed P2-REP schema.
- [ ] Validate each representation with the committed P2-REP contract; check no missing/empty/unknown categories, no duplicate/missing/additional keys, expected counts, and unchanged numerical values.
- [ ] Report Discovery and Validation categorical distributions separately without using them to alter the frozen mapping.
- [ ] Hash only approved Discovery/Validation outputs after construction; do not hash protected or Holdout artifacts.

No gamma calculation, model fit/predict, clustering, or optimization is part of acceptance.

## G. Decision record

- [ ] ACCEPT — source evidence, schema, counts, key integrity, semantics, and frozen vocabulary checks pass.
- [ ] REJECT — any source-boundary, schema, count, key, semantic, missingness, or unknown-category check fails.
- [ ] BLOCKED — provenance is insufficient to establish safe split-restricted access.

Record the decision, reviewer, date, evidence filenames, split-specific results, and unresolved issues in a separate authorized acceptance report. Do not include real keys or Holdout-derived details.

## Stop rule

Do not open or validate provider extracts under this document alone. If the provenance cannot prove the no-Holdout/no-full-scan requirements, do not proceed; request a compliant split-only source or separate authorization for source preparation.
