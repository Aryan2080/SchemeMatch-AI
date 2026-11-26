"""Controlled P2-BENCH runner contracts and worker implementation.

Importing this module performs no project-data access and fits no estimators.
The estimator fit is reachable only through the worker's explicit execution
entry point, after an authorized config has a frozen Discovery sample policy.
"""
from __future__ import annotations

import ctypes
from ctypes import wintypes
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import hashlib
import getpass
import importlib.metadata
import json
import math
import os
from pathlib import Path, PurePosixPath
import platform
import re
import subprocess
import sys
import tempfile
import time
from typing import Any, Callable, Mapping, Sequence

import numpy as np
import pandas as pd

from .mixed_representation import (
    CATEGORICAL_FEATURES,
    CATEGORICAL_INDICES,
    FEATURE_ORDER,
    NUMERICAL_FEATURES,
    RepresentationContractError,
    SCALER_METADATA_ID,
    TRANSFORMATION_METADATA_ID,
    validate_category_mapping,
    validate_mixed_frame,
    validate_transformation_metadata,
)
from .process_telemetry import (
    WindowsProcessMemoryReader, WindowsSystemMemoryReader, supervise_process,
)


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG_PATH = ROOT / "configs/general_clustering/stage4b_phase2/p2_pilot_v1.json"
CONFIG_SCHEMA_ID = "stage4b_p2_pilot_runner_config_v1"
P2DV_MANIFEST_ID = "stage4b_p2_dv_representation_v2"
P2DV_SCHEMA_ID = "stage4b_core6_mixed_schema_v1"
P2DV_MAPPING_ID = "stage4b_phase1_discovery_observed_category_vocabulary_v2"
P2DV_MAPPING_CHECKSUM_KEY = "reports/discovery_category_mapping_v2.json"
P2DV_MIXED_CHECKSUM_KEY = "data/discovery_mixed_v2.parquet"
P2DV_VOCABULARY_SOURCE = "Observed valid Discovery categories under the approved Phase 1 mapping"
DEFAULT_TIMEOUT_SECONDS = 1800
PILOT_DISCOVERY_POPULATION_SIZE = 463255
PILOT_SAMPLE_SIZE = 20000
PILOT_SAMPLING_METHOD = "numpy_default_rng_choice_without_replacement_v1"
PILOT_SAMPLING_SEED = 20261120
PILOT_SAMPLE_POSITIONS_SCHEMA_ID = "stage4b_p2_pilot_sample_positions_v1"
PILOT_SAMPLE_POSITIONS_FILENAME = "sample_positions_v1.json"
PILOT_SAMPLE_ANCHOR_SCHEMA_ID = "stage4b_p2_pilot_sample_anchor_v1"
PILOT_SAMPLE_ANCHOR_FILENAME = "sample_positions_v1_anchor.json"
PILOT_SAMPLE_ANCHOR_APPROVAL_REFERENCE = "ARYAN-SCHEMEMATCH-P2PILOT-APPROVAL-20261124-01"
LOCAL_OPERATOR_APPROVAL_SCHEMA_ID = "stage4b_p2_local_operator_approval_v1"
LOCAL_OPERATOR_APPROVAL_FILENAME = "p2_pilot_local_operator_approval_v1.json"
WORKER_OPERATOR_CONFIRMATION_SCHEMA_ID = "stage4b_p2_worker_operator_confirmation_v2"
WORKER_OPERATOR_CONFIRMATION_FILENAME = "worker_operator_confirmation.json"
WORKER_OPERATOR_CONFIRMATION_CONSUMED_FILENAME = "confirm_used.json"
SAMPLE_POSITIONS_DIGEST_ALGORITHM = "sha256"
SAMPLE_POSITIONS_CANONICAL_SERIALIZATION = (
    "ordered positions as contiguous signed int64 little-endian bytes, C-order, no framing"
)
SOURCE_IDENTITY_SCHEMA_ID = "stage4b_p2_execution_source_identity_v1"
SOURCE_IDENTITY_FILES = (
    "src/schememmatch/__init__.py",
    "src/schememmatch/p2_bench.py",
    "src/schememmatch/p2_manifest_audit.py",
    "src/schememmatch/process_telemetry.py",
    "src/schememmatch/mixed_representation.py",
    "scripts/experiments/general_clustering/run_stage4b_p2_bench.py",
    "scripts/experiments/general_clustering/stage4b_p2_bench_worker.py",
)
MAX_WORKING_SET_BYTES = 6 * 1024**3
MAX_PHYSICAL_RAM_FRACTION = 0.60
MIN_AVAILABLE_RAM_FRACTION = 0.20
APPROVED_PACKAGE_VERSIONS = {
    "kmodes": "0.12.2",
    "numpy": "1.26.4",
    "pandas": "2.2.3",
    "pyarrow": "17.0.0",
    "scipy": "1.15.3",
    "scikit-learn": "1.6.1",
    "joblib": "1.6.0",
}
COST_RECONCILIATION_REL_TOL = 1e-6
COST_RECONCILIATION_ABS_TOL = 1e-6
SYSTEM_COMMIT_WARNING_FRACTION = 0.85
SYSTEM_COMMIT_HARD_STOP_FRACTION = 0.90
SYSTEM_MEMORY_MAX_AGE_SECONDS = 5.0
# Tolerance for checking that the fitted estimator retained the explicit gamma
# supplied by this component. This is deliberately tighter than cost reconciliation.
GAMMA_CONSISTENCY_REL_TOL = 1e-12
GAMMA_CONSISTENCY_ABS_TOL = 1e-12


class PilotConfigurationError(ValueError):
    """Invalid, incomplete, or unsafe pilot configuration."""


class PilotExecutionError(RuntimeError):
    """Pilot execution is blocked or a run cannot be safely published."""


@dataclass(frozen=True)
class PilotRunConfig:
    run_id: str
    estimator_seed: int
    gamma_multiplier: float
    n_clusters: int = 4
    init: str = "Cao"
    n_init: int = 1
    n_jobs: int = 1
    max_iter: int = 50


@dataclass(frozen=True)
class KPrototypesFitOutput:
    """Validated in-memory fit products; the caller controls artifact writing."""

    estimator: Any
    assignments: pd.DataFrame
    prototypes: dict[str, Any]
    metadata: dict[str, Any]


@dataclass(frozen=True)
class PilotConfig:
    schema_id: str
    schema_version: int
    experiment_id: str
    fit_scope: str
    sample_size: int
    sampling_status: str
    sampling_method: str | None
    sampling_seed: int | None
    sampling_bit_generator: str | None
    preserve_sample_order: bool | None
    gamma_formula: str
    gamma_std_ddof: int
    input_path: str
    input_manifest_path: str
    input_manifest_id: str
    mapping_path: str
    python_version: str
    package_versions: tuple[tuple[str, str], ...]
    feature_schema_id: str
    feature_order: tuple[str, ...]
    categorical_indices: tuple[int, ...]
    transformation_metadata_id: str
    scaler_metadata_id: str
    output_root: str
    execution_mode: str
    timeout_seconds: int
    worker_working_set_cap_bytes: int
    max_physical_ram_fraction: float
    min_available_ram_fraction: float
    runs: tuple[PilotRunConfig, ...]


def _strict_int(value: Any, field: str, *, minimum: int = 0) -> int:
    if type(value) is not int or value < minimum:
        raise PilotConfigurationError(f"{field}: expected integer >= {minimum}")
    return value


def _run_id(seed: int, multiplier: float) -> str:
    gamma_token = {0.5: "0p5", 1.0: "1p0", 2.0: "2p0"}.get(multiplier)
    if gamma_token is None:
        raise PilotConfigurationError("gamma_multiplier: only 0.5, 1.0, and 2.0 are approved")
    return f"stage4b_p2_pilot_kproto_k4_gm{gamma_token}_seed{seed}_v1"


def validate_gamma_multiplier(value: Any) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise PilotConfigurationError("gamma_multiplier: expected one of 0.5, 1.0, 2.0")
    number = float(value)
    if not math.isfinite(number) or number not in (0.5, 1.0, 2.0):
        raise PilotConfigurationError("gamma_multiplier: expected one of 0.5, 1.0, 2.0")
    return number


def load_pilot_config(path: str | Path = DEFAULT_CONFIG_PATH) -> PilotConfig:
    """Read and strictly validate the small JSON config, never data artifacts."""
    source = Path(path)
    try:
        raw = json.loads(source.read_text(encoding="utf-8"))
    except Exception as exc:
        raise PilotConfigurationError(f"config: cannot read JSON at {source}: {exc}") from exc
    if not isinstance(raw, dict):
        raise PilotConfigurationError("config: root must be a JSON object")
    required = {
        "schema_id", "schema_version", "experiment_id", "fit_scope", "sample_size",
        "sampling_policy", "gamma", "input", "representation", "output_root", "execution_mode",
        "execution", "resources", "environment", "runs",
    }
    if set(raw) != required:
        raise PilotConfigurationError(
            f"config: fields differ; missing={sorted(required-set(raw))}, extra={sorted(set(raw)-required)}"
        )
    sampling = raw["sampling_policy"]
    gamma = raw["gamma"]
    input_doc = raw["input"]
    representation = raw["representation"]
    execution = raw["execution"]
    resources = raw["resources"]
    environment = raw["environment"]
    nested = (sampling, gamma, input_doc, representation, execution, resources, environment)
    if any(not isinstance(value, dict) for value in nested):
        raise PilotConfigurationError("config: nested sections must be JSON objects")
    if raw["schema_id"] != CONFIG_SCHEMA_ID or type(raw["schema_version"]) is not int or raw["schema_version"] != 1:
        raise PilotConfigurationError("config: unsupported schema id or version")
    if raw["fit_scope"] != "DISCOVERY":
        raise PilotConfigurationError("fit_scope: only exact DISCOVERY scope is allowed")
    sample_size = _strict_int(raw["sample_size"], "sample_size", minimum=1)
    if sample_size != PILOT_SAMPLE_SIZE:
        raise PilotConfigurationError("sample_size: controlled pilot configuration requires exactly 20,000")
    sampling_keys = {"status", "method", "seed", "bit_generator", "replace", "preserve_order", "decision_note"}
    if set(sampling) != sampling_keys:
        raise PilotConfigurationError("sampling_policy: unexpected or missing fields")
    if type(sampling["status"]) is not str or sampling["status"] not in {"OPEN_DECISION_REQUIRED", "FROZEN"}:
        raise PilotConfigurationError("sampling_policy.status: invalid value")
    if sampling["status"] == "OPEN_DECISION_REQUIRED":
        if any(sampling[key] is not None for key in ("method", "seed", "bit_generator", "preserve_order")):
            raise PilotConfigurationError("sampling_policy: open decisions must remain null")
        if sampling["replace"] is not False:
            raise PilotConfigurationError("sampling_policy.replace: must be false")
        method = seed = bit_generator = preserve_order = None
    else:
        method = sampling["method"]
        if method != PILOT_SAMPLING_METHOD:
            raise PilotConfigurationError("sampling_policy.method: unsupported frozen method")
        seed = _strict_int(sampling["seed"], "sampling_policy.seed")
        if (seed != PILOT_SAMPLING_SEED or sampling["bit_generator"] != "PCG64" or
                sampling["replace"] is not False or sampling["preserve_order"] is not True):
            raise PilotConfigurationError("sampling_policy: expected PCG64, without replacement, returned order")
        bit_generator = sampling["bit_generator"]
        preserve_order = sampling["preserve_order"]
    if set(gamma) != {"formula", "std_ddof", "reference_population"}:
        raise PilotConfigurationError("gamma: unexpected or missing fields")
    if gamma["formula"] != "0.5 * mean_j(std_j(Xnum_Discovery))":
        raise PilotConfigurationError("gamma.formula: does not match approved Stage 4B methodology")
    ddof = _strict_int(gamma["std_ddof"], "gamma.std_ddof")
    if ddof != 0 or gamma["reference_population"] != "full Discovery scaled numerical features":
        raise PilotConfigurationError("gamma: population convention must be full Discovery with ddof=0")
    if set(input_doc) != {"discovery_mixed_path", "manifest_path", "manifest_id", "mapping_path"}:
        raise PilotConfigurationError("input: unexpected or missing fields")
    expected_paths = {
        "discovery_mixed_path": "data/processed/general_clustering/stage4b_phase2/p2_dv/v2/discovery_mixed_v2.parquet",
        "manifest_path": "reports/general_clustering/stage4b_phase2/p2_dv/v2/p2_dv_representation_manifest_v2.json",
        "mapping_path": "reports/general_clustering/stage4b_phase2/p2_dv/v2/discovery_category_mapping_v2.json",
    }
    if any(input_doc[key] != value for key, value in expected_paths.items()):
        raise PilotConfigurationError("input: only the approved Discovery v2 input paths are permitted")
    if input_doc["manifest_id"] != P2DV_MANIFEST_ID:
        raise PilotConfigurationError("input.manifest_id: expected validated P2-DV v2 manifest")
    if raw["output_root"] != "data/processed/general_clustering/stage4b_phase2/p2_pilot_v1/runs":
        raise PilotConfigurationError("output_root: must be the versioned P2-PILOT v1 run directory")
    if set(representation) != {"schema_id", "feature_order", "categorical_indices", "transformation_metadata_id", "scaler_metadata_id"}:
        raise PilotConfigurationError("representation: unexpected or missing fields")
    if representation["schema_id"] != P2DV_SCHEMA_ID:
        raise PilotConfigurationError("representation.schema_id: unsupported schema")
    if representation["feature_order"] != list(FEATURE_ORDER):
        raise PilotConfigurationError("representation.feature_order: must exactly match P2-REP")
    if representation["categorical_indices"] != list(CATEGORICAL_INDICES):
        raise PilotConfigurationError("representation.categorical_indices: must be [6,7,8,9,10]")
    if (representation["transformation_metadata_id"] != TRANSFORMATION_METADATA_ID or
            representation["scaler_metadata_id"] != SCALER_METADATA_ID):
        raise PilotConfigurationError("representation: CORE6 transform/scaler metadata IDs must match P2-REP")
    if set(execution) != {"serial", "max_concurrent_workers", "timeout_seconds"}:
        raise PilotConfigurationError("execution: unexpected or missing fields")
    if execution["serial"] is not True or _strict_int(execution["max_concurrent_workers"], "execution.max_concurrent_workers", minimum=1) != 1:
        raise PilotConfigurationError("execution: only serial single-worker execution is permitted")
    timeout = _strict_int(execution["timeout_seconds"], "execution.timeout_seconds", minimum=1)
    if timeout != DEFAULT_TIMEOUT_SECONDS:
        raise PilotConfigurationError("execution.timeout_seconds: must match the reviewed 1,800-second cap")
    if raw["execution_mode"] != "serial_one_run_per_invocation":
        raise PilotConfigurationError("execution_mode: only serial one-run invocations are supported")
    if set(environment) != {"python", "packages"} or environment["python"] != "3.11.9" or not isinstance(environment["packages"], dict):
        raise PilotConfigurationError("environment: expected Python 3.11.9 and a package-version mapping")
    required_packages = {"kmodes", "numpy", "pandas", "pyarrow", "scipy", "scikit-learn", "joblib"}
    if set(environment["packages"]) != required_packages or environment["packages"] != APPROVED_PACKAGE_VERSIONS:
        raise PilotConfigurationError("environment.packages: versions must match the inspected approved environment pins")
    if set(resources) != {"worker_working_set_cap_bytes", "max_physical_ram_fraction", "min_available_ram_fraction"}:
        raise PilotConfigurationError("resources: unexpected or missing fields")
    cap = _strict_int(resources["worker_working_set_cap_bytes"], "resources.worker_working_set_cap_bytes", minimum=1)
    for resource_name in ("max_physical_ram_fraction", "min_available_ram_fraction"):
        if isinstance(resources[resource_name], bool) or not isinstance(resources[resource_name], (int, float)):
            raise PilotConfigurationError(f"resources.{resource_name}: expected a numeric fraction")
    max_fraction = float(resources["max_physical_ram_fraction"])
    min_available = float(resources["min_available_ram_fraction"])
    if not (0 < max_fraction <= 1 and 0 < min_available < 1):
        raise PilotConfigurationError("resources: memory fractions must be within (0,1]")
    if (cap, max_fraction, min_available) != (
        MAX_WORKING_SET_BYTES, MAX_PHYSICAL_RAM_FRACTION, MIN_AVAILABLE_RAM_FRACTION
    ):
        raise PilotConfigurationError("resources: values must match the reviewed process cap and pre-run memory floor")
    if not isinstance(raw["runs"], list) or len(raw["runs"]) != 6:
        raise PilotConfigurationError("runs: exactly six pilot configurations are required")
    runs: list[PilotRunConfig] = []
    for index, item in enumerate(raw["runs"]):
        expected_keys = {"run_id", "estimator_seed", "gamma_multiplier", "n_clusters", "init", "n_init", "n_jobs", "max_iter"}
        if not isinstance(item, dict) or set(item) != expected_keys:
            raise PilotConfigurationError(f"runs[{index}]: invalid fields")
        run_seed = _strict_int(item["estimator_seed"], f"runs[{index}].estimator_seed")
        multiplier = validate_gamma_multiplier(item["gamma_multiplier"])
        if item["run_id"] != _run_id(run_seed, multiplier):
            raise PilotConfigurationError(f"runs[{index}].run_id: does not match immutable parameters")
        for field, expected in (("n_clusters", 4), ("n_init", 1), ("n_jobs", 1), ("max_iter", 50)):
            _strict_int(item[field], f"runs[{index}].{field}", minimum=1)
            if item[field] != expected:
                raise PilotConfigurationError(f"runs[{index}].{field}: expected {expected}")
        if type(item["init"]) is not str or item["init"] != "Cao":
            raise PilotConfigurationError(f"runs[{index}]: parameters differ from approved pilot design")
        runs.append(PilotRunConfig(item["run_id"], run_seed, multiplier))
    if len({run.run_id for run in runs}) != 6:
        raise PilotConfigurationError("runs: run IDs must be unique")
    if {run.estimator_seed for run in runs} != {20261109, 20261110} or {run.gamma_multiplier for run in runs} != {0.5, 1.0, 2.0}:
        raise PilotConfigurationError("runs: must cross both estimator seeds with all three gamma multipliers")
    return PilotConfig(
        schema_id=raw["schema_id"], schema_version=raw["schema_version"],
        experiment_id=raw["experiment_id"], fit_scope=raw["fit_scope"], sample_size=sample_size,
        sampling_status=sampling["status"], sampling_method=method, sampling_seed=seed,
        sampling_bit_generator=bit_generator, preserve_sample_order=preserve_order,
        gamma_formula=gamma["formula"], gamma_std_ddof=ddof,
        input_path=input_doc["discovery_mixed_path"], input_manifest_path=input_doc["manifest_path"],
        input_manifest_id=input_doc["manifest_id"], mapping_path=input_doc["mapping_path"],
        python_version=environment["python"],
        package_versions=tuple(sorted(environment["packages"].items())),
        feature_schema_id=representation["schema_id"], feature_order=tuple(representation["feature_order"]),
        categorical_indices=tuple(representation["categorical_indices"]),
        transformation_metadata_id=representation["transformation_metadata_id"],
        scaler_metadata_id=representation["scaler_metadata_id"], output_root=raw["output_root"],
        execution_mode=raw["execution_mode"], timeout_seconds=timeout,
        worker_working_set_cap_bytes=cap, max_physical_ram_fraction=max_fraction,
        min_available_ram_fraction=min_available, runs=tuple(runs),
    )


def validate_fit_scope(scope: str) -> None:
    if type(scope) is not str or scope != "DISCOVERY":
        raise PilotConfigurationError("fit scope must be exactly DISCOVERY; Validation/Holdout are prohibited")


def validate_execution_authorization(execute: bool) -> None:
    if type(execute) is not bool or not execute:
        raise PilotExecutionError("execution requires the explicit --execute authorization flag")


def validate_sampling_frozen(config: PilotConfig) -> None:
    if (config.sampling_status != "FROZEN" or config.sampling_method != PILOT_SAMPLING_METHOD or
            config.sampling_seed != PILOT_SAMPLING_SEED or config.sampling_bit_generator != "PCG64" or
            config.preserve_sample_order is not True or config.sample_size != PILOT_SAMPLE_SIZE):
        raise PilotExecutionError(
            "pilot sampling policy does not match the explicitly approved frozen protocol"
        )


def make_dry_run_plan(config: PilotConfig) -> dict[str, Any]:
    """Pure config-only plan; does not touch input files or call estimators."""
    return {
        "experiment_id": config.experiment_id,
        "fit_scope": config.fit_scope,
        "sampling_population_size": PILOT_DISCOVERY_POPULATION_SIZE,
        "sample_size": config.sample_size,
        "sampling_policy_status": config.sampling_status,
        "sampling_policy_frozen": config.sampling_status == "FROZEN",
        "sampling_method": config.sampling_method,
        "sampling_seed": config.sampling_seed,
        "sampling_bit_generator": config.sampling_bit_generator,
        "sampling_without_replacement": True,
        "preserve_sample_order": config.preserve_sample_order,
        "reuse_identical_ordered_positions_across_runs": True,
        "sample_positions_generated": False,
        "sample_positions_reused": False,
        "execution_ready": False,
        "open_decisions": [] if config.sampling_status == "FROZEN" else [
            "Freeze a deterministic 20,000-row Discovery sampling method and sample seed; no seed is inferred."
        ],
        "readiness_blockers": [
            "Dry-run does not provide the separate --execute authorization.",
            "Input artifact and mapping provenance checks have not been performed.",
            "Output destination and machine resource preflight checks have not been performed.",
            "The shared ordered sample-position artifact is not generated or verified by dry-run.",
        ],
        "serial": True,
        "run_count": len(config.runs),
        "runs": [asdict(run) for run in config.runs],
        "gamma_formula": config.gamma_formula,
        "gamma_std_ddof": config.gamma_std_ddof,
        "feature_order": list(config.feature_order),
        "categorical_indices": list(config.categorical_indices),
        "environment": {"python": config.python_version, "packages": dict(config.package_versions)},
        "fit_calls": 0,
    }


def validate_mixed_input(frame: pd.DataFrame, mapping: Mapping[str, Sequence[str]], categorical_indices: Sequence[int]) -> None:
    if list(frame.columns) != list(FEATURE_ORDER):
        raise RepresentationContractError("mixed input must have exact P2-REP feature order; keys are sidecars only")
    if list(categorical_indices) != list(CATEGORICAL_INDICES):
        raise RepresentationContractError("categorical indices must equal [6, 7, 8, 9, 10]")
    validate_mixed_frame(frame, mapping, categorical_indices=categorical_indices)


def prepare_estimator_input(frame: pd.DataFrame) -> pd.DataFrame:
    """Return exactly the approved feature frame; sidecar keys cannot enter."""
    if list(frame.columns) != list(FEATURE_ORDER):
        raise RepresentationContractError("estimator input columns must exactly match P2-REP; no key or extra feature allowed")
    return frame.loc[:, list(FEATURE_ORDER)]


def sample_discovery_positions(n_rows: int, config: PilotConfig) -> np.ndarray:
    validate_sampling_frozen(config)
    if type(n_rows) is not int or n_rows != PILOT_DISCOVERY_POPULATION_SIZE:
        raise PilotConfigurationError("Discovery sampling population must contain exactly 463,255 rows")
    rng = np.random.default_rng(config.sampling_seed)
    if type(rng.bit_generator).__name__ != config.sampling_bit_generator:
        raise PilotConfigurationError(
            f"NumPy default_rng bit generator mismatch: expected {config.sampling_bit_generator}, "
            f"got {type(rng.bit_generator).__name__}"
        )
    return rng.choice(n_rows, size=config.sample_size, replace=False)


def sample_positions_sha256(positions: Sequence[int] | np.ndarray) -> str:
    """Stable digest of ordered signed 64-bit row positions."""
    values = np.asarray(positions)
    if values.ndim != 1 or values.dtype != np.dtype("int64"):
        raise PilotExecutionError("sample positions must be a one-dimensional int64 sequence")
    return hashlib.sha256(values.astype("<i8", copy=False).tobytes(order="C")).hexdigest()


def _canonical_json_bytes(document: Mapping[str, Any]) -> bytes:
    return json.dumps(document, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def generate_anchored_sample_positions_in_memory(
    config: PilotConfig,
    receipt: Mapping[str, Any],
    *,
    expected_receipt_sha256: str,
    expected_positions_sha256: str | None = None,
) -> tuple[np.ndarray, str]:
    """Recreate the frozen ordered vector in memory and match its verified receipt.

    This path intentionally performs no sample-position artifact I/O.
    ``receipt`` must already have been loaded through the raw-byte SHA-256
    verification path; this function revalidates its protocol fields.
    """
    validated_receipt = validate_sample_anchor_receipt(
        receipt, config, expected_receipt_sha256=expected_receipt_sha256,
    )
    positions = sample_discovery_positions(PILOT_DISCOVERY_POPULATION_SIZE, config)
    digest = sample_positions_sha256(positions)
    if digest != validated_receipt["ordered_positions_sha256"]:
        raise PilotExecutionError("in-memory ordered sample differs from the receipt anchor")
    if expected_positions_sha256 is not None:
        if (type(expected_positions_sha256) is not str
                or re.fullmatch(r"[0-9a-f]{64}", expected_positions_sha256) is None
                or digest != expected_positions_sha256):
            raise PilotExecutionError("in-memory sample digest differs from the parent-provided expected digest")
    return positions, digest


def _local_operator_approval_scope(config: PilotConfig, sample_source: str = "in_memory") -> dict[str, Any]:
    if sample_source not in {"in_memory", "artifact"}:
        raise PilotExecutionError("sample source must be explicitly selected as in_memory or artifact")
    return {
        "experiment_id": config.experiment_id,
        "fit_scope": "DISCOVERY",
        "population_size": PILOT_DISCOVERY_POPULATION_SIZE,
        "sample_size": config.sample_size,
        "sampling_method": config.sampling_method,
        "sampling_seed": config.sampling_seed,
        "bit_generator": config.sampling_bit_generator,
        "replace": False,
        "preserve_returned_order": config.preserve_sample_order,
        "sample_positions_source": sample_source,
        "configuration_count": len(config.runs),
        "configurations": [asdict(run) for run in config.runs],
    }


def _local_approval_phrase(experiment_id: str, receipt_sha256: str, positions_sha256: str) -> str:
    return f"APPROVE {experiment_id} {receipt_sha256} {positions_sha256}"


def _run_confirmation_phrase(run_id: str, approval_id: str) -> str:
    return f"RUN {run_id} UNDER APPROVAL {approval_id}"


def _operator_approval_payload(
    config: PilotConfig, *, receipt_sha256: str, positions_sha256: str,
    operator_identity: str, attested_at_utc: str, confirmation_phrase: str,
) -> dict[str, Any]:
    config_bytes = _canonical_json_bytes(asdict(config))
    return {
        "schema_id": LOCAL_OPERATOR_APPROVAL_SCHEMA_ID,
        "schema_version": 1,
        "approval_type": "local_project_owner_operator_attestation",
        "authentication_status": "unauthenticated_local_attestation",
        "operator_identity": operator_identity,
        "attested_at_utc": attested_at_utc,
        "confirmation_phrase": confirmation_phrase,
        "experiment_id": config.experiment_id,
        "frozen_configuration_sha256": hashlib.sha256(config_bytes).hexdigest(),
        "receipt_sha256": receipt_sha256,
        "ordered_sample_positions_sha256": positions_sha256,
        "scope": _local_operator_approval_scope(config),
    }


def validate_local_operator_approval(
    approval: Any, config: PilotConfig, *, receipt_sha256: str,
    positions_sha256: str, sample_source: str = "in_memory",
) -> dict[str, Any]:
    """Validate a local attestation's exact experiment/receipt/sample binding.

    This is a consistency check, not cryptographic identity authentication.
    """
    validate_sampling_frozen(config)
    if (type(receipt_sha256) is not str or re.fullmatch(r"[0-9a-f]{64}", receipt_sha256) is None
            or type(positions_sha256) is not str or re.fullmatch(r"[0-9a-f]{64}", positions_sha256) is None):
        raise PilotExecutionError("local operator approval requires valid receipt and ordered-sample SHA-256 digests")
    if not isinstance(approval, Mapping):
        raise PilotExecutionError("local operator approval is missing or malformed")
    required = {
        "schema_id", "schema_version", "approval_type", "authentication_status",
        "operator_identity", "attested_at_utc", "confirmation_phrase", "experiment_id",
        "frozen_configuration_sha256", "receipt_sha256",
        "ordered_sample_positions_sha256", "scope", "approval_id",
    }
    if set(approval) != required:
        raise PilotExecutionError("local operator approval has missing or unexpected fields")
    phrase = _local_approval_phrase(config.experiment_id, receipt_sha256, positions_sha256)
    for key, expected in {
        "schema_id": LOCAL_OPERATOR_APPROVAL_SCHEMA_ID,
        "schema_version": 1,
        "approval_type": "local_project_owner_operator_attestation",
        "authentication_status": "unauthenticated_local_attestation",
        "experiment_id": config.experiment_id,
        "receipt_sha256": receipt_sha256,
        "ordered_sample_positions_sha256": positions_sha256,
        "scope": _local_operator_approval_scope(config, sample_source),
        "confirmation_phrase": phrase,
    }.items():
        value = approval.get(key)
        if type(value) is not type(expected) or value != expected:
            raise PilotExecutionError(f"local operator approval {key} does not match the frozen experiment")
    identity = approval.get("operator_identity")
    if type(identity) is not str or not identity.strip():
        raise PilotExecutionError("local operator approval lacks an operator identity attestation")
    attested_at = approval.get("attested_at_utc")
    try:
        parsed = datetime.fromisoformat(attested_at[:-1] + "+00:00" if attested_at.endswith("Z") else attested_at)
    except (AttributeError, TypeError, ValueError, OverflowError) as exc:
        raise PilotExecutionError("local operator approval timestamp is malformed") from exc
    if parsed.tzinfo is None or parsed.utcoffset() != timezone.utc.utcoffset(parsed):
        raise PilotExecutionError("local operator approval timestamp must use UTC")
    expected_config_hash = hashlib.sha256(_canonical_json_bytes(asdict(config))).hexdigest()
    if approval.get("frozen_configuration_sha256") != expected_config_hash:
        raise PilotExecutionError("local operator approval frozen configuration digest mismatch")
    payload = {key: approval[key] for key in required if key != "approval_id"}
    expected_id = hashlib.sha256(_canonical_json_bytes(payload)).hexdigest()
    if approval.get("approval_id") != expected_id:
        raise PilotExecutionError("local operator approval record digest is invalid")
    return dict(approval)


def request_local_operator_approval(
    config: PilotConfig, *, receipt_sha256: str, positions_sha256: str,
    sample_source: str = "in_memory",
    input_fn: Callable[[str], str] | None = None,
    output_fn: Callable[[str], Any] | None = None,
    operator_identity: str | None = None,
    attested_at_utc: str | None = None,
) -> dict[str, Any]:
    """Show the complete frozen scope and require an exact affirmative phrase."""
    validate_sampling_frozen(config)
    if (type(receipt_sha256) is not str or re.fullmatch(r"[0-9a-f]{64}", receipt_sha256) is None
            or type(positions_sha256) is not str or re.fullmatch(r"[0-9a-f]{64}", positions_sha256) is None):
        raise PilotExecutionError("local operator approval requires valid receipt and ordered-sample SHA-256 digests")
    expected_phrase = _local_approval_phrase(config.experiment_id, receipt_sha256, positions_sha256)
    preview = {
        "authorization": "one-time local project-owner/operator attestation; not a digital signature",
        "experiment_id": config.experiment_id,
        "fit_scope": "DISCOVERY",
        "population_size": PILOT_DISCOVERY_POPULATION_SIZE,
        "sample_size": config.sample_size,
        "configuration_count": len(config.runs),
        "sampling": _local_operator_approval_scope(config, sample_source),
        "receipt_sha256": receipt_sha256,
        "ordered_sample_positions_sha256": positions_sha256,
        "frozen_configuration_sha256": hashlib.sha256(_canonical_json_bytes(asdict(config))).hexdigest(),
    }
    (output_fn or print)(json.dumps(preview, ensure_ascii=False, sort_keys=True, indent=2))
    prompt = f"Type exactly to approve this experiment: {expected_phrase}\n> "
    if input_fn is None:
        terminal = sys.stdin
        isatty = getattr(terminal, "isatty", None)
        if not callable(isatty) or isatty() is not True:
            raise PilotExecutionError(
                "parent experiment approval requires an interactive foreground terminal"
            )
        try:
            supplied = input(prompt)
        except EOFError as exc:
            raise PilotExecutionError(
                "parent experiment approval input ended at EOF; approval was not accepted"
            ) from exc
    else:
        supplied = input_fn(prompt)
    if supplied != expected_phrase:
        raise PilotExecutionError("explicit local operator confirmation was missing or mismatched")
    identity = getpass.getuser() if operator_identity is None else operator_identity
    payload = _operator_approval_payload(
        config, receipt_sha256=receipt_sha256, positions_sha256=positions_sha256,
        operator_identity=identity, attested_at_utc=attested_at_utc or _utc_now(),
        confirmation_phrase=supplied,
    )
    approval = {**payload, "approval_id": hashlib.sha256(_canonical_json_bytes(payload)).hexdigest()}
    return validate_local_operator_approval(
        approval, config, receipt_sha256=receipt_sha256, positions_sha256=positions_sha256,
        sample_source=sample_source,
    )


def _worker_operator_confirmation_phrase(
    config: PilotConfig, run: PilotRunConfig, receipt_sha256: str, positions_sha256: str,
) -> str:
    run_digest = hashlib.sha256(_canonical_json_bytes(asdict(run))).hexdigest()
    return f"CONFIRM RUN {run.run_id} {run_digest} {receipt_sha256} {positions_sha256}"


def validate_worker_operator_confirmation(
    confirmation: Any, config: PilotConfig, run: PilotRunConfig, *,
    receipt_sha256: str, positions_sha256: str,
) -> dict[str, Any]:
    """Check a worker's per-run local attestation; it is not a digital signature."""
    if not isinstance(confirmation, Mapping):
        raise PilotExecutionError("worker confirmation evidence is missing or malformed")
    required = {
        "schema_id", "schema_version", "confirmation_type", "authentication_status",
        "operator_identity", "confirmed_at_utc", "experiment_id", "run_id",
        "frozen_configuration_sha256", "run_configuration_sha256", "receipt_sha256",
        "ordered_sample_positions_sha256", "confirmation_phrase_sha256", "confirmation_id",
    }
    if set(confirmation) != required:
        raise PilotExecutionError("worker confirmation evidence has missing or unexpected fields")
    frozen_digest = hashlib.sha256(_canonical_json_bytes(asdict(config))).hexdigest()
    run_digest = hashlib.sha256(_canonical_json_bytes(asdict(run))).hexdigest()
    expected = {
        "schema_id": WORKER_OPERATOR_CONFIRMATION_SCHEMA_ID,
        "schema_version": 2,
        "confirmation_type": "local_worker_operator_attestation",
        "authentication_status": "unauthenticated_local_attestation",
        "experiment_id": config.experiment_id,
        "run_id": run.run_id,
        "frozen_configuration_sha256": frozen_digest,
        "run_configuration_sha256": run_digest,
        "receipt_sha256": receipt_sha256,
        "ordered_sample_positions_sha256": positions_sha256,
        "confirmation_phrase_sha256": hashlib.sha256(
            _worker_operator_confirmation_phrase(
                config, run, receipt_sha256, positions_sha256,
            ).encode("utf-8")
        ).hexdigest(),
    }
    for key, value in expected.items():
        observed = confirmation.get(key)
        if type(observed) is not type(value) or observed != value:
            raise PilotExecutionError(f"worker confirmation {key} does not match this run")
    identity = confirmation.get("operator_identity")
    if type(identity) is not str or not identity.strip():
        raise PilotExecutionError("worker confirmation evidence lacks operator identity text")
    confirmed_at = confirmation.get("confirmed_at_utc")
    try:
        stamp = datetime.fromisoformat(confirmed_at[:-1] + "+00:00" if confirmed_at.endswith("Z") else confirmed_at)
    except (AttributeError, TypeError, ValueError, OverflowError) as exc:
        raise PilotExecutionError("worker confirmation timestamp is malformed") from exc
    if stamp.tzinfo is None or stamp.utcoffset() != timezone.utc.utcoffset(stamp):
        raise PilotExecutionError("worker confirmation timestamp must use UTC")
    payload = {key: confirmation[key] for key in required if key != "confirmation_id"}
    expected_id = hashlib.sha256(_canonical_json_bytes(payload)).hexdigest()
    if confirmation.get("confirmation_id") != expected_id:
        raise PilotExecutionError("worker confirmation record digest is invalid")
    return dict(confirmation)


def request_worker_operator_confirmation(
    config: PilotConfig, run: PilotRunConfig, *, receipt_sha256: str,
    positions_sha256: str, input_stream: Any = None, output_stream: Any = None,
    operator_identity: str | None = None, confirmed_at_utc: str | None = None,
) -> dict[str, Any]:
    """Collect the owner's exact per-run confirmation in the coordinator process."""
    input_stream = sys.__stdin__ if input_stream is None else input_stream
    output_stream = sys.__stdout__ if output_stream is None else output_stream
    if input_stream is None or output_stream is None or not callable(getattr(input_stream, "isatty", None)):
        raise PilotExecutionError("interactive worker confirmation is unavailable; refusing execution")
    try:
        interactive = input_stream.isatty()
    except Exception as exc:
        raise PilotExecutionError("cannot establish interactive worker terminal; refusing execution") from exc
    if interactive is not True:
        raise PilotExecutionError("worker confirmation requires an interactive terminal; refusing execution")
    run_digest = hashlib.sha256(_canonical_json_bytes(asdict(run))).hexdigest()
    frozen_digest = hashlib.sha256(_canonical_json_bytes(asdict(config))).hexdigest()
    phrase = _worker_operator_confirmation_phrase(config, run, receipt_sha256, positions_sha256)
    try:
        output_stream.write("PER-RUN OWNER CONFIRMATION (local declaration; not a digital signature)\n")
        output_stream.write(f"Experiment: {config.experiment_id}\nRun ID: {run.run_id}\n")
        output_stream.write(f"Run configuration SHA-256: {run_digest}\n")
        output_stream.write(f"Frozen configuration SHA-256: {frozen_digest}\n")
        output_stream.write(f"Receipt SHA-256: {receipt_sha256}\n")
        output_stream.write(f"Ordered sample SHA-256: {positions_sha256}\n")
        output_stream.write(f"Exact confirmation line (copy as one line):\n{phrase}\n> ")
        output_stream.flush()
        supplied = input_stream.readline()
    except (EOFError, OSError, KeyboardInterrupt) as exc:
        raise PilotExecutionError("worker confirmation was unavailable or cancelled; refusing execution") from exc
    if supplied == "":
        raise PilotExecutionError("worker confirmation input ended; refusing execution")
    if supplied.endswith("\r\n"):
        supplied = supplied[:-2]
    elif supplied.endswith(("\n", "\r")):
        supplied = supplied[:-1]
    if supplied != phrase:
        raise PilotExecutionError("worker confirmation was cancelled or did not match this run")
    payload = {
        "schema_id": WORKER_OPERATOR_CONFIRMATION_SCHEMA_ID,
        "schema_version": 2,
        "confirmation_type": "local_worker_operator_attestation",
        "authentication_status": "unauthenticated_local_attestation",
        "operator_identity": getpass.getuser() if operator_identity is None else operator_identity,
        "confirmed_at_utc": confirmed_at_utc or _utc_now(),
        "experiment_id": config.experiment_id,
        "run_id": run.run_id,
        "frozen_configuration_sha256": hashlib.sha256(_canonical_json_bytes(asdict(config))).hexdigest(),
        "run_configuration_sha256": hashlib.sha256(_canonical_json_bytes(asdict(run))).hexdigest(),
        "receipt_sha256": receipt_sha256,
        "ordered_sample_positions_sha256": positions_sha256,
        "confirmation_phrase_sha256": hashlib.sha256(phrase.encode("utf-8")).hexdigest(),
    }
    record = {**payload, "confirmation_id": hashlib.sha256(_canonical_json_bytes(payload)).hexdigest()}
    return validate_worker_operator_confirmation(
        record, config, run, receipt_sha256=receipt_sha256,
        positions_sha256=positions_sha256,
    )


def sample_anchor_path(config: PilotConfig) -> Path:
    return _repo_path(config.output_root).parent / PILOT_SAMPLE_ANCHOR_FILENAME


def build_sample_anchor_receipt(
    config: PilotConfig,
    positions: Sequence[int] | np.ndarray,
    *,
    created_utc: str,
    approval_reference: str | None = None,
) -> dict[str, Any]:
    """Build an approved receipt or an explicitly unapproved preview candidate.

    The accepted reference records a project-owner declaration; it is not
    cryptographic identity authentication.
    """
    validate_sampling_frozen(config)
    values = np.asarray(positions)
    if (values.dtype != np.dtype("int64") or values.ndim != 1
            or len(values) != config.sample_size or len(np.unique(values)) != config.sample_size
            or np.any(values < 0) or np.any(values >= PILOT_DISCOVERY_POPULATION_SIZE)):
        raise PilotExecutionError("anchor receipt positions violate sample size, type, uniqueness, or range")
    if approval_reference is None:
        approval_status = "pending_approval"
    elif (type(approval_reference) is str
          and approval_reference == PILOT_SAMPLE_ANCHOR_APPROVAL_REFERENCE):
        approval_status = "approved"
    else:
        raise PilotExecutionError("sample anchor approval reference is not the explicit project-owner reference")
    try:
        stamp = datetime.fromisoformat(created_utc[:-1] + "+00:00" if created_utc.endswith("Z") else created_utc)
    except (AttributeError, TypeError, ValueError, OverflowError) as exc:
        raise PilotExecutionError("sample anchor creation timestamp must be valid UTC") from exc
    if stamp.tzinfo is None or stamp.utcoffset() != timezone.utc.utcoffset(stamp):
        raise PilotExecutionError("sample anchor creation timestamp must use UTC")
    positions_digest = sample_positions_sha256(values)
    return {
        "schema_id": PILOT_SAMPLE_ANCHOR_SCHEMA_ID,
        "schema_version": 1,
        "receipt_id": f"{config.experiment_id}:{positions_digest}",
        "experiment_id": config.experiment_id,
        "sampling_method": config.sampling_method,
        "bit_generator": config.sampling_bit_generator,
        "sampling_seed": config.sampling_seed,
        "population_size": PILOT_DISCOVERY_POPULATION_SIZE,
        "sample_size": config.sample_size,
        "replace": False,
        "preserve_order": True,
        "ordered_positions_sha256": positions_digest,
        "digest_algorithm": SAMPLE_POSITIONS_DIGEST_ALGORITHM,
        "canonical_serialization": SAMPLE_POSITIONS_CANONICAL_SERIALIZATION,
        "created_utc": created_utc,
        "approval_status": approval_status,
        "approval_reference": approval_reference,
    }


def publish_sample_anchor_receipt(path: str | Path, receipt: Mapping[str, Any]) -> str:
    """Atomically publish a complete receipt without replacing an existing one.

    This helper provides no authentication or immutable storage. The caller
    must independently distribute/record the returned SHA-256 through the
    project's approval-controlled channel.
    """
    if not isinstance(receipt, Mapping):
        raise PilotExecutionError("sample anchor receipt must be a mapping")
    if (receipt.get("approval_status") != "approved"
            or receipt.get("approval_reference") != PILOT_SAMPLE_ANCHOR_APPROVAL_REFERENCE):
        raise PilotExecutionError("sample anchor publication requires the explicit approved project-owner reference")
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = _canonical_json_bytes(receipt) + b"\n"
    digest = hashlib.sha256(payload).hexdigest()
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb", prefix=f".{target.name}.", suffix=".staging", dir=target.parent, delete=False,
        ) as stream:
            temporary_path = Path(stream.name)
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        try:
            os.link(temporary_path, target)
        except FileExistsError as exc:
            if target.read_bytes() != payload:
                raise PilotExecutionError("sample anchor receipt already exists with conflicting content") from exc
        return digest
    except PilotExecutionError:
        raise
    except Exception as exc:
        raise PilotExecutionError(f"cannot publish sample anchor receipt without overwrite: {exc}") from exc
    finally:
        if temporary_path is not None:
            try:
                temporary_path.unlink(missing_ok=True)
            except OSError:
                pass


def validate_sample_anchor_receipt(
    receipt: Any,
    config: PilotConfig,
    *,
    expected_receipt_sha256: str,
) -> dict[str, Any]:
    """Validate receipt schema and compare it with an independently supplied digest."""
    if (type(expected_receipt_sha256) is not str
            or re.fullmatch(r"[0-9a-fA-F]{64}", expected_receipt_sha256) is None):
        raise PilotExecutionError("independent sample-anchor receipt SHA-256 is missing or malformed")
    if not isinstance(receipt, dict):
        raise PilotExecutionError("sample anchor receipt must be a JSON object")
    required = {
        "schema_id", "schema_version", "receipt_id", "experiment_id", "sampling_method", "bit_generator",
        "sampling_seed", "population_size", "sample_size", "replace", "preserve_order",
        "ordered_positions_sha256", "digest_algorithm", "canonical_serialization", "created_utc",
        "approval_status", "approval_reference",
    }
    if set(receipt) != required:
        raise PilotExecutionError("sample anchor receipt has missing or unexpected fields")
    expected = {
        "schema_id": PILOT_SAMPLE_ANCHOR_SCHEMA_ID,
        "schema_version": 1,
        "experiment_id": config.experiment_id,
        "sampling_method": config.sampling_method,
        "bit_generator": config.sampling_bit_generator,
        "sampling_seed": config.sampling_seed,
        "population_size": PILOT_DISCOVERY_POPULATION_SIZE,
        "sample_size": config.sample_size,
        "replace": False,
        "preserve_order": True,
        "digest_algorithm": SAMPLE_POSITIONS_DIGEST_ALGORITHM,
        "canonical_serialization": SAMPLE_POSITIONS_CANONICAL_SERIALIZATION,
        "approval_status": "approved",
    }
    for key, value in expected.items():
        if type(receipt.get(key)) is not type(value) or receipt.get(key) != value:
            raise PilotExecutionError(f"sample anchor receipt {key} differs from the approved sampling contract")
    vector_digest = receipt.get("ordered_positions_sha256")
    if type(vector_digest) is not str or re.fullmatch(r"[0-9a-f]{64}", vector_digest) is None:
        raise PilotExecutionError("sample anchor ordered-position digest is malformed")
    if receipt.get("receipt_id") != f"{config.experiment_id}:{vector_digest}":
        raise PilotExecutionError("sample anchor receipt identity conflicts with its experiment or position digest")
    approval_reference = receipt.get("approval_reference")
    if (type(approval_reference) is not str
            or approval_reference != PILOT_SAMPLE_ANCHOR_APPROVAL_REFERENCE):
        raise PilotExecutionError("sample anchor receipt lacks the approved project-owner reference")
    created_utc = receipt.get("created_utc")
    try:
        stamp = datetime.fromisoformat(created_utc[:-1] + "+00:00" if created_utc.endswith("Z") else created_utc)
    except (AttributeError, TypeError, ValueError, OverflowError) as exc:
        raise PilotExecutionError("sample anchor creation timestamp is malformed") from exc
    if stamp.tzinfo is None or stamp.utcoffset() != timezone.utc.utcoffset(stamp):
        raise PilotExecutionError("sample anchor creation timestamp must use UTC")
    return dict(receipt)


def load_sample_anchor_receipt(
    config: PilotConfig,
    *,
    expected_receipt_sha256: str,
    path: str | Path | None = None,
) -> tuple[dict[str, Any], str, Path]:
    if (type(expected_receipt_sha256) is not str
            or re.fullmatch(r"[0-9a-fA-F]{64}", expected_receipt_sha256) is None):
        raise PilotExecutionError("independent sample-anchor receipt SHA-256 is missing or malformed")
    receipt_path = Path(path) if path is not None else sample_anchor_path(config)
    try:
        payload = receipt_path.read_bytes()
    except Exception as exc:
        raise PilotExecutionError(f"approved sample anchor receipt is unavailable: {exc}") from exc
    actual_digest = hashlib.sha256(payload).hexdigest()
    if actual_digest != expected_receipt_sha256.lower():
        raise PilotExecutionError("sample anchor receipt does not match the independently supplied SHA-256")
    try:
        document = json.loads(payload.decode("utf-8"))
    except Exception as exc:
        raise PilotExecutionError(f"sample anchor receipt is invalid JSON: {exc}") from exc
    validated = validate_sample_anchor_receipt(
        document, config, expected_receipt_sha256=expected_receipt_sha256,
    )
    return validated, actual_digest, receipt_path


def publish_anchored_sample_positions(
    config: PilotConfig,
    positions: Sequence[int] | np.ndarray,
    *,
    input_sha256: str,
    expected_receipt_sha256: str,
) -> tuple[str, Path]:
    """Publish an explicitly supplied vector only if its approved anchor matches.

    This is an artifact-preparation primitive; it does not draw positions and
    is not called by the benchmark worker. Publication is atomic and no-replace.
    """
    validate_sampling_frozen(config)
    if type(input_sha256) is not str or re.fullmatch(r"[0-9a-fA-F]{64}", input_sha256) is None:
        raise PilotExecutionError("sample-position provenance requires a valid Discovery input SHA-256")
    values = np.asarray(positions)
    if (values.dtype != np.dtype("int64") or values.ndim != 1
            or len(values) != config.sample_size or len(np.unique(values)) != config.sample_size
            or np.any(values < 0) or np.any(values >= PILOT_DISCOVERY_POPULATION_SIZE)):
        raise PilotExecutionError("supplied sample positions violate exact type, size, uniqueness, or range")
    receipt, receipt_digest, _ = load_sample_anchor_receipt(
        config, expected_receipt_sha256=expected_receipt_sha256,
    )
    positions_digest = sample_positions_sha256(values)
    if positions_digest != receipt["ordered_positions_sha256"]:
        raise PilotExecutionError("supplied ordered positions conflict with the independently approved receipt")
    document = {
        "schema_id": PILOT_SAMPLE_POSITIONS_SCHEMA_ID,
        "experiment_id": config.experiment_id,
        "fit_scope": "DISCOVERY",
        "population_size": PILOT_DISCOVERY_POPULATION_SIZE,
        "sample_size": config.sample_size,
        "method": config.sampling_method,
        "seed": config.sampling_seed,
        "bit_generator": config.sampling_bit_generator,
        "replace": False,
        "preserve_order": True,
        "input_manifest_id": config.input_manifest_id,
        "input_sha256": input_sha256.lower(),
        "positions": values.tolist(),
        "positions_sha256": positions_digest,
        "anchor_receipt_id": receipt["receipt_id"],
        "anchor_receipt_sha256": receipt_digest,
    }
    payload = _canonical_json_bytes(document) + b"\n"
    path = _repo_path(config.output_root).parent / PILOT_SAMPLE_POSITIONS_FILENAME
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb", prefix=f".{path.name}.", suffix=".staging", dir=path.parent, delete=False,
        ) as stream:
            temporary_path = Path(stream.name)
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        try:
            os.link(temporary_path, path)
        except FileExistsError as exc:
            if path.read_bytes() != payload:
                raise PilotExecutionError("sample-position artifact already exists with conflicting content") from exc
        return positions_digest, path
    except PilotExecutionError:
        raise
    except Exception as exc:
        raise PilotExecutionError(f"cannot publish anchored sample positions without overwrite: {exc}") from exc
    finally:
        if temporary_path is not None:
            try:
                temporary_path.unlink(missing_ok=True)
            except OSError:
                pass


def load_or_create_pilot_sample_positions(
    config: PilotConfig, *, input_sha256: str, create_if_missing: bool,
    expected_receipt_sha256: str,
) -> tuple[np.ndarray, str, Path]:
    """Load a pre-created vector only after checking its independent approved anchor.

    Kept under its historical name for call-site compatibility. Production
    workers may not create or regenerate the approved vector.
    """
    validate_sampling_frozen(config)
    if type(create_if_missing) is not bool:
        raise PilotExecutionError("create_if_missing must be a Boolean")
    if type(input_sha256) is not str or re.fullmatch(r"[0-9a-fA-F]{64}", input_sha256) is None:
        raise PilotExecutionError("sample-position provenance requires a valid Discovery input SHA-256")
    receipt, receipt_digest, _receipt_path = load_sample_anchor_receipt(
        config, expected_receipt_sha256=expected_receipt_sha256,
    )
    path = _repo_path(config.output_root).parent / PILOT_SAMPLE_POSITIONS_FILENAME
    expected_metadata = {
        "schema_id": PILOT_SAMPLE_POSITIONS_SCHEMA_ID,
        "experiment_id": config.experiment_id,
        "fit_scope": "DISCOVERY",
        "population_size": PILOT_DISCOVERY_POPULATION_SIZE,
        "sample_size": config.sample_size,
        "method": config.sampling_method,
        "seed": config.sampling_seed,
        "bit_generator": config.sampling_bit_generator,
        "replace": False,
        "preserve_order": True,
        "input_manifest_id": config.input_manifest_id,
        "input_sha256": input_sha256.lower(),
    }

    def read_existing() -> tuple[np.ndarray, str, Path]:
        try:
            document = json.loads(path.read_text(encoding="utf-8"))
        except Exception as exc:
            raise PilotExecutionError(f"existing shared sample-position artifact is unreadable: {exc}") from exc
        if (not isinstance(document, dict) or
                set(document) != set(expected_metadata) | {
                    "positions", "positions_sha256", "anchor_receipt_id", "anchor_receipt_sha256",
                } or
                any(type(document.get(key)) is not type(value) or document.get(key) != value
                    for key, value in expected_metadata.items())):
            raise PilotExecutionError("existing shared sample-position artifact provenance conflicts with approved config/input")
        if (document.get("anchor_receipt_id") != receipt["receipt_id"]
                or document.get("anchor_receipt_sha256") != receipt_digest):
            raise PilotExecutionError("sample-position artifact does not identify the verified independent receipt")
        raw_positions = document.get("positions")
        if (not isinstance(raw_positions, list) or len(raw_positions) != config.sample_size or
                any(type(position) is not int for position in raw_positions)):
            raise PilotExecutionError("existing shared sample-position artifact has invalid positions")
        positions = np.asarray(raw_positions, dtype=np.int64)
        if (len(np.unique(positions)) != config.sample_size or np.any(positions < 0) or
                np.any(positions >= PILOT_DISCOVERY_POPULATION_SIZE)):
            raise PilotExecutionError("existing shared sample-position artifact has duplicate or out-of-range positions")
        digest = sample_positions_sha256(positions)
        declared_digest = document.get("positions_sha256")
        if (type(declared_digest) is not str or declared_digest != digest
                or digest != receipt["ordered_positions_sha256"]):
            raise PilotExecutionError("sample-position digest conflicts with its artifact or independent approved receipt")
        return positions, digest, path

    if path.exists():
        return read_existing()
    reason = "approved receipt exists but the sample-position artifact is missing" if create_if_missing else "shared sample-position artifact is missing"
    raise PilotExecutionError(f"{reason}; refusing to regenerate outside the approved sample-preparation process")


def calculate_gamma_reference(discovery_numeric: np.ndarray, *, ddof: int) -> float:
    """Resolve approved gamma from full Discovery numeric columns only."""
    values = np.asarray(discovery_numeric)
    if values.ndim != 2 or values.shape[1] != len(NUMERICAL_FEATURES):
        raise PilotConfigurationError("gamma input must be the six numerical Discovery features")
    if values.dtype != np.dtype("float64") or not np.isfinite(values).all():
        raise PilotConfigurationError("gamma input must contain finite float64 values")
    if type(ddof) is not int or ddof != 0:
        raise PilotConfigurationError("gamma calculation requires methodology-confirmed population std ddof=0")
    result = 0.5 * float(np.std(values, axis=0, ddof=ddof).mean())
    if not math.isfinite(result) or result <= 0:
        raise PilotConfigurationError("resolved gamma_ref must be finite and positive")
    return result


def decompose_cost(
    numeric: np.ndarray,
    categorical: np.ndarray,
    labels: np.ndarray,
    numeric_centroids: np.ndarray,
    categorical_centroids: np.ndarray,
    gamma: float,
    *,
    reported_cost: float,
    rel_tol: float = COST_RECONCILIATION_REL_TOL,
    abs_tol: float = COST_RECONCILIATION_ABS_TOL,
) -> dict[str, Any]:
    """Compute and reconcile squared-numeric plus gamma-weighted mismatch cost."""
    xnum, xcat = np.asarray(numeric), np.asarray(categorical, dtype=object)
    y = np.asarray(labels)
    cnum, ccat = np.asarray(numeric_centroids), np.asarray(categorical_centroids, dtype=object)
    if xnum.ndim != 2 or xnum.shape[1] != 6 or xcat.shape != (len(xnum), 5):
        raise ValueError("cost decomposition expects N×6 numeric and N×5 categorical arrays")
    if y.shape != (len(xnum),) or cnum.ndim != 2 or cnum.shape[1] != 6 or ccat.shape != (len(cnum), 5):
        raise ValueError("cost decomposition labels/prototypes have inconsistent shapes")
    if not np.isfinite(xnum).all() or not np.isfinite(cnum).all():
        raise ValueError("cost decomposition numeric values must be finite")
    if not math.isfinite(gamma) or gamma < 0:
        raise ValueError("gamma must be finite and nonnegative")
    if len(xnum) == 0 or np.any(y < 0) or np.any(y >= len(cnum)):
        raise ValueError("cost decomposition requires nonempty rows and valid cluster labels")
    rows = np.arange(len(xnum))
    numeric_cost = float(np.square(xnum - cnum[y]).sum())
    mismatch_count = int(np.not_equal(xcat, ccat[y]).sum())
    categorical_cost = float(gamma * mismatch_count)
    combined = numeric_cost + categorical_cost
    if not math.isclose(combined, float(reported_cost), rel_tol=rel_tol, abs_tol=abs_tol):
        raise ValueError(
            f"cost decomposition mismatch: calculated {combined!r}, estimator reported {reported_cost!r}, "
            f"tolerance rel={rel_tol}, abs={abs_tol}"
        )
    return {
        "numeric_squared_distance_cost": numeric_cost,
        "categorical_mismatch_count": mismatch_count,
        "categorical_gamma_weighted_cost": categorical_cost,
        "reconstructed_total_cost": combined,
        "estimator_cost": float(reported_cost),
        "absolute_difference": abs(combined - float(reported_cost)),
        "relative_tolerance": rel_tol,
        "absolute_tolerance": abs_tol,
    }


def interpret_convergence(n_iter: int, max_iter: int, epoch_costs: Sequence[float]) -> dict[str, Any]:
    """Report public kmodes termination evidence without inferring convergence."""
    if type(n_iter) is not int or type(max_iter) is not int or n_iter < 0 or max_iter < 1:
        raise ValueError("iteration counts must be nonnegative integers and max_iter positive")
    costs = [float(value) for value in epoch_costs]
    if not costs or any(not math.isfinite(value) for value in costs):
        raise ValueError("epoch_costs must be a nonempty finite sequence")
    if len(costs) != n_iter + 1:
        raise ValueError("epoch_costs length must equal n_iter + 1 (initial cost plus each iteration)")
    if n_iter >= max_iter:
        status = "max_iter_boundary_reached_stop_reason_unavailable"
        note = "The iteration ceiling was reached or the package stop rule fired on its final permitted iteration; convergence is not established."
    else:
        status = "package_stopped_before_iteration_limit"
        note = "kmodes stopped before the limit; public attributes do not expose whether moves==0 or cost failed to decrease."
    return {
        "status": status,
        "converged": None,
        "n_iter": n_iter,
        "max_iter": max_iter,
        "epoch_costs": costs,
        "package_stop_rule": "stop if moves == 0 or ncost >= prior cost; otherwise continue until max_iter",
        "termination_interpretation": note,
    }


def fit_kprototypes_component(
    frame: pd.DataFrame,
    category_mapping: Mapping[str, Sequence[str]],
    run: PilotRunConfig,
    *,
    gamma_ref: float,
    gamma_std_ddof: int = 0,
    dataset_id: str,
    experiment_id: str,
    fit_scope: str = "SYNTHETIC",
    row_positions: Sequence[int] | np.ndarray | None = None,
    estimator_factory: Callable[..., Any] | None = None,
) -> KPrototypesFitOutput:
    """Fit one configured K-Prototypes run and validate every returned product.

    This component accepts an already prepared mixed representation. It never
    loads data, changes feature values, or writes artifacts. The estimator
    factory is injectable for synthetic unit tests; production worker calls
    resolve the installed ``kmodes.KPrototypes`` implementation.
    """
    validate_mixed_input(frame, category_mapping, CATEGORICAL_INDICES)
    if not isinstance(run, PilotRunConfig):
        raise PilotConfigurationError("run: expected a PilotRunConfig")
    if (type(run.run_id) is not str or not run.run_id or
            type(run.estimator_seed) is not int or run.estimator_seed < 0 or
            type(run.n_clusters) is not int or run.n_clusters < 2 or
            run.init != "Cao" or type(run.n_init) is not int or run.n_init != 1 or
            type(run.n_jobs) is not int or run.n_jobs != 1 or
            type(run.max_iter) is not int or run.max_iter < 1):
        raise PilotConfigurationError("run: invalid or unsupported K-Prototypes parameters")
    multiplier = validate_gamma_multiplier(run.gamma_multiplier)
    if (run.estimator_seed not in {20261109, 20261110} or run.n_clusters != 4 or
            run.init != "Cao" or run.n_init != 1 or run.n_jobs != 1 or
            run.max_iter != 50 or run.run_id != _run_id(run.estimator_seed, multiplier)):
        raise PilotConfigurationError("run: parameters do not match the approved six-configuration pilot matrix")
    if (isinstance(gamma_ref, bool) or not isinstance(gamma_ref, (int, float)) or
            not math.isfinite(float(gamma_ref)) or float(gamma_ref) <= 0):
        raise PilotConfigurationError("gamma_ref must be a finite positive number")
    if type(gamma_std_ddof) is not int or gamma_std_ddof != 0:
        raise PilotConfigurationError("gamma_std_ddof must match the approved population convention (0)")
    if type(dataset_id) is not str or not dataset_id.strip():
        raise PilotConfigurationError("dataset_id must be a non-empty string")
    if type(experiment_id) is not str or not experiment_id.strip():
        raise PilotConfigurationError("experiment_id must be a non-empty string")
    if type(fit_scope) is not str or fit_scope not in {"SYNTHETIC", "DISCOVERY"}:
        raise PilotConfigurationError("fit_scope must be exactly SYNTHETIC or DISCOVERY")

    if row_positions is None:
        positions = np.arange(len(frame), dtype=np.int64)
    else:
        positions = np.asarray(row_positions)
    if (positions.dtype != np.dtype("int64") or positions.ndim != 1 or
            len(positions) != len(frame) or np.any(positions < 0) or
            len(np.unique(positions)) != len(positions)):
        raise PilotExecutionError("row_positions must be unique nonnegative int64 positions aligned to the frame")

    estimator_matrix = prepare_estimator_input(frame)
    xnum = estimator_matrix.loc[:, list(NUMERICAL_FEATURES)].to_numpy(copy=True)
    xcat = estimator_matrix.loc[:, list(CATEGORICAL_FEATURES)].to_numpy(dtype=object, copy=True)
    resolved_gamma = float(gamma_ref) * multiplier
    try:
        if estimator_factory is None:
            from kmodes.kprototypes import KPrototypes
            estimator_factory = KPrototypes
        estimator = estimator_factory(
            n_clusters=run.n_clusters, init=run.init, n_init=run.n_init,
            n_jobs=run.n_jobs, max_iter=run.max_iter,
            random_state=run.estimator_seed, gamma=resolved_gamma,
        )
    except Exception as exc:
        raise PilotExecutionError(
            f"K-Prototypes initialization failed for run {run.run_id}: {type(exc).__name__}: {exc}"
        ) from exc
    started = time.perf_counter()
    try:
        estimator.fit(estimator_matrix, categorical=list(CATEGORICAL_INDICES))
    except Exception as exc:
        raise PilotExecutionError(
            f"K-Prototypes fit failed for run {run.run_id}: {type(exc).__name__}: {exc}"
        ) from exc
    fit_seconds = time.perf_counter() - started

    labels_raw = np.asarray(getattr(estimator, "labels_", None))
    if (labels_raw.ndim != 1 or len(labels_raw) != len(frame) or
            labels_raw.dtype.kind not in "iu" or labels_raw.dtype.kind == "b" or
            np.any(labels_raw < 0) or np.any(labels_raw >= run.n_clusters)):
        raise PilotExecutionError("K-Prototypes returned invalid or misaligned cluster labels")
    labels = labels_raw.astype(np.int64, copy=False)
    centers = np.asarray(getattr(estimator, "cluster_centroids_", None), dtype=object)
    if centers.shape != (run.n_clusters, len(FEATURE_ORDER)):
        raise PilotExecutionError("K-Prototypes returned prototypes with incorrect dimensions")
    # kmodes 0.12.2's public mixed-centroid property uses hstack and promotes
    # numeric entries to strings. Validate the native numeric centroid array
    # before conversion, then verify that the public serialization represents
    # those same values. The pinned package exposes the native pair here.
    encoded_centroids = getattr(estimator, "_enc_cluster_centroids", None)
    if (not isinstance(encoded_centroids, (tuple, list)) or len(encoded_centroids) != 2):
        raise PilotExecutionError("K-Prototypes native centroid components are unavailable")
    raw_numeric_centroids = np.asarray(encoded_centroids[0], dtype=object)
    if raw_numeric_centroids.shape != (run.n_clusters, len(NUMERICAL_FEATURES)):
        raise PilotExecutionError("K-Prototypes numeric prototype dimensions are incorrect")
    for row_index, row in enumerate(raw_numeric_centroids):
        for column_index, value in enumerate(row):
            if (isinstance(value, (bool, np.bool_)) or
                    not isinstance(value, (int, float, np.integer, np.floating))):
                raise PilotExecutionError(
                    f"K-Prototypes numeric prototype [{row_index},{column_index}] is not a numeric scalar"
                )
    try:
        numeric_centroids = np.asarray(raw_numeric_centroids, dtype=np.float64)
    except (TypeError, ValueError, OverflowError) as exc:
        raise PilotExecutionError("K-Prototypes returned non-numeric numeric prototypes") from exc
    categorical_centroids = centers[:, len(NUMERICAL_FEATURES):]
    if not np.isfinite(numeric_centroids).all():
        raise PilotExecutionError("K-Prototypes returned non-finite numeric prototypes")
    for row_index in range(run.n_clusters):
        for column_index in range(len(NUMERICAL_FEATURES)):
            try:
                public_value = float(centers[row_index, column_index])
            except (TypeError, ValueError, OverflowError) as exc:
                raise PilotExecutionError("K-Prototypes public numeric prototype is malformed") from exc
            if not math.isclose(public_value, float(numeric_centroids[row_index, column_index]),
                                rel_tol=0.0, abs_tol=0.0):
                raise PilotExecutionError("K-Prototypes public and native numeric prototypes disagree")
    for column, feature in enumerate(CATEGORICAL_FEATURES):
        allowed = set(category_mapping[feature])
        if any(type(value) is not str or value not in allowed
               for value in categorical_centroids[:, column]):
            raise PilotExecutionError(
                f"K-Prototypes returned an invalid {feature} prototype category"
            )

    n_iter = getattr(estimator, "n_iter_", None)
    if type(n_iter) is not int or not 1 <= n_iter <= run.max_iter:
        raise PilotExecutionError("K-Prototypes returned an invalid iteration count")
    epoch_costs = getattr(estimator, "epoch_costs_", None)
    try:
        convergence = interpret_convergence(n_iter, run.max_iter, epoch_costs)
    except (TypeError, ValueError) as exc:
        raise PilotExecutionError(f"K-Prototypes returned an invalid cost trace: {exc}") from exc
    cost_value = getattr(estimator, "cost_", None)
    if (isinstance(cost_value, bool) or not isinstance(cost_value, (int, float)) or
            not math.isfinite(float(cost_value)) or float(cost_value) < 0):
        raise PilotExecutionError("K-Prototypes returned an invalid final cost")
    final_epoch_cost = float(convergence["epoch_costs"][-1])
    if not math.isclose(
        final_epoch_cost, float(cost_value),
        rel_tol=COST_RECONCILIATION_REL_TOL,
        abs_tol=COST_RECONCILIATION_ABS_TOL,
    ):
        raise PilotExecutionError("K-Prototypes final epoch cost does not match cost_")
    actual_gamma = getattr(estimator, "gamma", None)
    if (isinstance(actual_gamma, (bool, np.bool_)) or
            not isinstance(actual_gamma, (int, float, np.integer, np.floating)) or
            not math.isfinite(float(actual_gamma)) or
            not math.isclose(float(actual_gamma), resolved_gamma,
                             rel_tol=GAMMA_CONSISTENCY_REL_TOL,
                             abs_tol=GAMMA_CONSISTENCY_ABS_TOL)):
        raise PilotExecutionError("K-Prototypes estimator gamma is malformed or inconsistent with resolved gamma")
    try:
        decomposition = decompose_cost(
            xnum, xcat, labels, numeric_centroids, categorical_centroids,
            float(actual_gamma), reported_cost=float(cost_value),
        )
    except (TypeError, ValueError, AttributeError) as exc:
        raise PilotExecutionError(f"K-Prototypes cost validation failed: {exc}") from exc

    cluster_counts = np.bincount(labels, minlength=run.n_clusters)
    counts = cluster_counts.astype(np.int64).tolist()
    occupied = int(np.count_nonzero(cluster_counts))
    assignments = pd.DataFrame({
        "sample_row_position": positions.copy(),
        "cluster_label": labels.copy(),
    })
    prototypes = {
        "feature_order": list(FEATURE_ORDER),
        "categorical_indices": list(CATEGORICAL_INDICES),
        "numeric_centroids": numeric_centroids.tolist(),
        "categorical_centroids": categorical_centroids.tolist(),
    }
    metadata = {
        "execution_outcome": "fit_completed" if occupied == run.n_clusters else "fit_completed_with_empty_clusters",
        "experiment_id": experiment_id,
        "run_id": run.run_id,
        "dataset_id": dataset_id,
        "algorithm": "KPrototypes",
        "fit_scope": fit_scope,
        "estimator": asdict(run),
        "initialization_provenance": {
            "configured_init": run.init,
            "actual_init_status": "not_observable_from_kmodes_public_attributes",
            "package_internal_fallback_possible": True,
            "fallback_details": (
                "kmodes 0.12.2 may retry initialization and internally fall back to random; "
                "the public fitted estimator does not expose a reliable actual-init/fallback flag."
            ),
        },
        "gamma_ref": float(gamma_ref),
        "gamma_formula": "0.5 * mean_j(std_j(Xnum))",
        "gamma_std_ddof": gamma_std_ddof,
        "gamma_multiplier": multiplier,
        "resolved_gamma": resolved_gamma,
        "estimator_gamma": float(actual_gamma),
        "feature_schema_id": P2DV_SCHEMA_ID,
        "feature_order": list(FEATURE_ORDER),
        "categorical_indices": list(CATEGORICAL_INDICES),
        "n_observations": int(len(frame)),
        "n_clusters": run.n_clusters,
        "cluster_counts": counts,
        "cluster_shares": (cluster_counts / len(frame)).tolist(),
        "occupied_cluster_count": occupied,
        "empty_cluster_count": run.n_clusters - occupied,
        "cost_": float(cost_value),
        "cost_decomposition": decomposition,
        "n_iter_": n_iter,
        "epoch_costs_": list(convergence["epoch_costs"]),
        "convergence": convergence,
        "fit_seconds": fit_seconds,
    }
    return KPrototypesFitOutput(estimator, assignments, prototypes, metadata)


def process_run_state(telemetry: Mapping[str, Any]) -> dict[str, Any]:
    """Fail closed unless all process, worker-memory and system-memory evidence passes."""
    if not isinstance(telemetry, Mapping):
        return {"run_process_status": "supervision_evidence_invalid",
                "supervision_evidence_error": "telemetry must be a mapping"}
    exit_status = telemetry.get("worker_exit_status")
    memory_status = telemetry.get("memory_cap_status")
    reaped = telemetry.get("worker_reaped")
    system_status = telemetry.get("system_memory_status")
    samples = telemetry.get("system_memory_samples")
    system_reason = telemetry.get("system_memory_termination_reason")

    system_evidence_valid = (
        system_status == "within_thresholds"
        and telemetry.get("system_memory_preflight_status") == "passed"
        and telemetry.get("system_memory_preflight_reason") is None
        and isinstance(samples, list)
        and telemetry.get("system_memory_error") is None
        and system_reason is None
        and type(telemetry.get("system_memory_warning")) is bool
    )
    preflight_seen = False
    periodic_seen = False
    expected_warning = False
    pressure_reason = None
    if isinstance(samples, list):
        for sample in samples:
            if not isinstance(sample, Mapping):
                system_evidence_valid = False
                continue
            if sample.get("stage") == "preflight":
                preflight_seen = True
            elif sample.get("stage") == "periodic":
                periodic_seen = True
            stamp = sample.get("timestamp_utc")
            timestamp_valid = False
            if type(stamp) is str:
                try:
                    parsed_stamp = datetime.fromisoformat(
                        stamp[:-1] + "+00:00" if stamp.endswith("Z") else stamp
                    )
                    timestamp_valid = (
                        parsed_stamp.tzinfo is not None
                        and parsed_stamp.utcoffset() == timezone.utc.utcoffset(parsed_stamp)
                    )
                except (TypeError, ValueError, OverflowError):
                    timestamp_valid = False
            evaluation = sample.get("evaluation")
            age = sample.get("monotonic_observation_age_seconds")
            if (sample.get("scope") != "system"
                    or sample.get("measurement_status") != "complete"
                    or not timestamp_valid
                    or sample.get("freshness_status") != "fresh"
                    or isinstance(age, bool) or not isinstance(age, (int, float))
                    or not math.isfinite(float(age)) or age < 0
                    or age > SYSTEM_MEMORY_MAX_AGE_SECONDS
                    or not isinstance(evaluation, Mapping)
                    or evaluation.get("measurement_status") != "complete"):
                system_evidence_valid = False
                continue
            available = evaluation.get("available_fraction")
            commit = evaluation.get("commit_utilization")
            if (isinstance(available, bool) or not isinstance(available, (int, float))
                    or not math.isfinite(float(available)) or not 0 <= available <= 1
                    or isinstance(commit, bool) or not isinstance(commit, (int, float))
                    or not math.isfinite(float(commit)) or not 0 <= commit <= 1):
                system_evidence_valid = False
                continue
            if commit >= SYSTEM_COMMIT_WARNING_FRACTION:
                expected_warning = True
            if commit >= SYSTEM_COMMIT_HARD_STOP_FRACTION:
                pressure_reason = "system_commit_pressure"
                system_evidence_valid = False
            elif available < MIN_AVAILABLE_RAM_FRACTION:
                pressure_reason = "system_available_memory_pressure"
                system_evidence_valid = False
            if evaluation.get("resource_status") != "within_thresholds":
                system_evidence_valid = False
    system_evidence_error = None
    if not preflight_seen:
        system_evidence_error = "required preflight system-memory observation is missing"
    elif not periodic_seen:
        system_evidence_error = "required periodic system-memory observation is missing"
    system_evidence_valid = system_evidence_valid and preflight_seen and periodic_seen
    if telemetry.get("system_memory_warning") is not expected_warning:
        system_evidence_valid = False

    worker_pressure = memory_status == "exceeded" or exit_status == "memory_cap_exceeded"
    if worker_pressure:
        run_status = "memory_cap_exceeded"
    elif pressure_reason is not None:
        run_status = pressure_reason
    elif exit_status != "success":
        run_status = exit_status or "exit_status_unavailable"
    elif memory_status != "enforced":
        run_status = "memory_monitoring_incomplete"
    elif telemetry.get("memory_cap_exceeded") is not False:
        run_status = "memory_monitoring_incomplete"
    elif (type(telemetry.get("memory_cap_bytes")) is not int
          or telemetry.get("memory_cap_bytes", 0) <= 0
          or type(telemetry.get("peak_working_set_bytes")) is not int
          or telemetry.get("peak_working_set_bytes", -1) < 0
          or telemetry.get("peak_working_set_bytes", 0) > telemetry.get("memory_cap_bytes", 0)
          or telemetry.get("memory_measurement_status") != "complete"
          or telemetry.get("peak_working_set_is_lifetime_complete") is not True):
        run_status = "memory_monitoring_incomplete"
    elif not system_evidence_valid:
        run_status = "system_memory_monitoring_incomplete"
    elif telemetry.get("worker_timed_out") is not False:
        run_status = "worker_timeout_or_timeout_evidence_missing"
    elif reaped is not True:
        run_status = "worker_cleanup_unresolved"
    elif telemetry.get("worker_cleanup_status") != "reaped":
        run_status = "worker_cleanup_unresolved"
    elif telemetry.get("termination_requested") is not False:
        run_status = "worker_termination_state_inconsistent"
    elif telemetry.get("cleanup_errors") != []:
        run_status = "worker_cleanup_error"
    elif telemetry.get("worker_exit_code") != 0:
        run_status = "worker_exit_code_inconsistent"
    else:
        run_status = "worker_succeeded_fit_result_required"
    preserved = dict(telemetry)
    preserved["run_process_status"] = run_status
    if system_evidence_error is not None:
        preserved["system_memory_evidence_error"] = system_evidence_error
    return preserved


def invoke_supervised_worker(
    command: Sequence[str], *, timeout_seconds: int, memory_cap_bytes: int,
    supervisor: Callable[..., Any] = supervise_process,
    system_memory_reader_factory: Callable[[], Any] | None = None,
    min_available_fraction: float = MIN_AVAILABLE_RAM_FRACTION,
    inherit_stdin: bool = False,
) -> dict[str, Any]:
    """Single call-through to the committed process telemetry implementation."""
    result = supervisor(
        command,
        timeout_seconds=timeout_seconds,
        memory_cap_bytes=memory_cap_bytes,
        memory_reader_factory=WindowsProcessMemoryReader,
        system_memory_reader_factory=(system_memory_reader_factory or WindowsSystemMemoryReader),
        min_available_fraction=min_available_fraction,
        commit_warning_fraction=SYSTEM_COMMIT_WARNING_FRACTION,
        commit_hard_stop_fraction=SYSTEM_COMMIT_HARD_STOP_FRACTION,
        system_memory_max_age_seconds=SYSTEM_MEMORY_MAX_AGE_SECONDS,
        inherit_stdin=inherit_stdin,
    )
    if hasattr(result, "to_dict"):
        return result.to_dict()
    if isinstance(result, Mapping):
        return dict(result)
    raise TypeError("process supervisor returned an unsupported telemetry result")


class MEMORYSTATUSEX(ctypes.Structure):
    _fields_ = [
        ("dwLength", wintypes.DWORD), ("dwMemoryLoad", wintypes.DWORD),
        ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
        ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
        ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
        ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
    ]


def windows_memory_status() -> dict[str, int]:
    """Read physical memory totals via GlobalMemoryStatusEx; no package needed."""
    if os.name != "nt":
        raise PilotExecutionError("resource preflight requires Windows GlobalMemoryStatusEx")
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.GlobalMemoryStatusEx.argtypes = [ctypes.POINTER(MEMORYSTATUSEX)]
    kernel32.GlobalMemoryStatusEx.restype = wintypes.BOOL
    status = MEMORYSTATUSEX()
    status.dwLength = ctypes.sizeof(status)
    if not kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
        raise PilotExecutionError(f"GlobalMemoryStatusEx failed (WinError {ctypes.get_last_error()})")
    return {"total_physical_bytes": int(status.ullTotalPhys), "available_physical_bytes": int(status.ullAvailPhys)}


def resolve_resource_limits(config: PilotConfig, memory_status: Mapping[str, int]) -> dict[str, int]:
    total = _strict_int(memory_status.get("total_physical_bytes"), "total_physical_bytes", minimum=1)
    available = _strict_int(memory_status.get("available_physical_bytes"), "available_physical_bytes", minimum=0)
    if available / total < config.min_available_ram_fraction:
        raise PilotExecutionError("available physical memory is below the configured pre-run floor")
    cap = min(config.worker_working_set_cap_bytes, int(total * config.max_physical_ram_fraction))
    if cap <= 0:
        raise PilotExecutionError("resolved worker working-set cap is not positive")
    return {"memory_cap_bytes": cap, "timeout_seconds": config.timeout_seconds}


def _json_write(path: Path, value: Any) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def validate_runtime_environment(
    config: PilotConfig,
    *,
    python_version: str | None = None,
    package_version_provider: Callable[[str], str] = importlib.metadata.version,
) -> dict[str, Any]:
    """Require the reviewed environment; never install or upgrade dependencies."""
    actual_python = platform.python_version() if python_version is None else python_version
    if actual_python != config.python_version:
        raise PilotExecutionError(
            f"Python version mismatch: expected {config.python_version}, got {actual_python}"
        )
    packages = {name: package_version_provider(name) for name, _ in config.package_versions}
    expected = dict(config.package_versions)
    mismatched = {name: (expected[name], packages[name]) for name in expected if expected[name] != packages[name]}
    if mismatched:
        raise PilotExecutionError(f"package version mismatch: {mismatched}")
    return {"python": actual_python, "packages": packages}


def _canonical_source_paths(
    root: Path,
    config_relative: str,
    source_paths: Sequence[str],
) -> list[tuple[str, str]]:
    """Validate and sort the explicit source allowlist plus its config.

    Paths are canonical repository-relative POSIX strings. Symlinks, traversal,
    absolute paths, aliases, duplicates, and non-files are rejected so the
    manifest has one unambiguous name for each exact byte sequence.
    """
    if isinstance(source_paths, (str, bytes)) or not isinstance(source_paths, Sequence):
        raise PilotExecutionError("execution source allowlist must be a sequence of relative paths")

    normalized: list[str] = []
    seen: set[str] = set()
    for relative in source_paths:
        if type(relative) is not str or not relative or "\\" in relative or ":" in relative:
            raise PilotExecutionError("execution source allowlist contains a malformed path")
        pure = PurePosixPath(relative)
        if (pure.is_absolute() or pure.as_posix() != relative
                or any(part in {"", ".", ".."} for part in relative.split("/"))):
            raise PilotExecutionError(f"execution source path is not canonical and repository-relative: {relative}")
        folded = relative.casefold()
        if folded in seen:
            raise PilotExecutionError(f"execution source allowlist contains a duplicate or ambiguous path: {relative}")
        seen.add(folded)
        normalized.append(relative)

    config_folded = config_relative.casefold()
    if config_folded in seen:
        raise PilotExecutionError("execution config is duplicated in the source allowlist")

    entries = [(relative, "source") for relative in normalized]
    entries.append((config_relative, "configuration"))
    entries.sort(key=lambda item: item[0])

    for relative, _role in entries:
        candidate = root.joinpath(*relative.split("/"))
        current = root
        try:
            for part in relative.split("/"):
                current = current / part
                if current.is_symlink():
                    raise PilotExecutionError(f"execution source path uses a symlink: {relative}")
                current.resolve(strict=True).relative_to(root)
            if not candidate.is_file():
                raise PilotExecutionError(f"execution source path is not a regular file: {relative}")
        except PilotExecutionError:
            raise
        except Exception as exc:
            raise PilotExecutionError(f"execution source file is unavailable or unsafe: {relative}: {exc}") from exc

    return entries


def _resolve_configuration_path_without_symlinks(
    root: Path,
    config_path: str | Path,
) -> tuple[Path, str]:
    """Validate the supplied config path lexically before resolving it."""
    try:
        supplied = Path(config_path)
    except (TypeError, ValueError) as exc:
        raise PilotExecutionError("execution config path is malformed") from exc
    if ".." in supplied.parts:
        raise PilotExecutionError("execution config path must not contain traversal components")

    original_absolute = supplied if supplied.is_absolute() else Path.cwd() / supplied
    try:
        relative = original_absolute.relative_to(root)
    except ValueError as exc:
        raise PilotExecutionError("execution config must be inside the repository source bundle") from exc
    if not relative.parts or any(part in {"", ".", ".."} for part in relative.parts):
        raise PilotExecutionError("execution config path is not canonical and repository-relative")

    current = root
    try:
        for part in relative.parts:
            current = current / part
            if current.is_symlink():
                raise PilotExecutionError(f"execution config path uses a symlink: {relative.as_posix()}")
        # Resolve only after checking the original path's full component chain.
        resolved = current.resolve(strict=True)
        resolved.relative_to(root)
        if not resolved.is_file():
            raise PilotExecutionError("execution config path is not a regular file")
    except PilotExecutionError:
        raise
    except Exception as exc:
        raise PilotExecutionError(f"execution config path is unavailable or unsafe: {exc}") from exc

    return resolved, relative.as_posix()


def build_execution_source_identity(
    config_path: str | Path,
    runtime_environment: Mapping[str, Any],
    *,
    configuration_document: Mapping[str, Any] | None = None,
    repo_root: str | Path = ROOT,
    source_paths: Sequence[str] = SOURCE_IDENTITY_FILES,
    git_command_runner: Callable[..., Any] | None = None,
) -> dict[str, Any]:
    """Fingerprint explicitly listed executable inputs plus Git state.

    `execution_worktree_state` is scoped to this declared execution file set;
    unrelated worktree paths are deliberately not hashed into the source bundle.
    """
    root = Path(repo_root).resolve()
    config, config_relative = _resolve_configuration_path_without_symlinks(root, config_path)
    paths = _canonical_source_paths(root, config_relative, source_paths)
    source_relative_paths = [relative for relative, _role in paths]
    file_entries = []
    for relative, role in paths:
        candidate = root / Path(relative)
        try:
            payload = candidate.read_bytes()
        except Exception as exc:
            raise PilotExecutionError(f"execution source file is unavailable: {relative}: {exc}") from exc
        file_entries.append({
            "path": relative,
            "sha256": hashlib.sha256(payload).hexdigest(),
            "role": role,
        })
    try:
        run_git = git_command_runner or subprocess.run
        head = run_git(
            ["git", "rev-parse", "HEAD"], cwd=root, check=True,
            capture_output=True, text=True, encoding="utf-8",
        ).stdout.strip()
        status = run_git(
            ["git", "status", "--porcelain", "--untracked-files=all", "--", *source_relative_paths],
            cwd=root, check=True, capture_output=True, text=True, encoding="utf-8",
        ).stdout
    except Exception as exc:
        raise PilotExecutionError(f"cannot establish execution Git identity: {type(exc).__name__}: {exc}") from exc
    if re.fullmatch(r"[0-9a-fA-F]{40}|[0-9a-fA-F]{64}", head) is None:
        raise PilotExecutionError("Git HEAD is malformed for execution source identity")
    if not isinstance(runtime_environment, Mapping) or set(runtime_environment) != {"python", "packages"}:
        raise PilotExecutionError("runtime environment is incomplete for source identity")
    if (type(runtime_environment.get("python")) is not str
            or not isinstance(runtime_environment.get("packages"), Mapping)
            or any(type(k) is not str or type(v) is not str
                   for k, v in runtime_environment["packages"].items())):
        raise PilotExecutionError("runtime environment contains malformed versions")
    if configuration_document is None:
        try:
            configuration_document = json.loads(config.read_text(encoding="utf-8"))
        except Exception as exc:
            raise PilotExecutionError(f"execution configuration is not valid JSON: {exc}") from exc
    if not isinstance(configuration_document, Mapping):
        raise PilotExecutionError("execution configuration identity must be a mapping")
    configuration_document_sha256 = hashlib.sha256(
        _canonical_json_bytes(configuration_document)
    ).hexdigest()
    payload = {
        "schema_id": SOURCE_IDENTITY_SCHEMA_ID,
        "schema_version": 1,
        "git_head": head.lower(),
        "execution_worktree_state": "dirty" if status else "clean",
        "execution_status_sha256": hashlib.sha256(status.encode("utf-8")).hexdigest(),
        "execution_files": file_entries,
        "configuration_path": config_relative,
        "configuration_sha256": next(
            entry["sha256"] for entry in file_entries if entry["path"] == config_relative
        ),
        "configuration_document_sha256": configuration_document_sha256,
        "runtime_environment": {
            "python": runtime_environment["python"],
            "packages": dict(sorted(runtime_environment["packages"].items())),
        },
    }
    return {**payload, "source_bundle_sha256": hashlib.sha256(_canonical_json_bytes(payload)).hexdigest()}


def validate_source_identity(identity: Any) -> dict[str, Any]:
    if not isinstance(identity, dict):
        raise PilotExecutionError("source identity must be a JSON object")
    required = {
        "schema_id", "schema_version", "git_head", "execution_worktree_state",
        "execution_status_sha256", "execution_files", "configuration_path",
        "configuration_sha256", "configuration_document_sha256", "runtime_environment",
        "source_bundle_sha256",
    }
    if set(identity) != required:
        raise PilotExecutionError("source identity has missing or unexpected fields")
    if (identity.get("schema_id") != SOURCE_IDENTITY_SCHEMA_ID
            or type(identity.get("schema_version")) is not int or identity["schema_version"] != 1
            or type(identity.get("git_head")) is not str
            or re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", identity["git_head"]) is None
            or identity.get("execution_worktree_state") not in {"clean", "dirty"}
            or type(identity.get("configuration_path")) is not str
            or not identity["configuration_path"]):
        raise PilotExecutionError("source identity metadata is malformed")
    for field in (
        "execution_status_sha256", "configuration_sha256", "configuration_document_sha256",
        "source_bundle_sha256",
    ):
        if type(identity.get(field)) is not str or re.fullmatch(r"[0-9a-f]{64}", identity[field]) is None:
            raise PilotExecutionError(f"source identity {field} is malformed")
    files = identity.get("execution_files")
    if (not isinstance(files, list) or not files
            or any(not isinstance(item, dict) or set(item) != {"path", "sha256", "role"}
                   or type(item.get("path")) is not str
                   or type(item.get("sha256")) is not str
                   or re.fullmatch(r"[0-9a-f]{64}", item["sha256"]) is None
                   or item.get("role") not in {"source", "configuration"} for item in files)
            or [item["path"] for item in files] != sorted({item["path"] for item in files})):
        raise PilotExecutionError("source identity execution file manifest is malformed")
    file_paths = [item["path"] for item in files]
    if any(
        "\\" in path
        or ":" in path
        or PurePosixPath(path).is_absolute()
        or PurePosixPath(path).as_posix() != path
        or any(part in {"", ".", ".."} for part in path.split("/"))
        for path in file_paths
    ) or len({path.casefold() for path in file_paths}) != len(file_paths):
        raise PilotExecutionError("source identity contains an unsafe or ambiguous file path")
    configuration_entries = [item for item in files if item["role"] == "configuration"]
    if (len(configuration_entries) != 1
            or configuration_entries[0]["path"] != identity["configuration_path"]
            or configuration_entries[0]["sha256"] != identity["configuration_sha256"]):
        raise PilotExecutionError("source identity configuration digest is inconsistent")
    environment = identity.get("runtime_environment")
    if (not isinstance(environment, dict) or set(environment) != {"python", "packages"}
            or type(environment.get("python")) is not str
            or not isinstance(environment.get("packages"), dict)
            or any(type(key) is not str or type(value) is not str
                   for key, value in environment["packages"].items())):
        raise PilotExecutionError("source identity runtime environment is malformed")
    payload = {key: value for key, value in identity.items() if key != "source_bundle_sha256"}
    expected_digest = hashlib.sha256(_canonical_json_bytes(payload)).hexdigest()
    if expected_digest != identity["source_bundle_sha256"]:
        raise PilotExecutionError("source identity source-bundle digest is inconsistent")
    return dict(identity)


def verify_execution_source_identity(
    expected: Any,
    config_path: str | Path,
    runtime_environment: Mapping[str, Any],
    *,
    configuration_document: Mapping[str, Any] | None = None,
    repo_root: str | Path = ROOT,
    source_paths: Sequence[str] = SOURCE_IDENTITY_FILES,
    git_command_runner: Callable[..., Any] | None = None,
) -> dict[str, Any]:
    expected_identity = validate_source_identity(expected)
    observed = build_execution_source_identity(
        config_path, runtime_environment, configuration_document=configuration_document,
        repo_root=repo_root,
        source_paths=source_paths, git_command_runner=git_command_runner,
    )
    if observed != expected_identity:
        raise PilotExecutionError("execution source/configuration changed after provenance capture")
    return observed


def _repo_path(relative: str) -> Path:
    path = (ROOT / relative).resolve()
    try:
        path.relative_to(ROOT.resolve())
    except ValueError as exc:
        raise PilotConfigurationError(f"configured path escapes repository: {relative}") from exc
    return path


def _assert_output_absent(path: Path) -> None:
    if path.exists():
        raise PilotExecutionError(f"refusing to overwrite existing run output: {path}")


def _manifest_checksum(manifest: Mapping[str, Any], artifact_key: str) -> str:
    """Return a syntactically valid SHA-256 from the actual P2-DV manifest schema."""
    checksums = manifest.get("sha256_approved_discovery_validation_outputs_only")
    if not isinstance(checksums, Mapping) or artifact_key not in checksums:
        raise PilotExecutionError(f"P2-DV manifest lacks checksum entry for {artifact_key}")
    value = checksums[artifact_key]
    if type(value) is not str or re.fullmatch(r"[0-9a-fA-F]{64}", value) is None:
        raise PilotExecutionError(f"P2-DV manifest checksum for {artifact_key} is malformed")
    return value.lower()


def _expected_discovery_provenance(config: PilotConfig) -> tuple[dict[str, Any], dict[str, list[str]], str, str]:
    """Read and verify the approved Discovery manifest and frozen vocabulary metadata."""
    try:
        manifest = json.loads(_repo_path(config.input_manifest_path).read_text(encoding="utf-8"))
    except Exception as exc:
        raise PilotExecutionError(f"cannot read P2-DV provenance manifest: {exc}") from exc
    if (not isinstance(manifest, dict) or manifest.get("manifest_id") != config.input_manifest_id or
            manifest.get("status") != "validated" or manifest.get("output_version") != "v2"):
        raise PilotExecutionError("P2-DV manifest is not the configured validated v2 source")
    if manifest.get("categorical_vocabulary_source") != P2DV_VOCABULARY_SOURCE:
        raise PilotExecutionError("P2-DV manifest does not identify the Discovery-frozen category vocabulary")
    input_hash = _manifest_checksum(manifest, P2DV_MIXED_CHECKSUM_KEY)
    mapping_hash = _manifest_checksum(manifest, P2DV_MAPPING_CHECKSUM_KEY)
    mapping_path = _repo_path(config.mapping_path)
    if _sha256(mapping_path) != mapping_hash:
        raise PilotExecutionError("Discovery category mapping checksum does not match the validated P2-DV manifest")
    try:
        mapping_doc = json.loads(mapping_path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise PilotExecutionError(f"cannot read Discovery category mapping JSON: {exc}") from exc
    if (not isinstance(mapping_doc, dict) or mapping_doc.get("output_version") != "v2" or
            mapping_doc.get("fit_split") != "DISCOVERY" or mapping_doc.get("mapping_id") != P2DV_MAPPING_ID):
        raise PilotExecutionError("category mapping is not the approved Discovery-frozen v2 vocabulary")
    mapping = mapping_doc.get("categories")
    try:
        validate_category_mapping(mapping)
    except (RepresentationContractError, TypeError, ValueError) as exc:
        raise PilotExecutionError(f"Discovery category mapping is invalid: {exc}") from exc
    return manifest, mapping, input_hash, mapping_hash


def _finite_result_number(value: Any, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)):
        raise PilotExecutionError(f"worker result {name} must be a finite number")
    return float(value)


def validate_worker_result_contract(
    result: Mapping[str, Any], config: PilotConfig, run: PilotRunConfig, *,
    expected_input_sha256: str, expected_mapping_sha256: str,
    expected_sample_positions_sha256: str,
    expected_sample_anchor_receipt_sha256: str | None = None,
    expected_source_identity: Mapping[str, Any] | None = None,
) -> None:
    """Fail closed unless worker evidence matches this immutable selected run."""
    if not isinstance(result, Mapping):
        raise PilotExecutionError("worker result must be a JSON object")
    if (type(expected_sample_anchor_receipt_sha256) is not str
            or re.fullmatch(r"[0-9a-f]{64}", expected_sample_anchor_receipt_sha256) is None
            or not isinstance(expected_source_identity, Mapping)):
        raise PilotExecutionError("parent provenance anchors are missing or malformed")
    validated_source_identity = validate_source_identity(dict(expected_source_identity))
    scalar_expectations = {
        "experiment_id": config.experiment_id,
        "run_id": run.run_id,
        "fit_scope": "DISCOVERY",
        "sample_size": config.sample_size,
        "sample_method": config.sampling_method,
        "sample_seed": config.sampling_seed,
        "sample_order_preserved": config.preserve_sample_order,
        "gamma_formula": config.gamma_formula,
        "gamma_std_ddof": config.gamma_std_ddof,
        "gamma_multiplier": run.gamma_multiplier,
        "source_manifest_id": config.input_manifest_id,
        "input_sha256": expected_input_sha256,
        "mapping_sha256": expected_mapping_sha256,
        "sample_positions_sha256": expected_sample_positions_sha256,
        "sample_anchor_receipt_id": f"{config.experiment_id}:{expected_sample_positions_sha256}",
        "sample_anchor_receipt_sha256": expected_sample_anchor_receipt_sha256,
        "feature_order": list(config.feature_order),
        "categorical_indices": list(config.categorical_indices),
        "fit_status": "fit_completed",
    }
    for field, expected in scalar_expectations.items():
        actual = result.get(field)
        if type(actual) is not type(expected) or actual != expected:
            raise PilotExecutionError(f"worker result {field} does not match the selected run configuration")
    if result.get("source_identity") != validated_source_identity:
        raise PilotExecutionError("worker result source identity differs from the parent-captured identity")
    if result.get("environment") != validated_source_identity["runtime_environment"]:
        raise PilotExecutionError("worker result runtime environment differs from the validated source identity")
    if (any(type(value) is not str for value in result["feature_order"]) or
            any(type(value) is not int for value in result["categorical_indices"])):
        raise PilotExecutionError("worker result feature schema contains incorrectly typed values")
    if config.sampling_status != "FROZEN":
        raise PilotExecutionError("worker result cannot be accepted while the sampling policy is unresolved")
    estimator = result.get("estimator")
    if not isinstance(estimator, dict) or set(estimator) != set(asdict(run)):
        raise PilotExecutionError("worker result estimator configuration is incomplete or malformed")
    for field, expected in asdict(run).items():
        actual = estimator[field]
        if type(actual) is not type(expected) or actual != expected:
            raise PilotExecutionError(f"worker result estimator.{field} differs from the immutable run")
    gamma_ref = _finite_result_number(result.get("gamma_ref"), "gamma_ref")
    resolved_gamma = _finite_result_number(result.get("resolved_gamma"), "resolved_gamma")
    if gamma_ref <= 0 or resolved_gamma <= 0 or not math.isclose(
        resolved_gamma, gamma_ref * run.gamma_multiplier, rel_tol=1e-12, abs_tol=1e-12
    ):
        raise PilotExecutionError("worker result resolved gamma is inconsistent with gamma_ref and multiplier")
    estimator_gamma = _finite_result_number(result.get("estimator_gamma"), "estimator_gamma")
    if estimator_gamma <= 0 or not math.isclose(
        estimator_gamma, resolved_gamma,
        rel_tol=GAMMA_CONSISTENCY_REL_TOL, abs_tol=GAMMA_CONSISTENCY_ABS_TOL,
    ):
        raise PilotExecutionError("worker result estimator_gamma is inconsistent with resolved_gamma")
    if type(result.get("n_iter_")) is not int or not (1 <= result["n_iter_"] <= run.max_iter):
        raise PilotExecutionError("worker result n_iter_ is outside the selected estimator iteration limit")
    cost = _finite_result_number(result.get("cost_"), "cost_")
    if cost < 0:
        raise PilotExecutionError("worker result cost_ must be nonnegative")
    epochs = result.get("epoch_costs_")
    if (not isinstance(epochs, list) or len(epochs) != result["n_iter_"] + 1 or
            any(isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)) for value in epochs)):
        raise PilotExecutionError("worker result epoch_costs_ is invalid or inconsistent with n_iter_")
    convergence = result.get("convergence")
    if not isinstance(convergence, dict) or convergence.get("converged") is not None:
        raise PilotExecutionError("worker result convergence evidence is missing or overclaims convergence")
    if (type(convergence.get("n_iter")) is not int or convergence.get("n_iter") != result["n_iter_"] or
            type(convergence.get("max_iter")) is not int or convergence.get("max_iter") != run.max_iter or
            convergence.get("epoch_costs") != epochs):
        raise PilotExecutionError("worker result convergence trace conflicts with estimator evidence")
    final_epoch_cost = _finite_result_number(epochs[-1], "epoch_costs_[-1]")
    if not math.isclose(final_epoch_cost, cost,
                        rel_tol=COST_RECONCILIATION_REL_TOL,
                        abs_tol=COST_RECONCILIATION_ABS_TOL):
        raise PilotExecutionError("worker result final epoch cost is inconsistent with cost_")
    counts = result.get("cluster_counts")
    if (not isinstance(counts, list) or len(counts) != run.n_clusters or
            any(type(value) is not int or value < 0 for value in counts) or sum(counts) != config.sample_size):
        raise PilotExecutionError("worker result cluster_counts must match k and sum to sample_size")
    occupied = result.get("occupied_cluster_count")
    if type(occupied) is not int or occupied != sum(value > 0 for value in counts):
        raise PilotExecutionError("worker result occupied_cluster_count conflicts with cluster_counts")
    decomposition = result.get("cost_decomposition")
    if not isinstance(decomposition, dict):
        raise PilotExecutionError("worker result cost decomposition is missing")
    numeric_cost = _finite_result_number(decomposition.get("numeric_squared_distance_cost"), "numeric_squared_distance_cost")
    categorical_cost = _finite_result_number(decomposition.get("categorical_gamma_weighted_cost"), "categorical_gamma_weighted_cost")
    reconstructed = _finite_result_number(decomposition.get("reconstructed_total_cost"), "reconstructed_total_cost")
    reported = _finite_result_number(decomposition.get("estimator_cost"), "estimator_cost")
    mismatch_count = decomposition.get("categorical_mismatch_count")
    if type(mismatch_count) is not int or mismatch_count < 0 or min(numeric_cost, categorical_cost, reconstructed, reported) < 0:
        raise PilotExecutionError("worker result cost decomposition contains invalid values")
    if (not math.isclose(numeric_cost + categorical_cost, reconstructed,
                         rel_tol=COST_RECONCILIATION_REL_TOL, abs_tol=COST_RECONCILIATION_ABS_TOL) or
            not math.isclose(categorical_cost, mismatch_count * resolved_gamma,
                             rel_tol=COST_RECONCILIATION_REL_TOL, abs_tol=COST_RECONCILIATION_ABS_TOL) or
            not math.isclose(reconstructed, reported, rel_tol=COST_RECONCILIATION_REL_TOL,
                             abs_tol=COST_RECONCILIATION_ABS_TOL) or
            not math.isclose(reported, cost, rel_tol=COST_RECONCILIATION_REL_TOL,
                             abs_tol=COST_RECONCILIATION_ABS_TOL)):
        raise PilotExecutionError("worker result cost decomposition does not reconcile with cost_")


REQUIRED_WORKER_ARTIFACTS = (
    "model.joblib", "prototypes.json", "sample_assignments.parquet", "worker_result.json",
    WORKER_OPERATOR_CONFIRMATION_FILENAME, WORKER_OPERATOR_CONFIRMATION_CONSUMED_FILENAME,
)


def validate_worker_artifacts(
    staging_dir: Path, config: PilotConfig, run: PilotRunConfig,
    worker_result: Mapping[str, Any], *, expected_mapping: Mapping[str, Sequence[str]],
    expected_positions: np.ndarray,
) -> dict[str, str]:
    """Validate worker products without deserializing its model artifact."""
    for name in REQUIRED_WORKER_ARTIFACTS:
        artifact = staging_dir / name
        if not artifact.is_file() or artifact.stat().st_size <= 0:
            raise PilotExecutionError(f"required worker artifact is missing or empty: {name}")
    model_path = staging_dir / "model.joblib"
    model_hash = _sha256(model_path)
    declared_model_hash = worker_result.get("model_sha256")
    if (type(declared_model_hash) is not str or re.fullmatch(r"[0-9a-fA-F]{64}", declared_model_hash) is None or
            declared_model_hash.lower() != model_hash):
        raise PilotExecutionError("model.joblib SHA-256 is missing, malformed, or mismatched")

    try:
        prototypes = json.loads((staging_dir / "prototypes.json").read_text(encoding="utf-8"))
    except Exception as exc:
        raise PilotExecutionError(f"prototypes.json is invalid JSON: {exc}") from exc
    if not isinstance(prototypes, dict) or set(prototypes) != {
        "feature_order", "categorical_indices", "numeric_centroids", "categorical_centroids",
    }:
        raise PilotExecutionError("prototypes.json has missing or unexpected fields")
    if (not isinstance(prototypes["feature_order"], list) or
            any(type(value) is not str for value in prototypes["feature_order"]) or
            not isinstance(prototypes["categorical_indices"], list) or
            any(type(value) is not int for value in prototypes["categorical_indices"]) or
            prototypes["feature_order"] != list(config.feature_order) or
            prototypes["categorical_indices"] != list(config.categorical_indices)):
        raise PilotExecutionError("prototype feature schema does not match the selected representation")
    numeric = prototypes["numeric_centroids"]
    categorical = prototypes["categorical_centroids"]
    if (not isinstance(numeric, list) or len(numeric) != run.n_clusters or
            any(not isinstance(row, list) or len(row) != len(NUMERICAL_FEATURES) for row in numeric)):
        raise PilotExecutionError("numeric prototype dimensions must be k by six")
    if any(isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value))
           for row in numeric for value in row):
        raise PilotExecutionError("numeric prototypes must contain finite numeric values")
    if (not isinstance(categorical, list) or len(categorical) != run.n_clusters or
            any(not isinstance(row, list) or len(row) != len(CATEGORICAL_FEATURES) for row in categorical)):
        raise PilotExecutionError("categorical prototype dimensions must be k by five")
    for row_index, row in enumerate(categorical):
        for column_index, value in enumerate(row):
            feature = CATEGORICAL_FEATURES[column_index]
            if type(value) is not str or not value.strip() or value not in expected_mapping[feature]:
                raise PilotExecutionError(
                    f"categorical prototype [{row_index},{column_index}] is not in the Discovery vocabulary"
                )

    try:
        assignments = pd.read_parquet(staging_dir / "sample_assignments.parquet")
    except Exception as exc:
        raise PilotExecutionError(f"sample_assignments.parquet cannot be read: {exc}") from exc
    if list(assignments.columns) != ["sample_row_position", "cluster_label"]:
        raise PilotExecutionError("sample assignments must contain exactly sample_row_position, cluster_label")
    if len(assignments) != config.sample_size:
        raise PilotExecutionError(f"sample assignments must contain exactly {config.sample_size} rows")
    for column in ("sample_row_position", "cluster_label"):
        dtype = assignments[column].dtype
        if dtype != np.dtype("int64"):
            raise PilotExecutionError(f"sample assignments {column} must use int64, got {dtype}")
    positions = assignments["sample_row_position"].to_numpy(dtype=np.int64, copy=False)
    labels = assignments["cluster_label"].to_numpy(dtype=np.int64, copy=False)
    if len(np.unique(positions)) != len(positions):
        raise PilotExecutionError("sample assignment positions contain duplicates")
    if (expected_positions.shape != (config.sample_size,) or expected_positions.dtype != np.dtype("int64") or
            not np.array_equal(positions, expected_positions)):
        raise PilotExecutionError("sample assignment positions do not match the shared ordered Discovery vector")
    if np.any(labels < 0) or np.any(labels >= run.n_clusters):
        raise PilotExecutionError("sample assignments contain invalid cluster labels")
    observed_counts = np.bincount(labels, minlength=run.n_clusters).tolist()
    if observed_counts != worker_result.get("cluster_counts"):
        raise PilotExecutionError("sample assignment labels/counts conflict with worker_result.json")
    return {"model.joblib": model_hash}


def execute_selected_run(
    config: PilotConfig,
    run_id: str,
    *,
    authorized: bool,
    config_path: str | Path = DEFAULT_CONFIG_PATH,
    memory_status_reader: Callable[[], Mapping[str, int]] = windows_memory_status,
    supervisor: Callable[..., Any] = supervise_process,
    system_memory_reader_factory: Callable[[], Any] | None = None,
    sample_anchor_receipt_sha256: str | None = None,
    sample_source: str = "artifact",
    operator_approval: Mapping[str, Any] | None = None,
    experiment_staging_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Run one frozen configuration into experiment staging; never publish it alone."""
    validate_execution_authorization(authorized)
    validate_fit_scope(config.fit_scope)
    validate_sampling_frozen(config)
    if operator_approval is not None:
        raise PilotExecutionError(
            "preconstructed local operator approval cannot replace interactive confirmation"
        )
    if experiment_staging_dir is None:
        raise PilotExecutionError("single-run execution requires six-run experiment staging; use the experiment coordinator")
    if sample_source != "in_memory":
        raise PilotExecutionError("frozen six-run execution requires the explicit in-memory sample path")
    if (type(sample_anchor_receipt_sha256) is not str
            or re.fullmatch(r"[0-9a-fA-F]{64}", sample_anchor_receipt_sha256) is None):
        raise PilotExecutionError("execution requires the independently approved sample-anchor receipt SHA-256")
    if sample_source not in {"in_memory", "artifact"}:
        raise PilotExecutionError("execution requires explicit sample_source='in_memory' or 'artifact'")
    sample_anchor_receipt_sha256 = sample_anchor_receipt_sha256.lower()
    run = next((candidate for candidate in config.runs if candidate.run_id == run_id), None)
    if run is None:
        raise PilotConfigurationError(f"unknown pilot run ID: {run_id}")
    output_root = _repo_path(config.output_root).resolve()
    experiment_stage = Path(experiment_staging_dir).resolve()
    if output_root not in experiment_stage.parents or not experiment_stage.is_dir():
        raise PilotExecutionError("run staging must be an existing child of the configured output root")
    _source_manifest, expected_mapping, expected_input_hash, expected_mapping_hash = _expected_discovery_provenance(config)
    anchor_receipt, verified_anchor_sha256, anchor_path = load_sample_anchor_receipt(
        config, expected_receipt_sha256=sample_anchor_receipt_sha256,
    )
    positions_path: Path | None
    if sample_source == "in_memory":
        positions, positions_hash = generate_anchored_sample_positions_in_memory(
            config, anchor_receipt, expected_receipt_sha256=verified_anchor_sha256,
        )
        positions_path = None
    else:
        positions, positions_hash, positions_path = load_or_create_pilot_sample_positions(
            config, input_sha256=expected_input_hash, create_if_missing=False,
            expected_receipt_sha256=sample_anchor_receipt_sha256,
        )
    if positions_hash != anchor_receipt["ordered_positions_sha256"]:
        raise PilotExecutionError("preflight sample vector differs from the independently approved receipt")
    operator_approval = request_local_operator_approval(
        config, receipt_sha256=verified_anchor_sha256, positions_sha256=positions_hash,
        sample_source=sample_source,
    )
    runtime_environment = validate_runtime_environment(config)
    source_identity = build_execution_source_identity(
        config_path, runtime_environment, configuration_document=asdict(config),
    )
    resource_limits = resolve_resource_limits(config, memory_status_reader())
    final_dir = experiment_stage / run.run_id
    _assert_output_absent(final_dir)
    final_dir.parent.mkdir(parents=True, exist_ok=True)
    staging_dir = Path(tempfile.mkdtemp(prefix=f".{run.run_id}.staging-", dir=final_dir.parent))
    worker_script = ROOT / "scripts/experiments/general_clustering/stage4b_p2_bench_worker.py"
    command = [
        sys.executable, str(worker_script), "--execute", "--config", str(Path(config_path).resolve()),
        "--run-id", run.run_id, "--staging-dir", str(staging_dir),
        "--sample-anchor-receipt-sha256", sample_anchor_receipt_sha256,
        "--source-identity-path", str(staging_dir / "source_identity.json"),
        "--sample-source", sample_source,
        "--expected-sample-positions-sha256", positions_hash,
        "--operator-approval-path", str(staging_dir / "operator_approval.json"),
    ]
    process_summary = None
    try:
        config_json = json.dumps(asdict(config), ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        config_sha256 = hashlib.sha256(config_json.encode("utf-8")).hexdigest()
        _json_write(staging_dir / "source_identity.json", source_identity)
        _json_write(staging_dir / "operator_approval.json", dict(operator_approval))
        _json_write(staging_dir / "run_config.json", {
            "config": asdict(config), "config_sha256": config_sha256,
            "selected_run": asdict(run),
            "source_identity_sha256": source_identity["source_bundle_sha256"],
            "sample_positions_source": sample_source,
            "operator_approval_id": operator_approval["approval_id"],
        })
        # Keep the owner interaction in the foreground coordinator. The child
        # receives only a run-bound, phrase-hash attestation and independently
        # recomputes every identity before it can load Discovery rows.
        worker_confirmation = request_worker_operator_confirmation(
            config, run, receipt_sha256=verified_anchor_sha256,
            positions_sha256=positions_hash,
        )
        confirmation_path = staging_dir / WORKER_OPERATOR_CONFIRMATION_FILENAME
        try:
            with confirmation_path.open("x", encoding="utf-8", newline="\n") as stream:
                stream.write(json.dumps(worker_confirmation, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
                stream.flush()
                os.fsync(stream.fileno())
        except Exception as exc:
            raise PilotExecutionError(f"worker confirmation could not be recorded once: {exc}") from exc
        try:
            telemetry = invoke_supervised_worker(
                command, timeout_seconds=resource_limits["timeout_seconds"],
                memory_cap_bytes=resource_limits["memory_cap_bytes"], supervisor=supervisor,
                system_memory_reader_factory=system_memory_reader_factory,
                min_available_fraction=config.min_available_ram_fraction,
                inherit_stdin=False,
            )
            process_summary = process_run_state(telemetry)
        except Exception as exc:
            process_summary = {
                "run_process_status": "telemetry_failure",
                "worker_exit_status": "telemetry_failure",
                "worker_exit_code": None,
                "worker_reaped": None,
                "worker_cleanup_status": "state_unknown",
                "termination_requested": None,
                "memory_cap_status": "incomplete",
                "memory_cap_exceeded": None,
                "system_memory_status": "incomplete",
                "system_memory_samples": [],
                "system_memory_termination_reason": "supervision_exception",
                "system_memory_error": f"{type(exc).__name__}: {exc}",
                "system_memory_warning": False,
                "system_memory_preflight_status": "unavailable",
                "system_memory_preflight_reason": "supervision_exception",
                "supervisor_exception": f"{type(exc).__name__}: {exc}",
                "cleanup_errors": [],
            }
        _json_write(staging_dir / "supervision.json", process_summary)
        if process_summary["run_process_status"] != "worker_succeeded_fit_result_required":
            return {**process_summary, "published": False, "staging_dir": str(staging_dir)}
        current_source_identity = build_execution_source_identity(
            config_path, runtime_environment, configuration_document=asdict(config),
        )
        if current_source_identity != source_identity:
            raise PilotExecutionError("execution source/configuration changed during supervised worker execution")
        worker_result_path = staging_dir / "worker_result.json"
        worker_result = json.loads(worker_result_path.read_text(encoding="utf-8"))
        receipt_after_worker, receipt_digest_after_worker, anchor_path_after_worker = load_sample_anchor_receipt(
            config, expected_receipt_sha256=sample_anchor_receipt_sha256,
        )
        if sample_source == "in_memory":
            positions_after_worker, positions_hash_after_worker = generate_anchored_sample_positions_in_memory(
                config, receipt_after_worker,
                expected_receipt_sha256=receipt_digest_after_worker,
                expected_positions_sha256=positions_hash,
            )
            positions_path_after_worker = None
        else:
            positions_after_worker, positions_hash_after_worker, positions_path_after_worker = load_or_create_pilot_sample_positions(
                config, input_sha256=expected_input_hash, create_if_missing=False,
                expected_receipt_sha256=sample_anchor_receipt_sha256,
            )
        if (receipt_after_worker != anchor_receipt or receipt_digest_after_worker != verified_anchor_sha256
                or positions_hash_after_worker != positions_hash or not np.array_equal(positions_after_worker, positions)
                or anchor_path_after_worker != anchor_path or positions_path_after_worker != positions_path):
            raise PilotExecutionError("sample anchor or ordered positions changed during worker execution")
        validate_worker_result_contract(
            worker_result, config, run, expected_input_sha256=expected_input_hash,
            expected_mapping_sha256=expected_mapping_hash,
            expected_sample_positions_sha256=positions_hash,
            expected_sample_anchor_receipt_sha256=verified_anchor_sha256,
            expected_source_identity=source_identity,
        )
        try:
            worker_confirmation = json.loads(
                (staging_dir / WORKER_OPERATOR_CONFIRMATION_FILENAME).read_text(encoding="utf-8")
            )
        except Exception as exc:
            raise PilotExecutionError(f"worker confirmation evidence is unavailable: {exc}") from exc
        worker_confirmation = validate_worker_operator_confirmation(
            worker_confirmation, config, run, receipt_sha256=verified_anchor_sha256,
            positions_sha256=positions_hash,
        )
        try:
            consumed = json.loads(
                (staging_dir / WORKER_OPERATOR_CONFIRMATION_CONSUMED_FILENAME).read_text(encoding="utf-8")
            )
        except Exception as exc:
            raise PilotExecutionError(f"worker did not record consuming its one-time confirmation: {exc}") from exc
        if consumed != {
            "schema_id": "stage4b_p2_worker_operator_confirmation_consumption_v1",
            "confirmation_id": worker_confirmation["confirmation_id"],
            "run_id": run.run_id,
        }:
            raise PilotExecutionError("worker confirmation consumption evidence differs from this run")
        if (worker_result.get("operator_approval_id") != operator_approval["approval_id"]
                or worker_result.get("sample_positions_source") != sample_source
                or worker_result.get("worker_operator_confirmation_id") != worker_confirmation["confirmation_id"]):
            raise PilotExecutionError("worker result operator approval or sampling source differs from parent")
        model_checksum = validate_worker_artifacts(
            staging_dir, config, run, worker_result, expected_mapping=expected_mapping,
            expected_positions=positions,
        )
        inventory = {
            path.name: _sha256(path)
            for path in sorted(staging_dir.iterdir())
            if path.is_file() and path.name != "run_manifest.json"
        }
        manifest = {
            "manifest_schema_id": "stage4b_p2_pilot_run_manifest_v2",
            "experiment_id": config.experiment_id,
            "run_id": run.run_id,
            "input_manifest_id": config.input_manifest_id,
            "input_sha256": expected_input_hash,
            "mapping_sha256": expected_mapping_hash,
            "model_sha256": model_checksum["model.joblib"],
            "sample_positions_sha256": positions_hash,
            "sample_positions_source": sample_source,
            "sample_positions_artifact_sha256": _sha256(positions_path) if positions_path is not None else None,
            "sample_anchor_receipt_id": anchor_receipt["receipt_id"],
            "sample_anchor_receipt_sha256": verified_anchor_sha256,
            "source_identity": source_identity,
            "source_bundle_sha256": source_identity["source_bundle_sha256"],
            "sample_positions_artifact": (None if positions_path is None else
                positions_path.relative_to(ROOT).as_posix()
                if positions_path.is_relative_to(ROOT) else str(positions_path)
            ),
            "operator_approval": dict(operator_approval),
            "operator_approval_id": operator_approval["approval_id"],
            "config_sha256": config_sha256,
            "process": process_summary,
            "fit_status": worker_result.get("fit_status", "unknown"),
            "convergence": worker_result.get("convergence", {}),
            "artifacts_sha256": inventory,
            "created_utc": _utc_now(),
        }
        _json_write(staging_dir / "run_manifest.json", manifest)
        _assert_output_absent(final_dir)
        staging_dir.rename(final_dir)
        return {
            **process_summary, "published": False, "run_staged": True,
            "run_dir": str(final_dir), "fit_status": manifest["fit_status"],
        }
    except Exception as exc:
        # Keep the run-specific staging directory for diagnosis; never publish
        # partial artifacts and never overwrite a prior run.
        return {
            **(process_summary or {}),
            "run_process_status": "output_failure",
            "error": f"{type(exc).__name__}: {exc}",
            "published": False,
            "staging_dir": str(staging_dir),
        }


def execute_six_run_experiment(
    config: PilotConfig,
    *,
    authorized: bool,
    sample_anchor_receipt_sha256: str,
    config_path: str | Path = DEFAULT_CONFIG_PATH,
    memory_status_reader: Callable[[], Mapping[str, int]] = windows_memory_status,
    supervisor: Callable[..., Any] = supervise_process,
    system_memory_reader_factory: Callable[[], Any] | None = None,
) -> dict[str, Any]:
    """Execute and atomically publish the frozen six-run experiment as one unit."""
    validate_execution_authorization(authorized)
    validate_fit_scope(config.fit_scope)
    validate_sampling_frozen(config)
    expected_runs = [
        (seed, multiplier)
        for seed in (20261109, 20261110)
        for multiplier in (0.5, 1.0, 2.0)
    ]
    observed_runs = [(run.estimator_seed, run.gamma_multiplier) for run in config.runs]
    if len(config.runs) != 6 or observed_runs != expected_runs:
        raise PilotConfigurationError(
            "experiment coordinator requires the exact ordered frozen seed/gamma Cartesian product"
        )
    for run in config.runs:
        if (run.run_id != _run_id(run.estimator_seed, run.gamma_multiplier)
                or run.n_clusters != 4 or run.init != "Cao" or run.n_init != 1
                or run.n_jobs != 1 or run.max_iter != 50):
            raise PilotConfigurationError("experiment coordinator received modified frozen run parameters")
    output_root = _repo_path(config.output_root)
    output_root.mkdir(parents=True, exist_ok=True)
    final_dir = output_root / f"{config.experiment_id}_six_run"
    _assert_output_absent(final_dir)
    experiment_stage = Path(tempfile.mkdtemp(
        prefix=f".{config.experiment_id}.six-run-staging-", dir=output_root,
    ))
    progress_path = experiment_stage / "experiment_progress.json"
    progress: dict[str, Any] = {
        "schema_id": "stage4b_p2_six_run_progress_v1",
        "experiment_id": config.experiment_id,
        "status": "running",
        "expected_run_ids": [run.run_id for run in config.runs],
        "completed_run_ids": [],
        "failed_run_id": None,
        "failure": None,
    }
    _json_write(progress_path, progress)
    run_results: list[dict[str, Any]] = []
    current_run_id: str | None = None
    try:
        for run in config.runs:
            current_run_id = run.run_id
            result = execute_selected_run(
                config, run.run_id, authorized=True, config_path=config_path,
                memory_status_reader=memory_status_reader, supervisor=supervisor,
                system_memory_reader_factory=system_memory_reader_factory,
                sample_anchor_receipt_sha256=sample_anchor_receipt_sha256,
                sample_source="in_memory", experiment_staging_dir=experiment_stage,
            )
            run_results.append(result)
            if result.get("run_staged") is True:
                progress["completed_run_ids"].append(run.run_id)
            else:
                progress.update(
                    status="failed", failed_run_id=run.run_id,
                    failure={
                        "run_process_status": result.get("run_process_status"),
                        "error": result.get("error"),
                        "staging_dir": result.get("staging_dir"),
                    },
                )
                _json_write(progress_path, progress)
                _json_write(experiment_stage / "experiment_failure.json", progress)
                return {
                    "published": False, "experiment_status": "failed",
                    "failed_run_id": run.run_id, "experiment_staging_dir": str(experiment_stage),
                    "run_results": run_results,
                }
            _json_write(progress_path, progress)

        manifest_paths = [experiment_stage / run.run_id / "run_manifest.json" for run in config.runs]
        if not all(path.is_file() for path in manifest_paths):
            raise PilotExecutionError("six-run experiment staging is missing a successful run manifest")
        documents = [json.loads(path.read_text(encoding="utf-8")) for path in manifest_paths]
        first = documents[0]
        source_digest = first.get("source_bundle_sha256")
        receipt_digest = first.get("sample_anchor_receipt_sha256")
        input_digest = first.get("input_sha256")
        mapping_digest = first.get("mapping_sha256")
        from .p2_manifest_audit import audit_six_run_manifests

        audit = audit_six_run_manifests(
            manifest_paths,
            expected_receipt_sha256=receipt_digest,
            expected_source_bundle_sha256=source_digest,
            config_path=config_path,
            expected_input_sha256=input_digest,
            expected_mapping_sha256=mapping_digest,
        )
        if audit.get("status") != "structurally_consistent" or audit.get("run_count") != 6:
            raise PilotExecutionError("six-run manifest audit did not accept the complete experiment")
        progress.update(status="validated", failed_run_id=None, failure=None)
        experiment_manifest = {
            "manifest_schema_id": "stage4b_p2_six_run_experiment_manifest_v1",
            "experiment_id": config.experiment_id,
            "status": "complete",
            "run_ids": [run.run_id for run in config.runs],
            "sample_positions_source": "in_memory",
            "sample_positions_sha256": audit["sample_positions_sha256"],
            "sample_anchor_receipt_id": audit["sample_anchor_receipt_id"],
            "sample_anchor_receipt_sha256": audit["sample_anchor_receipt_sha256"],
            "source_bundle_sha256": audit["source_bundle_sha256"],
            "input_manifest_id": audit["input_manifest_id"],
            "input_sha256": audit["input_sha256"],
            "mapping_sha256": audit["mapping_sha256"],
            "six_run_audit": audit,
            "run_manifest_sha256": {
                run.run_id: _sha256(experiment_stage / run.run_id / "run_manifest.json")
                for run in config.runs
            },
            "created_utc": _utc_now(),
        }
        _json_write(experiment_stage / "experiment_manifest.json", experiment_manifest)
        _json_write(progress_path, progress)
        _assert_output_absent(final_dir)
        experiment_stage.rename(final_dir)
        return {
            "published": True, "experiment_status": "complete",
            "experiment_dir": str(final_dir), "run_ids": experiment_manifest["run_ids"],
            "sample_positions_sha256": experiment_manifest["sample_positions_sha256"],
        }
    except BaseException as exc:
        interrupted = not isinstance(exc, Exception)
        progress.update(
            status="interrupted" if interrupted else "failed", failed_run_id=current_run_id,
            failure={"error": f"{type(exc).__name__}: {exc}"},
        )
        try:
            _json_write(progress_path, progress)
            _json_write(experiment_stage / "experiment_failure.json", progress)
        except Exception:
            pass
        if interrupted:
            raise
        return {
            "published": False, "experiment_status": "failed",
            "error": f"{type(exc).__name__}: {exc}",
            "experiment_staging_dir": str(experiment_stage),
            "run_results": run_results,
        }


def _load_discovery_inputs(config: PilotConfig) -> tuple[pd.DataFrame, dict[str, list[str]], dict[str, Any], str]:
    """Worker-only access to validated Discovery v2 artifacts; never loads keys."""
    manifest_path = _repo_path(config.input_manifest_path)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if not isinstance(manifest, dict) or manifest.get("manifest_id") != config.input_manifest_id or manifest.get("status") != "validated":
        raise PilotExecutionError("P2-DV manifest is not the approved validated Discovery source")
    if manifest.get("output_version") != "v2" or manifest.get("gamma_or_model_fit") is not False:
        # The currently committed manifest uses validation.gamma_or_model_fit.
        validation = manifest.get("validation", {})
        if manifest.get("output_version") != "v2" or validation.get("gamma_or_model_fit") is not False:
            raise PilotExecutionError("P2-DV manifest version or no-fit provenance check failed")
    data_path = _repo_path(config.input_path)
    expected_hash = _manifest_checksum(manifest, P2DV_MIXED_CHECKSUM_KEY)
    actual_hash = _sha256(data_path)
    if actual_hash != expected_hash:
        raise PilotExecutionError("Discovery mixed input checksum does not match the validated P2-DV manifest")
    if manifest.get("mixed_feature_order") != list(FEATURE_ORDER) or manifest.get("categorical_indices") != list(CATEGORICAL_INDICES):
        raise PilotExecutionError("P2-DV manifest representation schema mismatch")
    discovery_meta = manifest.get("authorized_splits", {}).get("DISCOVERY", {})
    if discovery_meta.get("expected_rows") != 463255 or discovery_meta.get("actual_rows") != 463255:
        raise PilotExecutionError("P2-DV manifest Discovery row-count provenance mismatch")
    mapping_path = _repo_path(config.mapping_path)
    expected_mapping_hash = _manifest_checksum(manifest, P2DV_MAPPING_CHECKSUM_KEY)
    if _sha256(mapping_path) != expected_mapping_hash:
        raise PilotExecutionError("Discovery category mapping checksum does not match the validated P2-DV manifest")
    mapping_doc = json.loads(mapping_path.read_text(encoding="utf-8"))
    if (not isinstance(mapping_doc, dict) or
            mapping_doc.get("output_version") != "v2" or
            mapping_doc.get("fit_split") != "DISCOVERY" or
            mapping_doc.get("mapping_id") != P2DV_MAPPING_ID or
            manifest.get("categorical_vocabulary_source") != P2DV_VOCABULARY_SOURCE):
        raise PilotExecutionError("category mapping must be the versioned Discovery-frozen P2-DV mapping")
    mapping = mapping_doc.get("categories")
    if not isinstance(mapping, dict):
        raise PilotExecutionError("Discovery category mapping artifact has invalid structure")
    validate_category_mapping(mapping)
    validate_transformation_metadata(manifest.get("transformations", {}))
    frame = pd.read_parquet(data_path)
    if len(frame) != 463255:
        raise PilotExecutionError("Discovery mixed representation row count must be 463,255")
    validate_mixed_input(frame, mapping, config.categorical_indices)
    return frame, mapping, manifest, actual_hash


def execute_worker(
    config_path: str | Path,
    run_id: str,
    staging_dir: str | Path,
    *,
    sample_anchor_receipt_sha256: str,
    source_identity_path: str | Path,
    sample_source: str = "artifact",
    expected_sample_positions_sha256: str | None = None,
    operator_approval_path: str | Path | None = None,
) -> dict[str, Any]:
    """Worker-only fit routine; synthetic tests replace its data and estimator dependencies."""
    config = load_pilot_config(config_path)
    validate_fit_scope(config.fit_scope)
    validate_sampling_frozen(config)
    runtime_environment = validate_runtime_environment(config)
    try:
        expected_source_identity = json.loads(Path(source_identity_path).read_text(encoding="utf-8"))
    except Exception as exc:
        raise PilotExecutionError(f"parent source identity is unavailable to worker: {exc}") from exc
    source_identity = verify_execution_source_identity(
        expected_source_identity, config_path, runtime_environment,
        configuration_document=asdict(config),
    )
    anchor_receipt, anchor_sha256, _anchor_path = load_sample_anchor_receipt(
        config, expected_receipt_sha256=sample_anchor_receipt_sha256,
    )
    if sample_source != "in_memory":
        raise PilotExecutionError("frozen worker execution requires the approved in-memory sample path")
    if (type(expected_sample_positions_sha256) is not str
            or re.fullmatch(r"[0-9a-f]{64}", expected_sample_positions_sha256) is None):
        raise PilotExecutionError("worker requires the parent's expected ordered sample digest")
    run = next((item for item in config.runs if item.run_id == run_id), None)
    if run is None:
        raise PilotConfigurationError(f"unknown pilot run ID: {run_id}")
    stage = Path(staging_dir).resolve()
    expected_parent = _repo_path(config.output_root).resolve()
    if expected_parent not in stage.parents or stage.name == run.run_id:
        raise PilotExecutionError("worker staging directory must be a child of the configured output root")

    positions, positions_hash = generate_anchored_sample_positions_in_memory(
        config, anchor_receipt, expected_receipt_sha256=anchor_sha256,
        expected_positions_sha256=expected_sample_positions_sha256,
    )
    if operator_approval_path is None:
        raise PilotExecutionError("worker requires the parent's local operator-approval record")
    try:
        operator_approval = json.loads(Path(operator_approval_path).read_text(encoding="utf-8"))
    except Exception as exc:
        raise PilotExecutionError(f"parent operator-approval record is unavailable: {exc}") from exc
    validate_local_operator_approval(
        operator_approval, config, receipt_sha256=anchor_sha256,
        positions_sha256=positions_hash, sample_source=sample_source,
    )
    confirmation_path = stage / WORKER_OPERATOR_CONFIRMATION_FILENAME
    consumed_path = stage / WORKER_OPERATOR_CONFIRMATION_CONSUMED_FILENAME
    if consumed_path.exists():
        raise PilotExecutionError("worker confirmation was already consumed; refusing replay")
    try:
        worker_confirmation = json.loads(confirmation_path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise PilotExecutionError(f"coordinator worker-confirmation evidence is unavailable: {exc}") from exc
    worker_confirmation = validate_worker_operator_confirmation(
        worker_confirmation, config, run, receipt_sha256=anchor_sha256,
        positions_sha256=positions_hash,
    )
    consumption = {
        "schema_id": "stage4b_p2_worker_operator_confirmation_consumption_v1",
        "confirmation_id": worker_confirmation["confirmation_id"],
        "run_id": run.run_id,
    }
    try:
        with consumed_path.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(json.dumps(consumption, ensure_ascii=False, sort_keys=True) + "\n")
            stream.flush()
            os.fsync(stream.fileno())
    except Exception as exc:
        raise PilotExecutionError(f"worker could not consume confirmation exactly once: {exc}") from exc
    if sample_source == "in_memory":
        frame, _mapping, manifest, input_hash = _load_discovery_inputs(config)
    numeric_full = frame.loc[:, list(NUMERICAL_FEATURES)].to_numpy(copy=False)
    gamma_ref = calculate_gamma_reference(numeric_full, ddof=config.gamma_std_ddof)
    sample = frame.iloc[positions].copy()
    fit = fit_kprototypes_component(
        sample, _mapping, run, gamma_ref=gamma_ref,
        gamma_std_ddof=config.gamma_std_ddof,
        dataset_id=f"p2_dv_v2:DISCOVERY:{input_hash}",
        experiment_id=config.experiment_id, fit_scope="DISCOVERY",
        row_positions=positions,
    )
    source_identity = verify_execution_source_identity(
        expected_source_identity, config_path, runtime_environment,
        configuration_document=asdict(config),
    )
    receipt_after_fit, receipt_sha_after_fit, _ = load_sample_anchor_receipt(
        config, expected_receipt_sha256=sample_anchor_receipt_sha256,
    )
    if (receipt_after_fit != anchor_receipt or receipt_sha_after_fit != anchor_sha256
            or positions_hash != anchor_receipt["ordered_positions_sha256"]):
        raise PilotExecutionError("sample anchor changed or conflicts with positions during worker execution")
    estimator = fit.estimator
    # A process return code of zero and an estimator fit completion do not by
    # themselves establish convergence; the package's exact stop predicate is
    # not exposed through its public estimator attributes.
    worker_result = {
        **fit.metadata,
        "fit_status": "fit_completed",
        "experiment_id": config.experiment_id,
        "run_id": run.run_id,
        "fit_scope": "DISCOVERY",
        "sample_size": int(len(sample)),
        "sample_seed": config.sampling_seed,
        "sample_method": config.sampling_method,
        "sample_order_preserved": config.preserve_sample_order,
        "gamma_formula": config.gamma_formula,
        "gamma_std_ddof": config.gamma_std_ddof,
        "feature_order": list(FEATURE_ORDER),
        "categorical_indices": list(CATEGORICAL_INDICES),
        "source_manifest_id": manifest["manifest_id"],
        "input_sha256": input_hash,
        "mapping_sha256": _manifest_checksum(manifest, P2DV_MAPPING_CHECKSUM_KEY),
        "sample_positions_sha256": positions_hash,
        "sample_positions_source": sample_source,
        "operator_approval_id": operator_approval["approval_id"],
        "worker_operator_confirmation_id": worker_confirmation["confirmation_id"],
        "sample_anchor_receipt_id": anchor_receipt["receipt_id"],
        "sample_anchor_receipt_sha256": anchor_sha256,
        "source_identity": source_identity,
        "environment": runtime_environment,
    }
    import joblib
    joblib.dump(estimator, stage / "model.joblib")
    worker_result["model_sha256"] = _sha256(stage / "model.joblib")
    fit.assignments.to_parquet(stage / "sample_assignments.parquet", index=False)
    _json_write(stage / "prototypes.json", fit.prototypes)
    _json_write(stage / "worker_result.json", worker_result)
    return worker_result


def main(argv: Sequence[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(description="P2-BENCH controlled runner (Discovery only)")
    parser.add_argument("--config", default=str(DEFAULT_CONFIG_PATH))
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--dry-run", action="store_true")
    modes.add_argument("--execute", action="store_true")
    parser.add_argument("--run-id")
    parser.add_argument("--sample-anchor-receipt-sha256")
    parser.add_argument("--sample-source", choices=("in_memory", "artifact"))
    args = parser.parse_args(argv)
    config = load_pilot_config(args.config)
    if args.dry_run:
        print(json.dumps(make_dry_run_plan(config), indent=2))
        return 0
    validate_execution_authorization(args.execute)
    if args.run_id:
        parser.error("independent frozen --run-id execution is disabled; --execute runs the complete six-run experiment")
    if not args.sample_anchor_receipt_sha256:
        parser.error("--execute requires --sample-anchor-receipt-sha256 from the approved external anchor record")
    if args.sample_source != "in_memory":
        parser.error("--execute requires --sample-source in_memory for the frozen six-run experiment")
    result = execute_six_run_experiment(
        config, authorized=True, config_path=args.config,
        sample_anchor_receipt_sha256=args.sample_anchor_receipt_sha256,
    )
    print(json.dumps(result, indent=2))
    return 0 if result.get("published") else 2
