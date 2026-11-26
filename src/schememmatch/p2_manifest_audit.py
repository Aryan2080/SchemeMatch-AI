"""Read-only cross-run consistency audit for the six P2-PILOT manifests.

This utility validates manifest structure and relationships. Supplied digest
values are expected values only; this module does not authenticate their source.
It never opens sample-position, data, or model artifacts.
"""
from __future__ import annotations

from dataclasses import asdict
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import re
from typing import Any, Mapping, Sequence

from .p2_bench import (
    DEFAULT_CONFIG_PATH,
    MIN_AVAILABLE_RAM_FRACTION,
    SYSTEM_COMMIT_HARD_STOP_FRACTION,
    SYSTEM_COMMIT_WARNING_FRACTION,
    PilotExecutionError,
    load_pilot_config,
    validate_local_operator_approval,
    validate_source_identity,
)


_HEX_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_REQUIRED_ARTIFACTS = frozenset({
    "model.joblib",
    "prototypes.json",
    "sample_assignments.parquet",
    "worker_result.json",
    "worker_stdout.log",
    "worker_stderr.log",
    "source_identity.json",
    "run_config.json",
    "supervision.json",
    "operator_approval.json",
    "worker_operator_confirmation.json",
})
_REQUIRED_MANIFEST_FIELDS = frozenset({
    "manifest_schema_id", "experiment_id", "run_id", "input_manifest_id",
    "input_sha256", "mapping_sha256", "model_sha256", "sample_positions_sha256",
    "sample_positions_source", "sample_positions_artifact_sha256", "sample_anchor_receipt_id",
    "sample_anchor_receipt_sha256", "source_identity", "source_bundle_sha256",
    "sample_positions_artifact", "config_sha256", "process", "fit_status",
    "convergence", "artifacts_sha256", "created_utc", "operator_approval",
    "operator_approval_id",
})


class ManifestAuditError(ValueError):
    """A supplied manifest set is incomplete, malformed, or inconsistent."""


def _sha(value: Any, field: str) -> str:
    if type(value) is not str or _HEX_SHA256.fullmatch(value) is None:
        raise ManifestAuditError(f"{field} must be a lowercase SHA-256 hex digest")
    return value


def _canonical_digest(document: Mapping[str, Any]) -> str:
    encoded = json.dumps(
        document, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _read_manifest(value: Mapping[str, Any] | str | Path) -> dict[str, Any]:
    if isinstance(value, Mapping):
        return dict(value)
    if isinstance(value, (str, Path)):
        try:
            parsed = json.loads(Path(value).read_text(encoding="utf-8"))
        except Exception as exc:
            raise ManifestAuditError(f"cannot read supplied run manifest {value}: {exc}") from exc
        if not isinstance(parsed, dict):
            raise ManifestAuditError(f"supplied run manifest {value} must contain a JSON object")
        return parsed
    raise ManifestAuditError("each supplied manifest must be a mapping or a manifest path")


def _utc_timestamp(value: Any, field: str) -> None:
    if type(value) is not str:
        raise ManifestAuditError(f"{field} must be a UTC timestamp string")
    try:
        parsed = datetime.fromisoformat(value[:-1] + "+00:00" if value.endswith("Z") else value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ManifestAuditError(f"{field} is malformed") from exc
    if parsed.tzinfo is None or parsed.utcoffset() != timezone.utc.utcoffset(parsed):
        raise ManifestAuditError(f"{field} must have UTC offset zero")


def _validate_process(process: Any, run_id: str) -> None:
    if not isinstance(process, Mapping):
        raise ManifestAuditError(f"{run_id}: process evidence must be an object")
    exact = {
        "run_process_status": "worker_succeeded_fit_result_required",
        "worker_exit_status": "success",
        "worker_exit_code": 0,
        "worker_reaped": True,
        "worker_cleanup_status": "reaped",
        "termination_requested": False,
        "memory_cap_status": "enforced",
        "memory_cap_exceeded": False,
        "memory_measurement_status": "complete",
        "peak_working_set_is_lifetime_complete": True,
        "worker_timed_out": False,
        "system_memory_status": "within_thresholds",
        "system_memory_preflight_status": "passed",
        "system_memory_preflight_reason": None,
        "system_memory_termination_reason": None,
        "system_memory_error": None,
        "supervisor_exception": None,
        "cleanup_errors": [],
    }
    for key, expected in exact.items():
        observed = process.get(key)
        if type(observed) is not type(expected) or observed != expected:
            raise ManifestAuditError(f"{run_id}: process.{key} is not successful/consistent")
    cap = process.get("memory_cap_bytes")
    peak = process.get("peak_working_set_bytes")
    if type(cap) is not int or cap <= 0 or type(peak) is not int or not 0 <= peak <= cap:
        raise ManifestAuditError(f"{run_id}: worker memory-cap evidence is invalid")
    if process.get("system_memory_preflight_reason") is not None:
        raise ManifestAuditError(f"{run_id}: system-memory preflight did not pass cleanly")
    samples = process.get("system_memory_samples")
    if not isinstance(samples, list) or not samples:
        raise ManifestAuditError(f"{run_id}: system-memory samples are missing")
    stages: set[str] = set()
    warning_observed = False
    for index, sample in enumerate(samples):
        if not isinstance(sample, Mapping):
            raise ManifestAuditError(f"{run_id}: system-memory sample {index} is malformed")
        stage = sample.get("stage")
        if type(stage) is not str or stage not in {"preflight", "periodic"}:
            raise ManifestAuditError(f"{run_id}: system-memory sample {index} has invalid stage")
        stages.add(stage)
        _utc_timestamp(sample.get("timestamp_utc"), f"{run_id}.system_memory_samples[{index}].timestamp_utc")
        age = sample.get("monotonic_observation_age_seconds")
        if (sample.get("scope") != "system" or sample.get("measurement_status") != "complete"
                or sample.get("freshness_status") != "fresh"
                or isinstance(age, bool) or not isinstance(age, (int, float))
                or not math.isfinite(float(age)) or not 0 <= age <= 5.0):
            raise ManifestAuditError(f"{run_id}: system-memory sample {index} is incomplete or stale")
        evaluation = sample.get("evaluation")
        if not isinstance(evaluation, Mapping) or evaluation.get("measurement_status") != "complete":
            raise ManifestAuditError(f"{run_id}: system-memory sample {index} evaluation is incomplete")
        if evaluation.get("resource_status") != "within_thresholds":
            raise ManifestAuditError(f"{run_id}: system-memory sample {index} breached policy")
        available = evaluation.get("available_fraction")
        commit = evaluation.get("commit_utilization")
        if (isinstance(available, bool) or not isinstance(available, (int, float))
                or not math.isfinite(float(available)) or not MIN_AVAILABLE_RAM_FRACTION <= available <= 1
                or isinstance(commit, bool) or not isinstance(commit, (int, float))
                or not math.isfinite(float(commit)) or not 0 <= commit < SYSTEM_COMMIT_HARD_STOP_FRACTION):
            raise ManifestAuditError(f"{run_id}: system-memory sample {index} has invalid threshold values")
        warning_observed |= commit >= SYSTEM_COMMIT_WARNING_FRACTION
    if not {"preflight", "periodic"}.issubset(stages):
        raise ManifestAuditError(
            f"{run_id}: successful system-memory evidence requires preflight and periodic samples"
        )
    warning = process.get("system_memory_warning")
    if type(warning) is not bool or warning != warning_observed:
        raise ManifestAuditError(f"{run_id}: system-memory warning summary conflicts with samples")


def audit_six_run_manifests(
    manifests: Sequence[Mapping[str, Any] | str | Path],
    *,
    expected_receipt_sha256: str,
    expected_source_bundle_sha256: str,
    config_path: str | Path = DEFAULT_CONFIG_PATH,
    expected_input_sha256: str | None = None,
    expected_mapping_sha256: str | None = None,
) -> dict[str, Any]:
    """Validate six run manifests against the frozen config and shared digests.

    Manifest paths are opened read-only. The function never opens directories or
    non-manifest artifact files. Caller-supplied expected hashes are compared,
    not authenticated; returned trust flags are always false.
    """
    if not isinstance(manifests, Sequence) or isinstance(manifests, (str, bytes)) or len(manifests) != 6:
        raise ManifestAuditError("exactly six supplied run manifests are required")
    expected_receipt = _sha(expected_receipt_sha256, "expected_receipt_sha256")
    expected_source = _sha(expected_source_bundle_sha256, "expected_source_bundle_sha256")
    expected_input = _sha(expected_input_sha256, "expected_input_sha256") if expected_input_sha256 is not None else None
    expected_mapping = _sha(expected_mapping_sha256, "expected_mapping_sha256") if expected_mapping_sha256 is not None else None
    try:
        config = load_pilot_config(config_path)
    except Exception as exc:
        raise ManifestAuditError(f"frozen P2-PILOT config cannot be loaded: {exc}") from exc
    if config.sampling_status != "FROZEN" or len(config.runs) != 6:
        raise ManifestAuditError("frozen configuration must contain exactly six approved runs")
    if config.experiment_id != "stage4b_p2_pilot_core6_v1":
        raise ManifestAuditError("configuration experiment_id is not the approved P2-PILOT experiment")

    expected_by_id = {run.run_id: run for run in config.runs}
    if len(expected_by_id) != 6:
        raise ManifestAuditError("frozen configuration contains duplicate expected run IDs")
    expected_config_digest = _canonical_digest(asdict(config))
    documents = [_read_manifest(item) for item in manifests]
    observed_ids: list[str] = []
    shared_fields = (
        "experiment_id", "sample_anchor_receipt_id", "sample_anchor_receipt_sha256",
        "sample_positions_sha256", "sample_positions_source", "sample_positions_artifact_sha256", "source_bundle_sha256",
        "sample_positions_artifact", "input_manifest_id", "input_sha256", "mapping_sha256", "config_sha256",
    )
    baseline: dict[str, Any] | None = None
    baseline_source_identity: dict[str, Any] | None = None
    baseline_artifact_names: frozenset[str] | None = None
    for document in documents:
        if set(document) != _REQUIRED_MANIFEST_FIELDS:
            missing = sorted(_REQUIRED_MANIFEST_FIELDS - set(document))
            extra = sorted(set(document) - _REQUIRED_MANIFEST_FIELDS)
            raise ManifestAuditError(f"manifest fields differ; missing={missing}, unexpected={extra}")
        run_id = document.get("run_id")
        if type(run_id) is not str or run_id not in expected_by_id:
            raise ManifestAuditError(f"unexpected or malformed run_id: {run_id!r}")
        observed_ids.append(run_id)
        run = expected_by_id[run_id]
        if document.get("manifest_schema_id") != "stage4b_p2_pilot_run_manifest_v2":
            raise ManifestAuditError(f"{run_id}: unsupported manifest schema")
        if document.get("experiment_id") != config.experiment_id:
            raise ManifestAuditError(f"{run_id}: experiment identity mismatch")
        if document.get("input_manifest_id") != config.input_manifest_id:
            raise ManifestAuditError(f"{run_id}: Discovery input manifest identity mismatch")
        if document.get("fit_status") != "fit_completed":
            raise ManifestAuditError(f"{run_id}: worker fit status is not completed")
        if not isinstance(document.get("convergence"), Mapping):
            raise ManifestAuditError(f"{run_id}: convergence record is malformed")
        if document["convergence"].get("converged") is not None:
            raise ManifestAuditError(f"{run_id}: convergence record overclaims convergence")
        _utc_timestamp(document.get("created_utc"), f"{run_id}.created_utc")

        for field in (
            "input_sha256", "mapping_sha256", "model_sha256", "sample_positions_sha256",
            "sample_anchor_receipt_sha256",
            "source_bundle_sha256", "config_sha256",
        ):
            _sha(document.get(field), f"{run_id}.{field}")
        sample_source = document.get("sample_positions_source")
        if sample_source == "in_memory":
            if document.get("sample_positions_artifact") is not None or document.get("sample_positions_artifact_sha256") is not None:
                raise ManifestAuditError(f"{run_id}: in-memory sampling must not claim a sample artifact")
        elif sample_source == "artifact":
            _sha(document.get("sample_positions_artifact_sha256"), f"{run_id}.sample_positions_artifact_sha256")
            if not isinstance(document.get("sample_positions_artifact"), str) or not document["sample_positions_artifact"]:
                raise ManifestAuditError(f"{run_id}: artifact-backed sample reference is missing")
        else:
            raise ManifestAuditError(f"{run_id}: sample_positions_source is missing or unsupported")
        if document["sample_anchor_receipt_sha256"] != expected_receipt:
            raise ManifestAuditError(f"{run_id}: receipt digest differs from the independent expected value")
        if document["source_bundle_sha256"] != expected_source:
            raise ManifestAuditError(f"{run_id}: source bundle differs from the independent expected value")
        if document["config_sha256"] != expected_config_digest:
            raise ManifestAuditError(f"{run_id}: frozen configuration digest mismatch")
        if expected_input is not None and document["input_sha256"] != expected_input:
            raise ManifestAuditError(f"{run_id}: Discovery input checksum differs from expected value")
        if expected_mapping is not None and document["mapping_sha256"] != expected_mapping:
            raise ManifestAuditError(f"{run_id}: categorical mapping checksum differs from expected value")
        if document["sample_anchor_receipt_id"] != f"{config.experiment_id}:{document['sample_positions_sha256']}":
            raise ManifestAuditError(f"{run_id}: receipt identifier conflicts with sample digest")
        try:
            approval = validate_local_operator_approval(
                document.get("operator_approval"), config,
                receipt_sha256=document["sample_anchor_receipt_sha256"],
                positions_sha256=document["sample_positions_sha256"],
                sample_source=sample_source,
            )
        except Exception as exc:
            raise ManifestAuditError(f"{run_id}: local operator-attestation scope is invalid: {exc}") from exc
        if document.get("operator_approval_id") != approval["approval_id"]:
            raise ManifestAuditError(f"{run_id}: operator approval ID conflicts with its record")

        identity = document.get("source_identity")
        try:
            identity = validate_source_identity(identity)
        except Exception as exc:
            raise ManifestAuditError(f"{run_id}: source identity is invalid: {exc}") from exc
        if identity["source_bundle_sha256"] != document["source_bundle_sha256"]:
            raise ManifestAuditError(f"{run_id}: nested and top-level source digests differ")
        inventory = document.get("artifacts_sha256")
        if not isinstance(inventory, Mapping) or not _REQUIRED_ARTIFACTS.issubset(inventory):
            raise ManifestAuditError(f"{run_id}: artifact inventory is missing required entries")
        for name, digest in inventory.items():
            if type(name) is not str or name in {"", ".", ".."} or Path(name).name != name:
                raise ManifestAuditError(f"{run_id}: artifact inventory contains an invalid name")
            _sha(digest, f"{run_id}.artifacts_sha256[{name}]")
        if inventory.get("model.joblib") != document["model_sha256"]:
            raise ManifestAuditError(f"{run_id}: model checksum conflicts with artifact inventory")
        _validate_process(document.get("process"), run_id)
        current_shared = {field: document[field] for field in shared_fields}
        if baseline is None:
            baseline = current_shared
            baseline_source_identity = dict(identity)
            baseline_artifact_names = frozenset(inventory)
        else:
            for field, value in current_shared.items():
                if value != baseline[field]:
                    raise ManifestAuditError(f"{run_id}: cross-run provenance mismatch for {field}")
            if identity != baseline_source_identity:
                raise ManifestAuditError(f"{run_id}: source identity differs across runs")
            if frozenset(inventory) != baseline_artifact_names:
                raise ManifestAuditError(f"{run_id}: artifact inventory names differ across runs")

    if len(set(observed_ids)) != 6:
        raise ManifestAuditError("duplicate run IDs were supplied")
    if set(observed_ids) != set(expected_by_id):
        raise ManifestAuditError("supplied run IDs do not exactly match the frozen six-run design")
    assert baseline is not None and baseline_source_identity is not None
    return {
        "audit_schema_id": "stage4b_p2_six_run_manifest_consistency_v1",
        "status": "structurally_consistent",
        "experiment_id": config.experiment_id,
        "run_ids": sorted(observed_ids),
        "run_count": len(observed_ids),
        "configuration_sha256": expected_config_digest,
        "sample_anchor_receipt_id": baseline["sample_anchor_receipt_id"],
        "sample_anchor_receipt_sha256": baseline["sample_anchor_receipt_sha256"],
        "sample_positions_sha256": baseline["sample_positions_sha256"],
        "sample_positions_source": baseline["sample_positions_source"],
        "sample_positions_artifact_sha256": baseline["sample_positions_artifact_sha256"],
        "source_bundle_sha256": baseline["source_bundle_sha256"],
        "source_identity": baseline_source_identity,
        "input_manifest_id": baseline["input_manifest_id"],
        "input_sha256": baseline["input_sha256"],
        "mapping_sha256": baseline["mapping_sha256"],
        "trust": {
            "receipt_hash_authenticated": False,
            "source_identity_authenticated": False,
            "note": "Expected digests were compared only; caller/provider authentication is outside this utility.",
        },
    }


def main(argv: Sequence[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Read-only six-run P2-PILOT manifest consistency audit")
    parser.add_argument("manifests", nargs=6, help="six run_manifest.json paths")
    parser.add_argument("--config", default=str(DEFAULT_CONFIG_PATH))
    parser.add_argument("--expected-receipt-sha256", required=True)
    parser.add_argument("--expected-source-bundle-sha256", required=True)
    parser.add_argument("--expected-input-sha256")
    parser.add_argument("--expected-mapping-sha256")
    args = parser.parse_args(argv)
    try:
        result = audit_six_run_manifests(
            args.manifests,
            expected_receipt_sha256=args.expected_receipt_sha256,
            expected_source_bundle_sha256=args.expected_source_bundle_sha256,
            config_path=args.config,
            expected_input_sha256=args.expected_input_sha256,
            expected_mapping_sha256=args.expected_mapping_sha256,
        )
    except ManifestAuditError as exc:
        parser.exit(2, f"manifest audit failed: {exc}\n")
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
