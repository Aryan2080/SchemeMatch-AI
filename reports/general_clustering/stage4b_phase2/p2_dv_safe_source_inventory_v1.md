# P2-DV Safe Categorical Source Inventory

**Review type:** Read-only source and metadata discovery.  
**Conclusion:** **No complete `SAFE_EXISTING_SOURCE` was found. P2-DV remains BLOCKED.**

No project data files were opened, queried, scanned, or hashed. Directory and filename/size inventory was metadata-only. Source code and documentation were read without execution. The Stage 1A assignment manifest, canonical master contents, split matrix contents, raw L2 CSV contents, Holdout information, and protected experiment outputs were not accessed.

## Approved categorical semantics and lineage

Reviewed sources:

- `reports/general_clustering/stage4b_phase1/stage4b_phase1_audit_report_v1.md`
- `reports/general_clustering/stage4b_phase1/stage4b_categorical_feature_manifest_v1.csv`
- `scripts/experiments/general_clustering/audit_stage4b_categoricals.py`

The Phase 1 semantic manifest documents these source mappings:

| Requested feature | Source field/derivation | Documented meaning |
|---|---|---|
| `ownership_form` | `b2i204` mapped through approved gender-neutral ownership labels | Codes 1/2/3 collapse to `PROPRIETARY`; other documented ownership forms retain named nominal labels. |
| `nic_section` | `b2i202a` transformed through `src/schememmatch/nic_sections.py` | NIC-2008 division mapped to a nominal A–U section. |
| `b2i227` | Raw `b2i227` | `1` = Yes, `2` = No. |
| `b2i222` | Raw `b2i222` | `1` = Yes, `2` = No. |
| `b2i223` | Raw `b2i223` | `1` = Yes, `2` = No. |

These semantics and Phase 1 aggregate distributions are documented. The Phase 1 artifacts are not row-keyed categorical extracts.

## Candidate source assessment

| Candidate path/source | Format and split state | Keys and fields | Holdout-safe retrieval guarantee | Row-count support | Classification |
|---|---|---|---|---|---|
| `data/processed/general_clustering/matrices/core6_discovery.parquet` | Parquet; Discovery-specific according to Stage 1B documentation. | Contains the four composite-key columns and six approved scaled numerical columns; no categorical candidates. | Its Discovery keys can serve as the authorized Discovery allowlist, but the file itself cannot supply categorical values. Matrix contents were not opened. | Stage 1B documentation reports 463,255 rows; not re-verified from data. | **INCOMPLETE_FIELDS** — usable as a key allowlist only. |
| `data/processed/general_clustering/matrices/core6_validation.parquet` | Parquet; Validation-specific according to Stage 1B documentation. | Contains the four composite-key columns and six approved scaled numerical columns; no categorical candidates. | Its Validation keys can serve as the authorized Validation allowlist, but the file itself cannot supply categorical values. Matrix contents were not opened. | Stage 1B documentation reports 99,255 rows; not re-verified from data. | **INCOMPLETE_FIELDS** — usable as a key allowlist only. |
| `CSV_ASUSE2025/CSV_ASUSE2025/asuseL2.csv` | Flat raw CSV, listed size 98,457,543 bytes; full L2 source, not split-partitioned or indexed in the reviewed repository documentation. | The Phase 1 script identifies the raw inputs `b2i204`, `b2i202a`, `b2i227`, `b2i222`, and `b2i223` (as well as separately audited `b2i209`). Composite key components are present in the source lineage. | **No.** The existing script streams each line and parses the four key fields before checking its D/V key set. It only parses categorical cells after a key match, but therefore still scans non-target rows and Holdout key prefixes. That violates the current no-Holdout-scan/key-access rule. This CSV was not opened or scanned. | Not safely establishable by an allowed split-only query. | **UNSAFE_HOLDOUT_ACCESS** (also requires a full-file scan). |
| `data/processed/master_establishment.parquet` | Canonical full-population Parquet; Stage 1B documentation describes mixed-split row groups. | Source lineage indicates candidate fields and keys exist in the master. | **No demonstrated guarantee.** Phase 1 documentation says mixed-split row groups motivated the raw-L2 streaming route. Static inspection of the Stage 1B builder shows `pq.read_table(MASTER, columns=NEED).to_pandas()` before split-key `.loc` selection, which materializes the requested columns across the table. This script was not executed and the master was not opened. | Full-population documentation only; no permitted split-restricted count query. | **UNSAFE_HOLDOUT_ACCESS**. |
| `data/interim/l2_base.parquet`; `data/stage2_1/aligned/L2_base.parquet`; `data/stage2_2/master_establishment.parquet` | Parquet lineage artifacts; listed as non-split-specific data files. No split partition directory/index documented. | L2 base lineage may contain raw source columns and keys; derived labels are in separate L2 processing lineage. No evidence of a D/V-only categorical table. | **No demonstrated guarantee.** The reviewed repository describes them as stage/interim population datasets, not split-addressable categorical stores. No data contents were opened. | No safe split-only count support established. | **UNSAFE_FULL_SCAN**. |
| `data/processed/final_outputs/SchemeMatch_Enterprise_Profiles_v1.parquet` and `.csv` | Parquet/CSV enterprise profile outputs; preprocessing source declares 712,651 L2 rows and reads the full canonical master. Not split-partitioned. | Script lineage includes `ownership_form`, `nic_section_letter`, `uses_computer`, `uses_internet`, and `has_any_registration`, with composite keys. The latter three are labelled/derived forms of requested binary fields, not an approved split-only raw code extract. | **No.** These are full-population profiles containing records outside Discovery/Validation. Filtering after loading would violate the access rule. Files were inventoried by name only; contents were not opened. | Full-population source code documents 712,651, not the required split-only row counts. | **UNSAFE_FULL_SCAN**. |
| `data/processed/cleaned/SchemeMatch_Cleaned_Enterprise_Profiles_v1.parquet` and `.csv` | Full-population cleaned profile derivatives; the builder loads the full 712,651-row profile and full-master auxiliary slice. | Inherits profile categorical fields and keys, with additional diagnostics; not a split-only categorical export. | **No.** Full-population build lineage cannot guarantee Holdout records are not loaded. Files were inventoried by name only; contents were not opened. | Full-population only. | **UNSAFE_FULL_SCAN**. |
| `data/processed/feature_selection/candidate_matrix_general.parquet` and related candidate matrices | Parquet candidate matrices; builder declares full general-population construction and reads requested columns from the canonical master. Not split-partitioned. | General candidate builder references ownership and requested categorical source fields; matrix pipeline uses binary/one-hot transformations for several categoricals, not this exact native mixed representation. | **No.** Full-master read occurs before any split-only retrieval; no split-indexed categorical export is documented. Files were inventoried by name only. | Full-population build lineage; does not support safe split-only row counts. | **UNSAFE_FULL_SCAN**. |
| `data/processed/final_outputs/SchemeMatch_Clustering_Matrix_v1.parquet` and `.csv` | Full-population encoded/scaled clustering matrices. | Encoded feature representation rather than the five requested native nominal columns; entity-key mapping is a separate full-population output. | **No.** Existing preprocessing pipeline reads the full master and writes outputs for the full L2 population. Not safe to load then filter. Contents were not opened. | Full-population only. | **UNSAFE_FULL_SCAN** (and not the required field representation). |
| `reports/general_clustering/stage4b_phase1/stage4b_categorical_feature_manifest_v1.csv`, distributions, missingness, redundancy and coverage reports | CSV/JSON/Markdown audit artifacts; aggregate and semantic documentation. | Exact codebook semantics, distributions and audit statistics, but no row-level composite-key-to-category records. | Safe to read as documentation, but cannot retrieve row-level values. | Some split aggregate counts are documented; they cannot validate row-level joins or build representations. | **INCOMPLETE_FIELDS**. |
| Stage 1A manifest: `data/processed/general_clustering/general_clustering_split_manifest_v1.parquet` | Parquet assignment manifest containing split membership, including Holdout. | Contains key and assignment lineage by the Stage 1A/Stage 1B documentation. It has no categorical values as an authorized split-only source. | **Prohibited for this task.** It must not be opened or queried under the current authorization. The file was identified by path only, not read. | Could supply split counts only by accessing prohibited assignments; not used. | **UNSAFE_HOLDOUT_ACCESS**. |
| Exact-key lookup database or split-partitioned categorical Parquet | No qualifying path, database, or index found in metadata inventory. | No row-keyed category table was identified. SQLite code references found are for Stage 4A Optuna trial storage, not a categorical feature lookup store. No database contents were opened. | No evidence of a retrieval mechanism to assess; cannot claim a safe index exists. | Unknown. | **UNKNOWN_REQUIRES_REVIEW** — no candidate source identified. |

### Inventory notes

Metadata-only inventory of `data/` found no split-named categorical extract, no split-partition directory containing categorical rows, and no `.sqlite`, `.db`, `.duckdb`, `.idx`, or `.index` data file. The general-clustering matrix directory contains separate CORE3/CORE6 Discovery and Validation Parquet files, but Stage 1B's schema documentation identifies the CORE6 matrices as four keys plus six numerical features. Protected experiment label files were not opened or considered categorical sources.

## Exact blocker

The only documented row-level source for the requested categories is the full-population raw L2 CSV or a full-population master/profile derivative. Existing access logic either scans every CSV row's key prefix (then reads categorical cells only for matching D/V keys) or loads table feature columns before filtering. The current authorization prohibits scanning Holdout records/keys and prohibits reading the Stage 1A assignment manifest. Thus there is no evidenced access path that guarantees the source can retrieve the D/V categorical values without scanning or accessing Holdout rows or keys.

No candidate is classified `SAFE_EXISTING_SOURCE` for the complete five-feature, row-level representation. The two Stage 1B CORE6 split matrices are safe split-specific key allowlists under the user's authorization, but are incomplete as categorical sources.

## Minimum additional capability required

Provide separate Discovery-only and Validation-only row-keyed categorical extracts with:

- exact-string composite keys in separate sidecars;
- only the five approved categorical fields (including the documented `ownership_form` and `nic_section` derivations);
- explicit source/semantic mapping provenance;
- independent split provenance and support for the documented 463,255 and 99,255 row counts;
- documented evidence that producing and reading each extract did not scan, inspect, or retrieve Holdout rows, keys, assignments, or values.

Alternatively, provide a documented row-addressable source/index that can resolve requested D/V keys before reading any non-target record payload, with a verified no-Holdout-access guarantee. If preparation would require a full scan or any Holdout key/assignment access, that preparation needs a separate authorization specifying those exact accesses; it cannot be presumed approved here.

## Stop status

**P2-DV remains BLOCKED.** No source extraction, key reading, matrix construction, distributions, checksums, tests, package changes, or model operations were performed in this discovery task. Await a safe split-only source or separate authorization for source preparation.
