from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from types import SimpleNamespace
from pathlib import Path

import pandas as pd
import pytest
import pyarrow as pa
import pyarrow.parquet as pq

from schememmatch.aggregation_provenance import (
    CACHE_HIT_VERIFIED,
    CACHE_PROVENANCE_INVALID,
    CACHE_REBUILD_REQUIRED,
    CACHE_REVALIDATION_REQUIRED,
    AggregationRunRecorder,
    MANIFEST_SCHEMA,
    PARQUET_METADATA_SCHEMA,
    RUN_SCHEMA,
    CacheProvenanceError,
    ProvenanceError,
    artifact_identity,
    artifact_manifest_path,
    build_artifact_manifest,
    build_source_identity,
    canonical_json_bytes,
    canonical_sha256,
    configuration_identity,
    sha256_file,
    read_json_strict,
    validate_cached_artifact,
    write_bytes_exclusive,
    write_json_exclusive,
    parquet_structural_metadata,
    validate_parquet_schema_contract,
    _safe_relative_path,
    _is_link_or_reparse_point,
)
from schememmatch.io_utils import (
    NumericTokenValidationError,
    current_strict_validation_trace,
    iter_csv_chunks,
    reader_scope_for_frame,
    strict_numeric_frame_column,
    strict_validation_evidence,
    start_strict_validation_trace,
    stop_strict_validation_trace,
    strict_numeric_series,
)


def _source_fixture(root: Path) -> tuple[str, ...]:
    (root / "src/schememmatch").mkdir(parents=True)
    (root / "src/schememmatch/io_utils.py").write_text("parser-v1", encoding="utf-8")
    (root / "src/schememmatch/helper.py").write_text("helper-v1", encoding="utf-8")
    (root / "unrelated.txt").write_text("unrelated-v1", encoding="utf-8")
    return ("src/schememmatch/helper.py", "src/schememmatch/io_utils.py")


def test_source_identity_canonical_order_and_config_binding(tmp_path):
    files = _source_fixture(tmp_path)
    left = build_source_identity(
        tmp_path, git_head="synthetic-head", worktree_dirty=True, source_files=files
    )
    right = build_source_identity(
        tmp_path, git_head="synthetic-head", worktree_dirty=True,
        source_files=tuple(reversed(files)),
    )
    assert left == right
    identity = configuration_identity({"stage": "A", "chunk_size": 4})
    assert identity["sha256"] == canonical_sha256(identity["configuration"])
    assert configuration_identity({"stage": "A", "chunk_size": 5})["sha256"] != identity["sha256"]


def test_source_bundle_changes_for_included_file_and_restores_exact_digest(tmp_path):
    files = _source_fixture(tmp_path)
    original_bytes = (tmp_path / "src/schememmatch/helper.py").read_bytes()
    original = build_source_identity(
        tmp_path, git_head="h", worktree_dirty=True, source_files=files
    )["source_bundle_sha256"]
    (tmp_path / "src/schememmatch/helper.py").write_text("helper-v2", encoding="utf-8")
    changed = build_source_identity(
        tmp_path, git_head="h", worktree_dirty=True, source_files=files
    )["source_bundle_sha256"]
    assert changed != original
    (tmp_path / "unrelated.txt").write_text("unrelated-v2", encoding="utf-8")
    assert build_source_identity(
        tmp_path, git_head="h", worktree_dirty=True, source_files=files
    )["source_bundle_sha256"] == changed
    (tmp_path / "src/schememmatch/helper.py").write_bytes(original_bytes)
    assert build_source_identity(
        tmp_path, git_head="h", worktree_dirty=True, source_files=files
    )["source_bundle_sha256"] == original


def test_source_identity_missing_duplicate_and_unsafe_paths_fail_closed(tmp_path):
    files = _source_fixture(tmp_path)
    with pytest.raises(ProvenanceError, match="missing/unreadable"):
        build_source_identity(
            tmp_path, git_head="h", worktree_dirty=True,
            source_files=files + ("missing.py",),
        )
    with pytest.raises(ProvenanceError, match="duplicate"):
        build_source_identity(
            tmp_path, git_head="h", worktree_dirty=True,
            source_files=files + (files[0],),
        )
    with pytest.raises(ProvenanceError, match="unsafe"):
        build_source_identity(
            tmp_path, git_head="h", worktree_dirty=True,
            source_files=("../outside.py", "src/schememmatch/io_utils.py"),
        )
    (tmp_path / "not_a_file").mkdir()
    with pytest.raises(ProvenanceError, match="not a regular file"):
        build_source_identity(
            tmp_path, git_head="h", worktree_dirty=True,
            source_files=("not_a_file", "src/schememmatch/io_utils.py"),
        )


def test_source_identity_rejects_symlink_when_platform_allows(tmp_path):
    files = _source_fixture(tmp_path)
    link = tmp_path / "src/schememmatch/linked.py"
    try:
        link.symlink_to(tmp_path / "src/schememmatch/helper.py")
    except (OSError, NotImplementedError):
        pytest.skip("symlink creation is unavailable in this environment")
    with pytest.raises(ProvenanceError, match="symlink"):
        build_source_identity(
            tmp_path, git_head="h", worktree_dirty=True,
            source_files=files + ("src/schememmatch/linked.py",),
        )


def test_safe_relative_path_normalization_and_rejection(tmp_path):
    root = tmp_path / "repo"
    (root / "inside").mkdir(parents=True)
    (root / "inside/file.txt").write_text("synthetic", encoding="utf-8")
    assert _safe_relative_path(root, "inside/file.txt")[0] == "inside/file.txt"
    for unsafe in ("../outside.txt", "C:/absolute.txt", "/absolute.txt"):
        with pytest.raises(ProvenanceError):
            _safe_relative_path(root, unsafe)
    with pytest.raises(ProvenanceError, match="missing/unreadable"):
        _safe_relative_path(root, "inside/missing.txt")
    outside = tmp_path / "outside.txt"
    outside.write_text("outside", encoding="utf-8")
    link = root / "inside/outside-link.txt"
    try:
        link.symlink_to(outside)
    except (OSError, NotImplementedError):
        pass
    else:
        with pytest.raises(ProvenanceError, match="symlink/junction/reparse"):
            _safe_relative_path(root, "inside/outside-link.txt")


def test_reparse_attribute_detection_and_windows_junction_if_available(tmp_path, monkeypatch):
    target = tmp_path / "target"
    target.mkdir()
    original_lstat = Path.lstat
    monkeypatch.setattr(
        Path, "lstat",
        lambda self: SimpleNamespace(st_mode=0, st_file_attributes=0x400)
        if self == target else original_lstat(self),
    )
    monkeypatch.setattr(Path, "is_junction", lambda self: False, raising=False)
    assert _is_link_or_reparse_point(target) is True
    # The actual junction case is exercised below only on Windows; synthetic
    # attribute coverage above is not reported as platform verification.
    if os.name != "nt":
        pytest.skip("real Windows junction creation is platform-specific")

    monkeypatch.undo()
    root = tmp_path / "junction-root"
    root.mkdir()
    destination = tmp_path / "junction-target"
    destination.mkdir()
    junction = root / "junction"
    result = subprocess.run(
        ["cmd.exe", "/c", "mklink", "/J", str(junction), str(destination)],
        capture_output=True, text=True, check=False,
    )
    if result.returncode != 0:
        pytest.skip(f"Windows junction creation unavailable: {result.stderr or result.stdout}")
    with pytest.raises(ProvenanceError, match="symlink/junction/reparse"):
        _safe_relative_path(root, "junction")


def _csv_batches(path, scope="input:fixture", chunksize=2):
    token = start_strict_validation_trace(
        stage_id="synthetic", scope_id=scope, expected_fields=["amount"]
    )
    batches = list(iter_csv_chunks(path, chunksize=chunksize, validation_scope_id=scope))
    return token, batches


def test_reader_exhaustion_issues_immutable_scope_and_successful_evidence(tmp_path):
    csv = tmp_path / "synthetic.csv"
    csv.write_text("amount\n1\n2.5\n", encoding="utf-8")
    token, batches = _csv_batches(csv)
    try:
        scope = reader_scope_for_frame(batches[0])
        assert scope.complete is True and scope.expected_row_count == 2
        assert scope.source_ref == csv.resolve().as_posix()
        with pytest.raises((AttributeError, TypeError)):
            scope.complete = False
        with pytest.raises((AttributeError, TypeError)):
            scope.batch_ids += (99,)
        with pytest.raises((AttributeError, TypeError)):
            scope.batch_rows += ((99, 1),)
        strict_numeric_frame_column(batches[0], field_name="amount", scope_id="input:fixture")
        with pytest.raises(ValueError, match="duplicate or replayed"):
            strict_numeric_frame_column(batches[0], field_name="amount", scope_id="input:fixture")
        evidence = strict_validation_evidence(
            current_strict_validation_trace(), invocation_mode="single",
            expected_source_ref=csv.resolve().as_posix(), expected_row_count=2,
        )
        assert evidence["field_evidence"][0]["validated_element_count"] == 2
        assert evidence["field_evidence"][0]["outcome"] == "success"
        with pytest.raises(ValueError, match="source identity"):
            strict_validation_evidence(
                current_strict_validation_trace(), invocation_mode="single",
                expected_source_ref="C:/different/source.csv",
            )
    finally:
        stop_strict_validation_trace(token)


def test_arbitrary_and_same_length_replacement_frames_cannot_mint_scope(tmp_path):
    csv = tmp_path / "source.csv"
    csv.write_text("amount\n1\n2\n", encoding="utf-8")
    token, batches = _csv_batches(csv)
    try:
        replacement = pd.DataFrame({"amount": ["1", "2"]})
        with pytest.raises(ValueError, match="not registered"):
            strict_numeric_frame_column(replacement, field_name="amount", scope_id="input:fixture")
        subset = batches[0].iloc[:1].copy()
        with pytest.raises(ValueError, match="not registered"):
            strict_numeric_frame_column(subset, field_name="amount", scope_id="input:fixture")
        batches[0]["amount"] = batches[0]["amount"].astype("string")
        batches[0].loc[0, "amount"] = "99"
        with pytest.raises(ValueError, match="values changed"):
            strict_numeric_frame_column(batches[0], field_name="amount", scope_id="input:fixture")
    finally:
        stop_strict_validation_trace(token)


def test_reader_exception_midway_and_yielded_final_batch_without_exhaustion_fail(
    tmp_path, monkeypatch
):
    from schememmatch import io_utils
    csv = tmp_path / "source.csv"
    csv.write_text("amount\n1\n2\n", encoding="utf-8")
    original_read_csv = io_utils.pd.read_csv

    token = start_strict_validation_trace(
        stage_id="synthetic", scope_id="input:fixture", expected_fields=["amount"]
    )
    def broken_reader(*args, **kwargs):
        if kwargs.get("chunksize"):
            def batches():
                yield pd.DataFrame({"amount": ["1"]})
                raise RuntimeError("synthetic reader interruption")
            return batches()
        return original_read_csv(*args, **kwargs)
    monkeypatch.setattr(io_utils.pd, "read_csv", broken_reader)
    try:
        reader = iter_csv_chunks(csv, chunksize=1, validation_scope_id="input:fixture")
        first = next(reader)
        strict_numeric_frame_column(first, field_name="amount", scope_id="input:fixture")
        with pytest.raises(RuntimeError, match="interruption"):
            next(reader)
        with pytest.raises(ValueError):
            strict_validation_evidence(current_strict_validation_trace(), invocation_mode="aligned_chunks")
    finally:
        stop_strict_validation_trace(token)

    monkeypatch.setattr(io_utils.pd, "read_csv", original_read_csv)
    token = start_strict_validation_trace(
        stage_id="synthetic", scope_id="input:fixture", expected_fields=["amount"]
    )
    reader = iter_csv_chunks(csv, chunksize=10, validation_scope_id="input:fixture")
    try:
        final_batch = next(reader)
        strict_numeric_frame_column(final_batch, field_name="amount", scope_id="input:fixture")
        reader.close()  # all data rows yielded, but the source iterator was not exhausted
        with pytest.raises(ValueError, match="incomplete"):
            strict_validation_evidence(current_strict_validation_trace(), invocation_mode="single")
    finally:
        reader.close()
        stop_strict_validation_trace(token)


def test_reader_early_close_and_missing_final_batch_never_complete(tmp_path):
    csv = tmp_path / "source.csv"
    csv.write_text("amount\n1\n2\n3\n", encoding="utf-8")
    token = start_strict_validation_trace(
        stage_id="synthetic", scope_id="input:fixture", expected_fields=["amount"]
    )
    reader = iter_csv_chunks(csv, chunksize=1, validation_scope_id="input:fixture")
    try:
        first = next(reader)
        strict_numeric_frame_column(first, field_name="amount", scope_id="input:fixture")
        scope = reader_scope_for_frame(first)
        reader.close()
        assert scope.complete is False
        with pytest.raises(ValueError, match="incomplete"):
            strict_validation_evidence(current_strict_validation_trace(), invocation_mode="aligned_chunks")
    finally:
        reader.close()
        stop_strict_validation_trace(token)


def test_reader_declared_total_mismatch_never_completes_scope(tmp_path):
    csv = tmp_path / "wrong-total.csv"
    csv.write_text("amount\n1\n2\n", encoding="utf-8")
    token = start_strict_validation_trace(
        stage_id="synthetic", scope_id="input:fixture", expected_fields=["amount"]
    )
    try:
        with pytest.raises(ValueError, match="declared source contract"):
            list(iter_csv_chunks(csv, chunksize=1, validation_scope_id="input:fixture",
                                 expected_row_count=3))
        with pytest.raises(ValueError):
            strict_validation_evidence(current_strict_validation_trace(), invocation_mode="aligned_chunks")
    finally:
        stop_strict_validation_trace(token)

def test_batch_reorder_relabel_replay_and_reuse_are_rejected(tmp_path):
    csv = tmp_path / "chunks.csv"
    csv.write_text("amount\n1\n2\n", encoding="utf-8")
    token, batches = _csv_batches(csv, chunksize=1)
    try:
        # Labels are checked against the private registry, not trusted as evidence.
        batches[0].attrs["_schememmatch_reader_batch_id"] = 1
        with pytest.raises(ValueError, match="relabelled"):
            strict_numeric_frame_column(batches[0], field_name="amount", scope_id="input:fixture")
        batches[0].attrs["_schememmatch_reader_batch_id"] = 0
        strict_numeric_frame_column(batches[1], field_name="amount", scope_id="input:fixture")
        strict_numeric_frame_column(batches[0], field_name="amount", scope_id="input:fixture")
        with pytest.raises(ValueError):
            strict_validation_evidence(current_strict_validation_trace(), invocation_mode="aligned_chunks")
    finally:
        stop_strict_validation_trace(token)


def test_trace_rejects_omitted_field_and_inconsistent_field_batch_coverage(tmp_path):
    csv = tmp_path / "fields.csv"
    csv.write_text("amount,units\n1,2\n3,4\n", encoding="utf-8")
    token = start_strict_validation_trace(
        stage_id="synthetic", scope_id="input:fixture", expected_fields=["amount", "units"]
    )
    try:
        batches = list(iter_csv_chunks(csv, chunksize=1, validation_scope_id="input:fixture"))
        for batch in batches:
            strict_numeric_frame_column(batch, field_name="amount", scope_id="input:fixture")
        strict_numeric_frame_column(batches[0], field_name="units", scope_id="input:fixture")
        with pytest.raises(ValueError, match="missing or duplicates"):
            strict_validation_evidence(current_strict_validation_trace(), invocation_mode="aligned_chunks")
    finally:
        stop_strict_validation_trace(token)


def test_failed_numeric_validation_never_records_success(tmp_path):
    csv = tmp_path / "bad.csv"
    csv.write_text("amount\nmalformed\n", encoding="utf-8")
    token, batches = _csv_batches(csv)
    try:
        with pytest.raises(NumericTokenValidationError):
            strict_numeric_frame_column(batches[0], field_name="amount", scope_id="input:fixture")
        assert current_strict_validation_trace().events == ()
    finally:
        stop_strict_validation_trace(token)


def test_l11_real_aggregator_records_each_unique_reader_batch(tmp_path, monkeypatch):
    from schememmatch import aggregation
    from schememmatch.io_utils import iter_csv_chunks as reader_chunks

    path = tmp_path / "synthetic-l11.csv"
    path.write_text(
        "fsu,segno,sss,estno,b10c2,b10c3,b10c4,b10c5,b10c6\n"
        "001,01,1,01,1001,10,11,12,13\n"
        "001,01,1,01,1002,20,21,22,23\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(aggregation, "resolve_raw_path", lambda _: path)
    monkeypatch.setattr(
        aggregation, "iter_csv_chunks",
        lambda *args, **kwargs: reader_chunks(*args, chunksize=1, **{
            key: value for key, value in kwargs.items() if key != "chunksize"
        }),
    )
    fields = ["b10c2", "b10c3", "b10c4", "b10c5", "b10c6"]
    token = start_strict_validation_trace(
        stage_id="D_L11", scope_id="input:asuseL11", expected_fields=fields
    )
    try:
        result = aggregation.aggregate_l11()
        assert len(result) == 1
        evidence = strict_validation_evidence(
            current_strict_validation_trace(), invocation_mode="aligned_chunks",
            expected_source_ref=f"{path.resolve().as_posix()}",
        )
        assert evidence["expected_batch_count"] == 2
        assert evidence["observed_unique_batch_count"] == 2
        assert all(item["invocation_count"] == 2 for item in evidence["field_evidence"])
    finally:
        stop_strict_validation_trace(token)


def test_wrong_element_count_and_failed_call_do_not_record_success():
    token = start_strict_validation_trace(
        stage_id="synthetic", scope_id="input:fixture", expected_fields=["amount"]
    )
    try:
        values = pd.Series(["1"], name="amount")
        with pytest.raises(ValueError, match="length mismatch"):
            strict_numeric_series(values, field_name="amount", expected_length=2,
                                  scope_id="input:fixture")
        with pytest.raises(NumericTokenValidationError):
            strict_numeric_series(pd.Series(["bad"], name="amount"),
                                  field_name="amount", expected_length=1,
                                  scope_id="input:fixture")
        trace = current_strict_validation_trace()
        assert trace is not None and trace.events == ()
    finally:
        stop_strict_validation_trace(token)


def test_scope_rejects_missing_batch_and_incorrect_reader_row_total(tmp_path):
    csv = tmp_path / "scope.csv"
    csv.write_text("amount\n1\n2\n", encoding="utf-8")
    token = start_strict_validation_trace(
        stage_id="synthetic", scope_id="scope", expected_fields=["amount"]
    )
    try:
        batches = list(iter_csv_chunks(csv, chunksize=1, validation_scope_id="scope"))
        strict_numeric_frame_column(batches[0], field_name="amount", scope_id="scope")
        with pytest.raises(ValueError, match="missing or duplicates"):
            strict_validation_evidence(current_strict_validation_trace(), invocation_mode="aligned_chunks")
        scope = batches[0].attrs["_schememmatch_reader_validation_scope"]
        with pytest.raises((AttributeError, TypeError)):
            scope.expected_row_count += 1
        strict_numeric_frame_column(batches[1], field_name="amount", scope_id="scope")
        assert strict_validation_evidence(
            current_strict_validation_trace(), invocation_mode="aligned_chunks"
        )["expected_row_count"] == 2
    finally:
        stop_strict_validation_trace(token)


def test_field_events_must_cover_every_batch_with_consistent_scope(tmp_path):
    csv = tmp_path / "two-fields.csv"
    csv.write_text("amount,units\n1,2\n3,4\n", encoding="utf-8")
    token = start_strict_validation_trace(
        stage_id="synthetic", scope_id="scope", expected_fields=["amount", "units"]
    )
    try:
        batches = list(iter_csv_chunks(csv, chunksize=1, validation_scope_id="scope"))
        for batch in batches:
            strict_numeric_frame_column(batch, field_name="amount", scope_id="scope")
        strict_numeric_frame_column(batches[0], field_name="units", scope_id="scope")
        with pytest.raises(ValueError, match="missing or duplicates"):
            strict_validation_evidence(current_strict_validation_trace(), invocation_mode="aligned_chunks")
    finally:
        stop_strict_validation_trace(token)


def test_arbitrary_frames_cannot_create_independent_scope_identities(tmp_path):
    token = start_strict_validation_trace(
        stage_id="synthetic", scope_id="scope", expected_fields=["amount", "units"]
    )
    try:
        csv = tmp_path / "two.csv"
        csv.write_text("amount,units\n1,2\n", encoding="utf-8")
        batches = list(iter_csv_chunks(csv, validation_scope_id="scope"))
        strict_numeric_frame_column(batches[0], field_name="amount", scope_id="scope")
        strict_numeric_frame_column(batches[0], field_name="units", scope_id="scope")
        assert strict_validation_evidence(
            current_strict_validation_trace(), invocation_mode="single"
        )["observed_fields"] == ["amount", "units"]
    finally:
        stop_strict_validation_trace(token)


def test_l6_filtered_scope_is_not_attested_as_full_raw_input(tmp_path, monkeypatch):
    from schememmatch import aggregation

    raw = tmp_path / "asuseL6.csv"
    raw.write_text(
        "fsu,segno,sss,estno,b5c2,b5c4\n001,01,1,01,501,4\n999,01,1,01,501,9\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(aggregation, "resolve_raw_path", lambda stem: raw)
    fields = ["b5c2", "b5c4"]
    token = start_strict_validation_trace(
        stage_id="D_L6", scope_id="filtered_input:asuseL6:l2_keyset", expected_fields=fields
    )
    try:
        frame = aggregation._stream_filtered(
            "asuseL6", aggregation.KEY + fields, {"001|01|1|01"},
            chunksize=1,
            validation_scope_id="filtered_input:asuseL6:l2_keyset",
        )
        assert len(frame) == 1
        for field in fields:
            strict_numeric_frame_column(
                frame, field_name=field, scope_id="filtered_input:asuseL6:l2_keyset"
            )
        evidence = strict_validation_evidence(
            current_strict_validation_trace(), invocation_mode="single"
        )
        assert evidence["source_ref"].startswith("filtered:")
        assert evidence["scope_kind"] == "filtered_l2_key_match"
        assert evidence["parent_reader_scope_id"]
        assert evidence["expected_row_count"] == 1
        assert evidence["expected_row_count"] < 2
    finally:
        stop_strict_validation_trace(token)


def test_l6_arbitrary_subset_cannot_be_bound_as_reader_filtered_child(tmp_path):
    from schememmatch import aggregation
    from schememmatch import io_utils

    csv = tmp_path / "l6-source.csv"
    csv.write_text(
        "fsu,segno,sss,estno,b5c2,b5c4\n"
        "001,01,1,01,501,4\n"
        "999,01,1,01,501,9\n",
        encoding="utf-8",
    )
    scope_id = "filtered_input:asuseL6:l2_keyset"
    token = start_strict_validation_trace(
        stage_id="D_L6", scope_id=scope_id, expected_fields=["b5c2", "b5c4"]
    )
    try:
        selected_batches = []
        last_chunk = None
        for chunk in io_utils.iter_csv_chunks(
            csv, chunksize=1, usecols=[*aggregation.KEY, "b5c2", "b5c4"],
            preserve_nonempty_token_columns=("b5c2", "b5c4"),
            validation_scope_id=scope_id,
        ):
            last_chunk = chunk
            selected_batches.append(io_utils._select_reader_key_matches(
                chunk, key_columns=aggregation.KEY,
                accepted_keys={"001|01|1|01"},
            ))
        reader_scope = io_utils.reader_scope_for_frame(last_chunk)
        assert reader_scope is not None and reader_scope.complete
        parent_id = reader_scope.reader_scope_id

        arbitrary = last_chunk.iloc[:1].copy()
        with pytest.raises(ValueError, match="reader-issued key selection"):
            io_utils._bind_derived_frame(
                arbitrary, source_reader_scope_id=parent_id,
                logical_scope_id=scope_id, source_ref="filtered:forged",
                expected_row_count=len(arbitrary), scope_kind="filtered_l2_key_match",
                selection_applied=True,
            )

        # A selection is produced from the registered raw batch, and the
        # resulting child must still match the captured selected-row digest.
        selected = pd.concat(selected_batches, ignore_index=True)
        selected.loc[:, "b5c4"] = "tampered"
        with pytest.raises(ValueError, match="does not match the ordered reader selections"):
            io_utils._bind_reader_key_filtered_frame(
                selected, source_reader_scope_id=parent_id,
                logical_scope_id=scope_id, source_ref="filtered:synthetic",
                expected_row_count=len(selected),
            )
    finally:
        stop_strict_validation_trace(token)


def test_trace_isolation_between_contexts_and_nested_reset(tmp_path):
    import contextvars

    outer = start_strict_validation_trace(
        stage_id="outer", scope_id="input:fixture", expected_fields=["amount"]
    )
    try:
        child = contextvars.copy_context()
        csv = tmp_path / "contexts.csv"
        csv.write_text("amount\n1\n", encoding="utf-8")
        frame = list(iter_csv_chunks(csv, validation_scope_id="input:fixture"))[0]
        child.run(strict_numeric_frame_column, frame, field_name="amount",
                  scope_id="input:fixture")
        assert current_strict_validation_trace().events == ()

        nested = start_strict_validation_trace(
            stage_id="nested", scope_id="input:nested", expected_fields=["nested"]
        )
        nested_csv = tmp_path / "nested.csv"
        nested_csv.write_text("nested\n2\n", encoding="utf-8")
        nested_frame = list(iter_csv_chunks(nested_csv, validation_scope_id="input:nested"))[0]
        strict_numeric_frame_column(nested_frame, field_name="nested", scope_id="input:nested")
        stop_strict_validation_trace(nested)
        assert current_strict_validation_trace().stage_id == "outer"
        assert current_strict_validation_trace().events == ()
    finally:
        stop_strict_validation_trace(outer)


def _cache_fixture(tmp_path: Path):
    output = tmp_path / "run/interim/l5_agg.parquet"
    output.parent.mkdir(parents=True)
    pq.write_table(pa.Table.from_pandas(pd.DataFrame({"key": ["a", "b"], "amount": [1.0, 2.5]}), preserve_index=False), output)
    parent_output = tmp_path / "run/interim/l2_base.parquet"
    pq.write_table(pa.Table.from_pandas(pd.DataFrame({"key": ["a", "b"], "amount": [1.0, 2.0]}), preserve_index=False), parent_output)
    input_file = tmp_path / "input.bin"
    input_file.write_bytes(b"synthetic-input")
    source = {
        "identity_schema": "synthetic-source-v1",
        "git_head": "synthetic-head",
        "worktree_dirty": True,
        "source_bundle_sha256": "a" * 64,
        "parser_identity": {"id": "synthetic-parser", "source_sha256": "b" * 64},
        "validator_identity": {"id": "synthetic-validator", "source_sha256": "b" * 64},
    }
    config = {"stage": "D_L5", "parameter": 7}
    config_identity = configuration_identity(config)
    parent_inputs = [artifact_identity(input_file, repo_root=tmp_path, artifact_id="input:fixture")]
    inputs = [artifact_identity(parent_output, repo_root=tmp_path, artifact_id="artifact:l2_base")]
    parents = ["l2_base"]
    validation = {
        "status": "passed",
        "success": True,
        "policy_id": "m2b_strict_numeric_tokens_v1",
        "validated_fields": ["amount"],
        "observed_fields": ["amount"],
        "scope_id": "input:fixture",
        "invocation_mode": "single",
        "reader_scope_id": "synthetic-reader-scope-child",
        "source_ref": "synthetic:fixture",
        "scope_kind": "csv_full",
        "parent_reader_scope_id": None,
        "expected_row_count": 2,
        "observed_row_count": 2,
        "expected_batch_count": 1,
        "observed_unique_batch_count": 1,
        "field_evidence": [{
            "field_name": "amount", "invocation_count": 1,
            "validated_element_count": 2, "elements_per_invocation": [2],
            "scope_id": "input:fixture",
            "reader_scope_id": "synthetic-reader-scope-child",
            "source_ref": "synthetic:fixture",
            "scope_kind": "csv_full",
            "parent_reader_scope_id": None,
            "expected_row_count": 2, "observed_row_count": 2,
            "expected_batch_count": 1, "observed_unique_batch_count": 1,
            "coverage": "complete_reader_issued_scope",
            "outcome": "success",
        }],
    }
    runtime = {"python": "3.11.9", "dependencies": {"pandas": "synthetic"}}
    run_manifest_path = tmp_path / "run/run_manifest.json"
    parent_manifest = build_artifact_manifest(
        run_id="run-123", stage_id="A_L2_BASE", artifact_id="l2_base",
        source_identity=source,
        configuration={"stage": "A_L2_BASE"}, inputs=parent_inputs, parents=[],
        validation={"status": "passed", "success": True,
                    "policy_id": "m2b_strict_numeric_tokens_v1",
                    "validated_fields": ["amount"], "observed_fields": ["amount"],
                    "scope_id": "input:fixture", "invocation_mode": "single",
                    "reader_scope_id": "synthetic-reader-scope-parent",
                    "source_ref": "synthetic:fixture",
                    "scope_kind": "csv_full",
                    "parent_reader_scope_id": None,
                    "expected_row_count": 2, "observed_row_count": 2,
                    "expected_batch_count": 1, "observed_unique_batch_count": 1,
                    "field_evidence": [{"field_name": "amount", "invocation_count": 1,
                        "validated_element_count": 2, "elements_per_invocation": [2],
                        "scope_id": "input:fixture",
                        "reader_scope_id": "synthetic-reader-scope-parent",
                        "source_ref": "synthetic:fixture",
                        "scope_kind": "csv_full",
                        "parent_reader_scope_id": None,
                        "expected_row_count": 2, "observed_row_count": 2,
                        "expected_batch_count": 1, "observed_unique_batch_count": 1,
                        "coverage": "complete_reader_issued_scope",
                        "outcome": "success"}]},
        cache_disposition="CACHE_MISS",
        runtime=runtime,
        output_path=parent_output,
        repo_root=tmp_path,
        run_manifest_path=run_manifest_path,
        output_metadata=parquet_structural_metadata(parent_output),
    )
    parent_sidecar = artifact_manifest_path(parent_output)
    parent_sidecar.write_bytes(canonical_json_bytes(parent_manifest))
    manifest = build_artifact_manifest(
        run_id="run-123", stage_id="D_L5", artifact_id="l5_agg",
        source_identity=source, configuration=config, inputs=inputs, parents=parents,
        validation=validation, cache_disposition="CACHE_MISS", runtime=runtime,
        output_path=output, repo_root=tmp_path, run_manifest_path=run_manifest_path,
        output_metadata=parquet_structural_metadata(output),
    )
    sidecar = artifact_manifest_path(output)
    sidecar.write_bytes(canonical_json_bytes(manifest))
    sidecar_rel = sidecar.resolve().relative_to(tmp_path.resolve()).as_posix()
    parent_sidecar_rel = parent_sidecar.resolve().relative_to(tmp_path.resolve()).as_posix()
    run_record = {
        "schema": RUN_SCHEMA,
        "run_id": "run-123",
        "status": "SUCCEEDED",
        "source_identity": source,
        "stages": [
            {"stage_id": "A_L2_BASE", "artifact_id": "l2_base", "status": "SUCCEEDED",
             "artifact_manifest": parent_sidecar_rel,
             "artifact_manifest_sha256": sha256_file(parent_sidecar)},
            {"stage_id": "D_L5", "artifact_id": "l5_agg", "status": "SUCCEEDED",
             "artifact_manifest": sidecar_rel,
             "artifact_manifest_sha256": sha256_file(sidecar)},
        ],
        "artifacts": [parent_manifest["output"], manifest["output"]],
    }
    (output.parent.parent / "run_manifest.json").write_bytes(canonical_json_bytes(run_record))
    expected = {
        "stage_id": "D_L5",
        "artifact_id": "l5_agg",
        "source_identity": source,
        "configuration": config_identity,
        "inputs": inputs,
        "parents": parents,
        "validation": validation,
        "runtime": runtime,
    }
    return output, sidecar, manifest, expected


def _rebind_sidecar(tmp_path: Path, sidecar: Path, manifest: dict) -> None:
    sidecar.write_bytes(canonical_json_bytes(manifest))
    run_manifest = tmp_path / "run/run_manifest.json"
    record = json.loads(run_manifest.read_text(encoding="utf-8"))
    rel = sidecar.resolve().relative_to(tmp_path.resolve()).as_posix()
    for stage in record["stages"]:
        if stage.get("artifact_manifest") == rel:
            stage["artifact_manifest_sha256"] = sha256_file(sidecar)
    run_manifest.write_bytes(canonical_json_bytes(record))


def test_parent_graph_is_verified_and_inconsistent_mappings_are_rejected(tmp_path):
    output, _, _, expected = _cache_fixture(tmp_path)
    assert validate_cached_artifact(output, expected=expected, repo_root=tmp_path) == CACHE_HIT_VERIFIED

    for index, parents in enumerate(([], ["missing"], ["l2_base", "l2_base"])):
        root = tmp_path / f"case-{index}"
        out, sidecar, manifest, exp = _cache_fixture(root)
        manifest["parents"] = parents
        exp["parents"] = parents
        _rebind_sidecar(root, sidecar, manifest)
        with pytest.raises(CacheProvenanceError):
            validate_cached_artifact(out, expected=exp, repo_root=root)


def test_duplicate_parent_input_mapping_is_rejected(tmp_path):
    output, sidecar, manifest, expected = _cache_fixture(tmp_path)
    parent_input = next(
        item for item in manifest["inputs"]
        if item["artifact_id"] == "artifact:l2_base"
    )
    manifest["inputs"].append(dict(parent_input))
    expected["inputs"] = list(manifest["inputs"])
    _rebind_sidecar(tmp_path, sidecar, manifest)
    with pytest.raises(CacheProvenanceError, match="duplicated"):
        validate_cached_artifact(output, expected=expected, repo_root=tmp_path)


@pytest.mark.parametrize("identity_field", ["path", "sha256", "size_bytes"])
def test_child_parent_input_must_equal_verified_parent_output(tmp_path, identity_field):
    output, sidecar, manifest, expected = _cache_fixture(tmp_path)
    parent_input = next(
        item for item in manifest["inputs"]
        if item["artifact_id"] == "artifact:l2_base"
    )
    if identity_field == "path":
        alternate = tmp_path / "run/interim/alternate/l2_base.parquet"
        alternate.parent.mkdir(parents=True)
        alternate.write_bytes((tmp_path / "run/interim/l2_base.parquet").read_bytes())
        parent_input["path"] = alternate.relative_to(tmp_path).as_posix()
        parent_input["sha256"] = sha256_file(alternate)
        parent_input["size_bytes"] = alternate.stat().st_size
    elif identity_field == "sha256":
        parent_input["sha256"] = "0" * 64
    else:
        parent_input["size_bytes"] += 1
    expected["inputs"] = list(manifest["inputs"])
    _rebind_sidecar(tmp_path, sidecar, manifest)
    with pytest.raises(CacheProvenanceError):
        validate_cached_artifact(output, expected=expected, repo_root=tmp_path)


def test_same_basename_parent_sidecar_output_substitution_fails(tmp_path):
    output, _, _, expected = _cache_fixture(tmp_path)
    parent = tmp_path / "run/interim/l2_base.parquet"
    parent_sidecar = artifact_manifest_path(parent)
    parent_manifest = json.loads(parent_sidecar.read_text(encoding="utf-8"))
    substitute = tmp_path / "run/other/l2_base.parquet"
    substitute.parent.mkdir()
    substitute.write_bytes(parent.read_bytes())
    parent_manifest["output"]["path"] = substitute.relative_to(tmp_path).as_posix()
    parent_manifest["output"]["sha256"] = sha256_file(substitute)
    parent_manifest["output"]["size_bytes"] = substitute.stat().st_size
    _rebind_sidecar(tmp_path, parent_sidecar, parent_manifest)
    with pytest.raises(CacheProvenanceError):
        validate_cached_artifact(output, expected=expected, repo_root=tmp_path)


def test_requested_cache_path_must_equal_sidecar_output_path(tmp_path):
    output, sidecar, manifest, expected = _cache_fixture(tmp_path)
    substitute = tmp_path / "run/other/l5_agg.parquet"
    substitute.parent.mkdir()
    substitute.write_bytes(output.read_bytes())
    manifest["output"]["path"] = substitute.relative_to(tmp_path).as_posix()
    manifest["output"]["sha256"] = sha256_file(substitute)
    manifest["output"]["size_bytes"] = substitute.stat().st_size
    _rebind_sidecar(tmp_path, sidecar, manifest)
    with pytest.raises(CacheProvenanceError):
        validate_cached_artifact(output, expected=expected, repo_root=tmp_path)


def test_missing_parent_artifact_fails_closed(tmp_path):
    output, _, _, expected = _cache_fixture(tmp_path)
    (tmp_path / "run/interim/l2_base.parquet").unlink()
    with pytest.raises(CacheProvenanceError):
        validate_cached_artifact(output, expected=expected, repo_root=tmp_path)


@pytest.mark.parametrize("tamper", ["parent_sidecar", "parent_output", "failed_parent_run", "duplicate_parent_binding"])
def test_parent_artifact_tampering_and_run_binding_fail_closed(tmp_path, tamper):
    output, _, _, expected = _cache_fixture(tmp_path)
    parent = tmp_path / "run/interim/l2_base.parquet"
    parent_sidecar = artifact_manifest_path(parent)
    run_manifest = tmp_path / "run/run_manifest.json"
    if tamper == "parent_sidecar":
        parent_record = json.loads(parent_sidecar.read_text(encoding="utf-8"))
        parent_record["validation"]["success"] = False
        _rebind_sidecar(tmp_path, parent_sidecar, parent_record)
    elif tamper == "parent_output":
        parent.write_bytes(parent.read_bytes() + b"tampered")
    else:
        record = json.loads(run_manifest.read_text(encoding="utf-8"))
        if tamper == "failed_parent_run":
            record["status"] = "FAILED"
        else:
            record["stages"].append(dict(record["stages"][0]))
        run_manifest.write_bytes(canonical_json_bytes(record))
    with pytest.raises(CacheProvenanceError):
        validate_cached_artifact(output, expected=expected, repo_root=tmp_path)


def test_parent_cycle_fails_closed(tmp_path):
    output, _, _, expected = _cache_fixture(tmp_path)
    parent = tmp_path / "run/interim/l2_base.parquet"
    parent_sidecar = artifact_manifest_path(parent)
    parent_manifest = json.loads(parent_sidecar.read_text(encoding="utf-8"))
    parent_manifest["parents"] = ["l5_agg"]
    parent_manifest["inputs"] = [artifact_identity(
        output, repo_root=tmp_path, artifact_id="artifact:l5_agg"
    )]
    _rebind_sidecar(tmp_path, parent_sidecar, parent_manifest)
    with pytest.raises(CacheProvenanceError, match="cycle"):
        validate_cached_artifact(output, expected=expected, repo_root=tmp_path)


def test_cross_run_cache_hit_recursively_verifies_nonempty_parent_graph(tmp_path):
    output, sidecar, manifest, expected = _cache_fixture(tmp_path)
    assert manifest["parents"] == ["l2_base"]
    assert validate_cached_artifact(output, expected=expected, repo_root=tmp_path) == CACHE_HIT_VERIFIED
    run_b = AggregationRunRecorder(
        run_root=tmp_path / "run-b", run_id="run-b", repo_root=tmp_path,
        source_identity=manifest["source_identity"], runtime=manifest["runtime"],
    )
    run_b.begin_stage("D_L5")
    run_b.record_cache_hit(
        stage_id="D_L5", artifact_manifest=read_json_strict(sidecar), manifest_path=sidecar
    )
    run_b.mark_complete()
    assert run_b.manifest["stages"][0]["reused_from_run_id"] == manifest["run_id"]
    assert run_b.manifest["stages"][0]["artifact_id"] == "l5_agg"

    # The recursive verification path rejects each mutation at the actual
    # Run A parent location, even when a same-byte alternate file is available.
    for mutation in ("parent_bytes", "parent_sidecar", "alternate_path", "missing_parent"):
        case = tmp_path / f"cross-run-{mutation}"
        out, child_sidecar, child_manifest, child_expected = _cache_fixture(case)
        parent = case / "run/interim/l2_base.parquet"
        parent_sidecar = artifact_manifest_path(parent)
        parent_input = next(item for item in child_manifest["inputs"]
                            if item["artifact_id"] == "artifact:l2_base")
        if mutation == "parent_bytes":
            parent.write_bytes(parent.read_bytes() + b"tamper")
        elif mutation == "parent_sidecar":
            parent_record = read_json_strict(parent_sidecar)
            parent_record["output"]["metadata"]["arrow_schema"][1]["type"] = "string"
            _rebind_sidecar(case, parent_sidecar, parent_record)
        elif mutation == "alternate_path":
            alternate = case / "run/elsewhere/l2_base.parquet"
            alternate.parent.mkdir(parents=True)
            alternate.write_bytes(parent.read_bytes())
            parent_input["path"] = alternate.relative_to(case).as_posix()
            parent_input["sha256"] = sha256_file(alternate)
            parent_input["size_bytes"] = alternate.stat().st_size
            child_expected["inputs"] = list(child_manifest["inputs"])
            _rebind_sidecar(case, child_sidecar, child_manifest)
        else:
            parent.unlink()
        with pytest.raises(CacheProvenanceError):
            validate_cached_artifact(out, expected=child_expected, repo_root=case)


@pytest.mark.parametrize("corruption", [
    "wrong_rows", "missing_column", "extra_column", "wrong_order", "wrong_dtype",
    "missing_metadata", "malformed_parquet", "metadata_tamper",
    "unsupported_metadata_schema",
])
def test_parquet_metadata_is_recomputed_and_mismatches_fail_closed(tmp_path, corruption):
    output, sidecar, manifest, expected = _cache_fixture(tmp_path)
    if corruption in ("malformed_parquet", "wrong_dtype", "missing_column", "extra_column", "wrong_order"):
        if corruption == "malformed_parquet":
            output.write_bytes(b"not-parquet")
        else:
            frame = pd.DataFrame({"key": ["a", "b"], "amount": [1.0, 2.5]})
            if corruption == "wrong_dtype":
                frame["amount"] = frame["amount"].astype("string")
            elif corruption == "missing_column":
                frame = frame[["key"]]
            elif corruption == "extra_column":
                frame["extra"] = [1, 2]
            elif corruption == "wrong_order":
                frame = frame[["amount", "key"]]
            pq.write_table(pa.Table.from_pandas(frame, preserve_index=False), output)
        manifest["output"]["sha256"] = sha256_file(output)
        manifest["output"]["size_bytes"] = output.stat().st_size
    elif corruption == "wrong_rows":
        manifest["output"]["metadata"]["rows"] += 1
    elif corruption == "missing_column":
        pass
    elif corruption == "missing_metadata":
        manifest["output"].pop("metadata")
    elif corruption == "metadata_tamper":
        manifest["output"]["metadata"]["columns"] = ["key", "forged"]
    elif corruption == "unsupported_metadata_schema":
        manifest["output"]["metadata"]["metadata_schema"] = "future.parquet.v9"
    _rebind_sidecar(tmp_path, sidecar, manifest)
    with pytest.raises(CacheProvenanceError):
        validate_cached_artifact(output, expected=expected, repo_root=tmp_path)


def test_expected_stage_output_schema_is_checked_on_cache_acceptance(tmp_path):
    output, _, _, expected = _cache_fixture(tmp_path)
    # The recorded Parquet metadata matches the bytes, but the caller's
    # expected stage schema is independently narrower and must also match.
    expected["output_schema"] = {
        "columns": ["key"],
        "arrow_types": {"key": ["string"]},
        "pandas_dtypes": {"key": ["object"]},
    }
    with pytest.raises(CacheProvenanceError, match="expected stage schema"):
        validate_cached_artifact(output, expected=expected, repo_root=tmp_path)


def test_parquet_schema_contract_accepts_expected_schema_and_rejects_differences(tmp_path):
    output = tmp_path / "schema.parquet"
    frame = pd.DataFrame({"key": ["a", "b"], "amount": [1.0, 2.5]})
    pq.write_table(pa.Table.from_pandas(frame, preserve_index=False), output)
    metadata = parquet_structural_metadata(output)
    contract = {
        "columns": ["key", "amount"],
        "arrow_types": {"key": ["string"], "amount": ["double"]},
        "pandas_dtypes": {"key": ["object"]},
    }
    validate_parquet_schema_contract(metadata, contract)

    mutations = [
        {**contract, "columns": ["key"]},
        {**contract, "columns": ["amount", "key"]},
        {**contract, "arrow_types": {"key": ["int64"], "amount": ["double"]}},
        {**contract, "pandas_dtypes": {"key": ["string"]}},
    ]
    for invalid in mutations:
        with pytest.raises(ProvenanceError):
            validate_parquet_schema_contract(metadata, invalid)
    tampered = dict(metadata, metadata_schema="unsupported.v9")
    with pytest.raises(ProvenanceError, match="unsupported"):
        validate_parquet_schema_contract(tampered, contract)


def test_stage_schema_contracts_are_distinct_and_integration_uses_all_stages(tmp_path, monkeypatch):
    script_path = Path(__file__).parents[1] / "scripts/execute_aggregations.py"
    spec = importlib.util.spec_from_file_location("synthetic_schema_driver", script_path)
    driver = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = driver
    try:
        spec.loader.exec_module(driver)
        driver.L2_ROW_COUNT = 2
        assert set(driver._AGG_OUTPUT_COLUMNS) == {
            "D_L5", "D_L6", "D_L7", "D_L8", "D_L9", "D_L10", "D_L11",
            "D_L12", "D_L15",
        }
        assert driver._stage_output_schema("D_L5", []) != driver._stage_output_schema("D_L6", [])
        assert driver._stage_output_schema("F_RUN_SUMMARY", []) is None
    finally:
        sys.modules.pop(spec.name, None)


def test_master_schema_inherits_parent_types_and_limits_join_promotions(tmp_path):
    from schememmatch.config import COMPOSITE_KEY
    script_path = Path(__file__).parents[1] / "scripts/execute_aggregations.py"
    spec = importlib.util.spec_from_file_location("synthetic_master_schema_driver", script_path)
    driver = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = driver
    try:
        spec.loader.exec_module(driver)
        driver.L2_ROW_COUNT = 2
        keys = {
            COMPOSITE_KEY[0]: ["01", "02"],
            COMPOSITE_KEY[1]: ["1", "1"],
            COMPOSITE_KEY[2]: ["1", "1"],
            COMPOSITE_KEY[3]: ["01", "01"],
        }
        parent_frames = {
            "base": pd.DataFrame({**keys, "amount": pd.Series([2, 4], dtype="int64")}),
            "aux": pd.DataFrame({
                **{name: [values[0]] for name, values in keys.items()},
                "flag": pd.Series([True], dtype="bool"),
                "label": pd.Series(["x"], dtype="string"),
            }),
        }
        paths = []
        for artifact_id, frame in parent_frames.items():
            path = tmp_path / f"parents/{artifact_id}.parquet"
            path.parent.mkdir(parents=True, exist_ok=True)
            frame.to_parquet(path, index=False, engine="pyarrow")
            metadata = parquet_structural_metadata(path)
            artifact_manifest_path(path).write_bytes(canonical_json_bytes({
                "artifact_id": artifact_id,
                "output": {"metadata": metadata},
            }))
            paths.append((f"artifact:{artifact_id}", path))

        contract = driver._stage_output_schema("E_MASTER", paths)
        assert contract["columns"] == [*COMPOSITE_KEY, "amount", "flag", "label"]
        assert contract["arrow_types"]["amount"] == ["double", "int64"]
        assert contract["pandas_dtypes"]["amount"] == ["float64", "int64"]
        assert contract["arrow_types"]["flag"] == ["bool"]
        assert contract["pandas_dtypes"]["flag"] == ["bool", "object"]
        assert contract["parent_schema_sources"]["amount"]["base"]["arrow_type"] == "int64"
        assert contract["parent_schema_sources"]["flag"]["aux"]["nullable"] is True

        master = parent_frames["base"].merge(parent_frames["aux"], on=list(COMPOSITE_KEY), how="left")
        master_path = tmp_path / "master.parquet"
        master.to_parquet(master_path, index=False, engine="pyarrow")
        validate_parquet_schema_contract(parquet_structural_metadata(master_path), contract)

        bad_string = master.copy()
        bad_string["amount"] = bad_string["amount"].astype("string")
        bad_string_path = tmp_path / "bad-string.parquet"
        bad_string.to_parquet(bad_string_path, index=False, engine="pyarrow")
        with pytest.raises(ProvenanceError, match="amount"):
            validate_parquet_schema_contract(parquet_structural_metadata(bad_string_path), contract)

        bad_numeric_bool = master.copy()
        bad_numeric_bool["flag"] = pd.Series([1, 0], dtype="int64")
        bad_bool_path = tmp_path / "bad-bool.parquet"
        bad_numeric_bool.to_parquet(bad_bool_path, index=False, engine="pyarrow")
        with pytest.raises(ProvenanceError, match="flag"):
            validate_parquet_schema_contract(parquet_structural_metadata(bad_bool_path), contract)

        base_sidecar = artifact_manifest_path(paths[0][1])
        base_record = json.loads(base_sidecar.read_text(encoding="utf-8"))
        base_record["output"]["metadata"]["arrow_schema"][-1]["type"] = "string"
        base_sidecar.write_bytes(canonical_json_bytes(base_record))
        with pytest.raises(ProvenanceError, match="sidecar schema differs"):
            driver._stage_output_schema("E_MASTER", paths)
    finally:
        sys.modules.pop(spec.name, None)


def test_valid_cache_manifest_and_matching_artifact_hash_are_accepted(tmp_path):
    output, _, _, expected = _cache_fixture(tmp_path)
    assert validate_cached_artifact(output, expected=expected, repo_root=tmp_path) == CACHE_HIT_VERIFIED


@pytest.mark.parametrize(
    ("mutation", "state"),
    [
        ("schema", CACHE_PROVENANCE_INVALID),
        ("stage_id", CACHE_REVALIDATION_REQUIRED),
        ("artifact_id", CACHE_REVALIDATION_REQUIRED),
        ("source_identity", CACHE_REVALIDATION_REQUIRED),
        ("parser_identity", CACHE_REVALIDATION_REQUIRED),
        ("validator_identity", CACHE_REVALIDATION_REQUIRED),
        ("configuration", CACHE_REVALIDATION_REQUIRED),
        ("inputs", CACHE_REVALIDATION_REQUIRED),
        ("parents", CACHE_REVALIDATION_REQUIRED),
        ("validation_missing", CACHE_PROVENANCE_INVALID),
        ("validation_failed", CACHE_REVALIDATION_REQUIRED),
        ("output_hash", CACHE_PROVENANCE_INVALID),
        ("tampered_manifest", CACHE_REVALIDATION_REQUIRED),
    ],
)
def test_manifest_contract_mismatches_fail_closed(tmp_path, mutation, state):
    output, sidecar, manifest, expected = _cache_fixture(tmp_path)
    original_output = output.read_bytes()
    changed = dict(manifest)
    if mutation == "schema":
        changed["schema"] = "future.unsupported.v9"
    elif mutation == "stage_id":
        changed["stage_id"] = "D_OTHER"
    elif mutation == "artifact_id":
        changed["artifact_id"] = "other"
    elif mutation == "source_identity":
        changed["source_identity"] = dict(changed["source_identity"], source_bundle_sha256="c" * 64)
    elif mutation == "parser_identity":
        changed["source_identity"] = dict(
            changed["source_identity"],
            parser_identity={"id": "other-parser", "source_sha256": "e" * 64},
        )
    elif mutation == "validator_identity":
        changed["source_identity"] = dict(
            changed["source_identity"],
            validator_identity={"id": "other-validator", "source_sha256": "f" * 64},
        )
    elif mutation == "configuration":
        changed["configuration"] = dict(changed["configuration"], sha256="d" * 64)
    elif mutation == "inputs":
        changed["inputs"] = []
    elif mutation == "parents":
        changed["parents"] = []
    elif mutation == "validation_missing":
        changed.pop("validation")
    elif mutation == "validation_failed":
        changed["validation"] = dict(changed["validation"], status="failed", success=False)
    elif mutation == "output_hash":
        changed["output"] = dict(changed["output"], sha256="0" * 64)
    elif mutation == "tampered_manifest":
        changed["runtime"] = dict(changed["runtime"], python="forged")
    sidecar.write_bytes(canonical_json_bytes(changed))
    with pytest.raises(CacheProvenanceError) as caught:
        validate_cached_artifact(output, expected=expected, repo_root=tmp_path)
    assert caught.value.state == state
    assert output.read_bytes() == original_output


@pytest.mark.parametrize("stage_id", ["A_L2_BASE", "B_L3_BASE", "C_L6_ORPHANS", "D_L5", "E_MASTER"])
def test_phase_a_to_e_legacy_cache_is_rejected_without_running_aggregator(
    tmp_path, monkeypatch, stage_id
):
    script_path = Path(__file__).parents[1] / "scripts/execute_aggregations.py"
    spec = importlib.util.spec_from_file_location("synthetic_execute_aggregations", script_path)
    driver = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = driver
    try:
        spec.loader.exec_module(driver)
        cache = tmp_path / f"{stage_id}.parquet"
        cache.write_bytes(b"legacy-cache")
        monkeypatch.setattr(driver, "REPOSITORY_ROOT", tmp_path)
        monkeypatch.setattr(driver, "_ACTIVE_STAGE_CONTEXT", {"expected": {"stage_id": stage_id}})
        with pytest.raises(CacheProvenanceError) as caught:
            driver._skip_if_exists(cache, stage_id=stage_id)
        assert caught.value.state == CACHE_REBUILD_REQUIRED
        assert cache.read_bytes() == b"legacy-cache"
    finally:
        sys.modules.pop(spec.name, None)


def test_phase_d_legacy_cache_does_not_call_aggregator(tmp_path, monkeypatch):
    script_path = Path(__file__).parents[1] / "scripts/execute_aggregations.py"
    spec = importlib.util.spec_from_file_location("synthetic_phase_d_driver", script_path)
    driver = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = driver
    run_root = tmp_path / "run"
    recorder = AggregationRunRecorder(
        run_root=run_root,
        run_id="synthetic-run",
        repo_root=tmp_path,
        source_identity={"source_bundle_sha256": "a" * 64},
        runtime={"python": "synthetic"},
    )
    raw = tmp_path / "asuseL5.csv"
    raw.write_bytes(b"synthetic-only")
    legacy_output = run_root / "interim/l5_agg.parquet"
    legacy_output.write_bytes(b"legacy-output")
    called = {"aggregator": False}
    try:
        spec.loader.exec_module(driver)
        monkeypatch.setattr(driver, "REPOSITORY_ROOT", tmp_path)
        monkeypatch.setattr(driver, "_ACTIVE_RECORDER", recorder)
        monkeypatch.setattr(driver, "resolve_raw_path", lambda name: raw)
        monkeypatch.setattr(driver, "_interim_dir", lambda: run_root / "interim")

        def forbidden_aggregate():
            called["aggregator"] = True
            pytest.fail("legacy cache refusal must happen before aggregator invocation")

        monkeypatch.setattr(driver, "aggregate_l5", forbidden_aggregate)
        with pytest.raises(CacheProvenanceError) as caught:
            driver.phase_d_aggregates(set())
        assert caught.value.state == CACHE_REBUILD_REQUIRED
        assert called["aggregator"] is False
        assert legacy_output.read_bytes() == b"legacy-output"
    finally:
        sys.modules.pop(spec.name, None)
        if getattr(driver, "_ACTIVE_VALIDATION_TRACE", None) is not None:
            driver.stop_strict_validation_trace(driver._ACTIVE_VALIDATION_TRACE)


def test_missing_cache_is_a_miss_and_empty_output_fails_closed(tmp_path):
    missing = tmp_path / "missing.bin"
    assert validate_cached_artifact(missing, expected={}, repo_root=tmp_path) == "CACHE_MISS"
    output, sidecar, manifest, expected = _cache_fixture(tmp_path)
    output.write_bytes(b"")
    manifest["output"]["sha256"] = sha256_file(output)
    manifest["output"]["size_bytes"] = 0
    sidecar.write_bytes(canonical_json_bytes(manifest))
    with pytest.raises(CacheProvenanceError) as caught:
        validate_cached_artifact(output, expected=expected, repo_root=tmp_path)
    assert caught.value.state == CACHE_PROVENANCE_INVALID


def test_missing_manifest_duplicate_keys_and_malformed_json_fail_closed(tmp_path):
    output = tmp_path / "legacy.bin"
    output.write_bytes(b"legacy")
    with pytest.raises(CacheProvenanceError) as caught:
        validate_cached_artifact(output, expected={}, repo_root=tmp_path)
    assert caught.value.state == CACHE_REBUILD_REQUIRED
    sidecar = artifact_manifest_path(output)
    sidecar.write_text('{"schema":"one","schema":"two"}', encoding="utf-8")
    with pytest.raises(CacheProvenanceError) as caught:
        validate_cached_artifact(output, expected={}, repo_root=tmp_path)
    assert caught.value.state == CACHE_PROVENANCE_INVALID


def test_input_bytes_changed_after_identity_capture_reject_cache(tmp_path):
    output, _, _, expected = _cache_fixture(tmp_path)
    (tmp_path / "input.bin").write_bytes(b"changed-input")
    current_inputs = [artifact_identity(
        tmp_path / "input.bin", repo_root=tmp_path, artifact_id="input:fixture"
    )]
    expected["inputs"] = current_inputs
    with pytest.raises(CacheProvenanceError) as caught:
        validate_cached_artifact(output, expected=expected, repo_root=tmp_path)
    assert caught.value.state == CACHE_REVALIDATION_REQUIRED


def test_incomplete_originating_run_or_tampered_manifest_binding_is_rejected(tmp_path):
    output, sidecar, _, expected = _cache_fixture(tmp_path)
    run_manifest = output.parent.parent / "run_manifest.json"
    run_record = json.loads(run_manifest.read_text(encoding="utf-8"))
    run_record["status"] = "FAILED"
    run_manifest.write_bytes(canonical_json_bytes(run_record))
    with pytest.raises(CacheProvenanceError) as caught:
        validate_cached_artifact(output, expected=expected, repo_root=tmp_path)
    assert caught.value.state == CACHE_REVALIDATION_REQUIRED

    output, sidecar, _, expected = _cache_fixture(tmp_path / "second")
    sidecar.write_bytes(canonical_json_bytes({"tampered": True}))
    with pytest.raises(CacheProvenanceError) as caught:
        validate_cached_artifact(output, expected=expected, repo_root=tmp_path / "second")
    assert caught.value.state == CACHE_PROVENANCE_INVALID


def test_run_manifest_artifact_binding_detects_manifest_tampering(tmp_path):
    output, sidecar, manifest, expected = _cache_fixture(tmp_path)
    changed = dict(manifest, created_at_utc="2000-01-01T00:00:00Z")
    sidecar.write_bytes(canonical_json_bytes(changed))
    with pytest.raises(CacheProvenanceError) as caught:
        validate_cached_artifact(output, expected=expected, repo_root=tmp_path)
    assert caught.value.state == CACHE_PROVENANCE_INVALID
    sidecar.write_text("not-json", encoding="utf-8")
    with pytest.raises(CacheProvenanceError) as caught:
        validate_cached_artifact(output, expected={}, repo_root=tmp_path)
    assert caught.value.state == CACHE_PROVENANCE_INVALID


def test_non_destructive_writers_refuse_existing_destinations(tmp_path):
    artifact = tmp_path / "artifact.bin"
    artifact.write_bytes(b"original")
    with pytest.raises(FileExistsError):
        write_bytes_exclusive(artifact, b"replacement")
    with pytest.raises(FileExistsError):
        write_json_exclusive(artifact, {"replace": True})
    assert artifact.read_bytes() == b"original"


def test_configuration_digest_and_artifact_manifest_are_deterministic(tmp_path):
    output = tmp_path / "run/output.bin"
    output.parent.mkdir(parents=True)
    output.write_bytes(b"fixture")
    args = dict(
        run_id="r1", stage_id="A", artifact_id="output",
        source_identity={"source_bundle_sha256": "a" * 64},
        configuration={"b": 2, "a": 1}, inputs=[], parents=[],
        validation={"status": "not_applicable", "success": None},
        cache_disposition="CACHE_MISS", runtime={"python": "synthetic"},
        output_path=output, repo_root=tmp_path,
        run_manifest_path=tmp_path / "run/run_manifest.json",
    )
    first = build_artifact_manifest(**args)
    second = build_artifact_manifest(**args)
    for payload in (first, second):
        payload.pop("created_at_utc")
    assert canonical_json_bytes(first) == canonical_json_bytes(second)
    assert first["configuration"]["sha256"] == configuration_identity({"a": 1, "b": 2})["sha256"]
    assert first["schema"] == MANIFEST_SCHEMA
