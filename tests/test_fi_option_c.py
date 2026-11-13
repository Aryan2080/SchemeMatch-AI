"""Tests for the FI Option C Gower + PAM sensitivity experiment."""
from __future__ import annotations
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import pytest

ROOT = Path(r"D:/Unsupervised")
MASTER = ROOT / "data/processed/master_establishment.parquet"
MATRIX = ROOT / "data/processed/preprocessing/SchemeMatch_FI_OptionB_Matrix_v1.parquet"
EXP = ROOT / "data/processed/experiments/fi_option_c"
NB = ROOT / "notebooks/experiments/fi_option_c/01_gower_hdbscan_sensitivity.ipynb"
REPORT = ROOT / "reports/experiments/fi_option_c_clustering_results.md"


def _req(p: Path) -> Path:
    if not p.exists():
        pytest.skip(f"missing: {p}")
    return p


def _read_nb():
    with _req(NB).open("r", encoding="utf-8") as f:
        return json.load(f)


# ---------------------------------------------------------------------------
# Run config
# ---------------------------------------------------------------------------
def test_cfg_01_run_config_has_expected_shape():
    with _req(EXP / "run_config.json").open("r", encoding="utf-8") as f:
        cfg = json.load(f)
    assert cfg["random_seed"] == 20_261_109
    assert cfg["sample"]["n"] == 20_000
    assert cfg["pilot"]["n"] == 4_000
    assert cfg["part_d_hdbscan"]["status"] == "BLOCKED"
    assert cfg["features"]["active_after_zero_variance_audit"] == 9
    assert "b2i220" in cfg["features"]["excluded"]
    assert cfg["pairwise_overlap_policy"]["primary"]["min_weighted_share"] == 0.50
    assert cfg["pairwise_overlap_policy"]["sensitivity"]["min_weighted_share"] == 0.60
    assert cfg["source_canonical_master"]["sha256"] == (
        "6730bb63a11807a01afad3c688897a5dc5bb1ff44be137d7d470df5f29e6b5e4")


# ---------------------------------------------------------------------------
# Sample membership
# ---------------------------------------------------------------------------
def test_sample_01_membership_rows_equal_20000():
    df = pd.read_csv(_req(EXP / "sample_membership.csv"))
    assert len(df) == 20_000


def test_sample_02_strata_sum_to_20000():
    df = pd.read_csv(_req(EXP / "sample_membership.csv"))
    n_shg = int(df["is_shg"].sum())
    n_nko = int((~df["is_shg"].astype(bool)).sum())
    assert n_shg + n_nko == 20_000
    assert n_shg == 17_868
    assert n_nko == 2_132


def test_sample_03_tenure_missing_preserved():
    df = pd.read_csv(_req(EXP / "sample_membership.csv"))
    assert int(df["tenure_missing"].sum()) == 38


# ---------------------------------------------------------------------------
# Zero-variance audit
# ---------------------------------------------------------------------------
def test_zv_01_audit_has_10_features():
    df = pd.read_csv(_req(EXP / "zero_variance_audit.csv"))
    assert len(df) == 10


def test_zv_02_only_b2i220_excluded():
    df = pd.read_csv(_req(EXP / "zero_variance_audit.csv"))
    excl = df[df["is_zero_variance"]]
    assert len(excl) == 1
    assert excl.iloc[0]["feature"] == "b2i220"


def test_zv_03_loans_source_count_retained():
    df = pd.read_csv(_req(EXP / "zero_variance_audit.csv"))
    row = df[df["feature"] == "loans_source_count"].iloc[0]
    assert not bool(row["is_zero_variance"])


def test_zv_04_w2_total_is_5_7321():
    with _req(EXP / "w2_weights.json").open("r", encoding="utf-8") as f:
        w = json.load(f)
    # sqrt(3) + 1 + 1 + 2 = 5.7320508...
    assert abs(float(w["total_weight"]) - 5.7321) < 0.001


# ---------------------------------------------------------------------------
# Pilot diagnostics
# ---------------------------------------------------------------------------
def test_pilot_01_distance_matrix_symmetric_zero_diagonal_finite_range():
    with _req(EXP / "pilot_4k_diagnostics.json").open("r", encoding="utf-8") as f:
        p = json.load(f)
    d = p["distance_matrix"]
    assert d["diagonal_all_zero"] is True
    assert d["symmetric"] is True
    assert d["non_negative_finite_distances"] is True
    assert 0 <= d["finite_range"][0] <= d["finite_range"][1] <= 1.0001


def test_pilot_02_connectivity_largest_component_at_least_95_pct():
    with _req(EXP / "pilot_4k_diagnostics.json").open("r", encoding="utf-8") as f:
        p = json.load(f)
    largest = p["connectivity_on_finite_distance_graph"]["largest_component_size"]
    assert largest >= 0.95 * p["pilot_size"]


def test_pilot_03_hand_calc_spot_checks_all_match():
    with _req(EXP / "pilot_4k_diagnostics.json").open("r", encoding="utf-8") as f:
        p = json.load(f)
    for h in p["hand_calculated_distance_spot_checks"]:
        assert bool(h["match"]) is True


def test_pilot_04_family_diversity_all_pairs_have_ge_3_families():
    with _req(EXP / "pilot_4k_diagnostics.json").open("r", encoding="utf-8") as f:
        p = json.load(f)
    for pt, v in p["family_diversity_accepted_at_050"].items():
        if v.get("n_accepted", 0) == 0: continue
        assert v["pct_ge_3_families"] >= 99.0


# ---------------------------------------------------------------------------
# 20k overlap diagnostics
# ---------------------------------------------------------------------------
def test_ovr_01_overlap_20k_has_three_pair_types():
    df = pd.read_csv(_req(EXP / "overlap_diagnostics_20k.csv"))
    assert len(df) == 3
    assert set(df["pair_type"]) == {"SHG-SHG", "NKO-NKO", "MIXED"}


def test_ovr_02_total_pairs_equal_20k_upper_triangle():
    df = pd.read_csv(_req(EXP / "overlap_diagnostics_20k.csv"))
    total = int(df["n_pairs"].sum())
    # C(20000, 2) = 199_990_000
    assert total == 199_990_000


def test_ovr_03_nko_pairs_mostly_accepted_at_050():
    df = pd.read_csv(_req(EXP / "overlap_diagnostics_20k.csv"))
    nko = df[df["pair_type"] == "NKO-NKO"].iloc[0]
    assert float(nko["pct_rejected_050"]) < 1.0  # < 1% rejection


# ---------------------------------------------------------------------------
# PAM metrics + labels
# ---------------------------------------------------------------------------
def test_pam_01_metrics_has_6_rows():
    df = pd.read_csv(_req(EXP / "pam_4k_metrics.csv"))
    assert len(df) == 6
    assert set(df["k"]) == {2, 3, 4}
    assert set([round(float(p), 2) for p in df["policy"]]) == {0.50, 0.60}


def test_pam_02_050_policy_has_2_main_clusters_at_all_k():
    """At the 0.50 policy, PAM finds 2 real clusters (3398 + 495) regardless of k;
    additional k values only add singletons."""
    df = pd.read_csv(_req(EXP / "pam_4k_metrics.csv"))
    for _, row in df[df["policy"] == 0.5].iterrows():
        # Max cluster is ~3398
        assert row["max_cluster_size"] == 3398
        # Min cluster is 1 for k≥3 (singletons), 495 for k=2
        if row["k"] == 2:
            assert row["min_cluster_size"] == 495
        else:
            assert row["min_cluster_size"] == 1


def test_pam_03_labels_parquet_has_4000_rows_and_6_label_cols():
    md = pq.read_metadata(_req(EXP / "pam_labels_4k.parquet"))
    assert md.num_rows == 4_000
    # 4 keys + sample_row_index + 6 label columns = 11 columns
    assert md.num_columns == 11


def test_pam_04_unreachable_label_minus_1_present():
    df = pq.read_table(_req(EXP / "pam_labels_4k.parquet")).to_pandas()
    label_cols = [c for c in df.columns if c.startswith("pam_p")]
    for c in label_cols:
        assert (df[c] == -1).any(), f"no -1 labels in {c}"


# ---------------------------------------------------------------------------
# Subcohort
# ---------------------------------------------------------------------------
def test_sub_01_baseline_is_8835():
    df = pd.read_csv(_req(EXP / "pam_4k_subcohort.csv"))
    fi = df[df["cohort"] == "FI_sample"]
    assert (abs(fi["majority_class_baseline_is_shg"] - 0.8935) < 0.01).all()


def test_sub_02_balanced_accuracy_at_060_is_chance_level():
    df = pd.read_csv(_req(EXP / "pam_4k_subcohort.csv"))
    fi_60 = df[(df["cohort"] == "FI_sample") & (df["policy"] == 0.6)]
    # Balanced accuracy at 0.60 policy is ~0.500 (chance)
    assert (fi_60["balanced_accuracy_is_shg"] < 0.52).all()


def test_sub_03_050_policy_shows_meaningful_cramers_v():
    df = pd.read_csv(_req(EXP / "pam_4k_subcohort.csv"))
    fi_50 = df[(df["cohort"] == "FI_sample") & (df["policy"] == 0.5)]
    assert (fi_50["cramers_v_cluster_x_is_shg"] > 0.70).all()


# ---------------------------------------------------------------------------
# Option B comparison
# ---------------------------------------------------------------------------
def test_cross_01_pam_vs_optb_ari_moderate_at_050():
    df = pd.read_csv(_req(EXP / "pam_optb_crosstab.csv"))
    sub = df[df["policy"] == 0.5]
    # ARI should be in (0.1, 0.5) — low because Option C loses SHG tenure split
    assert (sub["ari_vs_optb_k3"] > 0.15).all()
    assert (sub["ari_vs_optb_k3"] < 0.50).all()


def test_cross_02_pam_vs_optb_ari_lower_at_060():
    df = pd.read_csv(_req(EXP / "pam_optb_crosstab.csv"))
    sub = df[df["policy"] == 0.6]
    assert (sub["ari_vs_optb_k3"] < 0.15).all()


# ---------------------------------------------------------------------------
# HDBSCAN dependency blocker
# ---------------------------------------------------------------------------
def test_blocker_01_blocker_md_exists_and_declares_stop():
    p = _req(EXP / "hdbscan_dependency_blocker.md")
    txt = p.read_text(encoding="utf-8")
    assert "BLOCKED" in txt.upper() or "STOPPED" in txt or "**STOPPED**" in txt
    assert "hdbscan" in txt.lower()
    assert "sklearn" in txt.lower()


def test_blocker_02_report_declares_option_b_k3_remains():
    txt = _req(REPORT).read_text(encoding="utf-8")
    assert "Option B k=3 remains" in txt or "Option B k=3 remains the leading" in txt


def test_blocker_03_report_names_four_unavailable_packages():
    txt = _req(REPORT).read_text(encoding="utf-8")
    for pkg in ("hdbscan", "sklearn.cluster.HDBSCAN", "sklearn_extra", "pyclustering"):
        assert pkg in txt


# ---------------------------------------------------------------------------
# Notebook
# ---------------------------------------------------------------------------
def test_nb_01_notebook_exists_and_has_executed_cells():
    nb = _read_nb()
    code = [c for c in nb["cells"] if c["cell_type"] == "code"]
    for c in code:
        assert c.get("execution_count") is not None
        assert len(c.get("outputs", [])) > 0
        for o in c.get("outputs", []):
            assert o.get("output_type") != "error"


def test_nb_02_reproducibility_cell_reports_bit_exact():
    nb = _read_nb()
    code = [c for c in nb["cells"] if c["cell_type"] == "code"]
    # Cell 10 (0-indexed 9) is the reproducibility recomputation
    cell = code[9]
    text = "".join("".join(o.get("text", "")) for o in cell["outputs"] if o.get("output_type") == "stream")
    assert "bit-exact" in text


# ---------------------------------------------------------------------------
# SHA invariance across all 5 canonical artefacts
# ---------------------------------------------------------------------------
def test_sha_01_master_unchanged():
    h = hashlib.sha256()
    with _req(MASTER).open("rb") as f:
        while c := f.read(8 * 1024 * 1024):
            h.update(c)
    assert h.hexdigest() == (
        "6730bb63a11807a01afad3c688897a5dc5bb1ff44be137d7d470df5f29e6b5e4")


def test_sha_02_optb_matrix_unchanged():
    h = hashlib.sha256()
    with _req(MATRIX).open("rb") as f:
        while c := f.read(8 * 1024 * 1024):
            h.update(c)
    assert h.hexdigest().startswith("2622ffb2d89893eb")


def test_sha_03_approved_outputs_shape_unchanged():
    for p, (rows, cols) in {
        ROOT / "data/processed/final_outputs/SchemeMatch_Clustering_Matrix_v1.parquet":   (712_651, 87),
        ROOT / "data/processed/cleaned/SchemeMatch_Cleaned_Enterprise_Profiles_v1.parquet": (712_651, 67),
        ROOT / "data/processed/final_outputs/SchemeMatch_Enterprise_Profiles_v1.parquet":   (712_651, 61),
    }.items():
        md = pq.read_metadata(p)
        assert md.num_rows == rows
        assert md.num_columns == cols


def test_sha_04_optb_30_run_labels_unchanged():
    md = pq.read_metadata(ROOT / "data/processed/experiments/fi_option_b/labels_all_runs.parquet")
    assert md.num_rows == 25_849
    assert md.num_columns == 34
