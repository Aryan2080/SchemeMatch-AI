# Stage-2 aggregation run

> **Post-run amendment (2026-11-08, user-approved close-out):** the L8 feature
> `output_non_market_rs` was renamed to `total_output_value_rs` after verifying
> that item 771 is reported by **both** market (304,011) and non-market (4,474)
> establishments — it is not exclusive to non-market. The L8 aggregate parquet
> and the master parquet were patched in place; this run report lists the
> feature under its pre-rename name. Authoritative current names are in
> `stage2_feature_dictionary.md`.

- Date (local): 2026-11-08 22:37:33
- L2 base rows: **712,651**
- L6 orphan rows preserved: **32,806**
- Master rows after all joins: **712,651**
- Master columns: **199**
- Output: `data/processed/master_establishment.parquet`

## Aggregator statistics

| table | rows | cols | elapsed (s) | cached | coverage of L2 (%) |
|---|---:|---:|---:|---|---:|
| L5 | 694,236 | 15 | 19.33 | False | 97.416 |
| L6 | 712,651 | 9 | 28.77 | False | 100.000 |
| L7 | 111,442 | 13 | 1.29 | False | 15.638 |
| L8 | 712,651 | 18 | 12.01 | False | 100.000 |
| L9 | 712,651 | 22 | 13.40 | False | 100.000 |
| L10 | 196,650 | 16 | 3.34 | False | 27.594 |
| L11 | 699,189 | 16 | 24.54 | False | 98.111 |
| L12 | 74,241 | 16 | 1.23 | False | 10.418 |
| L15 | 321,855 | 27 | 1.34 | False | 45.163 |

## Missingness on master (feature families)

### L2 derived (3 columns)

| feature                                | dtype   |   n_missing |   pct_missing |   n_present |
|:---------------------------------------|:--------|------------:|--------------:|------------:|
| ownership_form                         | string  |           0 |         0     |      712651 |
| is_exporter                            | boolean |           0 |         0     |      712651 |
| tenure_under_current_owner_at_location | Float64 |        2168 |         0.304 |      710483 |

### L5 opex (11 columns)

| feature                     | dtype   |   n_missing |   pct_missing |   n_present |
|:----------------------------|:--------|------------:|--------------:|------------:|
| l5_record_count             | float64 |       18415 |         2.584 |      694236 |
| l5_record_present           | object  |       18415 |         2.584 |      694236 |
| opex_total_rs               | float64 |       18415 |         2.584 |      694236 |
| opex_electricity_rs         | float64 |      158973 |        22.307 |      553678 |
| opex_fuel_rs                | float64 |      390436 |        54.786 |      322215 |
| opex_rental_fixed_assets_rs | float64 |      552278 |        77.496 |      160373 |
| opex_communication_rs       | float64 |      113627 |        15.944 |      599024 |
| opex_banking_commission_rs  | float64 |      618918 |        86.847 |       93733 |
| opex_insurance_rs           | float64 |      491404 |        68.954 |      221247 |
| opex_subtotal_crosscheck_rs | float64 |       18415 |         2.584 |      694236 |
| opex_distinct_items_count   | float64 |       18415 |         2.584 |      694236 |

### L6 receipts (5 columns)

| feature                         | dtype   |   n_missing |   pct_missing |   n_present |
|:--------------------------------|:--------|------------:|--------------:|------------:|
| l6_record_count                 | int64   |           0 |         0     |      712651 |
| l6_record_present               | bool    |           0 |         0     |      712651 |
| receipts_component_sum_rs       | float64 |           0 |         0     |      712651 |
| receipts_subtotal_crosscheck_rs | float64 |       36803 |         5.164 |      675848 |
| receipts_distinct_items_count   | int64   |           0 |         0     |      712651 |

### L7 other receipts (9 columns)

| feature                               | dtype   |   n_missing |   pct_missing |   n_present |
|:--------------------------------------|:--------|------------:|--------------:|------------:|
| l7_record_count                       | float64 |      601209 |        84.362 |      111442 |
| l7_record_present                     | object  |      601209 |        84.362 |      111442 |
| other_receipts_component_sum_rs       | float64 |      613555 |        86.095 |       99096 |
| grants_donations_component_sum_rs     | float64 |      619732 |        86.962 |       92919 |
| other_receipts_subtotal_crosscheck_rs | float64 |      613555 |        86.095 |       99096 |
| pct_receipts_761                      | float64 |      712651 |       100     |           0 |
| pct_receipts_762                      | float64 |      712651 |       100     |           0 |
| pct_receipts_763                      | float64 |      712651 |       100     |           0 |
| pct_receipts_764                      | float64 |      712651 |       100     |           0 |

### L8 GVA / NVA (14 columns)

| feature                                | dtype   |   n_missing |   pct_missing |   n_present |
|:---------------------------------------|:--------|------------:|--------------:|------------:|
| l8_record_count                        | int64   |           0 |         0     |      712651 |
| l8_record_present                      | bool    |           0 |         0     |      712651 |
| intermediate_consumption_market_rs     | float64 |        4474 |         0.628 |      708177 |
| output_market_rs                       | float64 |        4474 |         0.628 |      708177 |
| gross_value_added_market_rs            | float64 |        4474 |         0.628 |      708177 |
| output_non_market_rs                   | float64 |      408640 |        57.341 |      304011 |
| emoluments_non_market_rs               | float64 |      709337 |        99.535 |        3314 |
| intermediate_consumption_non_market_rs | float64 |      708177 |        99.372 |        4474 |
| subtotal_non_market_rs                 | float64 |      708177 |        99.372 |        4474 |
| net_value_added_non_market_rs          | float64 |      708177 |        99.372 |        4474 |
| pct_block7_761                         | float64 |      708400 |        99.403 |        4251 |
| pct_block7_762                         | float64 |      704060 |        98.795 |        8591 |
| pct_block7_763                         | float64 |      712560 |        99.987 |          91 |
| pct_block7_764                         | float64 |      711010 |        99.77  |        1641 |

### L9 employment (18 columns)

| feature                          | dtype   |   n_missing |   pct_missing |   n_present |
|:---------------------------------|:--------|------------:|--------------:|------------:|
| l9_record_count                  | int64   |           0 |         0     |      712651 |
| l9_record_present                | bool    |           0 |         0     |      712651 |
| employment_total_from_789        | float64 |       20784 |         2.916 |      691867 |
| employment_total_from_components | float64 |       20784 |         2.916 |      691867 |
| employment_total_headcount       | float64 |       20784 |         2.916 |      691867 |
| employment_working_owners        | float64 |       27841 |         3.907 |      684810 |
| employment_formal_hired          | float64 |      710836 |        99.745 |        1815 |
| employment_informal_hired        | float64 |      576733 |        80.928 |      135918 |
| employment_unpaid_family         | float64 |      579884 |        81.37  |      132767 |
| employment_other_workers         | float64 |      709786 |        99.598 |        2865 |
| employment_voluntary             | float64 |      707574 |        99.288 |        5077 |
| employment_contractor_based      | float64 |      712410 |        99.966 |         241 |
| employment_shg_members           | float64 |      689512 |        96.753 |       23139 |
| employment_male_count            | float64 |       20784 |         2.916 |      691867 |
| employment_female_count          | float64 |       20784 |         2.916 |      691867 |
| employment_transgender_count     | float64 |       20784 |         2.916 |      691867 |
| employment_full_time_count       | float64 |       20784 |         2.916 |      691867 |
| employment_part_time_count       | float64 |       20784 |         2.916 |      691867 |

### L10 compensation (12 columns)

| feature                             | dtype   |   n_missing |   pct_missing |   n_present |
|:------------------------------------|:--------|------------:|--------------:|------------:|
| l10_record_count                    | float64 |      516001 |        72.406 |      196650 |
| l10_record_present                  | object  |      516001 |        72.406 |      196650 |
| compensation_total_from_939         | float64 |      516001 |        72.406 |      196650 |
| compensation_total_from_components  | float64 |      516001 |        72.406 |      196650 |
| compensation_total_rs               | float64 |      516001 |        72.406 |      196650 |
| compensation_cash_kind_rs           | float64 |      516001 |        72.406 |      196650 |
| compensation_social_security_rs     | float64 |      710811 |        99.742 |        1840 |
| compensation_welfare_rs             | float64 |      637271 |        89.423 |       75380 |
| compensation_working_owner_cash_rs  | float64 |      639564 |        89.744 |       73087 |
| compensation_formal_hired_cash_rs   | float64 |      710836 |        99.745 |        1815 |
| compensation_informal_hired_cash_rs | float64 |      576733 |        80.928 |      135918 |
| compensation_distinct_items_count   | float64 |      516001 |        72.406 |      196650 |

### L11 fixed assets (12 columns)

| feature                                            | dtype   |   n_missing |   pct_missing |   n_present |
|:---------------------------------------------------|:--------|------------:|--------------:|------------:|
| l11_record_count                                   | float64 |       13462 |         1.889 |      699189 |
| l11_record_present                                 | object  |       13462 |         1.889 |      699189 |
| fixed_assets_owned_market_value_rs                 | float64 |       14170 |         1.988 |      698481 |
| fixed_assets_owned_market_value_rs_from_1019       | float64 |       14463 |         2.029 |      698188 |
| fixed_assets_owned_market_value_rs_from_components | float64 |       21274 |         2.985 |      691377 |
| fixed_assets_hired_market_value_rs                 | float64 |      530021 |        74.373 |      182630 |
| fixed_assets_hired_market_value_rs_from_1019       | float64 |      543715 |        76.295 |      168936 |
| fixed_assets_hired_market_value_rs_from_components | float64 |      530581 |        74.452 |      182070 |
| fixed_assets_net_additions_owned_rs                | float64 |      634137 |        88.983 |       78514 |
| fixed_assets_rent_payable_hired_rs                 | float64 |      532278 |        74.69  |      180373 |
| fixed_assets_distinct_categories                   | float64 |       19686 |         2.762 |      692965 |
| fixed_assets_depreciation_rs                       | float64 |      708580 |        99.429 |        4071 |

### L12 loans (12 columns)

| feature                                 | dtype   |   n_missing |   pct_missing |   n_present |
|:----------------------------------------|:--------|------------:|--------------:|------------:|
| l12_record_count                        | float64 |      638410 |        89.582 |       74241 |
| l12_record_present                      | object  |      638410 |        89.582 |       74241 |
| outstanding_loan_total_from_1119        | float64 |      638415 |        89.583 |       74236 |
| outstanding_loan_total_from_components  | float64 |      638413 |        89.583 |       74238 |
| outstanding_loan_total_rs               | float64 |      638413 |        89.583 |       74238 |
| outstanding_loan_interest_total_rs      | float64 |      660136 |        92.631 |       52515 |
| loans_source_count                      | float64 |      638410 |        89.582 |       74241 |
| loans_collateral_free_or_subsidized_any | object  |      670651 |        94.107 |       42000 |
| loans_advanced_from_1129                | float64 |      712651 |       100     |           0 |
| loans_advanced_from_components          | float64 |      712651 |       100     |           0 |
| loans_advanced_total_rs                 | float64 |      712651 |       100     |           0 |
| loans_advanced_interest_total_rs        | float64 |      712651 |       100     |           0 |

### L15 ICT (23 columns)

| feature                         | dtype   |   n_missing |   pct_missing |   n_present |
|:--------------------------------|:--------|------------:|--------------:|------------:|
| ict_has_web_presence            | boolean |      390796 |        54.837 |      321855 |
| ict_has_intranet                | boolean |      390796 |        54.837 |      321855 |
| ict_received_orders_internet    | boolean |      390796 |        54.837 |      321855 |
| ict_placed_orders_internet      | boolean |      390796 |        54.837 |      321855 |
| ict_connection_narrowband       | boolean |      390796 |        54.837 |      321855 |
| ict_connection_fixed_broadband  | boolean |      390796 |        54.837 |      321855 |
| ict_connection_mobile_broadband | boolean |      390796 |        54.837 |      321855 |
| ict_has_lan                     | boolean |      390796 |        54.837 |      321855 |
| ict_has_extranet                | boolean |      390796 |        54.837 |      321855 |
| ict_item_1311                   | boolean |      390796 |        54.837 |      321855 |
| ict_item_1312                   | boolean |      390796 |        54.837 |      321855 |
| ict_item_1313                   | boolean |      390796 |        54.837 |      321855 |
| ict_item_1314                   | boolean |      390796 |        54.837 |      321855 |
| ict_item_1315                   | boolean |      390796 |        54.837 |      321855 |
| ict_item_1316                   | boolean |      390796 |        54.837 |      321855 |
| ict_item_1317                   | boolean |      390796 |        54.837 |      321855 |
| ict_item_1318                   | boolean |      390796 |        54.837 |      321855 |
| ict_item_1319                   | boolean |      390796 |        54.837 |      321855 |
| ict_recruitment_via_internet    | boolean |      390796 |        54.837 |      321855 |
| ict_staff_training              | boolean |      390796 |        54.837 |      321855 |
| ict_item_1323                   | boolean |      390796 |        54.837 |      321855 |
| ict_item_1324                   | boolean |      390796 |        54.837 |      321855 |
| l15_record_present              | object  |      390796 |        54.837 |      321855 |

## Invariants enforced

- Composite keys preserved as `string` dtype throughout.
- Master row count = 712,651 at every merge step (asserted).
- Raw CSVs were not modified.
- Missing records produce NaN on every joined feature.
- L6 orphans (32,806 rows) preserved; NOT in master.
- Item 1120 excluded from all monetary sums.
- L12 outstanding grand total prefers item 1119 (NOT 1129).
- L11 column semantics: owned MV (c3), hired MV (c4), net additions (c5), rent payable (c6).
- L8 is Block 7 (GVA/NVA), not Block 12 inventories (data-level correction).
- L9 Block 8 employment items are 781-793 (not 909-939; those are L10 Block 9 compensation).
- L7 feature names use 'other_receipts' / 'grants_donations' — never 'export'.
- L15 items b13i1325 and b13i1326 are excluded (D9).