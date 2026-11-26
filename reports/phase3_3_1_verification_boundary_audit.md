# SchemeMatch — Phase 3.3.1: Applicant vs. Verifier Authorization Audit Report

**Date**: 2026-11-25  
**Scope**: End-to-end authorization & data-flow audit of applicant-facing KYC controls vs. verifier-controlled evidence flags in `D:\Unsupervised\backend\`.

---

## 1. Executive Audit Findings

### 1.1 Vulnerabilities Identified in Phase 3.3 Implementation
1. **Unauthenticated Demo Fallback Escalated to `ADMIN` (`app/api/deps.py`)**:
   - `get_current_user` fell back to `db.query(User).filter(User.is_active == True).first()` when no `Authorization: Bearer` token was provided. Because user `id=1` (`admin@schemematch.gov.in`) has `UserRole.ADMIN`, unauthenticated requests were treated as `ADMIN`.
2. **Applicant Endpoints Accepted Verifier-Controlled Flags (`app/api/profiles.py`, `app/schemas/profile.py`)**:
   - `PUT /api/profiles/{id}/applicant` and `PUT /api/profiles/by-key/{key}/applicant` accepted `caste_certificate_verified` and `verification_records` without role checks.
   - `PATCH /api/profiles/{id}/active-profile` accepted `sc_st_ownership_evidence_verified`, `sclcss_mixed_activity_undertaking_verified`, and `pmegp_activity_evidence_verified` without role checks.
3. **Frontend Rendered Editable Verification Controls (`EligibilityEvaluationPage.tsx`)**:
   - The applicant KYC form exposed editable controls for `caste_certificate_verified`, `sc_st_ownership_evidence_verified`, `sclcss_mixed_activity_undertaking_verified`, and `pmegp_activity_evidence_verified` and included them in applicant submissions.

---

## 2. Actual Frontend-to-Database Data Flow

```text
React Form (EligibilityEvaluationPage.tsx)
  └─ Strips verifier flags; sends ONLY declarations
       │
       ├──► PUT /api/profiles/{id}/applicant (ApplicantUpdate)
       │      └─ Role check: APPLICANT blocked (403) if verifier fields present
       │
       ├──► PATCH /api/profiles/{id}/active-profile (EnterpriseProfileKYCUpdate)
       │      └─ Role check: APPLICANT blocked (403) if verifier fields present
       │
       └──► POST /api/profiles/{id}/verify-evidence (VerifierEvidenceUpdate)
              └─ Strict JWT required (get_current_verifier_user: ADMIN or ANALYST only)
                   │
                   ▼
             SQLAlchemy (Applicant / EnterpriseProfileVersion)
                   │
                   ▼
             EligibilityEvaluationService -> DeterministicRuleEvaluator
```

---

## 3. Field-by-Field Authorization Matrix

| Field | Model | Classification | Applicant Writable? | Verifier Writable? | Rule Engine Impact |
| :--- | :--- | :--- | :---: | :---: | :--- |
| `caste_certificate_verified` | `Applicant` | **Verifier-Controlled Status** | **No (403)** | **Yes (JWT ADMIN/ANALYST)** | Gates SC/ST/OBC affirmative benefits; if `False`/`None` $\rightarrow$ `NEEDS_VERIFICATION`. |
| `verification_records` | `Applicant` | **Verifier-Controlled Audit Log** | **No (403)** | **Yes (System/Verifier)** | Records verifier email, role, UTC timestamp, and notes. |
| `sc_st_ownership_evidence_verified` | `EnterpriseProfileVersion` | **Verifier-Controlled Status** | **No (403)** | **Yes (JWT ADMIN/ANALYST)** | Required `True` for non-individual `SCLCSS_NON_INDIVIDUAL_51_PCT_SC_ST`. |
| `sclcss_mixed_activity_undertaking_verified` | `EnterpriseProfileVersion` | **Verifier-Controlled Status** | **No (403)** | **Yes (JWT ADMIN/ANALYST)** | Required `True` for mixed-activity `SCLCSS_SECTOR`. |
| `pmegp_activity_evidence_verified` | `EnterpriseProfileVersion` | **Verifier-Controlled Status** | **No (403)** | **Yes (JWT ADMIN/ANALYST)** | Required `True` for `PMEGP_NEGATIVE_LIST` & retail exceptions. |
| `turnover_verified` | `EnterpriseProfileVersion` | **Verifier-Controlled Status** | **No (403)** | **Yes (JWT ADMIN/ANALYST)** | Distinguishes audited turnover from survey receipts. |
| `has_repaid_prior_tarun_loan` | `Applicant` | **Applicant Declaration** | Yes | — | `None` $\rightarrow$ `NEEDS_VERIFICATION`; **note limitation**: bank No-Dues proof is not yet separately flagged. |
| `dpiit_recognized`, `dpiit_recognition_number` | `EnterpriseProfileVersion` | **Applicant Declaration & Reference** | Yes | — | External DPIIT certificate verification remains manual/procedural. |
| `is_new_machinery_for_sclcss` | `EnterpriseProfileVersion` | **Applicant Declaration** | Yes | — | `None` $\rightarrow$ `NEEDS_VERIFICATION`; OEM invoice verification remains procedural. |
| `pmegp_qualifying_region_exception` | `EnterpriseProfileVersion` | **Applicant Declaration** | Yes | — | Cannot pass `PMEGP_SECTOR_ELIGIBILITY` without `pmegp_activity_evidence_verified == True`. |

---

## 4. Changes Made

1. **`backend/backend/app/api/deps.py`**:
   - Restricted unauthenticated `get_current_user` fallback strictly to `UserRole.APPLICANT` (`demo@schemematch.gov.in`), never `ADMIN`.
   - Added `get_current_verifier_user` requiring a **valid signed JWT token** with `UserRole.ADMIN` or `UserRole.ANALYST` (`401` if unauthenticated, `403` if `APPLICANT`).
2. **`backend/backend/app/schemas/profile.py` & `backend/backend/app/api/profiles.py`**:
   - Added `VerifierEvidenceUpdate` schema and `POST /api/profiles/{establishment_id}/verify-evidence` protected by `get_current_verifier_user`.
   - Enforced `HTTP 403 Forbidden` on `PUT /applicant` and `PATCH /active-profile` whenever a non-verifier (`APPLICANT`) attempts to include any verifier-controlled field.
3. **`backend/frontend/src/pages/EligibilityEvaluationPage.tsx`**:
   - Stripped verifier-controlled fields from applicant KYC payloads and replaced editable verification controls with read-only status badges (`Verified by Authority` / `Pending Verifier Review (Read-Only)`).
4. **`backend/backend/tests/test_phase3_3_1_authorization.py`**:
   - Added end-to-end authorization regression tests covering applicant declarations (`200`), applicant self-verification attempts (`403`), overwrite attempts (`403`), unauthenticated `/verify-evidence` (`401`), applicant `/verify-evidence` (`403`), and authorized `ANALYST` JWT verification (`200`) with provenance logging.

---

## 5. Verification & Test Results

- **Backend Test Suite** (`OPENBLAS_NUM_THREADS=1`, `OMP_NUM_THREADS=1`):
  ```powershell
  python -m pytest D:\Unsupervised\backend\backend\tests -W ignore
  ============================= 64 passed in 11.35s =============================
  ```
  - Exit Code: `0` (all 10 test files, including `test_phase3_3_1_authorization.py`).
- **Frontend TypeScript Check & Vite Production Build**:
  - `npx tsc --noEmit`: Exit Code `0`.
  - `$env:NODE_OPTIONS="--max-old-space-size=256 --max-semi-space-size=16"; npx vite build`: Exit Code `0`, built in `5.65s`.
- **Database Preservation**: All existing `schemematch.db` records and verification states were preserved untouched.

---

## 6. Remaining Limitations & Auth Scope

- **Demo Portal Fallback**: For browser usability without a login UI, unauthenticated requests to applicant-scoped endpoints fall back to `UserRole.APPLICANT` (`demo@schemematch.gov.in`). Verifier endpoints (`POST /verify-evidence`) strictly reject unauthenticated callers (`401`).
- **MUDRA Tarun Plus & SISFS Documentary Proof**: `has_repaid_prior_tarun_loan`, `dpiit_recognition_number`, and `is_new_machinery_for_sclcss` are currently applicant declarations/references without separate verifier-controlled boolean flags; bank No-Dues, DPIIT portal, and OEM invoice checks remain manual/procedural.
- **No Verifier Dashboard UI**: Authorized verifiers authenticate via `/api/auth/login` and invoke `/api/profiles/{id}/verify-evidence` via API; a dedicated verifier login/review UI is not part of this phase.
