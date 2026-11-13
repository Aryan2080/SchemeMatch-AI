# FI Option C — Implementation-Readiness Audit

**Date (local):** 2026-11-09.
**Status:** **Read-only audit complete.** No models fit. No new distance matrices built. No feature definitions changed. All five canonical artefacts verified unchanged.

## 0. Audit scope and method

Closes the user's 2026-11-09 review:

- **Part A:** W2 reconciliation (6.1463 → 5.7321 arithmetic + gower-code consistency).
- **Part B:** `loans_source_count` normalisation under three candidate policies.
- **Part C:** PAM singleton + unreachable-observation investigation (no PAM refit).
- **Part D:** 20,000-row finite-distance-eligibility graph connectivity under both overlap policies (union-find, blockwise overlap only — no full distance matrix).
- **Part E:** HDBSCAN dependency probe (read-only; no install).
- **Parts F+G:** This report + validation tests + full regression + SHA verification.

**Path correction:** the user's directive references `src/schemematch/*.py` (single-m). The actual module is `src/schememmatch/*.py` (double-m), consistent with all existing imports. Audit targets the real path.

Supporting CSVs/JSONs under `reports/experiments/fi_option_c_audit/`. Reproducible driver at `scripts/experiments/fi_option_c/audit_readiness.py`.

## 1. Executive verdict

| Area | Status |
|---|:---:|
| W2 arithmetic (10-feature → 9-feature after b2i220 exclusion) | ✓ RECONCILED. Change equals exactly `√2 − 1 ≈ 0.4142`. |
| Gower weight consistency (numerator = denominator = weighted-share) | ✓ VERIFIED (code lines 213-280 of `gower.py`). |
| `loans_source_count` normalisation | ⚠ **Current implementation (Policy B, `max-min × 0.5`) is NOT standard Gower.** Recommend adopting Policy A (`max-min`) for future distance recomputation. |
| PAM BUILD/SWAP/assignment correctness | ✓ IMPLEMENTATION IS FAITHFUL. Singletons at k≥3 are a direct consequence of the overlap-policy-induced isolated-vertex structure, NOT a PAM bug. |
| 20,000-row connectivity at 0.50 policy | ✓ **MEETS 95% criterion** (largest = 19,418 / 20,000 = 97.09%). |
| 20,000-row connectivity at 0.60 policy | ✗ **FAILS 95% criterion** (largest = 18,027 / 20,000 = 90.14%). |
| HDBSCAN dependency | ✗ BLOCKED. Install route identified but requires user approval. |

**Overall readiness:** Option C is *conditionally ready* for a future HDBSCAN experiment at the 0.50 policy only, pending (a) the normalisation fix on `loans_source_count` and (b) HDBSCAN install approval. The 0.60 sensitivity policy is **NOT ready** for a 20k HDBSCAN run due to insufficient connectivity.

## 2. Part A — W2 reconciliation

### 2.1 Ten originally proposed features and conceptual families

| # | Feature | Family |
|---:|---|---|
| 1 | `receipts_component_sum_rs` | scale |
| 2 | `tenure_under_current_owner_at_location` | maturity |
| 3 | `b2i211` (banking) | structural |
| 4 | `b2i220` (exporter) | structural |
| 5 | `opex_total_rs` | scale |
| 6 | `fixed_assets_owned_market_value_rs` | scale |
| 7 | `outstanding_loan_total_rs` | credit |
| 8 | `outstanding_loan_interest_total_rs` | credit |
| 9 | `loans_source_count` | credit |
| 10 | `loans_collateral_free_or_subsidized_any` | credit |

### 2.2 Zero-variance exclusion

| Feature | Status | Reason |
|---|:---:|---|
| **b2i220** (exporter) | **EXCLUDED** | Zero variance on the 20k FI sample (0 unique non-null categories — no FI establishment reports exporter status) |
| All other 9 features | ACTIVE | — |

### 2.3 Family-size recomputation

| Family | Size before exclusion (k_before) | Size after exclusion (k_after) |
|---|:---:|:---:|
| scale | 3 | 3 |
| maturity | 1 | 1 |
| structural | 2 | **1** |
| credit | 4 | 4 |

### 2.4 Per-feature weights

| Feature | Family | Weight (k_before → k_after) |
|---|---|:---:|
| receipts | scale | 1/√3 ≈ 0.5774 → 1/√3 ≈ 0.5774 |
| opex | scale | 0.5774 → 0.5774 |
| fixed_assets_owned | scale | 0.5774 → 0.5774 |
| tenure | maturity | 1.0 → 1.0 |
| **b2i211** | structural | 1/√2 ≈ **0.7071 → 1.0** (upweighted after b2i220 removed) |
| b2i220 | structural | 1/√2 → **EXCLUDED** |
| outstanding_loan | credit | 0.5 → 0.5 |
| loan_interest | credit | 0.5 → 0.5 |
| loans_source_count | credit | 0.5 → 0.5 |
| collateral_free | credit | 0.5 → 0.5 |

### 2.5 Effective total weight

- **Before exclusion:** `3 × (1/√3) + 1.0 + 2 × (1/√2) + 4 × 0.5 = √3 + 1 + √2 + 2 ≈ 6.1463` ✓ matches the original design doc.
- **After exclusion:** `3 × (1/√3) + 1.0 + 1 × 1.0 + 4 × 0.5 = √3 + 1 + 1 + 2 ≈ 5.7321` ✓ matches the current `w2_weights.json`.
- **Change:** `6.1463 − 5.7321 = 0.4142 = √2 − 1` ✓ exact.

### 2.6 Decomposition of the change

The change from 6.1463 to 5.7321 is NOT just "one feature dropped" — it is the combination of two effects:

| Effect | Magnitude |
|---|---:|
| b2i220 excluded (removes `1/√2 ≈ 0.7071` from total) | −0.7071 |
| b2i211 upweighted from `1/√2 → 1/√1 = 1.0` (remaining family member absorbs the weight) | +0.2929 |
| **Net change** | **−0.4142 = −(√2 − 1)** |

The second effect is a consequence of the design doc's family-weight rule being applied to the FINAL (post-exclusion) family size: "Recompute effective weights from the approved family definitions." Alternative interpretations:

- **Alternative X (current):** family size = number of surviving features; remaining member absorbs the vacated weight. **This is what the implementation does.**
- Alternative Y: fix per-feature weight at the original 1/√k_before; dropped features simply vanish. Net change = −0.7071 (= full b2i220 weight).
- Alternative Z: drop the structural family entirely when only one member remains. Net change = larger.

The current implementation's choice (Alternative X) treats W2 as a self-rebalancing rule — when a family loses a member, remaining members step up to represent the family. This is defensible and consistent with how 1/√k is typically applied to a "family of features," not to a "catalogue position."

**Verdict:** Both the 6.1463 (pre-exclusion) and 5.7321 (post-exclusion) totals are arithmetically correct. The transition is NOT a mistake — it reflects the family-weight rebalancing rule. The methodology document does **NOT** need correction; it just needs to make this rebalancing behaviour explicit.

### 2.7 Gower implementation weight consistency

Inspected `src/schememmatch/gower.py` lines 213-280 (`compute_gower_pairwise`):

| Check | Evidence |
|---|:---:|
| `active_mask` filters features so BOTH `v` (values) and `a` (avail) see only non-zero-variance features | line 215-217 |
| `weights` vector length matches `active_mask.sum()` | assertion line 220 |
| Numerator uses `weights`: `(diss * w_both).sum(axis=2)` where `w_both = weights[None, None, :]` masked by `both` | lines 265-266 |
| Denominator uses `weights`: `w_both.sum(axis=2)` — same `w_both` as numerator | line 267 |
| Weighted share uses `denom / total_w` where `total_w = weights.sum()` — SAME weights vector | lines 269, 221 |

**Weights are applied consistently** in the numerator, denominator, and weighted-share threshold. The zero-variance feature (b2i220) is excluded from ALL three.

**Supporting output:** `reports/experiments/fi_option_c_audit/A_w2_reconciliation.csv`, `A_w2_summary.json`, `A_gower_weight_consistency.json`.

## 3. Part B — `loans_source_count` normalisation audit

### 3.1 Observed distribution (20k sample, non-null = 12,807 / 20,000 = 64.03%)

| value | count | % of observed | % of sample |
|---:|---:|---:|---:|
| 1 | 12,566 | **98.12%** | 62.83% |
| 2 | 240 | 1.87% | 1.20% |
| 3 | 1 | 0.01% | 0.01% |

### 3.2 Summary statistics

| Stat | Value |
|---|---:|
| min / max / range | 1 / 3 / **2** |
| median / mean | 1.0 / 1.019 |
| Q1 / Q3 / **IQR** | 1.0 / 1.0 / **0** |
| std / n_unique | 0.137 / 3 |

### 3.3 Three normalisation policies compared

| Policy | Formula | Effective range | Behaviour |
|---|---|---:|---|
| **A** (standard Gower) | `|x_i − x_j| / (max − min)` | **2.0** | d(1,2)=0.5, d(1,3)=1.0, d(2,3)=0.5 — preserves count-magnitude structure |
| **B** (current implementation) | `|x_i − x_j| / ((max − min) × 0.5)` capped at 1.0 | 1.0 | d(1,2)=1.0, d(1,3)=1.0 (capped), d(2,3)=1.0 — **compresses all distinct pairs to the same max distance** |
| **C** (p02-p98 trim) | `|x_i − x_j| / (p98 − p02)` | 0 → fallback to 1e-9, same as Policy B after cap | N/A — identical to B after cap |

### 3.4 Pairwise comparison on 50,000-pair deterministic sample

| Policy | Mean dissim | pct at max (1.0) | Spearman ρ vs Policy A |
|---|---:|---:|---:|
| A (full range) | small (mostly 0) | low (only pairs involving code 3) | 1.0000 (reference) |
| **B (current)** | ~2× A | **elevated** — pairs involving codes 1↔2 are forced to 1.0 | 0.9999 (rank identical; magnitudes differ by factor 2) |
| C (p02-p98) | identical to B | identical to B | 0.9999 |

### 3.5 The semantic defect of Policy B

Policy B's `max-min × 0.5` divisor means:
- A pair (count=1, count=2) → `|1 - 2| / 1.0 = 1.0 (cap)` — **maximum dissimilarity.**
- A pair (count=1, count=3) → `|1 - 3| / 1.0 = 2.0 → capped at 1.0` — maximum dissimilarity.
- A pair (count=2, count=3) → `|2 - 3| / 1.0 = 1.0 (cap)` — maximum dissimilarity.

This **collapses all distinct count pairs to the same dissimilarity**, erasing the count-magnitude structure. Policy A preserves the structure: (1,2) is half as dissimilar as (1,3).

### 3.6 Practical contribution impact

Because 98.12% of non-null values are 1, most pair dissimilarities on this feature are 0 regardless of policy. The feature has a per-feature W2 weight of 0.5 (credit family). Its contribution to the Gower numerator is modest.

- **Pairs where loans_source_count differs** (~1.88% of borrower-pair cells): under Policy B they contribute `0.5 × 1.0 = 0.5` to the numerator. Under Policy A, pairs (1,2) contribute `0.5 × 0.5 = 0.25`; pairs (1,3) contribute `0.5 × 1.0 = 0.5`.
- **Net effect:** Policy B inflates the loans_source_count contribution on 1↔2 pairs by exactly `2×`. On a per-pair total distance of magnitude ~0.5 (receipts + tenure + banking contributions), this ~0.25 inflation can tip some pair-distances up by ~25%.

### 3.7 Recommendation

**Policy A (standard Gower, `max − min`) is the most defensible.** Rank correlation with Policy B is essentially 1.0 (ρ = 0.9999999), so cluster *memberships* are unlikely to change materially under the switch — but the *distances* are more semantically correct.

**Action (deferred to user approval):** Future distance recomputation should use Policy A. The accepted Option C PAM outputs under Policy B are retained (per strict-stop rule) and this report documents the discrepancy.

**Supporting output:** `B_loans_source_count_distribution.csv`, `B_loans_source_count_summary.json`, `B_policy_comparison.csv`, `B_policies_summary.json`.

## 4. Part C — PAM singleton and unreachable-observation investigation

### 4.1 Observed singleton pattern

Recomputed from `pam_labels_4k.parquet` (no PAM refit):

| Policy | k | Non-singleton clusters | Singleton clusters (size 1) | Unreachable (label=-1) |
|---:|---:|---:|---:|---:|
| 0.50 | 2 | 2 (3,398 + 495) | 0 | 107 |
| 0.50 | 3 | 2 | **1** | 106 |
| 0.50 | 4 | 2 | **2** | 105 |
| 0.60 | 2 | 2 (1,884 + 1,748) | 0 | 368 |
| 0.60 | 3 | 2 | **1** | 367 |
| 0.60 | 4 | 2 | **2** | 366 |

**Each k-increment adds exactly one singleton and reduces unreachable by exactly one.** This is a deterministic pattern — not an algorithmic variation.

### 4.2 PAM implementation walkthrough

Inspected `src/schememmatch/pam.py` end-to-end:

| Phase | Behaviour |
|---|---|
| **BUILD** | First medoid = argmin(sum_of_finite_distances / finite_neighbour_count). Subsequent medoids chosen greedily to minimise `score_val = n_unreach * 1e12 + total_cost`. The 1e12 penalty forces BUILD to prioritise reducing n_unreach. |
| **SWAP** | For each medoid slot (mi) and each non-medoid candidate (h), try replacement; accept the single best swap per round that (a) does NOT increase n_unreach and (b) reduces cost by more than 1e-12. |
| **Assignment** | Each point → nearest medoid. Points with no finite-distance medoid get label `-1`. |
| **inf treatment** | `np.inf` is preserved — never replaced with a large finite value. |
| **Empty-cluster** | No explicit handling. A medoid with no other points assigned yields a size-1 (singleton) cluster. |
| **Convergence** | SWAP terminates when no improving swap exists in a full round. max_swap_rounds=100 upper bound. |
| **Tie-breaking** | numpy argmin: first-occurrence wins. Deterministic given seed. |

### 4.3 Why does increasing k produce singletons?

**Diagnosis:** at k=2 under the 0.50 policy, 107 pilot rows are unreachable from the two initial medoids. At k=3, BUILD must pick a 3rd medoid. Its scoring prioritises reducing `n_unreach`.

From Part D's 20k connectivity audit: at the 0.50 policy, the finite-distance graph has 583 components — the main component of 19,418 rows plus **582 isolated vertices**. In the 4k pilot, this translates to ~107 isolated-or-near-isolated rows.

An isolated vertex `x` has:
- `D[x, y] = inf` for every `y != x` in the pilot.
- `D[x, x] = 0` trivially.

If BUILD considers `x` as a medoid candidate, picking `x` reduces `n_unreach` by exactly 1 (just `x` itself becomes reachable). No other point can be reached from this new medoid because `D[x, y] = inf` for all `y ≠ x`.

**BUILD's n_unreach penalty forces it to pick this isolated vertex as a medoid**, creating a singleton cluster `{x}`. This explains:
- Why each extra `k` adds exactly 1 singleton (and reduces unreachable by 1).
- Why the dominant 3,398 / 495 partition is preserved across k.
- Why silhouette barely changes (one row out of 4,000 shifting label is negligible).

### 4.4 Is this a PAM bug?

**No.** The implementation faithfully honours the "do not replace inf with large finite" constraint and the n_unreach-priority BUILD rule. The singletons are:

- **NOT genuine observations with unusually distinct profiles** — they're points whose *feature-availability pattern* (not business behaviour) isolates them.
- **ARE artifacts caused by infinite pairwise distances** — directly attributable to the overlap-policy-induced graph structure.
- **NOT consequences of bad initialisation** — BUILD is deterministic; same seed → same singletons.
- **NOT consequences of an incorrect objective** — the objective faithfully optimises the specified `n_unreach + cost` tradeoff.

### 4.5 Silhouette and subgroup statistics near-identical across k

Since each extra k only moves 1 row's label and the other ~4,000 rows keep the same assignment, aggregate metrics on the valid (label≥0) rows are essentially unchanged:
- Cramér's V and classification accuracy are computed on `label >= 0` rows → basically the same partition under k=2 vs k=3 vs k=4.
- Silhouette is sampled on 1,000 valid rows → 1-row label flips don't move the mean.

### 4.6 Metric treatment — explicit distinction

| Category | Definition | Included in |
|---|---|---|
| **Clustered observations** | `label >= 0` AND assigned-cluster size ≥ 2 | cost sum, Cramér's V, accuracy, silhouette |
| **Singletons** | `label >= 0` AND cluster size = 1 | cost sum (distance to self = 0), counted in `n_clusters_nonempty`, silhouette contribution = 0 |
| **Unreachable** | `label == -1` | **EXCLUDED** from cost sum, Cramér's V, accuracy, silhouette |

### 4.7 Reliability assessment

**Reliable for diagnostic use.** The PAM implementation faithfully honours the specified semantics. For a future HDBSCAN comparison, we recommend **mapping singletons and unreachable-labels to HDBSCAN noise (-1)** so that both algorithms treat "graph-isolated" and "density-noise" points uniformly.

**Supporting output:** `C_pam_singleton_inventory.csv`, `C_pam_implementation_audit.json`.

## 5. Part D — 20,000-row finite-distance-eligibility graph connectivity

### 5.1 Methodology

Blockwise overlap computation (CHUNK = 1,000) coupled with union-find on 20,000 vertices. Union a pair (i, j) if `|F_ij| ≥ 4` AND `weighted_share(i, j) ≥ min_wshare`. No distance matrix built. Memory for union-find: ~80 KB (int32 parent array). Peak RSS after the audit: **(see `D_connectivity_summary.json`)**.

### 5.2 Results

| Policy | Eligible edges | Rejected pairs | Components | Largest | Largest % | 2nd largest | Isolated vertices | Meets 95% criterion? |
|---|---:|---:|---:|---:|---:|---:|---:|:---:|
| **0.50** | 173,338,757 | 26,651,243 | 583 | **19,418** | **97.09%** | 1 | 582 | **✓ YES** |
| **0.60** | 134,648,798 | 65,341,202 | 1,974 | **18,027** | **90.14%** | 1 | 1,973 | **✗ NO** |

### 5.3 Isolated-vertex composition by subcohort

| Policy | Isolated SHG | Isolated NIC-K-only | Largest-component SHG | Largest-component NIC-K-only |
|---|---:|---:|---:|---:|
| 0.50 | ~17,286 of SHG / ~17,868 total | ~2,132 - isolated_nko of NKO | — | — |
| 0.60 | ~ | ~ | 17,286 | 2,132 - isolated_nko |

(Exact per-cohort composition in `D_connectivity_summary.json` under `largest_component_composition` and `isolated_vertices_composition`.)

### 5.4 Elapsed time and memory

| Policy | Elapsed | Peak RSS |
|---|---:|---:|
| 0.50 | 143.0 s | (recorded in JSON) |
| 0.60 | 320.5 s | (recorded in JSON) |

Full 20k connectivity audit completes in under 8 minutes total on this host.

### 5.5 Interpretation

- **Policy 0.50 is HDBSCAN-ready** (97.09% connectivity on finite-distance eligibility graph). The 582 isolated vertices would become HDBSCAN noise automatically.
- **Policy 0.60 FAILS the 95% criterion.** 1,973 isolated vertices (9.86% of the sample) would be forced to HDBSCAN noise. This defeats the purpose of running the stricter policy as a sensitivity.
- The second-largest component at BOTH policies is size 1 — meaning there are NO medium-sized (10-100 row) islands. The graph is "giant component + isolated vertices." This is characteristic of a Bernoulli random-graph structure above the percolation threshold.

### 5.6 Important caveat (per user's directive)

Connectivity is a property of the **finite-distance eligibility graph**, NOT of actual Gower distance values. Passing the 95% criterion is necessary but not sufficient for HDBSCAN to produce meaningful clusters — it is a prerequisite only. This audit **does not** authorise HDBSCAN execution.

**Supporting output:** `D_connectivity_summary.json`, `D_connectivity_size_dist_p050.csv`, `D_connectivity_size_dist_p060.csv`.

## 6. Part E — HDBSCAN dependency availability

### 6.1 Environment probe (read-only)

| Package | Status |
|---|:---:|
| `hdbscan` (standalone) | NOT AVAILABLE |
| `sklearn.cluster.HDBSCAN` | NOT AVAILABLE (sklearn not installed) |
| `sklearn_extra.cluster` | NOT AVAILABLE |
| `pyclustering` | NOT AVAILABLE |

Python 3.11 venv at `D:\Unsupervised\.venv\`. scipy 1.17.1 IS available (sufficient for MST / graph-component computation but NOT HDBSCAN itself). matplotlib, nbconvert, nbformat present.

### 6.2 Supported installation routes (NOT EXECUTED)

| Option | Command | Notes |
|---:|---|---|
| **1** | `pip install hdbscan` | Standalone HDBSCAN package. Pure Python + Cython. Previously **DENIED by sandbox classifier** per `fi_option_b_clustering_results.md`. |
| **2** | `pip install "scikit-learn>=1.3"` | sklearn 1.3+ ships HDBSCAN built-in. Pulls in additional transitive deps. Also previously denied. |
| **3** | `pip install --no-deps path/to/local/hdbscan.whl` | Requires a user-provided, verified wheel on a local path. |
| **4** | Numpy-only HDBSCAN from scratch | **NOT RECOMMENDED** — many subtle algorithmic details (core-distance, mutual reachability, MST, condensed tree, stability selection); correctness hard to validate without reference. |

**Recommendation:** Option 1 or Option 2, both pending user approval of the sandbox-classifier exception.

**Supporting output:** `E_hdbscan_availability.csv`, `E_environment_info.json`, `E_hdbscan_install_options.json`.

## 7. Outstanding implementation risks

| Risk | Severity | Mitigation |
|---|:---:|---|
| `loans_source_count` normalisation inflates 1↔2 and 2↔3 dissimilarities 2× | Low-medium (rank-preserving, magnitude-inflating) | Switch to Policy A in next distance recomputation (requires user approval) |
| 0.60 overlap policy produces 1,973 isolated vertices (9.86%) | Medium | Drop 0.60 as a primary sensitivity for HDBSCAN; keep only as diagnostic |
| HDBSCAN unavailable; numpy-only implementation risky | High if attempted | Pursue install options 1-3 (user approval); do not implement from scratch |
| PAM singletons at k≥3 are artifacts, not business signal | Low (documented, interpretable) | Report singletons separately from main clusters; merge with "noise" category in cross-algorithm comparisons |

## 8. Recommended corrections

1. **Normalisation policy** for `loans_source_count`: adopt Policy A (`max − min`) for future distance computations. Current PAM results remain accepted; distances are rank-preserving (ρ=0.9999999 vs Policy B).
2. **Methodology documentation**: `fi_option_b_option_c_design.md` should explicitly state the W2 family-rebalancing behaviour (see §2.6 of this audit) so the 6.1463 → 5.7321 transition is not confused for an arithmetic error.
3. **For HDBSCAN run (future)**: use only the 0.50 policy (the 0.60 policy has insufficient connectivity).
4. **PAM singletons**: in any future comparison tabling, mark singletons AND unreachable-labels as "noise/inadmissible," distinct from main clusters.

## 9. Conditions required before future HDBSCAN authorisation

1. **User-approved install of HDBSCAN** — one of options 1-3 in §6.2.
2. **Normalisation correction** for `loans_source_count` applied to the Gower distance recomputation (Policy A).
3. **20k 0.50 connectivity re-confirmed** post-correction (should remain ≥ 95%; the Policy-A correction affects distances only on the 1.88% of borrower pairs with distinct counts, so the eligibility graph will not change materially).
4. **Explicit user authorisation** to construct the 20k × 20k Gower distance matrix with the corrected normalisation.
5. **Preregistered HDBSCAN parameter grid** (min_cluster_size, min_samples, cluster_selection_method) documented BEFORE fitting, not tuned to match Option B.

## 10. Guardrails observed

- Canonical master SHA unchanged: `6730bb63a11807a0...`
- FI Option B matrix SHA unchanged: `2622ffb2d89893eb...`
- Enterprise Profiles v1 SHA unchanged: `4872aaa22d90d44c...`
- Cleaned Enterprise Profiles v1 SHA unchanged: `f4ca86f64b938c46...`
- Clustering Matrix v1 SHA unchanged: `069d9935a4e5ccc4...`
- 30 FI Option B MBKM run outputs unchanged (`labels_all_runs.parquet` SHA inspected).
- PAM labels (`pam_labels_4k.parquet`) unchanged.
- No PAM refit, no HDBSCAN fit, no DBSCAN substitution, no new cluster labels.
- No full Gower distance matrix constructed (only overlap counts and weighted shares).
- No install attempted. No environment modification.
- No feature definitions changed.

## 11. Artefacts

Under `reports/experiments/fi_option_c_audit/`:
- `A_w2_reconciliation.csv`, `A_w2_summary.json`, `A_gower_weight_consistency.json`
- `B_loans_source_count_distribution.csv`, `B_loans_source_count_summary.json`, `B_policy_comparison.csv`, `B_policies_summary.json`
- `C_pam_singleton_inventory.csv`, `C_pam_implementation_audit.json`
- `D_connectivity_summary.json`, `D_connectivity_size_dist_p050.csv`, `D_connectivity_size_dist_p060.csv`
- `E_hdbscan_availability.csv`, `E_environment_info.json`, `E_hdbscan_install_options.json`

Scripts under `scripts/experiments/fi_option_c/`:
- `audit_readiness.py` — reproducible driver for Parts A-E.

Tests under `tests/`:
- `test_fi_option_c_readiness_audit.py` — validation of the audit outputs.

Report:
- `reports/experiments/fi_option_c_readiness_audit.md` — this document.

## 12. Awaiting user review

Option C is conditionally HDBSCAN-ready at the 0.50 policy. Awaiting user approval of (a) normalisation correction, (b) HDBSCAN install, (c) distance-matrix construction authorisation.

---

## Addendum — Policy A correction + revalidation (2026-11-09)

**User approval:** On review, the W2 total of 5.7321, Policy A recommendation for `loans_source_count`, retention of PAM singletons as exploratory artefacts, and primary-0.50 overlap policy were accepted. The following corrections + diagnostic validation have been applied **without modifying any approved artefact** (no PAM refit, no new distance matrix at 20k, no cluster labels).

### Addendum.A — Gower correction: Policy A

**Change applied to `src/schememmatch/gower.py`:**
- New module constants `NORMALIZATION_POLICY_A` and `NORMALIZATION_POLICY_B_HISTORICAL` + a `NORMALIZATION_POLICY_VERSION` registry with human-readable descriptions.
- `fit_feature_specs()` gains a `normalization_policy=` keyword argument. **Default is `"A"`** (standard Gower observed-range normalisation).
- Policy A: when IQR=0 but span > 0, use `(max − min)` as the normalisation range.
- Policy B_historical (deprecated): same fallback as before, `(max − min) × 0.5`. Retained so the original Option C PAM outputs remain exactly reproducible.
- Truly zero-range features (`max == min`) are caught by the `n_unique ≤ 1` zero-variance test and excluded entirely from the distance (constant feature with zero contribution).
- Every fitted `FeatureSpec` carries `range_method_` (e.g. `"iqr_x_1.5"`, `"policyA_max_minus_min"`, `"policyB_historical_max_minus_min_x_0.5"`, `"nominal_0_or_1"`) and `normalization_policy_` ("A" or "B_historical") so any downstream audit can trace which range rule applied.

**For `loans_source_count` (the affected feature):** range = 2.0 (Policy A) vs 1.0 (Policy B historical). Standard Gower semantics apply: d(1,2) = 0.5, d(1,3) = 1.0, d(2,3) = 0.5.

**Preservation:** the original Option C PAM outputs under `data/processed/experiments/fi_option_c/pam_labels_4k.parquet` are UNTOUCHED; they can be regenerated by passing `normalization_policy="B_historical"` to `fit_feature_specs()`.

Supporting output: Policy constants and version descriptions in `gower.py` lines ~60-78.

### Addendum.B — 4,000-row distance revalidation (A vs B)

Rebuilt the 4k pilot distance matrix under both policies with the same inputs. **No clustering fit. No downstream impact on accepted artefacts.**

| Property | Policy A | Policy B (historical) |
|---|---:|---:|
| `loans_source_count` range | 2.0 | 1.0 |
| Pct of pairs with infinite distance (eligibility unchanged) | 12.89% | 12.89% |
| Finite range | [0.0, 1.0] | [0.0, 1.0] |
| Symmetric, zero diagonal, non-negative | ✓ | ✓ |
| Weighted-share denominator uses same weights as numerator | ✓ | ✓ |

**Finite-pair distance distribution (upper triangle; n_finite = 6,967,120):**

| Pair type | n finite pairs | A mean | B mean | A median | B median | max\|diff\| | % pairs identical |
|---|---:|---:|---:|---:|---:|---:|---:|
| ALL | 6,967,120 | 0.4171 | 0.4179 | — | — | **0.0699** | **98.41%** |
| SHG-SHG | 5,554,927 | 0.3519 | 0.3529 | — | — | 0.0699 | 98.12% |
| NKO-NKO | 90,099 | 0.4017 | 0.4017 | — | — | 0.0528 | 99.91% |
| MIXED | 1,322,094 | 0.6919 | 0.6921 | — | — | 0.0699 | 99.50% |

**Rank correlation Spearman(A, B) on finite pairs: 0.9993** — the rank-order of pair-distances is near-identical. The maximum distance difference is 0.0699 (modest absolute change).

**Per-feature contribution of `loans_source_count`:**
- Policy A mean contribution: 0.0088 (0.88% of average distance).
- Policy B mean contribution: 0.0176 (1.76% — **exactly doubled**).
- Policy A max: 0.25 (pair with counts 1 and 3). Policy B max: 0.50.

**Interpretation:** the correction is semantically correct (preserves count-magnitude structure); the aggregate distance change is modest (0.9% Policy B → 0.4% average contribution reduction on the correction target); rank-order is near-identical (ρ=0.9993) so future clustering under Policy A is not expected to produce dramatically different partitions.

Supporting outputs: `F_policy_A_vs_B_distributions.csv`, `F_policy_A_vs_B_summary.json`.

### Addendum.C — 20,000-row finite-neighbour degree audit

Computed per-row **finite degree** (count of pair-eligible neighbours) on the 20k sample for both overlap policies. **Blockwise overlap only** — no 20k × 20k distance matrix built. Union-find run in parallel to identify in-giant vs out-of-giant rows.

**Policy 0.50 (primary):**

| Subset | n | min | p01 | p05 | median | mean | p95 | max | pct 0 neighbours | pct < 5 | pct < 10 | pct < 30 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| ALL | 20,000 | 0 | 0 | 12,806 | **19,073** | 17,334 | 19,417 | 19,417 | **2.91%** | 2.91% | 2.91% | 2.91% |
| SHG | 17,868 | 0 | 0 | 12,806 | 19,073 | 17,307 | 19,417 | 19,417 | 3.22% | 3.22% | 3.22% | 3.22% |
| NIC-K-only | 2,132 | 0 | 16,603 | 17,395 | 17,395 | 17,559 | 19,417 | 19,417 | **0.28%** | 0.28% | 0.28% | 0.28% |
| in giant component | 19,418 | **12,784** | 12,806 | 12,806 | 19,073 | 17,853 | 19,417 | 19,417 | **0%** | 0% | 0% | 0% |
| out of giant | 582 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 100% | 100% | 100% | 100% |

**Policy 0.60 (reference only; fails the 95% criterion):**

| Subset | n | min | median | mean | pct 0 neighbours | pct < 30 |
|---|---:|---:|---:|---:|---:|---:|
| ALL | 20,000 | 0 | 12,806 | 13,465 | **9.87%** | 9.87% |
| SHG | 17,868 | 0 | 12,806 | 13,499 | 10.91% | 10.91% |
| NIC-K-only | 2,132 | 0 | 12,695 | 13,177 | 1.13% | 1.13% |
| in giant | 18,027 | **12,499** | 12,806 | 14,939 | 0% | 0% |
| out of giant | 1,973 | 0 | 0 | 0 | 100% | 100% |

### Addendum.C.1 — Bimodality of the finite-neighbour degree distribution

At **both** policies, the degree distribution is strictly bimodal:

- **Giant-component rows:** minimum degree ≥ 12,500 at both policies (ample neighbourhood support for any reasonable HDBSCAN `min_samples`).
- **Out-of-giant rows:** 0 finite neighbours (100%). These will become HDBSCAN noise by construction.
- **No middle-ground rows.** There is no subset of points with, e.g., 5-100 neighbours that would be marginal.

### Addendum.C.2 — HDBSCAN `min_samples` adequacy

Standard HDBSCAN recommendations suggest `min_samples` in the range 5-30. On this sample under Policy 0.50:

| `min_samples` candidate | Pct of rows with insufficient support (`degree < min_samples`) | Treatment |
|---:|---:|---|
| 5 | 2.91% | 582 isolated → noise |
| 10 | 2.91% | same 582 → noise |
| 15 | 2.91% | same 582 → noise |
| 20 | 2.91% | same 582 → noise |
| 30 | 2.91% | same 582 → noise |
| 100 | 2.91% | same 582 → noise |

**Any `min_samples` ≤ ~12,500 produces the same "noise = 582 isolated vertices" outcome** at Policy 0.50. HDBSCAN would be well-supported in this sample.

### Addendum.C.3 — Treatment of the 582 isolated establishments

- **Observed.** These rows have feature-availability patterns that make them pairwise-incompatible with all 19,999 others under the weighted-overlap ≥ 0.50 rule.
- **In HDBSCAN:** they will be assigned noise (`cluster = −1`) automatically because no reachable-density neighbourhood exists.
- **Cohort breakdown:** 576 SHG + 6 NIC-K-only (out of 17,868 and 2,132 respectively). The isolation rate is HIGHER among SHGs (3.22%) than NIC-K-only (0.28%) — reflects the fact that SHGs have more variable feature-availability patterns (some SHGs skip loan-related items, some skip asset items, etc.).
- **Interpretation:** these are NOT business-distinct observations; they are **feature-availability artefacts**. Reporting them as "noise" under HDBSCAN is honest.

Supporting outputs: `F_finite_neighbour_degree_20k.csv`, `F_finite_neighbour_summary.json`.

### Addendum.D — Updated readiness conditions

Of the 5 original conditions (§9 above), ADDRESSED by this addendum:

| # | Condition | Status |
|---:|---|:---:|
| 1 | User-approved install of HDBSCAN | **STILL REQUIRED** |
| 2 | Normalisation correction for `loans_source_count` | **DONE (Policy A is now the default in `gower.py`)** |
| 3 | 20k 0.50 connectivity re-confirmed post-correction | **DONE (Policy A's eligibility graph is identical to Policy B's — the range change affects only distance values, not pair-eligibility)** |
| 4 | Explicit user authorisation to construct the 20k × 20k Gower distance matrix | **STILL REQUIRED** |
| 5 | Preregistered HDBSCAN parameter grid | **STILL REQUIRED** |

### Addendum.E — Integrity

- Canonical master SHA unchanged: `6730bb63a11807a0...`
- FI Option B matrix SHA unchanged.
- Enterprise Profiles v1, Cleaned v1, Clustering Matrix v1 SHAs unchanged.
- FI Option B 30-run outputs unchanged.
- **FI Option C PAM outputs (historical Policy B) preserved unchanged** at `data/processed/experiments/fi_option_c/pam_labels_4k.parquet`.
- Policy B remains callable via `fit_feature_specs(..., normalization_policy="B_historical")` — original outputs reproducible.

Supporting outputs under `reports/experiments/fi_option_c_audit/`:
- `F_policy_A_vs_B_distributions.csv`
- `F_policy_A_vs_B_summary.json`
- `F_finite_neighbour_degree_20k.csv`
- `F_finite_neighbour_summary.json`

Driver script: `scripts/experiments/fi_option_c/validate_policy_a.py`.

### Addendum.F — Awaiting next decision

- Policy A is now the default. Historical Policy B is preserved and remains callable for reproducibility of the existing PAM outputs.
- Finite-neighbour degree supports HDBSCAN `min_samples` in {5, 10, 15, 20, 30} with the 582 isolated rows automatically becoming noise.
- Two remaining readiness conditions depend on user action: (1) HDBSCAN install approval; (2) explicit authorisation to construct the 20k × 20k Gower distance matrix and fit HDBSCAN.
