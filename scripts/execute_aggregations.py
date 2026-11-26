"""Stage-2 driver: run auxiliary aggregations and build the master establishment table.

Memory-safe layout: each aggregator writes its parquet and is freed before
the next one runs. The master table is assembled with pyarrow Table joins
(not pandas). Each execution writes only to an exclusive run-specific staging
directory and records artifact provenance before the run can succeed.

Reads raw ASUSE CSVs (never modified). Writes:

- data/staging/aggregation_runs/<run-id>/interim/*
- data/staging/aggregation_runs/<run-id>/processed/master_establishment.parquet
- provenance sidecars and run_manifest.json within that run directory
- run_summary.md within that run directory

Enforced invariants:
- Composite keys stay as strings with leading zeros preserved (Rule 4).
- Missing records produce NaN on every joined feature (never zero — Rules 2, 3).
- Outliers preserved (Rule 8); no clipping.
- mlt never used as a within-establishment weight (Rule 7).
- Master row count = exactly 712,651 after every join.
"""
from __future__ import annotations

import gc
import os
import subprocess
import sys
import time
import uuid
from pathlib import Path

# C: is near-full on this machine — keep ALL temp on D:.
_D_TMP = Path(r"D:/Unsupervised/.tmp")
if __name__ == "__main__":
    _D_TMP.mkdir(parents=True, exist_ok=True)
    for v in ("TMP", "TEMP", "TMPDIR"):
        os.environ[v] = str(_D_TMP)
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    os.environ.setdefault("ARROW_DEFAULT_MEMORY_POOL", "system")

import pandas as pd  # noqa: E402
import pyarrow as pa  # noqa: E402
import pyarrow.parquet as pq  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from schememmatch import config  # noqa: E402
from schememmatch.aggregation import (  # noqa: E402
    KEY,
    aggregate_l5,
    aggregate_l6,
    aggregate_l7,
    aggregate_l8,
    aggregate_l9,
    aggregate_l10,
    aggregate_l11,
    aggregate_l12,
    aggregate_l15,
    derive_l2_features,
    load_l3,
)
from schememmatch.io_utils import (  # noqa: E402
    NumericTokenValidationError,
    iter_csv_chunks,
    resolve_raw_path,
    start_strict_validation_trace,
    current_strict_validation_trace,
    stop_strict_validation_trace,
    strict_validation_evidence,
    strict_numeric_frame_column,
    _bind_parent_artifact_frame,
)
from schememmatch.aggregation_provenance import (  # noqa: E402
    AggregationRunRecorder,
    CACHE_HIT_VERIFIED,
    CACHE_REBUILD_REQUIRED,
    CacheProvenanceError,
    ProvenanceError,
    PARQUET_METADATA_SCHEMA,
    VALIDATION_POLICY_ID,
    artifact_identity,
    artifact_manifest_path,
    build_source_identity,
    configuration_identity,
    read_json_strict,
    runtime_identity,
    validate_cached_artifact,
    publish_temp_exclusive,
    write_bytes_exclusive,
    parquet_structural_metadata,
    validate_parquet_schema_contract,
)
from schememmatch.io_utils import read_header, default_dtype_map, read_csv_safe  # noqa: E402
import logging  # noqa: E402

log = logging.getLogger("stage2_aggregation")
L2_ROW_COUNT = 712_651
REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
_ACTIVE_RECORDER: AggregationRunRecorder | None = None
_ACTIVE_STAGE_CONTEXT: dict | None = None
_ACTIVE_VALIDATION_TRACE: object | None = None

_PASSTHROUGH_STAGES = {
    "A_L2_BASE": "asuseL2", "B_L3_BASE": "asuseL3",
    "C_L6_ORPHANS": "asuseL6",
}
_AGG_OUTPUT_COLUMNS = {
    "D_L5": ["l5_record_count", "l5_record_present", "opex_total_rs",
             "opex_electricity_rs", "opex_fuel_rs", "opex_rental_fixed_assets_rs",
             "opex_communication_rs", "opex_banking_commission_rs",
             "opex_insurance_rs", "opex_subtotal_crosscheck_rs",
             "opex_distinct_items_count"],
    "D_L6": ["l6_record_count", "l6_record_present", "receipts_component_sum_rs",
             "receipts_subtotal_crosscheck_rs", "receipts_distinct_items_count"],
    "D_L7": ["l7_record_count", "l7_record_present", "other_receipts_component_sum_rs",
             "grants_donations_component_sum_rs", "other_receipts_subtotal_crosscheck_rs",
             *[f"pct_receipts_{item}" for item in (761, 762, 763, 764)]],
    "D_L8": ["l8_record_count", "l8_record_present", "intermediate_consumption_market_rs",
             "output_market_rs", "gross_value_added_market_rs", "taxes_on_production_rs",
             "emoluments_non_market_rs", "intermediate_consumption_non_market_rs",
             "subtotal_non_market_rs", "net_value_added_non_market_rs",
             *[f"pct_block7_{item}" for item in (761, 762, 763, 764)]],
    "D_L9": ["l9_record_count", "l9_record_present", "employment_total_from_789",
             "employment_total_from_components", "employment_total_headcount",
             "employment_working_owners", "employment_formal_hired",
             "employment_informal_hired", "employment_unpaid_family",
             "employment_other_workers", "employment_voluntary",
             "employment_contractor_based", "employment_shg_members",
             "employment_male_count", "employment_female_count",
             "employment_transgender_count", "employment_full_time_count",
             "employment_part_time_count"],
    "D_L10": ["l10_record_count", "l10_record_present", "compensation_total_from_939",
              "compensation_total_from_components", "compensation_total_rs",
              "compensation_cash_kind_rs", "compensation_social_security_rs",
              "compensation_welfare_rs", "compensation_working_owner_cash_rs",
              "compensation_formal_hired_cash_rs", "compensation_informal_hired_cash_rs",
              "compensation_distinct_items_count"],
    "D_L11": ["l11_record_count", "l11_record_present",
              "fixed_assets_owned_market_value_rs_from_1019",
              "fixed_assets_owned_market_value_rs_from_components",
              "fixed_assets_owned_market_value_rs", "fixed_assets_hired_market_value_rs",
              "fixed_assets_net_additions_owned_rs", "fixed_assets_rent_payable_hired_rs",
              "fixed_assets_land_owned_market_value_rs", "fixed_assets_land_hired_market_value_rs",
              "fixed_assets_land_rent_payable_rs", "fixed_assets_distinct_categories"],
    "D_L12": ["l12_record_count", "l12_record_present", "outstanding_loan_total_from_1119",
              "outstanding_loan_total_from_components", "outstanding_loan_total_rs",
              "outstanding_loan_interest_total_rs", "loans_source_count",
              "loans_collateral_free_or_subsidized_any", "loans_advanced_from_1129",
              "loans_advanced_from_components", "loans_advanced_total_rs",
              "loans_advanced_interest_total_rs"],
    "D_L15": ["ict_has_web_presence", "ict_has_intranet", "ict_received_orders_internet",
              "ict_placed_orders_internet", "ict_connection_narrowband",
              "ict_connection_fixed_broadband", "ict_connection_mobile_broadband",
              "ict_has_lan", "ict_has_extranet", "ict_item_1311", "ict_item_1312",
              "ict_item_1313", "ict_item_1314", "ict_item_1315", "ict_item_1316",
              "ict_item_1317", "ict_item_1318", "ict_item_1319",
              "ict_recruitment_via_internet", "ict_staff_training", "ict_item_1323",
              "ict_item_1324", "l15_record_present"],
}


def _stage_output_schema(stage_id: str, input_paths: list[tuple[str, Path]]) -> dict | None:
    """Return an explicit ordered schema contract grounded in stage code.

    CSV pass-through stages derive ordered columns from their raw input header;
    aggregator stages use the output columns declared by their implementations.
    E_MASTER composes columns from already verified parent artifact schemas.
    """
    key_types = {key: ["string"] for key in KEY}
    string_like = ["string", "object"]
    numeric_like = ["int64", "Int64", "float64", "Float64", "object"]
    boolean_like = ["bool", "boolean", "object"]

    def contract(columns: list[str], arrows: dict, pandas_types: dict,
                 *, rows: int | None = None,
                 row_count_range: list[int] | None = None) -> dict:
        result = {
            "columns": columns,
            "arrow_types": arrows,
            "pandas_dtypes": pandas_types,
            "nullable": {name: [True] for name in columns},
        }
        if rows is not None:
            result["rows"] = rows
        if row_count_range is not None:
            result["row_count_range"] = row_count_range
        return result

    if stage_id in _PASSTHROUGH_STAGES:
        stem = _PASSTHROUGH_STAGES[stage_id]
        raw = next(path for identity, path in input_paths if identity == f"input:{stem}")
        columns = read_header(raw)
        if len(columns) != len(set(columns)) or not set(KEY).issubset(columns):
            raise ProvenanceError(f"invalid pass-through CSV schema for {stage_id}")
        arrows = {
            name: (["string"] if name in default_dtype_map(columns)
                   else ["string", "int64", "double", "bool", "null"])
            for name in columns
        }
        pandas_types = {
            name: (string_like if name in default_dtype_map(columns)
                   else [*string_like, *numeric_like, *boolean_like])
            for name in columns
        }
        return contract(columns, arrows, pandas_types,
                        rows=L2_ROW_COUNT if stage_id in ("A_L2_BASE", "B_L3_BASE") else None)
    if stage_id == "A_L2_DERIVED":
        columns = KEY + ["ownership_form", "is_exporter",
                         "tenure_under_current_owner_at_location",
                         "b2i215_invalid_year_flag"]
        arrows = {**key_types, "ownership_form": ["string", "null"],
                  "is_exporter": ["bool", "null"],
                  "tenure_under_current_owner_at_location": ["double", "null"],
                  "b2i215_invalid_year_flag": ["string", "null"]}
        return contract(columns, arrows, {
            **{key: string_like for key in KEY},
            "ownership_form": string_like, "is_exporter": boolean_like,
            "tenure_under_current_owner_at_location": numeric_like,
            "b2i215_invalid_year_flag": string_like,
        }, rows=L2_ROW_COUNT)
    if stage_id in _AGG_OUTPUT_COLUMNS:
        columns = KEY + _AGG_OUTPUT_COLUMNS[stage_id]
        arrows = dict(key_types)
        for name in columns[len(KEY):]:
            if name.endswith("_present") or name == "loans_collateral_free_or_subsidized_any" or name.startswith("ict_"):
                arrows[name] = ["bool", "null"]
            elif name.endswith("_count") or name.endswith("_distinct_items_count") or name == "loans_source_count":
                arrows[name] = ["int64", "double", "null"]
            else:
                arrows[name] = ["int64", "double", "null"]
        pandas_types = {key: string_like for key in KEY}
        for name in columns[len(KEY):]:
            pandas_types[name] = (boolean_like if name.endswith("_present")
                                  or name == "loans_collateral_free_or_subsidized_any"
                                  or name.startswith("ict_") else numeric_like)
        return contract(columns, arrows, pandas_types,
                        row_count_range=[0, L2_ROW_COUNT])
    if stage_id == "E_MASTER":
        columns: list[str] = []
        arrow_types: dict[str, list[str]] = {}
        pandas_types: dict[str, list[str]] = {}
        parent_schema_sources: dict[str, dict] = {}
        admin_columns = {"sch", "sec", "nssreg", "dist", "strm", "sstrm",
                         "subrnd", "sro", "level", "mlt"}
        parent_paths = [path for identity, path in input_paths if identity.startswith("artifact:")]
        if len(parent_paths) != len(input_paths) or not parent_paths:
            raise ProvenanceError("master schema requires only declared artifact parents")
        for parent_path in parent_paths:
            parent = read_json_strict(artifact_manifest_path(parent_path))
            metadata = parent.get("output", {}).get("metadata", {})
            actual_metadata = parquet_structural_metadata(parent_path)
            if (metadata.get("metadata_schema") != PARQUET_METADATA_SCHEMA
                    or any(metadata.get(field) != actual_metadata.get(field)
                           for field in ("rows", "columns", "dtypes", "arrow_schema"))):
                raise ProvenanceError("master parent sidecar schema differs from Parquet footer")
            metadata = actual_metadata
            parent_columns = metadata.get("columns")
            parent_arrow = metadata.get("arrow_schema")
            parent_pandas = metadata.get("dtypes")
            if (not isinstance(parent_columns, list)
                    or not isinstance(parent_arrow, list)
                    or not isinstance(parent_pandas, dict)
                    or [field.get("name") for field in parent_arrow
                        if isinstance(field, dict)] != parent_columns):
                raise ProvenanceError("master parent has no verified ordered schema")
            fields_by_name = {field["name"]: field for field in parent_arrow}
            filtered = [name for name in parent_columns
                        if name not in admin_columns]
            if [name for name in filtered if name in KEY] != KEY:
                raise ProvenanceError("master parent key order differs from the join contract")
            for name in filtered:
                field = fields_by_name[name]
                arrow_type = field.get("type")
                pandas_dtype = parent_pandas.get(name)
                nullable = field.get("nullable")
                if (type(arrow_type) is not str or not arrow_type
                        or type(pandas_dtype) is not str or not pandas_dtype
                        or type(nullable) is not bool):
                    raise ProvenanceError(f"master parent schema is incomplete for {name!r}")
                if name in KEY:
                    if name not in columns:
                        columns.append(name)
                    if arrow_type != "string" or pandas_dtype not in ("string", "object"):
                        raise ProvenanceError(f"master key schema is incompatible for {name!r}")
                    if name in arrow_types and arrow_types[name] != ["string"]:
                        raise ProvenanceError(f"master parents disagree on key type for {name!r}")
                    arrow_types[name] = ["string"]
                    pandas_types[name] = ["string", "object"]
                    parent_schema_sources.setdefault(name, {})[parent.get("artifact_id", "")] = {
                        "arrow_type": arrow_type, "pandas_dtype": pandas_dtype,
                        "nullable": nullable,
                    }
                else:
                    if name in columns:
                        raise ProvenanceError(
                            f"master parents contain an unsupported duplicate feature {name!r}"
                        )
                    # The existing pandas left join introduces nulls for absent
                    # keys. Permit only observed, justified join promotions.
                    if arrow_type == "int64":
                        output_arrow, output_pandas = ["double", "int64"], sorted({pandas_dtype, "float64"})
                    elif arrow_type == "double":
                        output_arrow, output_pandas = ["double"], [pandas_dtype]
                    elif arrow_type == "bool":
                        output_arrow, output_pandas = ["bool"], sorted({pandas_dtype, "object"})
                    elif arrow_type == "string":
                        output_arrow, output_pandas = ["string"], sorted({pandas_dtype, "object"})
                    elif arrow_type == "null":
                        output_arrow, output_pandas = ["null"], [pandas_dtype]
                    else:
                        raise ProvenanceError(
                            f"master parent type has no approved left-join promotion: {name!r}={arrow_type!r}"
                        )
                    columns.append(name)
                    arrow_types[name] = output_arrow
                    pandas_types[name] = output_pandas
                    parent_schema_sources[name] = {
                        parent.get("artifact_id", ""): {
                            "arrow_type": arrow_type, "pandas_dtype": pandas_dtype,
                            "nullable": nullable,
                        }
                    }
        if not columns or not set(KEY).issubset(columns):
            raise ProvenanceError("master schema could not be composed from verified parents")
        return {
            **contract(columns, arrow_types, pandas_types, rows=L2_ROW_COUNT),
            "parent_schema_sources": parent_schema_sources,
            "join": "pandas_left_join_v1",
        }
    return None


def _interim_dir() -> Path:
    if _ACTIVE_RECORDER is None:
        raise ProvenanceError("aggregation driver requires an initialized staging run")
    return _ACTIVE_RECORDER.run_root / "interim"


def _processed_dir() -> Path:
    if _ACTIVE_RECORDER is None:
        raise ProvenanceError("aggregation driver requires an initialized staging run")
    return _ACTIVE_RECORDER.run_root / "processed"


def _capture_git_identity() -> tuple[str, bool]:
    def git(*args: str) -> str:
        completed = subprocess.run(
            ["git", "-C", str(REPOSITORY_ROOT), *args],
            check=True,
            capture_output=True,
            text=True,
        )
        return completed.stdout.strip()

    head = git("rev-parse", "--verify", "HEAD")
    status = git("status", "--porcelain", "--untracked-files=all")
    return head, bool(status)


def _begin_stage(
    stage_id: str,
    artifact_id: str,
    input_paths: list[tuple[str, Path]],
    parents: list[str],
    configuration: dict,
    validation: dict,
) -> None:
    global _ACTIVE_STAGE_CONTEXT, _ACTIVE_VALIDATION_TRACE
    if _ACTIVE_RECORDER is None:
        raise ProvenanceError("aggregation stage requires an initialized staging run")
    if _ACTIVE_VALIDATION_TRACE is not None:
        raise ProvenanceError("previous stage validation trace was not closed")
    _ACTIVE_RECORDER.begin_stage(stage_id)
    input_records = [
        artifact_identity(path, repo_root=REPOSITORY_ROOT, artifact_id=identity)
        for identity, path in input_paths
    ]
    for parent_id in parents:
        parent_matches = [
            path for identity, path in input_paths
            if identity == f"artifact:{parent_id}"
        ]
        if len(parent_matches) != 1:
            raise ProvenanceError(f"parent input is missing or duplicated: {parent_id}")
        _ACTIVE_RECORDER.verify_parent_artifact(parent_id, parent_matches[0])
    validation_contract = dict(validation)
    scope_id = validation_contract.get("scope_id")
    if validation_contract.get("status") == "passed":
        validation_contract.pop("success", None)
        validation_contract.pop("observed_fields", None)
        validation_contract.pop("field_evidence", None)
        if not scope_id or not validation_contract.get("source_ref"):
            raise ProvenanceError(
                f"passed validation requires scope_id and source_ref: {stage_id}"
            )
    elif validation_contract.get("status") == "not_applicable":
        validation_contract["success"] = None
        validation_contract["observed_fields"] = []
    elif validation_contract.get("status") == "inherited":
        validation_contract["success"] = None
        validation_contract["observed_fields"] = []
        validation_contract["parent_evidence"] = []
        for parent_id in parents:
            parent_path = next(
                path for identity, path in input_paths
                if identity == f"artifact:{parent_id}"
            )
            parent_record = read_json_strict(artifact_manifest_path(parent_path))
            parent_validation = parent_record.get("validation", {})
            validation_contract["parent_evidence"].append({
                "artifact_id": parent_id,
                "status": parent_validation.get("status"),
                "success": parent_validation.get("success"),
                "policy_id": parent_validation.get("policy_id"),
                "validated_fields": parent_validation.get("validated_fields", []),
                "field_evidence": parent_validation.get("field_evidence", []),
                "reader_scope_id": parent_validation.get("reader_scope_id"),
                "source_ref": parent_validation.get("source_ref"),
                "expected_row_count": parent_validation.get("expected_row_count"),
                "observed_row_count": parent_validation.get("observed_row_count"),
                "expected_batch_count": parent_validation.get("expected_batch_count"),
                "observed_unique_batch_count": parent_validation.get("observed_unique_batch_count"),
                "scope_kind": parent_validation.get("scope_kind"),
                "parent_reader_scope_id": parent_validation.get("parent_reader_scope_id"),
            })
    output_schema = _stage_output_schema(stage_id, input_paths)
    _ACTIVE_STAGE_CONTEXT = {
        "stage_id": stage_id,
        "artifact_id": artifact_id,
        "input_paths": input_paths,
        "input_records": input_records,
        "parents": parents,
        "configuration": configuration,
        "validation": validation_contract,
        "output_schema": output_schema,
        "expected": {
            "stage_id": stage_id,
            "artifact_id": artifact_id,
            "source_identity": _ACTIVE_RECORDER.source_identity,
            "configuration": configuration_identity(configuration),
            "inputs": input_records,
            "parents": parents,
            "validation": validation_contract,
            "runtime": _ACTIVE_RECORDER.runtime,
            "output_schema": output_schema,
        },
    }
    if validation_contract.get("status") == "passed":
        _ACTIVE_VALIDATION_TRACE = start_strict_validation_trace(
            stage_id=stage_id,
            scope_id=scope_id,
            expected_fields=validation_contract.get("validated_fields", []),
        )
    else:
        _ACTIVE_VALIDATION_TRACE = start_strict_validation_trace(
            stage_id=stage_id, scope_id=scope_id or stage_id, expected_fields=[]
        )


def _record_stage_artifact(
    path: Path,
    output_metadata: dict | None = None,
) -> None:
    global _ACTIVE_STAGE_CONTEXT, _ACTIVE_VALIDATION_TRACE
    if (_ACTIVE_RECORDER is None or _ACTIVE_STAGE_CONTEXT is None
            or _ACTIVE_VALIDATION_TRACE is None):
        raise ProvenanceError("output write has no active provenance stage")
    context = _ACTIVE_STAGE_CONTEXT
    trace = current_strict_validation_trace()
    if trace is None:
        raise ProvenanceError("active validation trace is missing from current context")
    events = list(trace.events)
    observed = sorted({event.field_name for event in events})
    validation = dict(context["validation"])
    expected_fields = validation.get("validated_fields", [])
    if validation.get("status") == "passed":
        if validation.get("policy_id") != VALIDATION_POLICY_ID:
            raise ProvenanceError(
                f"strict validation policy identity differs for {context['stage_id']}"
            )
        if trace.stage_id != context["stage_id"] or trace.scope_id != validation.get("scope_id"):
            raise ProvenanceError(f"validation trace identity differs for {context['stage_id']}")
        invocation_mode = validation.get("invocation_mode", "single")
        try:
            evidence = strict_validation_evidence(
                trace,
                invocation_mode=invocation_mode,
                expected_source_ref=validation.get("source_ref"),
                expected_row_count=validation.get("expected_row_count"),
            )
        except ValueError as exc:
            raise ProvenanceError(
                f"strict validation contract failed for {context['stage_id']}: {exc}"
            ) from exc
        validation.update(evidence)
        validation["success"] = True
    elif validation.get("status") == "not_applicable":
        if events:
            raise ProvenanceError(
                f"unexpected strict validation calls in {context['stage_id']}"
            )
        validation["success"] = None
    elif validation.get("status") == "inherited":
        if events:
            raise ProvenanceError(
                f"unexpected direct validator call in inherited stage {context['stage_id']}"
            )
        validation["success"] = None
    validation["observed_fields"] = observed
    final_input_records = [
        artifact_identity(path, repo_root=REPOSITORY_ROOT, artifact_id=identity)
        for identity, path in context["input_paths"]
    ]
    if final_input_records != context["input_records"]:
        raise ProvenanceError(
            f"stage input changed between capture and completion: {context['stage_id']}"
        )
    _ACTIVE_RECORDER.record_artifact(
        stage_id=context["stage_id"],
        artifact_id=context["artifact_id"],
        output_path=path,
        inputs=final_input_records,
        parents=context["parents"],
        configuration=context["configuration"],
        validation=validation,
        output_metadata=output_metadata,
        cache_disposition="CACHE_MISS",
    )
    stop_strict_validation_trace(_ACTIVE_VALIDATION_TRACE)
    _ACTIVE_VALIDATION_TRACE = None
    _ACTIVE_STAGE_CONTEXT = None


def _save(df: pd.DataFrame, path: Path) -> None:
    path = Path(path)
    if _ACTIVE_RECORDER is None:
        raise ProvenanceError("refusing to write without an active provenance run")
    if not path.parent.resolve().is_relative_to(_ACTIVE_RECORDER.run_root.resolve()):
        raise ProvenanceError("refusing to write aggregation output outside run staging")
    temp = path.with_name(f".{path.name}.{uuid.uuid4().hex}.partial")
    path.parent.mkdir(parents=True, exist_ok=True)
    # Reader-scope objects are execution-local evidence and must not be
    # serialized into Parquet's pandas metadata.
    df.attrs = {}
    df.to_parquet(temp, index=False, engine="pyarrow", compression="zstd")
    parquet_meta = parquet_structural_metadata(temp)
    schema_contract = _ACTIVE_STAGE_CONTEXT.get("output_schema")
    if schema_contract:
        validate_parquet_schema_contract(parquet_meta, schema_contract)
    publish_temp_exclusive(temp, path)
    _record_stage_artifact(
        path,
        parquet_meta,
    )


def _skip_if_exists(path: Path, *, stage_id: str | None = None) -> bool:
    """Only reuse an artifact whose complete provenance contract verifies."""
    global _ACTIVE_STAGE_CONTEXT, _ACTIVE_VALIDATION_TRACE
    path = Path(path)
    if not path.exists():
        return False
    if _ACTIVE_STAGE_CONTEXT is None:
        raise CacheProvenanceError(
            CACHE_REBUILD_REQUIRED,
            f"existing artifact has no active expected identity: {path.name}",
        )
    expected = _ACTIVE_STAGE_CONTEXT["expected"]
    if stage_id is not None and expected["stage_id"] != stage_id:
        raise CacheProvenanceError(CACHE_REBUILD_REQUIRED, "stage identity mismatch")
    result = validate_cached_artifact(
        path,
        expected=expected,
        repo_root=REPOSITORY_ROOT,
    )
    if result == CACHE_HIT_VERIFIED:
        if _ACTIVE_RECORDER is None or _ACTIVE_VALIDATION_TRACE is None:
            raise ProvenanceError("cache hit has no active run validation context")
        trace = current_strict_validation_trace()
        if trace is None or trace.events:
            raise ProvenanceError("validation ran before cache decision")
        stop_strict_validation_trace(_ACTIVE_VALIDATION_TRACE)
        _ACTIVE_VALIDATION_TRACE = None
        _ACTIVE_RECORDER.record_cache_hit(
            stage_id=expected["stage_id"],
            artifact_manifest=read_json_strict(artifact_manifest_path(path)),
            manifest_path=artifact_manifest_path(path),
        )
        _ACTIVE_STAGE_CONTEXT = None
        return True
    raise CacheProvenanceError(CACHE_REBUILD_REQUIRED, "cache is not verified")


# ---------------------------------------------------------------------------
# Phase A: L2 CSV → parquet (skip if exists)
# ---------------------------------------------------------------------------

def phase_a_l2_to_parquet() -> Path:
    out_path = _interim_dir() / "l2_base.parquet"
    raw_path = resolve_raw_path("asuseL2")
    _begin_stage(
        "A_L2_BASE", "l2_base", [("input:asuseL2", raw_path)], [],
        {"chunk_size": 50_000, "expected_rows": L2_ROW_COUNT,
         "preserve_nonempty_token_columns": ["b2i204", "b2i220", "b2i215"]},
        {"status": "passed", "policy_id": VALIDATION_POLICY_ID,
         "validated_fields": ["b2i204", "b2i220", "b2i215"],
         "scope_id": "input:asuseL2", "source_ref": raw_path.resolve().as_posix(),
         "expected_row_count": L2_ROW_COUNT,
         "invocation_mode": "aligned_chunks"},
    )
    if _skip_if_exists(out_path, stage_id="A_L2_BASE"):
        log.info("[A] Verified L2 cache hit: %s", out_path)
        return out_path
    log.info("[A] Converting L2 CSV → parquet in chunks …")
    parts = []
    for chunk in iter_csv_chunks(
        resolve_raw_path("asuseL2"), chunksize=50_000,
        preserve_nonempty_token_columns=("b2i204", "b2i220", "b2i215"),
        validation_scope_id="input:asuseL2",
        expected_row_count=L2_ROW_COUNT,
    ):
        for field in ("b2i204", "b2i220", "b2i215"):
            chunk[field] = strict_numeric_frame_column(
                chunk, field_name=field, scope_id="input:asuseL2"
            )
        parts.append(chunk)
    l2 = pd.concat(parts, ignore_index=True)
    del parts; gc.collect()
    assert len(l2) == L2_ROW_COUNT
    _save(l2, out_path)
    log.info("[A] L2 parquet written: %s (%s)", out_path, l2.shape)
    del l2; gc.collect()
    return out_path


def phase_a_l2_derived() -> Path:
    out_path = _interim_dir() / "l2_derived.parquet"
    l2_path = _interim_dir() / "l2_base.parquet"
    _begin_stage(
        "A_L2_DERIVED", "l2_derived", [("artifact:l2_base", l2_path)], ["l2_base"],
        {"source_artifact": "l2_base", "derived_features": [
            "ownership_form", "is_exporter",
            "tenure_under_current_owner_at_location", "b2i215_invalid_year_flag",
        ]},
        {"status": "passed", "policy_id": VALIDATION_POLICY_ID,
         "validated_fields": ["b2i204", "b2i220", "b2i215"],
         "scope_id": "artifact:l2_base", "source_ref": "artifact:l2_base",
         "expected_row_count": L2_ROW_COUNT},
    )
    if _skip_if_exists(out_path, stage_id="A_L2_DERIVED"):
        log.info("[A] Verified L2-derived cache hit: %s", out_path)
        return out_path
    cols = list(KEY) + ["b2i204", "b2i215", "b2i220"]
    l2_slim = pq.read_table(l2_path,
                             columns=cols).to_pandas()
    _bind_parent_artifact_frame(
        l2_slim, logical_scope_id="artifact:l2_base", source_ref="artifact:l2_base",
        expected_row_count=L2_ROW_COUNT,
    )
    derived = derive_l2_features(l2_slim)
    _save(derived, out_path)
    log.info("[A] L2 derived written: %s (%s)", out_path, derived.shape)
    del l2_slim, derived; gc.collect()
    return out_path


# ---------------------------------------------------------------------------
# Phase B: L3 reference period (1:1 merge)
# ---------------------------------------------------------------------------

def phase_b_l3() -> Path:
    out_path = _interim_dir() / "l3_base.parquet"
    raw_path = resolve_raw_path("asuseL3")
    _begin_stage(
        "B_L3_BASE", "l3_base", [("input:asuseL3", raw_path)], [],
        {"loader": "load_l3", "expected_rows": L2_ROW_COUNT},
        {"status": "not_applicable", "policy_id": None, "validated_fields": []},
    )
    if _skip_if_exists(out_path, stage_id="B_L3_BASE"):
        log.info("[B] Verified L3 cache hit: %s", out_path)
        return out_path
    log.info("[B] Loading L3 …")
    l3 = load_l3()
    assert len(l3) == L2_ROW_COUNT
    _save(l3, out_path)
    log.info("[B] L3 written: %s (%s)", out_path, l3.shape)
    del l3; gc.collect()
    return out_path


# ---------------------------------------------------------------------------
# Phase C: L6 orphan preservation
# ---------------------------------------------------------------------------

def phase_c_orphans(l2_keys_str: set[str]) -> int:
    out_path = _interim_dir() / "l6_orphan_rows.parquet"
    l2_path = _interim_dir() / "l2_base.parquet"
    l6_path = resolve_raw_path("asuseL6")
    _begin_stage(
        "C_L6_ORPHANS", "l6_orphan_rows", [("input:asuseL6", l6_path),
                                             ("artifact:l2_base", l2_path)],
        ["l2_base"], {"purpose": "preserve_l6_orphans"},
        {"status": "not_applicable", "policy_id": None, "validated_fields": []},
    )
    if _skip_if_exists(out_path, stage_id="C_L6_ORPHANS"):
        n = pq.read_metadata(out_path).num_rows
        log.info("[C] Verified L6 orphan cache hit (%d rows)", n)
        return n
    log.info("[C] Building L6 orphan parquet …")
    kept = []
    for chunk in iter_csv_chunks(resolve_raw_path("asuseL6"),
                                  chunksize=500_000):
        ks = (chunk["fsu"].astype("string")
              .str.cat(chunk["segno"].astype("string"), sep="|")
              .str.cat(chunk["sss"].astype("string"), sep="|")
              .str.cat(chunk["estno"].astype("string"), sep="|"))
        mask = ~ks.isin(l2_keys_str)
        if mask.any():
            kept.append(chunk.loc[mask].copy())
    orphans = (pd.concat(kept, ignore_index=True) if kept
               else read_csv_safe(l6_path, nrows=0))
    _save(orphans, out_path)
    log.info("[C] Orphan parquet: %d rows", len(orphans))
    n = len(orphans); del orphans; gc.collect()
    return n


# ---------------------------------------------------------------------------
# Phase D: per-aggregator (skip-if-exists)
# ---------------------------------------------------------------------------

AGG_ENTRIES = [
    ("L5",  "l5_agg.parquet",  aggregate_l5,  "noargs"),
    ("L6",  "l6_agg.parquet",  aggregate_l6,  "l2_keys"),
    ("L7",  "l7_agg.parquet",  aggregate_l7,  "noargs"),
    ("L8",  "l8_agg.parquet",  aggregate_l8,  "noargs"),
    ("L9",  "l9_agg.parquet",  aggregate_l9,  "noargs"),
    ("L10", "l10_agg.parquet", aggregate_l10, "noargs"),
    ("L11", "l11_agg.parquet", aggregate_l11, "noargs"),
    ("L12", "l12_agg.parquet", aggregate_l12, "noargs"),
    ("L15", "l15_agg.parquet", aggregate_l15, "noargs"),
]

AGG_VALIDATION_FIELDS = {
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


def phase_d_aggregates(l2_keys_tuple: set[tuple]) -> dict[str, dict]:
    stats: dict[str, dict] = {}
    for tag, fname, fn, argspec in AGG_ENTRIES:
        out_path = _interim_dir() / fname
        raw_path = resolve_raw_path(f"asuse{tag}")
        inputs = [(f"input:asuse{tag}", raw_path)]
        parents: list[str] = []
        if argspec == "l2_keys":
            l2_path = _interim_dir() / "l2_base.parquet"
            inputs.append(("artifact:l2_base", l2_path))
            parents.append("l2_base")
        stage_id = f"D_{tag}"
        fields = AGG_VALIDATION_FIELDS[tag]
        _begin_stage(
            stage_id, f"{tag.lower()}_agg", inputs, parents,
            {"table": tag, "aggregator": fn.__name__, "argument_spec": argspec},
            {"status": "passed", "policy_id": VALIDATION_POLICY_ID,
             "validated_fields": fields,
             "scope_id": ("filtered_input:asuseL6:l2_keyset" if tag == "L6"
                          else f"input:asuse{tag}"),
             "source_ref": (f"filtered:{raw_path.resolve().as_posix()}:l2_keyset" if tag == "L6"
                        else raw_path.resolve().as_posix()),
             "invocation_mode": "aligned_chunks" if tag == "L11" else "single"},
        )
        if _skip_if_exists(out_path, stage_id=stage_id):
            meta = pq.read_metadata(out_path)
            stats[tag] = {
                "rows": meta.num_rows,
                "cols": meta.num_columns,
                "elapsed": 0.0,
                "cached": True,
            }
            log.info("[D] %s verified cache: %s (rows=%d cols=%d)",
                     tag, out_path, meta.num_rows, meta.num_columns)
            continue
        t0 = time.perf_counter()
        log.info("[D] Running %s …", tag)
        if argspec == "l2_keys":
            agg = fn(l2_keys_tuple)
        else:
            agg = fn()
        elapsed = time.perf_counter() - t0
        _save(agg, out_path)
        stats[tag] = {
            "rows": len(agg),
            "cols": agg.shape[1],
            "elapsed": round(elapsed, 2),
            "cached": False,
        }
        log.info("[D] %s done: %d rows, %d cols, %.1fs",
                 tag, len(agg), agg.shape[1], elapsed)
        del agg; gc.collect()
    return stats


# ---------------------------------------------------------------------------
# Phase E: master assembly (pyarrow-based, memory-safe)
# ---------------------------------------------------------------------------

def _rename_duplicate_key_cols(table: pa.Table, keep_key: bool) -> pa.Table:
    """If an aux table carries fsu/segno/sss/estno plus level/sch/etc.,
    drop the admin duplicates to avoid name collisions on merge.
    """
    drop_cols = []
    for c in table.column_names:
        if c in ("sch", "sec", "nssreg", "dist", "strm", "sstrm", "subrnd",
                  "sro", "level", "mlt"):
            drop_cols.append(c)
    if not keep_key:
        for c in KEY:
            if c in table.column_names:
                drop_cols.append(c)
    return table.drop(drop_cols) if drop_cols else table


def _merge_tables(left: pd.DataFrame, right: pa.Table,
                   step: str) -> pd.DataFrame:
    right_df = right.to_pandas()
    before = len(left)
    merged = left.merge(right_df, on=KEY, how="left")
    after = len(merged)
    log.info("[E] merge %s: %d → %d rows (unique: %s)", step, before, after,
             "ok" if not merged.duplicated(subset=KEY).any() else "FAIL")
    assert after == L2_ROW_COUNT, f"{step} row count broke: {after}"
    assert not merged.duplicated(subset=KEY).any()
    del right_df; gc.collect()
    return merged


def phase_e_master() -> tuple[Path, pd.DataFrame]:
    out_path = _processed_dir() / "master_establishment.parquet"
    interim = _interim_dir()
    parent_paths = [
        ("artifact:l2_base", interim / "l2_base.parquet"),
        ("artifact:l2_derived", interim / "l2_derived.parquet"),
        ("artifact:l3_base", interim / "l3_base.parquet"),
        *[(f"artifact:{tag.lower()}_agg", interim / fname)
          for tag, fname, *_ in AGG_ENTRIES],
    ]
    parent_ids = [identity.removeprefix("artifact:") for identity, _ in parent_paths]
    _begin_stage(
        "E_MASTER", "master_establishment", parent_paths, parent_ids,
        {"join": "left", "keys": list(KEY), "expected_rows": L2_ROW_COUNT,
         "source_artifacts": parent_ids},
        {"status": "inherited", "policy_id": VALIDATION_POLICY_ID,
         "validated_fields": [], "inherited_validation_from": parent_ids},
    )
    if _skip_if_exists(out_path, stage_id="E_MASTER"):
        log.info("[E] Verified master cache hit: %s", out_path)
        master = pd.read_parquet(out_path, engine="pyarrow")
        return out_path, master
    log.info("[E] Building master …")
    master = pd.read_parquet(interim / "l2_base.parquet",
                              engine="pyarrow")

    # L2 derived
    derived = pq.read_table(interim / "l2_derived.parquet")
    master = _merge_tables(master, _rename_duplicate_key_cols(derived, True),
                            "L2 derived")
    del derived; gc.collect()

    # L3 (drop its admin duplicates; keep its b2pt* features)
    l3t = pq.read_table(interim / "l3_base.parquet")
    l3t = _rename_duplicate_key_cols(l3t, True)
    master = _merge_tables(master, l3t, "L3")
    del l3t; gc.collect()

    for tag, fname, *_ in AGG_ENTRIES:
        p = interim / fname
        t = pq.read_table(p)
        t = _rename_duplicate_key_cols(t, True)
        master = _merge_tables(master, t, tag)
        del t; gc.collect()

    _save(master, out_path)
    log.info("[E] Master written: %s (shape=%s)", out_path, master.shape)
    return out_path, master


# ---------------------------------------------------------------------------
# Phase F: run report
# ---------------------------------------------------------------------------

def phase_f_report(agg_stats: dict[str, dict], orphan_count: int,
                    master: pd.DataFrame) -> Path:
    if _ACTIVE_RECORDER is None:
        raise ProvenanceError("summary requires an active provenance run")
    report_path = _ACTIVE_RECORDER.run_root / "run_summary.md"
    master_path = _processed_dir() / "master_establishment.parquet"
    _begin_stage(
        "F_RUN_SUMMARY", "run_summary",
        [("artifact:master_establishment", master_path)],
        ["master_establishment"],
        {"summary_schema": "stage2_run_summary_v1", "includes_row_values": False},
        {"status": "inherited", "policy_id": VALIDATION_POLICY_ID,
         "validated_fields": [], "inherited_validation_from": ["master_establishment"]},
    )
    if _skip_if_exists(report_path, stage_id="F_RUN_SUMMARY"):
        return report_path
    lines: list[str] = []
    lines.append("# Stage-2 aggregation run\n")
    lines.append(f"- Date (local): {time.strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append(f"- L2 base rows: **{L2_ROW_COUNT:,}**")
    lines.append(f"- L6 orphan rows preserved: **{orphan_count:,}**")
    lines.append(f"- Master rows after all joins: **{len(master):,}**")
    lines.append(f"- Master columns: **{master.shape[1]}**")
    lines.append("- Output: `processed/master_establishment.parquet` in this run's staging directory\n")

    lines.append("## Aggregator statistics\n")
    lines.append("| table | rows | cols | elapsed (s) | cached | coverage of L2 (%) |")
    lines.append("|---|---:|---:|---:|---|---:|")
    for tag, _, *_ in AGG_ENTRIES:
        s = agg_stats[tag]
        cov = 100.0 * s["rows"] / L2_ROW_COUNT
        lines.append(f"| {tag} | {s['rows']:,} | {s['cols']} | "
                     f"{s['elapsed']:.2f} | {s['cached']} | {cov:.3f} |")
    lines.append("")

    # Missingness by family
    lines.append("## Missingness on master (feature families)\n")
    feature_families: dict[str, list[str]] = {}
    for fam, pats in {
        "L2 derived": lambda c: c in ("ownership_form", "is_exporter",
                                       "tenure_under_current_owner_at_location",
                                       "b2i215_invalid_year_flag"),
        "L5 opex":    lambda c: c.startswith("opex_") or c.startswith("l5_"),
        "L6 receipts": lambda c: c.startswith("receipts_") or c.startswith("l6_"),
        "L7 other receipts": lambda c: (c.startswith("other_receipts_")
                                         or c.startswith("grants_")
                                         or c.startswith("pct_receipts_")
                                         or c.startswith("l7_")),
        "L8 GVA / NVA": lambda c: ("value_added" in c or "output_" in c
                                     or "intermediate_consumption" in c
                                     or "emoluments_non_market" in c
                                     or "subtotal_non_market" in c
                                     or c.startswith("pct_block7_")
                                     or c.startswith("l8_")),
        "L9 employment": lambda c: c.startswith("employment_") or c.startswith("l9_"),
        "L10 compensation": lambda c: c.startswith("compensation_") or c.startswith("l10_"),
        "L11 fixed assets": lambda c: c.startswith("fixed_assets_") or c.startswith("l11_"),
        "L12 loans": lambda c: (c.startswith("outstanding_loan_")
                                 or c.startswith("loans_")
                                 or c.startswith("l12_")),
        "L15 ICT": lambda c: c.startswith("ict_") or c.startswith("l15_"),
    }.items():
        feature_families[fam] = [c for c in master.columns if pats(c)]

    for fam, cols in feature_families.items():
        lines.append(f"### {fam} ({len(cols)} columns)\n")
        if not cols:
            lines.append("_none_\n")
            continue
        rows_out = []
        for c in cols:
            miss = int(master[c].isna().sum())
            pct = 100.0 * miss / len(master)
            rows_out.append((c, str(master[c].dtype), miss, round(pct, 3),
                              len(master) - miss))
        tbl = pd.DataFrame(rows_out,
                            columns=["feature", "dtype", "n_missing",
                                      "pct_missing", "n_present"])
        lines.append(tbl.to_markdown(index=False))
        lines.append("")

    lines.append("## Invariants enforced\n")
    lines.append("- Composite keys preserved as `string` dtype throughout.")
    lines.append("- Master row count = 712,651 at every merge step (asserted).")
    lines.append("- Raw CSVs were not modified.")
    lines.append("- Missing records produce NaN on every joined feature.")
    lines.append("- L6 orphans (32,806 rows) preserved; NOT in master.")
    lines.append("- Item 1120 excluded from all monetary sums.")
    lines.append("- L12 outstanding grand total prefers item 1119 (NOT 1129).")
    lines.append("- L11 column semantics: owned MV (c3), hired MV (c4), net additions (c5), rent payable (c6).")
    lines.append("- L8 is Block 7 (GVA/NVA), not Block 12 inventories (data-level correction).")
    lines.append("- L9 Block 8 employment items are 781-793 (not 909-939; those are L10 Block 9 compensation).")
    lines.append("- L7 feature names use 'other_receipts' / 'grants_donations' — never 'export'.")
    lines.append("- L15 items b13i1325 and b13i1326 are excluded (D9).")

    write_bytes_exclusive(report_path, "\n".join(lines).encode("utf-8"))
    _record_stage_artifact(
        report_path,
        {"format": "markdown", "lines": len(lines)},
    )
    log.info("[F] Report written: %s", report_path)
    return report_path


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    global _ACTIVE_RECORDER, log
    _D_TMP.mkdir(parents=True, exist_ok=True)
    if not log.handlers:
        log.setLevel(logging.INFO)
        log.addHandler(logging.StreamHandler())
        log.propagate = False
    pa.set_cpu_count(1)

    git_head, dirty = _capture_git_identity()
    source_identity = build_source_identity(
        REPOSITORY_ROOT, git_head=git_head, worktree_dirty=dirty
    )
    run_id = f"stage2-{time.strftime('%Y%m%dT%H%M%SZ', time.gmtime())}-{uuid.uuid4().hex}"
    run_root = config.DATA_DIR / "staging" / "aggregation_runs" / run_id
    _ACTIVE_RECORDER = AggregationRunRecorder(
        run_root=run_root,
        run_id=run_id,
        repo_root=REPOSITORY_ROOT,
        source_identity=source_identity,
        runtime=runtime_identity(),
    )
    log.info("Stage-2 driver started. Staging root: %s", run_root)

    try:
        phase_a_l2_to_parquet()
        phase_a_l2_derived()
        phase_b_l3()

        # L2 key sets are used for L6 orphan preservation and aggregation.
        l2_path = _interim_dir() / "l2_base.parquet"
        l2_keys_df = pq.read_table(l2_path, columns=list(KEY)).to_pandas()
        l2_keys_str = set(l2_keys_df["fsu"].astype("string")
                           .str.cat(l2_keys_df["segno"].astype("string"), sep="|")
                           .str.cat(l2_keys_df["sss"].astype("string"), sep="|")
                           .str.cat(l2_keys_df["estno"].astype("string"), sep="|")
                           .tolist())
        l2_keys_tuple = {tuple(x) for x in l2_keys_df[list(KEY)].astype("string").to_numpy()}
        del l2_keys_df; gc.collect()

        orphan_count = phase_c_orphans(l2_keys_str)
        del l2_keys_str; gc.collect()

        agg_stats = phase_d_aggregates(l2_keys_tuple)
        del l2_keys_tuple; gc.collect()

        _, master = phase_e_master()
        phase_f_report(agg_stats, orphan_count, master)
        del master; gc.collect()

        current_head, _ = _capture_git_identity()
        final_source_identity = build_source_identity(
            REPOSITORY_ROOT, git_head=current_head,
            worktree_dirty=source_identity["worktree_dirty"],
        )
        if current_head != git_head or (
            final_source_identity["source_bundle_sha256"]
            != source_identity["source_bundle_sha256"]
        ):
            raise ProvenanceError("execution-relevant source changed during the run")
        _ACTIVE_RECORDER.mark_complete()
        log.info("Stage-2 driver completed successfully: %s", run_root)
    except BaseException as exc:
        _mark_active_run_failed(exc)
        raise


def _mark_active_run_failed(exc: BaseException) -> None:
    """Reset any stage trace and persist failure without a success binding."""
    global _ACTIVE_VALIDATION_TRACE, _ACTIVE_STAGE_CONTEXT
    if _ACTIVE_VALIDATION_TRACE is not None:
        stop_strict_validation_trace(_ACTIVE_VALIDATION_TRACE)
        _ACTIVE_VALIDATION_TRACE = None
    _ACTIVE_STAGE_CONTEXT = None
    if _ACTIVE_RECORDER is None:
        raise ProvenanceError("cannot record aggregation failure without an active run")
    _ACTIVE_RECORDER.mark_failed(exc)


if __name__ == "__main__":
    main()
