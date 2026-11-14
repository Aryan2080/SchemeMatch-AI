# Stage 4B Phase 1 — `b2i209` semantic correction

**Status: semantic correction note.** The full Phase 1 audit is documented in `stage4b_phase1_audit_report_v1.md`.

## Authoritative questionnaire meaning

The supplied ASUSE 2025 Volume II questionnaire, Block 2 item 209, asks whether the establishment is a non-profit institution. Its answer labels are:

| Code | Questionnaire meaning |
|---:|---|
| 1 | Major receipts come from donations / grants |
| 2 | Major receipts do not come from donations / grants |
| 3 | No |

Item 210 is a separate follow-up: when item 209 is code 1, it asks whether the non-profit institution serves households (yes/no). Therefore, item 209 is **not** a three-class `market / non-market / NPISH` variable. In particular, a code must not be given those meanings based on the earlier mixed-feature candidate note.

The Volume II extract also defines the market-establishment block condition using `item 209 ≠ 1` **and** `item 202b ≠ 70100`; the non-market block condition is `item 209 = 1` **or** `item 202b = 70100`. This separate scope logic must not be collapsed into the item 209 codebook.

## Existing evidence and limitations

`reports/feature_selection/categorical_quality.csv` profiles all 712,651 master rows, not the requested `GENERAL_CORE3 AND core6_eligible` population. It reports three observed values for `b2i209` (code 3: 706,263; code 1: 4,458; code 2: 1,930), but these counts are **not** the Stage 4B target-population audit and must not be presented as such.

Earlier Stage 1A reports describe the broader CORE_3 general population; they should not be mistaken for the narrowed CORE_6 target pool. The Stage 4B audit uses the CORE_6 counts from the authoritative manifest (661,883 total; 463,255 Discovery; 99,255 Validation; 99,373 Holdout). The Holdout remains sealed.

## Change made

The mixed-data candidate specification now records the actual item 209 meanings and marks it nominal. It also corrects `ownership_form` from the stale six-level note to its verified seven-level gender-neutral derivation. The all-master categorical profile reports seven observed `ownership_form` values; this is a prior full-population profile, not the target-population audit.

No category encoding, mixed-data matrix, gamma selection, centroid generation, cluster labels, or model fitting was performed.
