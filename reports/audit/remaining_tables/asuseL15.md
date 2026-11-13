# asuseL15 — structural audit

- File: `D:\Unsupervised\CSV_ASUSE2025\CSV_ASUSE2025\asuseL15.csv`
- Size: 32.32 MB
- Rows: 321,855
- Columns: 38
- Has composite key: True
- Unique composite keys: 321,855
- Rows per key (avg): 1.0
- L2 coverage: 45.163%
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
|         14 | item_1301   |        1 |
|         15 | item_1302   |        1 |
|         16 | item_1303   |        1 |
|         17 | item_1304   |        1 |
|         18 | item_1305   |        1 |
|         19 | item_1306   |        1 |
|         20 | item_1307   |        1 |
|         21 | item_1308   |        1 |
|         22 | item_1309   |        1 |
|         23 | item_1311   |        1 |
|         24 | item_1312   |        1 |
|         25 | item_1313   |        1 |
|         26 | item_1314   |        1 |
|         27 | item_1315   |        1 |
|         28 | item_1316   |        1 |
|         29 | item_1317   |        1 |
|         30 | item_1318   |        1 |
|         31 | item_1319   |        1 |
|         32 | item_1321   |        1 |
|         33 | item_1322   |        1 |
|         34 | item_1323   |        1 |
|         35 | item_1324   |        1 |
|         36 | item_1325   |        5 |
|         37 | item_1326   |        5 |
|         38 | mult        |       20 |

## Missingness

| column   |   n_missing |   pct_missing |
|:---------|------------:|--------------:|
| b13i1325 |      177541 |        55.162 |
| b13i1326 |         203 |         0.063 |
| fsu      |           0 |         0     |
| b13i1316 |           0 |         0     |
| b13i1309 |           0 |         0     |
| b13i1311 |           0 |         0     |
| b13i1312 |           0 |         0     |
| b13i1313 |           0 |         0     |
| b13i1314 |           0 |         0     |
| b13i1315 |           0 |         0     |
| b13i1318 |           0 |         0     |
| b13i1317 |           0 |         0     |
| sch      |           0 |         0     |
| b13i1319 |           0 |         0     |
| b13i1321 |           0 |         0     |
| b13i1322 |           0 |         0     |
| b13i1323 |           0 |         0     |
| b13i1324 |           0 |         0     |
| b13i1308 |           0 |         0     |
| b13i1307 |           0 |         0     |
| b13i1306 |           0 |         0     |
| b13i1305 |           0 |         0     |
| sec      |           0 |         0     |
| nssreg   |           0 |         0     |
| dist     |           0 |         0     |
| strm     |           0 |         0     |
| sstrm    |           0 |         0     |
| subrnd   |           0 |         0     |
| sro      |           0 |         0     |
| segno    |           0 |         0     |
| sss      |           0 |         0     |
| estno    |           0 |         0     |
| level    |           0 |         0     |
| b13i1301 |           0 |         0     |
| b13i1302 |           0 |         0     |
| b13i1303 |           0 |         0     |
| b13i1304 |           0 |         0     |
| mlt      |           0 |         0     |

## SchemeMatch inclusion recommendation

**LIKELY INCLUDE — enterprise characteristics**

Block 15 typically carries enterprise-level summary flags (GVA, production, etc.). Good clustering signal.
