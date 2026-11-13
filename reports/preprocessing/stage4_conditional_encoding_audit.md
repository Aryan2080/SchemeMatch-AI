# Stage 4 Phase 2 — Conditional-Encoding Audit

**Date (local):** 2026-11-09.
**Scope:** check whether one-hot encoding of parent-child skip categoricals (`b2i210|b2i209`, `b2i228-233|b2i227`) can distinguish *not-applicable* from *applicable-but-unanswered* from *valid observed category*.
**Supporting CSV:** `reports/preprocessing/stage4_conditional_encoding_audit.csv`.

## 1. What `onehot_nullable` does (current implementation)

For a nullable integer / string series `x` and categories `c_1, …, c_k`:

- Each category `c_i` gets a column `prefix_c_i` whose value is `1` where `x == c_i`, else `0`.
- A NaN input row produces an **all-zero one-hot row** across every `prefix_c_i`. No synthetic `_missing` column is introduced.

Implication: an all-zero one-hot row is ambiguous between "source was NaN" and "source was a code outside the declared category list". For the Stage 4 Phase 2 matrices, the category lists are the full raw-code enumerations observed in the Stage 3 categorical-quality scan, so "code outside the declared list" is empirically zero and the all-zero row maps 1:1 to "source was NaN".

But "source was NaN" itself can cover two distinct states when there is a parent-child skip:

- **Not applicable** — parent indicator makes the question not asked.
- **Applicable but unanswered** — parent indicator says yes but the child was not filled.

Without a parent-applicability signal in the matrix, these two states are indistinguishable from the all-zero one-hot pattern.

## 2. b2i210 conditional on b2i209==1

| Cohort | Rows |
|---|---:|
| L2 total | 712,651 |
| `b2i209 == 1` (applicable — non-profit institution) | **4,458** |
| `b2i210` non-null | 4,458 |
| Applicable AND present | **4,458** |
| Applicable AND missing (unanswered) | **0** |
| Not applicable AND NaN | 708,193 |
| Not applicable AND present (anomaly) | 0 |

**Verdict:** **CLEAN.** Every applicable row is answered. All-zero one-hot on `b2i210_1`, `b2i210_2` = exactly "parent says not applicable (b2i209 ≠ 1)". No ambiguity.

## 3. b2i228-233 conditional on b2i227==1

| Cohort | Rows |
|---|---:|
| L2 total | 712,651 |
| `b2i227 == 1` (applicable — has any registration) | **299,903** |
| Not applicable | 412,748 |

| Child | Applicable & present | Applicable & missing | Not applicable & NaN | Not applicable & present (anomaly) |
|---|---:|---:|---:|---:|
| `b2i228` | 296,882 | **3,021** | 412,748 | 0 |
| `b2i229` | 296,882 | **3,021** | 412,748 | 0 |
| `b2i230` | 296,882 | **3,021** | 412,748 | 0 |
| `b2i231` | 296,882 | **3,021** | 412,748 | 0 |
| `b2i232` | 296,882 | **3,021** | 412,748 | 0 |
| `b2i233` | 296,882 | **3,021** | 412,748 | 0 |

**Finding:** 3,021 rows (0.42% of L2, 1.01% of the applicable cohort) have `b2i227==1` AND NaN on each of `b2i228-233`. These rows are **applicable but unanswered** and their one-hot representation (all-zero) is **indistinguishable** from the 412,748 "not applicable" rows that also have all-zero one-hots.

## 4. Can the three states be distinguished today?

For `b2i210`: **YES** — the "applicable but unanswered" set is empty, so all-zero → not applicable unambiguously.

For `b2i228-233`: **NO, not with one-hots alone.** An all-zero one-hot conflates two distinct cohorts:

- 412,748 "not applicable" (b2i227 != 1)
- 3,021 "applicable but unanswered" (b2i227 == 1 but child NaN)

## 5. Recommendation

Add **parent-applicability indicators** as Int8 columns to the general matrix in a **Stage 2.3 touch-up rebuild** (only if Stage 5 clustering shows sensitivity to this 3,021-row cohort):

```python
# proposed additions (not implemented in this audit per authorization §6)
b2i227_applicable = (b2i227 == 1).astype("Int8")    # 1 if yes, 0 if no, pd.NA if NaN
b2i209_applicable = (b2i209 == 1).astype("Int8")    # redundant with current b2i209 one-hot but explicit
```

Combined with the existing one-hots, Stage 5 would decode:

| State | parent_applicable | child_one_hot |
|---|---|---|
| Not applicable | 0 | all-zero |
| Applicable, unanswered | 1 | all-zero |
| Applicable, observed value `c` | 1 | `child_c = 1` |

**No source data would be modified** — the indicator is derived from an already-observed parent field.

## 6. Decision

Per authorization §6 — "Do not rebuild or overwrite the five candidate matrices unless an actual defect is proven" — this is a **flagged limitation**, not a confirmed defect. The 3,021 ambiguous rows are 0.42% of L2 and likely do not alter cluster topology.

Stage 5 clustering experiments should:

- Treat the current all-zero one-hot on `b2i228-233` as "effectively not applicable OR unanswered" without over-interpreting the signal of those 3,021 rows.
- If sensitivity analysis later shows this ambiguity meaningfully affects cluster assignment, request a Stage 2.3 touch-up to add applicability indicators as above.

## 7. Guardrails preserved

- No underlying source data was zero-filled.
- No imputation applied.
- No rebuild of the Phase 2 matrices performed.
- `onehot_nullable` behaviour unchanged.
