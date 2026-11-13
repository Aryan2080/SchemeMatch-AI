# Stage-1 review findings — ready for sign-off (revision 2, updated 2026-11-08)

Date: 2026-11-07 (original); 2026-11-08 (amendment banner below).
Owner: SchemeMatch data-prep
Scope: items A–G from the user's 2026-11-07 review instructions (second round).

**2026-11-08 amendment:** since this document was written, a Vol II continuation pass has (a) flipped 46 PROVISIONAL rows in `data/external/feature_dictionary_v0_1.csv` to VERIFIED, bringing the dictionary to 190 / 1 / 0 (V / P / U); (b) applied two corrections to the aggregation spec (L11 column meanings, L12 item 1119 vs 1129); (c) classified all nine auxiliary tables (L1, L4, L5, L8, L10, L13, L14, L15, L16) into four categories; and (d) renamed the Vol II addendum to `reports/audit/vol_ii_verification.md`. The authoritative single-page summary is now `reports/eda/stage1_final_summary.md`.

Nothing in this stage touched raw data, executed auxiliary aggregation, or performed cleaning. All findings below are evidence-based and reversible.

---

## A. `b2i215` — corrected independent treatment

The previous revision incorrectly coupled `b2i215` validity to `b2i214 = 4`. Corrected analysis (`reports/audit/b2i215_investigation.md`):

- **b2i214 and b2i215 are independent survey items.** Code 4 in b2i214 means "Not known"; it is **not** a synonym for "invalid b2i215".
- **ASUSE 2025 survey period is 1 Jan – 31 Dec 2025.** `b2i215 = 2026` is therefore **INVALID** (outside the window).
- Within b2i214 = 4 there are **1,136 rows with a valid b2i215 year** (34.4% of 3,304) — these years are usable; the `tenure` derivation uses them.

### Value buckets

| bucket | count | % | treatment |
|---|---:|---:|---|
| plausible 1900–2025 | 710,483 | 99.70% | valid; use directly |
| NaN | 2,135 | 0.30% | invalid; tenure → NaN |
| 0 | 6 | 0.001% | invalid (Vol I does not define 0); all 6 have b2i214 = 4 |
| pre-1900 | 26 | 0.004% | per-row inspection: 20 are evident data-entry errors (1-digit / 2-digit entries like 1, 3, 12, 15, 20, 22, 25, 30, 34, 35); 6 are plausible historic years (1080, 1850, 1858, 1860, 1866, 1878, 1885) that co-occur with `ownership_form = SOCIETY_TRUST_ASSOCIATION` for 3 of them — consistent with Vol I's acknowledgment of long-running trusts |
| 2026 | 1 | 0% | INVALID — outside survey period |

### Internal consistency between b2i214 and b2i215

| bucket | count | % |
|---|---:|---:|
| consistent | 666,145 | 93.47% |
| contradiction | 43,202 | 6.06% |
| n/a (b2i214 = 4) | 1,136 | 0.16% |
| unknown / invalid | 2,168 | 0.30% |

The 43,202 contradictions concentrate at the `b2i214 = 3 (>3 years)` with `b2i215 = 2022` boundary (age = 3 years, which Vol I classes under code 2). This is a definitional edge case, not a data-quality defect — both variables are preserved as-is.

### Revised `tenure_under_current_owner_at_location`

- Formula: `2025 - b2i215` **only when** `1900 ≤ b2i215 ≤ 2025`.
- **No `max(0, …)` clamp.** Future-year anomalies must stay visible.
- Independent of `b2i214`; a valid b2i215 under `b2i214 = 4` is used.
- NaN if b2i215 is invalid.
- Status: **PROVISIONAL** pending the final rule for the single `b2i215 = 2026` row (the current rule sends it to NaN).

### `b2i214` treatment

Ordinal categorical with explicit `NOT_KNOWN` level for code 4. Code 4 is **not** numerically greater than code 3. Any downstream continuous mapping must be opt-in, documented, and NaN-safe.

---

## B. L6 orphan investigation — ACCEPTED (unchanged from revision 1)

The 16,403 orphan composite keys in L6 are sample units with `svc = 3` in L1 (never surveyed), producing 32,806 zero-value placeholder rows in L6. Resolution:

- Raw L6 is **not modified**.
- Orphan rows are isolated at `data/interim/l6_orphan_rows.{parquet,csv}` for traceability.
- **L6 integration uses an inner join on `(fsu, segno, sss, estno)`**; the 32,806 orphans are naturally filtered out.
- After aggregation: exactly **one row per establishment key**, left-joined onto L2, with the master-table row count asserted to equal **712,651**.

Full diagnostic: `reports/audit/l6_orphan_diagnostic.md`.

---

## C. Record-presence indicators (G8)

Three audit-only boolean indicators are defined in the dictionary:

| indicator | `used_in_initial_clustering` | semantics |
|---|---|---|
| `l7_record_present` | **False** | ≥ 1 L7 record (Block 6) for the establishment |
| `l11_record_present` | **False** | ≥ 1 L11 record (Block 10) for the establishment |
| `l12_record_present` | **False** | ≥ 1 L12 record (Block 11) for the establishment |

### Export status

- Authoritative indicator is **`is_exporter = (b2i220 == 1)`**, derived from L2 only (dictionary row `DERIVED: is_exporter`).
- NOT derived from L7 record presence — the L7 consistency audit (`reports/audit/l7_export_consistency.md`) shows that **L7 is actually Block 6 ("other receipts"), not "export-related receipts"** as the brief stated. Column names are `b6c2` / `b6c3`.
- L7 vs. b2i220 mismatches (preserved, not reconciled):
  - **1** establishment with b2i220 = 1 but no L7 record.
  - **111,246** establishments with L7 record but b2i220 = 2 (because L7 is not export-specific).

### Fixed assets and loans

- No `has_fixed_assets` / `has_loan` features exist in the dictionary — explicitly excluded per user guidance pending Vol I/II confirmation of what "no record" means. The `l11_record_present` / `l12_record_present` indicators are audit-only.

---

## D. Auxiliary aggregation specifications (G7)

Full document: **`reports/audit/auxiliary_aggregation_specification.md`**.

Per-table feature specifications (24 features across L6/L7/L9/L11/L12) each carry: output name, source variable, Vol II item reference, unit, aggregation formula, duplicate policy, missingness policy, applicability, outlier treatment, cluster-suitability flag.

Key safeguards in every spec:

- Subtotal / total line items (549 / 569 / 749 / 759 / 1008 / 1019 / 1119 / 1129) are **not** added to their components.
- `mlt` is never used as a within-establishment weight.
- Outliers are preserved.
- Missing-record → NaN after left join (never zero).
- Each aggregator produces **exactly one row per establishment key** before the left join onto L2.
- The master-table row count is asserted at **712,651** after all joins.
- Gender-split employment counts (L9 cols 3–8 of items 909/919/929) are kept for fairness analysis but **not** used as initial clustering features.
- Percentage items in L7 (`b6c2 ∈ {761,762,763,764}`) are kept as separate columns, **not** summed with rupee-denominated items.

Execution of any aggregation is **deferred** pending user approval of the spec.

---

## E. Variable semantic verification (G2 / G3)

Full document: **`reports/audit/variable_semantic_verification.md`** (CSV counterpart alongside).

Headline (82 rows covering L2, L3, L6, L7, L8, L9, L11, L12 and all derived features):

| status | count |
|---|---:|
| VERIFIED | 67 |
| PROVISIONAL | 14 |
| UNRESOLVED | 1 |

### Feature Dictionary (revised) summary

File: `data/external/feature_dictionary_v0_1.{csv,md}` — now 191 rows (185 raw + 6 derived).

Role × status mix (whole dictionary):

| role | PROVISIONAL | VERIFIED |
|---|---:|---:|
| identifier | 0 | 91 |
| weight | 0 | 7 |
| sensitive | 0 | 2 |
| candidate_feature | 47 | 41 |
| audit_only | 0 | 3 |

VERIFIED increased from 103 → 144 after Vol II cross-reference of Block 2 items 201–244 (except 234–238 which Vol II only labels generically as "additional registration/licence (coded list)" — kept PROVISIONAL).

Items marked UNRESOLVED in the semantic-verification report:

- `asuseL8:*block2_bodies*` — L8 holds Block 7 or Block 8 content per the schedule; per-column cross-reference to Vol II pages 33–35 is required before the table can be used.

Items marked PROVISIONAL that need the next verification pass:

| table | columns | gap |
|---|---|---|
| L2 | b2i234, b2i235, b2c236, b2i237, b2c238 | additional-licence code list |
| L3 | `*block2_bodies*` (items 265–272) | per-column mapping |
| L6 | b5c3 | 3-digit product-code dictionary |
| L11 | b10c3-b10c6 | column definitions of opening/addition/disposal/closing |
| L12 | b11c3, b11c4 | amount column confirmation; column 4 purpose code unresolved |

Prioritisation per user guidance: L8 and L15 structural profiles are promising but will NOT be auto-included; variable-level verification is required first.

---

## F. Feature eligibility summary

Scope: columns in the current Feature Dictionary (191 rows).

| category | count | notes |
|---:|---:|---|
| Candidate features (eligible for initial clustering) | 88 | 41 VERIFIED, 47 PROVISIONAL — includes 3 derived features (`ownership_form`, `tenure_under_current_owner_at_location`, `is_exporter`) and all 44 L2 `b2…` candidate rows |
| Sensitive features (held out per Rule 6) | 2 | `b2i204` (ownership — gender implicit), `b2i207` (social group) |
| Identifiers (excluded per Rule 5) | 91 | 13 per table × 7 tables, all string dtype with leading zeros preserved |
| Survey weights (Rule 7) | 7 | `mlt` per table — never a feature |
| Audit-only variables | 3 | `l7_record_present`, `l11_record_present`, `l12_record_present` |
| UNRESOLVED (semantic) | 1 (table-level) | L8 variables |

Within the 88 candidate features, continuous clustering signal still comes from the auxiliary aggregates specified in section D (receipts, employment headcount, fixed-asset values, outstanding loans, other-receipts). L2 alone contributes categorical profile features and the two L2-derived features.

---

## G. Unresolved questions

| # | item | current decision | outstanding action |
|---:|---|---|---|
| G1 | `b2i215 = 2026` single row | Routed to NaN (outside survey period). | User confirmation; we have no indication Vol I would accept 2026. |
| G2 | Full Vol II page-pulls for the 47 PROVISIONAL candidate features | Status recorded per variable. | Schedule a Vol II page-by-page pass before Stage 2. |
| G3 | L8 variable-level semantics | Table structurally promising but UNRESOLVED. | Vol II pages 33–35 required. |
| G4 | `b2i207` social-group code labels | Variable is sensitive and excluded from initial clustering. | Vol I lookup needed for fairness-aware extensions. |
| G5 | b2i214 optional continuous mapping | Deferred — ordinal only for now. | Not required for initial clustering. |
| G6 | L1 `svc = 3` label | Confirmed by diagnostic co-occurrence; not yet by Vol I text. | Would promote the orphan explanation to documentation-grade. |
| G7 | Aggregation execution | **Specified only**, not executed. | Awaiting user approval of `reports/audit/auxiliary_aggregation_specification.md`. |
| G8 | L7 label correction | L7 is Block 6 "other receipts", not "export-related". | README / brief references to "export-related receipts" need rewording; this document and the dictionary already carry the corrected label. |

---

## Deliverables (this round)

| # | path | purpose |
|---:|---|---|
| 1 | `data/external/feature_dictionary_v0_1.{csv,md}` | Revised dictionary — 191 rows; 144 VERIFIED / 47 PROVISIONAL |
| 2 | `reports/audit/b2i215_investigation.md` | Corrected per-row evidence; independent treatment |
| 3 | `reports/audit/l7_export_consistency.md` | b2i220 vs. L7 comparison + L7-is-Block-6 correction + full `b6c2` item frequencies |
| 4 | `reports/audit/l11_l12_skip_logic.md` | Coverage, candidate gating variables, item code inventories |
| 5 | `reports/audit/variable_semantic_verification.md` + `.csv` | Variable-by-variable table with VERIFIED / PROVISIONAL / UNRESOLVED labels and source references |
| 6 | `reports/audit/auxiliary_aggregation_specification.md` | Per-feature aggregation spec for L6 / L7 / L9 / L11 / L12 |
| 7 | `reports/eda/stage1_review_findings.md` (this file) | Consolidated review document |
| 8 | `data/external/l7_b6c2_item_frequencies.csv` | Full-file L7 item code distribution |
| 9 | `data/external/l11_item_frequencies.csv` + `l12_item_frequencies.csv` | Full-file item code distributions |
| 10 | `data/external/vol_ii_extracted.txt` | Vol II text corpus used for the semantic pass |
| 11 | `data/interim/l6_orphan_rows.{parquet,csv}` (unchanged from rev 1) | 32,806 orphan L6 rows preserved for audit |

---

## Stopping point

No Stage-2 work has started. No cleaning, encoding, scaling, selection, or aggregation execution. No raw CSV is modified; no missing value is replaced; no row is removed. Awaiting review before auxiliary aggregation or cleaning.
