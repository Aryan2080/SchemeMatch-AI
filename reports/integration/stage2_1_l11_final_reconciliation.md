# Stage 2.1 — L11 Final Reconciliation (Monetary Measures)

**Date (local):** 2026-11-09
**Target:** `data/stage2_1/master_establishment.parquet` (712,651 × 199) — unchanged during this check, per the authorization's "do not modify" clause.
**Scripts:**
- `scripts/validation/l11_final_reconciliation.py`
- `scripts/validation/l11_check_1019_on_all_cols.py`

## Scope

Four L11 monetary measures to verify independently:

1. `fixed_assets_owned_market_value_rs`
2. `fixed_assets_hired_market_value_rs`
3. `fixed_assets_net_additions_owned_rs`
4. `fixed_assets_rent_payable_hired_rs`

Plus three auxiliary investigations:
- Item 1001 (land) behaviour on b10c5
- Confirmation that `fixed_assets_depreciation_rs` has no sneaked-in replacement
- No stock/flow mixing or double counting

## Vol II context (p.35)

Block 10 columns:

| Column | Vol II label | Nature |
|---|---|---|
| `b10c2` | item number | identifier |
| `b10c3` | market value of OWNED assets at last date (Rs.) | **stock** |
| `b10c4` | market value of HIRED assets at last date (Rs.) | **stock** |
| `b10c5` | net additions to OWNED assets during last 365 days (Rs.) | **flow**, may be negative |
| `b10c6` | rent / rental payable on HIRED assets for the reference period (Rs.) | **flow** |

Item codes present in raw `asuseL11.csv` (full-scan, all rows):

| Item | Vol II label |
|---|---|
| 1001 | land *(not in 1019 total)* |
| 1002 | building |
| 1003 | plant and machinery |
| 1004 | transport equipment |
| 1005 | furniture & fixtures |
| 1006 | software and database |
| 1007 | information, computer and telecommunications equipment |
| 1008 | tools and other fixed assets |
| 1011 | capital work in progress |
| 1012 | land improvement |
| 1019 | **total (items 1002 to 1012)** |

Vol II formula verified empirically on **every** value column (not just b10c3): `1019 == Σ(items 1002..1012)` holds exact (0 Rs discrepancy) across all keys where both are reported.

| Value col | 1019 reporters | Component-sum reporters | Both | 1019 vs Σ mismatches | Max |Δ| |
|---|---:|---:|---:|---:|---:|
| b10c3 | 698,188 | 698,188 | 698,188 | **0** | 0 Rs |
| b10c4 | 168,936 | 168,959 | 168,936 | **0** | 0 Rs |
| b10c5 | 144,617 | 144,646 | 144,617 | **0** | 0 Rs |
| b10c6 | 166,668 | 168,825 | 166,668 | **0** | 0 Rs |

**Implication:** for b10c4/c5/c6, the Stage 2.1 "Σ components" implementation is **arithmetically equivalent** to a "prefer 1019 with fallback to components" implementation, because wherever 1019 is present, it equals the component sum exactly. For keys where 1019 is absent, components are the only source anyway, and the implementation uses them. **Zero keys** would be reachable via "1019 only" that the current implementation misses.

---

## Feature-by-feature verification

### 1. `fixed_assets_owned_market_value_rs`

- **Source column:** `b10c3` (owned market value, stock, Rs.)
- **Component items verified:** `{1002, 1003, 1004, 1005, 1006, 1007, 1008, 1011, 1012}` (Vol II `1019 = Σ(1002..1012)`)
- **Aggregation formula:** prefer `b10c3` at item `1019`; fallback `Σ b10c3` where `b10c2 ∈ {1002..1012}`, grouped by composite key
- **Applicable population:** any establishment owning fixed assets (excl. land)
- **Non-missing observations in master:** **698,188** (NaN: 14,463)
- **Source-level reconciliation:** master value equals raw `item 1019 b10c3` where 1019 present (698,188 rows); equals component sum where 1019 absent. Checked 698,188 keys.
- **Discrepancies:** **0**
- **Missing-value handling:** NaN when neither 1019 nor any 1002..1012 component on b10c3 is populated. **Never auto-zero-filled** (Rule 7).
- **Item 1001 (land):** **excluded** per Vol II (not in 1019 range). Land is exposed separately as `fixed_assets_land_owned_market_value_rs`.
- **Audit columns:** `*_from_1019`, `*_from_components` both retained.

### 2. `fixed_assets_hired_market_value_rs`

- **Source column:** `b10c4` (hired market value, stock, Rs.)
- **Component items verified:** same set `{1002..1012}` — item 1019 b10c4 is populated on 168,936 keys and equals the component sum **100% exact** on each one
- **Aggregation formula:** `Σ b10c4` where `b10c2 ∈ {1002..1012}`, grouped by composite key
- **Applicable population:** any establishment hiring fixed assets
- **Non-missing observations in master:** **168,959** (NaN: 543,692)
- **Source-level reconciliation:** master value equals raw component sum per key. Checked 168,959 keys.
- **Discrepancies:** **0**
- **Missing-value handling:** NaN when no component on b10c4 is populated. **Never auto-zero-filled**.
- **Item 1001 (land):** **excluded** from this feature; exposed separately as `fixed_assets_land_hired_market_value_rs` (127,159 non-null).
- **Note on implementation:** uses component-sum only (no explicit 1019 fallback) because `1019 b10c4 ≡ Σ(components b10c4)` was shown exact on every key where both are present. Equivalent to a 1019-preferred version arithmetically.

### 3. `fixed_assets_net_additions_owned_rs`

- **Source column:** `b10c5` (net additions to owned assets during last 365 days, **flow**, Rs., **may be negative**)
- **Component items verified:** `{1002..1012}` — item 1019 b10c5 is populated on 144,617 keys and equals the component sum **100% exact** on each one
- **Aggregation formula:** `Σ b10c5` where `b10c2 ∈ {1002..1012}`, grouped by composite key
- **Applicable population:** establishments reporting fixed-asset net additions over the 365-day window
- **Non-missing observations in master:** **144,646** (NaN: 568,005)
- **Source-level reconciliation:** master value equals raw component sum per key. Checked 144,646 keys.
- **Discrepancies:** **0**
- **Missing-value handling:** NaN when no component on b10c5 is populated. **Never auto-zero-filled.** **Negative values preserved** (observed — disposals exceeded acquisitions for some keys).
- **Item 1001 (land):** **excluded** from this feature; see investigation in §4 below.

### 4. `fixed_assets_rent_payable_hired_rs`

- **Source column:** `b10c6` (rent / rental payable on hired assets for the reference period, **flow**, Rs.)
- **Component items verified:** `{1002..1012}` — item 1019 b10c6 is populated on 166,668 keys and equals the component sum **100% exact** on each one
- **Aggregation formula:** `Σ b10c6` where `b10c2 ∈ {1002..1012}`, grouped by composite key
- **Applicable population:** establishments paying rent on hired fixed assets (excl. land)
- **Non-missing observations in master:** **168,825** (NaN: 543,826)
- **Source-level reconciliation:** master value equals raw component sum per key. Checked 168,825 keys.
- **Discrepancies:** **0**
- **Missing-value handling:** NaN when no component on b10c6 is populated. **Never auto-zero-filled**.
- **Item 1001 (land):** **excluded** from this feature; exposed separately as `fixed_assets_land_rent_payable_rs` (110,277 non-null).

---

## Investigation: item 1001 (land) on each value column

| Value col | Non-null at item 1001 | Named feature in Stage 2.1 master |
|---|---:|---|
| b10c3 (owned MV) | **420,916** | `fixed_assets_land_owned_market_value_rs` |
| b10c4 (hired MV) | **127,159** | `fixed_assets_land_hired_market_value_rs` |
| b10c5 (net additions) | **6,140** | **NOT present** — flagged for user decision |
| b10c6 (rent payable) | **110,277** | `fixed_assets_land_rent_payable_rs` |

### Item 1001 b10c5 distribution (land net additions)

- Non-null keys: **6,140** (0.86% of L2)
- Positive: 6,118 (99.6%)
- Zero: 22
- Negative: **0** (no disposals observed)
- Min = 0, median = 155,000 Rs, max = 40,000,000 Rs

### Why there is NO `fixed_assets_land_net_additions_rs` feature in the current Stage 2.1 master

The Stage 2.1 build exposed 3 land features (owned MV, hired MV, rent payable) but **omitted** a land-net-additions feature. The authorization §C stated: *"Only include them if their definitions, units and applicability are fully verified. Do not invent a replacement merely to preserve the old column count."*

Current status:
- Definition: Vol II p.35 column 5 label "net additions to owned assets during last 365 days" applies to every ROW, including item 1001 (land). Definition is clear.
- Unit: Rs., same as other b10c5 entries.
- Applicability: 6,140 keys (0.86%) report this value — low but non-trivial coverage; all values non-negative in the observed sample.
- Verification of formula: single-item projection (same pattern as the 3 land features already in the master).

**This appears to be an omission by me, not a deliberate exclusion.** All three criteria (definition, unit, applicability) are satisfied by evidence. The feature was simply not added to the Stage 2.1 aggregator alongside the other three land features. The omission creates an asymmetry (3 of 4 land value columns exposed; b10c5 missing).

**Recommended resolution:** add `fixed_assets_land_net_additions_rs` in a Stage 2.2 touch-up rebuild if the clustering candidate set would benefit from the signal. Alternatively, accept the omission as deliberate given the 0.86% coverage and note that raw L11 item 1001 b10c5 remains readable from the raw CSV. Flagged for your decision; **not** silently added here.

---

## Confirmation: no sneaked-in replacement for `fixed_assets_depreciation_rs`

Scan of the Stage 2.1 master schema for any depreciation-named feature:

```
"fixed_assets_depreciation_rs" in schema.names → False
No column name contains "depreciation" or "depr".
```

Items 1011 (capital work in progress) and 1012 (land improvement) are inside the Vol II `1019` total and therefore contribute numerically to the four grand-total features (owned MV, hired MV, net additions, rent payable). They do **not** drive any separately-named feature. **Confirmed: the removed depreciation feature has no replacement based on unsupported fields.**

Items 1011 and 1012 remain accessible from raw L11 if a future stage needs them as their own features; nothing has been "invented" over them.

---

## Confirmation: no stock/flow mixing or double counting

| Feature | Column used | Stock / Flow | Mixed with any other column? |
|---|---|---|---|
| `fixed_assets_owned_market_value_rs` | b10c3 only | stock | No |
| `fixed_assets_hired_market_value_rs` | b10c4 only | stock | No |
| `fixed_assets_net_additions_owned_rs` | b10c5 only | flow | No |
| `fixed_assets_rent_payable_hired_rs` | b10c6 only | flow | No |
| `fixed_assets_land_owned_market_value_rs` | b10c3 only at item 1001 | stock | No |
| `fixed_assets_land_hired_market_value_rs` | b10c4 only at item 1001 | stock | No |
| `fixed_assets_land_rent_payable_rs` | b10c6 only at item 1001 | flow | No |

Double-count checks:
- Items `{1002..1012}` are mutually exclusive asset rows per establishment; item 1019 is the grand-total ROW across those items. The owned-MV headline uses EITHER 1019 (preferred) OR Σ(components) via `fillna`, **never both summed**.
- Item 1001 (land) is outside the 1019 scope per Vol II; the land features draw from item 1001 rows only, with no overlap with the component-sum features.
- Audit columns `*_from_1019` and `*_from_components` are retained for traceability but are not summed into the headline (verified by Stage 2 contract `test_08_no_double_counting_l11`).
- No column uses more than one b10c* value column in its definition.

**Confirmed: no mixing, no double counting.**

---

## Regression test run

```
D:\Unsupervised\.venv\Scripts\python.exe -m pytest tests -q
.......................................................   [100%]
55 passed in 89.54s
```

| Suite | Count | Result |
|---|---:|---|
| `tests/test_aggregation_contracts.py` (Stage 2) | 25 | PASS |
| `tests/test_validation_contracts.py` (Stage 3, XFAILs removed) | 14 | PASS |
| `tests/test_stage2_1_contracts.py` (Stage 2.1) | 16 | PASS |
| **Total** | **55** | **55 PASS** |

The Stage 2.1 contract suite specifically re-asserts:
- Vol II `1019 = Σ(1002..1012)` reconciliation.
- Stage-2 wrong set `{1001..1007}` disagrees with 1019 (negative sanity).
- Headline owned-MV uses `*_from_1019` wherever 1019 is present.
- Land features are present AND preserved as NaN for non-reporters (Rule 7).
- `fixed_assets_depreciation_rs` and `total_output_value_rs` are absent.
- L8 rename is value-identical to Stage 2.

---

## Headline verdict — **PASS, with one flagged omission (now closed in Stage 2.2)**

All four monetary measures match their independently-recomputed source values **exactly** (0 Rs max discrepancy across 1,180,618 cumulative key checks). Vol II `1019 = Σ(1002..1012)` holds on every value column with 0 discrepancies. No stock/flow mixing. No double counting. No sneaked replacement for the removed depreciation feature.

**One omission that was flagged and is now resolved in Stage 2.2:** `fixed_assets_land_net_additions_rs` (item 1001 b10c5), for the 6,140 non-null raw observations, was added as a separate feature in the Stage 2.2 rebuild. See `stage2_2_correction_report.md` and `stage2_2_validation_summary.md`. The Stage 2.1 master is unchanged; the new feature appears only in the Stage 2.2 master at `data/stage2_2/master_establishment.parquet`.

Stage 2.1 master dataset is **not modified** by this verification run or by Stage 2.2.

## Stopping point honoured

- No modification to any accepted Stage 2 or Stage 2.1 artefact.
- No feature selection, cleaning, imputation, encoding, scaling, pruning, or clustering has been performed.
- Stage 4 has not been started.
