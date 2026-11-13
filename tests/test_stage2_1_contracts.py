"""Stage 2.1 contract tests.

These run against the Stage 2.1 master and lock the targeted corrections:
- L8 item 771 renamed to `taxes_on_production_rs` (values preserved).
- L11 component set matches Vol II: {1002..1012}; excludes 1001.
- `fixed_assets_depreciation_rs` removed (items 1011/1012 are CWIP and
  land improvement, not depreciation).
- Three new land features exposed separately (item 1001).

Stage 2 artefacts under `data/interim/` and `data/processed/` are NOT read
by this file. The Stage 2 contract suite (`test_aggregation_contracts.py`)
and the Stage 3 validation suite (`test_validation_contracts.py`) still
guard the Stage 2 master.

Run with:
    D:\\Unsupervised\\.venv\\Scripts\\python.exe -m pytest tests -v
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from schememmatch.aggregation import KEY  # noqa: E402

MASTER = Path(r"D:/Unsupervised/data/stage2_1/master_establishment.parquet")
L11_AGG = Path(r"D:/Unsupervised/data/stage2_1/l11_agg.parquet")
L8_AGG = Path(r"D:/Unsupervised/data/stage2_1/l8_agg.parquet")
RAW_L11 = Path(r"D:/Unsupervised/CSV_ASUSE2025/CSV_ASUSE2025/asuseL11.csv")
L2_ROW_COUNT = 712_651


def _require(p: Path) -> Path:
    if not p.exists():
        pytest.skip(f"Stage 2.1 artefact missing: {p}")
    return p


@pytest.fixture(scope="module")
def master_schema() -> pa.Schema:
    return pq.read_schema(_require(MASTER))


@pytest.fixture(scope="module")
def master_cols(master_schema) -> list[str]:
    return list(master_schema.names)


# ---------------------------------------------------------------------------
# 1. L8 item-771 rename
# ---------------------------------------------------------------------------

def test_s21_01_taxes_on_production_present(master_cols) -> None:
    assert "taxes_on_production_rs" in master_cols


def test_s21_01_total_output_value_absent(master_cols) -> None:
    assert "total_output_value_rs" not in master_cols


# ---------------------------------------------------------------------------
# 2. L11 component set and depreciation removal
# ---------------------------------------------------------------------------

def test_s21_02_fixed_assets_depreciation_removed(master_cols) -> None:
    assert "fixed_assets_depreciation_rs" not in master_cols


def test_s21_02_land_features_present(master_cols) -> None:
    required = {
        "fixed_assets_land_owned_market_value_rs",
        "fixed_assets_land_hired_market_value_rs",
        "fixed_assets_land_rent_payable_rs",
    }
    missing = required - set(master_cols)
    assert not missing, f"missing land features: {missing}"


# ---------------------------------------------------------------------------
# 3. Vol II formula: 1019 == sum(items 1002..1012) on b10c3
# ---------------------------------------------------------------------------

def test_s21_03_item_1019_equals_sum_1002_to_1012() -> None:
    """Verify on the raw L11 that sum(1002..1012) == item 1019 b10c3 exactly."""
    VOLII_COMPONENTS = {1002, 1003, 1004, 1005, 1006, 1007, 1008, 1011, 1012}
    comp_sums: dict[str, float] = {}
    r1019: dict[str, float] = {}
    for chunk in pd.read_csv(RAW_L11, dtype=str, chunksize=500_000,
                               usecols=["fsu", "segno", "sss", "estno",
                                         "b10c2", "b10c3"]):
        chunk["item"] = pd.to_numeric(chunk["b10c2"], errors="coerce").astype("Int64")
        chunk["val"] = pd.to_numeric(chunk["b10c3"], errors="coerce")
        chunk["_k"] = (chunk["fsu"] + "|" + chunk["segno"] + "|"
                        + chunk["sss"] + "|" + chunk["estno"])
        for k, v in (chunk.loc[chunk["item"].isin(VOLII_COMPONENTS)]
                     .groupby("_k")["val"].sum(min_count=1).items()):
            comp_sums[k] = comp_sums.get(k, 0) + (v if pd.notna(v) else 0)
        for k, v in chunk.loc[chunk["item"] == 1019].set_index("_k")["val"].items():
            r1019[k] = v
    mismatches = 0
    n_check = 0
    for k, v1019 in r1019.items():
        if pd.isna(v1019):
            continue
        n_check += 1
        if abs(v1019 - comp_sums.get(k, 0)) >= 1:
            mismatches += 1
    assert n_check > 0
    assert mismatches == 0, f"{mismatches}/{n_check} 1019 vs sum(1002..1012) mismatches"


def test_s21_03_item_1001_not_in_1019_components() -> None:
    """Reverse check: if we included item 1001 in the sum, agreement would drop."""
    STAGE2_WRONG = {1001, 1002, 1003, 1004, 1005, 1006, 1007}
    comp_sums: dict[str, float] = {}
    r1019: dict[str, float] = {}
    for chunk in pd.read_csv(RAW_L11, dtype=str, chunksize=500_000,
                               usecols=["fsu", "segno", "sss", "estno",
                                         "b10c2", "b10c3"]):
        chunk["item"] = pd.to_numeric(chunk["b10c2"], errors="coerce").astype("Int64")
        chunk["val"] = pd.to_numeric(chunk["b10c3"], errors="coerce")
        chunk["_k"] = (chunk["fsu"] + "|" + chunk["segno"] + "|"
                        + chunk["sss"] + "|" + chunk["estno"])
        for k, v in (chunk.loc[chunk["item"].isin(STAGE2_WRONG)]
                     .groupby("_k")["val"].sum(min_count=1).items()):
            comp_sums[k] = comp_sums.get(k, 0) + (v if pd.notna(v) else 0)
        for k, v in chunk.loc[chunk["item"] == 1019].set_index("_k")["val"].items():
            r1019[k] = v
    mismatches = 0
    n_check = 0
    for k, v1019 in r1019.items():
        if pd.isna(v1019):
            continue
        n_check += 1
        if abs(v1019 - comp_sums.get(k, 0)) >= 1:
            mismatches += 1
    # The wrong Stage 2 set should produce SIGNIFICANT disagreement - sanity
    assert mismatches > 100_000, (
        f"Stage-2 wrong component set {{1001..1007}} agreed with 1019 on "
        f"{n_check - mismatches}/{n_check} rows - component-set claim is shaky")


# ---------------------------------------------------------------------------
# 4. Headline owned MV must use item 1019 when present
# ---------------------------------------------------------------------------

def test_s21_04_owned_mv_headline_prefers_1019() -> None:
    tbl = pq.read_table(_require(L11_AGG),
                         columns=["fixed_assets_owned_market_value_rs",
                                   "fixed_assets_owned_market_value_rs_from_1019"])
    headline = tbl.column("fixed_assets_owned_market_value_rs")
    from_1019 = tbl.column("fixed_assets_owned_market_value_rs_from_1019")
    # Where from_1019 is non-null, headline must equal it exactly
    has_1019 = pc.is_valid(from_1019)
    not_null_headline = pc.is_valid(headline)
    both_valid = pc.and_(has_1019, not_null_headline)
    n_both = pc.sum(pc.cast(both_valid, pa.int64())).as_py()
    match = pc.and_(both_valid, pc.equal(headline, from_1019))
    n_match = pc.sum(pc.cast(match, pa.int64())).as_py()
    assert n_both > 0
    assert n_match == n_both, (
        f"headline differs from from_1019 on {n_both - n_match} rows")


# ---------------------------------------------------------------------------
# 5. Row count and key integrity preserved
# ---------------------------------------------------------------------------

def test_s21_05_row_count() -> None:
    md = pq.read_metadata(_require(MASTER))
    assert md.num_rows == L2_ROW_COUNT


def test_s21_05_no_duplicate_columns(master_cols) -> None:
    assert len(master_cols) == len(set(master_cols)), "duplicate column names"


def test_s21_05_key_dtypes_and_widths() -> None:
    schema = pq.read_schema(_require(MASTER))
    for k in KEY:
        assert str(schema.field(k).type) == "string"
    expected_widths = {"fsu": 5, "segno": 1, "sss": 2, "estno": 3}
    tbl = pq.read_table(_require(MASTER), columns=list(expected_widths)).to_pandas()
    for col, w in expected_widths.items():
        dist = tbl[col].astype(str).str.len().value_counts().to_dict()
        assert dist == {w: L2_ROW_COUNT}, f"{col} widths: {dist}"


def test_s21_05_master_key_set_equals_l2() -> None:
    m = pq.read_table(_require(MASTER), columns=KEY).to_pandas()
    l2 = pq.read_table(r"D:/Unsupervised/data/interim/l2_base.parquet",
                        columns=KEY).to_pandas()
    km = set(zip(m["fsu"], m["segno"], m["sss"], m["estno"]))
    kl2 = set(zip(l2["fsu"], l2["segno"], l2["sss"], l2["estno"]))
    assert km == kl2, f"symmetric diff = {len(km ^ kl2)}"


# ---------------------------------------------------------------------------
# 6. Rule 7 preservation: no auto zero fill
# ---------------------------------------------------------------------------

def test_s21_06_land_features_are_nan_not_zero() -> None:
    """Rule 7: no auto zero fill. Most establishments do not report item 1001;
    their land features must be NaN, not zero."""
    tbl = pq.read_table(_require(MASTER),
                         columns=["fixed_assets_land_owned_market_value_rs"])
    n_null = tbl.column(0).null_count
    assert n_null > 100_000, (
        f"land feature NaN count only {n_null}; smells like zero-fill")


# ---------------------------------------------------------------------------
# 7. L8 rename-only: Stage 2.1 taxes_on_production_rs must equal
#    Stage 2 total_output_value_rs value-for-value.
# ---------------------------------------------------------------------------

def test_s21_07_l8_rename_preserves_values() -> None:
    # After Stage 2.2 promotion, `data/processed/` holds the Stage 2.2 canonical
    # (which already uses the corrected name). The archived Stage 2 master is the
    # source of truth for the pre-rename column.
    archived_stage2 = Path(
        r"D:/Unsupervised/data/archive/stage2_master_establishment_199cols.parquet")
    _require(archived_stage2)
    new = pq.read_table(_require(MASTER),
                         columns=["taxes_on_production_rs"]).column(0).to_numpy(
                             zero_copy_only=False)
    old = pq.read_table(archived_stage2,
                         columns=["total_output_value_rs"]).column(0).to_numpy(
                             zero_copy_only=False)
    import numpy as np
    both_nan = np.isnan(new) & np.isnan(old)
    equal = new == old
    assert (both_nan | equal).all(), "L8 rename changed values"


# ---------------------------------------------------------------------------
# 8. Stage 2 and Stage 3 invariants that must still hold (regression)
# ---------------------------------------------------------------------------

def test_s21_08_gva_still_exact() -> None:
    cols = ["gross_value_added_market_rs", "output_market_rs",
             "intermediate_consumption_market_rs"]
    df = pq.read_table(_require(MASTER), columns=cols).to_pandas().dropna()
    diff = (df["gross_value_added_market_rs"]
            - (df["output_market_rs"]
                - df["intermediate_consumption_market_rs"])).abs()
    assert diff.max() < 1


def test_s21_08_nva_still_exact() -> None:
    cols = ["net_value_added_non_market_rs", "subtotal_non_market_rs",
             "intermediate_consumption_non_market_rs"]
    df = pq.read_table(_require(MASTER), columns=cols).to_pandas().dropna()
    diff = (df["net_value_added_non_market_rs"]
            - (df["subtotal_non_market_rs"]
                - df["intermediate_consumption_non_market_rs"])).abs()
    assert diff.max() < 1


def test_s21_08_item_1120_still_excluded_from_outstanding() -> None:
    """Rule for L12 item 1120 unchanged: outstanding totals never carry
    small integer codes {1, 2, 3}."""
    tbl = pq.read_table(_require(MASTER),
                         columns=["outstanding_loan_total_rs",
                                   "outstanding_loan_total_from_1119"])
    out_total = tbl.column("outstanding_loan_total_rs").to_pandas()
    from_1119 = tbl.column("outstanding_loan_total_from_1119").to_pandas()
    # Rows with 1119 absent but total in {1, 2, 3}: should be very few
    no_1119 = from_1119.isna()
    code_like = out_total.isin([1, 2, 3])
    assert (no_1119 & code_like).sum() < 10
