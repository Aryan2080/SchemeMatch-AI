"""Stage 4 Phase 2 - build candidate feature matrices.

Per the 2026-11-09 authorization, produces FIVE separate parquet files under
`data/processed/feature_selection/`:

  1. candidate_matrix_general.parquet     - general-population features
  2. candidate_matrix_hwe_compensation.parquet - HWE compensation feature view
  3. candidate_matrix_ict_detailed.parquet  - 22 L15 ICT indicators (digitalization family)
  4. candidate_matrix_loans.parquet         - outstanding loan + related features
  5. candidate_matrix_non_market.parquet    - NVA and emoluments (non-market subset)

The canonical Stage 2.2 master is NOT modified.
No auto-imputation. NaN preserved everywhere.
"""
from __future__ import annotations
import gc
import io
import os
import sys
import json
from pathlib import Path

os.environ.setdefault("TMP", r"D:/Unsupervised/.tmp")
os.environ.setdefault("OMP_NUM_THREADS", "1")

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
pa.set_cpu_count(1)
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from schememmatch.preprocessing import (
    log1p_nonneg, signed_log1p, sqrt_nonneg, identity,
    onehot_nullable, binary_from_code,
)
from schememmatch.nic_sections import nic_division_to_section, NIC_SECTION_LABEL
from schememmatch.activity_groups import ACTIVITY_FLAGS, ACTIVITY_GROUPS
from schememmatch.logging_utils import get_logger

log = get_logger("stage4_phase2")
MASTER = Path(r"D:/Unsupervised/data/processed/master_establishment.parquet")
OUT_DIR = Path(r"D:/Unsupervised/data/processed/feature_selection")
OUT_DIR.mkdir(parents=True, exist_ok=True)
L2_ROW_COUNT = 712_651
KEY = ["fsu", "segno", "sss", "estno"]


def _save(df: pd.DataFrame, name: str) -> Path:
    p = OUT_DIR / name
    df.to_parquet(p, engine="pyarrow", compression="zstd", index=False)
    log.info("wrote %s (%d rows x %d cols)", p, len(df), df.shape[1])
    return p


def _read_cols(cols: list[str]) -> pd.DataFrame:
    """Load only the needed columns from the canonical master."""
    return pq.read_table(MASTER, columns=cols).to_pandas()


# ---------------------------------------------------------------------------
# 1. General-population candidate matrix
# ---------------------------------------------------------------------------

def build_general_matrix() -> pd.DataFrame:
    log.info("Building general-population candidate matrix ...")
    needed = KEY + [
        # Core numerical (always evaluated)
        "opex_total_rs",
        "receipts_component_sum_rs",
        "gross_value_added_market_rs",
        "employment_total_headcount",
        "fixed_assets_owned_market_value_rs",
        "tenure_under_current_owner_at_location",
        # Conditional numerical (NaN preserved)
        "fixed_assets_hired_market_value_rs",
        "fixed_assets_net_additions_owned_rs",
        # Additional numerical (approved to evaluate)
        "b2i208",   # count of other economic activities
        "b2i217",   # months operated
        "b2i218",   # hours per day
        # Structural derived
        "ownership_form",
        "is_exporter",
        # Core categorical (Phase 1 §E first list)
        "b2i201",   # mixed activity
        "b2i209",   # non-profit status
        "b2i211",   # banking access
        "b2i213",   # establishment type
        "b2i216",   # nature of operation
        "b2i219",   # audited books
        "b2i222",   # computer use
        "b2i223",   # internet use
        "b2i227",   # any registration
        # Conditional categorical
        "b2i210",   # NPISH (parent-child skip on b2i209)
        "b2i212",   # location of establishment
        "b2i228",   # registration categories
        "b2i229",
        "b2i230",
        "b2i231",
        "b2i232",
        "b2i233",
        # NIC source (for section derivation)
        "b2i202a",
        # Activity flags (14) - needed to derive 5 groups
        *ACTIVITY_FLAGS.keys(),
    ]
    df = _read_cols(needed)
    assert len(df) == L2_ROW_COUNT
    out = df[KEY].copy()

    # ---- Numerical transformations ----
    log.info("  numerical transforms ...")
    # Core non-negative monetary
    out["opex_total_rs_log1p"] = log1p_nonneg(df["opex_total_rs"])
    out["receipts_component_sum_rs_log1p"] = log1p_nonneg(df["receipts_component_sum_rs"])
    out["employment_total_headcount_log1p"] = log1p_nonneg(df["employment_total_headcount"])
    out["fixed_assets_owned_market_value_rs_log1p"] = log1p_nonneg(
        df["fixed_assets_owned_market_value_rs"])
    # GVA has legitimate negatives (losses)
    out["gross_value_added_market_rs_signedlog"] = signed_log1p(
        df["gross_value_added_market_rs"])
    # Tenure: offer BOTH raw AND sqrt per authorization "compare raw vs sqrt"
    out["tenure_years_raw"] = identity(df["tenure_under_current_owner_at_location"])
    out["tenure_years_sqrt"] = sqrt_nonneg(df["tenure_under_current_owner_at_location"])
    # Conditional (NaN preserved)
    out["fixed_assets_hired_market_value_rs_log1p"] = log1p_nonneg(
        df["fixed_assets_hired_market_value_rs"])
    out["fixed_assets_net_additions_owned_rs_signedlog"] = signed_log1p(
        df["fixed_assets_net_additions_owned_rs"])
    # Additional (evaluation set)
    out["count_other_activities_log1p"] = log1p_nonneg(df["b2i208"])
    out["months_operated_raw"] = identity(df["b2i217"])
    out["hours_per_day_raw"] = identity(df["b2i218"])

    # ---- Structural derived ----
    log.info("  structural derived ...")
    # ownership_form one-hot (7 levels)
    ownership_cats = ["PROPRIETARY", "PARTNERSHIP_SAME_HOUSEHOLD",
                       "PARTNERSHIP_OTHER_HOUSEHOLDS", "SHG",
                       "SOCIETY_TRUST_ASSOCIATION", "COOPERATIVE", "OTHER"]
    ohe = onehot_nullable(df["ownership_form"], prefix="ownership",
                           categories=ownership_cats)
    out = pd.concat([out, ohe], axis=1)
    # is_exporter - already nullable boolean; cast to Int8 (True=1, False=0, NA=NaN)
    ie = df["is_exporter"].astype("boolean")
    out["is_exporter"] = ie.map({True: 1, False: 0}).astype("Int8")

    # ---- Core categorical (one-hot) ----
    log.info("  core categorical one-hots ...")
    for col, cats in [
        ("b2i201",  [1, 2]),
        ("b2i209",  [1, 2, 3]),
        ("b2i211",  [1, 2, 3]),
        ("b2i213",  [1, 2]),
        ("b2i216",  [1, 2, 3]),
        ("b2i219",  [1, 2]),
        ("b2i222",  [1, 2]),
        ("b2i223",  [1, 2]),
        ("b2i227",  [1, 2]),
    ]:
        ohe = onehot_nullable(df[col].astype("Int64"), prefix=col, categories=cats)
        out = pd.concat([out, ohe], axis=1)

    # ---- Conditional categorical (parent-child skip preserved) ----
    log.info("  conditional categorical one-hots ...")
    # b2i210 NPISH (3 codes; conditional on b2i209==1)
    ohe = onehot_nullable(df["b2i210"].astype("Int64"), prefix="b2i210",
                           categories=[1, 2])
    out = pd.concat([out, ohe], axis=1)
    # b2i212 location (6 codes)
    ohe = onehot_nullable(df["b2i212"].astype("Int64"), prefix="b2i212",
                           categories=[1, 2, 3, 4, 5, 6])
    out = pd.concat([out, ohe], axis=1)
    # b2i228-233 registration/license categories (3 codes each)
    for col in ("b2i228", "b2i229", "b2i230", "b2i231", "b2i232", "b2i233"):
        ohe = onehot_nullable(df[col].astype("Int64"), prefix=col,
                               categories=[1, 2, 3])
        out = pd.concat([out, ohe], axis=1)

    # ---- NIC section (A-U) one-hot via official crosswalk ----
    log.info("  NIC-2008 section one-hot ...")
    nic_div = pd.to_numeric(df["b2i202a"], errors="coerce").astype("Int64")
    nic_section = nic_div.map(lambda d: nic_division_to_section(d)
                                if pd.notna(d) else "UNKNOWN")
    # Cast series to pandas "string" so that string-based unique works
    nic_section_str = pd.Series(
        [str(v) for v in nic_section], index=df.index, dtype="string")
    # Enforce stable A..U ordering (and UNKNOWN last)
    section_cats = list("ABCDEFGHIJKLMNOPQRSTU") + ["UNKNOWN"]
    ohe = onehot_nullable(nic_section_str, prefix="nic_section",
                           categories=section_cats)
    # Drop UNKNOWN column if it has zero support (keeps the matrix tight)
    if ohe["nic_section_UNKNOWN"].sum() == 0:
        ohe = ohe.drop(columns=["nic_section_UNKNOWN"])
    out = pd.concat([out, ohe], axis=1)

    # ---- Activity groups (multi-hot, 5) ----
    log.info("  activity groups multi-hot ...")
    for grp_name, flags in ACTIVITY_GROUPS.items():
        # 1 if ANY contributing flag == 1 (Vol II: yes-1, no-2)
        combined = pd.Series(0, index=df.index, dtype="Int8")
        any_valid = pd.Series(False, index=df.index)
        for f in flags:
            v = pd.to_numeric(df[f], errors="coerce").astype("Int64")
            yes = (v == 1).fillna(False)
            any_valid = any_valid | v.notna()
            combined = combined.astype("Int64")
            combined = combined.mask(yes, 1)
        # Where NO underlying flag was ever valid, set to NaN (missingness preserved).
        # Where at least one was valid but none was yes, set to 0.
        combined = combined.astype("Int8").where(any_valid, pd.NA)
        out[grp_name] = combined

    # Also carry the 14 original activity flags verbatim for traceability
    for f in ACTIVITY_FLAGS.keys():
        v = pd.to_numeric(df[f], errors="coerce").astype("Int64")
        # Vol II: yes-1, no-2; map to {1, 0, NaN}
        mapped = pd.Series(pd.NA, index=df.index, dtype="Int8")
        mapped[v == 1] = 1
        mapped[v == 2] = 0
        out[f"activity_flag_{f.replace('b2pt1', '')}"] = mapped

    assert len(out) == L2_ROW_COUNT, f"general matrix rows {len(out)}"
    assert not out.duplicated(subset=KEY).any()
    return out


# ---------------------------------------------------------------------------
# 2. HWE compensation view (separate; applicable to compensation reporters)
# ---------------------------------------------------------------------------

def build_hwe_compensation_view() -> pd.DataFrame:
    log.info("Building HWE compensation view ...")
    cols = KEY + ["compensation_total_rs",
                   "compensation_cash_kind_rs",
                   "compensation_social_security_rs",
                   "compensation_welfare_rs",
                   "b2i213"]  # establishment type (HWE = 1)
    df = _read_cols(cols)
    out = df[KEY].copy()
    out["compensation_total_rs_log1p"] = log1p_nonneg(df["compensation_total_rs"])
    out["compensation_cash_kind_rs_log1p"] = log1p_nonneg(
        df["compensation_cash_kind_rs"])
    out["compensation_social_security_rs_log1p"] = log1p_nonneg(
        df["compensation_social_security_rs"])
    out["compensation_welfare_rs_log1p"] = log1p_nonneg(
        df["compensation_welfare_rs"])
    # Also expose the HWE flag as an applicability indicator (NOT included in general)
    out["is_hired_worker_establishment"] = (df["b2i213"] == 1).astype("Int8")
    assert len(out) == L2_ROW_COUNT
    return out


# ---------------------------------------------------------------------------
# 3. Detailed ICT view (22 L15 features)
# ---------------------------------------------------------------------------

def build_ict_detailed_view() -> pd.DataFrame:
    log.info("Building detailed ICT view ...")
    import pyarrow.parquet as pq_
    schema = pq_.read_schema(MASTER)
    ict_cols = [c for c in schema.names if c.startswith("ict_")]
    cols = KEY + ict_cols
    df = _read_cols(cols)
    out = df[KEY].copy()
    # Keep nullable boolean dtype; map True->1, False->0, NA->NaN
    for c in ict_cols:
        v = df[c].astype("boolean")
        out[c] = v.map({True: 1, False: 0}).astype("Int8")
    return out


# ---------------------------------------------------------------------------
# 4. Loan view
# ---------------------------------------------------------------------------

def build_loans_view() -> pd.DataFrame:
    log.info("Building loans view ...")
    cols = KEY + ["outstanding_loan_total_rs",
                   "outstanding_loan_interest_total_rs",
                   "loans_source_count",
                   "loans_collateral_free_or_subsidized_any"]
    df = _read_cols(cols)
    out = df[KEY].copy()
    out["outstanding_loan_total_rs_log1p"] = log1p_nonneg(df["outstanding_loan_total_rs"])
    out["outstanding_loan_interest_total_rs_log1p"] = log1p_nonneg(
        df["outstanding_loan_interest_total_rs"])
    out["loans_source_count_log1p"] = log1p_nonneg(df["loans_source_count"])
    cf = df["loans_collateral_free_or_subsidized_any"]
    out["loans_collateral_free_or_subsidized_any"] = cf.astype("boolean").map(
        {True: 1, False: 0}).astype("Int8")
    return out


# ---------------------------------------------------------------------------
# 5. Non-market view (NVA subset analysis)
# ---------------------------------------------------------------------------

def build_non_market_view() -> pd.DataFrame:
    log.info("Building non-market view ...")
    cols = KEY + ["net_value_added_non_market_rs",
                   "emoluments_non_market_rs",
                   "intermediate_consumption_non_market_rs",
                   "subtotal_non_market_rs",
                   "b2i209", "b2i202b"]
    df = _read_cols(cols)
    out = df[KEY].copy()
    out["is_non_market"] = (
        (df["b2i209"] == 1) | (df["b2i202b"] == 70100)).astype("Int8")
    out["net_value_added_non_market_rs_signedlog"] = signed_log1p(
        df["net_value_added_non_market_rs"])
    out["emoluments_non_market_rs_log1p"] = log1p_nonneg(
        df["emoluments_non_market_rs"])
    out["intermediate_consumption_non_market_rs_log1p"] = log1p_nonneg(
        df["intermediate_consumption_non_market_rs"])
    out["subtotal_non_market_rs_log1p"] = log1p_nonneg(
        df["subtotal_non_market_rs"])
    return out


# ---------------------------------------------------------------------------
# Driver
# ---------------------------------------------------------------------------

def main() -> None:
    general = build_general_matrix()
    _save(general, "candidate_matrix_general.parquet")
    del general; gc.collect()

    hwe = build_hwe_compensation_view()
    _save(hwe, "candidate_matrix_hwe_compensation.parquet")
    del hwe; gc.collect()

    ict = build_ict_detailed_view()
    _save(ict, "candidate_matrix_ict_detailed.parquet")
    del ict; gc.collect()

    loans = build_loans_view()
    _save(loans, "candidate_matrix_loans.parquet")
    del loans; gc.collect()

    nm = build_non_market_view()
    _save(nm, "candidate_matrix_non_market.parquet")
    del nm; gc.collect()


if __name__ == "__main__":
    main()
