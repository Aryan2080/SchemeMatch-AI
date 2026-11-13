# Auxiliary-table aggregation specification

Status: **DESIGN ONLY — not executed.** This document specifies, per
auxiliary table and per proposed feature, exactly how a one-row-per-
establishment aggregate would be produced if the user approves. Execution
is deferred to Stage 2.

All designs respect the rules established during Stage 1:

- Raw CSVs stay unmodified (Rule 1).
- Missing records never become zero (Rules 2, 3). An establishment with
  no row in an auxiliary table produces **NaN** on every feature derived
  from that table — unless the feature is an explicit record-presence
  indicator.
- `mlt` is the survey weight; it is **not** used as a within-establishment
  weight for aggregation (Rule 7). Within-establishment rollups are
  ordinary sums / counts.
- Each aggregate must produce **exactly one row per establishment key**
  before it is left-joined onto L2. The master table is **required** to
  contain exactly 712,651 rows after the joins.
- Subtotal / total line items (e.g., 549 / 569 / 749 / 1008 / 1119) are
  **not** added to their component items. Mixing subtotals with components
  double-counts.
- Outliers are preserved. No winsorisation, trimming, or clipping at this
  stage.
- Values recorded in percentages (Block 6 items 761–764) are treated as a
  different unit; they are **not** summed with rupee values.
- All features created at this stage are preliminary. Final feature
  selection, encoding, and scaling happen later.

## Shared contract — per auxiliary table

Each aggregation step is specified as a function
`aggregate_<table>(raw_df) -> est_df` with these guarantees:

| guarantee | value |
|---|---|
| Input | the raw CSV filtered to L2-matching composite keys only. |
| Output row set | exactly the set of L2 composite keys that match **after** the inner-join filter. |
| Row count | ≤ 712,651 (each establishment present in the aux ≤ once). |
| Missing-record handling | The aux aggregate is **absent** for establishments with no matching rows. A subsequent `left join` onto L2 produces NaN on all its feature columns for those establishments (not zero). |
| Validation | After aggregation, `assert aggregate.set_index(KEY).index.is_unique`. After the left join onto L2, `assert master.shape[0] == 712651`. |

---

## L6 — Block 5 receipts

Columns in the raw CSV: `{KEY}, b5c2 (item code), b5c3 (3-digit product
code or NaN), b5c4 (value in Rs.)`.

Vol II structure (extracted): Block 5 is sectioned into sub-blocks by
activity, each with a trio of `55x`, `58x`, `61x`, `63x`, `64x`, `65x`,
`66x`, `67x`, `69x`, `71x`, `72x`, `73x` items ending in `9` as the
section subtotal. Items ending in `6` (e.g., `556`, `586`, `616`, ...)
appear to denote specific receipt flows. `549 / 569 / 589 / 619 /
669 / ...` are subtotals that must not be summed with components.

### L6 feature specs

| # | feature | source variable | source item def | unit | aggregation formula | duplicates | missingness policy | applicability | outlier treatment | cluster suitable? |
|---:|---|---|---|---|---|---|---|---|---|---|
| 1 | `receipts_component_sum_rs` | `b5c4` | Vol II Block 5, components only (exclude subtotals) | ₹ | `Σ b5c4` over rows where `b5c2 ∉ {549,569,589,619,669,...}` — i.e., components only | sum within establishment; each (b5c2, b5c3) pair counted once | NaN if no matching L6 rows after inner-join | all establishments with Block 5 activity | preserve | Yes — primary continuous receipts signal |
| 2 | `receipts_subtotal_crosscheck_rs` | `b5c4` | subtotal items only | ₹ | `Σ b5c4` over rows where `b5c2 ∈ {549,569,589,619,...}` | sum | NaN if no subtotal rows | all | preserve | No — audit only, used to cross-check (1) matches |
| 3 | `receipts_manufacturing_rs` | `b5c4` | item `556` (receipts from manufacturing services) and manufacturing sub-components; per Vol II page 28 | ₹ | `Σ b5c4` over rows with `b5c2` in the Vol-II-confirmed manufacturing component set | sum | NaN if absent | manufacturing establishments | preserve | Yes — subject to component-set verification |
| 4 | `receipts_trading_rs` | `b5c4` | Vol II `5.2: trading activity (NIC-08 Div. 45-47)` sub-block: items `581-583`, `589` subtotal | ₹ | `Σ b5c4` over the trading sub-block component items only | sum | NaN if absent | trading establishments | preserve | Yes |
| 5 | `receipts_services_rs` | `b5c4` | Vol II services sub-block (items `611-619`) | ₹ | `Σ b5c4` over services component items | sum | NaN | services establishments | preserve | Yes |
| 6 | `receipts_other_rs` | `b5c4` | Vol II residual sections | ₹ | `Σ b5c4` over residual components | sum | NaN | all | preserve | Yes (low cardinality section) |
| 7 | `distinct_receipts_items_count` | `b5c2` | — | integer | `nunique(b5c2)` over component rows only | distinct item codes | NaN if no rows | all | preserve | Low priority — proxies activity diversity |
| 8 | `l6_record_count` | — | — | integer | `count(*)` of L6 rows per establishment | — | 0 is meaningful only after the join; missing is NaN | all | preserve | Audit-only |

**Blocked pending Vol II verification:** exact membership of each
component set (`receipts_manufacturing_*`, `receipts_trading_*`,
`receipts_services_*`) is Vol II page 28 material. The spec stops at
"over the Vol-II-confirmed set"; the enumeration must be reviewed before
execution.

---

## L7 — Block 6 other receipts

Columns: `{KEY}, b6c2 (item code), b6c3 (value in Rs. or %)`.

Full-file item frequencies (written at
`data/external/l7_b6c2_item_frequencies.csv`):

| b6c2 | count | pct | nature |
|---:|---:|---:|---|
| 749 | 92,919 | 43.2 | **subtotal** (items 731–741) — exclude from sum |
| 736 | 88,609 | 41.2 | component |
| 750 | 14,396 | 6.7 | likely sub-item of 749 — Vol II required |
| 759 | 6,665 | 3.1 | **subtotal** (items 751–755) — exclude from sum |
| 751 | 5,990 | 2.8 | component |
| 731 | 3,688 | 1.7 | component |
| 761–764 | — | — | **percentages**, different unit |
| 732–741 | — | — | components |

### L7 feature specs

| # | feature | source variable | source item def | unit | aggregation formula | duplicates | missingness policy | applicability | outlier treatment | cluster suitable? |
|---:|---|---|---|---|---|---|---|---|---|---|
| 1 | `other_receipts_component_sum_rs` | `b6c3` | Vol II Block 6, components `731-741, 751-755` | ₹ | `Σ b6c3` over rows where `b6c2 ∈ {731,732,...,741,751,...,755}` | sum within establishment | NaN if no L7 rows | all | preserve | Yes |
| 2 | `grants_donations_rs` | `b6c3` | item `749` sub-group — per Vol II p.32: "grants / funding / donations (excluding capital transfers)" | ₹ | `Σ b6c3` over the Vol-II-specified component items under 749 | sum | NaN | all | preserve | Yes — social-economy signal |
| 3 | `other_receipts_subtotal_crosscheck_rs` | `b6c3` | `b6c2 ∈ {749, 759}` | ₹ | `Σ b6c3` over subtotal rows | sum | NaN | all | preserve | Audit only |
| 4 | `receipts_pct_fields` | `b6c3` | `b6c2 ∈ {761,762,763,764}` | % | per-item value picked out (NOT summed) | keep each as a separate column | NaN if absent | all | preserve | Low priority; %-of-receipts |
| 5 | `l7_record_present` | — | — | bool | `count(*) > 0` | — | — | all | — | **Audit-only** (not a clustering feature) |

The L7 brief label "export-related receipts" is withdrawn; L7 holds
Block 6 ("other receipts" family) per the Layout workbook. Vol II
confirmation of each item's definition is required before any spec
above is executed.

---

## L9 — Block 8 employment

Columns per Vol II (page 33–34): items `909` (hired workers), `919`
(other workers), `929` (working proprietors / partners), `939`
(total), each with cols 3–8 = male / female / transgender counts.

### L9 feature specs

| # | feature | source variable | source item def | unit | aggregation formula | duplicates | missingness policy | applicability | outlier treatment | cluster suitable? |
|---:|---|---|---|---|---|---|---|---|---|---|
| 1 | `employment_total_headcount` | `b<item>cX` | item 939 (official total), all gender columns summed | integer | prefer `Σ cols 3-8 of item 939`. If 939 missing, compute `Σ item 909 + item 919 + item 929` across all gender columns | sum | NaN if no L9 record | all establishments reporting employment | preserve | **Yes — primary clustering feature** |
| 2 | `employment_hired_workers` | — | item 909 totals | integer | `Σ cols 3-8` of item 909 row | sum | NaN | HWEs mostly | preserve | Yes |
| 3 | `employment_working_owners` | — | item 929 | integer | `Σ cols 3-8` of item 929 | sum | NaN | OAEs mostly | preserve | Yes |
| 4 | `employment_male_count` | — | items 909+919+929, col 3 | integer | `Σ col3` across the three items | sum | NaN | all | preserve | **Audit / fairness** — not a clustering feature |
| 5 | `employment_female_count` | — | items 909+919+929, col 4 | integer | `Σ col4` | sum | NaN | all | preserve | **Audit / fairness** — not initial clustering |
| 6 | `employment_transgender_count` | — | col 5 | integer | `Σ col5` | sum | NaN | all | preserve | **Audit / fairness** |
| 7 | `l9_record_present` | — | — | bool | — | — | — | all | — | Audit-only |

**Verification note:** The exact column names in the L9 CSV (b8c…?) need
cross-reference to Vol II column numbering. Spec is *defined in terms of*
Vol II items; the implementation will need a column-mapping pass.

---

## L11 — Block 10 fixed assets

Columns: `{KEY}, b10c2 (item), b10c3 (market value owned, Rs.),
b10c4 (market value hired, Rs.), b10c5 (net additions to owned assets),
b10c6 (rent/rental payable on hired assets, Rs.)`.

**Vol II page 35 correction (2026-11-08):** earlier revisions of this spec
read `b10c3` as "opening" and `b10c6` as "closing" value. Vol II [10]
header is explicit: col 3 = market value as on last date (**Owned**),
col 4 = market value as on last date (**Hired**), col 5 = net additions
to owned, col 6 = rent/rental payable on hired. The old
`fixed_assets_opening_*` / `fixed_assets_closing_*` naming is withdrawn;
features below use the corrected semantics. The feature **`b10c6` is NOT
a stock value** — it is a flow (rent payable) in the same units as the
stock columns, so it must not be summed with b10c3 / b10c4.

Full-file item frequencies (written at
`data/external/l11_item_frequencies.csv`):

| b10c2 | count | pct | nature |
|---:|---:|---:|---|
| 1019 | 698,825 | 17.0 | **total of all fixed assets** |
| 1008 | 627,236 | 15.2 | **subtotal** |
| 1001–1007 | ~500k each | — | asset categories (land, buildings, plant & machinery, transport, computers/ICT, software, other) |
| 1011/1012 | small | — | likely depreciation lines |

### L11 feature specs

| # | feature | source variable | source item def | unit | aggregation formula | duplicates | missingness policy | applicability | outlier treatment | cluster suitable? |
|---:|---|---|---|---|---|---|---|---|---|---|
| 1 | `fixed_assets_owned_market_value_rs` | `b10c3` | prefer `b10c2 = 1019` (grand total of owned). If 1019 missing, `Σ b10c3` over component items 1001-1007 only (NOT 1008 subtotal) | ₹ | select/sum | 1 value per establishment | NaN if no L11 rows | all with Block 10 responses | preserve | **Yes — primary continuous feature (stock)** |
| 2 | `fixed_assets_hired_market_value_rs` | `b10c4` | same selection logic over component items | ₹ | select/sum | 1 | NaN | all | preserve | Yes — operating-asset intensity |
| 3 | `fixed_assets_net_additions_owned_rs` | `b10c5` | component items only; may be negative | ₹ | `Σ b10c5` over 1001-1007 | sum | NaN | all | preserve | Yes — investment-flow proxy |
| 4 | `fixed_assets_rent_payable_hired_rs` | `b10c6` | component items only — this is a FLOW (rent payable), not a stock; do NOT add to columns 3 or 4 | ₹ | `Σ b10c6` over 1001-1007 | sum | NaN | all | preserve | Yes — rent intensity |
| 5 | `fixed_assets_distinct_categories` | `b10c2` | — | integer | `nunique(b10c2)` over component items | count | NaN if absent | all | preserve | Low priority |
| 6 | `fixed_assets_depreciation_rs` | `b10c*` | items 1011/1012 (Vol II confirmation required) | ₹ | per Vol II | — | NaN | all | preserve | **Blocked — Vol II needed** |
| 7 | `l11_record_present` | — | — | bool | — | — | — | all | — | Audit-only |

**Explicit non-feature:** `has_fixed_assets` is NOT defined. L11 absence
has 13,462 establishments (1.9%). Whether that means "has no fixed assets"
or "was not asked" cannot be decided from the data alone.

---

## L12 — Block 11 outstanding loans (+ Block 11.1 loans advanced)

Columns: `{KEY}, b11c2 (item), b11c3 (amount outstanding, Rs.),
b11c4 (interest payable for the reference period, Rs.)`.

**Vol II pages 35–36 clarifications (2026-11-08):**

- Block 11 captures loans **outstanding against the establishment**
  (items 1101–1113 by source, subtotal 1119).
- Item **1120** is NOT a loan amount — it is a code (1 = collateral-free,
  2 = subsidized, 3 = no) reported per-source in col 3 to accompany
  entries for items 1101–1106. Rows with `b11c2 = 1120` must be
  excluded from any monetary sum and from `nunique(b11c2)` over sources.
- Block **11.1** lives in the same L12 CSV but is a different concept:
  loans **advanced by** the establishment. Items 1121 (to Households),
  1122 (to Others), and 1129 (total 1121+1122). These must NOT be
  mixed with outstanding-loan aggregates.
- The earlier revision of this spec said "prefer 1129 as grand total of
  outstanding loans". That is INCORRECT. 1129 belongs to 11.1
  (loans advanced). The outstanding grand total is **1119**.

Full-file item frequencies (written at
`data/external/l12_item_frequencies.csv`):

| b11c2 | count | pct | nature (Vol II-verified) |
|---:|---:|---:|---|
| 1119 | 74,241 | 38.3 | **outstanding subtotal** (sources 1101–1113) |
| 1120 | 42,000 | 21.7 | per-source **code** (1/2/3) — NOT a loan amount; drop from sums |
| 1103 | 27,344 | 14.1 | source: commercial banks |
| 1111 | 16,336 | 8.4 | source: suppliers/contractors |
| 1112 | 12,347 | 6.4 | source: friends and relatives |
| 1101-1108, 1113 | — | — | specific outstanding-loan sources |
| 1121, 1122, 1129 | — | — | Block 11.1 — loans **advanced** by the establishment (distinct concept) |

### L12 feature specs

| # | feature | source variable | source item def | unit | aggregation formula | duplicates | missingness policy | applicability | outlier treatment | cluster suitable? |
|---:|---|---|---|---|---|---|---|---|---|---|
| 1 | `outstanding_loan_total_rs` | `b11c3` | prefer `b11c2 = 1119` (outstanding subtotal). Fallback: `Σ b11c3` over component items `1101-1113` only (exclude 1119, 1120, 1121, 1122, 1129) | ₹ | select/sum | 1 per establishment | NaN if no L12 rows | all with outstanding loans | preserve | **Yes — primary continuous feature** |
| 2 | `outstanding_loan_interest_total_rs` | `b11c4` | `Σ b11c4` over component items `1101-1113` | ₹ | sum | 1 | NaN | all | preserve | Yes — cost-of-debt proxy |
| 3 | `loans_source_count` | `b11c2` | — | integer | `nunique(b11c2)` over `{1101-1113}` only (exclude 1119, 1120, 1121, 1122, 1129) | count | NaN | all | preserve | Yes — borrowing-diversity proxy |
| 4 | `loans_collateral_free_or_subsidized_any` | `b11c3` | item `b11c2 = 1120` with b11c3 ∈ {1, 2} | bool | `(b11c2 == 1120) & (b11c3 ∈ {1,2})` aggregated via `any` within establishment | — | NaN if no L12 rows | borrowers with item 1120 rows | preserve | Candidate — concessional-finance flag |
| 5 | `loans_advanced_total_rs` | `b11c3` | prefer `b11c2 = 1129`. Fallback: `b11c3` where `b11c2 ∈ {1121, 1122}` | ₹ | select/sum | 1 | NaN | lenders only (very rare) | preserve | Low priority — niche applicability |
| 6 | `l12_record_present` | — | — | bool | — | — | — | all | — | Audit-only |

**Explicit non-feature:** `has_loan` is NOT defined. L12 coverage is 10.4%;
whether an establishment with no L12 record truly has zero outstanding
loans vs. was not asked cannot be decided from the data alone.

---

## Integration contract

After all five aggregations run:

```
master = L2  # 712,651 rows
for agg in [L6_agg, L7_agg, L9_agg, L11_agg, L12_agg]:
    assert agg.set_index(KEY).index.is_unique
    master = master.merge(agg, on=KEY, how='left')
assert master.shape[0] == 712651
```

Record-presence indicators (`l7_record_present`, `l11_record_present`,
`l12_record_present`, `l9_record_present`, `l6_record_present`) become
`True` when the aggregate contributed a row and `False` otherwise — this
is the only conversion of "NaN aggregate" to a non-NaN value, and it
happens only for the indicator columns.

## Do-not list

Items the user explicitly flagged that we are NOT doing:

- NOT blindly summing all monetary columns of any table.
- NOT computing arithmetic means across unrelated line items.
- NOT treating row counts as economic quantities (except the audit-only
  `l*_record_count` features).
- NOT using `mlt` as a within-establishment weight.
- NOT removing outliers.
- NOT substituting zero for missing values.
- NOT widening the composite key; L6 integration uses inner join on
  `(fsu, segno, sss, estno)` which drops the 32,806 zero-value
  non-surveyed orphan rows.
- NOT deriving `is_exporter` from L7; it comes from L2 `b2i220`.
- NOT deriving `has_fixed_assets` / `has_loan` from L11 / L12 absence
  until Vol II confirms applicability.

## Required before execution

| step | source |
|---|---|
| Vol II page 28: confirm the component-vs-subtotal item lists in Block 5 (receipts) | `data/external/vol_ii_extracted.txt`, pages 27–30 |
| Vol II page 32: confirm Block 6 item definitions 731–764 | pages 31–33 |
| Vol II page 33–34: confirm Block 8 employment item/column numbering (909/919/929/939 × cols 3–8) | pages 33–34 |
| Vol II page 35: confirm Block 10 fixed-asset categories and the 1008/1019 subtotal/total distinction | page 34–35 |
| Vol II page 35–36: confirm Block 11 loan-source codes and the 1119/1120/1129 distinction | pages 35–36 |
| Vol I: confirm social-group code labels for `b2i207` (for fairness analysis) | user-supplied |
