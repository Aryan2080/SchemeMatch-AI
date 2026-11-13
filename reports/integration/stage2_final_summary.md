# Stage 2 — Dataset Integration — Final Summary

**Status:** complete, all contracts green. Formally **CLOSED and ACCEPTED** by the user on 2026-11-08 with the L8 scope correction (below) acknowledged.
**Date (local):** 2026-11-08.

## Scope correction — L8 block identity

The Stage 1 final summary labelled L8 as "Block 12 Inventories." The Stage 2 authorization carried that label forward. Empirical evidence from the raw L8 CSV supersedes both:

- The column name in `asuseL8.csv` is literally `b7pt1b7pt2c2` ("Block 7 part 1 / Block 7 part 2 column 2").
- Full-scan item-code distribution across **all 2,459,852 rows**: codes in {761, 762, 763, 764, 765, 766, 769, 771, 772, 773, 774, 779} only — **zero rows** in the Block 12 range (1200-1299).
- 708,177 establishments report the market triple 765/766/769 with **769 = 766 − 765 exactly** on every row (0 Rs max discrepancy).
- 4,474 establishments report the full non-market group 772-779 with **779 = 774 − 773 exactly** on every row — these are exactly the set with Vol II non-market flag `b2i209 = 1 OR b2i202b = 70100`.
- Item 771 is reported by 308,485 establishments — **by both market and non-market populations**, not exclusively non-market. The feature was renamed `output_non_market_rs` → `total_output_value_rs` to reflect this.
- No (composite-key, item-code) duplicate rows in raw L8 — no within-key double-counting possible.

L8 is therefore treated as **Block 7 (GVA/NVA)** in Stage 2 and in every downstream artefact. This correction is formally approved by the user on 2026-11-08.

## Deliverables

| Artifact | Path | Shape |
|---|---|---|
| Master establishment table | `data/processed/master_establishment.parquet` | **712,651 × 199** |
| L2 base (as parquet) | `data/interim/l2_base.parquet` | 712,651 × 60 |
| L2-derived features | `data/interim/l2_derived.parquet` | 712,651 × 8 |
| L3 reference-period (1:1 with L2) | `data/interim/l3_base.parquet` | 712,651 × 34 |
| L5 opex aggregate | `data/interim/l5_agg.parquet` | 694,236 × 15 |
| L6 receipts aggregate | `data/interim/l6_agg.parquet` | 712,651 × 9 |
| L7 other-receipts aggregate | `data/interim/l7_agg.parquet` | 111,442 × 13 |
| L8 GVA/NVA aggregate | `data/interim/l8_agg.parquet` | 712,651 × 18 |
| L9 employment aggregate | `data/interim/l9_agg.parquet` | 712,651 × 22 |
| L10 compensation aggregate | `data/interim/l10_agg.parquet` | 196,650 × 16 |
| L11 fixed-assets aggregate | `data/interim/l11_agg.parquet` | 699,189 × 16 |
| L12 loans aggregate | `data/interim/l12_agg.parquet` | 74,241 × 16 |
| L15 ICT aggregate | `data/interim/l15_agg.parquet` | 321,855 × 27 |
| L6 orphans (32,806 rows) | `data/interim/l6_orphan_rows.parquet` | 32,806 × 10 |

## Feature family coverage of L2 (712,651 keys)

| Family | Coverage | NaN rows | Notes |
|---|---:|---:|---|
| L2 derived | 100% | 0-2,168 | tenure NaN for years out-of-window (D3) |
| L5 opex | 97.4% | 18,415 | some items like `opex_banking_commission` are sparse by nature |
| L6 receipts | 100% | 0 | orphans excluded (preserved separately) |
| L7 other receipts | 15.6% | 601,209 | rentals/interest/grants — most enterprises don't have these |
| L8 GVA/NVA | 100% | varies | market / non-market splits share rows |
| L9 employment | 100% | 0 | universal; item 789 preferred |
| L10 compensation | 27.6% | 515,901 | only enterprises with hired workers report compensation |
| L11 fixed assets | 98.1% | 13,462 | NaN never zero-filled (Rule 7) |
| L12 loans | 10.4% | 638,410 | most enterprises without outstanding loans → NaN |
| L15 ICT | 45.2% | 390,796 | binary indicators; NaN preserved |

## Invariants enforced (verified by 25 contract tests — all green)

1. Composite keys remain string dtype with original lengths (fsu=5, estno=3, sss=2).
2. Master row count = **712,651** at every merge.
3. All auxiliary aggregates unique by composite key.
4. L6 orphan rows (**32,806**) preserved; **not** in the master.
5. L11 feature names reflect **owned MV / hired MV / net additions / rent payable** (corrected from the earlier "opening/closing/additions/disposals" mistake).
6. L12 outstanding grand total **prefers item 1119**; `outstanding_loan_total_rs == outstanding_loan_total_from_1119` on every row where 1119 is present.
7. Item **1120 excluded** from monetary sums (it's a code 1/2/3, not rupees).
8. Subtotal and component columns kept separate; headline **never equals subtotal + components**.
9. Missing records produce **NaN**, never zero (verified: L7 NaN = 601,209; L12 NaN = 638,410).
10. L7 feature names never claim "export"; `is_exporter` derives from L2 `b2i220` alone (197 True vs 111,442 L7 records).
11. L15 **items 1325 and 1326 excluded** (D9, PROVISIONAL).
12. Final master uniqueness verified.

## Data-level corrections applied this stage

- **L8** — Block 7 GVA/NVA (NOT Block 12 inventories). Full scope-correction details are at the top of this file and in `stage2_feature_dictionary.md`. Feature `output_non_market_rs` was renamed to `total_output_value_rs` after verifying item 771 is reported by both market and non-market establishments.
- **L9** items are **781-793** (Block 8 employment). An earlier semantic note listed "909/919/929/939" for L9 — those codes belong to **L10 Block 9 compensation** (confirmed by sampling the raw CSVs).
- **L10** items are **901-939** (Block 9 compensation), confirmed.
- **L11** column semantics: `b10c3=owned MV`, `b10c4=hired MV`, `b10c5=net additions owned`, `b10c6=rent payable hired`. The earlier "opening/closing/additions/disposals" interpretation is retired.

## Deferrals (by prior decision)

- **L4** (Block 3 purchases) — D5: deferred pending a Vol II column-name pass.
- **L14** — D5: likely Block 7 duplicate or Block 12 inventories; blocked.
- **L1, L13, L16** — D6: audit-only, not integrated as features.
- **L15 items 1325, 1326** — D9: excluded until verbatim labels are confirmed.

Each deferral is recoverable: re-running the driver with an updated `aggregation.py` module and the same L2 parquet will produce a new master without disturbing anything else.

## Validation

- 25 contract tests in `tests/test_aggregation_contracts.py`: **25 passed in 13.73 s**.
- Driver assertion log in `reports/integration/stage2_aggregation_run.md`: every merge preserves 712,651 rows and composite-key uniqueness.
- Missingness tables (per feature family, with n_missing / pct_missing / dtype) in the same run report.

## What NOT to use the master for yet

Per CLAUDE.md Rule 15, the master is ready for the **next** stage (Final Validation), not for clustering directly:

- **No** scaling, encoding, or feature selection has been performed here.
- **No** survey-weighted statistics have been computed; `mlt` is carried as metadata only.
- Sensitive attributes (gender, social group, religion) are present in raw L2 columns — they must be **held out** of clustering per Rules 13-14. The master keeps them for post-hoc fairness audits; they are not yet flagged with an opinion.
- Outliers are preserved (Rule 8); a legitimate high-value establishment is not noise.

## Next-stage entry points

- `reports/integration/stage2_feature_dictionary.md` — full source / formula / unit / missingness policy per derived feature.
- `data/processed/master_establishment.parquet` — the one file the next stage reads.
- `tests/test_aggregation_contracts.py` — re-run before any downstream change touches these artefacts.

## How to re-run

```bash
D:\Unsupervised\.venv\Scripts\python.exe D:\Unsupervised\scripts\execute_aggregations.py
D:\Unsupervised\.venv\Scripts\python.exe -m pytest tests -v
```

The driver is skip-if-exists per phase — delete only the parquet(s) you need to rebuild, re-run, then re-run the tests.
