# asuseL4 — structural audit

- File: `D:\Unsupervised\CSV_ASUSE2025\CSV_ASUSE2025\asuseL4.csv`
- Size: 184.27 MB
- Rows: 2,894,175
- Columns: 17
- Has composite key: True
- Unique composite keys: 691,558
- Rows per key (avg): 4.185
- L2 coverage: 97.04%
- Orphan keys (in table but not L2): 0

## Columns (from Layout workbook)

|   position | var_name        |   length |
|-----------:|:----------------|---------:|
|          1 | fsu             |        5 |
|          2 | schedule        |        3 |
|          3 | sector          |        1 |
|          4 | nss_region      |        3 |
|          5 | district        |        2 |
|          6 | stratum         |        2 |
|          7 | sub_stratum     |        2 |
|          8 | sub_round       |        1 |
|          9 | sub_region      |        4 |
|         10 | segment         |        1 |
|         11 | SSS_no          |        2 |
|         12 | est_no          |        3 |
|         13 | level           |        2 |
|         14 | item_no_04      |        3 |
|         15 | product_code_04 |        3 |
|         16 | value_04        |       12 |
|         17 | mult            |       20 |

## Missingness

| column   |   n_missing |   pct_missing |
|:---------|------------:|--------------:|
| b3c3     |     1412602 |        48.808 |
| fsu      |           0 |         0     |
| segno    |           0 |         0     |
| b3c4     |           0 |         0     |
| b3c2     |           0 |         0     |
| level    |           0 |         0     |
| estno    |           0 |         0     |
| sss      |           0 |         0     |
| sro      |           0 |         0     |
| sch      |           0 |         0     |
| subrnd   |           0 |         0     |
| sstrm    |           0 |         0     |
| strm     |           0 |         0     |
| dist     |           0 |         0     |
| nssreg   |           0 |         0     |
| sec      |           0 |         0     |
| mlt      |           0 |         0     |

## SchemeMatch inclusion recommendation

**REVIEW — operating-expense candidate**

Likely contains operating expenses by category (energy, rent, materials, wages). High cardinality aux-table, same pattern as L6. Candidate continuous feature after aggregation. Confirm from layout before use.
