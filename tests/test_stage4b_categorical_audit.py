"""Contracts for the Stage 4B Phase 1 categorical audit outputs."""

import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
AUDIT = ROOT / "reports" / "general_clustering" / "stage4b_phase1"
FEATURES = {"ownership_form", "nic_section", "b2i209", "b2i227", "b2i222", "b2i223"}


def _rows(name):
    with (AUDIT / name).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def test_target_population_and_holdout_sealing_contract():
    coverage = json.loads((AUDIT / "stage4b_categorical_coverage_v1.json").read_text(encoding="utf-8"))
    assert coverage["counts_from_manifest"] == {"HOLDOUT": 99373, "DISCOVERY": 463255, "VALIDATION": 99255}
    assert coverage["holdout_feature_values_accessed"] is False
    assert coverage["holdout_feature_values_materialized"] is False
    assert coverage["b2i210_included"] is False
    assert coverage["audited_feature_splits_only"]["DISCOVERY"]["rows"] == 463255
    assert coverage["audited_feature_splits_only"]["VALIDATION"]["rows"] == 99255


def test_distributions_are_discovery_validation_only_and_conserve_responses():
    rows = _rows("stage4b_categorical_distributions_v1.csv")
    assert {row["feature"] for row in rows} == FEATURES
    assert {row["split"] for row in rows} == {"DISCOVERY", "VALIDATION"}
    for split in ("DISCOVERY", "VALIDATION"):
        for feature in FEATURES:
            part = [r for r in rows if r["split"] == split and r["feature"] == feature]
            assert len(part) > 0
            assert sum(int(r["count"]) for r in part) == int(part[0]["valid_responses"])


def test_missingness_invalidity_and_population_loss_are_explicit():
    rows = _rows("stage4b_categorical_missingness_v1.csv")
    assert {r["feature"] for r in rows} == FEATURES
    assert {r["split"] for r in rows} == {"DISCOVERY", "VALIDATION"}
    for row in rows:
        assert int(row["missing_count"]) == 0
        assert int(row["invalid_count"]) == 0
        assert int(row["structural_nonapplicability_count"]) == 0
        assert int(row["applicable_but_unanswered_count"]) == 0
        assert int(row["additional_rows_lost_if_feature_used_alone"]) == 0


def test_b2i209_codebook_and_conditional_item_boundary():
    rows = _rows("stage4b_categorical_distributions_v1.csv")
    code1 = [r for r in rows if r["feature"] == "b2i209" and r["category"].startswith("1 —")]
    code2 = [r for r in rows if r["feature"] == "b2i209" and r["category"].startswith("2 —")]
    code3 = [r for r in rows if r["feature"] == "b2i209" and r["category"].startswith("3 —")]
    assert len(code1) == len(code2) == len(code3) == 2
    assert all(int(r["count"]) == 0 for r in code1)
    assert all(int(r["count"]) > 0 for r in code2 + code3)
    manifest = _rows("stage4b_categorical_feature_manifest_v1.csv")
    assert {r["feature"] for r in manifest} == FEATURES
    item209 = next(r for r in manifest if r["feature"] == "b2i209")
    assert "1=NPI with major income from donations/grants" in item209["meaning_and_codebook"]
    assert "2=NPI with major income from other sources" in item209["meaning_and_codebook"]
    assert "3=not an NPI" in item209["meaning_and_codebook"]
    assert "PDF p.18" in item209["questionnaire_reference"]
    assert "not included" in item209["questionnaire_reference"]


def test_nominal_redundancy_and_integrity_contracts():
    redundancy = _rows("stage4b_categorical_redundancy_v1.csv")
    assert len(redundancy) == 30
    assert {r["split"] for r in redundancy} == {"DISCOVERY", "VALIDATION"}
    assert all(0 <= float(r["normalized_mutual_information"]) <= 1 for r in redundancy)
    assert not any(r["strong_redundancy_flag_nmi_ge_0_80"] == "True" for r in redundancy)

    before = json.loads((AUDIT / "stage4b_integrity_before.json").read_text(encoding="utf-8"))
    after = json.loads((AUDIT / "stage4b_integrity_after.json").read_text(encoding="utf-8"))
    assert before["master_sha256"] == after["master_sha256"]
    assert before["stage1a_manifest_sha256"] == after["stage1a_manifest_sha256"]
    assert before["five_canonical_artifacts"] == after["five_canonical_artifacts"]
    assert before["raw_csv_baseline"] == after["raw_csv_baseline"]


def test_raw_csv_scan_retains_only_approved_source_cells():
    import sys

    sys.path.insert(0, str(ROOT / "scripts" / "experiments" / "general_clustering"))
    from audit_stage4b_categoricals import selected_csv_cells

    cells = [f"v{i}" for i in range(42)]
    cells[14] = "55"  # b2i202a
    cells[18] = "1"   # b2i204
    cells[21] = "SENSITIVE_MUST_NOT_RETAIN"
    cells[23] = "3"   # b2i209
    cells[24] = "CONDITIONAL_MUST_NOT_RETAIN"  # b2i210
    cells[36] = "1"   # b2i222
    cells[37] = "2"   # b2i223
    cells[41] = "1"   # b2i227
    approved = {14, 18, 23, 36, 37, 41}

    retained = selected_csv_cells(",".join(cells) + "\n", approved)
    assert set(retained) == approved
    assert retained[14] == "55"
    assert retained[23] == "3"
    assert 21 not in retained and 24 not in retained
