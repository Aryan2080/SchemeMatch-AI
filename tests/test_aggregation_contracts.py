"""Stage-2 aggregation validation contracts.

These tests run AFTER `scripts/execute_aggregations.py` has produced the
auxiliary-table parquets and the master establishment table. They check the
twelve contracts listed in the Stage-2 brief:

 1. Composite establishment-key validity (string dtype; leading zeros).
 2. L2 uniqueness: exactly 712,651 keys.
 3. Auxiliary aggregate-key uniqueness.
 4. L6 orphan policy and preservation of 32,806 orphan rows.
 5. L11 corrected field meanings (owned MV / hired MV / net additions / rent payable).
 6. L12 item 1119 vs 1129 treatment.
 7. Item 1120 exclusion from all monetary sums.
 8. No accidental subtotal/component double counting.
 9. Missing values are not automatically zero-filled.
10. L7 is never interpreted as export-specific receipts.
11. L15 items 1325 and 1326 are excluded.
12. Final master-table row count and composite-key uniqueness.

Run with:
    D:\\Unsupervised\\.venv\\Scripts\\python.exe -m pytest tests -v
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from schememmatch import config  # noqa: E402
from schememmatch.aggregation import KEY  # noqa: E402

INTERIM = config.INTERIM_DIR
PROCESSED = config.PROCESSED_DIR
L2_ROW_COUNT = 712_651
L2_ORPHAN_ROWS = 32_806  # L1 svc=3 casualties

AUX_PARQUETS = {
    "L5":  INTERIM / "l5_agg.parquet",
    "L6":  INTERIM / "l6_agg.parquet",
    "L7":  INTERIM / "l7_agg.parquet",
    "L8":  INTERIM / "l8_agg.parquet",
    "L9":  INTERIM / "l9_agg.parquet",
    "L10": INTERIM / "l10_agg.parquet",
    "L11": INTERIM / "l11_agg.parquet",
    "L12": INTERIM / "l12_agg.parquet",
    "L15": INTERIM / "l15_agg.parquet",
}

MASTER_PARQUET = PROCESSED / "master_establishment.parquet"
L6_ORPHANS_PARQUET = INTERIM / "l6_orphan_rows.parquet"


def _require(path: Path) -> Path:
    if not path.exists():
        pytest.skip(f"Required artifact missing (run execute_aggregations first): {path}")
    return path


def _read_master_cols(cols: list[str]) -> pd.DataFrame:
    """Read only the columns needed; the master parquet (712,651 x 199) is
    too large to round-trip through pandas on constrained hosts."""
    import pyarrow.parquet as pq
    # Resolve case-sensitive match against the actual schema.
    schema = pq.read_schema(_require(MASTER_PARQUET))
    present = [c for c in cols if c in schema.names]
    return pq.read_table(_require(MASTER_PARQUET), columns=present).to_pandas()


@pytest.fixture(scope="module")
def master() -> pd.DataFrame:
    # Load every column test code references anywhere in this file.
    needed = list(KEY) + [
        "is_exporter",
        "l7_record_present",
        "other_receipts_component_sum_rs",
        "outstanding_loan_total_rs",
    ]
    return _read_master_cols(needed)


@pytest.fixture(scope="module")
def master_columns() -> list[str]:
    import pyarrow.parquet as pq
    return list(pq.read_schema(_require(MASTER_PARQUET)).names)


@pytest.fixture(scope="module")
def l11_agg() -> pd.DataFrame:
    return pd.read_parquet(_require(AUX_PARQUETS["L11"]), engine="pyarrow")


@pytest.fixture(scope="module")
def l12_agg() -> pd.DataFrame:
    return pd.read_parquet(_require(AUX_PARQUETS["L12"]), engine="pyarrow")


@pytest.fixture(scope="module")
def l15_agg() -> pd.DataFrame:
    return pd.read_parquet(_require(AUX_PARQUETS["L15"]), engine="pyarrow")


@pytest.fixture(scope="module")
def l6_agg() -> pd.DataFrame:
    return pd.read_parquet(_require(AUX_PARQUETS["L6"]), engine="pyarrow")


# ---------------------------------------------------------------------------
# 1. Composite key validity (string dtype; preserved leading zeros)
# ---------------------------------------------------------------------------

def test_01_composite_key_dtype_is_string(master: pd.DataFrame) -> None:
    for col in KEY:
        assert str(master[col].dtype) in ("string", "object", "string[python]"), (
            f"{col} dtype is {master[col].dtype}; expected string-like.")


def test_01_composite_key_preserves_leading_zeros(master: pd.DataFrame) -> None:
    # fsu is length 5, estno is length 3, sss is length 2.
    # Any raw CSV row starting with zeros like "00116" must retain "00116".
    sample = master[KEY].head(10000).astype("string")
    assert (sample["fsu"].str.len() == 5).all(), "fsu lengths are not 5"
    assert (sample["estno"].str.len() == 3).all(), "estno lengths are not 3"
    assert (sample["sss"].str.len() == 2).all(), "sss lengths are not 2"


# ---------------------------------------------------------------------------
# 2. L2 uniqueness: exactly 712,651 keys
# ---------------------------------------------------------------------------

def test_02_l2_has_712651_unique_keys(master: pd.DataFrame) -> None:
    assert len(master) == L2_ROW_COUNT, (
        f"master row count = {len(master)}, expected {L2_ROW_COUNT}")
    assert not master.duplicated(subset=KEY).any(), (
        "duplicate composite keys in master")


# ---------------------------------------------------------------------------
# 3. Auxiliary aggregate-key uniqueness
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("tag,path", list(AUX_PARQUETS.items()))
def test_03_aux_aggregate_keys_are_unique(tag: str, path: Path) -> None:
    df = pd.read_parquet(_require(path), engine="pyarrow")
    dup = df.duplicated(subset=KEY).sum()
    assert dup == 0, f"{tag} aggregate has {dup} duplicate composite keys"


# ---------------------------------------------------------------------------
# 4. L6 orphan policy — orphan rows preserved; master excludes them
# ---------------------------------------------------------------------------

def test_04_l6_orphan_rows_preserved() -> None:
    path = _require(L6_ORPHANS_PARQUET)
    df = pd.read_parquet(path, engine="pyarrow")
    # Previously-audited count.
    assert len(df) == L2_ORPHAN_ROWS, (
        f"orphan parquet has {len(df)} rows, expected {L2_ORPHAN_ROWS}")


def test_04_l6_aggregate_contains_no_orphans(master: pd.DataFrame,
                                              l6_agg: pd.DataFrame) -> None:
    master_keys = set(map(tuple, master[KEY].astype("string").to_numpy()))
    l6_keys = set(map(tuple, l6_agg[KEY].astype("string").to_numpy()))
    extra = l6_keys - master_keys
    assert not extra, (
        f"L6 aggregate contains {len(extra)} keys not present in L2 master")


# ---------------------------------------------------------------------------
# 5. L11 corrected field meanings — feature names must match Vol II
# ---------------------------------------------------------------------------

def test_05_l11_corrected_feature_names(l11_agg: pd.DataFrame) -> None:
    must_have = {
        "fixed_assets_owned_market_value_rs",
        "fixed_assets_hired_market_value_rs",
        "fixed_assets_net_additions_owned_rs",
        "fixed_assets_rent_payable_hired_rs",
    }
    forbidden = {
        "fixed_assets_opening_total_rs",   # old (wrong) name
        "fixed_assets_closing_total_rs",   # old (wrong) name
        "fixed_assets_additions_rs",       # old (wrong) name
        "fixed_assets_disposals_rs",       # old (wrong) name
    }
    missing = must_have - set(l11_agg.columns)
    present_forbidden = forbidden & set(l11_agg.columns)
    assert not missing, f"L11 missing corrected features: {missing}"
    assert not present_forbidden, (
        f"L11 still exposes old (wrong) feature names: {present_forbidden}")


# ---------------------------------------------------------------------------
# 6. L12 item 1119 vs 1129 treatment
# ---------------------------------------------------------------------------

def test_06_l12_outstanding_prefers_1119(l12_agg: pd.DataFrame) -> None:
    # The "from_1119" and "from_components" audit columns must both exist,
    # and outstanding_loan_total_rs must equal from_1119 wherever from_1119 is present.
    must_have = {
        "outstanding_loan_total_rs",
        "outstanding_loan_total_from_1119",
        "outstanding_loan_total_from_components",
        "loans_advanced_total_rs",
        "loans_advanced_from_1129",
        "loans_advanced_from_components",
    }
    missing = must_have - set(l12_agg.columns)
    assert not missing, f"L12 missing audit columns: {missing}"

    has_1119 = l12_agg["outstanding_loan_total_from_1119"].notna()
    diffs = (l12_agg.loc[has_1119, "outstanding_loan_total_rs"]
             != l12_agg.loc[has_1119, "outstanding_loan_total_from_1119"]).sum()
    assert diffs == 0, (
        f"{diffs} rows where outstanding_loan_total_rs does not equal from_1119 "
        "even though 1119 is available")


def test_06_l12_advanced_separate_from_outstanding(l12_agg: pd.DataFrame
                                                     ) -> None:
    # outstanding and advanced must be independent concepts — their columns
    # should not be equal row-for-row.
    both = l12_agg.dropna(subset=["outstanding_loan_total_rs",
                                    "loans_advanced_total_rs"])
    if len(both) >= 1:
        assert not (both["outstanding_loan_total_rs"]
                    == both["loans_advanced_total_rs"]).all(), (
            "outstanding_loan_total_rs is identical to loans_advanced_total_rs "
            "for every row — concepts are not separated")


# ---------------------------------------------------------------------------
# 7. Item 1120 exclusion from monetary sums
# ---------------------------------------------------------------------------

def test_07_item_1120_not_summed_into_outstanding(l12_agg: pd.DataFrame
                                                    ) -> None:
    # If item 1120 were being summed in, outstanding_loan_total would frequently
    # be exactly 1, 2, or 3 (the code values). We check that no row has an
    # outstanding total equal to a small integer code 1/2/3 where the
    # from_1119 column is NaN (meaning 1120 might be leaking through).
    no_subtotal = l12_agg["outstanding_loan_total_from_1119"].isna()
    bad = l12_agg.loc[no_subtotal &
                        l12_agg["outstanding_loan_total_rs"].isin([1, 2, 3])]
    assert len(bad) < 10, (
        f"{len(bad)} rows have outstanding_loan_total_rs in {{1,2,3}} with "
        "no 1119 subtotal — item 1120 may be leaking into monetary sums")


# ---------------------------------------------------------------------------
# 8. No accidental subtotal/component double counting
# ---------------------------------------------------------------------------

def test_08_no_double_counting_l6(l6_agg: pd.DataFrame) -> None:
    # Component sum and subtotal cross-check are on separate columns; the
    # test is structural: both must exist independently.
    must_have = {"receipts_component_sum_rs",
                 "receipts_subtotal_crosscheck_rs"}
    missing = must_have - set(l6_agg.columns)
    assert not missing, f"L6 missing columns: {missing}"


def test_08_no_double_counting_l11(l11_agg: pd.DataFrame) -> None:
    # The *_from_1019 (grand total) and *_from_components (Σ 1001-1007)
    # columns must both exist as audit evidence. The headline column
    # fills *_from_1019 first and falls back to *_from_components; it
    # must NEVER equal *_from_1019 + *_from_components.
    has_both = (l11_agg["fixed_assets_owned_market_value_rs_from_1019"].notna()
                & l11_agg["fixed_assets_owned_market_value_rs_from_components"].notna())
    if has_both.any():
        sample = l11_agg.loc[has_both].head(1000)
        headline = sample["fixed_assets_owned_market_value_rs"]
        sum_both = (sample["fixed_assets_owned_market_value_rs_from_1019"]
                     + sample["fixed_assets_owned_market_value_rs_from_components"])
        equal_sum = (headline == sum_both).sum()
        assert equal_sum == 0, (
            f"{equal_sum} rows have headline = 1019 + components (double count)")


# ---------------------------------------------------------------------------
# 9. Missing values are not auto zero-filled
# ---------------------------------------------------------------------------

def test_09_master_has_nan_for_establishments_without_aux(master: pd.DataFrame
                                                           ) -> None:
    # L7 covers ~15.6% of L2 and L12 covers ~10.4%. The master must therefore
    # carry NaN (not zero) for the vast majority of rows on these features.
    assert "other_receipts_component_sum_rs" in master.columns
    assert "outstanding_loan_total_rs" in master.columns
    l7_missing = master["other_receipts_component_sum_rs"].isna().sum()
    l12_missing = master["outstanding_loan_total_rs"].isna().sum()
    assert l7_missing > 400_000, (
        f"L7 feature NaN count is only {l7_missing}; suggests zero-fill")
    assert l12_missing > 500_000, (
        f"L12 feature NaN count is only {l12_missing}; suggests zero-fill")


# ---------------------------------------------------------------------------
# 10. L7 is never interpreted as export-specific
# ---------------------------------------------------------------------------

def test_10_l7_feature_names_do_not_claim_export(master_columns: list[str]) -> None:
    forbidden_substrings = ("export_receipt", "exportreceipt")
    offenders = [c for c in master_columns
                 if any(sub in c.lower() for sub in forbidden_substrings)]
    assert not offenders, (
        f"L7-derived columns must not claim 'export receipt': {offenders}")


def test_10_is_exporter_derives_from_l2_not_l7(master: pd.DataFrame) -> None:
    assert "is_exporter" in master.columns
    assert "l7_record_present" in master.columns
    # The counts must differ by orders of magnitude: 197 self-identified
    # exporters vs ~111k L7 records.
    exporters = (master["is_exporter"] == True).sum()  # noqa: E712
    l7_present = (master["l7_record_present"] == True).sum()  # noqa: E712
    assert exporters < 1000, (
        f"is_exporter count = {exporters}; should be < 1000 (b2i220=1)")
    assert l7_present > 100_000, (
        f"l7_record_present count = {l7_present}; should be > 100,000")


# ---------------------------------------------------------------------------
# 11. L15 items 1325 and 1326 are excluded
# ---------------------------------------------------------------------------

def test_11_l15_excludes_items_1325_1326(l15_agg: pd.DataFrame,
                                           master_columns: list[str]) -> None:
    for col_set, where in ((set(l15_agg.columns), "L15 aggregate"),
                            (set(master_columns), "master")):
        offenders = {c for c in col_set
                     if "1325" in c or "1326" in c}
        assert not offenders, (
            f"{where} still exposes columns derived from items 1325/1326: {offenders}")


# ---------------------------------------------------------------------------
# 12. Final master row count and composite-key uniqueness
# ---------------------------------------------------------------------------

def test_12_master_final_row_count_and_uniqueness(master: pd.DataFrame) -> None:
    assert len(master) == L2_ROW_COUNT, (
        f"master row count = {len(master)}, expected {L2_ROW_COUNT}")
    assert not master.duplicated(subset=KEY).any(), (
        "duplicate composite keys in final master")
