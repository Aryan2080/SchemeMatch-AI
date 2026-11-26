# SchemeMatch — Phase 3.3.2: Final Ownership & Verifier Authorization Check

**Date**: 2026-11-25  
**Scope**: Final security verification of applicant establishment ownership, verifier JWT enforcement, and verification provenance across `D:\Unsupervised\backend\`.

---

## 1. Ownership & IDOR Audit Findings and Fixes

Inspecting `app/api/profiles.py` and `app/api/eligibility.py` uncovered four missing establishment ownership checks where knowing an `establishment_id` (or `evaluation_id`) previously allowed any authenticated `APPLICANT` to read another applicant's records:
1. `GET /api/profiles/{establishment_id}/active-profile` — Added ownership check (`ADMIN`, `ANALYST`, or `est.owner_id == current_user.id`; otherwise `403`).
2. `GET /api/profiles/{establishment_id}/history` — Added ownership check (`403` for non-owners).
3. `GET /api/eligibility/recommendations/{establishment_id}` — Added ownership check (`403` for non-owners).
4. `GET /api/eligibility/criterion-results/{evaluation_id}` & `GET /api/eligibility/history/{establishment_id}` — Added ownership check (`403` for non-owners).

---

## 2. Endpoint Authorization Matrix

| Endpoint | No JWT | `APPLICANT` (Owner) | `APPLICANT` (Non-Owner) | `ANALYST` (JWT) | `ADMIN` (JWT) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `GET /api/profiles/{id}/applicant` | Demo Applicant (`id=2`)* | `200` | `403` | `200` | `200` |
| `PUT /api/profiles/{id}/applicant` | Demo Applicant (`id=2`)* | `200` (declarations only; `403` on verifier fields) | `403` | `403` | `200` |
| `GET /api/profiles/{id}/active-profile` | Demo Applicant (`id=2`)* | `200` | `403` | `200` | `200` |
| `PATCH /api/profiles/{id}/active-profile` | Demo Applicant (`id=2`)* | `200` (declarations only; `403` on verifier fields) | `403` | `403` | `200` |
| `GET /api/profiles/{id}/history` | Demo Applicant (`id=2`)* | `200` | `403` | `200` | `200` |
| `GET /api/eligibility/recommendations/{id}` | Demo Applicant (`id=2`)* | `200` | `403` | `200` | `200` |
| `GET /api/eligibility/criterion-results/{eval_id}` | Demo Applicant (`id=2`)* | `200` | `403` | `200` | `200` |
| `GET /api/eligibility/history/{id}` | Demo Applicant (`id=2`)* | `200` | `403` | `200` | `200` |
| `POST /api/profiles/{id}/verify-evidence` | **`401`** | **`403`** | **`403`** | **`200`** | **`200`** |

*\*Note: For unauthenticated demo portal browsing, `get_current_user` falls back strictly to `UserRole.APPLICANT` (`demo@schemematch.gov.in`, owner of Establishments 1–5), never `ADMIN`. Invalid/expired JWTs on `POST /verify-evidence` return `401`.*

---

## 3. Verification Provenance (`verification_records`)

Updated `POST /api/profiles/{establishment_id}/verify-evidence` in `app/api/profiles.py` to append structured entries to `applicant.verification_records["history"]` capturing:
- `verifier_user_id`
- `verifier_email`
- `verifier_role`
- `establishment_id`
- `field_verified`
- `previous_status`
- `new_status`
- `verified_at` (UTC ISO-8601)
- `verification_notes`

**Immutability Disclosure**: SQLite stores `verification_records` as a mutable JSON column. Append-only provenance and `APPLICANT` write protection (`HTTP 403` on `PUT /applicant` with `verification_records`) are enforced at the FastAPI application layer, not by a database-level append-only trigger or separate WORM audit table.

---

## 4. Test & Build Verification Results

### 4.1 Complete Backend Test Suite
```powershell
$env:OPENBLAS_NUM_THREADS="1"; $env:OMP_NUM_THREADS="1"
$env:PYTHONPATH = "D:\Unsupervised\backend;D:\Unsupervised\backend\backend;D:\Unsupervised;D:\Unsupervised\backend\backend\.venv\Lib\site-packages"
python -m pytest D:\Unsupervised\backend\backend\tests -W ignore
```
- **Exit Code**: `0`
- **Result**: **`66 passed in 8.77s`** across all 11 test files, including `test_phase3_3_2_final_authorization.py` (ownership isolation across all endpoints, invalid/expired/missing JWT checks, `ADMIN`/`ANALYST` access, and provenance history).

### 4.2 Frontend TypeScript & Vite Production Build
```powershell
Set-Location -Path "d:\Unsupervised\backend\frontend"
npx tsc --noEmit
$env:NODE_OPTIONS="--max-old-space-size=256 --max-semi-space-size=16"
npx vite build
```
- `npx tsc --noEmit`: **Exit Code `0`** (0 errors).
- `npx vite build`: **Exit Code `0`**, built `dist/assets/index-Q7sl-y14.js` in `3.78s`.

---

## 5. Remaining Limitations & Recommendation

- **Remaining Limitations**:
  1. `get_current_user` retains a non-privileged `APPLICANT` demo fallback when no JWT is provided (to support the unauthenticated React demo UI). Production deployment should disable this fallback and require a login flow.
  2. `ANALYST` and `ADMIN` verifiers have global read/verify scope across establishments (no district/state-level verifier scoping exists in the current user model).
  3. `verification_records` immutability is application-enforced rather than database-enforced.
- **Recommendation**: All ownership, verifier authorization, statutory rule, and frontend KYC checks pass. **Recommend freezing the eligibility-engine scope** at Phase 3.3.2.
