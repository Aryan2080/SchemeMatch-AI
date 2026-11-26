"""Integrity metadata and fail-closed cache checks for Stage 2 aggregation.

Hashes in this module identify bytes relative to the supplied files. They do
not authenticate an operator, signer, approval, or historical execution.
Source/input hashes are best-effort disk observations, not proof of loaded
code identity or the exact bytes consumed by a parser.
"""
from __future__ import annotations

import hashlib
import importlib.metadata
import json
import os
import platform
import stat
import sys
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Any, Iterable, Mapping


MANIFEST_SCHEMA = "schememmatch.aggregation-artifact-provenance.v2"
RUN_SCHEMA = "schememmatch.aggregation-run-provenance.v1"
VALIDATION_POLICY_ID = "m2b_strict_numeric_tokens_v1"
PARSER_ID = "schememmatch_csv_parser_v1"
VALIDATOR_ID = "schememmatch.strict_numeric_series.v1"
PARQUET_METADATA_SCHEMA = "schememmatch.parquet-structure.v1"

# Reviewed execution dependency set for the current Stage 2 driver. Changes to
# this list require review; unrelated repository files are intentionally out.
SOURCE_IDENTITY_FILES = (
    "requirements.txt",
    "scripts/execute_aggregations.py",
    "src/schememmatch/__init__.py",
    "src/schememmatch/aggregation.py",
    "src/schememmatch/aggregation_provenance.py",
    "src/schememmatch/config.py",
    "src/schememmatch/io_utils.py",
    "src/schememmatch/logging_utils.py",
)

CACHE_HIT_VERIFIED = "CACHE_HIT_VERIFIED"
CACHE_REBUILD_REQUIRED = "CACHE_REBUILD_REQUIRED"
CACHE_REVALIDATION_REQUIRED = "CACHE_REVALIDATION_REQUIRED"
CACHE_PROVENANCE_INVALID = "CACHE_PROVENANCE_INVALID"


class ProvenanceError(ValueError):
    """Provenance data is malformed, incomplete, or inconsistent."""


class CacheProvenanceError(ProvenanceError):
    """An existing artifact cannot safely be reused as a cache hit."""

    def __init__(self, state: str, message: str):
        self.state = state
        super().__init__(f"{state}: {message}")


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def canonical_json_bytes(value: Any) -> bytes:
    """Return the canonical UTF-8 JSON representation used for digests."""
    try:
        text = json.dumps(
            value,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        )
    except (TypeError, ValueError) as exc:
        raise ProvenanceError(f"value is not canonical-JSON serializable: {exc}") from exc
    return text.encode("utf-8")


def canonical_sha256(value: Any) -> str:
    return hashlib.sha256(canonical_json_bytes(value)).hexdigest()


def sha256_file(path: Path, *, chunk_size: int = 1024 * 1024) -> str:
    path = Path(path)
    if type(chunk_size) is not int or chunk_size <= 0:
        raise ValueError("chunk_size must be a positive integer")
    try:
        mode = path.lstat().st_mode
    except OSError as exc:
        raise ProvenanceError(f"cannot stat artifact {path}: {exc}") from exc
    if stat.S_ISLNK(mode) or not stat.S_ISREG(mode):
        raise ProvenanceError(f"artifact must be a regular non-symlink file: {path}")
    digest = hashlib.sha256()
    try:
        with path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(chunk_size), b""):
                digest.update(chunk)
    except OSError as exc:
        raise ProvenanceError(f"cannot read artifact {path}: {exc}") from exc
    return digest.hexdigest()


def _safe_relative_path(root: Path, relative: str) -> tuple[str, Path]:
    if type(relative) is not str or not relative or "\\" in relative:
        raise ProvenanceError(f"invalid repository-relative path: {relative!r}")
    posix = PurePosixPath(relative)
    if posix.is_absolute() or any(part in ("", ".", "..") for part in posix.parts):
        raise ProvenanceError(f"unsafe repository-relative path: {relative!r}")
    normalized = posix.as_posix()
    root = Path(root).resolve(strict=True)
    target = root.joinpath(*posix.parts)
    cursor = root
    for part in posix.parts:
        cursor = cursor / part
        try:
            mode = cursor.lstat().st_mode
        except OSError as exc:
            raise ProvenanceError(f"missing/unreadable allowlisted path {normalized}: {exc}") from exc
        if _is_link_or_reparse_point(cursor):
            raise ProvenanceError(
                f"symlink/junction/reparse point is not allowed in repository path: {normalized}"
            )
    resolved = target.resolve(strict=True)
    try:
        resolved.relative_to(root)
    except ValueError as exc:
        raise ProvenanceError(f"source path escapes repository root: {normalized}") from exc
    if not resolved.is_file():
        raise ProvenanceError(f"source identity path is not a regular file: {normalized}")
    return normalized, resolved


def _is_link_or_reparse_point(path: Path) -> bool:
    """Detect links and Windows reparse points without following the entry."""
    try:
        entry_stat = Path(path).lstat()
    except OSError as exc:
        raise ProvenanceError(f"cannot inspect repository path component {path}: {exc}") from exc
    if stat.S_ISLNK(entry_stat.st_mode):
        return True
    is_junction = getattr(Path(path), "is_junction", None)
    if callable(is_junction):
        try:
            if is_junction():
                return True
        except OSError as exc:
            raise ProvenanceError(f"cannot inspect junction path component {path}: {exc}") from exc
    # FILE_ATTRIBUTE_REPARSE_POINT is stable in the Windows file-attribute API.
    attributes = getattr(entry_stat, "st_file_attributes", None)
    if attributes is not None and attributes & 0x400:
        return True
    if os.name == "nt" and attributes is None:
        raise ProvenanceError(f"Windows reparse-point status is unavailable for {path}")
    return False


def build_source_identity(
    repo_root: Path,
    *,
    git_head: str,
    worktree_dirty: bool,
    source_files: Iterable[str] = SOURCE_IDENTITY_FILES,
) -> dict[str, Any]:
    """Hash current disk bytes from a sorted allowlist (best-effort evidence only).

    This does not prove the bytes of already-imported code or the exact bytes
    consumed by a reader. Immutable snapshots/descriptor-bound reads are not
    implemented by this module.
    """
    if type(git_head) is not str or not git_head.strip():
        raise ProvenanceError("git_head is required")
    if type(worktree_dirty) is not bool:
        raise ProvenanceError("worktree_dirty must be boolean")
    normalized = []
    seen: set[str] = set()
    for item in source_files:
        rel, _ = _safe_relative_path(repo_root, item)
        if rel in seen:
            raise ProvenanceError(f"duplicate source identity path: {rel}")
        seen.add(rel)
        normalized.append(rel)
    if not normalized:
        raise ProvenanceError("source identity allowlist cannot be empty")
    entries = []
    for rel in sorted(normalized):
        _, path = _safe_relative_path(repo_root, rel)
        entries.append({"path": rel, "sha256": sha256_file(path)})
    bundle_digest = canonical_sha256(entries)
    files_by_path = {entry["path"]: entry["sha256"] for entry in entries}
    parser_digest = files_by_path.get("src/schememmatch/io_utils.py")
    if parser_digest is None:
        raise ProvenanceError("source allowlist must include src/schememmatch/io_utils.py")
    return {
        "identity_schema": "schememmatch.aggregation-source-identity.v1",
        "git_head": git_head,
        "worktree_dirty": worktree_dirty,
        "digest_algorithm": "sha256",
        "canonical_manifest": "UTF-8 JSON; object keys sorted; compact separators; allow_nan=false",
        "source_files": entries,
        "source_bundle_sha256": bundle_digest,
        "parser_identity": {"id": PARSER_ID, "source_sha256": parser_digest},
        "validator_identity": {
            "id": VALIDATOR_ID,
            "policy_id": VALIDATION_POLICY_ID,
            "source_sha256": parser_digest,
        },
    }


def configuration_identity(configuration: Mapping[str, Any]) -> dict[str, Any]:
    if not isinstance(configuration, Mapping) or not configuration:
        raise ProvenanceError("configuration must be a non-empty mapping")
    normalized = dict(configuration)
    return {"configuration": normalized, "sha256": canonical_sha256(normalized)}


def artifact_identity(path: Path, *, repo_root: Path, artifact_id: str) -> dict[str, Any]:
    if type(artifact_id) is not str or not artifact_id.strip():
        raise ProvenanceError("artifact_id is required")
    path = Path(path)
    root = Path(repo_root).resolve(strict=True)
    try:
        rel = path.absolute().relative_to(root).as_posix()
        rel, path = _safe_relative_path(root, rel)
    except (OSError, ValueError) as exc:
        raise ProvenanceError(f"artifact path is missing or outside repository root: {path}") from exc
    return {
        "artifact_id": artifact_id,
        "path": rel,
        "sha256": sha256_file(path),
        "size_bytes": path.stat().st_size,
    }


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ProvenanceError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def read_json_strict(path: Path) -> dict[str, Any]:
    try:
        sha256_file(path)
        payload = json.loads(
            Path(path).read_text(encoding="utf-8"), object_pairs_hook=_reject_duplicate_keys
        )
    except (OSError, UnicodeError, json.JSONDecodeError, ProvenanceError) as exc:
        raise ProvenanceError(f"cannot read provenance JSON {path}: {exc}") from exc
    if not isinstance(payload, dict):
        raise ProvenanceError("provenance JSON root must be an object")
    return payload


def artifact_manifest_path(artifact_path: Path) -> Path:
    artifact_path = Path(artifact_path)
    return artifact_path.with_name(artifact_path.name + ".provenance.json")


def _required_manifest_fields() -> tuple[str, ...]:
    return (
        "schema", "run_id", "created_at_utc", "stage_id", "artifact_id",
        "source_identity", "configuration", "inputs", "parents", "validation",
        "cache_disposition", "runtime", "output", "run_manifest_path",
    )


def parquet_structural_metadata(path: Path) -> dict[str, Any]:
    """Read footer/schema only; never materialize Parquet row data."""
    try:
        import pyarrow.parquet as pq

        metadata = pq.read_metadata(path)
        schema = pq.read_schema(path)
        pandas_metadata = schema.pandas_metadata or {}
        pandas_dtypes = {
            item["name"]: item.get("numpy_type")
            for item in pandas_metadata.get("columns", [])
            if item.get("name") in schema.names
        }
        return {
            "metadata_schema": PARQUET_METADATA_SCHEMA,
            "format": "parquet",
            "rows": int(metadata.num_rows),
            "columns": list(schema.names),
            "dtypes": pandas_dtypes,
            "arrow_schema": [
                {"name": field.name, "type": str(field.type), "nullable": bool(field.nullable)}
                for field in schema
            ],
        }
    except Exception as exc:
        raise ProvenanceError(f"cannot read Parquet structural metadata: {exc}") from exc


def _repo_file(root: Path, relative: str) -> tuple[str, Path]:
    """Resolve an existing repository file without following symlinks."""
    return _safe_relative_path(root, relative)


def _validate_validation_record(
    record: Mapping[str, Any], *, artifact_id: str, parents: list[str]
) -> None:
    status = record.get("status")
    if status == "passed":
        fields = record.get("validated_fields")
        evidence = record.get("field_evidence")
        if (record.get("success") is not True
                or record.get("policy_id") != VALIDATION_POLICY_ID
                or not isinstance(fields, list)
                or not isinstance(evidence, list)
                or record.get("observed_fields") != sorted(fields)
                or type(record.get("expected_row_count")) is not int
                or record.get("expected_row_count", 0) <= 0
                or record.get("observed_row_count") != record.get("expected_row_count")
                or type(record.get("expected_batch_count")) is not int
                or record.get("expected_batch_count", 0) <= 0
                or record.get("observed_unique_batch_count") != record.get("expected_batch_count")
                or not isinstance(record.get("reader_scope_id"), str)
                or not record.get("reader_scope_id")
                or not isinstance(record.get("source_ref"), str)
                or not record.get("source_ref")
                or not isinstance(record.get("scope_kind"), str)
                or not record.get("scope_kind")
                or sorted(fields) != sorted(item.get("field_name") for item in evidence if isinstance(item, dict))
                or len(evidence) != len(fields)
                or any(not isinstance(item, dict) or item.get("outcome") != "success"
                       or item.get("coverage") != "complete_reader_issued_scope"
                       or item.get("scope_id") != record.get("scope_id")
                       or item.get("reader_scope_id") != record.get("reader_scope_id")
                       or item.get("source_ref") != record.get("source_ref")
                       or item.get("scope_kind") != record.get("scope_kind")
                       or item.get("parent_reader_scope_id") != record.get("parent_reader_scope_id")
                       or item.get("expected_row_count") != record.get("expected_row_count")
                       or item.get("observed_row_count") != record.get("expected_row_count")
                       or item.get("expected_batch_count") != record.get("expected_batch_count")
                       or item.get("observed_unique_batch_count") != record.get("expected_batch_count")
                       or type(item.get("invocation_count")) is not int
                       or item["invocation_count"] < 1
                       or type(item.get("validated_element_count")) is not int
                       or item["validated_element_count"] < 1
                       or not isinstance(item.get("elements_per_invocation"), list)
                       or len(item["elements_per_invocation"]) != item.get("invocation_count")
                       or any(type(count) is not int or count <= 0
                              for count in item["elements_per_invocation"])
                       or sum(item["elements_per_invocation"]) != item.get("validated_element_count")
                       or item.get("validated_element_count") != record.get("expected_row_count")
                       for item in evidence)):
            raise ProvenanceError(f"strict validation evidence is incomplete: {artifact_id}")
    elif status == "not_applicable":
        if record.get("success") is not None or record.get("observed_fields") != []:
            raise ProvenanceError(f"not-applicable validation state is contradictory: {artifact_id}")
    elif status == "inherited":
        parent_evidence = record.get("parent_evidence")
        parent_ids = [item.get("artifact_id") for item in parent_evidence
                      if isinstance(item, dict)] if isinstance(parent_evidence, list) else []
        if (record.get("success") is not None
                or not isinstance(parent_evidence, list)
                or parent_ids != parents
                or len(parent_evidence) != len(parents)):
            raise ProvenanceError(f"inherited validation evidence is malformed: {artifact_id}")
        for item in parent_evidence:
            if item.get("status") not in ("passed", "inherited", "not_applicable"):
                raise ProvenanceError(f"inherited parent validation state is invalid: {artifact_id}")
            if item.get("status") == "passed" and (
                item.get("success") is not True
                or item.get("policy_id") != VALIDATION_POLICY_ID
            ):
                raise ProvenanceError(f"inherited strict parent evidence is invalid: {artifact_id}")
            if item.get("status") == "not_applicable" and item.get("success") is not None:
                raise ProvenanceError(f"inherited not-applicable evidence is contradictory: {artifact_id}")
    else:
        raise ProvenanceError(f"unsupported validation status: {artifact_id}")


def _verify_artifact_chain(
    manifest_path: Path,
    *,
    repo_root: Path,
    expected_output_path: Path | None = None,
    expected_manifest: Mapping[str, Any] | None = None,
    visiting: set[str] | None = None,
    allow_running_run: bool = False,
) -> dict[str, Any]:
    """Verify one artifact, its originating run binding, input hashes and parents."""
    root = Path(repo_root).resolve(strict=True)
    visiting = set() if visiting is None else visiting
    try:
        rel_sidecar = manifest_path.absolute().relative_to(root).as_posix()
        _, safe_sidecar = _safe_relative_path(root, rel_sidecar)
    except (OSError, ValueError, ProvenanceError) as exc:
        raise ProvenanceError(f"artifact sidecar path is unsafe: {manifest_path}") from exc
    key = safe_sidecar.as_posix().casefold()
    if key in visiting:
        raise ProvenanceError("artifact parent graph contains a cycle")
    visiting.add(key)
    try:
        record = read_json_strict(safe_sidecar)
        if record.get("schema") != MANIFEST_SCHEMA:
            raise ProvenanceError("artifact has unsupported provenance schema")
        missing = [field for field in _required_manifest_fields() if field not in record]
        if missing:
            raise ProvenanceError(f"artifact manifest is missing fields: {missing}")
        if expected_manifest is not None and record != expected_manifest:
            raise ProvenanceError("parent sidecar does not match the supplied parent record")
        for identity_key in ("run_id", "stage_id", "artifact_id"):
            if type(record.get(identity_key)) is not str or not record[identity_key].strip():
                raise ProvenanceError(f"invalid {identity_key} in artifact manifest")
        output = record.get("output")
        if not isinstance(output, dict):
            raise ProvenanceError("artifact output metadata is missing")
        output_rel = output.get("path")
        _, output_path = _safe_relative_path(root, output_rel)
        sidecar_output_rel = safe_sidecar.relative_to(root).with_name(
            safe_sidecar.name[:-len(".provenance.json")]
        ).as_posix()
        if output_rel != sidecar_output_rel:
            raise ProvenanceError("sidecar does not bind its exact sibling output path")
        if expected_output_path is not None:
            expected_output_rel = Path(expected_output_path).absolute().relative_to(root).as_posix()
            expected_output_rel, _ = _safe_relative_path(root, expected_output_rel)
            if output_rel != expected_output_rel:
                raise ProvenanceError("verified output path differs from requested artifact path")
        size = output_path.stat().st_size
        if size <= 0 or output.get("size_bytes") != size or output.get("sha256") != sha256_file(output_path):
            raise ProvenanceError("artifact output bytes/size do not match sidecar")
        _validate_validation_record(
            record["validation"], artifact_id=record["artifact_id"], parents=record["parents"]
        )
        recorded_metadata = output.get("metadata")
        if not isinstance(recorded_metadata, dict):
            raise ProvenanceError("artifact structural metadata is missing")
        if output_path.suffix.lower() == ".parquet" and recorded_metadata.get("format") != "parquet":
            raise ProvenanceError("Parquet output is missing its format attestation")
        if recorded_metadata.get("format") == "parquet":
            if recorded_metadata.get("metadata_schema") != PARQUET_METADATA_SCHEMA:
                raise ProvenanceError("artifact has unsupported Parquet metadata schema")
            actual_metadata = parquet_structural_metadata(output_path)
            for field in ("rows", "columns", "dtypes", "arrow_schema"):
                if field not in recorded_metadata or recorded_metadata[field] != actual_metadata[field]:
                    raise ProvenanceError(f"Parquet {field} metadata mismatch")

        inputs = record.get("inputs")
        parents = record.get("parents")
        if not isinstance(inputs, list) or not isinstance(parents, list):
            raise ProvenanceError("artifact inputs or parents are malformed")
        if any(type(parent) is not str or not parent.strip() for parent in parents):
            raise ProvenanceError("parent IDs must be non-empty strings")
        if len(parents) != len(set(parents)):
            raise ProvenanceError("duplicate parent IDs are not allowed")
        input_ids = [item.get("artifact_id") for item in inputs if isinstance(item, dict)]
        if (len(input_ids) != len(inputs)
                or any(type(item) is not str or not item for item in input_ids)
                or len(input_ids) != len(set(input_ids))):
            raise ProvenanceError("input artifact identities are malformed or duplicated")
        parent_input_ids = [item for item in input_ids if item.startswith("artifact:")]
        expected_parent_input_ids = [f"artifact:{parent}" for parent in parents]
        if sorted(parent_input_ids) != sorted(expected_parent_input_ids):
            raise ProvenanceError("declared parents do not map one-to-one to artifact inputs")
        resolved_parent_validations = {}
        for item in inputs:
            input_rel = item.get("path")
            _, input_path = _safe_relative_path(root, input_rel)
            input_size = input_path.stat().st_size
            if (input_size <= 0 or item.get("size_bytes") != input_size
                    or item.get("sha256") != sha256_file(input_path)):
                raise ProvenanceError(f"input artifact bytes/size mismatch: {item.get('artifact_id')}")
            input_id = item["artifact_id"]
            if input_id.startswith("artifact:"):
                parent_id = input_id[len("artifact:"):]
                if parent_id not in parents:
                    raise ProvenanceError("unexpected parent input mapping")
                parent_sidecar = artifact_manifest_path(input_path)
                parent_record = _verify_artifact_chain(
                    parent_sidecar, repo_root=root, visiting=visiting,
                    allow_running_run=allow_running_run,
                    expected_output_path=input_path,
                )
                if parent_record.get("artifact_id") != parent_id:
                    raise ProvenanceError("parent artifact identity mismatch")
                parent_output = parent_record["output"]
                for identity_field in ("path", "sha256", "size_bytes"):
                    if item.get(identity_field) != parent_output.get(identity_field):
                        raise ProvenanceError(
                            f"child parent-input {identity_field} differs from verified parent output"
                        )
                if parent_record.get("source_identity") != record.get("source_identity"):
                    raise ProvenanceError("parent source identity mismatch")
                resolved_parent_validations[parent_id] = parent_record["validation"]

        validation_record = record["validation"]
        if validation_record.get("status") == "inherited":
            inherited_by_id = {
                item["artifact_id"]: item
                for item in validation_record.get("parent_evidence", [])
            }
            if set(inherited_by_id) != set(parents):
                raise ProvenanceError("inherited validation evidence does not match parent graph")
            for parent_id, parent_validation in resolved_parent_validations.items():
                claimed = inherited_by_id[parent_id]
                for field_name in (
                    "status", "success", "policy_id", "validated_fields", "field_evidence",
                    "reader_scope_id", "source_ref", "expected_row_count", "observed_row_count",
                    "expected_batch_count", "observed_unique_batch_count", "scope_kind",
                    "parent_reader_scope_id",
                ):
                    default = [] if field_name in ("validated_fields", "field_evidence") else None
                    if claimed.get(field_name, default) != parent_validation.get(field_name, default):
                        raise ProvenanceError("inherited validation evidence differs from parent sidecar")

        run_rel = record.get("run_manifest_path")
        _, run_path = _safe_relative_path(root, run_rel)
        run_record = read_json_strict(run_path)
        valid_run_status = run_record.get("status") == "SUCCEEDED" or (
            allow_running_run and run_record.get("status") == "RUNNING"
        )
        if (run_record.get("schema") != RUN_SCHEMA
                or not valid_run_status
                or run_record.get("run_id") != record["run_id"]
                or run_record.get("source_identity") != record.get("source_identity")):
            raise ProvenanceError("originating run is missing, failed, or contradictory")
        sidecar_digest = sha256_file(safe_sidecar)
        stages = run_record.get("stages")
        if not isinstance(stages, list):
            raise ProvenanceError("originating run stage inventory is malformed")
        bound = [stage for stage in stages
                 if isinstance(stage, dict)
                 and stage.get("stage_id") == record["stage_id"]
                 and stage.get("artifact_id") == record["artifact_id"]
                 and stage.get("status") == "SUCCEEDED"
                 and stage.get("artifact_manifest") == rel_sidecar
                 and stage.get("artifact_manifest_sha256") == sidecar_digest]
        if len(bound) != 1:
            raise ProvenanceError("artifact is not bound by exactly one successful originating stage")
        return record
    finally:
        visiting.remove(key)


def build_artifact_manifest(
    *,
    run_id: str,
    stage_id: str,
    artifact_id: str,
    source_identity: Mapping[str, Any],
    configuration: Mapping[str, Any],
    inputs: list[Mapping[str, Any]],
    parents: list[str],
    validation: Mapping[str, Any],
    cache_disposition: str,
    runtime: Mapping[str, Any],
    output_path: Path,
    repo_root: Path,
    run_manifest_path: Path,
    output_metadata: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    if not all(type(v) is str and v.strip() for v in (run_id, stage_id, artifact_id)):
        raise ProvenanceError("run_id, stage_id, and artifact_id are required")
    config_id = configuration_identity(configuration)
    input_ids = [value.get("artifact_id") for value in inputs]
    if (len(input_ids) != len(set(input_ids))
            or any(type(value) is not str or not value for value in input_ids)):
        raise ProvenanceError("input artifact identities must be unique non-empty strings")
    if (any(type(parent) is not str or not parent.strip() for parent in parents)
            or len(parents) != len(set(parents))):
        raise ProvenanceError("parent IDs must be unique non-empty strings")
    if sorted(value for value in input_ids if value.startswith("artifact:")) != sorted(
        f"artifact:{parent}" for parent in parents
    ):
        raise ProvenanceError("declared parents must map one-to-one to artifact inputs")
    output = artifact_identity(output_path, repo_root=repo_root, artifact_id=artifact_id)
    output["metadata"] = dict(output_metadata or {})
    manifest = {
        "schema": MANIFEST_SCHEMA,
        "run_id": run_id,
        "created_at_utc": utc_now_iso(),
        "stage_id": stage_id,
        "artifact_id": artifact_id,
        "source_identity": dict(source_identity),
        "configuration": config_id,
        "inputs": [dict(value) for value in inputs],
        "parents": list(parents),
        "validation": dict(validation),
        "cache_disposition": cache_disposition,
        "runtime": dict(runtime),
        "output": output,
        "run_manifest_path": Path(run_manifest_path).resolve().relative_to(
            Path(repo_root).resolve()
        ).as_posix(),
    }
    missing = [field for field in _required_manifest_fields() if field not in manifest]
    if missing:
        raise ProvenanceError(f"manifest missing required fields: {missing}")
    return manifest


def write_json_exclusive(path: Path, payload: Mapping[str, Any]) -> None:
    """Atomically create a JSON file; never replace an existing destination."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        raise FileExistsError(f"refusing to overwrite provenance destination: {path}")
    temp = path.with_name(f".{path.name}.{os.getpid()}.{os.urandom(8).hex()}.partial")
    try:
        with temp.open("xb") as stream:
            stream.write(canonical_json_bytes(payload))
            stream.flush()
            os.fsync(stream.fileno())
        os.link(temp, path)
        temp.unlink()
    except Exception:
        # Keep any partial file as failure evidence; never remove an existing path.
        raise


def write_json_atomic_replace(path: Path, payload: Mapping[str, Any]) -> None:
    """Atomically replace a manifest owned by the current unique run directory."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(f".{path.name}.{os.getpid()}.{os.urandom(8).hex()}.partial")
    with temp.open("xb") as stream:
        stream.write(canonical_json_bytes(payload))
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temp, path)


def write_bytes_exclusive(path: Path, content: bytes) -> None:
    """Atomically create a file without replacing an existing destination."""
    if not isinstance(content, bytes):
        raise TypeError("content must be bytes")
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(f".{path.name}.{os.getpid()}.{os.urandom(8).hex()}.partial")
    with temp.open("xb") as stream:
        stream.write(content)
        stream.flush()
        os.fsync(stream.fileno())
    try:
        os.link(temp, path)
    except FileExistsError:
        raise FileExistsError(f"refusing to overwrite artifact destination: {path}")
    except OSError as exc:
        # Do not fall back to replace: the no-overwrite guarantee is primary.
        raise ProvenanceError(f"atomic no-overwrite publication is unavailable for {path}: {exc}") from exc
    temp.unlink()


def publish_temp_exclusive(temp_path: Path, destination: Path) -> None:
    """Promote an already-complete sibling temp file without replacing a file."""
    temp_path = Path(temp_path)
    destination = Path(destination)
    if temp_path.parent.resolve() != destination.parent.resolve():
        raise ProvenanceError("atomic artifact temp file must share destination directory")
    if not temp_path.is_file() or temp_path.stat().st_size <= 0:
        raise ProvenanceError("temporary artifact is missing or empty")
    try:
        os.link(temp_path, destination)
    except FileExistsError:
        raise FileExistsError(f"refusing to overwrite artifact destination: {destination}")
    except OSError as exc:
        raise ProvenanceError(
            f"atomic no-overwrite publication is unavailable for {destination}: {exc}"
        ) from exc
    temp_path.unlink()


def runtime_identity() -> dict[str, Any]:
    versions = {}
    for distribution in ("numpy", "pandas", "pyarrow"):
        try:
            versions[distribution] = importlib.metadata.version(distribution)
        except importlib.metadata.PackageNotFoundError:
            versions[distribution] = None
    return {
        "python": sys.version.split()[0],
        "implementation": platform.python_implementation(),
        "platform": platform.platform(),
        "dependencies": versions,
    }


class AggregationRunRecorder:
    """Write run/stage provenance within one exclusive staging directory."""

    def __init__(
        self,
        *,
        run_root: Path,
        run_id: str,
        repo_root: Path,
        source_identity: Mapping[str, Any],
        runtime: Mapping[str, Any],
    ) -> None:
        if type(run_id) is not str or not run_id.strip():
            raise ProvenanceError("run_id is required")
        self.run_root = Path(run_root)
        self.repo_root = Path(repo_root)
        self.run_id = run_id
        self.source_identity = dict(source_identity)
        self.runtime = dict(runtime)
        self.run_manifest_path = self.run_root / "run_manifest.json"
        self.current_stage: str | None = None
        self.manifest: dict[str, Any] = {
            "schema": RUN_SCHEMA,
            "run_id": run_id,
            "status": "RUNNING",
            "started_at_utc": utc_now_iso(),
            "completed_at_utc": None,
            "source_identity": self.source_identity,
            "runtime": self.runtime,
            "stages": [],
            "artifacts": [],
            "failure": None,
        }
        self.run_root.mkdir(parents=True, exist_ok=False)
        (self.run_root / "interim").mkdir()
        (self.run_root / "processed").mkdir()
        write_json_exclusive(self.run_manifest_path, self.manifest)

    def _persist(self) -> None:
        write_json_atomic_replace(self.run_manifest_path, self.manifest)

    def begin_stage(self, stage_id: str) -> None:
        if type(stage_id) is not str or not stage_id.strip():
            raise ProvenanceError("stage_id is required")
        self.current_stage = stage_id
        self.manifest["current_stage"] = {
            "stage_id": stage_id,
            "started_at_utc": utc_now_iso(),
        }
        self._persist()

    def verify_parent_artifact(self, artifact_id: str, artifact_path: Path) -> None:
        """Require an already recorded successful parent in this run lineage."""
        artifact_path = Path(artifact_path)
        sidecar = artifact_manifest_path(artifact_path)
        parent_manifest = _verify_artifact_chain(
            sidecar, repo_root=self.repo_root, allow_running_run=True,
            expected_output_path=artifact_path,
        )
        if parent_manifest.get("artifact_id") != artifact_id:
            raise ProvenanceError(f"parent artifact identity mismatch: {artifact_id}")
        if parent_manifest.get("source_identity") != self.source_identity:
            raise ProvenanceError(f"parent source identity mismatch: {artifact_id}")
        sidecar_rel = sidecar.resolve().relative_to(self.repo_root.resolve()).as_posix()
        matches = [
            stage for stage in self.manifest["stages"]
            if stage.get("artifact_id") == artifact_id
            and stage.get("status") == "SUCCEEDED"
            and stage.get("artifact_manifest") == sidecar_rel
            and stage.get("artifact_manifest_sha256") == sha256_file(sidecar)
        ]
        if len(matches) != 1:
            raise ProvenanceError(f"parent is not bound by exactly one successful stage: {artifact_id}")

    def record_artifact(
        self,
        *,
        stage_id: str,
        artifact_id: str,
        output_path: Path,
        inputs: list[Mapping[str, Any]],
        parents: list[str],
        configuration: Mapping[str, Any],
        validation: Mapping[str, Any],
        output_metadata: Mapping[str, Any] | None = None,
        cache_disposition: str = "CACHE_MISS",
    ) -> dict[str, Any]:
        if self.current_stage != stage_id:
            raise ProvenanceError("artifact stage does not match the active run stage")
        input_records = [dict(item) for item in inputs]
        record = build_artifact_manifest(
            run_id=self.run_id,
            stage_id=stage_id,
            artifact_id=artifact_id,
            source_identity=self.source_identity,
            configuration=configuration,
            inputs=input_records,
            parents=parents,
            validation=validation,
            cache_disposition=cache_disposition,
            runtime=self.runtime,
            output_path=output_path,
            repo_root=self.repo_root,
            run_manifest_path=self.run_manifest_path,
            output_metadata=output_metadata,
        )
        sidecar = artifact_manifest_path(output_path)
        write_json_exclusive(sidecar, record)
        stage_record = {
            "stage_id": stage_id,
            "status": "SUCCEEDED",
            "started_at_utc": self.manifest["current_stage"]["started_at_utc"],
            "completed_at_utc": utc_now_iso(),
            "artifact_id": artifact_id,
            "artifact_manifest": sidecar.resolve().relative_to(self.repo_root.resolve()).as_posix(),
            "artifact_manifest_sha256": sha256_file(sidecar),
            "cache_disposition": cache_disposition,
            "validation": dict(validation),
        }
        self.manifest["stages"].append(stage_record)
        self.manifest["artifacts"].append(record["output"])
        self.manifest.pop("current_stage", None)
        self.current_stage = None
        self._persist()
        return record

    def record_cache_hit(
        self,
        *,
        stage_id: str,
        artifact_manifest: Mapping[str, Any],
        manifest_path: Path,
    ) -> None:
        if self.current_stage != stage_id:
            raise ProvenanceError("cache stage does not match the active run stage")
        output = artifact_manifest["output"]
        self.manifest["stages"].append({
            "stage_id": stage_id,
            "status": "SUCCEEDED",
            "started_at_utc": self.manifest["current_stage"]["started_at_utc"],
            "completed_at_utc": utc_now_iso(),
            "artifact_id": artifact_manifest["artifact_id"],
            "cache_disposition": CACHE_HIT_VERIFIED,
            "validation": artifact_manifest["validation"],
            "reused_from_run_id": artifact_manifest["run_id"],
            "artifact_manifest": Path(manifest_path).resolve().relative_to(
                self.repo_root.resolve()
            ).as_posix(),
            "artifact_manifest_sha256": sha256_file(manifest_path),
        })
        self.manifest["artifacts"].append(dict(output))
        self.manifest.pop("current_stage", None)
        self.current_stage = None
        self._persist()

    def mark_failed(self, exc: BaseException) -> None:
        self.manifest["status"] = "FAILED"
        self.manifest["completed_at_utc"] = utc_now_iso()
        self.manifest["failure"] = {
            "stage_id": self.current_stage,
            "exception_type": type(exc).__name__,
            "diagnostic": "stage failed; raw input values are intentionally omitted",
        }
        for attr in ("field_name", "invalid_count", "non_finite_count"):
            value = getattr(exc, attr, None)
            if value is not None:
                self.manifest["failure"][attr] = value
        if self.current_stage:
            self.manifest["stages"].append({
                "stage_id": self.current_stage,
                "status": "FAILED",
                "completed_at_utc": self.manifest["completed_at_utc"],
                "exception_type": type(exc).__name__,
            })
        self.manifest.pop("current_stage", None)
        self.current_stage = None
        self._persist()

    def mark_complete(self) -> None:
        if self.current_stage is not None:
            raise ProvenanceError("cannot complete run while a stage is active")
        if self.manifest.get("status") != "RUNNING":
            raise ProvenanceError("only a running aggregation can be marked complete")
        if any(stage.get("status") != "SUCCEEDED" for stage in self.manifest.get("stages", [])):
            raise ProvenanceError("cannot complete a run containing a failed or incomplete stage")
        self.manifest["status"] = "SUCCEEDED"
        self.manifest["completed_at_utc"] = utc_now_iso()
        self._persist()


def validate_cached_artifact(
    artifact_path: Path,
    *,
    expected: Mapping[str, Any],
    repo_root: Path,
) -> str:
    """Return CACHE_HIT_VERIFIED or fail closed with a typed cache state."""
    artifact_path = Path(artifact_path)
    if not artifact_path.exists():
        return "CACHE_MISS"
    manifest_path = artifact_manifest_path(artifact_path)
    if not manifest_path.exists():
        raise CacheProvenanceError(CACHE_REBUILD_REQUIRED, "legacy artifact has no provenance manifest")
    try:
        manifest = read_json_strict(manifest_path)
        if manifest.get("schema") != MANIFEST_SCHEMA:
            raise CacheProvenanceError(CACHE_PROVENANCE_INVALID, "unsupported or missing schema")
        missing = [field for field in _required_manifest_fields() if field not in manifest]
        if missing:
            raise CacheProvenanceError(CACHE_PROVENANCE_INVALID, f"manifest missing fields: {missing}")
        if type(manifest["run_id"]) is not str or not manifest["run_id"]:
            raise CacheProvenanceError(CACHE_PROVENANCE_INVALID, "invalid run_id")
        for key in (
            "stage_id", "artifact_id", "source_identity", "configuration",
            "inputs", "parents", "runtime",
        ):
            if key not in expected or manifest[key] != expected[key]:
                raise CacheProvenanceError(CACHE_REVALIDATION_REQUIRED, f"cache identity mismatch: {key}")
        validation = manifest["validation"]
        if not isinstance(validation, dict):
            raise CacheProvenanceError(CACHE_PROVENANCE_INVALID, "validation attestation is malformed")
        expected_validation = expected.get("validation", {})
        for key in (
            "status", "policy_id", "validated_fields", "scope_id",
            "invocation_mode", "parent_evidence", "source_ref",
            "expected_row_count",
        ):
            if key in expected_validation and validation.get(key) != expected_validation[key]:
                raise CacheProvenanceError(
                    CACHE_REVALIDATION_REQUIRED,
                    f"cache validation contract mismatch: {key}",
                )
        if expected_validation.get("status") == "passed" and validation.get("status") != "passed":
            raise CacheProvenanceError(CACHE_REVALIDATION_REQUIRED, "strict validation did not pass")
        if expected_validation.get("status") == "passed" and validation.get("success") is not True:
            raise CacheProvenanceError(CACHE_REVALIDATION_REQUIRED, "validation success is not attested")
        if expected_validation.get("status") == "passed" and validation.get("policy_id") != VALIDATION_POLICY_ID:
            raise CacheProvenanceError(CACHE_REVALIDATION_REQUIRED, "strict validation policy mismatch")
        if manifest.get("cache_disposition") not in ("CACHE_MISS", CACHE_HIT_VERIFIED):
            raise CacheProvenanceError(CACHE_PROVENANCE_INVALID, "invalid cache disposition")
        try:
            verified_record = _verify_artifact_chain(
                manifest_path,
                repo_root=repo_root,
                expected_output_path=artifact_path,
                expected_manifest=manifest,
                visiting=set(),
            )
            expected_output_metadata = expected.get("output_metadata")
            if expected_output_metadata is not None:
                actual_output_metadata = verified_record["output"].get("metadata")
                if actual_output_metadata != expected_output_metadata:
                    raise CacheProvenanceError(
                        CACHE_REVALIDATION_REQUIRED,
                        "output metadata differs from the expected stage schema",
                    )
            expected_schema = expected.get("output_schema")
            if expected_schema is not None:
                try:
                    validate_parquet_schema_contract(
                        verified_record["output"].get("metadata"), expected_schema
                    )
                except ProvenanceError as exc:
                    raise CacheProvenanceError(
                        CACHE_REVALIDATION_REQUIRED, str(exc)
                    ) from exc
        except ProvenanceError as exc:
            message = str(exc)
            state = (CACHE_REVALIDATION_REQUIRED
                     if "originating run" in message and "failed" in message
                     else CACHE_PROVENANCE_INVALID)
            raise CacheProvenanceError(state, message) from exc
    except CacheProvenanceError:
        raise
    except ProvenanceError as exc:
        raise CacheProvenanceError(CACHE_PROVENANCE_INVALID, str(exc)) from exc
    except (AttributeError, KeyError, OSError, TypeError, ValueError) as exc:
        raise CacheProvenanceError(
            CACHE_PROVENANCE_INVALID,
            f"malformed cache provenance structure: {type(exc).__name__}",
        ) from exc
    return CACHE_HIT_VERIFIED


def validate_parquet_schema_contract(
    metadata: Mapping[str, Any] | None, contract: Mapping[str, Any]
) -> None:
    """Validate an independently supplied ordered-column/type-family contract.

    Structural metadata remains distinct from strict numeric-value evidence.
    Contracts use Arrow type names so nullable all-null columns can be
    represented explicitly without loading table contents.
    """
    if not isinstance(metadata, Mapping):
        raise ProvenanceError("Parquet structural metadata is missing")
    if metadata.get("metadata_schema") != PARQUET_METADATA_SCHEMA:
        raise ProvenanceError("unsupported Parquet metadata schema version")
    expected_columns = contract.get("columns")
    if (not isinstance(expected_columns, list)
            or any(type(name) is not str or not name for name in expected_columns)
            or len(expected_columns) != len(set(expected_columns))):
        raise ProvenanceError("expected schema contract has invalid columns")
    if metadata.get("columns") != expected_columns:
        raise ProvenanceError("Parquet columns/order differ from expected stage schema")
    if "rows" in contract and metadata.get("rows") != contract["rows"]:
        raise ProvenanceError("Parquet row count differs from expected stage schema")
    if "row_count_range" in contract:
        bounds = contract["row_count_range"]
        rows = metadata.get("rows")
        if (not isinstance(bounds, list) or len(bounds) != 2
                or type(rows) is not int or rows < bounds[0] or rows > bounds[1]):
            raise ProvenanceError("Parquet row count is outside the expected stage range")
    arrow_schema = metadata.get("arrow_schema")
    pandas_dtypes = metadata.get("dtypes")
    if not isinstance(arrow_schema, list) or len(arrow_schema) != len(expected_columns):
        raise ProvenanceError("Parquet Arrow schema metadata is malformed")
    if not isinstance(pandas_dtypes, dict) or set(pandas_dtypes) != set(expected_columns):
        raise ProvenanceError("Parquet pandas dtype metadata is incomplete")
    if [field.get("name") for field in arrow_schema if isinstance(field, dict)] != expected_columns:
        raise ProvenanceError("Parquet Arrow fields differ from expected stage order")
    allowed = contract.get("arrow_types", {})
    if not isinstance(allowed, Mapping):
        raise ProvenanceError("expected schema Arrow type contract is malformed")
    for field in arrow_schema:
        name = field["name"]
        types = allowed.get(name)
        if types is not None and (not isinstance(types, list) or field.get("type") not in types):
            raise ProvenanceError(f"Parquet Arrow dtype differs for stage column {name!r}")
        if not isinstance(pandas_dtypes.get(name), str) or not pandas_dtypes[name]:
            raise ProvenanceError(f"Parquet pandas dtype is absent for stage column {name!r}")
    nullable_contract = contract.get("nullable", {})
    if not isinstance(nullable_contract, Mapping):
        raise ProvenanceError("expected schema nullability contract is malformed")
    for field in arrow_schema:
        name = field["name"]
        allowed_nullable = nullable_contract.get(name)
        if (allowed_nullable is not None
                and (type(field.get("nullable")) is not bool
                     or field["nullable"] not in allowed_nullable)):
            raise ProvenanceError(f"Parquet Arrow nullability differs for stage column {name!r}")
    pandas_allowed = contract.get("pandas_dtypes", {})
    if not isinstance(pandas_allowed, Mapping):
        raise ProvenanceError("expected schema pandas dtype contract is malformed")
    for name, types in pandas_allowed.items():
        if name not in pandas_dtypes or pandas_dtypes[name] not in types:
            raise ProvenanceError(f"Parquet pandas dtype differs for stage column {name!r}")
