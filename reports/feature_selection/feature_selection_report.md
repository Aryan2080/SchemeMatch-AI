# Stage 4C — Feature Selection Report (Phase 1 proposal)

**Date (local):** 2026-11-09.
**Source dataset:** `data/processed/master_establishment.parquet` (Stage 2.2 canonical; 712,651 × 200).
**Status:** proposal for user approval. **No feature matrix has been built; no encoding, scaling, or imputation has been applied.**
**Supporting artefacts:**
- `reports/feature_selection/feature_inventory.csv` (per-column classification × 200)
- `reports/feature_selection/numerical_quality.csv` (per numeric: quantiles, skew, zeros, negatives, outliers)
- `reports/feature_selection/categorical_quality.csv` (per categorical: cardinality, rare codes, top-10 frequencies)
- `reports/feature_selection/correlation_matrix.csv` (Spearman + Pearson on the shortlist)

## Guiding rules (from CLAUDE.md and authorization)

- **Rule 3-4:** composite keys, admin codes, and `mlt` remain in the master for traceability but are excluded from the clustering candidate matrix.
- **Rule 5:** numeric categorical codes are NEVER scaled or distance-computed as if quantities.
- **Rule 6-7:** NaN is preserved; no auto-imputation; no zero-fill of missing loans/assets.
- **Rule 8:** outliers are preserved; no clipping / winsorizing before user approval.
- **Rule 13-14:** gender-neutral `ownership_form` is the clustering candidate; raw `b2i204` and `b2i207` (sensitive) stay for fairness post-analysis only.
- **Authorization §4:** evaluate rare-but-meaningful categories and low-coverage features on their merits.
- **Authorization §9:** do not modify the canonical Stage 2.2 master; build the candidate matrix as a SEPARATE file.

## Headline eligibility counts (200 total columns)

| Bucket | Count | Fraction |
|---|---:|---:|
| INCLUDE | 24 | 12.0% |
| INCLUDE_WITH_TRANSFORMATION | 20 | 10.0% |
| REVIEW | 102 | 51.0% |
| EXCLUDE | 54 | 27.0% |

(Full table in `feature_inventory.csv`.)

---

## 1. INCLUDE — recommended for the initial clustering candidate matrix (24 columns)

### 1.1 L2-derived structural

| Column | Role | Rationale |
|---|---|---|
| `ownership_form` | derived_ordinal (string category) | Rule 13 mandate — gender-neutral; 7 values; low-to-moderate collinearity with structure features |
| `is_exporter` | derived_binary | Rare-but-meaningful signal (≈197 True); keep as boolean |

### 1.2 ICT indicators (L15) — 22 nullable booleans

`ict_has_web_presence`, `ict_has_intranet`, `ict_received_orders_internet`, `ict_placed_orders_internet`, `ict_connection_narrowband`, `ict_connection_fixed_broadband`, `ict_connection_mobile_broadband`, `ict_has_lan`, `ict_has_extranet`, `ict_item_1311…1319`, `ict_recruitment_via_internet`, `ict_staff_training`, `ict_item_1323`, `ict_item_1324`.

- All stored strictly as `{True, False, NA}` (verified Stage 2 test_11 + Stage 3 test_val_09).
- 45.2% table coverage → NaN for the other 54.8% (not an establishment response of "no").
- Included: these are high-signal profile features and already correctly typed.

---

## 2. INCLUDE_WITH_TRANSFORMATION — recommended after one documented transform (20 columns)

Transformation recipes are defined in `reports/preprocessing/preprocessing_design.md`. Notation here: {LOG1P} = `log(1 + x)` on non-negative x; {SIGNED_LOG} = `sign(x) · log(1 + |x|)` for data with legitimate negatives.

| Column | Role | Transform | Why |
|---|---|---|---|
| `tenure_under_current_owner_at_location` | numeric_continuous (years, 0-113, mild skew 1.89) | square-root | mild right skew, no negatives, bounded domain |
| `opex_total_rs` | numeric_continuous_rs (skew 153) | LOG1P | heavy-tailed Rs; 0 zeros; 0 negatives |
| `receipts_component_sum_rs` | numeric_continuous_rs (skew 838, 36k zeros) | LOG1P | universal, extreme tail, keep zeros via log1p |
| `gross_value_added_market_rs` | numeric_continuous_rs (skew 572, 280 negatives — losses) | SIGNED_LOG | preserves sign of losses (Rule 8 outlier preservation) |
| `employment_total_headcount` | numeric_discrete (skew 143) | LOG1P | strong skew with legitimate large employers |
| `compensation_total_rs` | numeric_continuous_rs (skew 252) | LOG1P | 72.4% NaN preserved; applicable subset |
| `fixed_assets_owned_market_value_rs` | numeric_continuous_rs (skew 579) | LOG1P | key size indicator |
| `fixed_assets_hired_market_value_rs` | numeric_continuous_rs (skew 62) | LOG1P | hired-asset signal |
| `fixed_assets_rent_payable_hired_rs` | numeric_continuous_rs (skew 61) | LOG1P | hired-asset rent flow |
| `fixed_assets_net_additions_owned_rs` | numeric_continuous_rs_signed (skew 223, 13 negatives) | SIGNED_LOG | legitimate disposals observed |
| `outstanding_loan_total_rs` | numeric_continuous_rs (skew 158) | LOG1P | 89.58% NaN preserved (sub-population signal) |

**Component sums that are NOT in INCLUDE_WITH_TRANSFORMATION** (they are REVIEW below) to avoid double-counting against their headline:

- Compensation components (`compensation_cash_kind_rs`, `_social_security_rs`, `_welfare_rs`, `_working_owner_cash_rs`, `_formal_hired_cash_rs`, `_informal_hired_cash_rs`) — collinear with `compensation_total_rs` (Spearman 0.89 vs headline).
- Employment worker-class subtotals — collinear with `employment_total_headcount`.

---

## 3. REVIEW — requires explicit user decision before inclusion (102 columns)

Grouped by family. Only the groups with substantive decisions are listed; see `feature_inventory.csv` for the full row-by-row breakdown.

### 3.1 Low-coverage financial / signal-restricted-to-subset

| Column | Coverage | Argument for include | Argument against |
|---|---:|---|---|
| `net_value_added_non_market_rs` | 0.63% | Separates the 4,474 non-market establishments crisply | Perfect rank-correlation (1.0) with `compensation_total_rs` on this subset — redundant |
| `taxes_on_production_rs` | 42.66% | Market-establishment tax burden; proxy for formality | Strong overlap with GVA (0.56 Spearman); may introduce "pay taxes vs not" artefact |
| `other_receipts_component_sum_rs` | 15.64% | Secondary income signal (rentals/interest/grants) | Very skewed; mostly NaN |
| `grants_donations_component_sum_rs` | subset | NGO / grant-receiving subset | Small population; special-interest |
| `fixed_assets_land_net_additions_rs` | 0.86% | LOW_COVERAGE_REVIEW per Stage 2.2; land-transaction signal | Only 6,140 reporters; all non-negative; could be a cluster-of-its-own instead of a feature |
| `outstanding_loan_interest_total_rs` | subset | Debt-cost intensity | Redundant with outstanding total + implied rate |
| `loans_source_count` | subset | Lender-diversification | Discrete, highly concentrated at 1 |
| `loans_collateral_free_or_subsidized_any` | subset | Access-to-finance signal | Boolean; useful for fairness audit |
| `pct_block7_761..764`, `pct_receipts_761..764` | sparse | Percentage-of-receipts breakdowns | Not rupees — distance semantics unclear |

### 3.2 Collinear component features (default: EXCLUDE from clustering to avoid double-counting; keep accessible for descriptive labels)

- Employment components: `employment_working_owners`, `_formal_hired`, `_informal_hired`, `_unpaid_family`, `_other_workers`, `_voluntary`, `_contractor_based`, `_shg_members` + gender/time splits.
- Compensation components (6 columns).
- Opex line-items (electricity, fuel, rental, communication, banking, insurance) — 6 columns.
- L8 output / IC pair (`output_market_rs`, `intermediate_consumption_market_rs`) → redundant with GVA (which is a derived difference).
- L8 non-market inputs (`emoluments_non_market_rs`, `intermediate_consumption_non_market_rs`, `subtotal_non_market_rs`).
- L11 land stock features (`fixed_assets_land_owned_market_value_rs`, `_land_hired_market_value_rs`, `_land_rent_payable_rs`) — `land` is often a stock the respondent values very heterogeneously; include ONLY if post-review shows discriminative signal beyond total owned MV.

### 3.3 L2 raw structural categoricals (Rule 5 enforced — one-hot or domain grouping, never label-encode)

| Column | Role | Recommendation if included |
|---|---|---|
| `b2i201` | mixed-activity flag | one-hot (2 levels) |
| `b2i209` | non-profit institution | one-hot (3 levels) |
| `b2i210` | NPISH | one-hot |
| `b2i211` | account type | one-hot (3 levels) |
| `b2i212` | location of establishment | one-hot (6 levels) |
| `b2i213` | hired-worker vs own-account | one-hot (2 levels) — **NOT sensitive** per Stage 3 reconciliation |
| `b2i214` | years of operation band (1-4) | ordinal (documented order) |
| `b2i216` | nature of operation (1-3 perennial/seasonal/casual) | one-hot |
| `b2i219` | audited books maintained | boolean |
| `b2i222`, `b2i223` | raw ICT-related flags | one-hot (likely redundant with L15 — review overlap) |
| `b2c224` | state/UT code | high-cardinality (~36 states + UTs) — group into zones or one-hot with regularisation |
| `b2i202a` | NIC 2-digit (~50 codes) | high-cardinality nominal — propose grouping to NIC 1-digit sections |
| `b2i202b` | NIC 5-digit | high-cardinality (hundreds) — excluded unless reduced |
| `b2i203a`, `b2i203b` | principal minor activity NIC codes | same high-cardinality concern |
| `b2i225`, `b2i226`, `b2i227` | problem faced, prospects | ordinal/nominal per Vol II |
| `b2i228`, `b2i229`, `b2i230` | scheme / MSME / GST flags | boolean / categorical |
| `b2i234-b2c238` | registration/license 1-5 | multi-select nominal (co-occurrence) |
| `b2pt1i251..b2pt1i264` | 14 activity-type yes/no flags | binary — multi-label typology |

### 3.4 Sensitive-borderline (user decision; default: DO NOT include)

| Column | Classification | Decision |
|---|---|---|
| `b2i205` | education of proprietor (ordinal 1-6) | **REVIEW — default DO NOT include initial clustering**; education-adjacent to social class |
| `b2i206` | technical/vocational training (binary) | **REVIEW — default DO NOT include initial clustering** |

Both remain in the master for later fairness analysis.

### 3.5 Count / audit boolean features

- `l<n>_record_count` (9 columns): redundant with record-presence boolean — **EXCLUDE** below, not REVIEW.
- `l<n>_record_present` (9 columns): same — **EXCLUDE** below.

---

## 4. EXCLUDE from the initial clustering candidate matrix (54 columns)

| Category | Columns | Reason |
|---|---|---|
| Composite key | fsu, segno, sss, estno | identifier (Rule 3-4) |
| Admin codes | sch, sec, nssreg, dist, strm, sstrm, subrnd, sro, level | survey design metadata (Rule 3) |
| Survey weight | mlt | weight, not feature (Rule 9) |
| Sensitive (verified) | b2i204 (gender-embedded ownership code), b2i207 (social group) | Rule 14; replaced by `ownership_form` for 204 |
| L2 audit flag | b2i215_invalid_year_flag | audit column |
| Audit `*_from_*` | fixed_assets_owned_market_value_rs_from_1019, _from_components, employment_total_from_789, _from_components, compensation_total_from_939, _from_components, outstanding_loan_total_from_1119, _from_components, loans_advanced_from_1129, _from_components | audit traceability |
| Audit `*_crosscheck_rs` / count | opex_subtotal_crosscheck_rs, receipts_subtotal_crosscheck_rs, other_receipts_subtotal_crosscheck_rs, opex_distinct_items_count, receipts_distinct_items_count, compensation_distinct_items_count, fixed_assets_distinct_categories | audit / count |
| Record presence (9 cols) | l5/l6/l7/l8/l9/l10/l11/l12/l15 `_record_present` | redundant with underlying features |
| Record count (9 cols) | l5/l6/l7/l8/l9/l10/l11/l12/l15 `_record_count` | redundant |
| Structurally empty | loans_advanced_total_rs, loans_advanced_from_1129, loans_advanced_from_components, loans_advanced_interest_total_rs | all-NaN (Block 11.1 empty in source) |

## 5. Per-feature decisions requested for approval

Please confirm or amend **before Phase 2 begins**:

### 5.1 Core numerical clustering set (11 INCLUDE_WITH_TRANSFORMATION + 1 tenure)

Default: **include all 12** with the transforms in §2. Edit any entry.

### 5.2 ICT indicators (22 features)

Default: **include all 22**. Edit if you want specific items excluded.

### 5.3 `ownership_form` and `is_exporter`

Default: **include both**.

### 5.4 Low-coverage reviewers

Default decision per feature (edit in your reply):

| Feature | Default |
|---|---|
| `fixed_assets_land_net_additions_rs` | EXCLUDE (0.86% coverage; LOW_COVERAGE_REVIEW flag from Stage 2.2) |
| `net_value_added_non_market_rs` | EXCLUDE (0.63% coverage; perfect collinearity with compensation on the subset) |
| `taxes_on_production_rs` | REVIEW — potential include under LOG1P; preserves tax-burden signal |
| `other_receipts_component_sum_rs` | REVIEW — potential include under LOG1P |
| `grants_donations_component_sum_rs` | EXCLUDE (specialty subset) |
| `outstanding_loan_interest_total_rs` | EXCLUDE (redundant with total) |
| `loans_source_count` | REVIEW — discrete count feature |
| `loans_collateral_free_or_subsidized_any` | REVIEW — fairness-sensitive |

### 5.5 Categorical variables (section 3.3)

Default: **REVIEW** — the next pass needs your decisions on:
1. Which of b2i201, b2i209-b2i211, b2i212, b2i213, b2i214, b2i216, b2i219 to include.
2. NIC hierarchy: propose `b2i202a` **grouped to NIC 1-digit** (rather than raw 2-digit), and EXCLUDE `b2i202b` / `b2i203b` entirely.
3. `b2c224` state code: propose grouping into NSS zones (North/Central/East/Northeast/West/South) via a static lookup, rather than one-hot of 36 levels.
4. 14 activity flags (`b2pt1i251..b2pt1i264`): propose grouping into economic sectors (manufacturing / retail / services / primary / other) based on Vol II NIC mapping (p.20).

### 5.6 Sensitive borderlines

Default: **DO NOT include** `b2i205` (education), `b2i206` (training). Both stay in the master for fairness audits.

## 6. Clustering candidate matrix — tentative footprint (Phase 2 target)

| Feature family | Count (default) | Notes |
|---|---:|---|
| Structural / derived | 2 | ownership_form, is_exporter |
| Monetary (log1p / signed-log) | 11 | §2 table |
| Discrete (log1p) | 1 | employment_total_headcount |
| Tenure (sqrt) | 1 | tenure |
| ICT booleans | 22 | after rare-flag review |
| Categorical (post-grouping, one-hot) | ~15-30 | depends on §5.5 decisions |
| **Approx columns in candidate matrix** | **≈52-67** | before any one-hot expansion; final width TBD |

**Row count: exactly 712,651** (preserves L2 key set). The candidate matrix retains NaN semantics; no imputation applied here.

## 7. Scope guardrails — honoured in this report

- No feature matrix constructed.
- No encoder / scaler / imputer instantiated.
- No clustering model touched.
- No modification of `data/processed/master_establishment.parquet`.

Awaiting your approval of §5 decisions before Phase 2 begins. Any edits to the decision defaults in §5.1-§5.6 will flow into the Phase 2 construction.
