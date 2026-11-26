"""Auxiliary-table aggregators — Stage 2.

Each ``aggregate_<stem>`` function returns a DataFrame with:
- exactly one row per matching L2 composite key,
- columns derived strictly from Vol II-verified item semantics and the
  user-approved decisions D1-D9 (see `reports/eda/stage1_final_summary.md`),
- NaN preserved; never silently coerced to zero (Rules 2, 3),
- outliers preserved; no clipping / winsorisation (Rule 8),
- ``mlt`` never used as a within-establishment weight (Rule 7).

Validation: every returned DataFrame has unique composite keys.

Data-level corrections applied this file (2026-11-08):

- L8 is **Block 7 (GVA/NVA)**, NOT Block 12 inventories. The earlier
  "inventories" classification was contradicted by the actual item-code
  distribution in `asuseL8.csv` (items 761-779, dominant 765/766/769
  for market establishments and 771-779 for non-market).
- L9 items are 781-793 (Block 8 employment). The "909/919/929/939" codes
  were in the prior semantic report by mistake — those codes belong to
  Block 9 (compensation, in L10).
- L10 items are 901-939 (Block 9 compensation), confirmed by sampling.

Blocked / deferred:
- L4 (Block 3 purchases) and L14 (likely Block 7 duplicate or Block 12
  inventories) are not aggregated — user deferral (D5).
- L1, L13, L16 are audit-only (D6).
"""
from __future__ import annotations

from pathlib import Path
from typing import Iterable

import numpy as np
import pandas as pd

from .config import COMPOSITE_KEY, INTERIM_DIR, WEIGHT_COL
from .io_utils import (
    _bind_derived_frame,
    _bind_reader_key_filtered_frame,
    current_strict_validation_trace,
    iter_csv_chunks,
    reader_scope_for_frame,
    read_csv_safe,
    resolve_raw_path,
    _select_reader_key_matches,
    strict_numeric_frame_column,
)

KEY: list[str] = list(COMPOSITE_KEY)


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------

def _validate_unique_keys(df: pd.DataFrame, where: str) -> None:
    dup = df.duplicated(subset=KEY).sum()
    if dup:
        raise AssertionError(
            f"{where}: {dup} duplicate composite keys in aggregate output")


def _l2_key_strings(l2_keys: set[tuple]) -> set[str]:
    return {"|".join(t) for t in l2_keys}


def _stream_filtered(stem: str, usecols: list[str],
                     l2_keys_str: set[str],
                     chunksize: int = 200_000,
                     validation_scope_id: str | None = None) -> pd.DataFrame:
    """Stream the raw CSV in chunks, keeping only rows whose composite key
    matches an L2 key. Used for L6 (has orphans). Other tables have no
    orphans (verified) so can use read_csv_full for simplicity.
    """
    kept: list[pd.DataFrame] = []
    reader_scope_id = None
    last_chunk = None
    for chunk in iter_csv_chunks(
        resolve_raw_path(stem), chunksize=chunksize, usecols=usecols,
        preserve_nonempty_token_columns=tuple(column for column in usecols if column not in KEY),
        validation_scope_id=(validation_scope_id
                             if current_strict_validation_trace() is not None else None),
    ):
        scope = reader_scope_for_frame(chunk)
        if scope is not None:
            reader_scope_id = scope.reader_scope_id
            last_chunk = chunk
        if validation_scope_id is not None and current_strict_validation_trace() is not None:
            selected = _select_reader_key_matches(
                chunk, key_columns=KEY, accepted_keys=l2_keys_str
            )
        else:
            # Preserve the non-provenance utility path while using the
            # reader-owned selection contract for supervised aggregation.
            a0 = chunk[KEY[0]].astype(str)
            a1 = chunk[KEY[1]].astype(str)
            a2 = chunk[KEY[2]].astype(str)
            a3 = chunk[KEY[3]].astype(str)
            mask = (a0 + "|" + a1 + "|" + a2 + "|" + a3).isin(l2_keys_str)
            selected = chunk.loc[mask].copy()
        if not selected.empty:
            kept.append(selected)
    result = (pd.concat(kept, ignore_index=True)
              if kept else pd.DataFrame(columns=usecols))
    if validation_scope_id is not None and current_strict_validation_trace() is not None:
        completed_scope = reader_scope_for_frame(last_chunk) if last_chunk is not None else None
        if (completed_scope is None or not completed_scope.complete
                or reader_scope_id is None):
            raise ValueError("filtered input reader did not complete its raw source scope")
        return _bind_reader_key_filtered_frame(
            result, source_reader_scope_id=reader_scope_id,
            logical_scope_id=validation_scope_id,
            source_ref=f"filtered:{Path(resolve_raw_path(stem)).resolve(strict=True).as_posix()}:l2_keyset",
            expected_row_count=len(result),
        )
    return result


def _read_filtered_full(
    stem: str, usecols: list[str], validation_scope_id: str | None = None
) -> pd.DataFrame:
    """Read the raw CSV in full (chunked under the hood). Safe for tables
    with no orphan keys. Returns a DataFrame with the requested columns.
    """
    parts = []
    input_scope_id = None
    last_chunk = None
    for chunk in iter_csv_chunks(
        resolve_raw_path(stem), chunksize=500_000, usecols=usecols,
        preserve_nonempty_token_columns=tuple(column for column in usecols if column not in KEY),
        validation_scope_id=(validation_scope_id
                             if current_strict_validation_trace() is not None else None),
    ):
        input_scope = reader_scope_for_frame(chunk)
        if input_scope is not None:
            input_scope_id = input_scope.reader_scope_id
            last_chunk = chunk
        parts.append(chunk)
    result = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=usecols)
    if validation_scope_id is not None and current_strict_validation_trace() is not None:
        input_scope = reader_scope_for_frame(last_chunk) if last_chunk is not None else None
        if (input_scope is None or not input_scope.complete
                or input_scope_id is None or len(result) != input_scope.expected_row_count):
            raise ValueError("CSV reader did not complete the declared validation scope")
        return _bind_derived_frame(
            result, source_reader_scope_id=input_scope_id,
            logical_scope_id=validation_scope_id,
            source_ref=input_scope.source_ref,
            expected_row_count=len(result), scope_kind="csv_full_materialized",
        )
    return result


def _presence(df: pd.DataFrame, prefix: str) -> pd.DataFrame:
    """Per-key record count + boolean record_present indicator."""
    g = (df.groupby(KEY, as_index=False, sort=False)
           .size()
           .rename(columns={"size": f"{prefix}_record_count"}))
    g[f"{prefix}_record_present"] = True
    return g


# ---------------------------------------------------------------------------
# L5 — Block 4 (other expenses)                 Decision D4. Vol II p.27
# ---------------------------------------------------------------------------

# Vol II: "electricity 511, fuel & lubricant 512, raw materials for own
# construction 513, ..., tools 521, rent payable on fixed assets 522, ...,
# total communication 541, banking/commission 542, insurance 543, ...,
# subtotal 549".
_L5_SUBTOTAL = 549
_L5_ITEM_511_ELECTRICITY = 511
_L5_ITEM_512_FUEL = 512
_L5_ITEM_522_RENT_FIXED_ASSETS = 522
_L5_ITEM_541_COMMUNICATION = 541
_L5_ITEM_542_BANKING = 542
_L5_ITEM_543_INSURANCE = 543


def aggregate_l5() -> pd.DataFrame:
    """L5 Block 4 'other expenses' aggregator.

    Features (all Rs.):
      - opex_total_rs                      Σ b4c3 over items ≠ 549
      - opex_electricity_rs                item 511
      - opex_fuel_rs                       item 512
      - opex_rental_fixed_assets_rs        item 522
      - opex_communication_rs              item 541
      - opex_banking_commission_rs         item 542
      - opex_insurance_rs                  item 543
      - opex_subtotal_crosscheck_rs        item 549 (audit)
      - opex_distinct_items_count          nunique(b4c2) over components
      - l5_record_present / l5_record_count
    """
    df = _read_filtered_full("asuseL5", KEY + ["b4c2", "b4c3"], "input:asuseL5")
    df["b4c2_int"] = strict_numeric_frame_column(df, field_name="b4c2", scope_id="input:asuseL5").astype("Int64")
    df["b4c3_num"] = strict_numeric_frame_column(df, field_name="b4c3", scope_id="input:asuseL5")

    is_component = df["b4c2_int"].notna() & (df["b4c2_int"] != _L5_SUBTOTAL)

    def _sum_for_item(item: int, newname: str) -> pd.DataFrame:
        return (df.loc[df["b4c2_int"] == item]
                  .groupby(KEY, as_index=False, sort=False)["b4c3_num"]
                  .sum(min_count=1)
                  .rename(columns={"b4c3_num": newname}))

    opex_total = (df.loc[is_component]
                    .groupby(KEY, as_index=False, sort=False)["b4c3_num"]
                    .sum(min_count=1)
                    .rename(columns={"b4c3_num": "opex_total_rs"}))
    e511 = _sum_for_item(_L5_ITEM_511_ELECTRICITY, "opex_electricity_rs")
    e512 = _sum_for_item(_L5_ITEM_512_FUEL, "opex_fuel_rs")
    e522 = _sum_for_item(_L5_ITEM_522_RENT_FIXED_ASSETS,
                          "opex_rental_fixed_assets_rs")
    e541 = _sum_for_item(_L5_ITEM_541_COMMUNICATION, "opex_communication_rs")
    e542 = _sum_for_item(_L5_ITEM_542_BANKING, "opex_banking_commission_rs")
    e543 = _sum_for_item(_L5_ITEM_543_INSURANCE, "opex_insurance_rs")
    sub = _sum_for_item(_L5_SUBTOTAL, "opex_subtotal_crosscheck_rs")
    cats = (df.loc[is_component]
              .groupby(KEY, as_index=False, sort=False)["b4c2_int"]
              .nunique()
              .rename(columns={"b4c2_int": "opex_distinct_items_count"}))
    presence = _presence(df, "l5")

    out = presence
    for part in (opex_total, e511, e512, e522, e541, e542, e543, sub, cats):
        out = out.merge(part, on=KEY, how="left")
    _validate_unique_keys(out, "aggregate_l5")
    return out


# ---------------------------------------------------------------------------
# L6 — Block 5 (receipts)                       Original seven. Vol II p.28.
# ---------------------------------------------------------------------------

def aggregate_l6(l2_keys: set[tuple]) -> pd.DataFrame:
    """L6 Block 5 'receipts' aggregator — with L2 inner-join filter.

    Features:
      - receipts_component_sum_rs           Σ b5c4 over components (item % 10 != 9)
      - receipts_subtotal_crosscheck_rs     Σ b5c4 over subtotals (item % 10 == 9)
      - receipts_distinct_items_count       nunique(b5c2) over components
      - l6_record_present / l6_record_count

    L6 is the ONE table with 32,806 orphan rows (16,403 keys with L1 svc=3
    non-surveyed casualties). Those rows are dropped here by inner-join on
    the L2 keyset. The orphans are preserved for audit in
    `data/interim/l6_orphan_rows.parquet`.
    """
    df = _stream_filtered("asuseL6", KEY + ["b5c2", "b5c4"],
                          _l2_key_strings(l2_keys),
                          validation_scope_id="filtered_input:asuseL6:l2_keyset")
    df["b5c2_int"] = strict_numeric_frame_column(
        df, field_name="b5c2", scope_id="filtered_input:asuseL6:l2_keyset"
    ).astype("Int64")
    df["b5c4_num"] = strict_numeric_frame_column(
        df, field_name="b5c4", scope_id="filtered_input:asuseL6:l2_keyset"
    )

    is_subtotal = (df["b5c2_int"].notna()) & (df["b5c2_int"] % 10 == 9)
    is_component = df["b5c2_int"].notna() & ~is_subtotal

    comp_sum = (df.loc[is_component]
                  .groupby(KEY, as_index=False, sort=False)["b5c4_num"]
                  .sum(min_count=1)
                  .rename(columns={"b5c4_num": "receipts_component_sum_rs"}))
    sub_sum = (df.loc[is_subtotal]
                 .groupby(KEY, as_index=False, sort=False)["b5c4_num"]
                 .sum(min_count=1)
                 .rename(columns={"b5c4_num": "receipts_subtotal_crosscheck_rs"}))
    items = (df.loc[is_component]
               .groupby(KEY, as_index=False, sort=False)["b5c2_int"]
               .nunique()
               .rename(columns={"b5c2_int": "receipts_distinct_items_count"}))
    presence = _presence(df, "l6")

    out = presence.merge(comp_sum, on=KEY, how="left") \
                  .merge(sub_sum, on=KEY, how="left") \
                  .merge(items, on=KEY, how="left")
    _validate_unique_keys(out, "aggregate_l6")
    return out


# ---------------------------------------------------------------------------
# L7 — Block 6 (other receipts; NOT export-specific)   Decision G8/D4.
# ---------------------------------------------------------------------------

_L7_COMPONENT_ITEMS = {731, 732, 733, 734, 735, 736, 737, 738, 741,
                        751, 752, 753, 754, 755}
_L7_SUBTOTAL_ITEMS = {749, 759}
_L7_PCT_ITEMS = {761, 762, 763, 764}


def aggregate_l7() -> pd.DataFrame:
    """L7 Block 6 'other receipts' aggregator.

    L7 has no orphan keys (verified in the structural audit). Feature
    names use 'other_receipts' — NOT 'export' — per decision G8.

    Features:
      - other_receipts_component_sum_rs         Σ b6c3 over components
      - grants_donations_component_sum_rs       Σ b6c3 over items 731-741 only
      - other_receipts_subtotal_crosscheck_rs   Σ b6c3 over subtotals {749, 759}
      - pct_receipts_761..764                   per-item percentage value (NOT summed with rupees)
      - l7_record_present / l7_record_count
    """
    df = _read_filtered_full("asuseL7", KEY + ["b6c2", "b6c3"], "input:asuseL7")
    df["b6c2_int"] = strict_numeric_frame_column(df, field_name="b6c2", scope_id="input:asuseL7").astype("Int64")
    df["b6c3_num"] = strict_numeric_frame_column(df, field_name="b6c3", scope_id="input:asuseL7")

    is_component = df["b6c2_int"].isin(_L7_COMPONENT_ITEMS)
    is_subtotal = df["b6c2_int"].isin(_L7_SUBTOTAL_ITEMS)
    is_grants = df["b6c2_int"].isin({731, 732, 733, 734, 735, 736, 737, 738, 741})

    comp = (df.loc[is_component]
              .groupby(KEY, as_index=False, sort=False)["b6c3_num"]
              .sum(min_count=1)
              .rename(columns={"b6c3_num": "other_receipts_component_sum_rs"}))
    grants = (df.loc[is_grants]
                .groupby(KEY, as_index=False, sort=False)["b6c3_num"]
                .sum(min_count=1)
                .rename(columns={"b6c3_num": "grants_donations_component_sum_rs"}))
    sub = (df.loc[is_subtotal]
             .groupby(KEY, as_index=False, sort=False)["b6c3_num"]
             .sum(min_count=1)
             .rename(columns={"b6c3_num": "other_receipts_subtotal_crosscheck_rs"}))

    parts = [comp, grants, sub]
    for item in _L7_PCT_ITEMS:
        pct = (df.loc[df["b6c2_int"] == item]
                 .groupby(KEY, as_index=False, sort=False)["b6c3_num"]
                 .sum(min_count=1)
                 .rename(columns={"b6c3_num": f"pct_receipts_{item}"}))
        parts.append(pct)
    presence = _presence(df, "l7")

    out = presence
    for p in parts:
        out = out.merge(p, on=KEY, how="left")
    _validate_unique_keys(out, "aggregate_l7")
    return out


# ---------------------------------------------------------------------------
# L8 — Block 7 (GVA/NVA calculation)             CORRECTED — was wrongly
# labelled as Block 12 inventories in prior reports.
# ---------------------------------------------------------------------------
# Vol II Block 7.1 (market establishments, item 209 != 1 AND 202b != 70100):
#   765 = intermediate consumption (total input)
#   766 = output (total of receipts from blocks 5/6)
#   769 = gross value added (766 - 765) [auto-calculated]
# Vol II Block 7.2 (non-market establishments, item 209 = 1 OR 202b = 70100):
#   771 = total output / value of services
#   772 = total emoluments (auto-populated from item 939,col.3 of L10)
#   773 = total input
#   774 = subtotal (771 + 772 or similar)
#   779 = net value added (774 - 773) [auto-calculated]
# Items 761-764 are "percentage of total receipts" components from Block 6
# that also surface in Block 7 as tagged lines — kept separately.

_L8_GVA_ITEMS = {765: "intermediate_consumption_market_rs",
                  766: "output_market_rs",
                  769: "gross_value_added_market_rs"}
_L8_NVA_ITEMS = {771: "taxes_on_production_rs",
                  772: "emoluments_non_market_rs",
                  773: "intermediate_consumption_non_market_rs",
                  774: "subtotal_non_market_rs",
                  779: "net_value_added_non_market_rs"}


def aggregate_l8() -> pd.DataFrame:
    """L8 Block 7 GVA/NVA aggregator.

    One row per establishment with GVA and NVA items. Items 761-764
    (percentages) are retained as audit columns `pct_block7_761..764`.

    Features:
      - gross_value_added_market_rs (item 769; = 766 - 765 exactly for 100% of reporters)
      - output_market_rs (item 766)
      - intermediate_consumption_market_rs (item 765)
      - taxes_on_production_rs (item 771; Vol II p.33: "taxes on production
        (stamp duty, recurrent taxes on land/buildings, business/professional
        license fees, permits, entry tax, road tax, PUC fees, etc.)")
      - emoluments_non_market_rs (item 772; non-market only)
      - intermediate_consumption_non_market_rs (item 773; non-market only)
      - subtotal_non_market_rs (item 774; non-market only)
      - net_value_added_non_market_rs (item 779; = 774 - 773 exactly for 100% of reporters)
      - pct_block7_761 .. pct_block7_764
      - l8_record_present / l8_record_count

    Full-scan distribution (verified 2026-11-08 across 2,459,852 raw rows):
      - 708,177 establishments report the market triple 765/766/769 (GVA = 766 - 765 exactly)
      - 4,474 establishments report the full non-market group 771-779 (NVA = 774 - 773 exactly;
        these are exactly the set with Vol II non-market flag b2i209=1 OR b2i202b=70100)
      - 304,011 market establishments also report item 771 (taxes on production).
    """
    df = _read_filtered_full("asuseL8",
                              KEY + ["b7pt1b7pt2c2", "b7pt1b7pt2c3"],
                              "input:asuseL8")
    df["item_int"] = strict_numeric_frame_column(
        df, field_name="b7pt1b7pt2c2", scope_id="input:asuseL8"
    ).astype("Int64")
    df["val"] = strict_numeric_frame_column(
        df, field_name="b7pt1b7pt2c3", scope_id="input:asuseL8"
    )

    parts: list[pd.DataFrame] = []
    for item, newname in {**_L8_GVA_ITEMS, **_L8_NVA_ITEMS}.items():
        p = (df.loc[df["item_int"] == item]
               .groupby(KEY, as_index=False, sort=False)["val"]
               .sum(min_count=1)
               .rename(columns={"val": newname}))
        parts.append(p)
    for item in (761, 762, 763, 764):
        p = (df.loc[df["item_int"] == item]
               .groupby(KEY, as_index=False, sort=False)["val"]
               .sum(min_count=1)
               .rename(columns={"val": f"pct_block7_{item}"}))
        parts.append(p)
    presence = _presence(df, "l8")

    out = presence
    for p in parts:
        out = out.merge(p, on=KEY, how="left")
    _validate_unique_keys(out, "aggregate_l8")
    return out


# ---------------------------------------------------------------------------
# L9 — Block 8 (employment headcount)           Items 781-793. Vol II p.33.
# ---------------------------------------------------------------------------
# Vol II Block 8:
#   781 working owner
#   782 formal hired worker
#   783 informal hired worker
#   784 unpaid family member / apprentice / helper
#   785 other workers
#   789 sub-total 781..785 [SUBTOTAL — do not re-sum]
#   791 persons working voluntarily without remuneration
#   792 persons employed through contractors
#   793 active members of SHGs
# Columns in L9:
#   b8c2 = item code
#   b8c3..b8c5 = full-time male/female/transgender count
#   b8c6..b8c8 = part-time male/female/transgender count
#   b8c9 = total (sum of cols 3-8 for the item)

_L9_HEADLINE_SUBTOTAL = 789
_L9_WORKER_ITEMS = {781: "employment_working_owners",
                     782: "employment_formal_hired",
                     783: "employment_informal_hired",
                     784: "employment_unpaid_family",
                     785: "employment_other_workers"}
_L9_EXTRA_ITEMS = {791: "employment_voluntary",
                    792: "employment_contractor_based",
                    793: "employment_shg_members"}


def aggregate_l9() -> pd.DataFrame:
    """L9 Block 8 employment aggregator.

    Features:
      - employment_total_headcount        prefer item 789; fallback Σ b8c9 over 781-785
      - employment_working_owners         item 781 b8c9
      - employment_formal_hired           item 782 b8c9
      - employment_informal_hired         item 783 b8c9
      - employment_unpaid_family          item 784 b8c9
      - employment_other_workers          item 785 b8c9
      - employment_voluntary              item 791 b8c9
      - employment_contractor_based       item 792 b8c9
      - employment_shg_members            item 793 b8c9
      - employment_male_count / _female_count / _transgender_count (audit, from cols 3+6, 4+7, 5+8 on items 781-785)
      - employment_full_time_count / _part_time_count (audit)
      - l9_record_present / l9_record_count
    """
    cols = KEY + [f"b8c{i}" for i in range(2, 10)]
    df = _read_filtered_full("asuseL9", cols, "input:asuseL9")
    df["item_int"] = strict_numeric_frame_column(df, field_name="b8c2", scope_id="input:asuseL9").astype("Int64")
    for c in ("b8c3", "b8c4", "b8c5", "b8c6", "b8c7", "b8c8", "b8c9"):
        df[c + "_num"] = strict_numeric_frame_column(df, field_name=c, scope_id="input:asuseL9")

    def _b8c9_of(item: int, newname: str) -> pd.DataFrame:
        return (df.loc[df["item_int"] == item]
                  .groupby(KEY, as_index=False, sort=False)["b8c9_num"]
                  .sum(min_count=1)
                  .rename(columns={"b8c9_num": newname}))

    parts: list[pd.DataFrame] = []
    total_789 = _b8c9_of(_L9_HEADLINE_SUBTOTAL,
                          "employment_total_from_789")
    comp_items = list(_L9_WORKER_ITEMS.keys())
    total_fallback = (df.loc[df["item_int"].isin(comp_items)]
                        .groupby(KEY, as_index=False, sort=False)["b8c9_num"]
                        .sum(min_count=1)
                        .rename(columns={"b8c9_num": "employment_total_from_components"}))
    headline = total_789.merge(total_fallback, on=KEY, how="outer")
    headline["employment_total_headcount"] = headline[
        "employment_total_from_789"].fillna(
            headline["employment_total_from_components"])
    parts.append(headline)

    for item, newname in {**_L9_WORKER_ITEMS, **_L9_EXTRA_ITEMS}.items():
        parts.append(_b8c9_of(item, newname))

    scope = df[df["item_int"].isin(comp_items)].copy()
    scope["male_total"] = scope[["b8c3_num", "b8c6_num"]].sum(
        axis=1, min_count=1)
    scope["female_total"] = scope[["b8c4_num", "b8c7_num"]].sum(
        axis=1, min_count=1)
    scope["tg_total"] = scope[["b8c5_num", "b8c8_num"]].sum(
        axis=1, min_count=1)
    scope["ft_total"] = scope[["b8c3_num", "b8c4_num", "b8c5_num"]].sum(
        axis=1, min_count=1)
    scope["pt_total"] = scope[["b8c6_num", "b8c7_num", "b8c8_num"]].sum(
        axis=1, min_count=1)
    audit = (scope.groupby(KEY, as_index=False, sort=False)
                  .agg(employment_male_count=("male_total", "sum"),
                        employment_female_count=("female_total", "sum"),
                        employment_transgender_count=("tg_total", "sum"),
                        employment_full_time_count=("ft_total", "sum"),
                        employment_part_time_count=("pt_total", "sum")))
    parts.append(audit)
    presence = _presence(df, "l9")

    out = presence
    for p in parts:
        out = out.merge(p, on=KEY, how="left")
    _validate_unique_keys(out, "aggregate_l9")
    return out


# ---------------------------------------------------------------------------
# L10 — Block 9 (compensation to workers)        Items 901-939. Vol II p.36.
# ---------------------------------------------------------------------------
# Block 9 (compensation):
#   901 = cash & kind — working owner
#   902 = cash & kind — formal hired worker
#   903 = cash & kind — informal hired worker
#   909 = sub-total 901..903 (cash/kind total)
#   911 = social security — working owner
#   912 = social security — formal hired worker
#   919 = sub-total 911..912
#   929 = employer's contribution to canteen/health/childcare
#   939 = total emoluments (909 + 919 + 929) [GRAND TOTAL]
# Columns: b9c2 = item no., b8c3 = value (header is misleading; by data).

_L10_COMPONENTS_CASHKIND = {901, 902, 903}
_L10_COMPONENTS_SOCSEC = {911, 912}
_L10_SUBTOTALS = {909, 919, 939}
_L10_GRAND_TOTAL = 939


def aggregate_l10() -> pd.DataFrame:
    """L10 Block 9 compensation-to-workers aggregator.

    Features:
      - compensation_total_rs                     prefer item 939; fallback Σ over {909, 919, 929} or components
      - compensation_cash_kind_rs                 item 909 (or Σ 901-903)
      - compensation_social_security_rs           item 919 (or Σ 911-912)
      - compensation_welfare_rs                   item 929
      - compensation_working_owner_cash_rs        item 901
      - compensation_formal_hired_cash_rs         item 902
      - compensation_informal_hired_cash_rs       item 903
      - compensation_distinct_items_count         nunique over components
      - l10_record_present / l10_record_count
    """
    df = _read_filtered_full("asuseL10", KEY + ["b9c2", "b8c3"], "input:asuseL10")
    df["item_int"] = strict_numeric_frame_column(df, field_name="b9c2", scope_id="input:asuseL10").astype("Int64")
    df["val"] = strict_numeric_frame_column(df, field_name="b8c3", scope_id="input:asuseL10")

    def _item(item: int, newname: str) -> pd.DataFrame:
        return (df.loc[df["item_int"] == item]
                  .groupby(KEY, as_index=False, sort=False)["val"]
                  .sum(min_count=1)
                  .rename(columns={"val": newname}))

    total_939 = _item(_L10_GRAND_TOTAL, "compensation_total_from_939")
    comp_items = _L10_COMPONENTS_CASHKIND | _L10_COMPONENTS_SOCSEC | {929}
    total_fallback = (df.loc[df["item_int"].isin(comp_items)]
                        .groupby(KEY, as_index=False, sort=False)["val"]
                        .sum(min_count=1)
                        .rename(columns={"val":
                                            "compensation_total_from_components"}))
    total = total_939.merge(total_fallback, on=KEY, how="outer")
    total["compensation_total_rs"] = total[
        "compensation_total_from_939"].fillna(
            total["compensation_total_from_components"])

    parts: list[pd.DataFrame] = [total]
    parts.append(_item(909, "compensation_cash_kind_rs"))
    parts.append(_item(919, "compensation_social_security_rs"))
    parts.append(_item(929, "compensation_welfare_rs"))
    parts.append(_item(901, "compensation_working_owner_cash_rs"))
    parts.append(_item(902, "compensation_formal_hired_cash_rs"))
    parts.append(_item(903, "compensation_informal_hired_cash_rs"))
    cats = (df.loc[df["item_int"].isin(comp_items)]
              .groupby(KEY, as_index=False, sort=False)["item_int"]
              .nunique()
              .rename(columns={"item_int":
                                 "compensation_distinct_items_count"}))
    parts.append(cats)
    presence = _presence(df, "l10")

    out = presence
    for p in parts:
        out = out.merge(p, on=KEY, how="left")
    _validate_unique_keys(out, "aggregate_l10")
    return out


# ---------------------------------------------------------------------------
# L11 — Block 10 (fixed assets)   Stage 2.1 corrections.
# ---------------------------------------------------------------------------
# Vol II p.35 [10] column header and item list (VERIFIED EMPIRICALLY in Stage 3):
#   b10c2 = item no.
#   b10c3 = market value of assets (Rs.) at last date — OWNED
#   b10c4 = market value of assets (Rs.) at last date — HIRED
#   b10c5 = Net additions to owned assets during last 365 days (may be negative)
#   b10c6 = Rent / rental payable on hired assets for the reference period (FLOW)
# Items:
#   1001 = land (NOT part of 1019)
#   1002 = building
#   1003 = plant and machinery
#   1004 = transport equipment
#   1005 = furniture & fixtures
#   1006 = software and database
#   1007 = information, computer and telecommunications equipment
#   1008 = tools and other fixed assets (COMPONENT, not a subtotal)
#   1011 = capital work in progress (COMPONENT of 1019; NOT depreciation)
#   1012 = land improvement (COMPONENT of 1019; NOT depreciation)
#   1019 = total (items 1002..1012); verified exact on 698,188 reporters, max 0 Rs.
# Block 10 has NO depreciation items and NO subtotals other than 1019.

_L11_COMPONENTS_1019 = {1002, 1003, 1004, 1005, 1006, 1007, 1008, 1011, 1012}
_L11_LAND = 1001
_L11_GRAND_TOTAL = 1019


def aggregate_l11() -> pd.DataFrame:
    """L11 Block 10 fixed-assets aggregator (Stage 2.1 Vol II-corrected).

    Component set for 1019 reconciliation and all four value-column sums:
    {1002, 1003, 1004, 1005, 1006, 1007, 1008, 1011, 1012}. Item 1001 (land)
    is tracked separately (Vol II excludes it from 1019).

    Features (all Rs.):
      - fixed_assets_owned_market_value_rs            prefer 1019; fallback Σ(1002..1012) b10c3
      - fixed_assets_owned_market_value_rs_from_1019  audit
      - fixed_assets_owned_market_value_rs_from_components  audit
      - fixed_assets_hired_market_value_rs            Σ(1002..1012) b10c4
      - fixed_assets_net_additions_owned_rs           Σ(1002..1012) b10c5
      - fixed_assets_rent_payable_hired_rs            Σ(1002..1012) b10c6
      - fixed_assets_land_owned_market_value_rs       b10c3 at item 1001
      - fixed_assets_land_hired_market_value_rs       b10c4 at item 1001
      - fixed_assets_land_rent_payable_rs             b10c6 at item 1001
      - fixed_assets_distinct_categories              nunique(b10c2) over {1001..1012}
      - l11_record_present / l11_record_count

    Removed vs Stage 2: `fixed_assets_depreciation_rs` (items 1011/1012 are
    capital-work-in-progress and land-improvement, not depreciation).

    Implementation: streaming / chunked read + per-chunk groupby, so the
    full L11 CSV (278 MB, ~4.1M rows) never sits in memory at once.
    """
    import gc as _gc
    cols_in = KEY + ["b10c2", "b10c3", "b10c4", "b10c5", "b10c6"]
    comp_set = _L11_COMPONENTS_1019
    land = _L11_LAND
    grand = _L11_GRAND_TOTAL
    val_cols = ("b10c3_num", "b10c4_num", "b10c5_num", "b10c6_num")

    # Accumulators as plain dicts: key_tuple -> partial sum (float).
    # Using Python dicts avoids repeated pandas merges which blow up memory.
    acc_comp = {vc: {} for vc in val_cols}   # Sigma over components (1002..1012)
    acc_land = {vc: {} for vc in val_cols}   # at item 1001 only
    acc_1019 = {}                            # at item 1019, b10c3
    # Distinct categories: track a bitmask per key (bits 0..11 => items 1001..1012 presence)
    item_to_bit = {it: i for i, it in enumerate(sorted({_L11_LAND} | comp_set))}
    acc_bits = {}
    acc_rec_count = {}

    def _add_dict(acc_dict, key_tup, val):
        if val is None or pd.isna(val):
            return
        prev = acc_dict.get(key_tup)
        if prev is None:
            acc_dict[key_tup] = float(val)
        else:
            acc_dict[key_tup] = prev + float(val)

    for chunk in iter_csv_chunks(
        resolve_raw_path("asuseL11"), chunksize=200_000, usecols=cols_in,
        preserve_nonempty_token_columns=tuple(column for column in cols_in if column not in KEY),
        validation_scope_id=("input:asuseL11"
                             if current_strict_validation_trace() is not None else None),
    ):
        chunk["item_int"] = strict_numeric_frame_column(
            chunk, field_name="b10c2", scope_id="input:asuseL11"
        ).astype("Int64")
        for c in ("b10c3", "b10c4", "b10c5", "b10c6"):
            chunk[c + "_num"] = strict_numeric_frame_column(
                chunk, field_name=c, scope_id="input:asuseL11"
            )

        # Materialise per-row key tuples ONCE
        keys = list(zip(chunk["fsu"].astype(str),
                         chunk["segno"].astype(str),
                         chunk["sss"].astype(str),
                         chunk["estno"].astype(str)))
        items = chunk["item_int"].to_list()

        for vc in val_cols:
            vals = chunk[vc].to_list()
            for k, it, v in zip(keys, items, vals):
                if pd.isna(it):
                    continue
                it_i = int(it)
                if it_i in comp_set:
                    _add_dict(acc_comp[vc], k, v)
                if it_i == land:
                    _add_dict(acc_land[vc], k, v)
                if vc == "b10c3_num" and it_i == grand:
                    _add_dict(acc_1019, k, v)

        # Bitmask + record count
        for k, it in zip(keys, items):
            acc_rec_count[k] = acc_rec_count.get(k, 0) + 1
            if pd.isna(it):
                continue
            it_i = int(it)
            bit = item_to_bit.get(it_i)
            if bit is not None:
                acc_bits[k] = acc_bits.get(k, 0) | (1 << bit)

        del chunk, keys, items; _gc.collect()

    # Convert dict accumulators to a DataFrame
    all_keys = sorted(acc_rec_count.keys())
    key_df = pd.DataFrame(all_keys, columns=KEY)
    out = key_df.copy()
    out["l11_record_count"] = [acc_rec_count[k] for k in all_keys]
    out["l11_record_present"] = True

    out["fixed_assets_owned_market_value_rs_from_1019"] = [
        acc_1019.get(k) for k in all_keys]
    out["fixed_assets_owned_market_value_rs_from_components"] = [
        acc_comp["b10c3_num"].get(k) for k in all_keys]
    out["fixed_assets_owned_market_value_rs"] = (
        out["fixed_assets_owned_market_value_rs_from_1019"]
        .fillna(out["fixed_assets_owned_market_value_rs_from_components"]))

    out["fixed_assets_hired_market_value_rs"] = [
        acc_comp["b10c4_num"].get(k) for k in all_keys]
    out["fixed_assets_net_additions_owned_rs"] = [
        acc_comp["b10c5_num"].get(k) for k in all_keys]
    out["fixed_assets_rent_payable_hired_rs"] = [
        acc_comp["b10c6_num"].get(k) for k in all_keys]

    out["fixed_assets_land_owned_market_value_rs"] = [
        acc_land["b10c3_num"].get(k) for k in all_keys]
    out["fixed_assets_land_hired_market_value_rs"] = [
        acc_land["b10c4_num"].get(k) for k in all_keys]
    out["fixed_assets_land_rent_payable_rs"] = [
        acc_land["b10c6_num"].get(k) for k in all_keys]

    # Distinct categories from the bitmask
    out["fixed_assets_distinct_categories"] = [
        bin(acc_bits.get(k, 0)).count("1") for k in all_keys]

    _validate_unique_keys(out, "aggregate_l11")
    _gc.collect()
    return out


# ---------------------------------------------------------------------------
# L12 — Block 11 + 11.1 (loans outstanding + advanced)   Decision D2.
# ---------------------------------------------------------------------------
# Block 11 outstanding:
#   1101-1113 sources (components)
#   1119 = subtotal 1101..1113 (OUTSTANDING grand total)
#   1120 = collateral/subsidized CODE (1,2,3) — NOT a loan amount
# Block 11.1 advanced by establishment:
#   1121 = loans advanced to Households
#   1122 = loans advanced to Others
#   1129 = total 1121 + 1122 (ADVANCED total, NOT outstanding)

_L12_OUT_COMPONENTS = {1101, 1102, 1103, 1104, 1105, 1106, 1107, 1108,
                        1111, 1112, 1113}
_L12_OUT_SUBTOTAL = 1119
_L12_FLAG_ITEM = 1120
_L12_ADV_COMPONENTS = {1121, 1122}
_L12_ADV_SUBTOTAL = 1129


def aggregate_l12() -> pd.DataFrame:
    """L12 Block 11 + 11.1 loans aggregator (CORRECTED).

    Features:
      - outstanding_loan_total_rs                     prefer item 1119; fallback Σ over 1101-1113
      - outstanding_loan_interest_total_rs            Σ b11c4 over 1101-1113
      - loans_source_count                            nunique(b11c2) over 1101-1113 ONLY (1120 excluded)
      - loans_collateral_free_or_subsidized_any       bool: any row with item=1120 and b11c3 in {1, 2}
      - loans_advanced_total_rs                       prefer item 1129; fallback Σ over 1121-1122
      - loans_advanced_interest_total_rs              Σ b11c4 over 1121-1122
      - l12_record_present / l12_record_count

    Item 1120 is explicitly excluded from all monetary sums (its b11c3
    holds a code 1/2/3, not a rupee value).
    """
    df = _read_filtered_full("asuseL12", KEY + ["b11c2", "b11c3", "b11c4"], "input:asuseL12")
    df["item_int"] = strict_numeric_frame_column(df, field_name="b11c2", scope_id="input:asuseL12").astype("Int64")
    df["b11c3_num"] = strict_numeric_frame_column(df, field_name="b11c3", scope_id="input:asuseL12")
    df["b11c4_num"] = strict_numeric_frame_column(df, field_name="b11c4", scope_id="input:asuseL12")

    out_sub = (df.loc[df["item_int"] == _L12_OUT_SUBTOTAL]
                 .groupby(KEY, as_index=False, sort=False)["b11c3_num"]
                 .sum(min_count=1)
                 .rename(columns={"b11c3_num":
                                     "outstanding_loan_total_from_1119"}))
    out_fall = (df.loc[df["item_int"].isin(_L12_OUT_COMPONENTS)]
                  .groupby(KEY, as_index=False, sort=False)["b11c3_num"]
                  .sum(min_count=1)
                  .rename(columns={"b11c3_num":
                                     "outstanding_loan_total_from_components"}))
    out_merged = out_sub.merge(out_fall, on=KEY, how="outer")
    out_merged["outstanding_loan_total_rs"] = out_merged[
        "outstanding_loan_total_from_1119"].fillna(
            out_merged["outstanding_loan_total_from_components"])

    out_int = (df.loc[df["item_int"].isin(_L12_OUT_COMPONENTS)]
                 .groupby(KEY, as_index=False, sort=False)["b11c4_num"]
                 .sum(min_count=1)
                 .rename(columns={"b11c4_num":
                                     "outstanding_loan_interest_total_rs"}))
    source_count = (df.loc[df["item_int"].isin(_L12_OUT_COMPONENTS)]
                      .groupby(KEY, as_index=False, sort=False)["item_int"]
                      .nunique()
                      .rename(columns={"item_int": "loans_source_count"}))

    flag_df = df.loc[df["item_int"] == _L12_FLAG_ITEM].copy()
    flag_df["any_concessional"] = flag_df["b11c3_num"].isin([1, 2])
    flag_agg = (flag_df.groupby(KEY, as_index=False, sort=False)["any_concessional"]
                        .any()
                        .rename(columns={"any_concessional":
                                            "loans_collateral_free_or_subsidized_any"}))

    adv_sub = (df.loc[df["item_int"] == _L12_ADV_SUBTOTAL]
                 .groupby(KEY, as_index=False, sort=False)["b11c3_num"]
                 .sum(min_count=1)
                 .rename(columns={"b11c3_num": "loans_advanced_from_1129"}))
    adv_fall = (df.loc[df["item_int"].isin(_L12_ADV_COMPONENTS)]
                  .groupby(KEY, as_index=False, sort=False)["b11c3_num"]
                  .sum(min_count=1)
                  .rename(columns={"b11c3_num": "loans_advanced_from_components"}))
    adv_merged = adv_sub.merge(adv_fall, on=KEY, how="outer")
    adv_merged["loans_advanced_total_rs"] = adv_merged[
        "loans_advanced_from_1129"].fillna(
            adv_merged["loans_advanced_from_components"])

    adv_int = (df.loc[df["item_int"].isin(_L12_ADV_COMPONENTS)]
                 .groupby(KEY, as_index=False, sort=False)["b11c4_num"]
                 .sum(min_count=1)
                 .rename(columns={"b11c4_num":
                                     "loans_advanced_interest_total_rs"}))
    presence = _presence(df, "l12")

    out = presence
    for p in (out_merged, out_int, source_count, flag_agg, adv_merged, adv_int):
        out = out.merge(p, on=KEY, how="left")
    _validate_unique_keys(out, "aggregate_l12")
    return out


# ---------------------------------------------------------------------------
# L15 — Block 13 (ICT use)   Decision D4/D9. One row per key (45.2% cov).
# ---------------------------------------------------------------------------

_L15_BINARY_ITEMS = {
    "b13i1301": "ict_has_web_presence",
    "b13i1302": "ict_has_intranet",
    "b13i1303": "ict_received_orders_internet",
    "b13i1304": "ict_placed_orders_internet",
    "b13i1305": "ict_connection_narrowband",
    "b13i1306": "ict_connection_fixed_broadband",
    "b13i1307": "ict_connection_mobile_broadband",
    "b13i1308": "ict_has_lan",
    "b13i1309": "ict_has_extranet",
    "b13i1311": "ict_item_1311",
    "b13i1312": "ict_item_1312",
    "b13i1313": "ict_item_1313",
    "b13i1314": "ict_item_1314",
    "b13i1315": "ict_item_1315",
    "b13i1316": "ict_item_1316",
    "b13i1317": "ict_item_1317",
    "b13i1318": "ict_item_1318",
    "b13i1319": "ict_item_1319",
    "b13i1321": "ict_recruitment_via_internet",
    "b13i1322": "ict_staff_training",
    "b13i1323": "ict_item_1323",
    "b13i1324": "ict_item_1324",
    # b13i1325 and b13i1326 are EXCLUDED per decision D9 (PROVISIONAL).
}


def aggregate_l15() -> pd.DataFrame:
    """L15 Block 13 ICT aggregator — one row per key already.

    Features: 22 binary indicators (1 = yes, 2 = no → True/False;
    others preserved as NaN). Items 1325, 1326 are excluded (D9).
    """
    cols = KEY + list(_L15_BINARY_ITEMS.keys())
    df = _read_filtered_full("asuseL15", cols, "input:asuseL15")

    out = df[KEY].copy()
    for src, dst in _L15_BINARY_ITEMS.items():
        raw = strict_numeric_frame_column(df, field_name=src, scope_id="input:asuseL15").astype("Int64")
        # 1 → True; 2 → False; anything else (0, NaN) → NA.
        result = pd.Series(pd.NA, index=raw.index, dtype="boolean")
        result[raw == 1] = True
        result[raw == 2] = False
        out[dst] = result
    out["l15_record_present"] = True
    _validate_unique_keys(out, "aggregate_l15")
    return out


# ---------------------------------------------------------------------------
# L3 — reference period (1 row per establishment; just a direct merge)
# ---------------------------------------------------------------------------

def load_l3() -> pd.DataFrame:
    """L3 is 1:1 with L2. Returns the full L3 DataFrame ready for merge."""
    df = read_csv_safe(resolve_raw_path("asuseL3"))
    _validate_unique_keys(df, "load_l3")
    return df


# ---------------------------------------------------------------------------
# L2-derived features
# ---------------------------------------------------------------------------

OWNERSHIP_MAP = {
    1: "PROPRIETARY", 2: "PROPRIETARY", 3: "PROPRIETARY",
    4: "PARTNERSHIP_SAME_HOUSEHOLD",
    5: "PARTNERSHIP_OTHER_HOUSEHOLDS",
    6: "SHG",
    7: "SOCIETY_TRUST_ASSOCIATION",
    8: "COOPERATIVE",
    9: "OTHER",
}
SURVEY_YEAR = 2025


def derive_l2_features(l2: pd.DataFrame) -> pd.DataFrame:
    """Compute ownership_form, is_exporter, tenure, and b2i215 validity flag.

    Decision D3: b2i215 = 2026 → NaN for tenure (outside survey window).
    An audit column `b2i215_invalid_year_flag` records WHY tenure is NaN
    so the raw observation stays diagnosable:
        'valid', 'nan_raw', 'zero', 'pre_1900', 'post_2025', 'other_invalid'
    """
    out = l2[KEY].copy()

    own_int = strict_numeric_frame_column(l2, field_name="b2i204", scope_id="artifact:l2_base").astype("Int64")
    out["ownership_form"] = own_int.map(OWNERSHIP_MAP).astype("string")

    exp_int = strict_numeric_frame_column(l2, field_name="b2i220", scope_id="artifact:l2_base").astype("Int64")
    is_exp = pd.Series(pd.NA, index=l2.index, dtype="boolean")
    is_exp[exp_int == 1] = True
    is_exp[exp_int == 2] = False
    out["is_exporter"] = is_exp

    yr = strict_numeric_frame_column(l2, field_name="b2i215", scope_id="artifact:l2_base")
    valid = yr.notna() & (yr >= 1900) & (yr <= SURVEY_YEAR)
    tenure = (SURVEY_YEAR - yr).astype("Float64")
    tenure[~valid] = pd.NA
    out["tenure_under_current_owner_at_location"] = tenure

    flag = pd.Series("valid", index=l2.index, dtype="string")
    flag[yr.isna()] = "nan_raw"
    flag[yr == 0] = "zero"
    flag[(yr > 0) & (yr < 1900)] = "pre_1900"
    flag[yr > SURVEY_YEAR] = "post_2025"
    flag[~valid & flag.eq("valid")] = "other_invalid"
    out["b2i215_invalid_year_flag"] = flag

    return out
