# SchemeMatch — Beneficiary Clustering for Scheme Matching

Unsupervised clustering of micro-enterprise establishments from ASUSE 2025 to support a downstream government scheme eligibility/recommendation layer.

The current repository covers **data preparation only**: audit → EDA → cleaning → preprocessing → feature engineering → integration → final validation. Clustering is explicitly out of scope at this stage.

## Environment

- OS: Windows 11
- Python: 3.11.9 (virtual environment at `.venv/`)
- All project outputs, caches, and temporary files are kept on the **D:** drive.

Environment variables used during development:

| Variable | Value |
|---|---|
| `CLAUDE_CONFIG_DIR` | `D:\claude-config` |
| `CLAUDE_CODE_TMPDIR` | `D:\claude-tmp` |
| `TEMP` / `TMP` | `D:\claude-tmp` |
| `PIP_CACHE_DIR` | `D:\claude-tmp\pip-cache` |

### Setup

```powershell
D:\Unsupervised\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

## Data sources

Official ASUSE 2025 microdata (Government of India) is kept **immutable** under `CSV_ASUSE2025/CSV_ASUSE2025/`. The active target tables for SchemeMatch are:

| Table | Role | Rows (approx.) |
|---|---|---:|
| `asuseL2.csv` | Establishment profile (base) | 712,651 |
| `asuseL3.csv` | Reference period | 712,651 |
| `asuseL6.csv` | Receipts | 4,321,173 |
| `asuseL7.csv` | Other receipts (Block 6) — not export-specific; see `reports/audit/l7_export_consistency.md` | 215,193 |
| `asuseL9.csv` | Employment | 1,678,499 |
| `asuseL11.csv` | Fixed assets | 4,113,262 |
| `asuseL12.csv` | Outstanding loans | 193,922 |

Composite establishment key: `fsu + segno + sss + estno`.
Survey multiplier column: `mlt`.

Additional CSVs (L1, L4, L5, L8, L10, L13–L16) are present but not part of the current scope.

## Directory layout

```
D:\Unsupervised\
├── data\
│   ├── raw\          ← pointer to immutable CSVs (never modified)
│   ├── interim\      ← chunked parquet, aggregated auxiliaries
│   ├── processed\    ← cleaned, merged establishment table
│   └── external\     ← Feature Dictionary, Layout workbook extracts
├── notebooks\        ← numbered development notebooks (01_, 02_, …)
├── src\schememmatch\ ← reusable Python modules
├── reports\
│   ├── audit\        ← schema, keys, row-count reports
│   ├── eda\          ← markdown/HTML summaries
│   └── figures\      ← saved plots
├── logs\             ← run logs per notebook/module
├── tests\
└── CSV_ASUSE2025\    ← immutable source microdata
```

## Development workflow

| Stage | Driver | Status |
|---|---|---|
| 1a Data audit (all target tables) | `01_data_audit.ipynb` | complete |
| 1b EDA on L2 | `02_eda_l2.ipynb` | complete |
| 1c EDA on auxiliary tables | `03_eda_aux_tables.ipynb` | complete |
| 2 Auxiliary aggregation & integration | `scripts/execute_aggregations.py` | complete |
| 3 Final validation | pending | pending |

Clustering begins **only after** all data-prep stages are validated and signed off.

## SchemeMatch Official Integrated Dataset — Stage 2.2

The canonical dataset promoted on 2026-11-09:

- **Version:** Stage 2.2
- **Canonical path:** `data/processed/master_establishment.parquet`
- **Dimensions:** **712,651 × 200**
- **New feature in Stage 2.2:** `fixed_assets_land_net_additions_rs` (item 1001 b10c5; 6,140 non-null reporters)
- **Test results:** 69 / 69 passing (25 Stage 2 + 14 Stage 3 + 16 Stage 2.1 + 14 Stage 2.2)

### Versioned archive

| Version | Location | Dimensions | Status |
|---|---|---|---|
| Stage 2 (original) | `data/archive/stage2_master_establishment_199cols.parquet` | 712,651 × 199 | archived, read-only |
| Stage 2.1 (L8/L11 corrections) | `data/stage2_1/master_establishment.parquet` | 712,651 × 199 | preserved |
| Stage 2.2 (land-net-additions added) | `data/stage2_2/master_establishment.parquet` | 712,651 × 200 | source of the promoted canonical |
| **Stage 2.2 promoted canonical** | `data/processed/master_establishment.parquet` | **712,651 × 200** | **accepted** |

### Lineage and validation reports

| Report | Location |
|---|---|
| Stage 2 aggregation run | `reports/integration/stage2_aggregation_run.md` |
| Stage 2 feature dictionary | `reports/integration/stage2_feature_dictionary.md` |
| Stage 2 final summary | `reports/integration/stage2_final_summary.md` |
| Stage 2.1 correction report | `reports/integration/stage2_1_correction_report.md` |
| Stage 2.1 feature lineage (+Stage 2.2 addendum) | `reports/integration/stage2_1_feature_lineage.md` |
| Stage 2.1 L11 final reconciliation | `reports/integration/stage2_1_l11_final_reconciliation.md` |
| Stage 2.1 validation summary | `reports/integration/stage2_1_validation_summary.md` |
| Stage 2.2 correction report | `reports/integration/stage2_2_correction_report.md` |
| Stage 2.2 validation summary | `reports/integration/stage2_2_validation_summary.md` |
| **Stage 2.2 promotion report** | `reports/integration/stage2_2_promotion_report.md` |
| Stage 3 validation (integrity, completeness, correctness, rules, lineage, reproducibility) | `reports/validation/stage3_*.md` and CSVs |
| Promotion SHA-256 hashes | `data/archive/stage2_2_promotion_hashes.json` |

### Reproduction

The original Stage 2 pipeline:

```powershell
D:\Unsupervised\.venv\Scripts\python.exe D:\Unsupervised\scripts\execute_aggregations.py
```

Stage 2.1 (L8/L11 corrections) and Stage 2.2 (land-net-additions):

```powershell
D:\Unsupervised\.venv\Scripts\python.exe D:\Unsupervised\scripts\execute_stage2_1_rebuild.py
D:\Unsupervised\.venv\Scripts\python.exe D:\Unsupervised\scripts\execute_stage2_2_rebuild.py
```

Promotion (safe atomic replace, with SHA archive):

```powershell
D:\Unsupervised\.venv\Scripts\python.exe D:\Unsupervised\scripts\promote_stage2_2.py
```

Full regression test run:

```powershell
D:\Unsupervised\.venv\Scripts\python.exe -m pytest tests -v
```

### Integrated auxiliary tables (Stage 2.2 canonical)

| Table | Vol II block | Master coverage of L2 |
|---|---|---:|
| L3 (reference period) | 1:1 with L2 | 100% |
| L5 (opex)             | Block 4     | 97.4% |
| L6 (receipts)         | Block 5     | 100% (32,806 orphans preserved separately) |
| L7 (other receipts)   | Block 6 — **NOT** export | 15.6% |
| L8 (GVA/NVA, incl. taxes on production item 771) | Block 7 — user-approved scope correction; GVA ≡ 766−765 and NVA ≡ 774−773 verified exact | 100% |
| L9 (employment)       | Block 8     | 100% |
| L10 (compensation)    | Block 9     | 27.6% |
| L11 (fixed assets + land features + net additions on land) | Block 10 — component set `{1002..1012}` per Vol II `1019 = Σ(1002..1012)`; depreciation feature removed; 4 land features including `fixed_assets_land_net_additions_rs` added | 98.1% |
| L12 (loans)           | Blocks 11 + 11.1 (Block 11.1 is empty in source) | 10.4% |
| L15 (ICT)             | Block 13 (items 1325/1326 excluded) | 45.2% |

Deferred (D5): L4, L14. Audit-only (D6): L1, L13, L16.

## Non-negotiable data-integrity rules

1. Never modify the original source CSVs.
2. Missing loan data **is not** zero loans — preserve as NaN.
3. Missing asset data **is not** zero assets — preserve as NaN.
4. Preserve leading zeros in identifiers and categorical codes (read as `string`).
5. Identifiers are never used as clustering features.
6. Sensitive attributes (social group, proprietor gender) are isolated from the initial clustering feature set.
7. Preserve the survey multiplier `mlt` for weighted analysis.
8. Outliers are retained unless a documented reason to drop them exists.
9. Large CSVs are read with chunking or dtype-controlled reads.
10. No invented codes, no silent value imputation, no fabricated financial formulas.
11. Every stage writes a log and a report.
12. Clustering does not begin until data preparation is complete.

## Reproducibility

- All stages are driven by numbered notebooks that import logic from `src/schememmatch/`.
- Figures are written to `reports/figures/` (PNG + SVG).
- Stage summaries are written to `reports/eda/` and `reports/audit/`.
- The pinned `requirements.txt` captures the exact runtime.
