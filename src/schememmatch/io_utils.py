"""I/O helpers: dtype-controlled CSV reads, chunked streams, parquet writes.

Design goals:
- Preserve leading zeros in identifier columns (Rule 4): all composite-key
  columns are read as `string`.
- Never coerce missing values silently (Rules 2, 3).
- Support very large CSVs (L5/L6/L11 are hundreds of MB) via chunking.
"""
from __future__ import annotations

from contextvars import ContextVar, Token
from dataclasses import dataclass, field
import hashlib
from pathlib import Path
from typing import Iterator, Sequence
from uuid import uuid4
import weakref

import numpy as np
import pandas as pd

from .config import COMPOSITE_KEY, DEFAULT_CHUNK_SIZE, RAW_DIR

@dataclass(frozen=True)
class StrictValidationTrace:
    stage_id: str
    scope_id: str
    expected_fields: tuple[str, ...]
    trace_id: str
    events: tuple["ValidationEvent", ...] = ()


@dataclass(frozen=True)
class ReaderIssuedValidationScope:
    """Immutable, data-free snapshot; not a cryptographic same-process trust token."""

    reader_scope_id: str
    scope_id: str
    source_ref: str
    expected_fields: tuple[str, ...]
    batch_ids: tuple[int, ...]
    batch_rows: tuple[tuple[int, int], ...]
    expected_row_count: int
    complete: bool
    scope_kind: str = "csv_full"
    parent_reader_scope_id: str | None = None


@dataclass(frozen=True)
class ValidationEvent:
    stage_id: str
    scope_id: str
    field_name: str
    element_count: int
    reader_scope_id: str
    batch_id: int
    batch_token: str
    success: bool


@dataclass
class _BatchState:
    batch_id: int
    batch_token: str
    row_count: int
    frame_ref: weakref.ReferenceType
    field_digests: dict[str, str]
    frame_digest: str
    frame_columns: tuple[str, ...]
    frame_dtypes: tuple[str, ...]
    consumed_fields: set[str] = field(default_factory=set)


@dataclass
class _ReaderScopeState:
    reader_scope_id: str
    trace_id: str
    stage_id: str
    logical_scope_id: str
    source_ref: str
    expected_fields: tuple[str, ...]
    scope_kind: str
    parent_reader_scope_id: str | None
    declared_row_count: int | None
    batches: dict[int, _BatchState] = field(default_factory=dict)
    row_count: int = 0
    complete: bool = False
    failed: bool = False
    field_hashers: dict[str, object] = field(default_factory=dict)
    filtered_batch_ids: list[int] = field(default_factory=list)
    filtered_row_hasher: object | None = None
    filtered_columns: tuple[str, ...] | None = None
    filtered_dtypes: tuple[str, ...] | None = None
    filtered_row_count: int = 0

    def snapshot(self) -> ReaderIssuedValidationScope:
        return ReaderIssuedValidationScope(
            reader_scope_id=self.reader_scope_id,
            scope_id=self.logical_scope_id,
            source_ref=self.source_ref,
            expected_fields=self.expected_fields,
            batch_ids=tuple(self.batches),
            batch_rows=tuple((key, value.row_count) for key, value in self.batches.items()),
            expected_row_count=self.row_count,
            complete=self.complete and not self.failed,
            scope_kind=self.scope_kind,
            parent_reader_scope_id=self.parent_reader_scope_id,
        )


@dataclass(frozen=True)
class _FrameBinding:
    frame_ref: weakref.ReferenceType
    reader_scope_id: str
    batch_id: int


_VALIDATION_SCOPE_ATTR = "_schememmatch_reader_validation_scope"
_VALIDATION_BATCH_ATTR = "_schememmatch_reader_batch_id"
_READER_SCOPES: dict[str, _ReaderScopeState] = {}
_FRAME_BINDINGS: dict[int, _FrameBinding] = {}


def _column_fingerprint_bytes(series: pd.Series) -> bytes:
    fingerprints = pd.util.hash_pandas_object(series, index=False, categorize=False)
    return fingerprints.to_numpy(dtype="uint64").tobytes()


def _column_digest(series: pd.Series) -> str:
    """Hash transient pandas value fingerprints; raw values never enter evidence."""
    return hashlib.sha256(_column_fingerprint_bytes(series)).hexdigest()


def _dataframe_fingerprint(frame: pd.DataFrame) -> tuple[str, tuple[str, ...], tuple[str, ...]]:
    """Return a data-free ordered frame fingerprint for reader-bound filtering."""
    columns = tuple(str(column) for column in frame.columns)
    dtypes = tuple(str(dtype) for dtype in frame.dtypes)
    row_hashes = pd.util.hash_pandas_object(
        frame, index=False, categorize=False
    ).to_numpy(dtype="uint64").tobytes()
    digest = hashlib.sha256()
    digest.update(repr(columns).encode("utf-8"))
    digest.update(repr(dtypes).encode("utf-8"))
    digest.update(row_hashes)
    return digest.hexdigest(), columns, dtypes


def _bind_frame(state: _ReaderScopeState, frame: pd.DataFrame, batch_id: int) -> None:
    if not isinstance(frame, pd.DataFrame):
        raise TypeError("reader yielded a non-DataFrame batch")
    if any(field_name not in frame.columns for field_name in state.expected_fields):
        raise ValueError("reader batch is missing a declared validation field")
    if batch_id in state.batches:
        raise ValueError("reader attempted to issue a duplicate batch identity")
    fingerprints = {
        name: _column_fingerprint_bytes(frame[name]) for name in state.expected_fields
    }
    digests = {
        name: hashlib.sha256(value).hexdigest()
        for name, value in fingerprints.items()
    }
    for name, value in fingerprints.items():
        state.field_hashers[name].update(value)
    token = uuid4().hex
    frame_id = id(frame)

    def _discard(reference: weakref.ReferenceType, *, key: int = frame_id) -> None:
        prior = _FRAME_BINDINGS.get(key)
        if prior is not None and prior.frame_ref is reference:
            _FRAME_BINDINGS.pop(key, None)

    reference = weakref.ref(frame, _discard)
    state.batches[batch_id] = _BatchState(
        batch_id=batch_id, batch_token=token, row_count=len(frame),
        frame_ref=reference, field_digests=digests,
        frame_digest=_dataframe_fingerprint(frame)[0],
        frame_columns=tuple(str(column) for column in frame.columns),
        frame_dtypes=tuple(str(dtype) for dtype in frame.dtypes),
    )
    state.row_count += len(frame)
    _FRAME_BINDINGS[frame_id] = _FrameBinding(reference, state.reader_scope_id, batch_id)
    # Attributes are a read-only convenience snapshot, never the authority.
    frame.attrs[_VALIDATION_SCOPE_ATTR] = state.snapshot()
    frame.attrs[_VALIDATION_BATCH_ATTR] = batch_id


def _new_reader_scope(
    *, trace: StrictValidationTrace, logical_scope_id: str, source_ref: str,
    scope_kind: str, declared_row_count: int | None = None,
    parent_reader_scope_id: str | None = None,
) -> _ReaderScopeState:
    """Create private process-local evidence for a controlled ingestion boundary.

    The registry prevents ordinary public-API fabrication and replay. It is
    not a cryptographic boundary against malicious code in this process.
    """
    if logical_scope_id != trace.scope_id:
        raise ValueError("reader scope does not match the active stage scope")
    if type(source_ref) is not str or not source_ref.strip():
        raise ValueError("source_ref must be a non-empty logical input identity")
    if declared_row_count is not None and (
        type(declared_row_count) is not int or declared_row_count <= 0
    ):
        raise ValueError("declared reader row count must be a positive integer")
    state = _ReaderScopeState(
        reader_scope_id=uuid4().hex, trace_id=trace.trace_id,
        stage_id=trace.stage_id, logical_scope_id=logical_scope_id,
        source_ref=source_ref, expected_fields=trace.expected_fields,
        scope_kind=scope_kind, parent_reader_scope_id=parent_reader_scope_id,
        declared_row_count=declared_row_count,
    )
    state.field_hashers = {
        field_name: hashlib.sha256() for field_name in trace.expected_fields
    }
    _READER_SCOPES[state.reader_scope_id] = state
    return state


def _bind_derived_frame(
    frame: pd.DataFrame, *, source_reader_scope_id: str,
    logical_scope_id: str, source_ref: str, expected_row_count: int,
    scope_kind: str = "csv_full_derived",
    selection_applied: bool = False,
) -> pd.DataFrame:
    """Internal-only binding for controlled full-read/filtered transforms.

    The source reader must already have exhausted normally. Full transforms
    must match its ordered validation-field fingerprints; filtered transforms
    are explicitly a child population and retain the parent scope ID.
    """
    trace = _STRICT_VALIDATION_TRACE.get()
    parent = _READER_SCOPES.get(source_reader_scope_id)
    if trace is None or parent is None or parent.trace_id != trace.trace_id:
        raise ValueError("derived validation frame has no active completed reader parent")
    if not parent.complete or parent.failed:
        raise ValueError("derived validation frame requires normal parent reader exhaustion")
    if logical_scope_id != trace.scope_id:
        raise ValueError("derived validation frame differs from active stage scope")
    if type(expected_row_count) is not int or expected_row_count != len(frame):
        raise ValueError("derived frame row count differs from its explicit contract")
    if selection_applied:
        raise ValueError(
            "filtered frames must be bound through reader-issued key selection"
        )
    else:
        if expected_row_count != parent.row_count:
            raise ValueError("full derived frame row count differs from reader scope")
        for field_name in trace.expected_fields:
            if field_name not in frame.columns:
                raise ValueError("full derived frame is missing a declared validation field")
            fingerprints = pd.util.hash_pandas_object(
                frame[field_name], index=False, categorize=False
            ).to_numpy(dtype="uint64").tobytes()
            if hashlib.sha256(fingerprints).hexdigest() != parent.field_hashers[field_name].hexdigest():
                raise ValueError("full derived frame differs from ordered reader field values")
    state = _new_reader_scope(
        trace=trace, logical_scope_id=logical_scope_id, source_ref=source_ref,
        scope_kind=scope_kind, declared_row_count=expected_row_count,
        parent_reader_scope_id=source_reader_scope_id,
    )
    _bind_frame(state, frame, 0)
    state.declared_row_count = expected_row_count
    state.complete = True
    frame.attrs[_VALIDATION_SCOPE_ATTR] = state.snapshot()
    return frame


def _select_reader_key_matches(
    frame: pd.DataFrame,
    *,
    key_columns: Sequence[str],
    accepted_keys: set[str],
) -> pd.DataFrame:
    """Select matching rows from one exact, unmodified reader-issued batch.

    The selection itself is computed here, rather than accepting a caller-made
    subset or mask. Its ordered row fingerprint is accumulated in private
    reader state for comparison with the final materialized child frame.
    """
    trace = _STRICT_VALIDATION_TRACE.get()
    binding = _FRAME_BINDINGS.get(id(frame))
    if trace is None or binding is None or binding.frame_ref() is not frame:
        raise ValueError("filtered selection requires an exact reader-issued frame")
    state = _READER_SCOPES.get(binding.reader_scope_id)
    batch = state.batches.get(binding.batch_id) if state is not None else None
    if (state is None or batch is None or state.trace_id != trace.trace_id
            or state.logical_scope_id != trace.scope_id or state.complete or state.failed
            or batch.frame_ref() is not frame):
        raise ValueError("filtered selection is outside its active reader batch")
    if binding.batch_id in state.filtered_batch_ids:
        raise ValueError("reader batch was already selected or replayed")
    if binding.batch_id != len(state.filtered_batch_ids):
        raise ValueError("filtered reader batches must be selected in source order")
    digest, columns, dtypes = _dataframe_fingerprint(frame)
    if (digest != batch.frame_digest or columns != batch.frame_columns
            or dtypes != batch.frame_dtypes):
        raise ValueError("reader batch changed before filtered selection")
    keys = tuple(key_columns)
    if (not keys or any(type(column) is not str or column not in frame.columns
                        for column in keys)):
        raise ValueError("filtered selection key columns are invalid")
    if type(accepted_keys) is not set or any(type(key) is not str for key in accepted_keys):
        raise ValueError("filtered selection keys must be a set of strings")
    joined = frame[keys[0]].astype(str)
    for column in keys[1:]:
        joined = joined + "|" + frame[column].astype(str)
    selected = frame.loc[joined.isin(accepted_keys)].copy()
    if state.filtered_row_hasher is None:
        state.filtered_row_hasher = hashlib.sha256()
        state.filtered_columns = columns
        state.filtered_dtypes = dtypes
    elif state.filtered_columns != columns or state.filtered_dtypes != dtypes:
        raise ValueError("reader batch schema changed during filtered selection")
    selected_row_hashes = pd.util.hash_pandas_object(
        selected, index=False, categorize=False
    ).to_numpy(dtype="uint64").tobytes()
    state.filtered_row_hasher.update(selected_row_hashes)
    state.filtered_row_count += len(selected)
    state.filtered_batch_ids.append(binding.batch_id)
    return selected


def _bind_reader_key_filtered_frame(
    frame: pd.DataFrame,
    *,
    source_reader_scope_id: str,
    logical_scope_id: str,
    source_ref: str,
    expected_row_count: int,
) -> pd.DataFrame:
    """Bind a child only when all source batches selected it in order."""
    trace = _STRICT_VALIDATION_TRACE.get()
    parent = _READER_SCOPES.get(source_reader_scope_id)
    if trace is None or parent is None or parent.trace_id != trace.trace_id:
        raise ValueError("filtered child has no active reader parent")
    if not parent.complete or parent.failed:
        raise ValueError("filtered child requires normal parent reader exhaustion")
    if logical_scope_id != trace.scope_id or expected_row_count != len(frame):
        raise ValueError("filtered child differs from its declared scope or row count")
    batch_ids = list(parent.batches)
    if (not batch_ids or parent.filtered_batch_ids != batch_ids
            or parent.filtered_row_hasher is None):
        raise ValueError("filtered child lacks one ordered selection for every reader batch")
    _, columns, dtypes = _dataframe_fingerprint(frame)
    row_hashes = pd.util.hash_pandas_object(
        frame, index=False, categorize=False
    ).to_numpy(dtype="uint64").tobytes()
    actual_rows_digest = hashlib.sha256(row_hashes)
    if (parent.filtered_row_count != len(frame)
            or parent.filtered_columns != columns
            or parent.filtered_dtypes != dtypes
            or actual_rows_digest.digest() != parent.filtered_row_hasher.digest()):
        raise ValueError("filtered child does not match the ordered reader selections")
    state = _new_reader_scope(
        trace=trace, logical_scope_id=logical_scope_id, source_ref=source_ref,
        scope_kind="filtered_l2_key_match", parent_reader_scope_id=source_reader_scope_id,
    )
    _bind_frame(state, frame, 0)
    state.declared_row_count = expected_row_count
    state.complete = True
    frame.attrs[_VALIDATION_SCOPE_ATTR] = state.snapshot()
    return frame


def _bind_parent_artifact_frame(
    frame: pd.DataFrame, *, logical_scope_id: str, source_ref: str,
    expected_row_count: int,
) -> pd.DataFrame:
    """Internal controlled binding for a frame loaded from a verified parent artifact."""
    trace = _STRICT_VALIDATION_TRACE.get()
    if trace is None:
        raise ValueError("parent artifact frame requires an active validation trace")
    if logical_scope_id != trace.scope_id or len(frame) != expected_row_count:
        raise ValueError("parent artifact frame does not meet its stage row contract")
    state = _new_reader_scope(
        trace=trace, logical_scope_id=logical_scope_id, source_ref=source_ref,
        scope_kind="verified_parent_artifact_frame",
        declared_row_count=expected_row_count,
    )
    _bind_frame(state, frame, 0)
    state.complete = True
    frame.attrs[_VALIDATION_SCOPE_ATTR] = state.snapshot()
    return frame


def reader_scope_for_frame(frame: pd.DataFrame) -> ReaderIssuedValidationScope | None:
    """Return an immutable snapshot for a currently registered reader frame."""
    binding = _FRAME_BINDINGS.get(id(frame))
    if binding is None or binding.frame_ref() is not frame:
        return None
    state = _READER_SCOPES.get(binding.reader_scope_id)
    return None if state is None else state.snapshot()


_STRICT_VALIDATION_TRACE: ContextVar[StrictValidationTrace | None] = ContextVar(
    "schememmatch_strict_validation_trace", default=None
)


def start_strict_validation_trace(
    *, stage_id: str, scope_id: str, expected_fields: Sequence[str]
) -> Token:
    """Start an immutable, context-local trace with an explicit field contract."""
    if type(stage_id) is not str or not stage_id.strip():
        raise ValueError("stage_id must be a non-empty string")
    if type(scope_id) is not str or not scope_id.strip():
        raise ValueError("scope_id must be a non-empty string")
    fields = tuple(expected_fields)
    if any(type(field) is not str or not field.strip() for field in fields):
        raise ValueError("expected_fields must contain non-empty strings")
    if len(fields) != len(set(fields)):
        raise ValueError("expected_fields must be unique")
    return _STRICT_VALIDATION_TRACE.set(
        StrictValidationTrace(stage_id, scope_id, fields, uuid4().hex)
    )


def current_strict_validation_trace() -> StrictValidationTrace | None:
    """Return the immutable trace snapshot for the current context."""
    return _STRICT_VALIDATION_TRACE.get()


def strict_validation_evidence(
    trace: StrictValidationTrace, *, invocation_mode: str,
    expected_source_ref: str | None = None,
    expected_row_count: int | None = None,
) -> dict:
    """Check the declared field contract and return a data-free evidence summary."""
    if invocation_mode not in ("single", "aligned_chunks"):
        raise ValueError(f"unsupported validation invocation mode: {invocation_mode}")
    fields = list(trace.expected_fields)
    if not fields:
        if trace.events:
            raise ValueError("validation calls occurred for a stage with no declared fields")
        return {"observed_fields": [], "field_evidence": []}
    events = list(trace.events)
    if any(event.stage_id != trace.stage_id
           or event.scope_id != trace.scope_id
           or event.success is not True
           for event in events):
        raise ValueError("validation event escaped its declared stage/scope")
    observed = sorted({event.field_name for event in events})
    if observed != sorted(fields) or any(event.success is not True for event in events):
        raise ValueError("successful validation calls do not match the declared field contract")
    scopes: dict[str, _ReaderScopeState] = {}
    grouped: dict[str, dict[str, list[ValidationEvent]]] = {}
    for event in events:
        scope = _READER_SCOPES.get(event.reader_scope_id)
        if (scope is None or scope.trace_id != trace.trace_id
                or scope.logical_scope_id != trace.scope_id
                or scope.expected_fields != trace.expected_fields
                or not scope.complete or scope.failed):
            raise ValueError("reader scope is incomplete or differs from its stage contract")
        scopes.setdefault(scope.reader_scope_id, scope)
        batch = scope.batches.get(event.batch_id)
        if batch is None or event.batch_token != batch.batch_token:
            raise ValueError("validation event has an unknown reader batch")
        if event.element_count != batch.row_count:
            raise ValueError("validation event row count differs from reader batch")
        grouped.setdefault(scope.reader_scope_id, {}).setdefault(event.field_name, []).append(event)
    if len(scopes) != 1:
        raise ValueError("one validation stage must bind to exactly one reader-issued scope")
    scope = next(iter(scopes.values()))
    if expected_source_ref is not None and scope.source_ref != expected_source_ref:
        raise ValueError("reader source identity differs from the declared stage input")
    if expected_row_count is not None and scope.row_count != expected_row_count:
        raise ValueError("reader row count differs from the declared stage scope")
    if scope.row_count <= 0 or not scope.batches:
        raise ValueError("reader-issued validation scope is empty")
    batch_ids = list(scope.batches)
    if batch_ids != list(range(len(batch_ids))):
        raise ValueError("reader batch sequence is missing, duplicated, or reordered")
    if scope.declared_row_count is not None and scope.row_count != scope.declared_row_count:
        raise ValueError("reader row total differs from its independently declared row count")
    if sum(batch.row_count for batch in scope.batches.values()) != scope.row_count:
        raise ValueError("reader scope row total differs from its completed batch inventory")
    batch_tokens = [batch.batch_token for batch in scope.batches.values()]
    if len(batch_tokens) != len(set(batch_tokens)):
        raise ValueError("reader batch identity token was duplicated or replayed")
    per_field: dict[str, list[int]] = {}
    for field in fields:
        field_events = grouped[scope.reader_scope_id].get(field, [])
        if [event.batch_id for event in field_events] != batch_ids:
            raise ValueError(f"field {field!r} is missing or duplicates a reader batch")
        counts = [event.element_count for event in field_events]
        if counts != [scope.batches[batch_id].row_count for batch_id in batch_ids]:
            raise ValueError("field elements do not cover the reader-issued row scope")
        per_field[field] = counts
    if invocation_mode == "single" and len(batch_ids) != 1:
        raise ValueError("single-pass validation requires exactly one reader batch")
    evidence = []
    for field in fields:
        counts = per_field[field]
        evidence.append({
            "field_name": field,
            "invocation_count": len(counts),
            "validated_element_count": sum(counts),
            "elements_per_invocation": counts,
            "scope_id": trace.scope_id,
            "reader_scope_id": scope.reader_scope_id,
            "source_ref": scope.source_ref,
            "expected_row_count": scope.row_count,
            "observed_row_count": sum(counts),
            "expected_batch_count": len(batch_ids),
            "observed_unique_batch_count": len(batch_ids),
            "coverage": "complete_reader_issued_scope",
            "scope_kind": scope.scope_kind,
            "parent_reader_scope_id": scope.parent_reader_scope_id,
            "outcome": "success",
        })
    return {
        "observed_fields": observed,
        "reader_scope_id": scope.reader_scope_id,
        "source_ref": scope.source_ref,
        "expected_row_count": scope.row_count,
        "observed_row_count": scope.row_count,
        "expected_batch_count": len(batch_ids),
        "observed_unique_batch_count": len(batch_ids),
        "scope_kind": scope.scope_kind,
        "parent_reader_scope_id": scope.parent_reader_scope_id,
        "field_evidence": evidence,
    }


def stop_strict_validation_trace(token: Token) -> None:
    trace = _STRICT_VALIDATION_TRACE.get()
    _STRICT_VALIDATION_TRACE.reset(token)
    if trace is not None:
        for scope_id, state in list(_READER_SCOPES.items()):
            if state.trace_id == trace.trace_id:
                _READER_SCOPES.pop(scope_id, None)
        for frame_id, binding in list(_FRAME_BINDINGS.items()):
            if binding.reader_scope_id not in _READER_SCOPES:
                _FRAME_BINDINGS.pop(frame_id, None)


class NumericTokenValidationError(ValueError):
    """A non-missing numeric field contains malformed or non-finite tokens."""

    def __init__(self, field_name: str, invalid_count: int, non_finite_count: int):
        self.field_name = field_name
        self.invalid_count = invalid_count
        self.non_finite_count = non_finite_count
        details = []
        if invalid_count:
            details.append(f"{invalid_count} malformed nonempty token(s)")
        if non_finite_count:
            details.append(f"{non_finite_count} non-finite value(s)")
        super().__init__(f"numeric field {field_name!r}: " + "; ".join(details))


def strict_numeric_series(
    values: pd.Series,
    *,
    field_name: str,
    expected_length: int | None = None,
    scope_id: str | None = None,
    _record_trace: bool = True,
) -> pd.Series:
    """Convert numeric values while distinguishing blanks from bad tokens.

    Existing pandas numeric syntax is retained for valid values. Actual nulls
    and exact empty strings remain missing; whitespace-only and other
    nonempty strings are invalid. Text spellings such as ``NaN`` and
    ``Infinity`` are not treated as missing, and booleans are not accepted as
    numeric measurements.
    """
    if not isinstance(values, pd.Series):
        raise TypeError("values must be a pandas Series")
    if type(field_name) is not str or not field_name.strip():
        raise ValueError("field_name must be a non-empty string")

    trace = _STRICT_VALIDATION_TRACE.get()
    if trace is not None:
        if type(expected_length) is not int or expected_length < 0:
            raise ValueError("traced validation requires expected_length")
        if len(values) != expected_length:
            raise ValueError(
                f"numeric validation scope length mismatch for {field_name!r}"
            )
        if scope_id != trace.scope_id:
            raise ValueError(
                f"numeric validation scope mismatch for stage {trace.stage_id!r}"
            )
        if values.name != field_name:
            raise ValueError("traced Series name must match its source field")
        if scope_id != trace.scope_id:
            raise ValueError("traced Series does not match the active reader scope")

    blank = values.map(lambda value: type(value) is str and value == "")
    missing = values.isna() | blank
    boolean = values.map(lambda value: isinstance(value, (bool, np.bool_)))
    normalized = values.mask(blank, np.nan)
    parsed = pd.to_numeric(normalized, errors="coerce")
    invalid = (parsed.isna() & ~missing) | boolean
    non_missing = ~parsed.isna() & ~boolean
    if non_missing.any():
        numeric_values = parsed.loc[non_missing].to_numpy(dtype=np.float64)
        non_finite = pd.Series(
            ~np.isfinite(numeric_values), index=parsed.index[non_missing]
        )
    else:
        non_finite = pd.Series(False, index=parsed.index, dtype=bool)
    invalid_count = int(invalid.sum())
    non_finite_count = int(non_finite.sum())
    if invalid_count or non_finite_count:
        raise NumericTokenValidationError(field_name, invalid_count, non_finite_count)
    # A Series alone has no reader/batch provenance. Successful traced evidence
    # is recorded only by strict_numeric_frame_column() after it verifies the
    # private reader registry binding.
    return pd.Series(parsed, index=values.index, name=values.name)


def strict_numeric_frame_column(
    frame: pd.DataFrame, *, field_name: str, scope_id: str | None = None
) -> pd.Series:
    """Validate a complete named DataFrame column under an active stage scope."""
    if not isinstance(frame, pd.DataFrame):
        raise TypeError("frame must be a pandas DataFrame")
    if field_name not in frame.columns:
        raise KeyError(f"numeric validation field is absent: {field_name}")
    trace = _STRICT_VALIDATION_TRACE.get()
    if trace is not None:
        binding = _FRAME_BINDINGS.get(id(frame))
        if binding is None or binding.frame_ref() is not frame:
            raise ValueError("traced frame is not registered by a controlled reader")
        state = _READER_SCOPES.get(binding.reader_scope_id)
        if (state is None or state.trace_id != trace.trace_id
                or state.logical_scope_id != trace.scope_id
                or state.expected_fields != trace.expected_fields):
            raise ValueError("traced frame scope differs from declared stage contract")
        batch_id = binding.batch_id
        batch = state.batches.get(batch_id)
        if batch is None or batch.frame_ref() is not frame:
            raise ValueError("traced frame batch identity is absent or stale")
        if (frame.attrs.get(_VALIDATION_BATCH_ATTR) != batch_id
                or not isinstance(frame.attrs.get(_VALIDATION_SCOPE_ATTR), ReaderIssuedValidationScope)
                or frame.attrs[_VALIDATION_SCOPE_ATTR].reader_scope_id != state.reader_scope_id):
            raise ValueError("reader batch labels were mutated or relabelled")
        if batch.row_count != len(frame):
            raise ValueError("traced frame row count differs from reader-issued batch")
        if field_name not in state.expected_fields:
            raise ValueError("field is not declared for this reader scope")
        if field_name in batch.consumed_fields:
            raise ValueError("duplicate or replayed reader batch validation")
        if _column_digest(frame[field_name]) != batch.field_digests[field_name]:
            raise ValueError("reader batch values changed after issuance")
        # The numeric parse below must succeed before the event is appended.
        result = strict_numeric_series(
            frame[field_name], field_name=field_name,
            expected_length=len(frame), scope_id=scope_id, _record_trace=False,
        )
        current = _STRICT_VALIDATION_TRACE.get()
        event = ValidationEvent(
            stage_id=trace.stage_id, scope_id=trace.scope_id,
            field_name=field_name, element_count=len(frame),
            reader_scope_id=state.reader_scope_id, batch_id=batch_id,
            batch_token=batch.batch_token, success=True,
        )
        batch.consumed_fields.add(field_name)
        _STRICT_VALIDATION_TRACE.set(
            StrictValidationTrace(
                current.stage_id, current.scope_id, current.expected_fields,
                current.trace_id, current.events + (event,),
            )
        )
        return result
    return strict_numeric_series(
        frame[field_name],
        field_name=field_name,
        expected_length=len(frame), scope_id=scope_id,
    )


# ---------------------------------------------------------------------------
# Header probing
# ---------------------------------------------------------------------------

def read_header(csv_path: Path) -> list[str]:
    """Return just the column names of a CSV."""
    return pd.read_csv(csv_path, nrows=0).columns.tolist()


def default_dtype_map(columns: list[str]) -> dict[str, str]:
    """Build a dtype map that forces identifier columns to string.

    Non-identifier columns are left for pandas to infer (safer than guessing
    numeric types when the Feature Dictionary is still provisional).
    """
    dtypes: dict[str, str] = {}
    for col in columns:
        if col in COMPOSITE_KEY:
            dtypes[col] = "string"
    # Administrative codes that commonly carry leading zeros.
    for admin_col in ("sch", "sec", "nssreg", "dist", "strm", "sstrm",
                       "subrnd", "sro", "level"):
        if admin_col in columns:
            dtypes[admin_col] = "string"
    return dtypes


# ---------------------------------------------------------------------------
# Readers
# ---------------------------------------------------------------------------

def read_csv_safe(csv_path: Path, nrows: int | None = None,
                   usecols: list[str] | None = None) -> pd.DataFrame:
    """Read an ASUSE CSV with safe defaults (string IDs, no silent coercions).

    Prefers pyarrow's CSV engine when the whole file is being loaded — it is
    streaming and uses far less transient memory than pandas' C parser. Falls
    back to the C parser for `nrows` / `usecols` subsets that pyarrow handles
    less cleanly.
    """
    cols = read_header(csv_path)
    dtypes = default_dtype_map(cols)
    if nrows is None and usecols is None:
        try:
            import pyarrow as pa  # noqa: F401
            import pyarrow.csv as pcsv
            convert_options = pcsv.ConvertOptions(
                column_types={k: pa.string() for k in dtypes},
                null_values=[""],
                strings_can_be_null=True,
            )
            read_options = pcsv.ReadOptions(block_size=32 * 1024 * 1024)
            tbl = pcsv.read_csv(csv_path, read_options=read_options,
                                 convert_options=convert_options)
            return tbl.to_pandas(types_mapper=pd.ArrowDtype if False else None)
        except Exception:
            pass
    return pd.read_csv(
        csv_path,
        dtype=dtypes,
        usecols=usecols,
        nrows=nrows,
        na_values=[""],
        keep_default_na=True,
        low_memory=False,
    )


def iter_csv_chunks(csv_path: Path,
                    chunksize: int = DEFAULT_CHUNK_SIZE,
                    usecols: list[str] | None = None,
                    *, preserve_nonempty_tokens: bool = False,
                    preserve_nonempty_token_columns: Sequence[str] = (),
                    validation_scope_id: str | None = None,
                    expected_row_count: int | None = None) -> Iterator[pd.DataFrame]:
    """Yield CSV chunks, optionally preserving every nonempty token.

    In strict numeric-ingestion mode only empty fields become missing. This
    prevents pandas' broader default NA vocabulary from hiding malformed
    nonempty numeric tokens before they reach ``strict_numeric_series``.
    ``preserve_nonempty_token_columns`` applies that protection only to
    selected columns while retaining pandas' normal NA handling elsewhere.
    """
    cols = read_header(csv_path)
    dtypes = default_dtype_map(cols)
    token_columns = tuple(preserve_nonempty_token_columns)
    if preserve_nonempty_tokens and token_columns:
        raise ValueError("choose global or column-specific token preservation, not both")
    if any(type(column) is not str or column not in cols for column in token_columns):
        raise ValueError("preserve_nonempty_token_columns contains an unknown column")
    converters = {column: (lambda value: value) for column in token_columns}
    trace = _STRICT_VALIDATION_TRACE.get()
    reader_scope = None
    if validation_scope_id is not None:
        if trace is None or validation_scope_id != trace.scope_id:
            raise ValueError("CSV reader validation scope differs from active trace")
        if any(field_name not in cols for field_name in trace.expected_fields):
            raise ValueError("CSV input is missing a declared validation field")
        reader_scope = _new_reader_scope(
            trace=trace,
            logical_scope_id=validation_scope_id,
            source_ref=Path(csv_path).resolve(strict=True).as_posix(),
            scope_kind="csv_full",
            declared_row_count=expected_row_count,
        )
    try:
        source_iterator = pd.read_csv(
            csv_path,
            dtype=dtypes,
            converters=converters or None,
            usecols=usecols,
            chunksize=chunksize,
            na_values=[""],
            keep_default_na=not preserve_nonempty_tokens,
            low_memory=False,
        )
        for batch_id, chunk in enumerate(source_iterator):
            if reader_scope is not None:
                _bind_frame(reader_scope, chunk, batch_id)
            yield chunk
    except BaseException:
        if reader_scope is not None:
            reader_scope.failed = True
            reader_scope.complete = False
        raise
    else:
        if reader_scope is not None:
            if (reader_scope.declared_row_count is not None
                    and reader_scope.row_count != reader_scope.declared_row_count):
                reader_scope.failed = True
                raise ValueError("CSV reader row count differs from its declared source contract")
            if not reader_scope.batches:
                reader_scope.failed = True
                raise ValueError("CSV reader completed without issuing any row batches")
            reader_scope.complete = True


def resolve_raw_path(table_stem: str) -> Path:
    """Return the absolute CSV path for a table stem like 'asuseL2'."""
    path = Path(RAW_DIR) / f"{table_stem}.csv"
    if not path.exists():
        raise FileNotFoundError(f"Raw CSV not found: {path}")
    return path


# ---------------------------------------------------------------------------
# Writers
# ---------------------------------------------------------------------------

def to_parquet(df: pd.DataFrame, path: Path) -> Path:
    """Write a DataFrame to Parquet, creating parent directories as needed."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(path, index=False, engine="pyarrow", compression="zstd")
    return path
