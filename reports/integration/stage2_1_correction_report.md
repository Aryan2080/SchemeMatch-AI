# Stage 2.1 — Targeted Correction Rebuild

**Status:** rebuild complete; Stage 2 master preserved unchanged.
**Date (local):** 2026-11-09.
**Authorization:** 2026-11-09 Stage 2.1 letter; corrections apply to the two FAIL findings closed by Stage 3.

## 1. Preservation

Preserved untouched:

- `data/processed/master_establishment.parquet` (Stage 2, 712,651 × 199)
- `data/interim/*.parquet` (all accepted Stage 2 aggregates)
- `reports/validation/*` (all Stage 3 evidence)
- `data/validation/` (previously-cleaned isolated-rebuild destination)

Stage 2.1 outputs are written to:

- `data/stage2_1/master_establishment.parquet` (new master, 712,651 × 199)
- `data/stage2_1/l8_agg.parquet` (corrected L8 aggregate)
- `data/stage2_1/l11_agg.parquet` (corrected L11 aggregate)
- `data/stage2_1/aligned/` (per-aggregate L2-aligned parts used by the streaming combine)

No raw ASUSE CSV was modified.

## 2. Original defects (from Stage 3 correctness report)

### Defect 1 — L8 item 771 feature name

Stage 2 named the Block 7 item-771 aggregate `total_output_value_rs`. Vol II p.33 verbatim defines item 771 as *"taxes on production (stamp duty, recurrent taxes on land, buildings or other structures, business or professional license fees, permits, entry tax, road tax, registration fee of vehicles, PUC certificate fees, etc.) @ if included in the receipt figures."* The underlying numerical values were correct; only the label was wrong.

### Defect 2 — L11 Block 10 component-set, subtotal, and "depreciation"

Stage 2 used:

```python
_L11_COMPONENTS = {1001, 1002, 1003, 1004, 1005, 1006, 1007}
_L11_SUBTOTAL = 1008
_L11_DEPRECIATION = {1011, 1012}
```

Vol II p.35 contradicts all three:

- `1019 = sum(items 1002..1012)` — verified exact on 698,188 reporters (Stage 3, max 0 Rs discrepancy).
- Item 1001 (land) is **not** part of 1019's sum.
- Item 1008 is "tools and other fixed assets" — a **component**, not a subtotal (Block 10 has no subtotal item).
- Item 1011 = "capital work in progress"; item 1012 = "land improvement". **Neither is depreciation** (Block 10 has no depreciation item).

Consequence of Defect 2 in the Stage 2 master:

- Headline `fixed_assets_owned_market_value_rs` was correct for the 698,825 reporters with item 1019 present (preferred-source path) but wrong for the 364 with only the fallback component-sum.
- `fixed_assets_hired_market_value_rs`, `fixed_assets_net_additions_owned_rs`, `fixed_assets_rent_payable_hired_rs`, `fixed_assets_distinct_categories` used `{1001..1007}` as their component set for all 699,189 reporters — systematically off by (missing items 1008, 1011, 1012) and (incorrectly included item 1001).
- `fixed_assets_depreciation_rs` was a nonsensical sum of items 1011 (CWIP) and 1012 (land improvement) across all four value columns — not depreciation, not a coherent concept.

## 3. Exact code corrections (src/schememmatch/aggregation.py)

### L8 item 771 — rename only

```python
# BEFORE (Stage 2)
_L8_NVA_ITEMS = {771: "total_output_value_rs", ...}

# AFTER (Stage 2.1)
_L8_NVA_ITEMS = {771: "taxes_on_production_rs", ...}
```

Rename-only: the Stage 2 numeric values are preserved bit-exactly (verified: 712,651 / 712,651 rows match between `taxes_on_production_rs` (Stage 2.1) and `total_output_value_rs` (Stage 2), with NaN pattern identical: 304,011 non-null reporters, 408,640 NaN).

### L11 Block 10 — component set, subtotal, depreciation

```python
# BEFORE (Stage 2)
_L11_COMPONENTS = {1001, 1002, 1003, 1004, 1005, 1006, 1007}
_L11_SUBTOTAL = 1008
_L11_DEPRECIATION = {1011, 1012}
_L11_GRAND_TOTAL = 1019

# AFTER (Stage 2.1)
_L11_COMPONENTS_1019 = {1002, 1003, 1004, 1005, 1006, 1007, 1008, 1011, 1012}
_L11_LAND = 1001
_L11_GRAND_TOTAL = 1019
# _L11_SUBTOTAL deleted (Block 10 has no subtotal)
# _L11_DEPRECIATION deleted (Block 10 has no depreciation items)
```

The `aggregate_l11` function was also rewritten in streaming / chunked style (dict-of-partial-sums accumulator) so the 278 MB raw L11 CSV never sits in memory at once. This was required because the host's RAM headroom during the rebuild dipped below the pandas-based implementation's working set.

## 4. Before / after schema comparison

| Table | Stage 2 master | Stage 2.1 master | Delta |
|---|---:|---:|---|
| Columns total | 199 | 199 | same count, 1 removed + 1 renamed + 3 added, see below |

Column-level diff:

| Change | Column |
|---|---|
| removed | `fixed_assets_depreciation_rs` (semantically invalid) |
| renamed | `total_output_value_rs` → `taxes_on_production_rs` |
| added | `fixed_assets_land_owned_market_value_rs` (item 1001 b10c3) |
| added | `fixed_assets_land_hired_market_value_rs` (item 1001 b10c4) |
| added | `fixed_assets_land_rent_payable_rs` (item 1001 b10c6) |
| semantics changed | `fixed_assets_owned_market_value_rs_from_components` (now `Σ 1002..1012` not `Σ 1001..1007`) |
| semantics changed | `fixed_assets_hired_market_value_rs` (same) |
| semantics changed | `fixed_assets_net_additions_owned_rs` (same) |
| semantics changed | `fixed_assets_rent_payable_hired_rs` (same) |
| semantics changed | `fixed_assets_distinct_categories` (now counts across `{1001..1012}` — land included for category count, since it IS a reported category even if excluded from 1019) |

## 5. Affected-establishment counts

| Correction | Affected establishments | Direction of change |
|---|---:|---|
| L8 label-only (values unchanged) | 304,011 | 0 numeric change; label change only |
| L11 headline `fixed_assets_owned_market_value_rs` fallback-path | 364 | fallback now sums correct items 1002..1012; no longer uses the wrong `{1001..1007}` set |
| L11 `fixed_assets_hired_market_value_rs` | 699,189 | sums `{1002..1012}` b10c4 (was `{1001..1007}`) |
| L11 `fixed_assets_net_additions_owned_rs` | 699,189 | sums `{1002..1012}` b10c5 (was `{1001..1007}`) |
| L11 `fixed_assets_rent_payable_hired_rs` | 699,189 | sums `{1002..1012}` b10c6 (was `{1001..1007}`) |
| L11 `fixed_assets_depreciation_rs` | 4,115 (had the feature non-null) | feature removed; no replacement |
| L11 land features (new) | 547,620 reporters with item 1001 | new feature; was previously conflated into the general total |

## 6. Reconciliation results (Stage 2.1 master vs Vol II + raw)

| Invariant | Verification | Verdict |
|---|---|---|
| Item 1019 = Σ(items 1002..1012) b10c3, where 1019 present | 698,188 / 698,188 (100%) exact | PASS |
| Item 1019 is the preferred source for owned MV when present | 698,188 / 698,188 rows: headline == `*_from_1019` | PASS |
| Master row count preserved | 712,651 / 712,651 | PASS |
| Composite-key set equals L2 | symmetric difference 0 | PASS |
| No duplicate column names | 0 | PASS |
| `taxes_on_production_rs` present | yes | PASS |
| `total_output_value_rs` absent | yes | PASS |
| `fixed_assets_depreciation_rs` absent | yes | PASS |
| `fixed_assets_land_*` features present | 3 columns | PASS |
| GVA invariant (769 = 766 − 765) still exact on 708,177 reporters | yes (unchanged) | PASS |
| NVA invariant (779 = 774 − 773) still exact on 4,474 reporters | yes (unchanged) | PASS |

## 7. Regression-test results

New file: `tests/test_stage2_1_contracts.py`.
Previously-failing xfails in `tests/test_validation_contracts.py` were switched to regular passing tests against the Stage 2.1 master (the xfails kept against the Stage 2 master as historical locks).

All existing contract and validation suites (41 Stage 2 + Stage 3 tests) continue to pass against the Stage 2 artefacts, and the new Stage 2.1 contract suite passes against the Stage 2.1 artefacts.

See `stage2_1_validation_summary.md` for the test-run log.

## 8. Final master dimensions

- `data/stage2_1/master_establishment.parquet` — **712,651 × 199**
- Composite key present as `string` dtype, widths from official NSS layout (fsu=5, segno=1, sss=2, estno=3)
- Written as 15 row groups of up to 50,000 rows each (memory-safe row-group streaming)

## 9. Remaining limitations

- **CWIP and land-improvement items (1011, 1012):** present in the fixed-asset total but NOT exposed as separate features in this rebuild. Only 1,199 and 2,916 establishments respectively report these items. Their absence as named features is a deliberate choice (the authorization said "Only include them if their definitions, units and applicability are fully verified. Do not invent a replacement merely to preserve the old column count."). Future analytical work can read items 1011/1012 directly from raw L11 or we can add them as audit features in a future targeted rebuild.
- **Stage 2 master unchanged on disk** per preservation requirement. Downstream Stage 4 code should read from `data/stage2_1/master_establishment.parquet`, not `data/processed/master_establishment.parquet`, after the user formally promotes Stage 2.1.
- **Promotion not executed** — the accepted Stage 2 master has NOT been replaced. Promotion is a separate user-approved action.

## 10. Stopping point honoured

No feature selection, encoding, scaling, imputation, pruning, or clustering has been performed. Stage 4 has not been started.
