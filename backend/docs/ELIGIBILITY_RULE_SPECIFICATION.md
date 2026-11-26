# SchemeMatch — Eligibility Rule Engine Specification
**Member 2 Technical Documentation — Rule-Based Eligibility Engine**

---

## 1. Engine Philosophy & Non-Negotiable Constraints
The SchemeMatch Eligibility Engine is a **deterministic rule interpreter**. 
It operates under strict statutory constraints:
1. **No Python `eval()` or Arbitrary Code Execution**: All rule execution proceeds through validated typed operator functions.
2. **Three-State Deterministic Logic**: Every condition and scheme resolves to `PASS`, `FAIL`, or `UNKNOWN`.
3. **No Inference of Missing Data**: A missing or null attribute in an enterprise profile can NEVER be assumed to pass. Missing mandatory data strictly results in `UNKNOWN` at the condition level and `NEEDS_VERIFICATION` at the scheme level.
4. **No LLM in Statutory Eligibility Decisions**: Large Language Models are strictly prohibited from acting as the legal decision-maker.
5. **Non-Interference with ML Outputs**: Machine learning cluster labels are strictly contextual metadata and are never used as proof of legal qualification.

---

## 2. Supported AST Operators

| Operator | Type | Semantics | Target Value Example |
| :--- | :--- | :--- | :--- |
| `EQ` | Equality | Case-insensitive string or exact value match | `"MANUFACTURING"` |
| `NEQ` | Inequality | Target value must not equal actual value | `"TRADING"` |
| `GT` | Comparison | Actual number strictly greater than target | `18` |
| `GTE` | Comparison | Actual number greater than or equal to target | `18` |
| `LT` | Comparison | Actual number strictly less than target | `50000.0` |
| `LTE` | Comparison | Actual number less than or equal to target | `5000000.0` |
| `BETWEEN` | Range | Actual value falls inside `[min, max]` inclusive | `[50001.0, 500000.0]` |
| `IN` | Membership | Actual string/value exists in target collection | `["SC", "ST"]` |
| `NOT_IN` | Exclusion | Actual string/value must not exist in collection | `["DEF"]` |
| `CONTAINS`| Substring | String contains designated substring | `"Food Processing"` |
| `IS_TRUE` | Boolean | Actual value evaluates to True | `True` |
| `IS_FALSE`| Boolean | Actual value evaluates to False | `False` |
| `ANY_OF` | Set Overlap | At least one item overlaps between actual and target | `["SC", "OBC"]` |
| `ALL_OF` | Set Subset | All target items present in actual collection | `["PAN", "AADHAAR"]` |

---

## 3. Profile Context Resolution Syntax
The rule engine accesses profile attributes via structured dot notation:
- `applicant.age` — Entrepreneur's age in integer years
- `applicant.gender` — `"FEMALE"`, `"MALE"`, `"TRANSGENDER"`
- `applicant.social_category` — `"GENERAL"`, `"OBC"`, `"SC"`, `"ST"`
- `applicant.has_prior_govt_subsidy` — Boolean flag for prior capital subsidies
- `applicant.has_prior_default` — Boolean flag for banking default record
- `establishment.state_code` — 2-letter state code, e.g. `"PB"`, `"MH"`, `"DL"`
- `establishment.location_type` — `"RURAL"` or `"URBAN"`
- `establishment.udyam_registered` — Boolean flag for statutory Udyam registration
- `profile.broad_sector` — `"MANUFACTURING"`, `"SERVICES"`, `"TRADING"`
- `profile.is_new_enterprise` — Boolean flag (True for Greenfield, False for Existing)
- `profile.project_cost_rs` — Proposed total project expenditure in INR
- `profile.is_traditional_artisan` — Boolean flag for PM Vishwakarma recognized crafts
- `profile.is_food_processing` — Boolean flag for PMFME eligibility
- `profile.is_street_vendor` — Boolean flag for PM SVANidhi eligibility

---

## 4. Condition Evaluation Outcomes
When an atomic rule is evaluated against a profile:
1. **`PASS`**: The actual profile attribute satisfies the operator condition against the target value.
2. **`FAIL`**: The actual profile attribute is present, but contradicts the statutory requirement.
3. **`UNKNOWN`**: The profile attribute is missing (`None`), unverified, or not yet declared by the applicant.

---

## 5. Scheme Overall Eligibility Resolution Matrix
A scheme bundles multiple statutory conditions (both mandatory and non-mandatory). The overall scheme eligibility status is resolved through the following deterministic priority matrix:

```
┌─────────────────────────────────────────────────────────────┐
│ Did ANY mandatory condition evaluate to FAIL?               │
└──────────────────────────────┬──────────────────────────────┘
                               │
               ┌───────────────┴───────────────┐
              YES                              NO
               │                               │
       ┌───────▼────────┐             ┌────────▼──────────────────────────────────┐
       │  INELIGIBLE    │             │ Did ANY mandatory condition evaluate     │
       │                │             │ to UNKNOWN (missing evidence)?           │
       └────────────────┘             └────────────────┬──────────────────────────┘
                                                       │
                                       ┌───────────────┴───────────────┐
                                      YES                              NO
                                       │                               │
                              ┌────────▼──────────────┐       ┌────────▼────────┐
                              │  NEEDS_VERIFICATION   │       │    ELIGIBLE     │
                              │ (Checklist Generated) │       │ (Ready to Apply)│
                              └───────────────────────┘       └─────────────────┘
```

### Definitions:
- **`ELIGIBLE`**: Every applicable mandatory statutory condition has evaluated to `PASS` using verified profile evidence.
- **`NEEDS_VERIFICATION`**: No mandatory condition has failed, but one or more mandatory conditions are `UNKNOWN`. The applicant receives an actionable missing-items checklist.
- **`INELIGIBLE`**: At least one mandatory condition has definitively evaluated to `FAIL` (e.g. state jurisdiction mismatch, ineligible sector, or existing unit applying for greenfield subsidy).
