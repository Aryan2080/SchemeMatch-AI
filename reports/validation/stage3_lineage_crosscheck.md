# Stage 3 — Feature Lineage Cross-check

**Supporting CSV:** `feature_lineage_validation.csv`
**Random seed:** 20261108 (NumPy PCG64)

## Method

For each aggregated auxiliary table, the lineage check selects representative establishments and walks the data end-to-end: **raw CSV → aggregate parquet → master parquet**. The flavour basket (per amendment §6):

- `min_nonmissing` — smallest non-null value of the headline feature
- `max_nonmissing` — largest non-null value (extreme)
- `zero` — a key whose headline value is literally `0`
- `median` — the median by sort rank
- `missing_headline` — a key where the headline is NaN
- `random` — picked by the seeded RNG

For L9 and L10, the lineage check uses the full-source reconciliation already performed in Phase 3 (100% exact on all reporters for items 789 and 939) in preference to narrow spot checks.

## Results

Full detail in `feature_lineage_validation.csv`; headline tally:

| Table | Spot checks | PASS | FAIL / NOTE |
|---|---:|---:|---|
| L5 (opex) | 5 | 5 | — |
| L8 (GVA) | 5 | 5 | includes a negative-GVA key (−4.68M Rs) and an extreme (+6.40B Rs), both preserved intact |
| L11 (fixed assets, owned MV) | 5 | 4 | **1 FAIL** — `93977\|1\|14\|005` has no item 1019 in raw; headline uses the Stage 2 wrong-fallback set `{1001..1007}` and reports 1 Rs where the Vol II formula would report NaN (no 1002-1012 items present). This is a **manifestation of the L11 component-set bug** documented in `stage3_correctness.md` (FAIL-2), not a new finding. The audit columns `*_from_1019` and `*_from_components` are both present, so the bug is traceable. |
| L12 (outstanding loans) | 5 | 5 | includes a 2.54B Rs extreme and legitimate zero cases via component fallback |
| L9 (employment headcount) | full scan | PASS | item 789 = Σ(items 781..785) b8c9 — 100% exact match on all 691,867 reporters |
| L10 (compensation total) | full scan | PASS | item 939 = item 909 + item 919 + item 929 — 100% exact on all 196,650 reporters |
| L15 (ICT) | full scan | PASS | all 22 ICT columns strictly `{True, False, NA}`; no "unknown → False" leak |

## Lineage of extreme values (sanity + Rule 8)

The spot check reached extreme values without any clipping or truncation:

| Table | Feature | Max (Rs.) | Where it ended up in master |
|---|---|---:|---|
| L5 | `opex_total_rs` | 305,617,581 | preserved, key `76746\|9\|01\|001` |
| L8 | `gross_value_added_market_rs` | 6,404,289,007 | preserved, key `76746\|9\|01\|001` |
| L8 | `gross_value_added_market_rs` (min) | −4,675,232 | preserved (negative, key `00526\|1\|07\|004`) |
| L11 | `fixed_assets_owned_market_value_rs` | 9,808,949,690 | preserved, key `05788\|2\|18\|002` |
| L12 | `outstanding_loan_total_rs` | 2,542,047,085 | preserved, key `76746\|9\|01\|001` |

Rule 8 (no clipping / winsorizing) observable end-to-end.

## NaN propagation (Rule 6 + Rule 7)

- L8 missing_headline key (`08212|9|01|001`): raw CSV has no 765/766/769 rows (non-market establishment). Master feature `gross_value_added_market_rs` = NaN. **No zero-fill**, no auto-impute.
- L11 missing_headline key (`04113|1|03|001`): raw CSV has no L11 rows at all. Master `fixed_assets_owned_market_value_rs` = NaN. Correctly propagated.
- L12 missing_headline key (`04730|1|03|004`): raw CSV has no L12 rows. Master `outstanding_loan_total_rs` = NaN (Rule 7: never zero-filled).

## Verdict — **PASS WITH LIMITATIONS**

22 of 23 spot checks and full-source reconciliations PASS. The one FAIL on L11 is a re-discovery of the known Stage 2 component-set bug (not a new issue). The master's `fixed_assets_owned_market_value_rs` is correct for the 698,825 reporters with item 1019 present (preferred-source path); the fallback path affects only 364 keys and is wrong in those cases per the reasons in `stage3_correctness.md`.
