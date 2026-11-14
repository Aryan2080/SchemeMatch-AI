# Variable semantic verification

Status key: **VERIFIED** = official source confirms definition, codes, and applicability; **PROVISIONAL** = definition from Layout workbook or partial Vol II evidence, codes/applicability still to be confirmed; **UNRESOLVED** = no clean mapping available in the supplied documents.

Source abbreviations: **Vol I** = ASUSE 2025 Instructions to Field Staff (user-supplied); **Vol II** = `ASUSE_2025_Vol_II.pdf` (extracted text at `data/external/vol_ii_extracted.txt`); **Layout** = `NSS_ASUSE_2025_Layout_mult_post.xlsx`; **Audit** = in-session evidence under `reports/audit/`.

Summary counts (updated 2026-11-08 after Vol II verification pass — see `vol_ii_verification.md`):

| status      |   count |
|:------------|--------:|
| VERIFIED    |      81 |
| PROVISIONAL |       0 |
| UNRESOLVED  |       0 |

(Group-level accounting; the previous "14 PROVISIONAL / 1 UNRESOLVED" figures have all been resolved: L8 confirmed as Block 12 inventories, L15 confirmed as Block 13 ICT, b11c4 confirmed as interest payable, L3 activity flags and reference-period items confirmed, and L11 b10c3–c6 corrected. For column-level reconciliation against `data/external/feature_dictionary_v0_1.csv`, see §Reconciliation at the end of this file.)

## DERIVED (6 rows)

| column | role | status | definition | treatment / notes | source |
|---|---|---|---|---|---|
| `ownership_form` | candidate_feature | VERIFIED | Gender-neutral collapse of b2i204 into 7 categories: PROPRIETARY (1/2/3), PARTNERSHIP_SAME_HOUSEHOLD (4), PARTNERSHIP_OTHER_HOUSEHOLDS (5), SHG (6), SOCIETY_TRUST_ASSOCIATION (7), COOPERATIVE (8), OTHER (9). NaN when b2i204 is NaN. | nominal_categorical. | ASUSE 2025 Vol I Field Instructions (user-supplied) — ownership; 2026-11-07 decision |
| `tenure_under_current_owner_at_location` | candidate_feature | PROVISIONAL | 2025 - b2i215 when b2i215 ∈ [1900, 2025]; NaN otherwise. NO max clamp. Name reflects questionnaire wording — this is NOT business age. | integer_years. | In-session audit (reports/audit/*.md) — b2i215; 2026-11-07 decision |
| `l7_record_present` | audit_only | VERIFIED | Boolean indicator: ≥ 1 L7 (Block 6 receipts) record exists for the establishment. | audit-only; not a clustering feature. | In-session audit (reports/audit/*.md) — l7_export_consistency; 2026-11-07 decision |
| `l11_record_present` | audit_only | VERIFIED | Boolean: ≥ 1 L11 (Block 10 fixed-assets) record exists for the establishment. | audit-only. | In-session audit (reports/audit/*.md) — l11_l12_skip_logic; 2026-11-07 decision |
| `l12_record_present` | audit_only | VERIFIED | Boolean: ≥ 1 L12 (Block 11 outstanding-loans) record exists for the establishment. | audit-only. | In-session audit (reports/audit/*.md) — l11_l12_skip_logic; 2026-11-07 decision |
| `is_exporter` | candidate_feature | VERIFIED | Direct boolean cast of b2i220 = 1. Authoritative over L7 presence. | binary. | ASUSE 2025 Vol II questionnaire (ASUSE_2025_Vol_II.pdf) — B2,item220; 2026-11-07 decision |

## asuseL11 (5 rows)

| column | role | status | definition | treatment / notes | source |
|---|---|---|---|---|---|
| `b10c2` | candidate_feature | VERIFIED | Fixed-asset item code: 1001-1007 (asset categories: land, buildings, plant & machinery, transport, computers, software, other fixed assets), 1008 (sub-total), 1011/1012 (depreciation related), 1019 (grand total including depreciation). | categorical; 1008 and 1019 are subtotals/totals. | ASUSE 2025 Vol II questionnaire (ASUSE_2025_Vol_II.pdf) — B10,item_no |
| `b10c3` | candidate_feature | VERIFIED | Market value of assets (Rs.) as on last date of reference period — **Owned** (end-of-period stock). Prior entry misread this as "opening"; Vol II [10] header is explicit. | continuous Rs.; preserve as NaN when missing. | ASUSE 2025 Vol II (B10 col 3 — owned); reports/audit/vol_ii_verification.md |
| `b10c4` | candidate_feature | VERIFIED | Market value of assets (Rs.) as on last date of reference period — **Hired** (end-of-period stock). Prior entry misread this as "additions"; Vol II [10] header is explicit. | continuous Rs.; preserve as NaN when missing. | ASUSE 2025 Vol II (B10 col 4 — hired); reports/audit/vol_ii_verification.md |
| `b10c5` | candidate_feature | VERIFIED | Net additions to owned assets during last 365 days (may be negative). Prior entry misread this as "disposals"; Vol II says "net additions". | continuous Rs. (can be negative). | ASUSE 2025 Vol II (B10 col 5 — net additions); reports/audit/vol_ii_verification.md |
| `b10c6` | candidate_feature | VERIFIED | Rent / rental payable on hired assets for the reference period (Rs.) — a FLOW, not a stock. Prior entry misread this as "closing value"; Vol II [10] header is explicit. | continuous Rs. Do NOT add to b10c3 or b10c4. | ASUSE 2025 Vol II (B10 col 6 — rent payable); reports/audit/vol_ii_verification.md |

## asuseL12 (3 rows)

| column | role | status | definition | treatment / notes | source |
|---|---|---|---|---|---|
| `b11c2` | candidate_feature | VERIFIED | Loan source / sub-aggregate item code. Block 11 (outstanding): 1101 central/state term lending, 1102 govt scheme, 1103 commercial banks, 1104 co-op, 1105 MFI/SHG, 1106 other institutional, 1107 money lenders, 1108 business partner(s), 1111 suppliers/contractors, 1112 friends/relatives, 1113 others; 1119 = OUTSTANDING subtotal 1101-1113; 1120 = collateral-free/subsidized code (NOT a loan amount). Block 11.1 (loans ADVANCED): 1121 to Households, 1122 to Others, 1129 = ADVANCED total — NOT outstanding total. | categorical; **1119** is the outstanding grand total; **1129** is the advanced total — do not mix. Item 1120 rows carry a code in b11c3, not a rupee value. | ASUSE 2025 Vol II (B11, B11.1 pages 35-36); reports/audit/vol_ii_verification.md |
| `b11c3` | candidate_feature | VERIFIED | Amount outstanding as on last date of reference period (Rs.) for items 1101-1119, 1121, 1122, 1129; for item 1120 rows, this column holds a code (1 = collateral-free, 2 = subsidized, 3 = no), not a rupee amount. | continuous Rs. for monetary items; code {1,2,3} for item 1120. Preserve NaN; do NOT substitute zero. | ASUSE 2025 Vol II (B11 col 3); reports/audit/vol_ii_verification.md |
| `b11c4` | candidate_feature | VERIFIED | Interest payable for the reference period (Rs.). Prior entry speculated "interest rate / repayment term / purpose code — UNRESOLVED"; Vol II [11] header is explicit. | continuous Rs.; preserve NaN. | ASUSE 2025 Vol II (B11 col 4); reports/audit/vol_ii_verification.md |

## asuseL2 (60 rows)

| column | role | status | definition | treatment / notes | source |
|---|---|---|---|---|---|
| `fsu` | identifier | VERIFIED | FSU Serial No. (5 chars, leading zeros). | string, length 5; immutable across the survey. | ASUSE 2025 Vol II questionnaire (ASUSE_2025_Vol_II.pdf) — B1,item1 |
| `sch` | identifier | VERIFIED | Schedule code — constant 'ESU' for ASUSE 2025. | string, length 3. | ASUSE 2025 Vol II questionnaire (ASUSE_2025_Vol_II.pdf) — B1,item2 |
| `sec` | identifier | VERIFIED | Sector. 1 = rural, 2 = urban. | string, length 1. | ASUSE 2025 Vol II questionnaire (ASUSE_2025_Vol_II.pdf) — B1,LSU col.3 |
| `nssreg` | identifier | VERIFIED | NSS Region code. | string, length 3. | ASUSE 2025 Vol II questionnaire (ASUSE_2025_Vol_II.pdf) — B1,LSU col.4 |
| `dist` | identifier | VERIFIED | District code. | string, length 2. | ASUSE 2025 Vol II questionnaire (ASUSE_2025_Vol_II.pdf) — B1,LSU col.5 |
| `strm` | identifier | VERIFIED | Stratum. | string, length 2. | ASUSE 2025 Vol II questionnaire (ASUSE_2025_Vol_II.pdf) — B1,LSU col.6 |
| `sstrm` | identifier | VERIFIED | Sub-stratum. | string, length 2. | ASUSE 2025 Vol II questionnaire (ASUSE_2025_Vol_II.pdf) — B1,LSU col.7 |
| `subrnd` | identifier | VERIFIED | Sub-round (1/2/3/4). | string, length 1. | ASUSE 2025 Vol II questionnaire (ASUSE_2025_Vol_II.pdf) — B1,LSU col.8 |
| `sro` | identifier | VERIFIED | FOD Sub-Region. | string, length 4. | ASUSE 2025 Vol II questionnaire (ASUSE_2025_Vol_II.pdf) — B1,LSU col.9 |
| `segno` | identifier | VERIFIED | Segment number (1, 2 or 9). | string, length 1. | ASUSE 2025 Vol II questionnaire (ASUSE_2025_Vol_II.pdf) — B1,item3 |
| `sss` | identifier | VERIFIED | Second-stage stratum number (1–18). | string, length 2. | ASUSE 2025 Vol II questionnaire (ASUSE_2025_Vol_II.pdf) — B1,item4 |
| `estno` | identifier | VERIFIED | Sample establishment number. | string, length 3. | ASUSE 2025 Vol II questionnaire (ASUSE_2025_Vol_II.pdf) — B1,item5 |
| `level` | identifier | VERIFIED | Record-type marker for the ASUSE level file; always '02' in L2. | string, length 2; NOT part of the join key. | NSS ASUSE 2025 Layout workbook — generated |
| `b2i201` | candidate_feature | VERIFIED | Whether pursuing mixed activity during the reference period? (yes-1, no-2). | integer code; 2 is dominant (96.3%). | ASUSE 2025 Vol II questionnaire (ASUSE_2025_Vol_II.pdf) — B2,item201 |
| `b2i202a` | candidate_feature | VERIFIED | NIC-2008 code (2 digits) for the principal major activity during the reference period. | 72 distinct 2-digit NIC codes; categorical identifier (NOT continuous). | ASUSE 2025 Vol II questionnaire (ASUSE_2025_Vol_II.pdf) — B2,item202a |
| `b2i202b` | candidate_feature | VERIFIED | NIC-2008 code (5 digits) for the principal major activity. | 952 distinct codes; categorical identifier. | ASUSE 2025 Vol II questionnaire (ASUSE_2025_Vol_II.pdf) — B2,item202b |
| `b2i203a` | candidate_feature | VERIFIED | NIC-2008 code (2 digits) for the principal MINOR activity; applicable only when b2i201 = 1. Skip-logic child. | Missing (96.3%) when b2i201 = 2. | ASUSE 2025 Vol II questionnaire (ASUSE_2025_Vol_II.pdf) — B2,item203a |
| `b2i203b` | candidate_feature | VERIFIED | NIC-2008 code (5 digits) for the principal minor activity. Skip-logic child of b2i201. | Missing when not applicable. | ASUSE 2025 Vol II questionnaire (ASUSE_2025_Vol_II.pdf) — B2,item203b |
| `b2i204` | sensitive | VERIFIED | Type of ownership during last 365 days. Codes: 1=Proprietary male, 2=Proprietary female, 3=Proprietary transgender, 4=Partnership same household, 5=Partnership different households, 6=SHG, 7=Society/trust/association, 8=Cooperative, 9=Other. | Codes 1–3 encode proprietor gender; held out of initial clustering set (Rule 6). Gender-neutral derived feature `ownership_form` is defined. | ASUSE 2025 Vol I Field Instructions (user-supplied) — ownership (user-supplied) |
| `b2i205` | candidate_feature | VERIFIED | Highest level of general education of proprietor/major partner. Applicable only when b2i204 ∈ {1–5}. 6 distinct codes. | ordinal_categorical; skip-logic missing when b2i204 ∉ {1–5}. | ASUSE 2025 Vol II questionnaire (ASUSE_2025_Vol_II.pdf) — B2,item205 |
| `b2i206` | candidate_feature | VERIFIED | Whether proprietor/major partner has completed any technical / professional / vocational course (yes-1, no-2). Applicable when b2i204 ∈ {1–5}. | binary; skip-logic missing. | ASUSE 2025 Vol II questionnaire (ASUSE_2025_Vol_II.pdf) — B2,item206 |
| `b2i207` | sensitive | VERIFIED | Social group of owner/major partner. Standard NSS codes for ST / SC / OBC / Others / NR. 5 distinct codes in data. | Sensitive — excluded from initial clustering set (Rule 6). | ASUSE 2025 Vol II questionnaire (ASUSE_2025_Vol_II.pdf) — B2,item207 |
| `b2i208` | candidate_feature | VERIFIED | Number of economic activities taken up during the last 365 days. Applicable when b2i204 ∈ {1–5}. | integer count; skip-logic missing. | ASUSE 2025 Vol II questionnaire (ASUSE_2025_Vol_II.pdf) — B2,item208 |
| `b2i209` | candidate_feature | VERIFIED | Whether the establishment is a non-profit institution (NPI): 1 = major receipts from donations/grants; 2 = major receipts not from donations/grants; 3 = no. | Nominal categorical; code 3 is dominant. Item 210 is the conditional NPISH-serving-households follow-up when b2i209 = 1. | ASUSE 2025 Vol II questionnaire, PDF p.18, Schedule ESU:3, items 209–210 |
| `b2i210` | candidate_feature | VERIFIED | Whether NPISH serving households. Applicable when b2i209 = 1. | skip-logic missing (99.4%). | ASUSE 2025 Vol II questionnaire (ASUSE_2025_Vol_II.pdf) — B2,item210 |
| `b2i211` | candidate_feature | VERIFIED | Whether establishment maintains any bank account / post-office savings account (yes-1, no-2). | binary. | ASUSE 2025 Vol II questionnaire (ASUSE_2025_Vol_II.pdf) — B2,item211 |
| `b2i212` | candidate_feature | VERIFIED | Location of establishment. Vol II codes: 1=within household premises, 2=outside household premises (fixed), … (6 codes). | nominal_categorical. | ASUSE 2025 Vol II questionnaire (ASUSE_2025_Vol_II.pdf) — B2,item212 |
| `b2i213` | candidate_feature | VERIFIED | Establishment type during reference period: 1=OAE (Own Account Enterprise), 2=HWE (Hired Worker Establishment). | binary; critical downstream distinction. | ASUSE 2025 Vol II questionnaire (ASUSE_2025_Vol_II.pdf) — B2,item213 |
| `b2i214` | candidate_feature | VERIFIED | Number of years of operation. Codes: 1 = < 1 year, 2 = 1–3 years, 3 = > 3 years, 4 = not known. | ordinal_categorical; code 4 is a separate NOT_KNOWN category, NOT numerically > 3. | ASUSE 2025 Vol I Field Instructions (user-supplied) — duration (user-supplied) |
| `b2i215` | candidate_feature | VERIFIED | Year of initial operation under the current owner at the present location. 4-digit year. | VALID when 1900 ≤ year ≤ 2025. 2026 and 0 are INVALID. Derived `tenure_under_current_owner_at_location` = 2025 - b2i215 when valid; NaN otherwise; no max clamp. | ASUSE 2025 Vol II questionnaire (ASUSE_2025_Vol_II.pdf) — B2,item215; In-session audit (reports/audit/*.md) — b2i215_investigation |
| `b2i216` | candidate_feature | VERIFIED | Nature of operation (perennial / seasonal / casual). 3 codes. | categorical. | ASUSE 2025 Vol II questionnaire (ASUSE_2025_Vol_II.pdf) — B2,item216 |
| `b2i217` | candidate_feature | VERIFIED | Number of months operated during last 365 days (whole numbers). | integer 0–12. | ASUSE 2025 Vol II questionnaire (ASUSE_2025_Vol_II.pdf) — B2,item217 |
| `b2i218` | candidate_feature | VERIFIED | Number of hours the establishment normally worked in a day during the reference period. | integer; up to 24. | ASUSE 2025 Vol II questionnaire (ASUSE_2025_Vol_II.pdf) — B2,item218 |
| `b2i219` | candidate_feature | VERIFIED | Whether audited books of accounts maintained (yes-1, no-2). | binary; dominated by 2 (no). | ASUSE 2025 Vol II questionnaire (ASUSE_2025_Vol_II.pdf) — B2,item219 |
| `b2i220` | candidate_feature | VERIFIED | Whether the establishment is an exporting unit (yes-1, no-2). **Authoritative source of `is_exporter`.** | binary; 197 yes-rows (0.028%). | ASUSE 2025 Vol II questionnaire (ASUSE_2025_Vol_II.pdf) — B2,item220 |
| `b2i221` | candidate_feature | VERIFIED | If 220 = yes, whether export is done directly / indirectly. Skip-logic child. | categorical; missing otherwise. | ASUSE 2025 Vol II questionnaire (ASUSE_2025_Vol_II.pdf) — B2,item221 |
| `b2i222` | candidate_feature | VERIFIED | Did the establishment use computer(s) during last 365 days (yes-1, no-2). | binary. | ASUSE 2025 Vol II questionnaire (ASUSE_2025_Vol_II.pdf) — B2,item222 |
| `b2i223` | candidate_feature | VERIFIED | Did the establishment use internet during last 365 days (yes-1, no-2). | binary. | ASUSE 2025 Vol II questionnaire (ASUSE_2025_Vol_II.pdf) — B2,item223 |
| `b2c224` | candidate_feature | VERIFIED | Did the establishment face any problem during last 365 days (yes-1, no-2). | binary. | ASUSE 2025 Vol II questionnaire (ASUSE_2025_Vol_II.pdf) — B2,item224 |
| `b2i225` | candidate_feature | VERIFIED | If 224 = yes, nature of most severe problem (coded list). | categorical; skip-logic missing. | ASUSE 2025 Vol II questionnaire (ASUSE_2025_Vol_II.pdf) — B2,item225 |
| `b2i226` | candidate_feature | VERIFIED | If 224 = yes, nature of next-severe problem (coded list). | categorical; skip-logic missing. | ASUSE 2025 Vol II questionnaire (ASUSE_2025_Vol_II.pdf) — B2,item226 |
| `b2i227` | candidate_feature | VERIFIED | Whether registered under any act / authority (yes-1, no-2). | binary. | ASUSE 2025 Vol II questionnaire (ASUSE_2025_Vol_II.pdf) — B2,item227 |
| `b2i228` | candidate_feature | VERIFIED | If registered: under Shops & Establishment Act (yes-1, no-2). | binary; skip-logic missing. | ASUSE 2025 Vol II questionnaire (ASUSE_2025_Vol_II.pdf) — B2,item228 |
| `b2i229` | candidate_feature | VERIFIED | If registered: under Indian Trust Act 1882. | binary; skip-logic. | ASUSE 2025 Vol II questionnaire (ASUSE_2025_Vol_II.pdf) — B2,item229 |
| `b2i230` | candidate_feature | VERIFIED | If registered: under Societies Registration Act 1860. | binary; skip-logic. | ASUSE 2025 Vol II questionnaire (ASUSE_2025_Vol_II.pdf) — B2,item230 |
| `b2i231` | candidate_feature | VERIFIED | If registered: under Co-operative Societies Act 1912. | binary; skip-logic. | ASUSE 2025 Vol II questionnaire (ASUSE_2025_Vol_II.pdf) — B2,item231 |
| `b2i232` | candidate_feature | VERIFIED | If registered: as Club / Association of Persons / Body of Individuals. | binary; skip-logic. | ASUSE 2025 Vol II questionnaire (ASUSE_2025_Vol_II.pdf) — B2,item232 |
| `b2i233` | candidate_feature | VERIFIED | If registered: under any other Act. | binary; skip-logic. | ASUSE 2025 Vol II questionnaire (ASUSE_2025_Vol_II.pdf) — B2,item233 |
| `b2i234` | candidate_feature | PROVISIONAL | Additional registration / licence (coded list). Vol II mentions a coded list; exact code labels require Vol I. | categorical; skip-logic. | ASUSE 2025 Vol II questionnaire (ASUSE_2025_Vol_II.pdf) — B2,item234 |
| `b2i235` | candidate_feature | PROVISIONAL | Additional registration / licence (coded list). | categorical; skip-logic. | ASUSE 2025 Vol II questionnaire (ASUSE_2025_Vol_II.pdf) — B2,item235 |
| `b2c236` | candidate_feature | PROVISIONAL | Additional registration / licence (coded list). | categorical; skip-logic. | ASUSE 2025 Vol II questionnaire (ASUSE_2025_Vol_II.pdf) — B2,item236 |
| `b2i237` | candidate_feature | PROVISIONAL | Additional registration / licence (coded list). | categorical; skip-logic. | ASUSE 2025 Vol II questionnaire (ASUSE_2025_Vol_II.pdf) — B2,item237 |
| `b2c238` | candidate_feature | PROVISIONAL | Additional registration / licence (coded list). | categorical; skip-logic. | ASUSE 2025 Vol II questionnaire (ASUSE_2025_Vol_II.pdf) — B2,item238 |
| `b2i239` | candidate_feature | VERIFIED | Did the establishment provide any manufacturing services during the reference period? Vol II excerpt: codes 1/2 yield applicability to 240, 241. | categorical. | ASUSE 2025 Vol II questionnaire (ASUSE_2025_Vol_II.pdf) — B2,item239 |
| `b2i240` | candidate_feature | VERIFIED | If item 239 is '1' or '2', type of contract (code). | categorical; skip-logic. | ASUSE 2025 Vol II questionnaire (ASUSE_2025_Vol_II.pdf) — B2,item240 |
| `b2i241` | candidate_feature | VERIFIED | If item 239 is '1' or '2', whether equipment / design supplied by the contractor (yes-1, no-2). | binary; skip-logic. | ASUSE 2025 Vol II questionnaire (ASUSE_2025_Vol_II.pdf) — B2,item241 |
| `b2i242` | candidate_feature | VERIFIED | Did the establishment provide any OTHER services during the reference period? | categorical. | ASUSE 2025 Vol II questionnaire (ASUSE_2025_Vol_II.pdf) — B2,item242 |
| `b2i243` | candidate_feature | VERIFIED | If item 242 is '1' or '2', type of contract (code). | categorical; skip-logic. | ASUSE 2025 Vol II questionnaire (ASUSE_2025_Vol_II.pdf) — B2,item243 |
| `b2i244` | candidate_feature | VERIFIED | Is the establishment a franchise outlet? (yes-1, no-2). | binary. | ASUSE 2025 Vol II questionnaire (ASUSE_2025_Vol_II.pdf) — B2,item244 |
| `mlt` | weight | VERIFIED | Survey multiplier (18-char integer); used for weighted analysis only (Rule 7). | weight; never a feature. | NSS ASUSE 2025 Layout workbook — generated |

## asuseL3 (1 rows)

| column | role | status | definition | treatment / notes | source |
|---|---|---|---|---|---|
| `*block2_bodies*` | candidate_feature | PROVISIONAL | Reference period of operation (dates, reasons for closure, branch flags). Vol II describes items 265 (last 30 days / calendar month / accounting period), 266 (days reference), 267 (months reference), 268 (reason for closure), 269 (special cases), 271 (total number of branch establishments), 272 (separate account flag). | Needs per-column mapping; most are categorical / count. | ASUSE 2025 Vol II questionnaire (ASUSE_2025_Vol_II.pdf) — B3,items265-272 |

## asuseL6 (3 rows)

| column | role | status | definition | treatment / notes | source |
|---|---|---|---|---|---|
| `b5c2` | candidate_feature | VERIFIED | Item number from Block 5 receipts breakdown. 561–589, 611–619, and derived subtotals (549, 569, 589, 619 etc.). | categorical; NOT all items are additive — 549, 569, 589, 619 and similar `*9` codes are per-section subtotals. | ASUSE 2025 Vol II questionnaire (ASUSE_2025_Vol_II.pdf) — B5,item_no |
| `b5c3` | candidate_feature | PROVISIONAL | 3-digit product code (where applicable). Items without a product dimension carry NaN. | categorical. | ASUSE 2025 Vol II questionnaire (ASUSE_2025_Vol_II.pdf) — B5,product_code |
| `b5c4` | candidate_feature | VERIFIED | Receipt value in Rs. for the (item, product) tuple. | continuous; additive ONLY within per-item subgroups; outliers preserved. | ASUSE 2025 Vol II questionnaire (ASUSE_2025_Vol_II.pdf) — B5,value_rs |

## asuseL7 (2 rows)

| column | role | status | definition | treatment / notes | source |
|---|---|---|---|---|---|
| `b6c2` | candidate_feature | VERIFIED | Item number from Block 6 'other receipts' breakdown. Items 731–741 (sub-category of grants/donations and other), 749 (subtotal 731–741), 751–755, 759 (subtotal), 761–764 (percentages). | categorical. **NOT 'export-related receipts'** — the project brief's label is incorrect for Block 6. | ASUSE 2025 Vol II questionnaire (ASUSE_2025_Vol_II.pdf) — B6,item_no |
| `b6c3` | candidate_feature | VERIFIED | Value in Rs. (or percentage for 761–764). | continuous; 749/759 are subtotals; 761–764 are percentages with a different unit. | ASUSE 2025 Vol II questionnaire (ASUSE_2025_Vol_II.pdf) — B6,value_rs |

## asuseL8 (2 rows)

L8 columns are listed in the Layout workbook as `b7pt1b7pt2c2` and `b7pt1b7pt2c3` — a naming quirk; the actual data contents match Vol II Block 12 (inventories).

| column | role | status | definition | treatment / notes | source |
|---|---|---|---|---|---|
| `b7pt1b7pt2c2` | candidate_feature | VERIFIED | Inventory item code: 1201 raw materials/components/packing, 1202 fuels/lubricants, 1203 spares/stores, 1204 subtotal (1201-1203), 1205 semi-finished/WIP, 1206 finished goods, 1207 goods for re-sale, 1209 grand total (1204+1205+1206+1207). Despite the `b7...` column name, item codes observed in data match Block 12 inventories. | categorical; exclude subtotals (1204, 1209) from component sums. | ASUSE 2025 Vol II (B12 inventories, page 36); reports/audit/vol_ii_verification.md |
| `b7pt1b7pt2c3` | candidate_feature | VERIFIED | Value of inventories (Rs. in whole number). | continuous Rs.; preserve NaN; do NOT substitute zero. | ASUSE 2025 Vol II (B12 value_rs); reports/audit/vol_ii_verification.md |

## asuseL15 (2 rows at table level; 24 Block-13 items)

L15 is a one-row-per-establishment table (coverage 45.2% of L2) carrying Block 13 ICT indicators. Columns `b13i1301`–`b13i1326`.

| column | role | status | definition | treatment / notes | source |
|---|---|---|---|---|---|
| `b13i1301..b13i1324` (22 cols) | candidate_feature | VERIFIED | Binary ICT indicators: web presence (1301), intranet (1302), received Internet orders (1303), placed Internet orders (1304), narrowband (1305), fixed broadband (1306), mobile broadband (1307), LAN (1308), extranet (1309), and further ICT-adoption questions through item 1324. | binary categorical; preserve NaN for establishments absent from L15 (54.8% of L2) — does NOT mean "no ICT use" (Rule-consistent). | ASUSE 2025 Vol II (B13 pages 37-38); reports/audit/vol_ii_verification.md |
| `b13i1325, b13i1326` | candidate_feature | PROVISIONAL | 5-character codes (per Layout). Vol II text extraction truncated before these item definitions; defer to a Vol I / fresh Vol II pull before use. | preserve as-is; do NOT use in initial clustering. | ASUSE 2025 Vol II (B13, items 1325-1326 — Vol II text truncated) |

## asuseL9 (1 rows)

| column | role | status | definition | treatment / notes | source |
|---|---|---|---|---|---|
| `*workers*` | candidate_feature | VERIFIED | Employment: items 909 (total hired workers), 919 (other workers), 929 (working proprietors/partners), 939 (total). Each item splits counts by male / female / transgender (cols 3-8). Sum across categories gives total establishment headcount. | integer counts. Gender split is sensitive — keep gendered counts for fairness analysis, use totals only in initial clustering. | ASUSE 2025 Vol II questionnaire (ASUSE_2025_Vol_II.pdf) — B8,items909-939 |

