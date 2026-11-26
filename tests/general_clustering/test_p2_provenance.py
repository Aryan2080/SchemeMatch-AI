"""Synthetic-only sample-anchor and execution-source provenance tests."""
from __future__ import annotations

from dataclasses import replace
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
import sys
sys.path.insert(0, str(ROOT / "src"))

from schememmatch import p2_bench as p2  # noqa: E402


@pytest.fixture
def config():
    return p2.load_pilot_config()


def _synthetic_positions(config):
    return np.arange(config.sample_size, dtype=np.int64)


def _receipt(config, positions):
    return p2.build_sample_anchor_receipt(
        config, positions, created_utc="2026-11-21T00:00:00+00:00",
        approval_reference=p2.PILOT_SAMPLE_ANCHOR_APPROVAL_REFERENCE,
    )


def _sample_document(config, positions, receipt, receipt_sha256, input_sha256="a" * 64):
    return {
        "schema_id": p2.PILOT_SAMPLE_POSITIONS_SCHEMA_ID,
        "experiment_id": config.experiment_id,
        "fit_scope": "DISCOVERY",
        "population_size": p2.PILOT_DISCOVERY_POPULATION_SIZE,
        "sample_size": config.sample_size,
        "method": config.sampling_method,
        "seed": config.sampling_seed,
        "bit_generator": config.sampling_bit_generator,
        "replace": False,
        "preserve_order": True,
        "input_manifest_id": config.input_manifest_id,
        "input_sha256": input_sha256,
        "positions": positions.tolist(),
        "positions_sha256": p2.sample_positions_sha256(positions),
        "anchor_receipt_id": receipt["receipt_id"],
        "anchor_receipt_sha256": receipt_sha256,
    }


def _write_anchor_and_sample(monkeypatch, tmp_path, config, positions=None):
    positions = _synthetic_positions(config) if positions is None else positions
    root = tmp_path / "runs"
    monkeypatch.setattr(p2, "_repo_path", lambda _value: root)
    receipt = _receipt(config, positions)
    receipt_path = p2.sample_anchor_path(config)
    receipt_hash = p2.publish_sample_anchor_receipt(receipt_path, receipt)
    _, sample_path = p2.publish_anchored_sample_positions(
        config, positions, input_sha256="a" * 64,
        expected_receipt_sha256=receipt_hash,
    )
    return positions, receipt, receipt_hash, receipt_path, sample_path


def test_valid_independent_receipt_and_matching_vector_load(config, monkeypatch, tmp_path):
    positions, receipt, receipt_hash, _, _ = _write_anchor_and_sample(monkeypatch, tmp_path, config)
    loaded, digest, _ = p2.load_or_create_pilot_sample_positions(
        config, input_sha256="a" * 64, create_if_missing=False,
        expected_receipt_sha256=receipt_hash,
    )
    assert np.array_equal(loaded, positions)
    assert digest == receipt["ordered_positions_sha256"]


def test_anchored_sample_artifact_refuses_conflicting_overwrite(config, monkeypatch, tmp_path):
    positions, _, receipt_hash, _, sample_path = _write_anchor_and_sample(monkeypatch, tmp_path, config)
    original = sample_path.read_bytes()
    with pytest.raises(p2.PilotExecutionError, match="conflicting content"):
        p2.publish_anchored_sample_positions(
            config, positions, input_sha256="f" * 64,
            expected_receipt_sha256=receipt_hash,
        )
    assert sample_path.read_bytes() == original


@pytest.mark.parametrize("mutation", ["embedded_digest_unchanged", "embedded_digest_recomputed", "reordered"])
def test_sample_vector_tampering_or_reordering_conflicts_with_anchor(
    config, monkeypatch, tmp_path, mutation,
):
    positions, _, receipt_hash, _, sample_path = _write_anchor_and_sample(monkeypatch, tmp_path, config)
    document = json.loads(sample_path.read_text(encoding="utf-8"))
    changed = positions.copy()
    if mutation == "reordered":
        changed[[0, 1]] = changed[[1, 0]]
    else:
        changed[0] = config.sample_size
    document["positions"] = changed.tolist()
    if mutation == "embedded_digest_recomputed":
        document["positions_sha256"] = p2.sample_positions_sha256(changed)
    elif mutation == "reordered":
        document["positions_sha256"] = p2.sample_positions_sha256(changed)
    sample_path.write_text(json.dumps(document), encoding="utf-8")
    with pytest.raises(p2.PilotExecutionError, match="digest|out-of-range"):
        p2.load_or_create_pilot_sample_positions(
            config, input_sha256="a" * 64, create_if_missing=False,
            expected_receipt_sha256=receipt_hash,
        )


def test_missing_receipt_fails_closed_before_sample_is_used(config, monkeypatch, tmp_path):
    root = tmp_path / "runs"
    monkeypatch.setattr(p2, "_repo_path", lambda _value: root)
    with pytest.raises(p2.PilotExecutionError, match="receipt is unavailable"):
        p2.load_or_create_pilot_sample_positions(
            config, input_sha256="a" * 64, create_if_missing=False,
            expected_receipt_sha256="1" * 64,
        )


def test_missing_sample_does_not_regenerate_even_when_caller_requests_creation(
    config, monkeypatch, tmp_path,
):
    positions = _synthetic_positions(config)
    root = tmp_path / "runs"
    monkeypatch.setattr(p2, "_repo_path", lambda _value: root)
    receipt = _receipt(config, positions)
    receipt_hash = p2.publish_sample_anchor_receipt(p2.sample_anchor_path(config), receipt)
    with pytest.raises(p2.PilotExecutionError, match="refusing to regenerate"):
        p2.load_or_create_pilot_sample_positions(
            config, input_sha256="a" * 64, create_if_missing=True,
            expected_receipt_sha256=receipt_hash,
        )


@pytest.mark.parametrize("field,value", [
    ("experiment_id", "OTHER-EXPERIMENT"),
    ("sampling_seed", 20261109),
    ("sample_size", 19999),
])
def test_receipt_contract_rejects_changed_experiment_or_sampling_metadata(config, field, value):
    receipt = _receipt(config, _synthetic_positions(config))
    receipt[field] = value
    with pytest.raises(p2.PilotExecutionError, match=field):
        p2.validate_sample_anchor_receipt(
            receipt, config, expected_receipt_sha256="a" * 64,
        )


@pytest.mark.parametrize("mutation", ["duplicate", "out_of_range", "wrong_length"])
def test_anchor_creation_rejects_invalid_ordered_positions(config, mutation):
    positions = _synthetic_positions(config)
    if mutation == "duplicate":
        positions[1] = positions[0]
    elif mutation == "out_of_range":
        positions[0] = p2.PILOT_DISCOVERY_POPULATION_SIZE
    else:
        positions = positions[:-1]
    with pytest.raises(p2.PilotExecutionError, match="positions"):
        _receipt(config, positions)


def test_receipt_digest_must_match_independent_expected_value(config, monkeypatch, tmp_path):
    _, _, receipt_hash, receipt_path, _ = _write_anchor_and_sample(monkeypatch, tmp_path, config)
    with pytest.raises(p2.PilotExecutionError, match="independently supplied"):
        p2.load_sample_anchor_receipt(
            config, expected_receipt_sha256="0" * 64, path=receipt_path,
        )
    assert len(receipt_hash) == 64


def test_receipt_publication_is_no_replace_and_conflicts_fail_closed(config, tmp_path):
    target = tmp_path / "receipt.json"
    positions = _synthetic_positions(config)
    first = _receipt(config, positions)
    second_positions = positions.copy()
    second_positions[[0, 1]] = second_positions[[1, 0]]
    second = _receipt(config, second_positions)
    digest = p2.publish_sample_anchor_receipt(target, first)
    assert p2.publish_sample_anchor_receipt(target, first) == digest
    with pytest.raises(p2.PilotExecutionError, match="conflicting content"):
        p2.publish_sample_anchor_receipt(target, second)
    assert json.loads(target.read_text(encoding="utf-8")) == first


def test_concurrent_receipt_first_writer_has_one_winner_and_no_overwrite(config, tmp_path):
    target = tmp_path / "receipt.json"
    positions_a = _synthetic_positions(config)
    positions_b = positions_a.copy()
    positions_b[[0, 1]] = positions_b[[1, 0]]
    candidates = [_receipt(config, positions_a), _receipt(config, positions_b)]
    def publish(candidate):
        try:
            return ("ok", p2.publish_sample_anchor_receipt(target, candidate))
        except p2.PilotExecutionError as exc:
            return ("conflict", str(exc))
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(publish, candidates))
    assert sorted(result[0] for result in results) == ["conflict", "ok"]
    assert json.loads(target.read_text(encoding="utf-8")) in candidates


def test_receipt_preview_is_explicitly_unapproved(config):
    receipt = p2.build_sample_anchor_receipt(
        config, _synthetic_positions(config), created_utc="2026-11-21T00:00:00Z",
    )
    assert receipt["approval_status"] == "pending_approval"
    assert receipt["approval_reference"] is None
    with pytest.raises(p2.PilotExecutionError, match="approved sampling contract"):
        p2.validate_sample_anchor_receipt(
            receipt, config, expected_receipt_sha256="a" * 64,
        )


@pytest.mark.parametrize("reference", [
    "TEMPORARY_IN_MEMORY_PREVIEW_ONLY_NOT_APPROVAL",
    "PREVIEW-ONLY",
    "SYNTHETIC-APPROVAL-ONLY",
])
def test_builder_rejects_placeholder_approval_references(config, reference):
    with pytest.raises(p2.PilotExecutionError, match="project-owner reference"):
        p2.build_sample_anchor_receipt(
            config, _synthetic_positions(config), created_utc="2026-11-21T00:00:00Z",
            approval_reference=reference,
        )


def test_explicit_project_owner_reference_builds_and_validates(config):
    receipt = _receipt(config, _synthetic_positions(config))
    assert receipt["approval_status"] == "approved"
    assert receipt["approval_reference"] == p2.PILOT_SAMPLE_ANCHOR_APPROVAL_REFERENCE
    assert p2.validate_sample_anchor_receipt(
        receipt, config, expected_receipt_sha256="a" * 64,
    ) == receipt


@pytest.mark.parametrize(("status", "reference"), [
    ("approved", None),
    ("pending_approval", p2.PILOT_SAMPLE_ANCHOR_APPROVAL_REFERENCE),
    ("approved", "PREVIEW-ONLY"),
])
def test_inconsistent_approval_status_and_reference_rejected(config, status, reference):
    receipt = _receipt(config, _synthetic_positions(config))
    receipt["approval_status"] = status
    receipt["approval_reference"] = reference
    with pytest.raises(p2.PilotExecutionError, match="approval_status|project-owner reference"):
        p2.validate_sample_anchor_receipt(
            receipt, config, expected_receipt_sha256="a" * 64,
        )


def test_publication_rejects_preview_before_creating_parent(tmp_path, config):
    target = tmp_path / "not-created" / "receipt.json"
    receipt = p2.build_sample_anchor_receipt(
        config, _synthetic_positions(config), created_utc="2026-11-21T00:00:00Z",
    )
    with pytest.raises(p2.PilotExecutionError, match="publication requires"):
        p2.publish_sample_anchor_receipt(target, receipt)
    assert not target.parent.exists()


def test_published_receipt_raw_digest_is_independently_loadable(config, tmp_path):
    target = tmp_path / "receipt.json"
    receipt = _receipt(config, _synthetic_positions(config))
    p2.publish_sample_anchor_receipt(target, receipt)
    raw_bytes = target.read_bytes()
    observed_digest = hashlib.sha256(raw_bytes).hexdigest()
    loaded, returned_digest, returned_path = p2.load_sample_anchor_receipt(
        config, expected_receipt_sha256=observed_digest, path=target,
    )
    assert loaded == receipt
    assert returned_digest == observed_digest
    assert returned_path == target


def test_all_six_runs_share_one_receipt_identity_and_ordered_digest(
    config, monkeypatch, tmp_path,
):
    positions = _synthetic_positions(config)
    _, receipt, receipt_hash, _, _ = _write_anchor_and_sample(
        monkeypatch, tmp_path, config, positions,
    )
    observed = []
    for run in config.runs:
        assert run.run_id
        loaded, digest, _ = p2.load_or_create_pilot_sample_positions(
            config, input_sha256="a" * 64, create_if_missing=False,
            expected_receipt_sha256=receipt_hash,
        )
        observed.append((loaded.tolist(), digest))
    assert len(observed) == 6
    assert all(item == (positions.tolist(), receipt["ordered_positions_sha256"]) for item in observed)
    assert len(config.runs) == 6


def _git_runner(status="", head="a" * 40):
    def run(args, **_kwargs):
        return SimpleNamespace(stdout=head + "\n" if args[1:3] == ["rev-parse", "HEAD"] else status)
    return run


def _source_bundle(tmp_path):
    root = tmp_path / "repo"
    (root / "src").mkdir(parents=True)
    (root / "configs").mkdir()
    (root / "src" / "runner.py").write_text("source-v1", encoding="utf-8")
    config = root / "configs" / "pilot.json"
    config.write_text('{"synthetic":true}', encoding="utf-8")
    return root, config


def test_source_identity_records_clean_and_dirty_or_untracked_execution_files(tmp_path):
    root, config = _source_bundle(tmp_path)
    clean = p2.build_execution_source_identity(
        config, {"python": "3.11.9", "packages": {"numpy": "1.26.4"}},
        repo_root=root, source_paths=["src/runner.py"], git_command_runner=_git_runner(),
    )
    dirty = p2.build_execution_source_identity(
        config, {"python": "3.11.9", "packages": {"numpy": "1.26.4"}},
        repo_root=root, source_paths=["src/runner.py"], git_command_runner=_git_runner("?? src/runner.py\n"),
    )
    assert clean["execution_worktree_state"] == "clean"
    assert dirty["execution_worktree_state"] == "dirty"
    assert clean["git_head"] == "a" * 40
    assert clean["configuration_sha256"] != hashlib.sha256(b"different").hexdigest()


def test_source_identity_detects_source_and_configuration_changes(tmp_path):
    root, config = _source_bundle(tmp_path)
    args = dict(repo_root=root, source_paths=["src/runner.py"], git_command_runner=_git_runner())
    env = {"python": "3.11.9", "packages": {"numpy": "1.26.4"}}
    original = p2.build_execution_source_identity(config, env, **args)
    (root / "src" / "runner.py").write_text("source-v2", encoding="utf-8")
    changed_source = p2.build_execution_source_identity(config, env, **args)
    config.write_text('{"synthetic":false}', encoding="utf-8")
    changed_config = p2.build_execution_source_identity(config, env, **args)
    assert original["source_bundle_sha256"] != changed_source["source_bundle_sha256"]
    assert changed_source["source_bundle_sha256"] != changed_config["source_bundle_sha256"]


def test_parent_worker_source_identity_match_and_change_after_capture(tmp_path):
    root, config = _source_bundle(tmp_path)
    args = dict(repo_root=root, source_paths=["src/runner.py"], git_command_runner=_git_runner())
    env = {"python": "3.11.9", "packages": {"numpy": "1.26.4"}}
    identity = p2.build_execution_source_identity(config, env, **args)
    assert p2.verify_execution_source_identity(identity, config, env, **args) == identity
    (root / "src" / "runner.py").write_text("changed-after-capture", encoding="utf-8")
    with pytest.raises(p2.PilotExecutionError, match="changed after provenance capture"):
        p2.verify_execution_source_identity(identity, config, env, **args)


@pytest.mark.parametrize("mutation", ["missing", "malformed", "worker_mismatch"])
def test_source_identity_validation_fails_closed(config, tmp_path, mutation):
    root, config_file = _source_bundle(tmp_path)
    identity = p2.build_execution_source_identity(
        config_file, {"python": "3.11.9", "packages": {"numpy": "1.26.4"}},
        repo_root=root, source_paths=["src/runner.py"], git_command_runner=_git_runner(),
    )
    if mutation == "missing":
        identity = None
    elif mutation == "malformed":
        identity["source_bundle_sha256"] = "bad"
    else:
        identity = dict(identity, git_head="b" * 40)
    with pytest.raises(p2.PilotExecutionError):
        p2.validate_source_identity(identity)

