# P2-DV Mixed-Data Representation Construction — Blocked at Access Review

**Outcome: BLOCKED.** No Discovery or Validation project feature rows were read, no mixed representation was constructed, and no Holdout data, keys, assignments, or values were accessed.

## Source and lineage reviewed

- Phase 1 categorical audit report: `reports/general_clustering/stage4b_phase1/stage4b_phase1_audit_report_v1.md`.
- Phase 1 approved categorical manifest: `reports/general_clustering/stage4b_phase1/stage4b_categorical_feature_manifest_v1.csv`.
- Phase 1 audit/extraction script: `scripts/experiments/general_clustering/audit_stage4b_categoricals.py`.
- Numerical split matrices documented by Stage 1B: `data/processed/general_clustering/matrices/core6_discovery.parquet` and `data/processed/general_clustering/matrices/core6_validation.parquet`.
- Their associated key sidecars are represented by the four composite-key columns in each split-specific matrix (Stage 1B documents four keys plus six scaled features). Neither matrix was opened during this access review.

The Phase 1 manifest documents these categorical source variables and derivations:

| Requested feature | Categorical source | Approved interpretation/derivation |
|---|---|---|
| `ownership_form` | raw `b2i204` | Gender-neutral ownership categories; raw codes 1/2/3 collapse to `PROPRIETARY`, with remaining documented ownership labels preserved. |
| `nic_section` | raw `b2i202a` | NIC-2008 division mapped to nominal A–U section through the project NIC crosswalk. |
| `b2i227` | raw `b2i227` | Code labels `1` = Yes, `2` = No. |
| `b2i222` | raw `b2i222` | Code labels `1` = Yes, `2` = No. |
| `b2i223` | raw `b2i223` | Code labels `1` = Yes, `2` = No. |

`b2i209` and `b2i210` are not part of this P2-DV feature set. The Phase 1 manifest/report gives the semantic definitions and distribution audit, but does not provide a row-keyed categorical extract suitable for this construction.

## Why split-restricted retrieval cannot be guaranteed from the available source

The documented row-level categorical source is `CSV_ASUSE2025/CSV_ASUSE2025/asuseL2.csv`, a flat CSV (listed file size: 98,457,543 bytes). The existing Phase 1 script does not use a pre-partitioned or indexed Discovery/Validation source. Its `target_keys()` function reads key, scope, eligibility, and split columns from the Stage 1A split manifest, which includes Holdout assignments. The CSV extraction then streams every raw L2 line, parses the four key fields for each line, and checks those keys against the Discovery/Validation allowlist; it parses candidate categorical cells only after a key matches.

That historical process avoids retaining or parsing categorical cells for nonmatching rows, but it still scans raw records and reads their key prefixes. The audit report explicitly states that nonmatching row identifier prefixes were parsed. This execution is now prohibited: this P2-DV authorization says not to use/read the Stage 1A manifest and not to scan Holdout records or keys. Because the source is a flat CSV and no split-aware index or separately partitioned categorical extract is documented, direct Discovery/Validation retrieval cannot be guaranteed without scanning non-target records. The Stage 1B matrices provide independent split-specific numerical rows and key allowlists, but they do not provide the categorical source values or an index into the raw CSV.

## Required next input or authorization

Provide one of the following before P2-DV construction resumes:

1. Separate row-keyed categorical extracts for Discovery and Validation, each prepared through a documented process that accesses only its approved split and contains only the five approved categorical fields plus the exact composite-key sidecar; or
2. A separately approved, documented split-restricted extraction method/source with an index that can retrieve requested Discovery or Validation rows without scanning or reading Holdout rows, keys, or values.

If producing such extracts requires a process that scans the raw L2 source or accesses split assignments, that preparation requires its own explicit authorization and must specify precisely which data are read. No extraction method was invented or executed in this phase.

## Work not performed

- No Stage 1A manifest read, queried, hashed, or inspected.
- No canonical master, raw CSV, Discovery/Validation matrix, or key-sidecar row values read.
- No Holdout file, row, key, assignment, or feature value accessed.
- No category mapping built from project rows; no Validation category check performed.
- No mixed-data representation, matrix, or project-derived output created.
- No distribution calculation, gamma calculation, model fit/predict, clustering, or optimization performed.
- No package installation or upgrade performed.
- No project-data or protected-artifact checksum calculated.

## Counts and validation status

| Item | Status |
|---|---|
| CORE6 Discovery expected rows | 463,255 (documented only; not opened) |
| CORE6 Validation expected rows | 99,255 (documented only; not opened) |
| Representation rows/columns created | 0 / 0 |
| Key alignment checks against actual split keys | Not run; key values were not accessed |
| Numerical preservation checks | Not run; matrix rows were not accessed |
| P2-REP frame validation on project values | Not run |
| Test suite | Not run; no implementation change was made |
| Output checksums | None; no project outputs were created |

**Verdict: BLOCKED pending an approved split-restricted categorical source or separately authorized safe source-preparation step.**
