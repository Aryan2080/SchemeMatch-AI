"""Validation tests for the HDBSCAN 8,000-row reporting audit."""
from __future__ import annotations
import hashlib
import json
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(r"D:/Unsupervised")
AUDIT = ROOT / "reports/experiments/fi_option_c_hdbscan_audit"
REPORT = ROOT / "reports/experiments/fi_option_c_clustering_results.md"
MASTER = ROOT / "data/processed/master_establishment.parquet"

A_METRICS = AUDIT / "A_subgroup_metrics.csv"
A_METHOD = AUDIT / "A_methodology.json"
B_PAIR = AUDIT / "B_pairwise_stability.csv"
B_PAIR_CLASS = AUDIT / "B_pairwise_stability_by_class.csv"
C_NOISE = AUDIT / "C_noise_reassessment.csv"
C_WORD = AUDIT / "C_noise_wording_justification.json"
D_OPTB = AUDIT / "D_optb_comparison.csv"
D_OPTB_SUM = AUDIT / "D_optb_comparison_summary.json"
# Final reconciliation (2026-11-10)
RECON_FINAL = AUDIT / "reconciliation_final.csv"
RECON_SUMMARY = AUDIT / "reconciliation_summary.json"
NOISE_SUPPORT = AUDIT / "noise_support_check.csv"


def _req(p: Path) -> Path:
    if not p.exists():
        pytest.skip(f"missing: {p}")
    return p


# ---------------------------------------------------------------------------
# Part A — subgroup metrics
# ---------------------------------------------------------------------------
def test_a_01_metrics_has_12_configs():
    df = pd.read_csv(_req(A_METRICS))
    assert len(df) == 12


def test_a_02_baseline_corrected_to_89_05():
    df = pd.read_csv(_req(A_METRICS))
    for _, row in df.iterrows():
        assert abs(float(row["baseline_majority_class_frac"]) - 0.8905) < 0.001


def test_a_03_balanced_accuracy_baseline_is_exactly_half():
    df = pd.read_csv(_req(A_METRICS))
    assert (df["balanced_accuracy_baseline_majority_only"] == 0.5).all()


def test_a_04_exclude_noise_balanced_accuracy_above_baseline():
    df = pd.read_csv(_req(A_METRICS))
    # Honest balanced accuracy: should exceed 0.5 (baseline) by a meaningful margin
    assert (df["exclude_noise__balanced_accuracy"] > 0.70).all()
    # And the SHG + NKO recalls should both be plausible (not 1.0 / 0.0)
    assert (df["exclude_noise__recall_shg"] > 0.85).all()
    assert (df["exclude_noise__recall_shg"] < 1.0).all()
    assert (df["exclude_noise__recall_nko"] > 0.80).all()
    assert (df["exclude_noise__recall_nko"] < 1.0).all()


def test_a_05_confusion_matrix_cells_populated():
    df = pd.read_csv(_req(A_METRICS))
    for col in ("exclude_noise__tp_shg", "exclude_noise__fp_shg",
                "exclude_noise__tn_shg_eq_nko", "exclude_noise__fn_shg"):
        assert (df[col] > 0).all(), f"{col} not populated"


def test_a_05b_mcs100_ms10_eom_confusion_matches_reconciliation():
    """The saved A_subgroup_metrics.csv confusion cells for mcs100_ms10_eom
    must match the ground-truth TP=6771, FP=114, TN=649, FN=326 from the
    reconciliation script."""
    df = pd.read_csv(_req(A_METRICS))
    row = df[df["config_id"] == "mcs100_ms10_eom"].iloc[0]
    assert int(row["exclude_noise__tp_shg"]) == 6771
    assert int(row["exclude_noise__fp_shg"]) == 114
    assert int(row["exclude_noise__tn_shg_eq_nko"]) == 649
    assert int(row["exclude_noise__fn_shg"]) == 326


def test_a_06_methodology_documents_three_policies():
    with _req(A_METHOD).open("r", encoding="utf-8") as f:
        d = json.load(f)
    assert "exclude_noise" in d["policies"]
    assert "majority_from_noise" in d["policies"]
    assert "noise_predicted_as_dataset_majority" in d["policies"]


def test_a_07_cramers_v_values_match_corrected():
    """Cramér's V should match the previously-reported 0.72-0.76 range."""
    df = pd.read_csv(_req(A_METRICS))
    for _, row in df.iterrows():
        assert 0.70 < float(row["cramers_v_noise_excluded"]) < 0.80


# ---------------------------------------------------------------------------
# Part B — 12-config stability
# ---------------------------------------------------------------------------
def test_b_01_pairwise_table_has_66_pairs():
    df = pd.read_csv(_req(B_PAIR))
    assert len(df) == 66  # C(12, 2)


def test_b_02_eom_vs_leaf_identical():
    """Same (mcs, ms) with different cluster_selection_method must give identical labels."""
    df = pd.read_csv(_req(B_PAIR_CLASS))
    sm = df[df["pair_class"] == "same_mcs_same_ms_diff_method"].iloc[0]
    assert float(sm["ari_full_mean"]) == 1.0
    assert float(sm["noise_jaccard_mean"]) == 1.0
    assert float(sm["pct_rows_identical_mean"]) == 100.0


def test_b_03_different_mcs_same_ms_identical():
    """Different min_cluster_size with same min_samples gives identical labels."""
    df = pd.read_csv(_req(B_PAIR_CLASS))
    dm = df[df["pair_class"] == "diff_mcs_same_ms"].iloc[0]
    assert float(dm["ari_full_mean"]) == 1.0
    assert float(dm["pct_rows_identical_mean"]) == 100.0


def test_b_04_diff_ms_similar_but_not_identical():
    """ms=10 vs ms=30 differ but remain highly similar (ARI > 0.9, > 97% rows identical)."""
    df = pd.read_csv(_req(B_PAIR_CLASS))
    dms = df[df["pair_class"] == "diff_ms"].iloc[0]
    assert 0.9 < float(dms["ari_full_mean"]) < 1.0
    assert float(dms["pct_rows_identical_mean"]) > 97.0
    # Noise jaccard should be ~0.48 (the ms=10 noise set is nested in ms=30)
    assert 0.3 < float(dms["noise_jaccard_mean"]) < 0.6


# ---------------------------------------------------------------------------
# Part C — noise reassessment
# ---------------------------------------------------------------------------
def test_c_01_noise_wording_justified_by_evidence():
    with _req(C_WORD).open("r", encoding="utf-8") as f:
        d = json.load(f)
    assert d["wording_high_value_noise_justified"] is True
    assert "NOT a discovered density cluster" in d["clarification"]


def test_c_02_noise_receipts_higher_than_cluster_0():
    with _req(C_WORD).open("r", encoding="utf-8") as f:
        d = json.load(f)
    assert float(d["noise_receipts_median_rs"]) > 2 * float(d["cluster_0_receipts_median_rs"])


def test_c_03_noise_reassessment_has_36_rows():
    df = pd.read_csv(_req(C_NOISE))
    assert len(df) == 36  # 12 configs × 3 groups each


def test_c_04_noise_group_has_distinctive_profile_vs_cluster_0():
    """Noise median receipts must exceed cluster 0 (SHG-core) median receipts
    by at least 2× in every config — distinctive-profile claim."""
    df = pd.read_csv(_req(C_NOISE))
    for cfg in df["config_id"].unique():
        noise = df[(df["config_id"] == cfg) & (df["label"] == "noise_-1")]
        c0 = df[(df["config_id"] == cfg) & (df["label"] == "cluster_0")]
        if noise.empty or c0.empty: continue
        n_rec = float(noise.iloc[0]["receipts_median_rs"])
        c0_rec = float(c0.iloc[0]["receipts_median_rs"])
        assert n_rec > 2 * c0_rec, (
            f"{cfg}: noise receipts {n_rec} not > 2× cluster_0 receipts {c0_rec}"
        )


# ---------------------------------------------------------------------------
# Part D — Option B comparison
# ---------------------------------------------------------------------------
def test_d_01_optb_summary_explains_missing_rows():
    with _req(D_OPTB_SUM).open("r", encoding="utf-8") as f:
        d = json.load(f)
    assert d["n_8k_sample"] == 8_000
    # Actual gap is small; must be < 100
    assert int(d["n_missing_from_option_b"]) < 100
    assert "48" in d["explanation_of_144_absent"]


def test_d_02_three_noise_policies_distinguished():
    with _req(D_OPTB_SUM).open("r", encoding="utf-8") as f:
        d = json.load(f)
    assert "all_shared_noise_as_own_cluster" in d["noise_handling_policies"]
    assert "exclude_noise" in d["noise_handling_policies"]


def test_d_03_ari_similar_across_noise_policies():
    df = pd.read_csv(_req(D_OPTB))
    # 12 configs × 3 policies = 36 rows
    assert len(df) == 36
    # All ARI values should be in a narrow range (0.20-0.30)
    assert (df["ari_vs_optb_k3"] > 0.15).all()
    assert (df["ari_vs_optb_k3"] < 0.40).all()


def test_d_04_exclude_noise_gives_lower_n():
    df = pd.read_csv(_req(D_OPTB))
    excl = df[df["noise_policy"] == "exclude_noise"]
    incl = df[df["noise_policy"] == "all_shared_noise_as_own_cluster"]
    # exclude_noise should have smaller n_used
    assert excl["n_used"].max() < incl["n_used"].min()


# ---------------------------------------------------------------------------
# Report content
# ---------------------------------------------------------------------------
def test_report_01_audit_addendum_present():
    txt = _req(REPORT).read_text(encoding="utf-8")
    assert "Addendum (reporting audit" in txt
    assert "89.05%" in txt
    assert "0.902" in txt  # corrected balanced accuracy


def test_report_02_report_declares_option_b_remains_leading():
    txt = _req(REPORT).read_text(encoding="utf-8")
    assert "Option B k=3 remains the leading" in txt


def test_report_03_report_clarifies_noise_not_a_cluster():
    txt = _req(REPORT).read_text(encoding="utf-8")
    assert "NOT a discovered density cluster" in txt or "not an additional business cluster" in txt


def test_report_04_report_says_12_configs_are_2_distinct_partitions():
    txt = _req(REPORT).read_text(encoding="utf-8")
    assert "only 2 distinct partitions" in txt or "only two distinct partitions" in txt or "2 distinct results" in txt


# ---------------------------------------------------------------------------
# Final reconciliation (2026-11-10)
# ---------------------------------------------------------------------------
def test_recon_01_three_policies_x_12_configs_rows():
    df = pd.read_csv(_req(RECON_FINAL))
    assert len(df) == 36
    assert set(df["policy"]) == {"exclude_noise", "noise_as_own_cluster", "majority_from_noise_only"}


def test_recon_02_mcs100_ms10_eom_exclude_noise_authoritative_values():
    df = pd.read_csv(_req(RECON_FINAL))
    row = df[(df["config_id"] == "mcs100_ms10_eom") & (df["policy"] == "exclude_noise")].iloc[0]
    assert int(row["evaluated_population"]) == 7860
    assert int(row["n_shg"]) == 7097
    assert int(row["n_nko"]) == 763
    assert int(row["tp"]) == 6771
    assert int(row["fp"]) == 114
    assert int(row["tn"]) == 649
    assert int(row["fn"]) == 326
    assert abs(float(row["raw_accuracy"]) - 0.9440) < 0.001
    assert abs(float(row["balanced_accuracy"]) - 0.9023) < 0.001
    assert abs(float(row["shg_recall"]) - 0.9541) < 0.001
    assert abs(float(row["nko_recall"]) - 0.8506) < 0.001
    assert abs(float(row["cramers_v"]) - 0.7227) < 0.001


def test_recon_03_noise_as_own_cluster_values():
    df = pd.read_csv(_req(RECON_FINAL))
    row = df[(df["config_id"] == "mcs100_ms10_eom") & (df["policy"] == "noise_as_own_cluster")].iloc[0]
    assert int(row["evaluated_population"]) == 8000
    assert int(row["n_shg"]) == 7124
    assert int(row["n_nko"]) == 876
    assert int(row["tp"]) == 6771
    assert int(row["fp"]) == 114
    assert abs(float(row["balanced_accuracy"]) - 0.9102) < 0.001


def test_recon_04_raw_baseline_uses_same_evaluation_population():
    """Under 'exclude_noise' baseline is majority / non-noise population (not full 8k).
    Under 'noise_as_own_cluster' baseline is majority / 8000."""
    df = pd.read_csv(_req(RECON_FINAL))
    for _, r in df.iterrows():
        n_shg = int(r["n_shg"]); n_nko = int(r["n_nko"]); n = int(r["evaluated_population"])
        expected_baseline = max(n_shg, n_nko) / n
        assert abs(float(r["raw_baseline_majority_only"]) - expected_baseline) < 0.0001


def test_recon_05_balanced_baseline_is_always_half():
    df = pd.read_csv(_req(RECON_FINAL))
    assert (df["balanced_accuracy_baseline"] == 0.5).all()


def test_recon_06_summary_declares_no_data_discrepancy():
    with _req(RECON_SUMMARY).open("r", encoding="utf-8") as f:
        d = json.load(f)
    assert d["no_data_discrepancy"] is True
    assert "transcription" in d["root_cause"].lower() or "typed" in d["root_cause"].lower()


def test_recon_07_noise_support_check_matches_hand_computed():
    df = pd.read_csv(_req(NOISE_SUPPORT))
    r = df[(df["config_id"] == "mcs100_ms10_eom") & (df["cluster_id"] == -1)].iloc[0]
    assert int(r["n_shg"]) == 27
    assert int(r["n_nko"]) == 113
    r0 = df[(df["config_id"] == "mcs100_ms10_eom") & (df["cluster_id"] == 0)].iloc[0]
    assert int(r0["n_shg"]) == 6771
    assert int(r0["n_nko"]) == 114
    r1 = df[(df["config_id"] == "mcs100_ms10_eom") & (df["cluster_id"] == 1)].iloc[0]
    assert int(r1["n_shg"]) == 326
    assert int(r1["n_nko"]) == 649


def test_recon_08_confusion_sum_equals_evaluated_population():
    df = pd.read_csv(_req(RECON_FINAL))
    for _, r in df.iterrows():
        tot = int(r["tp"]) + int(r["fp"]) + int(r["tn"]) + int(r["fn"])
        assert tot == int(r["evaluated_population"]), (
            f"{r['config_id']}/{r['policy']}: sum {tot} != eval_pop {r['evaluated_population']}"
        )


def test_recon_09_report_table_values_match_reconciliation():
    """Report must cite the correct TP/FP/TN/FN values and name the error cause."""
    txt = _req(REPORT).read_text(encoding="utf-8")
    assert "6,771" in txt  # TP from exclude_noise (authoritative value)
    assert "114" in txt and "649" in txt and "326" in txt
    # The incorrect first-draft values may appear ONLY in an error-explanation context
    if "6,768" in txt:
        idx = txt.find("6,768")
        window = txt[max(0, idx - 200): idx + 200]
        # The window must contain some error-flagging word
        assert any(w in window.lower() for w in ("hand-typed", "transcription", "incorrectly", "typed incorrectly", "first draft")), \
            f"6,768 appears but not in an error-reference context: ...{window}..."
    # The report should name the error cause explicitly
    assert "transcription" in txt.lower() or "hand-typed" in txt.lower()


# ---------------------------------------------------------------------------
# Canonical SHAs unchanged
# ---------------------------------------------------------------------------
def test_sha_01_master_unchanged():
    import pyarrow.parquet as pq
    h = hashlib.sha256()
    with _req(MASTER).open("rb") as f:
        while c := f.read(8 * 1024 * 1024):
            h.update(c)
    assert h.hexdigest() == (
        "6730bb63a11807a01afad3c688897a5dc5bb1ff44be137d7d470df5f29e6b5e4")


def test_sha_02_accepted_outputs_shape_unchanged():
    import pyarrow.parquet as pq
    for p, (rows, cols) in {
        ROOT / "data/processed/preprocessing/SchemeMatch_FI_OptionB_Matrix_v1.parquet": (25_849, 5),
        ROOT / "data/processed/final_outputs/SchemeMatch_Clustering_Matrix_v1.parquet": (712_651, 87),
        ROOT / "data/processed/cleaned/SchemeMatch_Cleaned_Enterprise_Profiles_v1.parquet": (712_651, 67),
        ROOT / "data/processed/final_outputs/SchemeMatch_Enterprise_Profiles_v1.parquet": (712_651, 61),
        ROOT / "data/processed/experiments/fi_option_b/labels_all_runs.parquet": (25_849, 34),
        ROOT / "data/processed/experiments/fi_option_c/pam_labels_4k.parquet": (4_000, 11),
        ROOT / "data/processed/experiments/fi_option_c_hdbscan/labels_hdbscan_8000.parquet": (8_000, 24),
    }.items():
        md = pq.read_metadata(p)
        assert md.num_rows == rows, f"{p} rows changed"
        assert md.num_columns == cols, f"{p} cols changed"
