# Tenure Feature Semantics and Alternatives

**Date (local):** 2026-11-09.
**Status:** **Read-only assessment.** No feature definition changed.

## 1. The two candidate representations

### 1.1 Alternative 1 — current derived tenure (from b2i215)

- **Vol II p.18 item 215:** *"year of initial operation under the current owner at the present location"*.
- **Derivation:** `tenure_under_current_owner_at_location = 2025 − b2i215` where `1900 ≤ b2i215 ≤ 2025`; NaN otherwise (per Stage 2.0 D3).
- **Concept measured:** duration of the current owner's continuous operation of this establishment at this specific location. Resets on ownership change or relocation.
- **Unit:** integer years, 0-113 observed, median 7.
- **Dtype in master:** `double` (Float64), stored as the computed `tenure_under_current_owner_at_location` column.
- **Missingness:** 2,168 NaN (0.30% of L2) — exactly corresponding to invalid/missing b2i215.
- **Phase 2 transformation:** `sqrt` + RobustScaler (per Stage 4 Phase 2).

### 1.2 Alternative 2 — b2i214 categorical band

- **Vol II p.18 item 214:** *"number of years of operation of the establishment (less than one year-1, one to three years-2, more than three years-3, not known-4)"*.
- **Concept measured:** age of the establishment as a business entity, independent of owner identity or location.
- **Encoding:** 4 codes: `1 = <1 year`, `2 = 1-3 years`, `3 = >3 years`, `4 = not known`.
- **Dtype in master:** `int64`, 100% populated.
- **Missingness:** 0 NaN (b2i214 is universally answered).

## 2. Direct cross-tabulation (same 712,651 rows)

Deriving a tenure band from alternative 1 using the same breakpoints (<1 / 1-3 / >3):

| b2i214 (establishment age) | derived band <1y | derived band 1-3y | derived band >3y | NaN (invalid b2i215) |
|---|---:|---:|---:|---:|
| **1 (<1 year)** | 16,880 | 12,085 | 0 | 0 |
| **2 (1-3 years)** | 0 | 111,163 | 0 | 0 |
| **3 (>3 years)** | 0 | 31,117 | 538,102 | 0 |
| **4 (not known)** | 18 | 79 | 1,039 | 2,168 |

### Interpretation

- **Perfect agreement** on 666,145 rows (93.5% of L2): diagonal cells where b2i214 band matches b2i215-derived band.
- **Disagreement 1:** 12,085 rows where b2i214 = 1 (establishment < 1 year) but b2i215-derived tenure is 1-3 years. Interpretable as the respondent assigning "age" to a formal registration event while the owner was operating informally for 1-3 years prior.
- **Disagreement 2:** 31,117 rows where b2i214 = 3 (establishment > 3 years) but b2i215-derived tenure is 1-3 years. Interpretable as **ownership change** or **relocation** of an older establishment within the last 1-3 years.
- **b2i214 = 4 (not known):** 3,304 rows total. 1,136 of these have a valid b2i215 year reported.
- **Divergent rows total:** 12,085 + 31,117 = **43,202 rows (6.07% of L2)** are definitively in different bands between the two representations.

### Conclusion

**b2i214 and b2i215-derived tenure measure DIFFERENT underlying concepts.** They coincide for 93.5% of establishments (the stable owner-location subset) and diverge for 6.1% of establishments where ownership or location has changed.

## 3. Semantic strengths and limitations

### 3.1 Alternative 1 — b2i215-derived tenure

**Strengths:**
- Continuous (years) — captures gradient from 1 year to 113 years.
- Explicit domain constraint (1900-2025) catches obvious data entry errors.
- Aligns with "scheme-matching" intent if schemes target durations like "operators in business for ≥ 5 years".

**Limitations:**
- Resets on ownership change and relocation — a 30-year-old shop that recently changed hands shows low tenure.
- 2,168 rows (0.30%) have NaN from invalid b2i215.
- Does NOT represent the age of the establishment entity.

### 3.2 Alternative 2 — b2i214 categorical

**Strengths:**
- 100% coverage (no NaN).
- Captures establishment age independent of owner.
- Three legitimate categories plus an **explicit "not known" category** (code 4).

**Limitations:**
- Coarse: 4 codes, only 3 meaningful age bands.
- Code 4 ("not known") must NOT be treated as an ordinal position (e.g., highest or lowest) — it is a separate "missing" state.
- Not interchangeable with b2i215-derived tenure (see §2).
- Granularity is insufficient to distinguish a 4-year establishment from a 40-year establishment.

## 4. Coverage improvement for broad cohort

| Representation | Coverage on L2 | % of L2 |
|---|---:|---:|
| b2i215-derived tenure (valid years) | 710,483 | 99.70% |
| b2i214 excluding code 4 (meaningful age) | 709,347 | 99.54% |
| b2i214 all four codes (including "not known") | 712,651 | 100.00% |

- Using b2i214 with code 4 treated as a distinct category gives 100% coverage.
- Using b2i214 while dropping code 4 rows gives 709,347 — a loss of 3,304 rows, slightly WORSE than b2i215's 710,483 valid-year coverage.

**Summary:** b2i214 improves coverage by 2,168 rows (the invalid-b2i215 cohort) ONLY IF code 4 is treated as a distinct category, not as an ordinal maximum.

## 5. Interchangeability risks

| Risk | Impact if the two are used as if interchangeable |
|---|---|
| **Concept conflation** | Clustering on "age" when the intent was "owner tenure" (or vice versa) distorts interpretation. For 43,202 rows the two concepts disagree. |
| **Spurious categorical ordering** | Treating `b2i214` code 4 as "oldest" places 3,304 "unknown-age" establishments at the high-age extreme, which is a fabrication. |
| **Scheme-matching defects** | A scheme targeted at "new entrepreneurs" (short tenure) would wrongly include recent relocators / recent buyers of old establishments if b2i214 is used. |
| **Loss of granularity** | A clustering algorithm distinguishing 1-year and 30-year operators sees these as the same `b2i214 = 3` bucket. |

**Using both simultaneously as inputs is not recommended by default.** They are two different features and should not be fed into the same distance metric without an explicit, domain-reasoned justification.

## 6. Recommendation for broad primary segmentation

**Recommendation: keep b2i215-derived tenure (Alternative 1) as the primary tenure feature for the broad segmentation.**

Reasoning:
- The project's declared scheme-matching objective targets "beneficiary clustering of micro-enterprises" (CLAUDE.md Project Summary). "Tenure under current owner" is the economically informative tenure concept for scheme eligibility (e.g., "small enterprises in operation under current owner for ≥ 3 years"), not the age of the business entity.
- The granularity of continuous years supports finer cluster boundaries than 4 discrete codes.
- The 2,168 NaN rows (0.30%) are a trivial exclusion — the "unknown tenure" cohort can be handled via a separate flag or specialist cohort if needed.
- b2i214 remains available in the master for sensitivity analysis and as a secondary labelling feature.

### Fallback option

If subsequent review determines "establishment age" is the required concept, swap to b2i214 as ordinal {1, 2, 3} with code 4 treated as a distinct NaN-equivalent category in a NaN-tolerant clustering (NOT as an ordinal maximum).

**No change to the current approved feature definitions is proposed at this stage.** This is an assessment only.

## 7. Guardrails

- No modification to `tenure_under_current_owner_at_location` in the master, cleaned profile, or 87-col candidate matrix.
- No modification to the Stage 2.0 D3 decision.
- No change to the Phase 2 scaling or encoding.
- `b2i215` and `b2i214` remain available in the canonical master.
