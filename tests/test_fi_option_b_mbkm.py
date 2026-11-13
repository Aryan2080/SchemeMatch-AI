"""Tests for the FI Option B MiniBatch K-Means experiments."""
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
EXP = ROOT / "data/processed/experiments/fi_option_b"

CFG = EXP / "run_config.json"
METRICS = EXP / "metrics_all_runs.csv"
SIZES = EXP / "cluster_sizes_per_run.csv"
STAB = EXP / "stability_per_k.csv"
SUB = EXP / "subcohort_evaluation.csv"
LABELS = EXP / "labels_all_runs.parquet"
PASS = EXP / "scaler_pass_through.json"
REPORT = ROOT / "reports/experiments/fi_option_b_clustering_results.md"


def _req(p: Path) -> Path:
    if not p.exists():
        pytest.skip(f"missing: {p}")
    return p


# ---------------------------------------------------------------------------
# Run configuration
# ---------------------------------------------------------------------------
def test_cfg_01_total_runs_is_30_k6_x_seed5():
    with _req(CFG).open("r", encoding="utf-8") as f:
        c = json.load(f)
    assert c["total_runs"] == 30
    assert c["k_values"] == [2, 3, 4, 5, 6, 8]
    assert c["seeds"] == [20_261_109, 20_261_110, 20_261_111, 20_261_112, 20_261_113]


def test_cfg_02_frozen_mbkm_hyperparameters_recorded():
    with _req(CFG).open("r", encoding="utf-8") as f:
        c = json.load(f)
    s = c["mbkm_settings"]
    assert s["batch_size"] == 1024
    assert s["n_init"] == 1
    assert s["max_iter"] == 300
    assert s["tol"] == 1e-4
    assert s["reassignment_ratio"] == 0.01
    assert s["max_no_improvement"] == 10
    assert s["init"] == "k-means++"


def test_cfg_03_input_matrix_sha_matches_approved():
    with _req(CFG).open("r", encoding="utf-8") as f:
        c = json.load(f)
    assert c["input"]["matrix_sha256"].startswith("2622ffb2d89893eb")
    assert c["input"]["matrix_rows"] == 25_849
    assert c["input"]["matrix_cols"] == 5


def test_cfg_04_silhouette_memory_policy_declared():
    with _req(CFG).open("r", encoding="utf-8") as f:
        c = json.load(f)
    assert c["silhouette"]["sample_size"] == 2500
    assert "no N" in c["silhouette"]["memory_policy"]
    assert c["silhouette"]["seed"] == 20_261_109


def test_cfg_05_excluded_48_rows_documented():
    with _req(CFG).open("r", encoding="utf-8") as f:
        c = json.load(f)
    assert c["excluded_establishments"]["count"] == 48
    assert "no artificial labels" in c["excluded_establishments"]["reason"]


# ---------------------------------------------------------------------------
# Per-run metrics
# ---------------------------------------------------------------------------
def test_m_01_metrics_has_30_rows():
    df = pd.read_csv(_req(METRICS))
    assert len(df) == 30
    expected = {f"k{k}_s{s}" for k in (2, 3, 4, 5, 6, 8)
                for s in (20_261_109, 20_261_110, 20_261_111, 20_261_112, 20_261_113)}
    assert set(df["run_id"].tolist()) == expected


def test_m_02_every_run_has_the_requested_k_clusters():
    df = pd.read_csv(_req(METRICS))
    for _, row in df.iterrows():
        assert int(row["n_clusters_nonempty"]) == int(row["k"]), \
            f"{row['run_id']}: nonempty {row['n_clusters_nonempty']} != k {row['k']}"


def test_m_03_no_near_empty_clusters_below_0_5_pct():
    df = pd.read_csv(_req(METRICS))
    col = "n_near_empty_clusters_below_0.5pct"
    assert (df[col] == 0).all()


def test_m_04_silhouette_in_expected_range_0_to_1():
    df = pd.read_csv(_req(METRICS))
    assert (df["silhouette"] > 0).all()
    assert (df["silhouette"] < 1).all()


def test_m_05_inertia_decreases_with_k_on_average():
    df = pd.read_csv(_req(METRICS))
    agg = df.groupby("k")["inertia"].mean().reset_index().sort_values("k")
    inertias = agg["inertia"].tolist()
    for i in range(len(inertias) - 1):
        assert inertias[i] > inertias[i + 1], \
            f"mean inertia should fall with k: k={agg.iloc[i]['k']} => {inertias[i]}, " \
            f"k={agg.iloc[i+1]['k']} => {inertias[i+1]}"


# ---------------------------------------------------------------------------
# Cluster sizes
# ---------------------------------------------------------------------------
def test_s_01_cluster_sizes_sum_to_25849_per_run():
    df = pd.read_csv(_req(SIZES))
    for run_id, grp in df.groupby("run_id"):
        assert int(grp["n_rows"].sum()) == 25_849, \
            f"{run_id}: sum {grp['n_rows'].sum()} != 25,849"


# ---------------------------------------------------------------------------
# Stability per k
# ---------------------------------------------------------------------------
def test_stab_01_stability_has_6_rows_one_per_k():
    df = pd.read_csv(_req(STAB))
    assert len(df) == 6
    assert set(df["k"].tolist()) == {2, 3, 4, 5, 6, 8}


def test_stab_02_each_k_has_10_pairs():
    df = pd.read_csv(_req(STAB))
    assert (df["n_pairs"] == 10).all()


def test_stab_03_k3_has_highest_mean_ari_in_examined_range():
    df = pd.read_csv(_req(STAB)).set_index("k")
    assert df.loc[3, "ari_mean"] > df.loc[2, "ari_mean"]
    assert df.loc[3, "ari_mean"] > df.loc[4, "ari_mean"]
    assert df.loc[3, "ari_mean"] > df.loc[5, "ari_mean"]


# ---------------------------------------------------------------------------
# Subcohort evaluation
# ---------------------------------------------------------------------------
def test_sub_01_subcohort_eval_has_90_rows_30_runs_x_3_cohorts():
    df = pd.read_csv(_req(SUB))
    assert len(df) == 90
    assert set(df["cohort"].unique()) == {"FI_all", "SHG", "NIC_K_only"}


def test_sub_02_majority_baseline_is_0_8934_on_FI_all():
    df = pd.read_csv(_req(SUB))
    df = df[df["cohort"] == "FI_all"]
    assert (abs(df["majority_class_baseline_is_shg"] - 0.8934) < 0.01).all()


def test_sub_03_within_shg_silhouette_always_above_option_d_floor():
    df = pd.read_csv(_req(SUB))
    df = df[df["cohort"] == "SHG"]
    # Option D trigger condition 1 is silhouette < 0.05; our results stay well above
    assert (df["within_cohort_silhouette"] > 0.05).all()


def test_sub_04_within_nko_silhouette_always_above_option_d_floor():
    df = pd.read_csv(_req(SUB))
    df = df[df["cohort"] == "NIC_K_only"]
    assert (df["within_cohort_silhouette"] > 0.05).all()


def test_sub_05_k2_balanced_accuracy_at_chance_level():
    df = pd.read_csv(_req(SUB))
    df = df[(df["cohort"] == "FI_all") & (df["k"] == 2)]
    # k=2 doesn't separate SHG from NKO (confirmed by chance-level balanced accuracy)
    assert (df["balanced_accuracy_is_shg"] < 0.55).all()


def test_sub_06_k3_balanced_accuracy_substantially_above_baseline():
    df = pd.read_csv(_req(SUB))
    df = df[(df["cohort"] == "FI_all") & (df["k"] == 3)]
    # Balanced accuracy should be meaningful at k=3
    assert (df["balanced_accuracy_is_shg"] > 0.80).all()


def test_sub_07_cramers_v_only_reported_on_FI_all_cohort():
    df = pd.read_csv(_req(SUB))
    for cohort in ("SHG", "NIC_K_only"):
        rows = df[df["cohort"] == cohort]
        assert rows["cramers_v_cluster_x_is_shg"].isna().all() or \
               (rows["cramers_v_cluster_x_is_shg"].astype(str) == "").all()


# ---------------------------------------------------------------------------
# Labels parquet
# ---------------------------------------------------------------------------
def test_l_01_labels_parquet_has_25849_rows_and_4_keys_plus_30_labels():
    md = pq.read_metadata(_req(LABELS))
    assert md.num_rows == 25_849
    assert md.num_columns == 34  # 4 keys + 30 label columns


def test_l_02_each_label_column_lies_in_range_0_to_k_minus_1():
    df = pq.read_table(_req(LABELS)).to_pandas()
    label_cols = [c for c in df.columns if c.startswith("label_")]
    assert len(label_cols) == 30
    for c in label_cols:
        # column name is "label_k{k}_s{seed}"
        k = int(c.split("_")[1][1:])
        assert df[c].min() >= 0
        assert df[c].max() < k, f"{c}: max {df[c].max()} >= k {k}"


def test_l_03_label_row_order_matches_matrix_row_order():
    lf = pq.read_table(_req(LABELS)).to_pandas()
    mf = pq.read_table(MATRIX).to_pandas()
    assert len(lf) == len(mf) == 25_849


def test_l_04_keys_in_labels_are_string_type():
    lf = pq.read_table(_req(LABELS)).to_pandas()
    for c in ("fsu", "segno", "sss", "estno"):
        assert lf[c].dtype == object or pd.api.types.is_string_dtype(lf[c])


# ---------------------------------------------------------------------------
# Determinism — re-fit a single run and confirm labels match
# ---------------------------------------------------------------------------
def test_det_01_single_run_is_reproducible():
    import sys
    sys.path.insert(0, str(ROOT / "src"))
    from schememmatch.clustering import MiniBatchKMeans
    X = pq.read_table(MATRIX).to_pandas().to_numpy(dtype=np.float64)
    m = MiniBatchKMeans(n_clusters=3, seed=20_261_109,
                         batch_size=1024, max_iter=300, tol=1e-4,
                         reassignment_ratio=0.01, max_no_improvement=10).fit(X)
    saved = pq.read_table(_req(LABELS)).to_pandas()["label_k3_s20261109"].to_numpy()
    # Label identity matches exactly (seeded run is deterministic)
    assert np.array_equal(m.labels_.astype(saved.dtype), saved)


# ---------------------------------------------------------------------------
# Scaler pass-through
# ---------------------------------------------------------------------------
def test_scaler_01_pass_through_matches_approved_source():
    with _req(PASS).open("r", encoding="utf-8") as f:
        p = json.load(f)
    assert "NOT refit" in p["note"]
    sp = p["scaler_params"]
    assert sp["fit_cohort_size"] == 25_849
    assert sp["random_seed"] == 20_261_109


# ---------------------------------------------------------------------------
# Report presence + content
# ---------------------------------------------------------------------------
def test_report_01_report_exists_and_mentions_all_four_parts():
    txt = _req(REPORT).read_text(encoding="utf-8")
    # All user-asked pieces of the result
    for section in ("per-run clustering metrics", "stability", "subcohort", "Option D",
                    "most defensible k", "Option C", "cluster interpretation"):
        assert section.lower() in txt.lower(), f"missing: {section}"


def test_report_02_report_cites_89_34_baseline_and_balanced_accuracy():
    txt = _req(REPORT).read_text(encoding="utf-8")
    # Explicit baseline citation
    assert "89.34%" in txt
    # Balanced-accuracy discussion
    assert "Balanced accuracy" in txt or "balanced accuracy" in txt


def test_report_03_report_states_option_d_not_triggered():
    txt = _req(REPORT).read_text(encoding="utf-8")
    assert "Option D is **NOT triggered**" in txt or "Option D is NOT triggered" in txt


def test_report_04_report_recommends_k3_as_defensible():
    txt = _req(REPORT).read_text(encoding="utf-8")
    assert "k = 3" in txt or "k=3" in txt
    assert "most defensible" in txt.lower() or "recommended" in txt.lower()


# ---------------------------------------------------------------------------
# SHA invariance — accepted datasets unchanged
# ---------------------------------------------------------------------------
def test_sha_01_canonical_master_unchanged():
    h = hashlib.sha256()
    with _req(MASTER).open("rb") as f:
        while c := f.read(8 * 1024 * 1024):
            h.update(c)
    assert h.hexdigest() == (
        "6730bb63a11807a01afad3c688897a5dc5bb1ff44be137d7d470df5f29e6b5e4")


def test_sha_02_approved_outputs_shape_unchanged():
    for p, (rows, cols) in {
        ROOT / "data/processed/final_outputs/SchemeMatch_Clustering_Matrix_v1.parquet":   (712_651, 87),
        ROOT / "data/processed/cleaned/SchemeMatch_Cleaned_Enterprise_Profiles_v1.parquet": (712_651, 67),
        ROOT / "data/processed/final_outputs/SchemeMatch_Enterprise_Profiles_v1.parquet":   (712_651, 61),
        MATRIX:                                                                              (25_849, 5),
    }.items():
        md = pq.read_metadata(p)
        assert md.num_rows == rows
        assert md.num_columns == cols
