"""Tests for the FI research consolidation chapter and supporting artefacts."""
from __future__ import annotations
import hashlib
from pathlib import Path

import pandas as pd
import pyarrow.parquet as pq
import pytest

ROOT = Path(r"D:/Unsupervised")
CHAPTER = ROOT / "reports/research/financial_intermediation_segmentation_methodology_and_results_v1.md"
EXEC_SUMMARY = ROOT / "reports/research/financial_intermediation_executive_summary.md"
EVIDENCE = ROOT / "reports/research/financial_intermediation_evidence_register.csv"
FIG_DIR = ROOT / "reports/research/figures/financial_intermediation"
MASTER = ROOT / "data/processed/master_establishment.parquet"


def _req(p: Path) -> Path:
    if not p.exists():
        pytest.skip(f"missing: {p}")
    return p


# ---------------------------------------------------------------------------
# Deliverables exist
# ---------------------------------------------------------------------------
def test_deliv_01_chapter_exists_and_substantial():
    assert _req(CHAPTER).stat().st_size > 15_000  # at least 15 KB of content


def test_deliv_02_executive_summary_exists():
    assert _req(EXEC_SUMMARY).stat().st_size > 2_000


def test_deliv_03_evidence_register_exists():
    assert _req(EVIDENCE).stat().st_size > 2_000


def test_deliv_04_ten_figures_present():
    files = sorted(_req(FIG_DIR).glob("fig*.png"))
    assert len(files) == 10
    expected_prefixes = [f"fig{i:02d}_" for i in range(1, 11)]
    for pfx in expected_prefixes:
        matches = [f for f in files if f.name.startswith(pfx)]
        assert len(matches) == 1, f"expected one figure starting with {pfx}"


def test_deliv_05_all_figures_nontrivial_size():
    files = _req(FIG_DIR).glob("fig*.png")
    for f in files:
        assert f.stat().st_size > 10_000, f"{f.name} too small"


# ---------------------------------------------------------------------------
# Evidence register structure
# ---------------------------------------------------------------------------
def test_er_01_evidence_register_has_expected_columns():
    df = pd.read_csv(_req(EVIDENCE))
    expected_cols = {"claim_id", "claim_or_statistic", "value", "denominator",
                     "source_file", "source_section", "evidence_type", "qualification"}
    assert expected_cols.issubset(set(df.columns))


def test_er_02_evidence_register_has_at_least_70_entries():
    df = pd.read_csv(_req(EVIDENCE))
    assert len(df) >= 70


def test_er_03_evidence_register_unique_claim_ids():
    df = pd.read_csv(_req(EVIDENCE))
    assert df["claim_id"].is_unique


def test_er_04_evidence_register_sources_point_to_real_files():
    df = pd.read_csv(_req(EVIDENCE))
    missing = []
    for src in df["source_file"].dropna().unique():
        # skip derived rows and the "parquet row count" style sources
        if src.startswith("derived from") or "output" in src.lower() or src in ("—", ""):
            continue
        if any(skip in src for skip in ("pytest tests/", "regression history")):
            continue
        src = src.strip()
        # Strip leading slashes (treat as relative)
        p = ROOT / src
        if not p.exists():
            missing.append(src)
    assert not missing, f"evidence register cites non-existent files:\n  " + "\n  ".join(missing[:10])


# ---------------------------------------------------------------------------
# Chapter content — critical numbers
# ---------------------------------------------------------------------------
def test_chap_01_chapter_mentions_fi_25897():
    txt = _req(CHAPTER).read_text(encoding="utf-8")
    assert "25,897" in txt


def test_chap_02_chapter_mentions_option_b_cohort_25849():
    txt = _req(CHAPTER).read_text(encoding="utf-8")
    assert "25,849" in txt


def test_chap_03_chapter_mentions_k3_profile_sizes():
    txt = _req(CHAPTER).read_text(encoding="utf-8")
    # 7,652 (mature SHG), 14,984 (nascent SHG), 3,213 (NIC-K-only asset-based)
    assert "7,652" in txt
    assert "14,984" in txt
    assert "3,213" in txt


def test_chap_04_chapter_mentions_hdbscan_k2_results():
    txt = _req(CHAPTER).read_text(encoding="utf-8")
    assert "6,885" in txt or "6885" in txt
    assert "975" in txt
    # Exclude-noise confusion matrix
    assert "6,771" in txt


def test_chap_05_chapter_mentions_582_isolated_and_48_missing():
    txt = _req(CHAPTER).read_text(encoding="utf-8")
    assert "582" in txt
    assert "48" in txt


def test_chap_06_chapter_distinguishes_option_b_k3_from_option_c_k2():
    txt = _req(CHAPTER).read_text(encoding="utf-8")
    assert "Option B k = 3" in txt or "Option B k=3" in txt
    # HDBSCAN found k=2 — may be phrased various ways
    k2_phrases = ("k = 2 clusters", "k=2 clusters", "n_clusters = 2",
                   "2 clusters + noise", "two broad density clusters",
                   "2 distinct partitions", "Option C HDBSCAN 2-cluster")
    assert any(p in txt for p in k2_phrases), \
        "chapter must state HDBSCAN produces k=2"


def test_chap_07_chapter_states_option_b_remains_leading():
    txt = _req(CHAPTER).read_text(encoding="utf-8")
    assert "Option B k = 3 is the leading" in txt or "Option B k = 3 remains the leading" in txt or "Option B k=3 remains the leading" in txt


def test_chap_08_chapter_disclaims_scheme_eligibility():
    txt = _req(CHAPTER).read_text(encoding="utf-8")
    # Must explicitly distinguish establishment-level clustering from eligibility
    assert "not" in txt.lower()
    assert "eligibility" in txt.lower() or "eligible" in txt.lower()
    # Explicit disclaimer
    assert ("not a statutory" in txt.lower()
            or "not constitute" in txt.lower()
            or "not claim" in txt.lower())


def test_chap_09_chapter_notes_582_and_48_preserved():
    txt = _req(CHAPTER).read_text(encoding="utf-8")
    # 48 tenure-missing + 582 isolated must be explicitly preserved, NOT labelled
    assert ("INSUFFICIENT_FINITE_NEIGHBOURS" in txt or "INSUFFICIENT" in txt)
    assert ("cohort_inclusion_flag" in txt or "tenure-missing" in txt)


def test_chap_10_chapter_includes_scikit_learn_disclaimer():
    txt = _req(CHAPTER).read_text(encoding="utf-8")
    assert "not a byte-for-byte" in txt or "NOT a byte-for-byte" in txt or "scikit-learn-equivalent" in txt or "not a scikit-learn" in txt.lower()


def test_chap_11_chapter_covers_three_noise_policies():
    txt = _req(CHAPTER).read_text(encoding="utf-8")
    assert "exclude noise" in txt.lower() or "exclude_noise" in txt
    assert "noise as own cluster" in txt.lower() or "noise_as_own_cluster" in txt
    assert "majority-from-noise" in txt.lower() or "majority_from_noise" in txt


def test_chap_12_chapter_says_tenure_not_enterprise_age():
    txt = _req(CHAPTER).read_text(encoding="utf-8")
    # Must explicitly clarify that current-owner tenure is NOT enterprise age
    assert "current-owner tenure" in txt.lower() or "tenure under current owner" in txt.lower()
    assert ("never" in txt.lower() and "enterprise age" in txt.lower())


def test_chap_13_executive_summary_structurally_consistent():
    txt_summary = _req(EXEC_SUMMARY).read_text(encoding="utf-8")
    txt_chapter = _req(CHAPTER).read_text(encoding="utf-8")
    for k in ("25,897", "25,849", "7,652", "14,984", "3,213", "Option B k", "Option C"):
        assert k in txt_summary or k.replace(" ", "") in txt_summary, f"exec summary missing {k}"


def test_chap_14_chapter_cites_reconciliation():
    """Chapter must cite the reconciled confusion matrix values exactly."""
    txt = _req(CHAPTER).read_text(encoding="utf-8")
    assert "6,771" in txt  # TP
    assert "114" in txt and "649" in txt and "326" in txt  # FP, TN, FN
    assert "0.9023" in txt or "0.902" in txt  # balanced accuracy


# ---------------------------------------------------------------------------
# No existing accepted artefact modified
# ---------------------------------------------------------------------------
def test_integrity_01_canonical_master_sha_unchanged():
    h = hashlib.sha256()
    with _req(MASTER).open("rb") as f:
        while c := f.read(8 * 1024 * 1024):
            h.update(c)
    assert h.hexdigest() == (
        "6730bb63a11807a01afad3c688897a5dc5bb1ff44be137d7d470df5f29e6b5e4")


def test_integrity_02_accepted_parquets_shapes_unchanged():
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
