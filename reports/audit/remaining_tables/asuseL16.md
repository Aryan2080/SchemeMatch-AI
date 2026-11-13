# asuseL16 — structural audit

- File: `D:\Unsupervised\CSV_ASUSE2025\CSV_ASUSE2025\asuseL16.csv`
- Size: 131.41 MB
- Rows: 2,124,575
- Columns: 16
- Has composite key: True
- Unique composite keys: 708,223
- Rows per key (avg): 3.0
- L2 coverage: 99.372%
- Orphan keys (in table but not L2): 46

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
|         14 | item_no_16  |        4 |
|         15 | amount_16   |       12 |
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
| b14c2    |           0 |             0 |
| b14c3    |           1 |             0 |
| mlt      |           0 |             0 |

## SchemeMatch inclusion recommendation

**REVIEW — remarks or supplementary**

Block 16 frequently carries open-ended remarks or supplementary indicators. May or may not help clustering.
