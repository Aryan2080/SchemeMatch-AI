# asuseL1 — structural audit

- File: `D:\Unsupervised\CSV_ASUSE2025\CSV_ASUSE2025\asuseL1.csv`
- Size: 53.28 MB
- Rows: 729,054
- Columns: 21
- Has composite key: True
- Unique composite keys: 729,054
- Rows per key (avg): 1.0
- L2 coverage: 100.0%
- Orphan keys (in table but not L2): 16,403

## Columns (from Layout workbook)

|   position | var_name                                |   length |
|-----------:|:----------------------------------------|---------:|
|          1 | fsu                                     |        5 |
|          2 | schedule                                |        3 |
|          3 | sector                                  |        1 |
|          4 | nss_region                              |        3 |
|          5 | district                                |        2 |
|          6 | stratum                                 |        2 |
|          7 | sub_stratum                             |        2 |
|          8 | sub_round                               |        1 |
|          9 | sub_region                              |        4 |
|         10 | segment                                 |        1 |
|         11 | SSS_no                                  |        2 |
|         12 | est_no                                  |        3 |
|         13 | level                                   |        2 |
|         14 | survey_code                             |        1 |
|         15 | status_code                             |        1 |
|         16 | reason_for_original_sample_not_surveyed |        1 |
|         17 | response_code                           |        1 |
|         18 | informant_code                          |        1 |
|         19 | date_of_survey                          |       10 |
|         20 | canvass_time                            |        3 |
|         21 | mult                                    |       20 |

## Missingness

| column   |   n_missing |   pct_missing |
|:---------|------------:|--------------:|
| b1i8     |      703803 |        96.536 |
| stc      |       16042 |         2.2   |
| fsu      |           0 |         0     |
| estno    |           0 |         0     |
| time     |           1 |         0     |
| date     |           0 |         0     |
| infcode  |           0 |         0     |
| b1i9     |           0 |         0     |
| svc      |           0 |         0     |
| level    |           0 |         0     |
| sss      |           0 |         0     |
| sch      |           0 |         0     |
| segno    |           0 |         0     |
| sro      |           0 |         0     |
| subrnd   |           0 |         0     |
| sstrm    |           0 |         0     |
| strm     |           0 |         0     |
| dist     |           0 |         0     |
| nssreg   |           0 |         0     |
| sec      |           0 |         0     |
| mlt      |           0 |         0     |

## SchemeMatch inclusion recommendation

**INCLUDE — for frame diagnostics only**

Contains survey status codes (svc, b1i8, b1i9) needed to diagnose join integrity against L2. Already used to resolve the L6-orphan issue. Not for clustering features.
