"""Stage-3 validation contracts.

These tests are additive to `test_aggregation_contracts.py` (which locks
Stage 2 invariants). They lock the Stage 3 findings so a future rebuild
can't silently drift away from them.

Run with:
    D:\\Unsupervised\\.venv\\Scripts\\python.exe -m pytest tests -v
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from schememmatch import config  # noqa: E402
from schememmatch.aggregation import KEY  # noqa: E402

INTERIM = config.INTERIM_DIR
PROCESSED = config.PROCESSED_DIR
MASTER_PARQUET = PROCESSED / "master_establishment.parquet"
RAW = Path(r"D:/Unsupervised/CSV_ASUSE2025/CSV_ASUSE2025")


def _require(p: Path) -> Path:
    if not p.exists():
        pytest.skip(f"Required artefact missing: {p}")
    return p


@pytest.fixture(scope="module")
def master_schema() -> pa.Schema:
    return pq.read_schema(_require(MASTER_PARQUET))


@pytest.fixture(scope="module")
def master_cols(master_schema) -> list[str]:
    return list(master_schema.names)


def test_val_01_segno_width_is_1() -> None:
    """Stage 2 test_01 omitted segno. Lock it here: segno is 1 char wide on every row."""
    tbl = pq.read_table(_require(MASTER_PARQUET), columns=["segno"]).to_pandas()
    lengths = tbl["segno"].astype(str).str.len().value_counts().to_dict()
    assert lengths == {1: 712_651}, f"segno widths: {lengths}"


def test_val_01_all_key_widths_from_layout() -> None:
    """Per the official NSS layout workbook: fsu=5, segno=1, sss=2, estno=3."""
    expected = {"fsu": 5, "segno": 1, "sss": 2, "estno": 3}
    tbl = pq.read_table(_require(MASTER_PARQUET), columns=list(expected)).to_pandas()
    for col, exp_w in expected.items():
        dist = tbl[col].astype(str).str.len().value_counts().to_dict()
        assert dist == {exp_w: 712_651}, f"{col} widths: {dist}"


def test_val_02_key_arrow_dtypes_are_string(master_schema) -> None:
    for col in KEY:
        t = str(master_schema.field(col).type)
        assert t == "string", f"{col} arrow dtype is {t} (expected string)"


def test_val_03_master_key_set_equals_l2() -> None:
    l2 = pq.read_table(INTERIM / "l2_base.parquet", columns=KEY).to_pandas()
    m = pq.read_table(_require(MASTER_PARQUET), columns=KEY).to_pandas()
    kl2 = set(zip(l2["fsu"], l2["segno"], l2["sss"], l2["estno"]))
    km = set(zip(m["fsu"], m["segno"], m["sss"], m["estno"]))
    assert kl2 == km, f"symmetric diff = {len(kl2 ^ km)}"


def test_val_04_l8_gva_equals_output_minus_input() -> None:
    """Vol II p.33: GVA = item 766 - item 765. Lock the 100% exact match."""
    cols = ["gross_value_added_market_rs", "output_market_rs",
             "intermediate_consumption_market_rs"]
    df = pq.read_table(_require(MASTER_PARQUET), columns=cols).to_pandas().dropna()
    diff = (df["gross_value_added_market_rs"]
            - (df["output_market_rs"] - df["intermediate_consumption_market_rs"])).abs()
    assert diff.max() < 1, f"max |GVA - (output - IC)| = {diff.max()} Rs"


def test_val_05_l8_nva_equals_subtotal_minus_input() -> None:
    """Vol II p.34: NVA = item 774 - item 773. Lock the 100% exact match."""
    cols = ["net_value_added_non_market_rs", "subtotal_non_market_rs",
             "intermediate_consumption_non_market_rs"]
    df = pq.read_table(_require(MASTER_PARQUET), columns=cols).to_pandas().dropna()
    diff = (df["net_value_added_non_market_rs"]
            - (df["subtotal_non_market_rs"] - df["intermediate_consumption_non_market_rs"])).abs()
    assert diff.max() < 1, f"max |NVA - (subtotal - IC)| = {diff.max()} Rs"


def test_val_06_no_derived_feature_uses_mlt(master_cols) -> None:
    for c in master_cols:
        if c == "mlt":
            continue
        assert "mlt" not in c.lower(), f"derived column {c} appears to use mlt"


@pytest.mark.parametrize("col", ["b2i204", "b2i207"])
def test_val_07_sensitive_raw_col_preserved(master_cols, col) -> None:
    assert col in master_cols, (
        f"{col} missing - raw sensitive column must be preserved for traceability "
        f"even though it is excluded from the clustering candidate set")


def test_val_08_ownership_form_is_string_not_int(master_schema) -> None:
    """Rule 13: gender-neutral ownership_form must be string, not int-coded."""
    t = str(master_schema.field("ownership_form").type)
    assert t == "string", f"ownership_form dtype is {t} (expected string)"


def test_val_09_ict_columns_are_nullable_boolean(master_schema, master_cols) -> None:
    all_ict = [c for c in master_cols if c.startswith("ict_")]
    for c in all_ict:
        t = str(master_schema.field(c).type)
        assert t == "bool", f"ict column {c} has dtype {t}; expected nullable boolean"


def test_val_10_l15_excludes_items_1325_1326(master_cols) -> None:
    offenders = [c for c in master_cols if "1325" in c or "1326" in c]
    assert not offenders, f"D9 violated: {offenders}"


# Previously XFAIL tests (Stage 3 locked two Stage-2 defects as expected
# failures). Those defects were fixed in Stage 2.1 - the regression tests
# live in tests/test_stage2_1_contracts.py and verify the Stage 2.1 master
# positively. The Stage 2 master on `data/processed/` is intentionally
# preserved unchanged, so there is no XFAIL here anymore.


def test_val_11_sha256_baseline_exists() -> None:
    p = Path(r"D:/Unsupervised/reports/validation/raw_csv_sha256_baseline.csv")
    assert p.exists() and p.stat().st_size > 0, (
        "SHA-256 baseline for raw CSVs is required (Rule 2 going-forward evidence)")


def test_val_12_no_null_in_any_key_component() -> None:
    t = pq.read_table(_require(MASTER_PARQUET), columns=KEY)
    for col in KEY:
        assert t.column(col).null_count == 0, f"{col} has nulls"
