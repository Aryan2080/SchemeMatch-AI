# Independent Read-Only Audit of P2-DV v2 Artifacts

**Audit type:** Independent read-only verification. Extraction and regeneration were not run.

## 1. Scope and sources

Read the six generated v2 data Parquets, six original v2 reports, the approved CORE6 Discovery and Validation matrices, and the authorized extraction and P2-REP source modules. The raw L2 CSV, Stage 1A split manifest, Holdout information, and existing v1 artifact contents were not accessed. Composite keys were compared in memory and are not printed or exported.

The findings below were independently recomputed from the v2 artifacts and approved matrices; prior execution-report assertions were not substituted for these checks.

## 2. Artifact inventory

Expected data files: discovery_categorical_v2.parquet, discovery_keys_v2.parquet, discovery_mixed_v2.parquet, validation_categorical_v2.parquet, validation_keys_v2.parquet, validation_mixed_v2.parquet.

Expected original report files: discovery_categorical_distributions_v2.csv, discovery_category_mapping_v2.json, p2_dv_access_boundary_amendment_v2.md, p2_dv_representation_manifest_v2.json, p2_dv_validation_report_v2.md, validation_categorical_distributions_v2.csv. This audit report is an additional requested deliverable.

| Split | Artifact | Actual rows | Actual columns | Exact column order |
|---|---|---:|---:|---|
| DISCOVERY | categorical | 463,255 | 6 | `establishment_key; ownership_form; nic_section; b2i227; b2i222; b2i223` |
| DISCOVERY | mixed | 463,255 | 11 | `receipts_component_sum_rs__scaled; employment_total_headcount__scaled; tenure_under_current_owner_at_location__scaled; opex_total_rs__scaled; gross_value_added_market_rs__scaled; fixed_assets_owned_market_value_rs__scaled; ownership_form; nic_section; b2i227; b2i222; b2i223` |
| DISCOVERY | key sidecar | 463,255 | 1 | `establishment_key` |
| VALIDATION | categorical | 99,255 | 6 | `establishment_key; ownership_form; nic_section; b2i227; b2i222; b2i223` |
| VALIDATION | mixed | 99,255 | 11 | `receipts_component_sum_rs__scaled; employment_total_headcount__scaled; tenure_under_current_owner_at_location__scaled; opex_total_rs__scaled; gross_value_added_market_rs__scaled; fixed_assets_owned_market_value_rs__scaled; ownership_form; nic_section; b2i227; b2i222; b2i223` |
| VALIDATION | key sidecar | 99,255 | 1 | `establishment_key` |

## 3. Key uniqueness and alignment

Composite keys were independently reconstructed from `fsu`, `segno`, `sss`, `estno` in that order using U+001F. No individual keys are included.

| Split | Matrix rows | Unique matrix | Unique categorical | Unique sidecar | Cat missing/extra | Sidecar missing/extra | Cat order exact | Sidecar order exact |
|---|---:|---:|---:|---:|---:|---:|---|---|
| DISCOVERY | 463,255 | 463,255 | 463,255 | 463,255 | 0/0 | 0/0 | True | True |
| VALIDATION | 99,255 | 99,255 | 99,255 | 99,255 | 0/0 | 0/0 | True | True |

D/V key sets disjoint: **PASS** — overlap count=0.

## 4. Numerical integrity

Exact element-wise comparisons were used; no approximate equality was substituted. Dtypes and finiteness were checked for every feature.

| Split | Feature | Actual dtype | All finite | Exact mismatches |
|---|---|---|---|---:|
| DISCOVERY | `receipts_component_sum_rs__scaled` | float64 | True | 0 |
| DISCOVERY | `employment_total_headcount__scaled` | float64 | True | 0 |
| DISCOVERY | `tenure_under_current_owner_at_location__scaled` | float64 | True | 0 |
| DISCOVERY | `opex_total_rs__scaled` | float64 | True | 0 |
| DISCOVERY | `gross_value_added_market_rs__scaled` | float64 | True | 0 |
| DISCOVERY | `fixed_assets_owned_market_value_rs__scaled` | float64 | True | 0 |
| VALIDATION | `receipts_component_sum_rs__scaled` | float64 | True | 0 |
| VALIDATION | `employment_total_headcount__scaled` | float64 | True | 0 |
| VALIDATION | `tenure_under_current_owner_at_location__scaled` | float64 | True | 0 |
| VALIDATION | `opex_total_rs__scaled` | float64 | True | 0 |
| VALIDATION | `gross_value_added_market_rs__scaled` | float64 | True | 0 |
| VALIDATION | `fixed_assets_owned_market_value_rs__scaled` | float64 | True | 0 |

## 5. Categorical vocabulary and counts

Values were checked for string type, missing values, empty strings, and membership in the saved frozen Discovery mapping. The extraction implementation references explicit Phase 1 normalization and validates mapped labels against approved levels. Mapping levels remain distinct; no automatic pooling or recoding was indicated by the published mapping or implementation. Counts below are observed extract counts; keys are excluded.

| Split | Feature | Category | Count | Percent of split |
|---|---|---|---:|---:|
| DISCOVERY | `ownership_form` | PROPRIETARY | 454,352 | 98.07816429% |
| DISCOVERY | `ownership_form` | PARTNERSHIP_SAME_HOUSEHOLD | 1,400 | 0.30220937% |
| DISCOVERY | `ownership_form` | PARTNERSHIP_OTHER_HOUSEHOLDS | 2,905 | 0.62708444% |
| DISCOVERY | `ownership_form` | SOCIETY_TRUST_ASSOCIATION | 4,118 | 0.88892726% |
| DISCOVERY | `ownership_form` | COOPERATIVE | 469 | 0.10124014% |
| DISCOVERY | `ownership_form` | OTHER | 11 | 0.00237450% |
| DISCOVERY | `nic_section` | A — Agriculture, forestry and fishing | 26 | 0.00561246% |
| DISCOVERY | `nic_section` | C — Manufacturing | 118,448 | 25.56863930% |
| DISCOVERY | `nic_section` | D — Electricity, gas, steam and air conditioning supply | 17 | 0.00366969% |
| DISCOVERY | `nic_section` | E — Water supply; sewerage, waste management & remediation | 2,061 | 0.44489536% |
| DISCOVERY | `nic_section` | G — Wholesale and retail trade; repair of motor vehicles | 118,953 | 25.67765054% |
| DISCOVERY | `nic_section` | H — Transportation and storage | 43,497 | 9.38942915% |
| DISCOVERY | `nic_section` | I — Accommodation and food service activities | 41,260 | 8.90654175% |
| DISCOVERY | `nic_section` | J — Information and communication | 3,929 | 0.84812900% |
| DISCOVERY | `nic_section` | L — Real estate activities | 36,751 | 7.93321173% |
| DISCOVERY | `nic_section` | M — Professional, scientific and technical activities | 4,739 | 1.02297871% |
| DISCOVERY | `nic_section` | N — Administrative and support service activities | 17,417 | 3.75970038% |
| DISCOVERY | `nic_section` | P — Education | 18,868 | 4.07291880% |
| DISCOVERY | `nic_section` | Q — Human health and social work activities | 11,430 | 2.46732361% |
| DISCOVERY | `nic_section` | R — Arts, entertainment and recreation | 3,852 | 0.83150749% |
| DISCOVERY | `nic_section` | S — Other service activities | 42,007 | 9.06779204% |
| DISCOVERY | `b2i227` | 1 — Yes | 189,436 | 40.89238109% |
| DISCOVERY | `b2i227` | 2 — No | 273,819 | 59.10761891% |
| DISCOVERY | `b2i222` | 1 — Yes | 35,026 | 7.56084662% |
| DISCOVERY | `b2i222` | 2 — No | 428,229 | 92.43915338% |
| DISCOVERY | `b2i223` | 1 — Yes | 220,511 | 47.60034970% |
| DISCOVERY | `b2i223` | 2 — No | 242,744 | 52.39965030% |
| VALIDATION | `ownership_form` | PROPRIETARY | 97,325 | 98.05551358% |
| VALIDATION | `ownership_form` | PARTNERSHIP_SAME_HOUSEHOLD | 297 | 0.29922926% |
| VALIDATION | `ownership_form` | PARTNERSHIP_OTHER_HOUSEHOLDS | 631 | 0.63573623% |
| VALIDATION | `ownership_form` | SOCIETY_TRUST_ASSOCIATION | 882 | 0.88862022% |
| VALIDATION | `ownership_form` | COOPERATIVE | 118 | 0.11888570% |
| VALIDATION | `ownership_form` | OTHER | 2 | 0.00201501% |
| VALIDATION | `nic_section` | A — Agriculture, forestry and fishing | 6 | 0.00604504% |
| VALIDATION | `nic_section` | C — Manufacturing | 25,413 | 25.60374792% |
| VALIDATION | `nic_section` | D — Electricity, gas, steam and air conditioning supply | 3 | 0.00302252% |
| VALIDATION | `nic_section` | E — Water supply; sewerage, waste management & remediation | 477 | 0.48058032% |
| VALIDATION | `nic_section` | G — Wholesale and retail trade; repair of motor vehicles | 25,451 | 25.64203315% |
| VALIDATION | `nic_section` | H — Transportation and storage | 9,378 | 9.44839051% |
| VALIDATION | `nic_section` | I — Accommodation and food service activities | 8,996 | 9.06352325% |
| VALIDATION | `nic_section` | J — Information and communication | 792 | 0.79794469% |
| VALIDATION | `nic_section` | L — Real estate activities | 7,755 | 7.81320840% |
| VALIDATION | `nic_section` | M — Professional, scientific and technical activities | 999 | 1.00649841% |
| VALIDATION | `nic_section` | N — Administrative and support service activities | 3,706 | 3.73381694% |
| VALIDATION | `nic_section` | P — Education | 4,074 | 4.10457911% |
| VALIDATION | `nic_section` | Q — Human health and social work activities | 2,399 | 2.41700670% |
| VALIDATION | `nic_section` | R — Arts, entertainment and recreation | 831 | 0.83723742% |
| VALIDATION | `nic_section` | S — Other service activities | 8,975 | 9.04236562% |
| VALIDATION | `b2i227` | 1 — Yes | 40,906 | 41.21303713% |
| VALIDATION | `b2i227` | 2 — No | 58,349 | 58.78696287% |
| VALIDATION | `b2i222` | 1 — Yes | 7,689 | 7.74671301% |
| VALIDATION | `b2i222` | 2 — No | 91,566 | 92.25328699% |
| VALIDATION | `b2i223` | 1 — Yes | 47,382 | 47.73764546% |
| VALIDATION | `b2i223` | 2 — No | 51,873 | 52.26235454% |

## 6. Distribution comparison

Counts and percentages were recomputed from the categorical Parquets. Percentage tolerance: absolute difference <= 1e-10 percentage points; relative tolerance is zero.

| Split | CSV rows | Count diffs | Percentage diffs | Maximum absolute pp delta | Tolerance |
|---|---:|---:|---:|---:|---:|
| DISCOVERY | 27 | 0 | 0 | 1.42108547152e-14 | 1e-10 |
| VALIDATION | 27 | 0 | 0 | 1.42108547152e-14 | 1e-10 |

## 7. Manifest and checksum audit

Manifest ID/version, parser ID, validated status, strict header-derived record width, and `gamma_or_model_fit: false` were checked. SHA-256 was computed only for the two approved D/V matrices and nine D/V output artifacts listed in the manifest. No raw full-population, Holdout, or v1 checksum was calculated.

Supplemental manifest-scope check: `authorized_splits` contains exactly Discovery and Validation; `input_artifacts` contains exactly the two D/V matrices; a recursive field-name inspection found no Holdout-named manifest fields or Holdout feature summary.

| Artifact | Manifest SHA-256 | Independent SHA-256 | Match |
|---|---|---|---|
| `discovery_core6_matrix` | `3b6279775b7962702add993e88fcb87587b1c03afdadcda32ba48156a518205b` | `3b6279775b7962702add993e88fcb87587b1c03afdadcda32ba48156a518205b` | True |
| `validation_core6_matrix` | `a4ee6bd49f40d8dabdda02700b8457f128cc72530e81870db0a1bcb0566ea817` | `a4ee6bd49f40d8dabdda02700b8457f128cc72530e81870db0a1bcb0566ea817` | True |
| `data/discovery_categorical_v2.parquet` | `6dbe590c9857d26f6d5ef88e94c89b3720d622091c209e314946bfce08c4a65d` | `6dbe590c9857d26f6d5ef88e94c89b3720d622091c209e314946bfce08c4a65d` | True |
| `data/validation_categorical_v2.parquet` | `39bbe4646daa4a184c4909c90aad1b4674bd0f46c10ba00951b7b22a1d33def6` | `39bbe4646daa4a184c4909c90aad1b4674bd0f46c10ba00951b7b22a1d33def6` | True |
| `data/discovery_mixed_v2.parquet` | `91f8e743b26afed283e80bd1b3a5f36832596196c74e7806d77cedde1b768d03` | `91f8e743b26afed283e80bd1b3a5f36832596196c74e7806d77cedde1b768d03` | True |
| `data/validation_mixed_v2.parquet` | `6cf8a7b5364511c601738dc78f433f2a5d2970a0394dcecb46576bd85a03576f` | `6cf8a7b5364511c601738dc78f433f2a5d2970a0394dcecb46576bd85a03576f` | True |
| `data/discovery_keys_v2.parquet` | `0bd166dbf40b58f5de5f215a0a06b82cbfd6cb067a0fde220e0612842c1de156` | `0bd166dbf40b58f5de5f215a0a06b82cbfd6cb067a0fde220e0612842c1de156` | True |
| `data/validation_keys_v2.parquet` | `df667c13c081f4419df88e2e58badafd7be5ecb3aac533c46b0b9de780be02ae` | `df667c13c081f4419df88e2e58badafd7be5ecb3aac533c46b0b9de780be02ae` | True |
| `reports/discovery_category_mapping_v2.json` | `16151e6776a56af25421a0b3eac0a4ab2e8ab540142a82a6f6ee346090866668` | `16151e6776a56af25421a0b3eac0a4ab2e8ab540142a82a6f6ee346090866668` | True |
| `reports/discovery_categorical_distributions_v2.csv` | `c04b143b57f5a5dd2f876818d6206c92cae2e25dd64564616c103254575c8219` | `c04b143b57f5a5dd2f876818d6206c92cae2e25dd64564616c103254575c8219` | True |
| `reports/validation_categorical_distributions_v2.csv` | `bcb2a4fefaf3427e7248da1566aaa1f9b8e058c7321abe88b7ccbf0b663a6629` | `bcb2a4fefaf3427e7248da1566aaa1f9b8e058c7321abe88b7ccbf0b663a6629` | True |

## 8. Access-boundary assessment

The v2 access-boundary report was checked for the previously authorized Approach B scan, four key components, five selected categorical fields, opaque unmatched-payload handling, unopened Stage 1A manifest, and no-Holdout-feature boundary. This audit exercised no additional access authorization.

## 9. Check results

| Check | Result | Detail |
|---|---|---|
| Exact data inventory | **PASS** | missing=[]; unexpected=[] |
| Exact original report inventory | **PASS** | missing=[]; unexpected=[] |
| Mapping ID | **PASS** | stage4b_phase1_discovery_observed_category_vocabulary_v2 |
| Mapping version | **PASS** | v2 |
| Vocabulary split | **PASS** | DISCOVERY |
| Manifest ID | **PASS** | stage4b_p2_dv_representation_v2 |
| Manifest version | **PASS** | v2 |
| Parser ID | **PASS** | p2_dv_strict_byte_csv_record_width_v1 |
| Manifest status | **PASS** | validated |
| Record-width validation | **PASS** | strict header-derived field count; fail closed |
| Gamma/model fit false | **PASS** | False |
| Feature order | **PASS** | ['receipts_component_sum_rs__scaled', 'employment_total_headcount__scaled', 'tenure_under_current_owner_at_location__scaled', 'opex_total_rs__scaled', 'gross_value_added_market_rs__scaled', 'fixed_assets_owned_market_value_rs__scaled', 'ownership_form', 'nic_section', 'b2i227', 'b2i222', 'b2i223'] |
| Categorical indices | **PASS** | [6, 7, 8, 9, 10] |
| Categorical columns | **PASS** | ['establishment_key', 'ownership_form', 'nic_section', 'b2i227', 'b2i222', 'b2i223'] |
| Vocabulary features | **PASS** | ['b2i222', 'b2i223', 'b2i227', 'nic_section', 'ownership_form'] |
| No Holdout checksum fields | **PASS** | ['data/discovery_categorical_v2.parquet', 'data/validation_categorical_v2.parquet', 'data/discovery_mixed_v2.parquet', 'data/validation_mixed_v2.parquet', 'data/discovery_keys_v2.parquet', 'data/validation_keys_v2.parquet', 'reports/discovery_category_mapping_v2.json', 'reports/discovery_categorical_distributions_v2.csv', 'reports/validation_categorical_distributions_v2.csv'] |
| Stage 1A manifest unopened | **PASS** | False |
| DISCOVERY categorical rows/schema | **PASS** | rows=463255; columns=['establishment_key', 'ownership_form', 'nic_section', 'b2i227', 'b2i222', 'b2i223'] |
| DISCOVERY mixed rows/schema | **PASS** | rows=463255; columns=['receipts_component_sum_rs__scaled', 'employment_total_headcount__scaled', 'tenure_under_current_owner_at_location__scaled', 'opex_total_rs__scaled', 'gross_value_added_market_rs__scaled', 'fixed_assets_owned_market_value_rs__scaled', 'ownership_form', 'nic_section', 'b2i227', 'b2i222', 'b2i223'] |
| DISCOVERY key sidecar rows/schema | **PASS** | rows=463255; columns=['establishment_key'] |
| DISCOVERY key alignment and uniqueness | **PASS** | matrix/categorical/sidecar unique=[463255, 463255, 463255]; missing/additional categorical=0/0; sidecar=0/0; order matches=True/True; components exact strings=True |
| DISCOVERY numerical receipts_component_sum_rs__scaled | **PASS** | dtype=float64; finite=True; exact mismatches=0 |
| DISCOVERY numerical employment_total_headcount__scaled | **PASS** | dtype=float64; finite=True; exact mismatches=0 |
| DISCOVERY numerical tenure_under_current_owner_at_location__scaled | **PASS** | dtype=float64; finite=True; exact mismatches=0 |
| DISCOVERY numerical opex_total_rs__scaled | **PASS** | dtype=float64; finite=True; exact mismatches=0 |
| DISCOVERY numerical gross_value_added_market_rs__scaled | **PASS** | dtype=float64; finite=True; exact mismatches=0 |
| DISCOVERY numerical fixed_assets_owned_market_value_rs__scaled | **PASS** | dtype=float64; finite=True; exact mismatches=0 |
| DISCOVERY category ownership_form | **PASS** | non-string=0; missing=0; empty=0; unseen=0 |
| DISCOVERY category nic_section | **PASS** | non-string=0; missing=0; empty=0; unseen=0 |
| DISCOVERY category b2i227 | **PASS** | non-string=0; missing=0; empty=0; unseen=0 |
| DISCOVERY category b2i222 | **PASS** | non-string=0; missing=0; empty=0; unseen=0 |
| DISCOVERY category b2i223 | **PASS** | non-string=0; missing=0; empty=0; unseen=0 |
| DISCOVERY P2-REP runtime contract | **PASS** | validate_mixed_frame passed |
| DISCOVERY input matrix checksum/provenance | **PASS** | manifest=3b6279775b7962702add993e88fcb87587b1c03afdadcda32ba48156a518205b; actual=3b6279775b7962702add993e88fcb87587b1c03afdadcda32ba48156a518205b; rows/columns checked |
| VALIDATION categorical rows/schema | **PASS** | rows=99255; columns=['establishment_key', 'ownership_form', 'nic_section', 'b2i227', 'b2i222', 'b2i223'] |
| VALIDATION mixed rows/schema | **PASS** | rows=99255; columns=['receipts_component_sum_rs__scaled', 'employment_total_headcount__scaled', 'tenure_under_current_owner_at_location__scaled', 'opex_total_rs__scaled', 'gross_value_added_market_rs__scaled', 'fixed_assets_owned_market_value_rs__scaled', 'ownership_form', 'nic_section', 'b2i227', 'b2i222', 'b2i223'] |
| VALIDATION key sidecar rows/schema | **PASS** | rows=99255; columns=['establishment_key'] |
| VALIDATION key alignment and uniqueness | **PASS** | matrix/categorical/sidecar unique=[99255, 99255, 99255]; missing/additional categorical=0/0; sidecar=0/0; order matches=True/True; components exact strings=True |
| VALIDATION numerical receipts_component_sum_rs__scaled | **PASS** | dtype=float64; finite=True; exact mismatches=0 |
| VALIDATION numerical employment_total_headcount__scaled | **PASS** | dtype=float64; finite=True; exact mismatches=0 |
| VALIDATION numerical tenure_under_current_owner_at_location__scaled | **PASS** | dtype=float64; finite=True; exact mismatches=0 |
| VALIDATION numerical opex_total_rs__scaled | **PASS** | dtype=float64; finite=True; exact mismatches=0 |
| VALIDATION numerical gross_value_added_market_rs__scaled | **PASS** | dtype=float64; finite=True; exact mismatches=0 |
| VALIDATION numerical fixed_assets_owned_market_value_rs__scaled | **PASS** | dtype=float64; finite=True; exact mismatches=0 |
| VALIDATION category ownership_form | **PASS** | non-string=0; missing=0; empty=0; unseen=0 |
| VALIDATION category nic_section | **PASS** | non-string=0; missing=0; empty=0; unseen=0 |
| VALIDATION category b2i227 | **PASS** | non-string=0; missing=0; empty=0; unseen=0 |
| VALIDATION category b2i222 | **PASS** | non-string=0; missing=0; empty=0; unseen=0 |
| VALIDATION category b2i223 | **PASS** | non-string=0; missing=0; empty=0; unseen=0 |
| VALIDATION P2-REP runtime contract | **PASS** | validate_mixed_frame passed |
| VALIDATION input matrix checksum/provenance | **PASS** | manifest=a4ee6bd49f40d8dabdda02700b8457f128cc72530e81870db0a1bcb0566ea817; actual=a4ee6bd49f40d8dabdda02700b8457f128cc72530e81870db0a1bcb0566ea817; rows/columns checked |
| D/V key sets disjoint | **PASS** | overlap count=0 |
| DISCOVERY independent distribution comparison | **PASS** | rows=27; count diffs=0; percentage diffs=0; max abs pp delta=1.42108547152e-14; tolerance=1e-10; duplicate rows=False |
| VALIDATION independent distribution comparison | **PASS** | rows=27; count diffs=0; percentage diffs=0; max abs pp delta=1.42108547152e-14; tolerance=1e-10; duplicate rows=False |
| Exactly nine D/V output checksums | **PASS** | entries=9; expected=9 |
| Output checksum data/discovery_categorical_v2.parquet | **PASS** | manifest=6dbe590c9857d26f6d5ef88e94c89b3720d622091c209e314946bfce08c4a65d; actual=6dbe590c9857d26f6d5ef88e94c89b3720d622091c209e314946bfce08c4a65d |
| Output checksum data/validation_categorical_v2.parquet | **PASS** | manifest=39bbe4646daa4a184c4909c90aad1b4674bd0f46c10ba00951b7b22a1d33def6; actual=39bbe4646daa4a184c4909c90aad1b4674bd0f46c10ba00951b7b22a1d33def6 |
| Output checksum data/discovery_mixed_v2.parquet | **PASS** | manifest=91f8e743b26afed283e80bd1b3a5f36832596196c74e7806d77cedde1b768d03; actual=91f8e743b26afed283e80bd1b3a5f36832596196c74e7806d77cedde1b768d03 |
| Output checksum data/validation_mixed_v2.parquet | **PASS** | manifest=6cf8a7b5364511c601738dc78f433f2a5d2970a0394dcecb46576bd85a03576f; actual=6cf8a7b5364511c601738dc78f433f2a5d2970a0394dcecb46576bd85a03576f |
| Output checksum data/discovery_keys_v2.parquet | **PASS** | manifest=0bd166dbf40b58f5de5f215a0a06b82cbfd6cb067a0fde220e0612842c1de156; actual=0bd166dbf40b58f5de5f215a0a06b82cbfd6cb067a0fde220e0612842c1de156 |
| Output checksum data/validation_keys_v2.parquet | **PASS** | manifest=df667c13c081f4419df88e2e58badafd7be5ecb3aac533c46b0b9de780be02ae; actual=df667c13c081f4419df88e2e58badafd7be5ecb3aac533c46b0b9de780be02ae |
| Output checksum reports/discovery_category_mapping_v2.json | **PASS** | manifest=16151e6776a56af25421a0b3eac0a4ab2e8ab540142a82a6f6ee346090866668; actual=16151e6776a56af25421a0b3eac0a4ab2e8ab540142a82a6f6ee346090866668 |
| Output checksum reports/discovery_categorical_distributions_v2.csv | **PASS** | manifest=c04b143b57f5a5dd2f876818d6206c92cae2e25dd64564616c103254575c8219; actual=c04b143b57f5a5dd2f876818d6206c92cae2e25dd64564616c103254575c8219 |
| Output checksum reports/validation_categorical_distributions_v2.csv | **PASS** | manifest=bcb2a4fefaf3427e7248da1566aaa1f9b8e058c7321abe88b7ccbf0b663a6629; actual=bcb2a4fefaf3427e7248da1566aaa1f9b8e058c7321abe88b7ccbf0b663a6629 |
| Access boundary report | **PASS** | missing statements=[] |

## 10. Warnings and failed checks

No failed checks were recorded. No extraction or regeneration was performed during this audit.

Execution note: two initial inline audit-command attempts stopped at Python syntax parsing before opening any audit inputs; the corrected audit command then completed and produced the PASS results above.

## 11. Overall conclusion

**PASS** based only on the independent checks recorded above.
