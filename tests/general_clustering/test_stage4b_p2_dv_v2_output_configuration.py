"""Synthetic-only coverage for the P2-DV v2 output configuration."""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/experiments/general_clustering"))
import build_stage4b_p2_dv_representations as p2dv


def temp_configuration(tmp_path: Path) -> p2dv.OutputConfiguration:
    return replace(
        p2dv.V2_OUTPUT_CONFIGURATION,
        data_output=tmp_path / "data" / "p2_dv" / "v2",
        report_output=tmp_path / "reports" / "p2_dv" / "v2",
    )


def test_explicit_v2_selection_is_accepted():
    args = p2dv.parse_cli_args(["--run", "--output-version", "v2"])
    assert args.run is True
    assert args.output_version == "v2"
    assert p2dv.get_output_configuration(args.output_version) is p2dv.V2_OUTPUT_CONFIGURATION


def test_run_without_explicit_output_version_is_rejected():
    with pytest.raises(p2dv.P2DVError, match="requires an explicit --output-version v2"):
        p2dv.parse_cli_args(["--run"])


@pytest.mark.parametrize("version", ["v1", "v3", "V2", ""])
def test_unsupported_output_versions_are_rejected(version):
    with pytest.raises(p2dv.P2DVError, match="Unsupported output version"):
        p2dv.parse_cli_args(["--run", "--output-version", version])


def test_v2_data_and_report_directories_are_exact():
    config = p2dv.get_output_configuration("v2")
    assert config.data_output == p2dv.ROOT / "data/processed/general_clustering/stage4b_phase2/p2_dv/v2"
    assert config.report_output == p2dv.ROOT / "reports/general_clustering/stage4b_phase2/p2_dv/v2"
    assert config.access_report == config.report_output / "p2_dv_access_boundary_amendment_v2.md"


def test_v2_artifact_filenames_and_manifest_identifiers_are_exact():
    config = p2dv.get_output_configuration("v2")
    assert list(config.data_artifacts.values()) == [
        "discovery_categorical_v2.parquet",
        "validation_categorical_v2.parquet",
        "discovery_mixed_v2.parquet",
        "validation_mixed_v2.parquet",
        "discovery_keys_v2.parquet",
        "validation_keys_v2.parquet",
    ]
    assert list(config.report_artifacts.values()) == [
        "discovery_category_mapping_v2.json",
        "discovery_categorical_distributions_v2.csv",
        "validation_categorical_distributions_v2.csv",
        "p2_dv_representation_manifest_v2.json",
        "p2_dv_validation_report_v2.md",
        "p2_dv_access_boundary_amendment_v2.md",
    ]
    assert config.mapping_id == "stage4b_phase1_discovery_observed_category_vocabulary_v2"
    assert config.manifest_id == "stage4b_p2_dv_representation_v2"


def test_v1_destination_constants_remain_unchanged():
    assert p2dv.DATA_OUTPUT == p2dv.ROOT / "data/processed/general_clustering/stage4b_phase2/p2_dv"
    assert p2dv.REPORT_OUTPUT == p2dv.ROOT / "reports/general_clustering/stage4b_phase2/p2_dv"
    assert p2dv.ACCESS_REPORT == p2dv.ROOT / "reports/general_clustering/stage4b_phase2/p2_dv_access_boundary_amendment_v1.md"


def test_version_selection_dispatch_does_not_access_data_or_matrices(monkeypatch):
    selected = []

    def capture(configuration):
        selected.append(configuration)

    def forbidden(*_args, **_kwargs):
        pytest.fail("output-version selection accessed project data")

    monkeypatch.setattr(p2dv, "_create_outputs", capture)
    monkeypatch.setattr(p2dv, "_load_split_matrix", forbidden)
    monkeypatch.setattr(p2dv, "_scan_raw_l2", forbidden)
    p2dv.main(["--run", "--output-version", "v2"])
    assert selected == [p2dv.V2_OUTPUT_CONFIGURATION]


@pytest.mark.parametrize("existing", ["data", "reports"])
def test_existing_v2_destination_is_refused_before_any_data_access(
    tmp_path, monkeypatch, existing
):
    config = temp_configuration(tmp_path)
    destination = config.data_output if existing == "data" else config.report_output
    destination.mkdir(parents=True)
    marker = destination / "synthetic-preserve.txt"
    marker.write_text("keep", encoding="utf-8")

    def forbidden(*_args, **_kwargs):
        pytest.fail("destination preflight happened after data access")

    monkeypatch.setattr(p2dv, "_load_split_matrix", forbidden)
    monkeypatch.setattr(p2dv, "_scan_raw_l2", forbidden)
    with pytest.raises(p2dv.P2DVError, match="Refusing to overwrite existing v2 output"):
        p2dv._create_outputs(config)
    assert marker.read_text(encoding="utf-8") == "keep"


def test_publication_failure_rolls_back_first_directory(tmp_path, monkeypatch):
    config = temp_configuration(tmp_path)
    stage_root = tmp_path / "stage"
    stage_data = stage_root / "data"
    stage_reports = stage_root / "reports"
    stage_data.mkdir(parents=True)
    stage_reports.mkdir()
    (stage_data / "synthetic-data.txt").write_text("data", encoding="utf-8")
    (stage_reports / "synthetic-report.txt").write_text("report", encoding="utf-8")

    original_rename = p2dv.os.rename

    def fail_report_publish(source, destination):
        if Path(destination) == config.report_output:
            raise OSError("synthetic report publication failure")
        return original_rename(source, destination)

    monkeypatch.setattr(p2dv.os, "rename", fail_report_publish)
    with pytest.raises(p2dv.P2DVError, match="published outputs were rolled back"):
        p2dv.publish_staged_outputs(config, stage_data, stage_reports)

    assert not config.data_output.exists()
    assert not config.report_output.exists()
    assert (stage_data / "synthetic-data.txt").read_text(encoding="utf-8") == "data"
    assert (stage_reports / "synthetic-report.txt").read_text(encoding="utf-8") == "report"


def test_validation_rejection_report_is_published_atomically(tmp_path, monkeypatch):
    config = temp_configuration(tmp_path)
    monkeypatch.setattr(p2dv, "ROOT", tmp_path)

    p2dv.publish_validation_rejection_report(config, {"b2i227": ["synthetic-new-level"]})

    report = config.report_output / config.report_artifacts["validation_report"]
    assert config.report_output.is_dir()
    assert report.read_text(encoding="utf-8").endswith("\n")
    assert "synthetic-new-level" in report.read_text(encoding="utf-8")
    assert not list((tmp_path / ".tmp").glob("p2_dv_v2_rejection_*"))


def test_rejection_report_write_failure_leaves_no_destination_or_staging(
    tmp_path, monkeypatch
):
    config = temp_configuration(tmp_path)
    monkeypatch.setattr(p2dv, "ROOT", tmp_path)
    original_write_text = Path.write_text

    def fail_staged_report_write(path, *args, **kwargs):
        if path.parent.name.startswith("p2_dv_v2_rejection_"):
            original_write_text(path, "partial synthetic report", *args, **kwargs)
            raise OSError("synthetic write failure")
        return original_write_text(path, *args, **kwargs)

    monkeypatch.setattr(Path, "write_text", fail_staged_report_write)
    with pytest.raises(p2dv.P2DVError, match="could not be written or atomically published"):
        p2dv.publish_validation_rejection_report(config, {"b2i227": ["synthetic-new-level"]})

    assert not config.report_output.exists()
    assert not list((tmp_path / ".tmp").glob("p2_dv_v2_rejection_*"))


def test_rejection_report_rename_failure_leaves_no_destination_or_staging(
    tmp_path, monkeypatch
):
    config = temp_configuration(tmp_path)
    monkeypatch.setattr(p2dv, "ROOT", tmp_path)
    original_rename = p2dv.os.rename

    def fail_rejection_publish(source, destination):
        if Path(destination) == config.report_output:
            raise OSError("synthetic rename failure")
        return original_rename(source, destination)

    monkeypatch.setattr(p2dv.os, "rename", fail_rejection_publish)
    with pytest.raises(p2dv.P2DVError, match="could not be written or atomically published"):
        p2dv.publish_validation_rejection_report(config, {"b2i227": ["synthetic-new-level"]})

    assert not config.report_output.exists()
    assert not list((tmp_path / ".tmp").glob("p2_dv_v2_rejection_*"))


def test_rejection_report_preserves_preexisting_destination(tmp_path, monkeypatch):
    config = temp_configuration(tmp_path)
    monkeypatch.setattr(p2dv, "ROOT", tmp_path)
    config.report_output.mkdir(parents=True)
    marker = config.report_output / "preserve.txt"
    marker.write_text("existing synthetic destination", encoding="utf-8")

    with pytest.raises(p2dv.P2DVError, match="Refusing to overwrite existing v2"):
        p2dv.publish_validation_rejection_report(config, {"b2i227": ["synthetic-new-level"]})

    assert marker.read_text(encoding="utf-8") == "existing synthetic destination"
    assert not list((tmp_path / ".tmp").glob("p2_dv_v2_rejection_*"))


def test_rejection_report_failures_leave_v1_destinations_unchanged(tmp_path, monkeypatch):
    config = temp_configuration(tmp_path)
    monkeypatch.setattr(p2dv, "ROOT", tmp_path)
    v1_data = tmp_path / "v1-data"
    v1_reports = tmp_path / "v1-reports"
    v1_access = tmp_path / "v1-access.md"
    v1_data.mkdir()
    v1_reports.mkdir()
    (v1_data / "marker.txt").write_text("v1 data", encoding="utf-8")
    (v1_reports / "marker.txt").write_text("v1 reports", encoding="utf-8")
    v1_access.write_text("v1 access report", encoding="utf-8")
    monkeypatch.setattr(p2dv, "DATA_OUTPUT", v1_data)
    monkeypatch.setattr(p2dv, "REPORT_OUTPUT", v1_reports)
    monkeypatch.setattr(p2dv, "ACCESS_REPORT", v1_access)
    original_rename = p2dv.os.rename

    def fail_rejection_publish(source, destination):
        if Path(destination) == config.report_output:
            raise OSError("synthetic rename failure")
        return original_rename(source, destination)

    monkeypatch.setattr(p2dv.os, "rename", fail_rejection_publish)
    with pytest.raises(p2dv.P2DVError):
        p2dv.publish_validation_rejection_report(config, {"b2i227": ["synthetic-new-level"]})

    assert (v1_data / "marker.txt").read_text(encoding="utf-8") == "v1 data"
    assert (v1_reports / "marker.txt").read_text(encoding="utf-8") == "v1 reports"
    assert v1_access.read_text(encoding="utf-8") == "v1 access report"
