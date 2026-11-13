# asuseL13 — structural audit

- File: `D:\Unsupervised\CSV_ASUSE2025\CSV_ASUSE2025\asuseL13.csv`
- Size: 3.17 MB
- Rows: 49,596
- Columns: 16
- Has composite key: True
- Unique composite keys: 24,130
- Rows per key (avg): 2.055
- L2 coverage: 3.386%
- Orphan keys (in table but not L2): 0

## Columns (from Layout workbook)

|   position | var_name    |   length |
|-----------:|:------------|---------:|
|          1 | fsu         |        5 |
|          2 | schedule    |        3 |
|          3 | sector      |        1 |
|          4 | nss_region  |        3 |
|          5 | district    |        2 |
|          6 | stratum     |        2 |
|          7 | sub_stratum |        2 |
|          8 | sub_round   |        1 |
|          9 | sub_region  |        4 |
|         10 | segment     |        1 |
|         11 | SSS_no      |        2 |
|         12 | est_no      |        3 |
|         13 | level       |        2 |
|         14 | item_no_13  |        4 |
|         15 | Amount_13   |       12 |
|         16 | mult        |       20 |

## Missingness

| column   |   n_missing |   pct_missing |
|:---------|------------:|--------------:|
| fsu      |           0 |             0 |
| sch      |           0 |             0 |
| sec      |           0 |             0 |
| nssreg   |           0 |             0 |
| dist     |           0 |             0 |
| strm     |           0 |             0 |
| sstrm    |           0 |             0 |
| subrnd   |           0 |             0 |
| sro      |           0 |             0 |
| segno    |           0 |             0 |
| sss      |           0 |             0 |
| estno    |           0 |             0 |
| level    |           0 |             0 |
| b11pt1c2 |           0 |             0 |
| b11pt1c3 |           0 |             0 |
| mlt      |           0 |             0 |

## SchemeMatch inclusion recommendation

**LIKELY EXCLUDE — meta / summary**

Small (~3 MB). Often holds generated totals or schedule-level meta. Derivative of other blocks; adds no fresh signal for clustering.
