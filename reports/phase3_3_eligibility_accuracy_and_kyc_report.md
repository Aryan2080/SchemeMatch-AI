# SchemeMatch — Phase 3.3: Eligibility Accuracy & User-Facing KYC Completion Report

**Date**: 2026-11-25  
**Scope**: Focused statutory accuracy corrections and user-facing KYC workflow integration in Member 2's FastAPI + React/Vite application (`D:\Unsupervised\backend\`).

---

## 1. Initial Issues Found

1. **SCLCSS Mixed-Activity & Ownership Inference**:
   - `TRADING` was treated as categorically ineligible without handling mixed Manufacturing/Service + Trading enterprises where Manufacturing or Services is the major activity with an undertaking.
   - `SCLCSS_NON_INDIVIDUAL_51_PCT_SC_ST` shared `sc_st_woman_shareholding_pct` with Stand-Up India, risking conflation of Woman-General ownership with SC/ST ownership.
2. **PMEGP Negative-List Boolean Only**:
   - `is_pmegp_negative_list_activity` was a single Boolean that could not distinguish prohibited negative-list activities from permitted regional (`NER`, `LWE_DISTRICT`, `ANDAMAN_NICOBAR`), product (`Khadi/Village Industry/PMEGP/SFURTI`), or facility-backed retail outlets.
3. **Frontend KYC Form Coverage**:
   - `EligibilityEvaluationPage.tsx` only exposed Phase 3 core applicant fields and could not submit MUDRA Tarun Plus, SCLCSS, PMEGP, or SISFS statutory attributes.
4. **SISFS Statutory vs. Incubator Selection Separation**:
   - `STARTUP_INDIA_SEED` did not explicitly separate statutory eligibility (`PASS`/`FAIL`/`NEEDS_VERIFICATION`) from the separate 7-dimension incubator selection assessment (`NOT_ASSESSED`).

---

## 2. Official Source References & Rules Used

- **SCLCSS**: Ministry of MSME, *Special Credit Linked Capital Subsidy Scheme Guidelines* (`https://sclcss.msme.gov.in/Manual/Guidelines.pdf`, Chapter I — Trading Activities & Non-Individual 51% SC/ST Ownership).
- **PMEGP**: KVIC *Revised PMEGP Scheme Guidelines* (`Revised_PMEGP_Scheme_Guidelines_07122023_compressed.pdf`) & Official PMEGP Terms (`https://ia-pmegp.msme.gov.in/Home/TermsAndConditions`).
- **MUDRA Tarun Plus**: DFS / PMMY Tarun Plus Operational Guidelines (Oct 2024).
- **SISFS**: DPIIT *Startup India Seed Fund Scheme Guidelines*, FAQ (`https://seedfund.startupindia.gov.in/faq`), and Eligibility (`https://seedfund.startupindia.gov.in/about`).

---

## 3. Files Changed

- **Backend Models & Schemas**:
  - `backend/backend/app/models/profile.py` — Added 12 additive nullable columns on `EnterpriseProfileVersion` for SCLCSS mixed-activity, dedicated SC/ST ownership, and structured PMEGP activity/exception handling.
  - `backend/backend/app/schemas/profile.py` — Added `EnterpriseProfileKYCUpdate` partial-update schema with Pydantic bounds validation (`ge=0`, `le=100`).
  - `backend/backend/app/schemas/evaluation.py` & `backend/backend/app/rules/types.py` — Added `statutory_eligibility`, `incubator_assessment_status`, and `incubator_assessment_dimensions`.
- **Backend API, Service & Rule Engine**:
  - `backend/backend/app/api/profiles.py` — Added `PATCH /api/profiles/{establishment_id}/active-profile` for partial KYC updates preserving existing ASUSE/ML fields and triggering deterministic re-evaluation.
  - `backend/backend/app/services/eligibility_service.py` — Exposed all Phase 3.3 fields in `build_unified_context` and populated SISFS assessment metadata in `get_recommendations`.
  - `backend/backend/app/rules/engine.py` — Implemented `SCLCSS_NON_INDIVIDUAL_51_PCT_SC_ST` (dedicated SC/ST fields), `SCLCSS_SECTOR` (Cases A–D), `PMEGP_SECTOR_ELIGIBILITY` (retail exceptions), `PMEGP_NEGATIVE_LIST`, `PMEGP_PROJECT_COST_CEILING` / `PMEGP_CONDITIONAL_EDUCATION` (₹20L/₹5L business caps), and SISFS summary separation.
  - `backend/backend/app/seed/rules_data.py` — Updated `PMEGP` and `SCLCSS_SC_ST` rule definitions.
- **Frontend**:
  - `backend/frontend/src/types/index.ts` — Added `EnterpriseProfileKYC` and SISFS assessment fields.
  - `backend/frontend/src/services/api.ts` — Added `getActiveProfile`, `patchActiveProfileKYC`, and structured HTTP/422 error propagation.
  - `backend/frontend/src/pages/EligibilityEvaluationPage.tsx` — Added scheme-tabbed KYC workflow (Core, MUDRA Tarun Plus, SCLCSS, PMEGP, SISFS) with tri-state explicit `Unverified` controls, conditional inputs, error banners, and SISFS separation notice.
- **Tests**:
  - `backend/backend/tests/test_phase3_1_statutory_rules.py` (updated PMEGP test context for `pmegp_activity_evidence_verified`)
  - `backend/backend/tests/test_phase3_2_gaps.py` (updated PMEGP test contexts for `pmegp_activity_evidence_verified`)
  - `backend/backend/tests/test_phase3_3_accuracy_and_kyc.py` (added 5 focused Phase 3.3 test suites)

---

## 4. Database Migration Details

Additive, non-destructive `ALTER TABLE enterprise_profile_versions ADD COLUMN ...` migration executed against `backend/backend/schemematch.db`:
- Added: `sclcss_major_activity`, `sclcss_mixed_activity_undertaking_verified`, `sc_st_shareholding_pct`, `sc_st_controlling_stake`, `sc_st_ownership_evidence_verified`, `pmegp_activity_category`, `pmegp_proposed_activity_detail`, `pmegp_is_retail_outlet`, `pmegp_qualifying_region_exception`, `pmegp_sells_kvic_sfurti_products`, `pmegp_backed_by_mfg_service`, `pmegp_activity_evidence_verified`.
- **Record Preservation Verified**: `establishments=15->15`, `applicants=5->5`, `profiles=15->15`. No existing evidence or records were overwritten or auto-verified.

---

## 5. SCLCSS Rule Behaviour & Test Cases

- **Case A (`MANUFACTURING` only)** & **Case B (`SERVICES` only)**: Proceed through remaining SCLCSS checks.
- **Case C (`TRADING` only)**: Returns `INELIGIBLE` (`NOT_ELIGIBLE`).
- **Case D (`MIXED` / `sclcss_major_activity` present)**:
  - `TRADING` as major activity $\rightarrow$ `INELIGIBLE`.
  - `MANUFACTURING`/`SERVICES` as major activity with `sclcss_mixed_activity_undertaking_verified == True` $\rightarrow$ `PASS`.
  - Missing major activity or unverified undertaking $\rightarrow$ `NEEDS_VERIFICATION`.
- **Dedicated SC/ST Ownership**: Uses `sc_st_shareholding_pct`, `sc_st_controlling_stake`, and `sc_st_ownership_evidence_verified` only; Woman-General ownership (`sc_st_woman_shareholding_pct`) is never accepted for SCLCSS.

---

## 6. PMEGP Activity & Exception Behaviour & Test Cases

- `PROHIBITED_NEGATIVE_LIST` (or legacy `is_pmegp_negative_list_activity=True`) $\rightarrow$ `INELIGIBLE`.
- Unclassified or unverified activity (`pmegp_activity_evidence_verified != True`) $\rightarrow$ `NEEDS_VERIFICATION`.
- Retail/trading outlets (`TRADING`, `RETAIL_TRADING`, or `pmegp_is_retail_outlet=True`):
  - Qualify **only** under verified `NER`, `LWE_DISTRICT`, `ANDAMAN_NICOBAR`, `pmegp_sells_kvic_sfurti_products`, or `pmegp_backed_by_mfg_service`, subject to the **₹20 Lakh** project-cost ceiling and **₹5 Lakh** VIII-pass education threshold.
  - Without any qualifying exception $\rightarrow$ `INELIGIBLE`.

---

## 7. Frontend KYC Fields & API Integration

- Connected to `GET /api/profiles/{id}/applicant`, `PUT /api/profiles/{id}/applicant`, `GET /api/profiles/{id}/active-profile`, `PATCH /api/profiles/{id}/active-profile`, and `GET /api/eligibility/recommendations/{id}`.
- All nullable Booleans use explicit `Unverified / Unknown` options; partial `PATCH` preserves ASUSE CORE6 and ML cluster metadata.

---

## 8. SISFS Statutory-vs-Assessment Separation

- `STARTUP_INDIA_SEED` outputs `statutory_eligibility` (`PASS` / `FAIL` / `NEEDS_VERIFICATION`), `incubator_assessment_status="NOT_ASSESSED"`, and the 7 official incubator evaluation dimensions.
- When all 5 statutory checks pass, `summary_explanation` explicitly states: *"Meets the recorded statutory checks; incubator evaluation and selection remain separate."*

---

## 9. Backend Test Results

```powershell
$env:PYTHONPATH = "D:\Unsupervised\backend;D:\Unsupervised\backend\backend;D:\Unsupervised;D:\Unsupervised\backend\backend\.venv\Lib\site-packages"
& "C:\Program Files\Python313\python.exe" -m pytest D:\Unsupervised\backend\backend\tests
```
- **Exit Code**: `0`
- **Result**: **`63 passed, 228 warnings in 6.85s`** across all 9 backend test files.

---

## 10. Frontend Build & ML Regression Results

- **TypeScript Check** (`npx tsc --noEmit` in `d:\Unsupervised\backend\frontend`): **Exit Code `0`** (0 errors).
- **Vite Production Build** (`npx vite build` in `d:\Unsupervised\backend\frontend`): **Exit Code `0`**, built `dist/assets/index-ClVDT6g6.js` in `5.95s`. (Note: running `tsc && vite build` concurrently with parallel `pytest` processes hit a Windows Node heap allocation failure earlier; running `tsc --noEmit` and `vite build` sequentially succeeded cleanly.)
- **ML Semantic Tests**:
  ```powershell
  & "C:\Program Files\Python313\python.exe" -m pytest tests/test_stage4b_phase1_semantics.py tests/test_stage4b_categorical_audit.py
  ```
  **Exit Code `0`**, **`9 passed in 0.54s`**.

---

## 11. Implementation Status & Limitations Matrix

| Item | Classification | Notes |
| :--- | :--- | :--- |
| SCLCSS mixed-activity & dedicated SC/ST ownership rules | **Implemented and tested** | Covered by `test_phase3_3_accuracy_and_kyc.py`. |
| PMEGP structured activity, negative-list & retail exceptions | **Implemented and tested** | Covered by `test_phase3_3_accuracy_and_kyc.py` & `test_phase3_2_gaps.py`. |
| Frontend scheme-grouped KYC workflow & partial PATCH API | **Implemented and tested** | API partial PATCH tested; frontend compiled cleanly (`tsc` + `vite build`). |
| SISFS statutory vs. incubator assessment separation | **Implemented and tested** | `NOT_ASSESSED` + 7 dimensions surfaced in API & UI. |
| Documentary proof verification (Caste cert, DPR, Undertaking, DPIIT cert) | **Requires manual applicant evidence** | System tracks verification flags and outputs `NEEDS_VERIFICATION` until verified. |
| Interactive Incubator Selection Scoring / ISMC Workflow | **Not implemented** | Intentionally excluded to avoid inventing subjective scores or approval predictions. |
| Live Browser E2E Interaction Test | **Not implemented** | Verified via TypeScript/Vite build and backend FastAPI `TestClient` API tests. |

---

## 12. ML & P2-PILOT Preservation Confirmation

- No ML clustering algorithms, datasets, models, ML-to-backend ingestion contracts, or frozen `P2-PILOT` configurations, sample anchors, seeds, approvals, or artifacts were modified or executed.
