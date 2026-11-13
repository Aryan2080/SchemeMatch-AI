# Financial-Intermediation Cohort — Heterogeneity and Feature Feasibility

**Date (local):** 2026-11-09.
**Status:** **Read-only assessment.** No matrix built. No clustering fitted.
**Scope:** compare the two sub-cohorts within the approved FI specialist cohort (SHG = 23,137 vs NIC-K-only = 2,760) on the 10 proposed FI features; evaluate single-model vs separate-model analytical options.

**Supporting CSVs** under `reports/preprocessing/specialist_cohorts/`:
- `fi_heterogeneity_numerical.csv` (14 rows: 7 features × 2 cohorts)
- `fi_heterogeneity_effect_size.csv` (7 rows: per-feature Cohen's d)
- `fi_heterogeneity_categorical.csv` (16 rows for the 3 categorical / binary features)
- `fi_complete_case_scenarios.csv` (12 rows: 4 feature-subsets × 3 cohorts)

## 1. FI cohort composition (recap)

| Subcohort | Rows | sum(`mlt`) |
|---|---:|---:|
| SHG (`ownership_form == 'SHG'` AND NIC-K) | **23,137** | 297,145,996 |
| NIC-K-only (NIC-K AND `ownership_form != 'SHG'`) | **2,760** | ~2.6M |
| **FI total (SHG + NIC-K-only)** | **25,897** | ~299.7M |

`is_shg` and `nic_division` (64 vs 66) are stratification / post-clustering evaluation variables per the authorization; they are NOT clustering inputs.

## 2. Per-feature heterogeneity — SHG vs NIC-K-only

### 2.1 Numerical features (weighted)

| Feature | Cov SHG | Cov NIC-K-only | Median SHG (w) | Median NIC-K-only (w) | Cohen's d | Verdict |
|---|---:|---:|---:|---:|---:|---|
| `receipts_component_sum_rs` | 100.00% | 100.00% | 2,268 Rs | 21,000 Rs | −0.08 | negligible |
| `tenure_under_current_owner_at_location` | 99.81% | 99.82% | 8 yr | 8 yr | −0.18 | minor |
| `outstanding_loan_total_rs` | **70.24%** | **12.43%** | 200,000 Rs | 575,000 Rs | **−0.34** | **MATERIAL** |
| `outstanding_loan_interest_total_rs` | **68.92%** | **10.40%** | 1,750 Rs | 6,100 Rs | **−0.28** | **MATERIAL** |
| `loans_source_count` | **70.25%** | **12.43%** | 1 | 1 | **−0.26** | **MATERIAL** |
| `opex_total_rs` | 81.03% | 99.28% | 120 Rs | 3,620 Rs | −0.12 | minor |
| `fixed_assets_owned_market_value_rs` | **63.68%** | **99.64%** | 1,700 Rs | 123,700 Rs | **−0.56** | **MATERIAL** |

### 2.2 Categorical / binary features

Both cohorts have 100% coverage on `loans_collateral_free_or_subsidized_any`, `b2i211` (banking arrangement), and `b2i220` (exporter). Full distributions in `fi_heterogeneity_categorical.csv`. Headline:

- **b2i211 (banking arrangement):** SHG and NIC-K-only distributions differ (SHGs overwhelmingly hold accounts in the establishment's name — SHG is the "establishment"). NIC-K-only includes individual moneylenders with accounts in owner's name.
- **`loans_collateral_free_or_subsidized_any`:** mostly NA (parent b11c3 item 1120 is only asked of borrowing-active establishments). Among those answering, SHG show much higher collateral-free share than NIC-K-only.

### 2.3 Key asymmetry

- **Loan features (outstanding, interest, source count, collateral-free)** cover **70%** of SHGs but only **~12%** of NIC-K-only. These features describe the SHG business model (credit intermediation).
- **Fixed-assets owned** covers **99.6%** of NIC-K-only but only **64%** of SHGs. Non-SHG NIC-K entities (chit funds, moneylenders, auxiliary financial services) are **asset-based**; SHGs mostly aren't.
- Operating expenses: NIC-K-only almost universally has observable opex; SHG at 81%.

Interpretation: **the two subcohorts are structurally different businesses within the same industry section.** SHGs are membership-based micro-credit groups; NIC-K-only entities are asset-based conventional financial-service operators.

## 3. Complete-case impact on the FI cohort

Four scenarios evaluated against the FI cohort and its two subcohorts:

| Scenario | FI cohort complete-case | SHG complete-case | NIC-K-only complete-case |
|---|---:|---:|---:|
| **Full 10 FI features** (as proposed) | 9,322 (36.0%) | 9,070 (39.2%) | **252 (9.1%)** |
| Exclude loan features (6-feature: receipts + tenure + banking + exporter + opex + fixed-owned) | 16,389 (63.3%) | 13,662 (59.0%) | **2,727 (98.8%)** |
| Minimal 4-feature (receipts + tenure + banking + exporter) | 25,849 (99.8%) | 23,094 (99.8%) | 2,755 (99.8%) |
| Loan features only (outstanding + interest + source count + CF) | 16,181 (62.5%) | 15,928 (68.8%) | **253 (9.2%)** |

### Critical finding

**Requiring all 10 FI features as a complete-case rule would exclude 91% of NIC-K-only establishments** (252 of 2,760 retained). This is the mirror image of the CORE_6 problem on the main population: the proposed FI feature set systematically favours one subcohort over the other within the cohort it was designed to represent.

## 4. Single-model vs separate-model decision

### Option A — Single FI model with all 10 features (complete-case)

- Eligible: 9,322 rows (36% of FI cohort).
- **Rejected:** retains only 9% of NIC-K-only. The resulting clusters would essentially re-describe the SHG subcohort with 9% of NIC-K-only mixed in. Defeats the purpose of a unified FI specialist.

### Option B — Single FI model with the minimal 4-feature set

- Features: receipts (log1p), tenure (sqrt), b2i211 banking one-hot, b2i220 exporter.
- Eligible: 25,849 rows (99.8% of FI cohort; 99.8% of both subcohorts).
- **Acceptable:** balanced inclusion, no systematic exclusion of either subcohort.
- Limitation: **thin feature set** — only 4 inputs — may not distinguish deep business-model structure. Expect clusters driven by scale (receipts) and tenure only.

### Option C — Single FI model with NaN-tolerant distance (Gower / HDBSCAN on sample)

- Keeps all 10 FI features; NaN handled by the distance (per `stage5_missingness_strategy.md`).
- Eligible: 25,897 (full FI cohort).
- Feasibility: sample-based only (full 25,897 × 25,897 Gower matrix ≈ 2.5 GB float32 — feasible on this host).
- **Acceptable:** preserves everyone; does not require a sub-feature pivot. A 20k stratified sample on sector (Division 64 vs 66) is the practical path.

### Option D — Separate SHG and NIC-K-only clustering runs

- **SHG run:** 10-feature set (loans-heavy). Expected complete-case cohort ≈ 9,070 SHGs. Captures the credit-intermediation model.
- **NIC-K-only run:** different feature set emphasising fixed-assets (99.6%), opex (99.3%), receipts, tenure, banking arrangement. Essentially the "conventional financial-service" model.
- Eligible: both subcohorts covered with their natural feature sets.
- **Acceptable:** matches the structural heterogeneity. Trade-off: two cluster assignments to compare; no single "FI cluster" label.

### Recommendation

- **Primary path:** **Option B (single FI model, 4-feature minimal set)** as the default primary FI clustering, for broadest coverage.
- **Sensitivity check:** **Option C (NaN-tolerant Gower on a 20k sample)** to verify whether a richer feature set confirms the Option B clusters or reveals finer structure.
- **If Option B and Option C disagree substantially:** fall back to **Option D (separate runs)** — the heterogeneity is strong enough to warrant separate models.

Each option is a Stage 5 decision; **no model is fitted here.**

## 5. Why `is_shg` and `nic_division` are NOT clustering inputs by default

Per the authorization:
- `is_shg` encodes exactly the SHG/NIC-K-only distinction documented above. Including it as a clustering input would turn the clustering into "sort by SHG-status plus other features" — the SHG/NIC-K-only distinction would dominate the distance.
- `nic_division` (64 vs 66) has 93%/7% imbalance — using it as a clustering input would single out the small Division-66 cohort as its own cluster regardless of other features.

**Use these variables ONLY for post-clustering stratified evaluation** (e.g., "does cluster FI_2 differ in SHG share vs cluster FI_3?") and to spot-check whether clusters reflect genuine business-model differences rather than mechanical sector tags.

## 6. Loan-coverage caveat (approximately 70%)

The 70% loan-feature coverage on SHGs is itself informative. The 30% of SHGs without observed loan features probably include:
- SHGs with zero outstanding loans at the reference date (not yet disbursed, fully repaid, or saving-only SHGs). Rule 7 absolute: these should NOT be zero-filled.
- Data-entry omissions.
- Reference-period skip logic (loan items only asked when at least one source is active).

**Decision:** keep the loan features in the FI matrix as ORIGINAL NaN per Rule 7, regardless of whether Option B, C, or D is chosen. Imputing zeros would conflate the "zero outstanding loan" subgroup with the "unanswered" subgroup — exactly the semantic mix Rule 7 forbids.

## 7. Verdict on the proposed 10 FI features

| Feature | Semantic suitability for FI | Coverage SHG | Coverage NIC-K-only | Verdict |
|---|---|---:|---:|---|
| receipts | universal scale proxy | 100% | 100% | **KEEP** |
| tenure | group / entity age | 99.8% | 99.8% | **KEEP** |
| banking arrangement | SHG-identifying signal | 100% | 100% | **KEEP** |
| exporter | likely near-constant on FI | 100% | 100% | KEEP (cheap, low signal) |
| opex | admin cost | 81% | 99% | KEEP |
| fixed-assets owned | distinguishes NIC-K-only | 64% | **99.6%** | KEEP |
| outstanding loans | SHG-characteristic | 70% | 12% | KEEP; subcohort-skewed |
| loan interest | correlate of outstanding | 69% | 10% | KEEP; subcohort-skewed |
| loan source count | SHG-characteristic | 70% | 12% | KEEP |
| collateral-free boolean | SHG-characteristic | 100% (as boolean) | 100% | KEEP |

**Conclusion on the proposed feature set:** the 10 features are semantically appropriate for the FI cohort IF the feature set is used **selectively** per Options B/C/D. Using all 10 as a mandatory complete-case rule (Option A) creates a systematic exclusion of the NIC-K-only subcohort.

## 8. Guardrails

- No matrix built. No clustering fitted.
- Canonical master SHA unchanged: `6730bb63a11807a0...`
- All approved outputs unchanged.
- `is_shg` and `nic_division` retained as stratification variables, not clustering inputs.
- No imputation of loan features.
- All operations on D:.
