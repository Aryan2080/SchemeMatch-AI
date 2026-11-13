# b2i215 — Year of initial operation — investigation (revision 2)

Survey period: **1 Jan 2025 – 31 Dec 2025** (ASUSE 2025).

b2i214 (number of years of operation) and b2i215 (year of initial operation under current owner at present location) are **independent** survey items. b2i214 = 4 is a legitimate ordinal level (NOT_KNOWN); a valid b2i215 year may coexist with it and the two must be evaluated separately.

## 1 · Value-bucket counts

| bucket                                 |   count |    pct |
|:---------------------------------------|--------:|-------:|
| plausible 1900-2025                    |  710483 | 99.696 |
| NaN                                    |    2135 |  0.3   |
| pre-1900                               |      26 |  0.004 |
| 0                                      |       6 |  0.001 |
| 2026 (invalid — outside survey period) |       1 |  0     |

## 2 · Cross-tab — b2i214 × b2i215 year bucket

| b2i214   |   0 |   2026 (invalid — outside survey period) |   NaN |   plausible 1900-2025 |   pre-1900 |   TOTAL |
|:---------|----:|-----------------------------------------:|------:|----------------------:|-----------:|--------:|
| 1        |   0 |                                        0 |     0 |                 28965 |          0 |   28965 |
| 2        |   0 |                                        0 |     0 |                111163 |          0 |  111163 |
| 3        |   0 |                                        0 |     0 |                569219 |          0 |  569219 |
| 4        |   6 |                                        1 |  2135 |                  1136 |         26 |    3304 |
| TOTAL    |   6 |                                        1 |  2135 |                710483 |         26 |  712651 |

**Reading:** rows are b2i214 codes (1 = <1y, 2 = 1–3y, 3 = >3y, 4 = Not known). Columns are b2i215 buckets.

## 3 · Valid b2i215 years WITHIN b2i214 = 4 (Not known)

- Rows with b2i214 = 4 (Not known): **3,304**
- Of these, rows with a VALID b2i215 year (1900 ≤ year ≤ 2025): **1,136** (34.38%)
- Rows with b2i214 = 4 AND invalid/missing b2i215: **2,168**

These valid-year rows retain a usable b2i215 even though b2i214 is NOT_KNOWN. The derived `tenure_under_current_owner_at_location` SHOULD use this year; it does not depend on b2i214.

Sample of 10 such rows:

|   fsu |   segno |   sss |   estno |   b2i204 |   b2i213 |   b2i214 |   b2i215 |   age_if_valid |
|------:|--------:|------:|--------:|---------:|---------:|---------:|---------:|---------------:|
| 06798 |       1 |    01 |     001 |        7 |        1 |        4 |     1995 |             30 |
| 06996 |       2 |    13 |     003 |        2 |        2 |        4 |     2020 |              5 |
| 06219 |       1 |    13 |     003 |        2 |        2 |        4 |     2014 |             11 |
| 06219 |       1 |    18 |     003 |        1 |        2 |        4 |     2016 |              9 |
| 06165 |       1 |    13 |     005 |        2 |        2 |        4 |     2015 |             10 |
| 00702 |       2 |    18 |     002 |        1 |        2 |        4 |     2017 |              8 |
| 00703 |       1 |    18 |     002 |        5 |        2 |        4 |     2016 |              9 |
| 00436 |       1 |    18 |     002 |        1 |        2 |        4 |     2019 |              6 |
| 00436 |       2 |    18 |     004 |        1 |        2 |        4 |     2020 |              5 |
| 00437 |       2 |    13 |     004 |        1 |        2 |        4 |     1985 |             40 |

## 4 · The 6 zero-year records (full listing)

All 6 zero-year rows:

|   fsu |   segno |   sss |   estno |   b2i204 |   b2i213 |   b2i214 |   b2i215 |
|------:|--------:|------:|--------:|---------:|---------:|---------:|---------:|
| 90301 |       1 |    14 |     003 |        1 |        2 |        4 |        0 |
| 92664 |       1 |    12 |     002 |        2 |        1 |        4 |        0 |
| 92016 |       1 |    18 |     003 |        2 |        2 |        4 |        0 |
| 80246 |       1 |    18 |     015 |        1 |        2 |        4 |        0 |
| 80390 |       1 |    18 |     004 |        1 |        2 |        4 |        0 |
| 97815 |       1 |    18 |     013 |        1 |        2 |        4 |        0 |

- All 6 co-occur with b2i214 = 4.
- The ASUSE 2025 field instructions do not define 0 as a valid year.
- Hypothesis: these are legitimate 'not known' entries where the enumerator entered 0 as a placeholder. Classifying them as invalid for b2i215 is safe — the respondent did not report a usable year. No row is removed.

## 5 · The 26 pre-1900 records (full listing)

All 26 pre-1900 rows:

|   fsu |   segno |   sss |   estno |   b2i204 |   b2i213 |   b2i214 |   b2i215 |
|------:|--------:|------:|--------:|---------:|---------:|---------:|---------:|
| 94493 |       1 |    14 |     001 |        2 |        2 |        4 |        1 |
| 80992 |       1 |    15 |     001 |        1 |        2 |        4 |        1 |
| 92664 |       1 |    14 |     001 |        2 |        2 |        4 |        3 |
| 09658 |       2 |    14 |     002 |        1 |        2 |        4 |       12 |
| 91455 |       1 |    14 |     006 |        1 |        2 |        4 |       15 |
| 96193 |       1 |    07 |     003 |        1 |        1 |        4 |       20 |
| 96193 |       1 |    07 |     005 |        1 |        1 |        4 |       20 |
| 91316 |       1 |    08 |     003 |        1 |        1 |        4 |       20 |
| 86913 |       9 |    07 |     002 |        5 |        1 |        4 |       20 |
| 91316 |       1 |    12 |     001 |        1 |        1 |        4 |       20 |
| 91316 |       1 |    14 |     004 |        1 |        2 |        4 |       22 |
| 91316 |       1 |    13 |     001 |        1 |        2 |        4 |       25 |
| 02838 |       1 |    13 |     005 |        1 |        2 |        4 |       30 |
| 90683 |       1 |    13 |     003 |        1 |        2 |        4 |       30 |
| 91455 |       1 |    08 |     001 |        1 |        1 |        4 |       30 |
| 91316 |       1 |    13 |     007 |        1 |        2 |        4 |       34 |
| 87073 |       1 |    04 |     002 |        1 |        1 |        4 |       35 |
| 07669 |       2 |    07 |     001 |        1 |        1 |        4 |       35 |
| 91316 |       1 |    13 |     004 |        1 |        2 |        4 |       35 |
| 04621 |       2 |    17 |     001 |        1 |        2 |        4 |     1080 |
| 07637 |       2 |    13 |     003 |        1 |        2 |        4 |     1850 |
| 05788 |       1 |    13 |     006 |        4 |        2 |        4 |     1858 |
| 87180 |       1 |    01 |     001 |        7 |        1 |        4 |     1860 |
| 93014 |       9 |    01 |     001 |        7 |        1 |        4 |     1866 |
| 93790 |       1 |    01 |     001 |        7 |        1 |        4 |     1878 |
| 07647 |       2 |    13 |     002 |        2 |        2 |        4 |     1885 |

- 6 values in [1700, 1899] — potentially legitimate for long-running trusts, cooperatives, societies, or educational institutions (see Vol I guidance).
- 20 values below 1700 — likely data-entry errors (e.g., two-digit years like 20, 30, 35, that the enumerator intended as 2020 / 2030 / but never completed).

### Pre-1900 crossed with ownership_form & est. type

Breakdown by ownership_form:

| ownership_form               |   count |
|:-----------------------------|--------:|
| PROPRIETARY                  |      21 |
| SOCIETY_TRUST_ASSOCIATION    |       3 |
| PARTNERSHIP_OTHER_HOUSEHOLDS |       1 |
| PARTNERSHIP_SAME_HOUSEHOLD   |       1 |

Breakdown by b2i213 (establishment type during reference period):

|   b2i213 |   count |
|---------:|--------:|
|        2 |      15 |
|        1 |      11 |

## 6 · The single 2026 record (full listing)

|   fsu |   segno |   sss |   estno |   b2i204 |   b2i213 |   b2i214 |   b2i215 |
|------:|--------:|------:|--------:|---------:|---------:|---------:|---------:|
| 08495 |       1 |    13 |     001 |        1 |        2 |        4 |     2026 |

**Classification: INVALID.** The ASUSE 2025 survey period is 1 Jan 2025 – 31 Dec 2025. A year of 2026 is outside that window and cannot represent 'initial operation under current owner at present location'.

## 7 · Internal-consistency check (b2i214 × b2i215 year)

Rule applied here:
- b2i214 = 1 (<1y) ⇒ age (2025 − b2i215) should be 0.
- b2i214 = 2 (1–3y) ⇒ age should be 1, 2, or 3.
- b2i214 = 3 (>3y) ⇒ age should be > 3.
- b2i214 = 4 (not known) ⇒ consistency is N/A.

| consistency     |   count |    pct |
|:----------------|--------:|-------:|
| consistent      |  666145 | 93.474 |
| contradiction   |   43202 |  6.062 |
| unknown         |    2135 |  0.3   |
| n/a (not known) |    1136 |  0.159 |
| year invalid    |      33 |  0.005 |

- Contradictions: **43,202** (6.062%)

Sample of 10 contradicting rows:

|   fsu |   segno |   sss |   estno |   b2i204 |   b2i213 |   b2i214 |   b2i215 |   age_if_valid |
|------:|--------:|------:|--------:|---------:|---------:|---------:|---------:|---------------:|
| 06633 |       1 |    18 |     002 |        1 |        2 |        3 |     2022 |              3 |
| 06633 |       2 |    18 |     002 |        1 |        2 |        3 |     2022 |              3 |
| 06633 |       2 |    18 |     004 |        1 |        2 |        3 |     2022 |              3 |
| 06631 |       1 |    12 |     001 |        1 |        1 |        3 |     2022 |              3 |
| 06631 |       1 |    09 |     004 |        1 |        1 |        3 |     2022 |              3 |
| 06631 |       2 |    13 |     004 |        1 |        2 |        3 |     2022 |              3 |
| 06634 |       1 |    13 |     007 |        2 |        2 |        3 |     2022 |              3 |
| 06634 |       1 |    18 |     004 |        1 |        2 |        3 |     2022 |              3 |
| 06616 |       2 |    18 |     002 |        1 |        2 |        3 |     2022 |              3 |
| 06616 |       2 |    18 |     003 |        1 |        2 |        3 |     2022 |              3 |

## 8 · Decisions (reflecting user guidance of 2026-11-07)

- **b2i214**: ordinal categorical with explicit NOT_KNOWN level for code 4. Code 4 is NOT numerically higher than code 3.
- **b2i215**: a year value is treated as VALID if `1900 ≤ year ≤ 2025`. `b2i215 = 2026` is INVALID (outside survey period). `b2i215 = 0` is INVALID (not defined by Vol I). `b2i215 < 1900` is suspicious — per-row inspection above retains the record but flags it. `b2i215` can be VALID even when b2i214 = 4; the two items are independent.
- **Derived feature** `tenure_under_current_owner_at_location` = `2025 - b2i215` **only when b2i215 is valid**. NaN otherwise. **No max(0, …) clamp** — future-year anomalies must stay visible as negatives or NaN, not be hidden.
- **No row is removed** from L2 at this stage.
- **No value is replaced in-place** in raw data.
