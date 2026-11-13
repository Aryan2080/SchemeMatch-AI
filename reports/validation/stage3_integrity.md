# Stage 3 — Structural Integrity

**Target artefact:** `data/processed/master_establishment.parquet`
**Run date (local):** 2026-11-08

## Headline

| Check | Expected | Observed | Verdict |
|---|---|---|---|
| Master row count | 712,651 | **712,651** | PASS |
| Master column count | 199 | **199** | PASS |
| Composite-key components | 4 (`fsu`, `segno`, `sss`, `estno`) | 4 | PASS |
| Composite-key dtype in parquet | `string` for all 4 | `string` for all 4 | PASS |
| Key component widths (official layout) | fsu=5, segno=1, sss=2, estno=3 | fsu=5, segno=1, sss=2, estno=3 (712,651/712,651) | PASS |
| Nulls in any key component | 0 | 0 across all 4 | PASS |
| Empty strings in any key component | 0 | 0 across all 4 | PASS |
| Duplicate composite keys | 0 | 0 (712,651 unique) | PASS |
| Master key set == L2 key set | symmetric diff = 0 | **0** | PASS |
| Duplicate column names | 0 | 0 | PASS |
| Collisions between raw L2 cols and derived cols | 0 | 0 | PASS |

## Composite key widths — authoritative verification

**Rule 3-4 authority:** official NSS 2025 layout workbook `NSS_ASUSE_2025_Layout_mult_post.xlsx`, sheet "Data Layout ASUSE 2025 ", level-02 header.

| Key | Layout item (Block 1) | Layout length | Observed in raw L2 (all 712,651 rows) | Observed in master |
|---|---|---:|---|---|
| `fsu` | Item 1 (FSU Serial No.) | **5** | {5: 712,651} | {5: 712,651} |
| `segno` | Item 3 (Segment no.) | **1** | {1: 712,651} | {1: 712,651} |
| `sss` | Item 4 (Second-stage-stratum no.) | **2** | {2: 712,651} | {2: 712,651} |
| `estno` | Item 5 (Sample establishment no.) | **3** | {3: 712,651} | {3: 712,651} |

**Amendment acknowledged:** the Stage 2 contract test `test_01_composite_key_preserves_leading_zeros` audited widths for fsu, estno, sss but **omitted segno**. Segno is universally 1 character wide (single digit); its leading-zero semantics are inapplicable (no 1-char string can have a leading zero). A Stage 3 test (`test_val_01_segno_width_is_1`) now covers it explicitly.

### Leading-zero counts (evidence the string dtype preserved them)

| Key | Rows with leading zero | Example |
|---|---:|---|
| `fsu` | 274,939 (38.6%) | `"06633"` |
| `segno` | 0 | n/a (1-char) |
| `sss` | 123,025 (17.3%) | `"04"` |
| `estno` | 712,139 (99.9%) | `"002"` |

If any key had been silently cast to integer at any pipeline stage, the leading-zero rows would have collapsed. All counts match the raw CSV byte-for-byte (verified by full-file scan).

## Admin codes and `mlt`

All 10 admin codes are stored as `string`; `mlt` is stored as `int64` (preserved separately from any derived feature, Rule 9):

| Column | Arrow dtype |
|---|---|
| `sch`, `sec`, `nssreg`, `dist`, `strm`, `sstrm`, `subrnd`, `sro`, `level` | `string` |
| `mlt` | `int64` |

## Column inventory

Breakdown of the 199 master columns by source layer (full list in `master_schema_validation.csv`):

| Source | Columns |
|---|---:|
| L2 base (raw) | 60 |
| L2 derived | 4 |
| L3 base | 25 (admin duplicates dropped during merge) |
| L5 aggregate | 11 |
| L6 aggregate | 5 |
| L7 aggregate | 9 |
| L8 aggregate | 14 |
| L9 aggregate | 18 |
| L10 aggregate | 12 |
| L11 aggregate | 12 |
| L12 aggregate | 12 |
| L15 aggregate | 23 |
| **Total** | **199** |

Full column→source assignment is in the CSV; verified no collisions between raw L2 column names and any derived column name.

## Overall verdict — **PASS**

All structural integrity checks pass. No invariant is violated; no column is duplicated; the master key set equals the L2 key set with zero difference; all composite-key widths match the official layout and are preserved as `string` dtype.
