# L7 export-receipts vs. L2 exporter flag — consistency audit

- L2 variable **b2i220** = "Whether the establishment is an exporting unit". Codes per Layout: 1 = yes, 2 = no.
- L2 variable **b2i221** = "If 220 = yes, whether export is done directly/indirectly" (skip-logic child of b2i220).
- L7 (table `asuseL7`) holds export-related receipts; one establishment may have multiple L7 rows.
- L7 columns: `['fsu', 'sch', 'sec', 'nssreg', 'dist', 'strm', 'sstrm', 'subrnd', 'sro', 'segno', 'sss', 'estno', 'level', 'b6c2', 'b6c3', 'mlt']`.

## Population counts

| population                                             |   count |   pct_of_l2 |
|:-------------------------------------------------------|--------:|------------:|
| L2 establishments (total)                              |  712651 |     100     |
| L2 b2i220 = 1 (marked exporter)                        |     197 |       0.028 |
| L2 b2i220 = 2 (marked non-exporter)                    |  712454 |      99.972 |
| Establishments with ≥ 1 L7 record                      |  111442 |      15.638 |
| Marked exporter AND L7 record present                  |     196 |       0.028 |
| Marked exporter AND no L7 record (mismatch A)          |       1 |       0     |
| L7 record present AND NOT marked exporter (mismatch B) |  111246 |      15.61  |
| Neither flagged nor present in L7                      |  601208 |      84.362 |

## Mismatch A — marked exporter (b2i220 = 1) WITHOUT any L7 record

Rows: **1**. b2i221 (direct/indirect) distribution for these rows:

|   b2i221 |   count |   pct |
|---------:|--------:|------:|
|        2 |       1 |   100 |

Sample of 10 such establishments:

|   fsu |   segno |   sss |   estno |   b2i220 |   b2i221 | l7_record_present   | is_exporter_l2   |
|------:|--------:|------:|--------:|---------:|---------:|:--------------------|:-----------------|
| 94730 |       1 |    14 |     001 |        1 |        2 | False               | True             |

**Interpretation to verify from Vol II:** L7 may be populated only when the establishment reported one or more concrete export receipts in the reference period. An establishment that identifies itself as an exporter (b2i220 = 1) but had zero export receipts in the period could legitimately appear with no L7 row.

## Mismatch B — L7 record present but b2i220 ≠ 1

Rows: **111,246**. b2i220 distribution for these establishments:

|   b2i220 |   count |   pct |
|---------:|--------:|------:|
|        2 |  111246 |   100 |

Sample of 10 such establishments:

|   fsu |   segno |   sss |   estno |   b2i220 |   b2i221 | l7_record_present   | is_exporter_l2   |
|------:|--------:|------:|--------:|---------:|---------:|:--------------------|:-----------------|
| 06633 |       1 |    13 |     001 |        2 |      nan | True                | False            |
| 06633 |       1 |    04 |     001 |        2 |      nan | True                | False            |
| 06633 |       1 |    04 |     002 |        2 |      nan | True                | False            |
| 06633 |       1 |    06 |     001 |        2 |      nan | True                | False            |
| 06633 |       1 |    07 |     001 |        2 |      nan | True                | False            |
| 06633 |       1 |    07 |     002 |        2 |      nan | True                | False            |
| 06631 |       1 |    14 |     002 |        2 |      nan | True                | False            |
| 06631 |       1 |    07 |     001 |        2 |      nan | True                | False            |
| 06631 |       1 |    08 |     002 |        2 |      nan | True                | False            |
| 06631 |       2 |    13 |     005 |        2 |      nan | True                | False            |

**Interpretation to verify from Vol II:** L7 may also capture indirect export receipts (merchant-exporter sales etc.) which an establishment might report without claiming the b2i220 = 1 self-identification.

## Decisions

- The authoritative **`is_exporter`** indicator for clustering is derived from **L2 b2i220**, not from L7 record presence.
- An additional **audit-only** indicator **`l7_record_present`** is defined for coverage diagnostics. It is NOT a clustering feature.
- Mismatches above are preserved and flagged. They are not reconciled by overwriting either source.
- The exact L7 aggregation (sum of export receipts etc.) is specified in `reports/audit/auxiliary_aggregation_specification.md` and requires Vol II verification before execution.

---

## Important correction — L7 is Block 6, not "export-related receipts"

The brief and this project's README both label `asuseL7.csv` as *"export-related receipts"*. The data refutes that:

- L7's two content columns are `b6c2` (Item no., Block 6) and `b6c3` (Value in Rs., Block 6). The Layout workbook (sheet "Data Layout", rows 198–216) explicitly states `LEVEL - 07 (Block 6)`.
- `b6c2` carries item codes 731–736 only. In the sample of 20,000 rows:
    - 731 → 18.4% (also 731 = ~75% of the file in aggregate — see below)
    - 736 → 77.7%
    - 732 → 3.8%
    - 733–735 → < 0.1%
- The mismatch pattern (only 197 establishments self-identify as exporters via `b2i220 = 1` but 111,442 have L7 records) is incompatible with L7 being an export-only register.

**Likely actual content:** Block 6 of the ASUSE schedule covers a receipts sub-section — possibly "other receipts" or a work-done breakdown — whose top items (731, 736) carry the bulk of records. Items 731–736 require Vol II confirmation before any aggregation.

**Status:** L7 content classification is **UNRESOLVED** until Vol II is consulted. The `l7_record_present` indicator remains defined and audit-only. No `has_export` feature will be derived from L7.

Supplemental file: `data/external/l7_b6c2_item_frequencies.csv` (full-file, written alongside the amendment).
