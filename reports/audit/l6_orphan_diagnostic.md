# L6 orphan-key diagnostic

- L2 unique keys: **712,651**
- L6 orphan rows (full): **32,806**
- L6 unique orphan composite keys: **16,403**
- Composite key = `(fsu, segno, sss, estno)` as strings with leading zeros preserved.

Orphan rows saved to:
- `D:\Unsupervised\data\interim\l6_orphan_rows.parquet`
- `D:\Unsupervised\data\interim\l6_orphan_rows.csv`

## 1 · Representative orphan rows (first 20)

|   fsu | sch   |   sec |   nssreg |   dist |   strm |   sstrm |   subrnd |   sro |   segno |   sss |   estno |   level |   b5c2 |   b5c3 |   b5c4 |
|------:|:------|------:|---------:|-------:|-------:|--------:|---------:|------:|--------:|------:|--------:|--------:|-------:|-------:|-------:|
| 06633 | ESU   |     1 |      012 |     05 |     05 |      02 |        4 |  0110 |       1 |    12 |     001 |      06 |    563 |    nan |      0 |
| 06631 | ESU   |     1 |      012 |     05 |     05 |      02 |        4 |  0110 |       1 |    18 |     002 |      06 |    563 |    nan |      0 |
| 06610 | ESU   |     1 |      012 |     06 |     06 |      01 |        4 |  0110 |       1 |    11 |     001 |      06 |    563 |    nan |      0 |
| 06614 | ESU   |     1 |      011 |     21 |     21 |      01 |        4 |  0110 |       1 |    12 |     003 |      06 |    563 |    nan |      0 |
| 06615 | ESU   |     1 |      011 |     21 |     21 |      02 |        4 |  0110 |       1 |    08 |     001 |      06 |    563 |    nan |      0 |
| 06649 | ESU   |     1 |      011 |     22 |     22 |      02 |        4 |  0110 |       1 |    12 |     003 |      06 |    563 |    nan |      0 |
| 06648 | ESU   |     1 |      011 |     22 |     22 |      02 |        4 |  0110 |       1 |    08 |     001 |      06 |    563 |    nan |      0 |
| 06032 | ESU   |     1 |      013 |     02 |     02 |      01 |        4 |  0120 |       1 |    18 |     003 |      06 |    563 |    nan |      0 |
| 06033 | ESU   |     1 |      013 |     02 |     02 |      01 |        4 |  0120 |       1 |    05 |     001 |      06 |    563 |    nan |      0 |
| 06031 | ESU   |     1 |      013 |     10 |     10 |      01 |        4 |  0120 |       1 |    18 |     005 |      06 |    563 |    nan |      0 |
| 06016 | ESU   |     1 |      013 |     11 |     11 |      01 |        4 |  0120 |       9 |    01 |     001 |      06 |    563 |    nan |      0 |
| 06016 | ESU   |     1 |      013 |     11 |     11 |      01 |        4 |  0120 |       9 |    10 |     004 |      06 |    563 |    nan |      0 |
| 06017 | ESU   |     1 |      013 |     11 |     11 |      01 |        4 |  0120 |       9 |    10 |     003 |      06 |    563 |    nan |      0 |
| 06019 | ESU   |     1 |      013 |     11 |     11 |      01 |        4 |  0120 |       9 |    01 |     001 |      06 |    563 |    nan |      0 |
| 06768 | ESU   |     1 |      013 |     14 |     14 |      01 |        4 |  0121 |       1 |    18 |     006 |      06 |    563 |    nan |      0 |
| 06761 | ESU   |     1 |      013 |     15 |     15 |      01 |        4 |  0121 |       1 |    14 |     002 |      06 |    563 |    nan |      0 |
| 06792 | ESU   |     1 |      013 |     08 |     08 |      01 |        4 |  0122 |       1 |    14 |     001 |      06 |    563 |    nan |      0 |
| 06791 | ESU   |     1 |      013 |     09 |     09 |      01 |        4 |  0122 |       2 |    10 |     001 |      06 |    563 |    nan |      0 |
| 06794 | ESU   |     1 |      013 |     09 |     09 |      02 |        4 |  0122 |       9 |    10 |     001 |      06 |    563 |    nan |      0 |
| 06794 | ESU   |     1 |      013 |     09 |     09 |      02 |        4 |  0122 |       9 |    10 |     002 |      06 |    563 |    nan |      0 |

## 2 · Per-field value distribution within orphan rows (top 10 values per field)

| column   | value   |   count |   pct_of_orphans |
|:---------|:--------|--------:|-----------------:|
| fsu      | 01451   |     134 |            0.408 |
| fsu      | 01449   |      90 |            0.274 |
| fsu      | 86169   |      76 |            0.232 |
| fsu      | 04858   |      60 |            0.183 |
| fsu      | 04739   |      54 |            0.165 |
| fsu      | 00116   |      54 |            0.165 |
| fsu      | 04029   |      54 |            0.165 |
| fsu      | 04818   |      44 |            0.134 |
| fsu      | 00540   |      42 |            0.128 |
| fsu      | 86746   |      42 |            0.128 |
| sch      | ESU     |   32806 |          100     |
| sec      | 2       |   20342 |           62.007 |
| sec      | 1       |   12464 |           37.993 |
| nssreg   | 082     |    1700 |            5.182 |
| nssreg   | 271     |    1528 |            4.658 |
| nssreg   | 272     |    1468 |            4.475 |
| nssreg   | 031     |    1422 |            4.335 |
| nssreg   | 241     |    1250 |            3.81  |
| nssreg   | 081     |    1218 |            3.713 |
| nssreg   | 071     |    1094 |            3.335 |
| nssreg   | 093     |    1002 |            3.054 |
| nssreg   | 222     |     964 |            2.938 |
| nssreg   | 193     |     938 |            2.859 |
| dist     | 25      |    1696 |            5.17  |
| dist     | 22      |    1614 |            4.92  |
| dist     | 15      |    1394 |            4.249 |
| dist     | 01      |    1390 |            4.237 |
| dist     | 03      |    1274 |            3.883 |
| dist     | 06      |    1218 |            3.713 |
| dist     | 07      |    1214 |            3.701 |
| dist     | 02      |    1162 |            3.542 |
| dist     | 09      |    1152 |            3.512 |
| dist     | 11      |    1134 |            3.457 |
| strm     | 20      |   16146 |           49.217 |
| strm     | 01      |    4596 |           14.01  |
| strm     | 25      |     856 |            2.609 |
| strm     | 02      |     774 |            2.359 |
| strm     | 03      |     568 |            1.731 |
| strm     | 06      |     566 |            1.725 |
| strm     | 07      |     450 |            1.372 |
| strm     | 05      |     434 |            1.323 |
| strm     | 09      |     430 |            1.311 |
| strm     | 11      |     392 |            1.195 |
| sstrm    | 01      |   17946 |           54.703 |
| sstrm    | 02      |   13490 |           41.121 |
| sstrm    | 03      |    1284 |            3.914 |
| sstrm    | 04      |      86 |            0.262 |
| subrnd   | 4       |    9102 |           27.745 |
| subrnd   | 3       |    8486 |           25.867 |
| subrnd   | 2       |    7812 |           23.813 |
| subrnd   | 1       |    7406 |           22.575 |
| sro      | 2740    |    1352 |            4.121 |
| sro      | 0812    |    1344 |            4.097 |
| sro      | 0710    |    1094 |            3.335 |
| sro      | 0820    |    1078 |            3.286 |
| sro      | 1920    |     938 |            2.859 |
| sro      | 2720    |     854 |            2.603 |
| sro      | 0811    |     796 |            2.426 |
| sro      | 2423    |     782 |            2.384 |
| sro      | 0311    |     742 |            2.262 |
| sro      | 0320    |     730 |            2.225 |
| segno    | 1       |   20608 |           62.818 |
| segno    | 9       |    8490 |           25.879 |
| segno    | 2       |    3708 |           11.303 |
| sss      | 01      |    4156 |           12.668 |
| sss      | 08      |    4142 |           12.626 |
| sss      | 12      |    3572 |           10.888 |
| sss      | 18      |    3310 |           10.09  |
| sss      | 14      |    2670 |            8.139 |
| sss      | 07      |    2200 |            6.706 |
| sss      | 13      |    1706 |            5.2   |
| sss      | 11      |    1650 |            5.03  |
| sss      | 09      |    1618 |            4.932 |
| sss      | 06      |    1456 |            4.438 |
| estno    | 001     |   17086 |           52.082 |
| estno    | 002     |    6258 |           19.076 |
| estno    | 003     |    3270 |            9.968 |
| estno    | 004     |    1990 |            6.066 |
| estno    | 005     |    1166 |            3.554 |
| estno    | 006     |     882 |            2.689 |
| estno    | 007     |     490 |            1.494 |
| estno    | 008     |     322 |            0.982 |
| estno    | 009     |     272 |            0.829 |
| estno    | 010     |     172 |            0.524 |
| level    | 06      |   32806 |          100     |

## 3 · String-normalisation profile of orphan ID fields

| column   |   n_null |   n_empty_string |   n_whitespace_only |   length_min |   length_max |   length_unique | example_values                    |
|:---------|---------:|-----------------:|--------------------:|-------------:|-------------:|----------------:|:----------------------------------|
| fsu      |        0 |                0 |                   0 |            5 |            5 |               1 | 06610, 06614, 06615, 06631, 06633 |
| sch      |        0 |                0 |                   0 |            3 |            3 |               1 | ESU                               |
| sec      |        0 |                0 |                   0 |            1 |            1 |               1 | 1, 2                              |
| nssreg   |        0 |                0 |                   0 |            3 |            3 |               1 | 011, 012, 013, 021, 022           |
| dist     |        0 |                0 |                   0 |            2 |            2 |               1 | 02, 05, 06, 21, 22                |
| strm     |        0 |                0 |                   0 |            2 |            2 |               1 | 02, 05, 06, 21, 22                |
| sstrm    |        0 |                0 |                   0 |            2 |            2 |               1 | 01, 02, 03, 04                    |
| subrnd   |        0 |                0 |                   0 |            1 |            1 |               1 | 1, 2, 3, 4                        |
| sro      |        0 |                0 |                   0 |            4 |            4 |               1 | 0110, 0120, 0121, 0122, 0210      |
| segno    |        0 |                0 |                   0 |            1 |            1 |               1 | 1, 2, 9                           |
| sss      |        0 |                0 |                   0 |            2 |            2 |               1 | 05, 08, 11, 12, 18                |
| estno    |        0 |                0 |                   0 |            3 |            3 |               1 | 001, 002, 003, 004, 005           |
| level    |        0 |                0 |                   0 |            2 |            2 |               1 | 06                                |
| b5c2     |        0 |                0 |                   0 |            3 |            3 |               1 | 563, 583                          |
| b5c3     |    32806 |                0 |                   0 |          nan |          nan |               0 |                                   |
| b5c4     |        0 |                0 |                   0 |            3 |            3 |               1 | 0.0                               |

## 4 · Normalisation profile of L2 key fields (reference)

| column   |   length_min |   length_max |   length_unique | example_values                    |
|:---------|-------------:|-------------:|----------------:|:----------------------------------|
| fsu      |            5 |            5 |               1 | 06616, 06631, 06633, 06634, 06635 |
| segno    |            1 |            1 |               1 | 1, 2, 9                           |
| sss      |            2 |            2 |               1 | 12, 13, 14, 15, 18                |
| estno    |            3 |            3 |               1 | 001, 002, 003, 004, 005           |

## 5 · Cross-table presence of orphan composite keys

Does each other ASUSE table contain any of the orphan composite keys?

| table    | has_composite_key   |   orphan_keys_found |
|:---------|:--------------------|--------------------:|
| asuseL1  | True                |               16403 |
| asuseL2  | True                |                   0 |
| asuseL3  | True                |                   0 |
| asuseL4  | True                |                   0 |
| asuseL5  | True                |                   0 |
| asuseL6  | True                |               32806 |
| asuseL7  | True                |                   0 |
| asuseL8  | True                |                   0 |
| asuseL9  | True                |                   0 |
| asuseL10 | True                |                   0 |
| asuseL11 | True                |                   0 |
| asuseL12 | True                |                   0 |
| asuseL13 | True                |                   0 |
| asuseL14 | True                |                   0 |
| asuseL15 | True                |                   0 |
| asuseL16 | True                |                  46 |

## 6 · `level` column interpretation

Per the Layout workbook, `level` is a generated record-type marker (01 = L1, 02 = L2, …). It is NOT part of the establishment identifier. It should not be added to the join key.

## 7 · Observations and hypotheses

Unverified until the user confirms, but the data supports the following candidate explanations:

- **H1 — orphan keys reference establishments not in the L2 base.** If the cross-table presence shows the orphan keys appearing in other tables (L1 in particular), this is likely. L1 contains the sampled frame which may be a superset of L2 (surveyed establishments).
- **H2 — the L6 rows were produced under a different canonical identifier.** Would show up as length mismatches in the normalisation profile.
- **H3 — mixed ASUSE release / versioning drift.** Would typically manifest as orphan keys outside the sampled FSU range; if orphan `fsu` distribution overlaps the L2 `fsu` range exactly, this is unlikely.

Decision on join strategy is **deferred** until the user reviews this evidence.

---

## 8 · Follow-up evidence — RESOLVED

Pulled the matching L1 rows for all 16,403 orphan composite keys (L1 has
every orphan key — 16,403 / 16,403 — one row per key). Findings:

**Survey-code field (`svc`) in L1 for orphan keys:**

| svc | count |
|---:|---:|
| 3 | 16,403 |

All 16,403 orphan establishments share the same L1 survey code = **3**.
Regular L2 (surveyed) establishments have `svc = 1` (Original) or 2 (Substitute). `svc = 3` denotes **"casualty"** — sample units for which the survey was never completed (dropped, not available, dwelling closed, etc.). The accompanying L1 fields `b1i8` (Reason for original sample not surveyed) and `b1i9` (Response Code) take values consistent with non-response.

**L6 receipt value (`b5c4`) for orphan rows:**

| | value |
|---|---:|
| rows | 32,806 (100%) |
| distinct values of `b5c4` | 1 (= 0.0) |
| non-zero rows | 0 |

Every orphan L6 row has `b5c4 = 0` (receipt value = ₹0). For comparison, a 5k-row sample of non-orphan L6 rows shows median ₹4,800 and max ₹117,745,600 — i.e. real monetary values.

Together these are **skeleton placeholder rows** emitted for non-surveyed sample units. They carry no analytic content.

## 9 · Recommended join strategy — VERIFIED

- Keep raw L6 **unchanged** (Rule 1).
- When integrating L6 into the SchemeMatch establishment table, perform an **inner join on the composite key `(fsu, segno, sss, estno)`**. That naturally drops the 32,806 zero-value orphan rows because their composite key has no L2 counterpart.
- Do **not** widen the join key — the user's logical constraint stands, and the diagnostic confirms there is no identifier malformation to correct.
- Document the dropped count in the integration report so the audit trail is explicit.
- The orphan-key dataset remains available at `data/interim/l6_orphan_rows.parquet` for reproducibility.
