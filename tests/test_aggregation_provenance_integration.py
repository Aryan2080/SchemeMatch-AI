"""Synthetic integration coverage for the Stage 2 provenance orchestration."""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pandas as pd
import pytest

from schememmatch import aggregation
from schememmatch.aggregation_provenance import (
    AggregationRunRecorder,
    CACHE_HIT_VERIFIED,
    artifact_identity,
    artifact_manifest_path,
    read_json_strict,
    validate_cached_artifact,
)
from schememmatch.io_utils import (
    NumericTokenValidationError,
    current_strict_validation_trace,
    iter_csv_chunks,
    strict_numeric_frame_column,
)


ROOT = Path(__file__).resolve().parents[1]
DRIVER_PATH = ROOT / "scripts/execute_aggregations.py"
FIELDS = {
    "L5": ["b4c2", "b4c3"],
    "L6": ["b5c2", "b5c4"],
    "L7": ["b6c2", "b6c3"],
    "L8": ["b7pt1b7pt2c2", "b7pt1b7pt2c3"],
    "L9": ["b8c2", "b8c3", "b8c4", "b8c5", "b8c6", "b8c7", "b8c8", "b8c9"],
    "L10": ["b9c2", "b8c3"],
    "L11": ["b10c2", "b10c3", "b10c4", "b10c5", "b10c6"],
    "L12": ["b11c2", "b11c3", "b11c4"],
    "L15": [
        "b13i1301", "b13i1302", "b13i1303", "b13i1304", "b13i1305",
        "b13i1306", "b13i1307", "b13i1308", "b13i1309", "b13i1311",
        "b13i1312", "b13i1313", "b13i1314", "b13i1315", "b13i1316",
        "b13i1317", "b13i1318", "b13i1319", "b13i1321", "b13i1322",
        "b13i1323", "b13i1324",
    ],
}


def _load_driver(name: str):
    spec = importlib.util.spec_from_file_location(name, DRIVER_PATH)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _frame_for(tag: str, keys: list[tuple[str, ...]]) -> pd.DataFrame:
    repeated = keys if tag == "L15" else [key for key in keys for _ in range(2)]
    columns = {name: [part[i] for part in repeated] for i, name in enumerate(aggregation.KEY)}
    defaults = {
        "L5": ("b4c2", ["511", "549"], "b4c3", ["10", "10"]),
        "L6": ("b5c2", ["501", "509"], "b5c4", ["5", "5"]),
        "L7": ("b6c2", ["731", "749"], "b6c3", ["2", "2"]),
        "L8": ("b7pt1b7pt2c2", ["765", "766"], "b7pt1b7pt2c3", ["1", "3"]),
        "L10": ("b9c2", ["901", "939"], "b8c3", ["2", "2"]),
        "L12": ("b11c2", ["1101", "1119"], "b11c3", ["2", "2"]),
    }
    if tag in defaults:
        item_col, item_values, value_col, value_values = defaults[tag]
        columns[item_col] = item_values * len(keys)
        columns[value_col] = value_values * len(keys)
    elif tag == "L9":
        columns["b8c2"] = ["781", "789"] * len(keys)
        for column in FIELDS[tag][1:]:
            columns[column] = ["1", "1"] * len(keys)
    elif tag == "L11":
        columns["b10c2"] = ["1001", "1002"] * len(keys)
        for column in FIELDS[tag][1:]:
            columns[column] = ["1", "1"] * len(keys)
    elif tag == "L15":
        columns.update({field: ["1"] * len(keys) for field in FIELDS[tag]})
    if tag == "L12":
        columns["b11c4"] = ["1", "1"] * len(keys)
    return pd.DataFrame(columns)


def test_synthetic_phase_a_to_f_lineage_and_cross_run_cache_hit(tmp_path, monkeypatch, request):
    """Run actual phase orchestration with fabricated rows and isolated paths."""
    driver_name = "synthetic_m2f_integration_driver"
    driver = _load_driver(driver_name)
    def cleanup_driver():
        if driver._ACTIVE_VALIDATION_TRACE is not None:
            driver._mark_active_run_failed(RuntimeError("synthetic test cleanup"))
        sys.modules.pop(driver_name, None)
    request.addfinalizer(cleanup_driver)
    monkeypatch.setattr(driver, "REPOSITORY_ROOT", tmp_path)
    monkeypatch.setattr(driver, "L2_ROW_COUNT", 2)

    run_root = tmp_path / "aggregation_runs/run-one"
    source_identity = {"source_bundle_sha256": "a" * 64, "worktree_dirty": True}
    runtime = {"python": "synthetic", "dependencies": {}}
    recorder = AggregationRunRecorder(
        run_root=run_root, run_id="run-one", repo_root=tmp_path,
        source_identity=source_identity, runtime=runtime,
    )
    monkeypatch.setattr(driver, "_ACTIVE_RECORDER", recorder)
    monkeypatch.setattr(driver, "_interim_dir", lambda: run_root / "interim")
    monkeypatch.setattr(driver, "_processed_dir", lambda: run_root / "processed")

    keys = [("001", "01", "1", "01"), ("002", "01", "1", "01")]
    l2 = pd.DataFrame({
        aggregation.KEY[0]: [key[0] for key in keys],
        aggregation.KEY[1]: [key[1] for key in keys],
        aggregation.KEY[2]: [key[2] for key in keys],
        aggregation.KEY[3]: [key[3] for key in keys],
        "b2i204": ["1", "4"], "b2i220": ["1", "2"], "b2i215": ["2010", "2020"],
    })
    l6_orphan = pd.DataFrame({
        aggregation.KEY[0]: ["999"], aggregation.KEY[1]: ["01"],
        aggregation.KEY[2]: ["1"], aggregation.KEY[3]: ["01"],
        "b5c2": ["501"], "b5c4": ["5"],
    })
    raw_root = tmp_path / "raw"
    raw_root.mkdir()
    raw_paths = {}
    frames = {tag: _frame_for(tag, keys) for tag in FIELDS}
    for tag in ("L2", "L3", "L5", "L6", "L7", "L8", "L9", "L10", "L11", "L12", "L15"):
        raw_path = raw_root / f"asuse{tag}.csv"
        if tag == "L2":
            frame = l2
        elif tag == "L3":
            frame = pd.DataFrame({name: [key[i] for key in keys]
                                  for i, name in enumerate(aggregation.KEY)})
        elif tag == "L6":
            orphan = pd.DataFrame({
                aggregation.KEY[0]: ["999"], aggregation.KEY[1]: ["01"],
                aggregation.KEY[2]: ["1"], aggregation.KEY[3]: ["01"],
                "b5c2": ["501"], "b5c4": ["5"],
            })
            frame = pd.concat([frames["L6"], orphan], ignore_index=True)
        elif tag in frames:
            frame = frames[tag]
        else:
            frame = pd.DataFrame({name: [] for name in aggregation.KEY})
        frame.to_csv(raw_path, index=False)
        raw_paths[tag] = raw_path
    monkeypatch.setattr(driver, "resolve_raw_path", lambda stem: raw_paths[stem.removeprefix("asuse")])
    monkeypatch.setattr(aggregation, "resolve_raw_path", lambda stem: raw_paths[stem.removeprefix("asuse")])

    monkeypatch.setattr(aggregation, "iter_csv_chunks", iter_csv_chunks)

    l2_path = driver.phase_a_l2_to_parquet()
    derived_path = driver.phase_a_l2_derived()
    l3_path = driver.phase_b_l3()
    l2_keys_str = set(
        l2[aggregation.KEY].astype("string").agg("|".join, axis=1).tolist()
    )
    orphan_count = driver.phase_c_orphans(l2_keys_str)
    key_tuples = set(tuple(row) for row in keys)
    stats = driver.phase_d_aggregates(key_tuples)
    master_path, master = driver.phase_e_master()
    # Avoid optional tabulate dependency; exercise report lineage with a synthetic formatter.
    monkeypatch.setattr(pd.DataFrame, "to_markdown", lambda self, *args, **kwargs: self.to_string(index=False))
    summary_path = driver.phase_f_report(stats, orphan_count, master)
    recorder.mark_complete()
    assert l2_path.exists() and derived_path.exists() and l3_path.exists()
    assert orphan_count == 1
    assert set(stats) == set(FIELDS)
    assert len(master) == 2 and master_path.exists() and summary_path.exists()
    run_record = read_json_strict(recorder.run_manifest_path)
    assert run_record["status"] == "SUCCEEDED"
    stage_records = {stage["stage_id"]: stage for stage in run_record["stages"]}
    assert stage_records["B_L3_BASE"]["validation"]["status"] == "not_applicable"
    assert stage_records["C_L6_ORPHANS"]["validation"]["status"] == "not_applicable"
    for artifact, fields in (("l2_base", ["b2i204", "b2i220", "b2i215"]),
                             ("l2_derived", ["b2i204", "b2i220", "b2i215"])):
        validation = read_json_strict(artifact_manifest_path(
            run_root / f"interim/{artifact}.parquet"
        ))["validation"]
        assert validation["validated_fields"] == fields
        assert validation["observed_fields"] == sorted(fields)
    master_manifest = read_json_strict(artifact_manifest_path(master_path))
    parent_states = {item["artifact_id"]: item["status"]
                     for item in master_manifest["validation"]["parent_evidence"]}
    assert parent_states["l3_base"] == "not_applicable"
    for tag, fields in FIELDS.items():
        artifact = run_root / "interim" / f"{tag.lower()}_agg.parquet"
        validation = read_json_strict(artifact_manifest_path(artifact))["validation"]
        assert validation["validated_fields"] == fields
        assert validation["observed_fields"] == sorted(fields)
        assert [item["field_name"] for item in validation["field_evidence"]] == fields
        assert all(item["validated_element_count"] > 0 for item in validation["field_evidence"])
        assert validation["expected_row_count"] == validation["observed_row_count"]
        assert validation["expected_batch_count"] == validation["observed_unique_batch_count"]
        assert all(item["coverage"] == "complete_reader_issued_scope"
                   for item in validation["field_evidence"])

    # Verify the completed old run, then record a reuse in an independent new run.
    cached_path = run_root / "interim/l5_agg.parquet"
    cached_manifest_path = artifact_manifest_path(cached_path)
    cached_manifest = read_json_strict(cached_manifest_path)
    expected = {key: cached_manifest[key] for key in (
        "stage_id", "artifact_id", "source_identity", "configuration", "inputs",
        "parents", "validation", "runtime",
    )}
    assert validate_cached_artifact(cached_path, expected=expected, repo_root=tmp_path) == CACHE_HIT_VERIFIED
    second = AggregationRunRecorder(
        run_root=tmp_path / "aggregation_runs/run-two", run_id="run-two",
        repo_root=tmp_path, source_identity=source_identity, runtime=runtime,
    )
    monkeypatch.setattr(driver, "_ACTIVE_RECORDER", second)
    driver._begin_stage(
        "D_L5", "l5_agg", [("input:asuseL5", raw_paths["L5"])], [],
        {"table": "L5", "aggregator": "aggregate_l5", "argument_spec": "noargs"},
        {"status": "passed", "policy_id": "m2b_strict_numeric_tokens_v1",
         "validated_fields": FIELDS["L5"], "scope_id": "input:asuseL5",
         "source_ref": raw_paths["L5"].resolve().as_posix(), "invocation_mode": "single"},
    )
    assert driver._skip_if_exists(cached_path, stage_id="D_L5") is True
    second.mark_complete()
    assert second.manifest["stages"][0]["reused_from_run_id"] == "run-one"


def test_mid_stage_failure_resets_trace_and_cannot_complete_run(tmp_path, monkeypatch, request):
    driver_name = "synthetic_m2f_failure_driver"
    driver = _load_driver(driver_name)
    request.addfinalizer(lambda: sys.modules.pop(driver_name, None))
    monkeypatch.setattr(driver, "REPOSITORY_ROOT", tmp_path)
    raw = tmp_path / "synthetic-input.csv"
    raw.write_text("amount\nmalformed\n", encoding="utf-8")
    recorder = AggregationRunRecorder(
        run_root=tmp_path / "run-failed", run_id="run-failed",
        repo_root=tmp_path, source_identity={"source_bundle_sha256": "b" * 64},
        runtime={"python": "synthetic"},
    )
    monkeypatch.setattr(driver, "_ACTIVE_RECORDER", recorder)
    driver._begin_stage(
        "D_SYNTHETIC", "synthetic", [("input:fixture", raw)], [], {"synthetic": True},
        {"status": "passed", "policy_id": "m2b_strict_numeric_tokens_v1",
         "validated_fields": ["amount"], "scope_id": "input:fixture",
         "source_ref": raw.resolve().as_posix(), "expected_row_count": 1},
    )
    with pytest.raises(NumericTokenValidationError):
        for frame in iter_csv_chunks(
            raw, validation_scope_id="input:fixture", preserve_nonempty_tokens=True
        ):
            strict_numeric_frame_column(frame, field_name="amount", scope_id="input:fixture")
    driver._mark_active_run_failed(NumericTokenValidationError("amount", 1, 0))
    assert current_strict_validation_trace() is None
    assert recorder.manifest["status"] == "FAILED"
    assert not recorder.manifest["artifacts"]
    from schememmatch.aggregation_provenance import ProvenanceError
    with pytest.raises(ProvenanceError):
        recorder.mark_complete()
