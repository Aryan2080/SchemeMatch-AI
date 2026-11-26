# Stage 4B Phase 2 — K-Prototypes Methodology Proposal

**Version:** 1.0  
**Status:** Methodology design only. No Phase 2 execution is authorized.  
**Phase 1 checkpoint:** `5fa71d5d00d39fd2e85ed05fa8631e214c7dada9`.

## 1. Scope and guardrails

The target is the established `GENERAL_CORE3` scope with CORE6 complete-case representation: 463,255 Discovery and 99,255 Validation records. Holdout has 99,373 records and remains sealed. This design did not access Holdout records, assignments, values, or files. It did not read canonical master values, generate matrices, fit an estimator, or inspect saved model outputs.

Fit on Discovery only. Apply frozen models to Validation only under a predeclared assessment. Preserve Stage 1A assignments. Do not infer population scope from `b2i209`. Exclude `mlt`, identifiers, admin codes, sensitive attributes, and contextual variables from clustering inputs.

The five proposed nominal variables are `ownership_form`, `nic_section`, `b2i227`, `b2i222`, and `b2i223`. Phase 1 found no missing or invalid values for these variables in Discovery or Validation. It observed six of seven defined ownership levels, 15 of 21 NIC sections, and two levels for each binary item. Rare levels remain distinct in the primary specification. Flag rare categories and resulting small clusters; never pool, delete, or recode them automatically. Any domain-driven grouping requires a documented decision and separate approval.

Phase 1 definitions: `ownership_form` is the gender-neutral derivation from b2i204; `nic_section` is the nominal NIC-2008 section derived from b2i202a; b2i227 indicates registration under any act/authority (1 yes, 2 no); b2i222 indicates computer use in the last 365 days (1 yes, 2 no); b2i223 indicates internet use in the last 365 days (1 yes, 2 no). All are nominal, not ordered. Exclude b2i209 from the initial model: code 1 was absent and code 2 was about 0.26% in the audited splits. Preserve its corrected questionnaire meaning in documentation only.

## 2. Mixed-data representation

Keep composite keys in a separate aligned sidecar; never pass them to `fit` or `predict`.

| 0-based position | Model column | Type | Representation |
|---:|---|---|---|
| 0 | `receipts_component_sum_rs__scaled` | float64 numeric | Approved CORE6 transform and Discovery-fitted scaler |
| 1 | `employment_total_headcount__scaled` | float64 numeric | Same |
| 2 | `tenure_under_current_owner_at_location__scaled` | float64 numeric | Same |
| 3 | `opex_total_rs__scaled` | float64 numeric | Same |
| 4 | `gross_value_added_market_rs__scaled` | float64 numeric | Signed-log GVA then approved scaler |
| 5 | `fixed_assets_owned_market_value_rs__scaled` | float64 numeric | Approved CORE6 transform and Discovery-fitted scaler |
| 6 | `ownership_form` | nominal categorical | Named Phase 1 category |
| 7 | `nic_section` | nominal categorical | NIC-2008 section label |
| 8 | `b2i227` | nominal categorical | Canonical string code/category |
| 9 | `b2i222` | nominal categorical | Canonical string code/category |
| 10 | `b2i223` | nominal categorical | Canonical string code/category |

Proposed categorical column indices: `[6, 7, 8, 9, 10]`. Assert names, order, dtypes, row count, key alignment, and categorical indices before every fit/prediction. Persist a schema manifest. Use named category strings or original codes as strings. Do not one-hot encode, ordinal-encode, scale, or perform arithmetic on nominal codes. `kmodes==0.12.2` internally maps categories to integer tokens for equality/mismatch calculations only; those tokens do not represent order. Persist the Discovery mapping and reject missing, invalid, or unknown Validation categories. In particular, do not silently accept the package's unknown-category `-1` token.

The package uses a dense mixed input and rejects sparse matrices. Its implementation converts/splits the input, casts numeric columns to float64, and encodes categorical columns internally. Do not persist those temporary internal codes as numeric features.

After separate authorization, use the existing Stage 1B CORE6 Discovery and Validation matrices and their exact-string keys as separate allowlists to attach the five categorical fields. Only retain feature values for approved Discovery or Validation keys. Do not read or query Holdout rows from the split manifest; do not join, hash, or serialize Holdout keys or values. Check one-to-one joins and expected split-specific row counts. The Phase 1 aggregate audit report is not a row-level feature source.

Fit all learned quantities on Discovery. Validation receives frozen numerical transformations, scaler parameters, category map, gamma, and centroids; no refitting or tuning on Validation. A change based on Validation requires a new protocol and approval.

## 3. CORE6 numerical transformation and scaling

Reuse the approved CORE6 pipeline exactly; do not refit or alter it:

1. `receipts_component_sum_rs`: `log1p`, then CORE6 Discovery RobustScaler.
2. `employment_total_headcount`: `log1p`, then CORE6 Discovery RobustScaler.
3. `tenure_under_current_owner_at_location`: `sqrt_nonneg`, then CORE6 Discovery RobustScaler.
4. `opex_total_rs`: `log1p`, then CORE6 Discovery RobustScaler.
5. `gross_value_added_market_rs`: `signed_log1p(x) = sign(x) * log1p(abs(x))`, then CORE6 Discovery RobustScaler. Preserve negatives and zero; no clipping or absolute-value substitution.
6. `fixed_assets_owned_market_value_rs`: `log1p`, then CORE6 Discovery RobustScaler.

Stage 1B documents median/IQR scaling fitted on CORE6 Discovery and applied unchanged to Validation. Prefer the existing scaled CORE6 matrices after their schema/provenance is verified under separate approval. Do not use CORE3 scaler parameters. Fail on non-finite values; never impute or replace missing measurements with zero.

RobustScaler makes IQRs comparable, not variances. K-Prototypes sums squared numeric differences, so features with larger post-scaling spread can still contribute more. Report numeric and categorical objective contributions separately. This is diagnostic; it does not authorize new scaling.

## 4. Gamma and categorical distance weight

For row x and prototype c, the installed package objective is:

`sum_j (x_num,j - c_num,j)^2 + gamma * sum_l I(x_cat,l != c_cat,l)`

`cost_` is the sum of assigned row-to-prototype mixed dissimilarities. Gamma is in squared-scaled-numeric-cost units per categorical mismatch. Increasing gamma increases the influence of mismatches; five categorical fields can contribute up to five mismatch units before multiplication. Raw costs are not comparable across gamma, k, sample size, or representations.

The installed `kmodes==0.12.2` source sets `gamma=None` to `0.5 * mean(std(Xnum, axis=0))`. With existing robust-scaled CORE6 values this is a Discovery-derived heuristic, not a guaranteed balance. Record the resolved value.

Proposed Discovery-only sensitivity grid:

- `gamma_ref = 0.5 * mean_j(std_j(Xnum_Discovery))`, using the six approved scaled numeric Discovery columns and NumPy's population standard deviation convention.
- Test gamma multipliers `{0.5, 1.0, 2.0}` times `gamma_ref`. Freeze the grid before Validation assessment.
- A resource benchmark may calculate its own `gamma_ref` on its Discovery-only sample for that benchmark only; do not substitute that value for full-Discovery gamma.

This grid is sensitivity analysis, not an asserted optimum. Choose among candidates using a predeclared Discovery-only multi-criterion rubric: convergence, separate numeric/categorical cost components, mismatch rates, cluster sizes, seed stability, and profile interpretability. Retain a Pareto set if criteria conflict. Do not choose the smallest unnormalised total cost across gamma or k, and do not repeatedly tune against Validation.

## 5. Candidate k, initialization, and convergence

Proposed k values: `{3, 4, 5, 6, 8}`. This includes the existing numerical CORE6 GA + MiniBatch-refinement reference at k=4, but does not assume k=4 is optimal for mixed data.

Primary initialization: `Cao`; `n_init=1`; `n_jobs=1`; five explicit outer seeds `20261109` through `20261113`. Cao initializes categorical prototypes while the package uses the random state for numeric initial values. Independent one-run-per-seed execution makes each run traceable and avoids internal parallel restarts. Keep runs serial.

Proposed `max_iter=100` (package default). Record `n_iter_` and `epoch_costs_`. In version 0.12.2, stopping occurs when there are no moves, cost fails to decrease, or the iteration limit is reached; there is no K-Means-style numeric tolerance. A stopped run is not automatically successful. The package retries empty initializations, may fall back to random initialization, and during iteration moves a point from a largest cluster to revive an empty cluster. Log retries/fallbacks and final counts. Flag any cluster below 0.5% of fit population or 500 records for investigation; do not automatically delete, merge, or reject it.

## 6. Evaluation

### Discovery diagnostics

For each fit, record combined cost, cost per Discovery record (descriptive only), resolved gamma, iteration/cost trace, convergence state, occupied-cluster count, and cluster sizes/shares. Independently decompose numeric squared-distance and categorical mismatch contributions and verify their sum matches package cost within documented floating-point tolerance.

For each fixed `(k, gamma)`, compare independent seed partitions using all pairwise ARI and NMI on the same Discovery rows. Report each pair and mean, median, minimum, and spread. These are partition-agreement measures, not accuracy. Do not pool different k/gamma configurations as repetitions.

### Validation confirmation

Only after the Discovery shortlist and configuration are frozen, predict labels for the 99,255 Validation records. No centroid update or refit occurs. Report cluster counts/shares, small-cluster flags, and each cluster's five categorical distributions and six numerical profiles.

Proposed mixed-data silhouette: deterministic Validation subsample of 2,000, with pair dissimilarity `sum_j (x_num,j-y_num,j)^2 + gamma * sum_l I(x_cat,l != y_cat,l)`. This custom squared-numeric-plus-Hamming dissimilarity is not standard Euclidean silhouette and is not necessarily a metric. Label it explicitly and do not compare its numeric value directly with existing Euclidean silhouette. Pairwise calculation is quadratic in sample size; use chunking to control memory or omit with a documented reason.

Also report numerical-only Euclidean silhouette on the same Validation subsample for mixed labels and numerical baseline labels. It measures numeric CORE6 separation only, not the K-Prototypes objective. Keep the established baseline metric definition. Report per-cluster category counts/shares and deviations from overall Validation distributions; Jensen–Shannon divergence and Cramér's V may be included with rare-cell cautions. Report numerical original-unit medians and robust quantiles. Label unweighted summaries as sample diagnostics. Any population-level claims require separate approval for survey-design-aware estimators; `mlt` is not a feature and is not a substitute for design-aware standard errors.

### Numerical baseline comparison

Compare with the documented numerical CORE6 GA + MiniBatch-refinement k=4 solution on the exact same Validation population. Use ARI/NMI as agreement only, cluster-size distribution, common numeric-only silhouette, six numerical profiles, and post-hoc profiles for the same five categories. Optionally score both partitions using the same custom mixed Validation dissimilarity at each frozen gamma; this is a shared diagnostic, not either training objective. Never compare raw K-Prototypes cost to K-Means/GA SSE or claim improvement from lower raw cost. Accessing saved GA labels/centroids is a protected artefact read requiring separate approval. Clusters are not scheme eligibility or causal claims. Sensitive attributes remain excluded.

## 7. Experimental protocol and approval gates

| Step | Proposed work | Fit? | Scope / gate |
|---|---|---:|---|
| 1. Representation contract | Schema/category/key assertions and synthetic unit tests that never call an estimator. | No | Project code changes require approval. |
| 2. D/V input verification | Verify Stage 1B D/V inputs and attach category fields through separate D/V key allowlists. | No | Data access and matrix creation require approval. |
| 3. Resource benchmark | 10k Discovery subset; k=4; gamma from Discovery; Cao; seed 20261109; max_iter<=10. | Yes | Explicit fit approval. |
| 4. Controlled pilot | 20k Discovery sample; k=4; gamma multipliers 0.5/1/2; seeds 20261109, 20261110; max_iter=50. Resource/behavior check only. | Yes | Separate pilot approval. |
| 5. Full Discovery screen | 463,255 rows; k={3,4,5,6,8}; gamma multipliers={0.5,1,2}; two seeds; 30 serial fits; max_iter=100. | Yes | Approval after pilot and frozen config. |
| 6. Finalist extension | Select at most two configs by a predeclared Discovery-only rubric; run three remaining seeds for each (up to six fits). | Yes | Separate finalist-fit approval. |
| 7. Validation assessment | Predict with frozen models; no refit or tuning. | No; prediction only | Separate Validation-access/evaluation approval. |
| 8. Baseline comparison | Compare with existing GA+MiniBatch CORE6 k=4 on common Validation rows. | No new fit | Protected baseline artifact read requires approval. |
| 9. Interpretation/report | Descriptive profiles and limitations; no eligibility claims. | No | Profile-data and report-output approval. |

All experiments in the matrix are proposals, not approved executions. Approval of this methodology alone does not authorize any listed step.

## 8. Reproducibility

- Use Python 3.11.9 x64 and the existing `.venv_kprototypes`; no package installation or upgrade.
- Preserve Phase 1 freeze versions: kmodes 0.12.2, NumPy 1.26.4, pandas 2.2.3, SciPy 1.15.3, scikit-learn 1.6.1, PyArrow 17.0.0, and the full environment freeze.
- Schema ID `stage4b_core6_mixed_schema_v1`; transformation ID the existing Stage 1B CORE6 transformation/scaler definition; categorical mapping ID `stage4b_categorical_feature_manifest_v1` plus explicit Discovery mapping.
- Record only hashes for the approved D/V input artifacts actually consumed, schema/config, code revision, and output files. Do not hash canonical master, split manifest, or any Holdout artifact in this stage.
- Record k, gamma multiplier/resolved gamma, init, `n_init`, seed, `n_jobs`, iteration ceiling/termination, category map, feature order/dtypes, transform/scaler version, input hashes, versions, OS/CPU/RAM, wall time, peak RSS, logs, and result checksums.
- Suggested immutable ID: `stage4b_kproto_core6_k{k}_g{gamma_id}_seed{seed}_v1`. Keep model, prototype, keyed labels, config, summary, and logs in versioned Phase 2 locations. Do not overwrite prior runs or write Holdout outputs.

## 9. Open decisions

1. Approve/revise k `{3,4,5,6,8}`.
2. Approve/revise gamma reference and multipliers `{0.5,1,2}`.
3. Confirm rare levels remain separate; no grouping is proposed.
4. Review memory/runtime caps after a separately approved benchmark; hardware capacity has not been measured.
5. Approve the Discovery-only shortlist rubric before Validation prediction.
6. Approve access to existing GA baseline labels/model for comparison.
7. Approve how category fields will be joined using D/V keys without reading or using Holdout assignments.

No matrix, cluster, label, centroid, gamma estimate, benchmark, or model result was generated for this design.
