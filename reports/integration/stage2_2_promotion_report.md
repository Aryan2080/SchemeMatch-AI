# Stage 2.2 — Official Dataset Promotion Report

**Status:** PROMOTION COMPLETE. All checks PASS.
**Date (local):** 2026-11-09.
**Executor:** `scripts/promote_stage2_2.py` (see for the exact order of operations).

## 1. Decision

Per the Stage 2.2 Promotion Authorization (2026-11-09), the Stage 2.2 integration dataset has been promoted to the canonical accepted location:

- **Promoted:** `D:\Unsupervised\data\stage2_2\master_establishment.parquet` (712,651 × 200)
- **Canonical (now holds Stage 2.2):** `D:\Unsupervised\data\processed\master_establishment.parquet`
- **Pre-promotion Stage 2 canonical:** archived to `D:\Unsupervised\data\archive\stage2_master_establishment_199cols.parquet`

The canonical dataset is now officially the **SchemeMatch Official Integrated Dataset — Stage 2.2**.

## 2. SHA-256 hashes (end-to-end provenance)

| Role | Path | SHA-256 |
|---|---|---|
| Pre-promotion Stage 2 canonical | `data/processed/master_establishment.parquet` (as of pre-promotion) | `6538826a7c12eb83bb5c61a73ce9c07be1e370a154c6f03522682be68d4b7fee` |
| Stage 2.2 candidate source | `data/stage2_2/master_establishment.parquet` | `6730bb63a11807a01afad3c688897a5dc5bb1ff44be137d7d470df5f29e6b5e4` |
| Stage 2.2 tmp copy (pre-rename) | `data/processed/master_establishment.parquet.tmp` | `6730bb63a11807a01afad3c688897a5dc5bb1ff44be137d7d470df5f29e6b5e4` (matches candidate) |
| Promoted canonical (post-rename) | `data/processed/master_establishment.parquet` | `6730bb63a11807a01afad3c688897a5dc5bb1ff44be137d7d470df5f29e6b5e4` (matches candidate) |
| Stage 2 archive (post-promotion) | `data/archive/stage2_master_establishment_199cols.parquet` | `6538826a7c12eb83bb5c61a73ce9c07be1e370a154c6f03522682be68d4b7fee` (matches pre-promotion canonical) |
| Stage 2.1 source (post-promotion) | `data/stage2_1/master_establishment.parquet` | `4f748e1b98b34b8e4b6b960af9a2b1c7b1283f0b9d063c2a8ed7a6fd311e0fb2` (unchanged) |
| Stage 2.2 source (post-promotion) | `data/stage2_2/master_establishment.parquet` | `6730bb63a11807a01afad3c688897a5dc5bb1ff44be137d7d470df5f29e6b5e4` (unchanged) |

Programmatic log of these hashes is at `data/archive/stage2_2_promotion_hashes.json` for future provenance checks.

## 3. Pre-promotion preservation

- **Original Stage 2 canonical** archived (SHA-verified byte-for-byte) at `data/archive/stage2_master_establishment_199cols.parquet` — 38,484,401 bytes.
- **Stage 2.1 master** at `data/stage2_1/master_establishment.parquet` — unchanged (SHA verified pre vs post).
- **Stage 2.2 source** at `data/stage2_2/master_establishment.parquet` — unchanged (SHA verified pre vs post).
- **All auxiliary parquets** under `data/interim/` and `data/stage2_1/` — unchanged.
- **All validation evidence** under `reports/validation/` — unchanged.
- **Raw ASUSE CSVs** under `CSV_ASUSE2025/` — unchanged (SHA-256 baseline recorded in `reports/validation/raw_csv_sha256_baseline.csv` still valid).

## 4. Pre-promotion verification (Phase 2 of the promote script)

| Check | Expected | Observed | Verdict |
|---|---|---|---|
| Candidate dimensions | 712,651 × 200 | 712,651 × 200 | PASS |
| `fixed_assets_land_net_additions_rs` present, exactly once | 1 occurrence | 1 | PASS |
| Non-null count for the new feature | 6,140 | 6,140 | PASS |
| `taxes_on_production_rs` present | yes | yes | PASS |
| `total_output_value_rs` absent (Stage 2.1 rename) | absent | absent | PASS |
| `fixed_assets_depreciation_rs` absent | absent | absent | PASS |
| L11 corrected feature names present (`fixed_assets_owned_market_value_rs`, `_hired_market_value_rs`, `_net_additions_owned_rs`, `_rent_payable_hired_rs`, 3× land features) | all 7 | all 7 | PASS |
| Composite-key dtype `string` | yes for 4 keys | yes | PASS |
| Composite-key set equality with L2 | symmetric difference 0 | 0 | PASS |
| Schema delta vs Stage 2.1 | `+fixed_assets_land_net_additions_rs` only | as expected | PASS |

## 5. Atomic promotion (Phase 3)

1. Stage 2.2 source copied to `data/processed/master_establishment.parquet.tmp`.
2. Temp file SHA-256 computed and compared bit-for-bit against the Stage 2.2 source — match confirmed.
3. `os.replace(tmp, canonical)` — atomic rename on Windows (same volume).
4. Stage 2.2 source file untouched post-replace (SHA re-checked).

## 6. Post-promotion verification (Phase 4)

| Check | Expected | Observed | Verdict |
|---|---|---|---|
| Promoted canonical SHA matches Stage 2.2 candidate | equal | equal | PASS |
| Promoted canonical rows × cols | 712,651 × 200 | 712,651 × 200 | PASS |
| `fixed_assets_land_net_additions_rs` present | yes | yes | PASS |
| New feature non-null count | 6,140 | 6,140 | PASS |
| Stage 2 archive SHA unchanged | equal to pre-promotion canonical | equal | PASS |
| Stage 2.1 source SHA unchanged | equal to pre-check value | equal | PASS |
| Stage 2.2 source SHA unchanged | equal to pre-check value | equal | PASS |

## 7. Full regression test run (post-promotion)

```
D:\Unsupervised\.venv\Scripts\python.exe -m pytest tests -q
.....................................................................   [100%]
69 passed in 59.88s
```

| Suite | Count | Result |
|---|---:|---|
| `tests/test_aggregation_contracts.py` (Stage 2) | 25 | PASS |
| `tests/test_validation_contracts.py` (Stage 3) | 14 | PASS |
| `tests/test_stage2_1_contracts.py` (Stage 2.1) | 16 | PASS |
| `tests/test_stage2_2_contracts.py` (Stage 2.2) | 14 | PASS |
| **Total** | **69** | **69 PASS, 0 FAIL, 0 XFAIL** |

**One small test adjustment was needed** after promotion: `test_s21_07_l8_rename_preserves_values` previously compared the Stage 2.1 `taxes_on_production_rs` against `total_output_value_rs` read from `data/processed/`. Post-promotion, `data/processed/` no longer carries the old name — the test now reads from the Stage 2 archive at `data/archive/stage2_master_establishment_199cols.parquet` instead, which is the authoritative source for the pre-rename column going forward. No test coverage was lost.

## 8. Project reference updates

- `README.md` updated to identify the canonical dataset as **SchemeMatch Official Integrated Dataset — Stage 2.2** with the new version table and lineage/validation report index.
- Memory (`C:\Users\Balaji\.claude\projects\D--Unsupervised\memory\project_stage2_2_rebuild.md`) and this promotion report provide the durable record.

## 9. Canonical dataset reference card

| Property | Value |
|---|---|
| Version | **Stage 2.2** |
| Canonical path | `data/processed/master_establishment.parquet` |
| SHA-256 | `6730bb63a11807a01afad3c688897a5dc5bb1ff44be137d7d470df5f29e6b5e4` |
| Rows | 712,651 |
| Columns | 200 |
| New feature in Stage 2.2 | `fixed_assets_land_net_additions_rs` (6,140 non-null) |
| Composite-key preserved as string | fsu=5, segno=1, sss=2, estno=3 |
| Row groups | 15 |
| L8 item 771 column name | `taxes_on_production_rs` |
| L11 component set | `{1002..1012}` per Vol II |
| L11 `fixed_assets_depreciation_rs` | NOT present (removed) |
| L2-derived features | `ownership_form`, `is_exporter`, `tenure_under_current_owner_at_location`, `b2i215_invalid_year_flag` |
| L6 orphan rows (preserved separately) | 32,806 at `data/interim/l6_orphan_rows.parquet` |
| Raw CSVs (unchanged) | 16 files under `CSV_ASUSE2025/` — SHA baseline in `reports/validation/raw_csv_sha256_baseline.csv` |
| Regression tests | 69 / 69 passing |

## 10. Stopping point honoured

- Stage 4 has **not** been started.
- No feature selection, cleaning, imputation, encoding, scaling, pruning, or clustering has been performed.
- All prior dataset versions and validation evidence remain preserved.
- All operations remain on the D: drive.

Awaiting your explicit authorization to begin Stage 4.
