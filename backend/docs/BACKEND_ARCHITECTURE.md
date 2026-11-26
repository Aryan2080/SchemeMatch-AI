# SchemeMatch — Backend Architecture & Database Specification
**Member 2 Technical Documentation — Backend Layer**

---

## 1. Architectural Overview
SchemeMatch Backend is built with **FastAPI** (Python 3.11+ / 3.13), **SQLAlchemy 2.0**, and **Pydantic v2**. 
It maintains a normalized relational database supporting both PostgreSQL for production deployments and SQLite for instant local execution without external service dependencies.

```
┌────────────────────────────────────────────────────────────────────────┐
│                        React 18 TypeScript Frontend                   │
└───────────────────────────────────┬────────────────────────────────────┘
                                    │ HTTP / REST API (Bearer JWT)
┌───────────────────────────────────▼────────────────────────────────────┐
│                       FastAPI Application Gateway                      │
├───────────────────────────────────┬────────────────────────────────────┤
│ ├── /api/auth                     │ User registration, login, JWT      │
│ ├── /api/profiles                 │ Establishments, applicants, profile│
│ ├── /api/schemes                  │ Scheme catalogue, sources, rules   │
│ ├── /api/eligibility              │ 3-state evaluation & recommendation│
│ ├── /api/integration              │ Member 1 ASUSE contract ingestion  │
│ └── /api/admin                    │ Rules sandbox & administrative ops │
├───────────────────────────────────┴────────────────────────────────────┤
│                     Deterministic Rule Engine Service                  │
│  - Operator Dispatch (EQ, GT, GTE, LTE, BETWEEN, IN, IS_TRUE)          │
│  - Three-State Resolution (ELIGIBLE, INELIGIBLE, NEEDS_VERIFICATION)  │
│  - Criterion-by-Criterion Citation & Explanation Generator             │
├────────────────────────────────────────────────────────────────────────┤
│                      SQLAlchemy 2.0 ORM & Models                       │
│  users, establishments, applicants, enterprise_profile_versions,       │
│  schemes, scheme_versions, scheme_sources, scheme_document_requirements│
│  eligibility_rules, eligibility_evaluations, condition_results, audit  │
└───────────────────────────────────┬────────────────────────────────────┘
                                    │
                    ┌───────────────┴───────────────┐
                    ▼                               ▼
       PostgreSQL (Production)            SQLite (Local Zero-Config)
```

---

## 2. Normalized Database Entity Model

### 2.1 Core Relational Tables
1. **`users`**:
   - `id`, `email`, `hashed_password`, `full_name`, `role` (`APPLICANT`, `ADMIN`), `is_active`, `created_at`.
2. **`establishments`**:
   - `id`, `owner_id` (FK `users.id`), `enterprise_name`, `state_code`, `district`, `location_type` (`RURAL`, `URBAN`), `is_ner_or_hilly`, `is_aspirational_district`, `udyam_registered`, `udyam_registration_number`, `gst_registered`, `pan_available`, `bank_account_linked`, `current_profile_version_id`.
3. **`applicants`**:
   - `id`, `establishment_id` (FK `establishments.id`), `full_name`, `age`, `gender`, `social_category` (`GENERAL`, `OBC`, `SC`, `ST`), `is_minority`, `is_differently_abled`, `is_ex_serviceman`, `education_level`, `has_prior_default`, `has_prior_govt_subsidy`.
4. **`enterprise_profile_versions`**:
   - `id`, `establishment_id`, `version_number`, `enterprise_stage` (`PROPOSED`, `EXISTING`), `is_new_enterprise`, `broad_sector` (`MANUFACTURING`, `SERVICES`, `TRADING`), `nic_section`, `nic_2digit`, `activity_description`.
   - **CORE6**: `receipts_component_sum_rs`, `employment_total_headcount`, `tenure_under_current_owner_at_location`, `opex_total_rs`, `gross_value_added_market_rs`, `fixed_assets_owned_market_value_rs`.
   - **Categoricals**: `ownership_form`, `b2i227`, `b2i222`, `b2i223`.
   - **Financials**: `annual_turnover_rs`, `plant_machinery_investment_rs`, `project_cost_rs`, `promoter_contribution_rs`, `term_loan_requested_rs`, `working_capital_requested_rs`.
   - **Cluster Metadata**: `cluster_id`, `cluster_name`, `cluster_description`, `cluster_confidence`.
5. **`schemes`**:
   - `id`, `scheme_code`, `official_scheme_name`, `short_description`, `ministry_department`, `implementing_agency`, `scheme_level`, `state_code`, `target_beneficiary`, `scheme_category`, `benefit_description`, `benefit_minimum`, `benefit_maximum`, `subsidy_percentage`, `application_process`, `application_url`, `official_information_url`, `scheme_status`.
6. **`scheme_versions`**:
   - `id`, `scheme_id` (FK `schemes.id`), `version_string`, `is_active`, `effective_date`, `expiry_date`, `changelog`.
7. **`scheme_sources`**:
   - `id`, `scheme_id`, `source_title`, `source_url`, `guideline_clause_reference`, `publication_date`, `verified_by`, `source_notes`.
8. **`scheme_document_requirements`**:
   - `id`, `scheme_id`, `document_name`, `is_mandatory`, `issuing_authority`, `description`.
9. **`eligibility_rules`**:
   - `id`, `scheme_version_id` (FK `scheme_versions.id`), `rule_code`, `rule_name`, `rule_category`, `field_path`, `operator`, `target_value` (JSON), `is_mandatory`, `official_source_citation`, `rule_description`, `failure_message`, `pass_message`, `unknown_message`, `is_active`.
10. **`eligibility_evaluations`**:
    - `id`, `establishment_id`, `scheme_id`, `user_id`, `scheme_version_evaluated`, `status` (`ELIGIBLE`, `INELIGIBLE`, `NEEDS_VERIFICATION`), `summary_explanation`, `total_conditions_evaluated`, `passed_conditions_count`, `failed_conditions_count`, `unknown_conditions_count`, `missing_fields_checklist` (JSON), `missing_documents_checklist` (JSON), `context_cluster_id`, `context_cluster_name`, `evaluated_at`.
11. **`condition_results`**:
    - `id`, `evaluation_id` (FK `eligibility_evaluations.id`), `rule_id`, `rule_code`, `rule_name`, `rule_category`, `is_mandatory`, `outcome` (`PASS`, `FAIL`, `UNKNOWN`), `actual_value` (JSON), `required_condition`, `explanation`, `official_source_citation`.
12. **`audit_logs`**:
    - `id`, `user_id`, `action`, `resource_type`, `resource_id`, `details` (JSON), `ip_address`, `timestamp`.

---

## 3. Security, Authentication & DPDP Compliance
- **Authentication**: Native bcrypt password hashing (72-byte safe truncation) with JWT Bearer access tokens signed via HMAC-SHA256.
- **Authorization**: Role-Based Access Control (`APPLICANT` vs `ADMIN`). Only administrators can publish/suspend schemes or modify rules.
- **Data Privacy (DPDP Rules 2025)**: Evaluates profiles strictly on authorized establishment and applicant records; no inference of sensitive personal attributes; clear consent and audit logging on data changes.
