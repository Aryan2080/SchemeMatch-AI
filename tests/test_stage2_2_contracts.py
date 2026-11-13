"""Stage 2.2 contract tests.

These validate the Stage 2.2 master in `data/stage2_2/`, which adds a single
new feature: `fixed_assets_land_net_additions_rs`.

Stage 2 / Stage 2.1 artefacts are not touched by this file.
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

MASTER = Path(r"D:/Unsupervised/data/stage2_2/master_establishment.parquet")
L11_S22 = Path(r"D:/Unsupervised/data/stage2_2/l11_agg.parquet")
RAW_L11 = Path(r"D:/Unsupervised/CSV_ASUSE2025/CSV_ASUSE2025/asuseL11.csv")
L2_BASE = Path(r"D:/Unsupervised/data/interim/l2_base.parquet")
L2_ROW_COUNT = 712_651
NEW_COL = "fixed_assets_land_net_additions_rs"


def _require(p: Path) -> Path:
    if not p.exists():
        pytest.skip(f"Stage 2.2 artefact missing: {p}")
    return p


@pytest.fixture(scope="module")
def master_schema() -> pa.Schema:
    return pq.read_schema(_require(MASTER))


@pytest.fixture(scope="module")
def master_cols(master_schema) -> list[str]:
    return list(master_schema.names)


# ---------------------------------------------------------------------------
# Existence & schema
# ---------------------------------------------------------------------------

def test_s22_01_new_feature_present(master_cols) -> None:
    assert NEW_COL in master_cols


def test_s22_01_new_feature_appears_exactly_once(master_cols) -> None:
    from collections import Counter
    counts = Counter(master_cols)
    assert counts[NEW_COL] == 1


def test_s22_01_master_shape() -> None:
    md = pq.read_metadata(_require(MASTER))
    assert md.num_rows == L2_ROW_COUNT, f"rows={md.num_rows}"
    # Stage 2.2 is Stage 2.1 (199 cols) + 1 new column
    assert md.num_columns == 200, f"cols={md.num_columns}"


def test_s22_01_dtype_is_float64(master_schema) -> None:
    t = str(master_schema.field(NEW_COL).type)
    assert t in ("double", "float64"), f"dtype is {t}"


# ---------------------------------------------------------------------------
# Source correctness
# ---------------------------------------------------------------------------

def test_s22_02_source_item_is_1001_and_col_is_b10c5() -> None:
    """Recompute the feature from raw L11 using item 1001 + b10c5 and
    confirm the master values match exactly on every key."""
    land_na: dict[tuple, float] = {}
    for chunk in pd.read_csv(RAW_L11, dtype=str, chunksize=500_000,
                              usecols=KEY + ["b10c2", "b10c5"]):
        chunk["item"] = pd.to_numeric(chunk["b10c2"], errors="coerce").astype("Int64")
        chunk["val"] = pd.to_numeric(chunk["b10c5"], errors="coerce")
        sub = chunk[(chunk["item"] == 1001) & chunk["val"].notna()]
        for k, v in zip(zip(sub["fsu"].astype(str), sub["segno"].astype(str),
                             sub["sss"].astype(str), sub["estno"].astype(str)),
                         sub["val"].to_list()):
            land_na[k] = land_na.get(k, 0.0) + float(v)
    assert len(land_na) == 6_140, f"raw yielded {len(land_na)} keys (expected 6140)"

    t = pq.read_table(_require(MASTER), columns=KEY + [NEW_COL])
    m = t.to_pandas()
    m_nonnull = m[m[NEW_COL].notna()]
    assert len(m_nonnull) == 6_140, f"master has {len(m_nonnull)} non-null (expected 6140)"

    # Every master non-null row matches the raw per-key value
    mismatches = 0
    for row in m_nonnull.itertuples(index=False):
        k = (row.fsu, row.segno, row.sss, row.estno)
        raw_v = land_na.get(k)
        assert raw_v is not None, f"master has value for key {k} not in raw"
        if abs(getattr(row, NEW_COL) - raw_v) >= 1:
            mismatches += 1
    assert mismatches == 0, f"{mismatches} value mismatches"


def test_s22_03_six_thousand_one_forty_coverage() -> None:
    t = pq.read_table(_require(MASTER), columns=[NEW_COL])
    non_null = t.num_rows - t.column(0).null_count
    assert non_null == 6_140, f"non-null count = {non_null}"


def test_s22_04_one_row_per_establishment_at_item_1001() -> None:
    """Raw L11: no key appears more than once at item 1001. This test
    asserts the aggregation rule (sum) collapses to identity for item 1001
    because there is no multiplicity to aggregate."""
    counts: dict[tuple, int] = {}
    for chunk in pd.read_csv(RAW_L11, dtype=str, chunksize=500_000,
                              usecols=KEY + ["b10c2"]):
        chunk["item"] = pd.to_numeric(chunk["b10c2"], errors="coerce").astype("Int64")
        sub = chunk[chunk["item"] == 1001]
        for k in zip(sub["fsu"].astype(str), sub["segno"].astype(str),
                      sub["sss"].astype(str), sub["estno"].astype(str)):
            counts[k] = counts.get(k, 0) + 1
    multi = {k: v for k, v in counts.items() if v > 1}
    assert not multi, f"keys with >1 row at item 1001: {len(multi)}"


# ---------------------------------------------------------------------------
# Missingness semantics (Rule 7)
# ---------------------------------------------------------------------------

def test_s22_05_nan_preserved() -> None:
    t = pq.read_table(_require(MASTER), columns=[NEW_COL])
    nulls = t.column(0).null_count
    assert nulls > 500_000, (
        f"only {nulls} null values on the new feature — smells like zero-fill")
    assert nulls == 706_511, f"expected 706,511 null, got {nulls}"


def test_s22_05_no_negatives() -> None:
    """The source audit observed 0 negatives among 6,140 reporters."""
    t = pq.read_table(_require(MASTER), columns=[NEW_COL])
    nn = t.column(0).drop_null()
    n_neg = pc.sum(pc.cast(pc.less(nn, 0), pa.int64())).as_py() or 0
    assert n_neg == 0


# ---------------------------------------------------------------------------
# Composite key integrity
# ---------------------------------------------------------------------------

def test_s22_06_master_key_set_equals_l2() -> None:
    m = pq.read_table(_require(MASTER), columns=KEY).to_pandas()
    l2 = pq.read_table(L2_BASE, columns=KEY).to_pandas()
    km = set(zip(m["fsu"], m["segno"], m["sss"], m["estno"]))
    kl2 = set(zip(l2["fsu"], l2["segno"], l2["sss"], l2["estno"]))
    assert km == kl2


def test_s22_06_key_widths() -> None:
    expected_widths = {"fsu": 5, "segno": 1, "sss": 2, "estno": 3}
    tbl = pq.read_table(_require(MASTER), columns=list(expected_widths)).to_pandas()
    for col, w in expected_widths.items():
        dist = tbl[col].astype(str).str.len().value_counts().to_dict()
        assert dist == {w: L2_ROW_COUNT}


# ---------------------------------------------------------------------------
# Double-counting: new feature must not be summed into any other fixed-asset
# additions column. Specifically, net_additions_owned uses items {1002..1012},
# so the master's net_additions value for keys where only item 1001 b10c5 is
# populated should remain NaN (not equal to the land value).
# ---------------------------------------------------------------------------

def test_s22_07_no_overlap_with_general_net_additions() -> None:
    t = pq.read_table(_require(MASTER),
                       columns=["fixed_assets_net_additions_owned_rs", NEW_COL]).to_pandas()
    both_present = t[t["fixed_assets_net_additions_owned_rs"].notna()
                      & t[NEW_COL].notna()]
    # Where both exist, the general net-additions must NOT equal the land value
    # (otherwise the land amount would be the only component, which would indicate
    # item 1001 crept into the {1002..1012} sum)
    coincident_eq = (both_present["fixed_assets_net_additions_owned_rs"]
                      == both_present[NEW_COL]).sum()
    # A few coincidences are possible (if a key reports ONLY item 1001-adjacent
    # values that happen to match); we assert the proportion is small.
    assert coincident_eq / max(len(both_present), 1) < 0.05, (
        f"{coincident_eq}/{len(both_present)} rows have identical values — "
        "suggests item 1001 is leaking into the general net-additions sum")


def test_s22_08_no_depreciation_feature(master_cols) -> None:
    offenders = [c for c in master_cols if "depreciation" in c.lower() or "depr" in c.lower()]
    assert not offenders, f"depreciation-like features present: {offenders}"


# ---------------------------------------------------------------------------
# L11 aggregate alignment
# ---------------------------------------------------------------------------

def test_s22_09_l11_agg_has_new_column() -> None:
    t = pq.read_table(_require(L11_S22))
    assert NEW_COL in t.column_names
    assert t.num_rows == 699_189, f"L11 agg rows = {t.num_rows}"
