"""Synthetic-only tests for the read-only six-run manifest audit."""
from __future__ import annotations

from dataclasses import asdict
import hashlib
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
import sys
sys.path.insert(0, str(ROOT / "src"))

from schememmatch.p2_bench import (  # noqa: E402
    DEFAULT_CONFIG_PATH, load_pilot_config, request_local_operator_approval,
)
from schememmatch.p2_manifest_audit import ManifestAuditError, audit_six_run_manifests  # noqa: E402


RECEIPT = "a" * 64
INPUT = "c" * 64
MAPPING = "d" * 64
SAMPLE = "e" * 64
SAMPLE_FILE = "f" * 64


def _canonical_digest(value):
    return hashlib.sha256(json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False,
    ).encode("utf-8")).hexdigest()


def _source_identity():
    config_doc = {"synthetic": "manifest-audit"}
    config_hash = _canonical_digest(config_doc)
    files = [
        {"path": "config.json", "sha256": config_hash, "role": "configuration"},
        {"path": "src/worker.py", "sha256": "1" * 64, "role": "source"},
    ]
    payload = {
        "schema_id": "stage4b_p2_execution_source_identity_v1",
        "schema_version": 1,
        "git_head": "2" * 40,
        "execution_worktree_state": "clean",
        "execution_status_sha256": "3" * 64,
        "execution_files": files,
        "configuration_path": "config.json",
        "configuration_sha256": config_hash,
        "configuration_document_sha256": config_hash,
        "runtime_environment": {"python": "3.11.9", "packages": {"numpy": "1.26.4"}},
    }
    return {**payload, "source_bundle_sha256": _canonical_digest(payload)}


def _manifest(config, run):
    source_identity = _source_identity()
    artifacts = {
        name: hashlib.sha256(name.encode("utf-8")).hexdigest()
        for name in (
            "model.joblib", "prototypes.json", "sample_assignments.parquet", "worker_result.json",
            "worker_stdout.log", "worker_stderr.log", "source_identity.json", "run_config.json",
            "supervision.json", "operator_approval.json", "worker_operator_confirmation.json",
        )
    }
    operator_approval = request_local_operator_approval(
        config, receipt_sha256=RECEIPT, positions_sha256=SAMPLE,
        sample_source="in_memory",
        input_fn=lambda _prompt: f"APPROVE {config.experiment_id} {RECEIPT} {SAMPLE}",
        output_fn=lambda _text: None, operator_identity="synthetic-auditor",
        attested_at_utc="2026-11-22T00:00:00Z",
    )
    return {
        "manifest_schema_id": "stage4b_p2_pilot_run_manifest_v2",
        "experiment_id": config.experiment_id,
        "run_id": run.run_id,
        "input_manifest_id": config.input_manifest_id,
        "input_sha256": INPUT,
        "mapping_sha256": MAPPING,
        "model_sha256": artifacts["model.joblib"],
        "sample_positions_sha256": SAMPLE,
        "sample_positions_source": "in_memory",
        "sample_positions_artifact_sha256": None,
        "sample_anchor_receipt_id": f"{config.experiment_id}:{SAMPLE}",
        "sample_anchor_receipt_sha256": RECEIPT,
        "source_identity": source_identity,
        "source_bundle_sha256": source_identity["source_bundle_sha256"],
        "sample_positions_artifact": None,
        "operator_approval": operator_approval,
        "operator_approval_id": operator_approval["approval_id"],
        "config_sha256": _canonical_digest(asdict(config)),
        "process": {
            "run_process_status": "worker_succeeded_fit_result_required",
            "worker_exit_status": "success",
            "worker_exit_code": 0,
            "worker_reaped": True,
            "worker_cleanup_status": "reaped",
            "termination_requested": False,
            "memory_cap_status": "enforced",
            "memory_cap_exceeded": False,
            "memory_cap_bytes": 6 * 1024**3,
            "peak_working_set_bytes": 2 * 1024**3,
            "memory_measurement_status": "complete",
            "peak_working_set_is_lifetime_complete": True,
            "worker_timed_out": False,
            "system_memory_status": "within_thresholds",
            "system_memory_preflight_status": "passed",
            "system_memory_preflight_reason": None,
            "system_memory_termination_reason": None,
            "system_memory_error": None,
            "system_memory_warning": False,
            "supervisor_exception": None,
            "cleanup_errors": [],
            "system_memory_samples": [
                {
                    "stage": "preflight", "timestamp_utc": "2026-11-22T00:00:00Z",
                    "scope": "system", "measurement_status": "complete",
                    "freshness_status": "fresh", "monotonic_observation_age_seconds": 0.01,
                    "evaluation": {
                        "measurement_status": "complete", "resource_status": "within_thresholds",
                        "available_fraction": 0.5, "commit_utilization": 0.8,
                    },
                },
                {
                    "stage": "periodic", "timestamp_utc": "2026-11-22T00:00:01Z",
                    "scope": "system", "measurement_status": "complete",
                    "freshness_status": "fresh", "monotonic_observation_age_seconds": 0.02,
                    "evaluation": {
                        "measurement_status": "complete", "resource_status": "within_thresholds",
                        "available_fraction": 0.49, "commit_utilization": 0.81,
                    },
                },
            ],
        },
        "fit_status": "fit_completed",
        "convergence": {"converged": None, "n_iter": 50, "max_iter": 50},
        "artifacts_sha256": artifacts,
        "created_utc": "2026-11-22T00:00:02Z",
    }


@pytest.fixture
def config():
    return load_pilot_config(DEFAULT_CONFIG_PATH)


@pytest.fixture
def manifests(config):
    return [_manifest(config, run) for run in config.runs]


def _audit(manifests):
    return audit_six_run_manifests(
        manifests,
        expected_receipt_sha256=RECEIPT,
        expected_source_bundle_sha256=manifests[0]["source_bundle_sha256"],
        expected_input_sha256=INPUT,
        expected_mapping_sha256=MAPPING,
    )


def test_valid_six_manifest_matrix_is_read_only_and_reports_untrusted_digests(manifests):
    before = json.dumps(manifests, sort_keys=True)
    result = _audit(manifests)
    assert result["status"] == "structurally_consistent"
    assert result["run_count"] == 6
    assert set(result["run_ids"]) == {manifest["run_id"] for manifest in manifests}
    assert result["sample_positions_sha256"] == SAMPLE
    assert result["trust"] == {
        "receipt_hash_authenticated": False,
        "source_identity_authenticated": False,
        "note": "Expected digests were compared only; caller/provider authentication is outside this utility.",
    }
    assert json.dumps(manifests, sort_keys=True) == before


def test_valid_preflight_and_periodic_memory_evidence_is_accepted(manifests):
    for manifest in manifests:
        stages = {sample["stage"] for sample in manifest["process"]["system_memory_samples"]}
        assert stages == {"preflight", "periodic"}
    assert _audit(manifests)["status"] == "structurally_consistent"


def test_manifest_paths_are_read_only_inputs(config, manifests, tmp_path):
    paths = []
    for i, manifest in enumerate(manifests):
        path = tmp_path / f"run-{i}.json"
        path.write_text(json.dumps(manifest), encoding="utf-8")
        original = path.read_bytes()
        paths.append(path)
    result = audit_six_run_manifests(
        paths, expected_receipt_sha256=RECEIPT,
        expected_source_bundle_sha256=manifests[0]["source_bundle_sha256"],
        config_path=DEFAULT_CONFIG_PATH,
    )
    assert result["run_count"] == 6
    for path, manifest in zip(paths, manifests):
        assert json.loads(path.read_text(encoding="utf-8")) == manifest


def test_missing_run_fails_closed(config, manifests):
    with pytest.raises(ManifestAuditError, match="exactly six"):
        _audit(manifests[:-1])


def test_duplicate_run_fails_closed(manifests):
    duplicate = list(manifests)
    duplicate[-1] = dict(duplicate[0])
    with pytest.raises(ManifestAuditError, match="duplicate run IDs"):
        _audit(duplicate)


def test_unexpected_run_fails_closed(config, manifests):
    unexpected = [dict(item) for item in manifests]
    unexpected[-1]["run_id"] = "unexpected-run"
    with pytest.raises(ManifestAuditError, match="unexpected or malformed run_id"):
        _audit(unexpected)


@pytest.mark.parametrize(("field", "value", "message"), [
    ("sample_anchor_receipt_sha256", "9" * 64, "receipt digest"),
    ("sample_positions_sha256", "8" * 64, "cross-run provenance mismatch"),
    ("sample_positions_artifact_sha256", "7" * 64, "in-memory sampling must not claim a sample artifact"),
    ("input_sha256", "6" * 64, "Discovery input checksum|cross-run provenance mismatch"),
    ("mapping_sha256", "5" * 64, "categorical mapping checksum|cross-run provenance mismatch"),
])
def test_cross_run_receipt_sample_and_input_provenance_mismatches_fail(
    manifests, field, value, message,
):
    changed = [dict(item) for item in manifests]
    changed[-1][field] = value
    if field == "sample_positions_sha256":
        changed[-1]["sample_anchor_receipt_id"] = f"{changed[-1]['experiment_id']}:{value}"
        approval = request_local_operator_approval(
            load_pilot_config(), receipt_sha256=RECEIPT, positions_sha256=value,
            sample_source="in_memory",
            input_fn=lambda _prompt: f"APPROVE {load_pilot_config().experiment_id} {RECEIPT} {value}",
            output_fn=lambda _text: None, operator_identity="synthetic-auditor",
            attested_at_utc="2026-11-22T00:00:02Z",
        )
        changed[-1]["operator_approval"] = approval
        changed[-1]["operator_approval_id"] = approval["approval_id"]
    with pytest.raises(ManifestAuditError, match=message):
        _audit(changed)


def test_external_source_digest_and_nested_identity_must_match(manifests):
    with pytest.raises(ManifestAuditError, match="source bundle differs"):
        audit_six_run_manifests(
            manifests, expected_receipt_sha256=RECEIPT,
            expected_source_bundle_sha256="0" * 64,
        )
    changed = [dict(item) for item in manifests]
    changed[-1]["source_identity"] = dict(changed[-1]["source_identity"], git_head="4" * 40)
    with pytest.raises(ManifestAuditError, match="source identity is invalid"):
        _audit(changed)


def test_run_id_and_frozen_config_digest_bind_selected_run(manifests):
    changed = [dict(item) for item in manifests]
    changed[0]["config_sha256"] = "0" * 64
    with pytest.raises(ManifestAuditError, match="frozen configuration digest"):
        _audit(changed)


def test_unexpected_estimator_parameter_claim_is_not_accepted_as_run_binding(manifests):
    changed = [dict(item) for item in manifests]
    changed[0]["estimator"] = {"n_clusters": 99, "init": "not-approved"}
    with pytest.raises(ManifestAuditError, match="unexpected=.*estimator"):
        _audit(changed)


@pytest.mark.parametrize(("mutation", "message"), [
    ("worker_exit", "worker_exit_status"),
    ("timeout", "worker_timed_out"),
    ("cleanup", "worker_cleanup_status"),
    ("memory", "memory_cap_status"),
    ("system", "system_memory_status"),
    ("telemetry", "incomplete or stale"),
])
def test_invalid_process_or_supervision_evidence_blocks_audit(manifests, mutation, message):
    changed = [dict(item) for item in manifests]
    proc = dict(changed[2]["process"])
    if mutation == "worker_exit":
        proc["worker_exit_status"] = "nonzero_exit"
    elif mutation == "timeout":
        proc["worker_timed_out"] = True
    elif mutation == "cleanup":
        proc["worker_cleanup_status"] = "unresolved"
    elif mutation == "memory":
        proc["memory_cap_status"] = "incomplete"
    elif mutation == "system":
        proc["system_memory_status"] = "pressure"
    else:
        proc["system_memory_samples"] = [dict(proc["system_memory_samples"][0], measurement_status="failed")]
    changed[2]["process"] = proc
    with pytest.raises(ManifestAuditError, match=message):
        _audit(changed)


@pytest.mark.parametrize("sample_case", [
    "preflight_only", "periodic_only", "multiple_preflight_no_periodic", "missing_samples",
])
def test_system_memory_requires_preflight_and_periodic_samples(manifests, sample_case):
    changed = [dict(item) for item in manifests]
    process = dict(changed[0]["process"])
    samples = process["system_memory_samples"]
    if sample_case == "preflight_only":
        process["system_memory_samples"] = [sample for sample in samples if sample["stage"] == "preflight"]
    elif sample_case == "periodic_only":
        process["system_memory_samples"] = [sample for sample in samples if sample["stage"] == "periodic"]
    elif sample_case == "multiple_preflight_no_periodic":
        process["system_memory_samples"] = [
            sample for sample in samples if sample["stage"] == "preflight"
        ] * 2
    else:
        process["system_memory_samples"] = None
    changed[0]["process"] = process
    with pytest.raises(ManifestAuditError, match="system-memory"):
        _audit(changed)


@pytest.mark.parametrize("mutation", ["missing", "malformed", "missing_required"])
def test_artifact_inventory_fails_closed(manifests, mutation):
    changed = [dict(item) for item in manifests]
    inventory = dict(changed[1]["artifacts_sha256"])
    if mutation == "missing":
        inventory.pop("model.joblib")
    elif mutation == "malformed":
        inventory["worker_result.json"] = "not-a-hash"
    else:
        changed[1].pop("artifacts_sha256")
    if mutation != "missing_required":
        changed[1]["artifacts_sha256"] = inventory
    with pytest.raises(ManifestAuditError, match="artifact inventory|artifacts_sha256"):
        _audit(changed)


def test_model_digest_must_agree_with_inventory(manifests):
    changed = [dict(item) for item in manifests]
    changed[0]["model_sha256"] = "9" * 64
    with pytest.raises(ManifestAuditError, match="model checksum conflicts"):
        _audit(changed)


@pytest.mark.parametrize(("receipt", "source"), [
    (None, "b" * 64), (RECEIPT, None), ("bad", "b" * 64), (RECEIPT, "bad"),
])
def test_missing_or_malformed_external_digest_fails_closed(manifests, receipt, source):
    with pytest.raises(ManifestAuditError, match="expected_.*sha256"):
        audit_six_run_manifests(
            manifests, expected_receipt_sha256=receipt,
            expected_source_bundle_sha256=source,
        )


def test_self_reported_approval_is_neither_accepted_as_schema_nor_trusted(manifests):
    result = _audit(manifests)
    assert result["trust"]["receipt_hash_authenticated"] is False
    assert result["trust"]["source_identity_authenticated"] is False
    tampered = [dict(item) for item in manifests]
    tampered[0]["approval_status"] = "approved"
    with pytest.raises(ManifestAuditError, match="unexpected=.*approval_status"):
        _audit(tampered)


def test_extra_receipt_approval_claim_is_rejected_as_untrusted_metadata(manifests):
    copied = [dict(item) for item in manifests]
    copied[0]["receipt_approval_status"] = "approved"
    with pytest.raises(ManifestAuditError, match="unexpected=.*receipt_approval_status"):
        _audit(copied)

