"""Build split-restricted P2-DV categorical extracts and mixed representations.

This script is intentionally explicit about its access boundary. It reads only
the four columns and six numerical features from the separate Stage 1B D/V
matrices. It then scans the raw L2 CSV as bytes, extracts only the four key
components for membership checks, parses the five categorical source cells
only for matching D/V rows, and discards unmatched record tails as opaque
bytes. It never reads the Stage 1A manifest or any Holdout feature value.

Run an authorized regeneration with ``--run --output-version v2``.
``--self-test`` uses synthetic bytes only and never opens project data.
"""
from __future__ import annotations

import hashlib
import io
import importlib.metadata
import json
import os
import platform
import sys
import uuid
import argparse
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[3]
SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(SCRIPT_DIR))

# Reuse the Phase 1 key serialization and codebook normalization without
# invoking its audit main(), manifest access, integrity hashing, or CSV scan.
import audit_stage4b_categoricals as phase1  # noqa: E402
from schememmatch.mixed_representation import (  # noqa: E402
    APPROVED_SCALER_DEFINITION,
    APPROVED_TRANSFORMS,
    CATEGORICAL_FEATURES,
    CATEGORICAL_INDICES,
    FEATURE_ORDER,
    NUMERICAL_FEATURES,
    SCALER_METADATA_ID,
    TRANSFORMATION_METADATA_ID,
    RepresentationContractError,
    validate_key_alignment,
    validate_mixed_frame,
    validate_transformation_metadata,
    validate_category_mapping,
)
from schememmatch.nic_sections import NIC_SECTION_LABEL  # noqa: E402

KEY_COLUMNS = ("fsu", "segno", "sss", "estno")
KEY_DELIMITER = "\x1f"
EXPECTED_ROWS = {"DISCOVERY": 463_255, "VALIDATION": 99_255}
MATRIX_PATHS = {
    "DISCOVERY": ROOT / "data/processed/general_clustering/matrices/core6_discovery.parquet",
    "VALIDATION": ROOT / "data/processed/general_clustering/matrices/core6_validation.parquet",
}
RAW_L2_PATH = ROOT / "CSV_ASUSE2025/CSV_ASUSE2025/asuseL2.csv"
DATA_OUTPUT = ROOT / "data/processed/general_clustering/stage4b_phase2/p2_dv"
REPORT_OUTPUT = ROOT / "reports/general_clustering/stage4b_phase2/p2_dv"
ACCESS_REPORT = ROOT / "reports/general_clustering/stage4b_phase2/p2_dv_access_boundary_amendment_v1.md"
V2_DATA_OUTPUT = ROOT / "data/processed/general_clustering/stage4b_phase2/p2_dv/v2"
V2_REPORT_OUTPUT = ROOT / "reports/general_clustering/stage4b_phase2/p2_dv/v2"


@dataclass(frozen=True)
class OutputConfiguration:
    version: str
    data_output: Path
    report_output: Path
    data_artifacts: dict[str, str]
    report_artifacts: dict[str, str]
    mapping_id: str
    manifest_id: str

    @property
    def access_report(self) -> Path:
        return self.report_output / self.report_artifacts["access_boundary"]


V2_OUTPUT_CONFIGURATION = OutputConfiguration(
    version="v2",
    data_output=V2_DATA_OUTPUT,
    report_output=V2_REPORT_OUTPUT,
    data_artifacts={
        "discovery_categorical": "discovery_categorical_v2.parquet",
        "validation_categorical": "validation_categorical_v2.parquet",
        "discovery_mixed": "discovery_mixed_v2.parquet",
        "validation_mixed": "validation_mixed_v2.parquet",
        "discovery_keys": "discovery_keys_v2.parquet",
        "validation_keys": "validation_keys_v2.parquet",
    },
    report_artifacts={
        "mapping": "discovery_category_mapping_v2.json",
        "discovery_distributions": "discovery_categorical_distributions_v2.csv",
        "validation_distributions": "validation_categorical_distributions_v2.csv",
        "manifest": "p2_dv_representation_manifest_v2.json",
        "validation_report": "p2_dv_validation_report_v2.md",
        "access_boundary": "p2_dv_access_boundary_amendment_v2.md",
    },
    mapping_id="stage4b_phase1_discovery_observed_category_vocabulary_v2",
    manifest_id="stage4b_p2_dv_representation_v2",
)

SOURCE_FIELDS = {
    "ownership_form": "b2i204",
    "nic_section": "b2i202a",
    "b2i227": "b2i227",
    "b2i222": "b2i222",
    "b2i223": "b2i223",
}
SELECTED_SOURCE_FIELDS = tuple(SOURCE_FIELDS.values())
OUTPUT_CATEGORICAL_ORDER = tuple(SOURCE_FIELDS)


class P2DVError(RuntimeError):
    """Safe, value-minimizing error for P2-DV preparation."""


PARSER_IMPLEMENTATION_ID = "p2_dv_strict_byte_csv_record_width_v1"


def get_output_configuration(version: str) -> OutputConfiguration:
    """Return the explicitly supported regeneration destination configuration."""
    if type(version) is not str or version != "v2":
        raise P2DVError("Unsupported output version; this regeneration supports only 'v2'")
    return V2_OUTPUT_CONFIGURATION


def parse_cli_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build a versioned P2-DV representation")
    parser.add_argument("--run", action="store_true")
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--output-version")
    args = parser.parse_args(argv)

    if args.output_version is not None and args.output_version != "v2":
        raise P2DVError("Unsupported output version; this regeneration supports only 'v2'")
    if args.self_test:
        if args.run or args.output_version is not None:
            raise P2DVError("--self-test is synthetic-only and cannot be combined with output options")
        return args
    if not args.run:
        raise P2DVError("Specify --run --output-version v2 or --self-test")
    if args.output_version is None:
        raise P2DVError("--run requires an explicit --output-version v2")
    return args


def assert_output_destinations_absent(configuration: OutputConfiguration) -> None:
    """Refuse any pre-existing destination before reading data or publishing."""
    destinations = [configuration.data_output, configuration.report_output]
    destinations.extend(
        configuration.data_output / name
        for name in configuration.data_artifacts.values()
    )
    destinations.extend(
        configuration.report_output / name
        for name in configuration.report_artifacts.values()
    )
    existing = [path for path in destinations if path.exists()]
    if existing:
        raise P2DVError(
            f"Refusing to overwrite existing {configuration.version} output destination"
        )


def publish_staged_outputs(
    configuration: OutputConfiguration,
    stage_data: Path,
    stage_reports: Path,
) -> None:
    """Publish data and reports as a rollback-safe two-directory transaction."""
    assert_output_destinations_absent(configuration)
    configuration.data_output.parent.mkdir(parents=True, exist_ok=True)
    configuration.report_output.parent.mkdir(parents=True, exist_ok=True)
    assert_output_destinations_absent(configuration)

    published: list[tuple[Path, Path]] = []
    try:
        # os.rename is non-overwriting on the project's Windows runtime.
        os.rename(stage_data, configuration.data_output)
        published.append((configuration.data_output, stage_data))
        os.rename(stage_reports, configuration.report_output)
        published.append((configuration.report_output, stage_reports))
    except Exception as exc:
        rollback_errors: list[Exception] = []
        for destination, staged_path in reversed(published):
            try:
                if destination.exists() and not staged_path.exists():
                    os.rename(destination, staged_path)
            except Exception as rollback_exc:
                rollback_errors.append(rollback_exc)
        if rollback_errors:
            raise P2DVError(
                "P2-DV publication failed and rollback was incomplete; inspect only the v2 destinations"
            ) from exc
        raise P2DVError("P2-DV publication failed; published outputs were rolled back") from exc


def _validation_rejection_report(
    configuration: OutputConfiguration,
    unknown: dict[str, list[str]],
) -> str:
    lines = [
        f"# P2-DV {configuration.version.upper()} Validation Rejection Report",
        "",
        f"**Outcome: FAIL — Validation representation rejected for output version `{configuration.version}`.** No data extract or mixed representation was published.",
        "",
        f"Parser: `{PARSER_IMPLEMENTATION_ID}`.",
        "",
        "Validation contains category values not present in the frozen Discovery vocabulary:",
        "",
    ]
    lines.extend(f"- `{feature}`: {', '.join(values)}" for feature, values in unknown.items())
    lines.extend(["", "No categories were pooled, added, or recoded. Holdout was not inspected.", ""])
    return "\n".join(lines)


def publish_validation_rejection_report(
    configuration: OutputConfiguration,
    unknown: dict[str, list[str]],
) -> None:
    """Stage a complete rejection report and publish its directory atomically."""
    report_destination = configuration.report_output
    stage_dir = ROOT / ".tmp" / f"p2_dv_{configuration.version}_rejection_{uuid.uuid4().hex}"
    report_path = stage_dir / configuration.report_artifacts["validation_report"]
    published = False
    stage_created = False

    if report_destination.exists():
        raise P2DVError("Refusing to overwrite existing v2 rejection-report destination")

    try:
        stage_dir.mkdir(parents=True, exist_ok=False)
        stage_created = True
        report_path.write_text(_validation_rejection_report(configuration, unknown), encoding="utf-8")

        # Recheck immediately before the atomic directory publication.
        if report_destination.exists():
            raise P2DVError("Refusing to overwrite existing v2 rejection-report destination")
        report_destination.parent.mkdir(parents=True, exist_ok=True)
        if report_destination.exists():
            raise P2DVError("Refusing to overwrite existing v2 rejection-report destination")
        os.rename(stage_dir, report_destination)
        published = True
    except Exception as exc:
        if isinstance(exc, P2DVError):
            message = str(exc)
        else:
            message = "Validation rejection report could not be written or atomically published"
        raise P2DVError(message) from exc
    finally:
        if stage_created and not published:
            # This UUID-named directory is owned by this invocation only.
            try:
                report_path.unlink(missing_ok=True)
            except OSError:
                pass
            try:
                stage_dir.rmdir()
            except OSError:
                pass


class UnseenValidationCategory(P2DVError):
    def __init__(self, unknown: dict[str, list[str]]) -> None:
        self.unknown = unknown
        detail = "; ".join(
            f"{feature}: {', '.join(values)}"
            for feature, values in unknown.items()
        )
        super().__init__(f"Validation categories absent from frozen Discovery vocabulary: {detail}")


class OpaqueByteReader:
    """Buffered byte reader with opaque record-tail discard operations."""

    def __init__(self, stream: Any, chunk_size: int = 64 * 1024) -> None:
        self.stream = stream
        self.chunk_size = chunk_size
        self.buffer = b""
        self.position = 0
        self.eof = False

    def _fill(self) -> bool:
        if self.position < len(self.buffer):
            return True
        if self.eof:
            return False
        self.buffer = self.stream.read(self.chunk_size)
        self.position = 0
        if not self.buffer:
            self.eof = True
            return False
        return True

    def read_byte(self) -> int | None:
        if not self._fill():
            return None
        value = self.buffer[self.position]
        self.position += 1
        return value

    def peek_byte(self) -> int | None:
        if not self._fill():
            return None
        return self.buffer[self.position]


class CSVRecordReader:
    """Count one logical record against its strictly parsed header width."""

    def __init__(self, reader: OpaqueByteReader, expected_field_count: int) -> None:
        if type(expected_field_count) is not int or expected_field_count < 1:
            raise P2DVError("CSV header field count must be a positive integer")
        self.reader = reader
        self.expected_field_count = expected_field_count
        self.fields_seen = 0
        self.finished = False

    def read_field(self, *, capture: bool, allow_multiline: bool) -> tuple[bytes, str, bool]:
        if self.finished:
            raise P2DVError("CSV record parser was used after the record ended")
        value, delimiter, quoted = _read_csv_cell(
            self.reader, capture=capture, allow_multiline=allow_multiline
        )
        self.fields_seen += 1
        if delimiter == "comma" and self.fields_seen >= self.expected_field_count:
            raise P2DVError(
                f"CSV record width error: more than {self.expected_field_count} fields"
            )
        if delimiter in ("record_end", "eof"):
            self.finished = True
            if self.fields_seen != self.expected_field_count:
                raise P2DVError(
                    f"CSV record width error: expected {self.expected_field_count} fields, "
                    f"found {self.fields_seen}"
                )
        return value, delimiter, quoted

    def discard_to_record_end(self) -> None:
        """Structurally count remaining opaque fields without capturing them."""
        while not self.finished:
            self.read_field(capture=False, allow_multiline=True)


def _read_csv_cell(
    reader: OpaqueByteReader,
    *,
    capture: bool,
    allow_multiline: bool,
) -> tuple[bytes, str, bool]:
    """Read a CSV cell with strict quoting and optional byte capture.

    The supported dialect uses comma delimiters and LF or CRLF record
    endings. Quoted fields may contain commas/newlines, and ``""`` is an
    escaped quote. With capture disabled, payload bytes are never returned.
    """
    captured = bytearray() if capture else None
    in_quotes = False
    was_quoted = False
    at_field_start = True
    quote_closed = False

    while True:
        byte = reader.read_byte()
        if byte is None:
            if in_quotes:
                raise P2DVError("CSV syntax error: unclosed quoted field at end of input")
            return bytes(captured or b""), "eof", was_quoted

        if in_quotes:
            if byte == ord('"'):
                if reader.peek_byte() == ord('"'):
                    reader.read_byte()
                    if captured is not None:
                        captured.append(ord('"'))
                else:
                    in_quotes = False
                    quote_closed = True
                continue
            if byte in (ord("\r"), ord("\n")) and not allow_multiline:
                raise P2DVError(
                    "CSV syntax error: multiline field precedes completion of key prefix"
                )
            if captured is not None:
                captured.append(byte)
            continue

        if quote_closed:
            if byte == ord(","):
                return bytes(captured or b""), "comma", was_quoted
            if byte == ord("\n"):
                return bytes(captured or b""), "record_end", was_quoted
            if byte == ord("\r") and reader.peek_byte() == ord("\n"):
                reader.read_byte()
                return bytes(captured or b""), "record_end", was_quoted
            raise P2DVError(
                "CSV syntax error: only a delimiter or record ending may follow a closing quote"
            )

        if byte == ord('"'):
            if not at_field_start:
                raise P2DVError("CSV syntax error: quote inside an unquoted field")
            in_quotes = True
            was_quoted = True
            at_field_start = False
            continue
        if byte == ord(","):
            return bytes(captured or b""), "comma", was_quoted
        if byte == ord("\n"):
            return bytes(captured or b""), "record_end", was_quoted
        if byte == ord("\r"):
            if reader.peek_byte() == ord("\n"):
                reader.read_byte()
                return bytes(captured or b""), "record_end", was_quoted
            raise P2DVError("CSV syntax error: bare carriage return outside quoted field")
        if captured is not None:
            captured.append(byte)
        at_field_start = False


def _parse_header_bytes(header_bytes: bytes) -> list[str]:
    """Strictly parse one physical CSV header record from synthetic/source bytes."""
    if type(header_bytes) is not bytes or not header_bytes:
        raise P2DVError("CSV header is missing or is not a byte string")
    if header_bytes.startswith(b"\xef\xbb\xbf"):
        header_bytes = header_bytes[3:]
    reader = OpaqueByteReader(io.BytesIO(header_bytes))
    fields: list[str] = []
    while True:
        value, delimiter, _quoted = _read_csv_cell(
            reader, capture=True, allow_multiline=False
        )
        try:
            field = value.decode("utf-8", errors="strict")
        except UnicodeDecodeError as exc:
            raise P2DVError("CSV header contains a field that is not valid UTF-8") from exc
        if not field:
            raise P2DVError("CSV header contains an empty field name")
        fields.append(field)
        if delimiter == "comma":
            continue
        if delimiter in ("record_end", "eof"):
            break
        raise P2DVError("CSV header ended with an invalid delimiter state")
    if reader.read_byte() is not None:
        raise P2DVError("CSV header contains bytes after its record ending")
    if len(set(fields)) != len(fields):
        raise P2DVError("CSV header contains duplicate field names")
    return fields


def _decode_key_component(value: bytes, *, was_quoted: bool) -> str:
    if type(value) is not bytes:
        raise P2DVError("source key component must be raw bytes before strict decoding")
    if was_quoted:
        raise P2DVError("A composite-key component is quoted; exact source key preservation is uncertain")
    try:
        component = value.decode("utf-8", errors="strict")
    except UnicodeDecodeError as exc:
        raise P2DVError("A composite-key component is not valid UTF-8") from exc
    return _validate_key_component(component, "source")


def _validate_key_component(value: Any, side: str) -> str:
    """Require exact non-empty string identity for one key component."""
    if type(value) is not str:
        raise P2DVError(f"{side} key component must be a string")
    if not value or not value.strip():
        raise P2DVError(f"{side} key component must not be empty or whitespace-only")
    return value


def _read_key_prefix(
    reader: CSVRecordReader,
    key_indexes: dict[str, int],
) -> tuple[str, ...] | None:
    key_index_to_name = {index: name for name, index in key_indexes.items()}
    last_index = max(key_index_to_name)
    components: dict[str, str] = {}
    for field_index in range(last_index + 1):
        value, delimiter, was_quoted = reader.read_field(
            capture=field_index in key_index_to_name, allow_multiline=False
        )
        if field_index == 0 and delimiter == "eof" and not value:
            return None
        if field_index in key_index_to_name:
            components[key_index_to_name[field_index]] = _decode_key_component(
                value, was_quoted=was_quoted
            )
        if field_index < last_index and delimiter != "comma":
            raise P2DVError("CSV record ended before all approved key fields were reached")
        if field_index == last_index and delimiter != "comma":
            raise P2DVError("CSV record ended before the approved categorical fields")
    return tuple(components[name] for name in KEY_COLUMNS)


def _read_selected_source_cells(
    reader: CSVRecordReader,
    source_indexes: dict[str, int],
    first_field_index: int,
) -> dict[str, str]:
    selected_index_to_name = {index: name for name, index in source_indexes.items()}
    last_index = max(selected_index_to_name)
    selected: dict[str, str] = {}
    for field_index in range(first_field_index, last_index + 1):
        value, delimiter, _was_quoted = reader.read_field(
            capture=field_index in selected_index_to_name,
            allow_multiline=True,
        )
        if field_index in selected_index_to_name:
            try:
                selected[selected_index_to_name[field_index]] = value.decode(
                    "utf-8", errors="strict"
                )
            except UnicodeDecodeError as exc:
                raise P2DVError(
                    "A selected D/V categorical source cell is not valid UTF-8"
                ) from exc
        if field_index < last_index and delimiter != "comma":
            raise P2DVError("A matched D/V row ended before all approved source fields")
        if field_index == last_index and delimiter not in ("comma", "record_end", "eof"):
            raise P2DVError("Selected D/V source-cell parsing ended unexpectedly")
        if field_index < last_index and delimiter in ("record_end", "eof"):
            raise P2DVError("A matched D/V row is shorter than its approved source fields")
    reader.discard_to_record_end()
    return selected


def _phase1_levels() -> dict[str, list[str]]:
    return {
        "ownership_form": list(phase1.FEATURES["ownership_form"]["categories"]),
        "nic_section": [
            f"{letter} — {label}" for letter, label in NIC_SECTION_LABEL.items()
        ],
        "b2i227": list(phase1.CODE_LABELS["b2i227"].values()),
        "b2i222": list(phase1.CODE_LABELS["b2i222"].values()),
        "b2i223": list(phase1.CODE_LABELS["b2i223"].values()),
    }


def _map_selected_cells(raw_cells: dict[str, str]) -> tuple[str, ...]:
    labels: list[str] = []
    for feature in OUTPUT_CATEGORICAL_ORDER:
        raw = raw_cells[SOURCE_FIELDS[feature]]
        value, invalid = phase1.normalize(feature, raw)
        if invalid:
            raise P2DVError(
                f"Invalid source code in approved D/V row: feature={feature}, raw={raw!r}"
            )
        if value is None:
            raise P2DVError(
                f"Missing source value in approved D/V row: feature={feature}"
            )
        labels.append(value)
    return tuple(labels)


def _extract_matching_categories(
    reader: CSVRecordReader,
    components: tuple[str, ...],
    discovery_keys: set[str],
    validation_keys: set[str],
    source_indexes: dict[str, int],
    first_field_index: int,
) -> tuple[str, str, tuple[str, ...]] | None:
    """Parse category cells only after exact D/V composite-key membership."""
    composite_key = phase1.key_string(components)
    if composite_key in discovery_keys:
        split = "DISCOVERY"
    elif composite_key in validation_keys:
        split = "VALIDATION"
    else:
        del composite_key, components
        reader.discard_to_record_end()
        return None
    raw_cells = _read_selected_source_cells(
        reader,
        source_indexes,
        first_field_index=first_field_index,
    )
    mapped = _map_selected_cells(raw_cells)
    return split, composite_key, mapped


def _scan_raw_l2(
    discovery_keys: set[str], validation_keys: set[str]
) -> tuple[dict[str, tuple[str, ...]], dict[str, tuple[str, ...]], dict[str, int]]:
    # Header-only parsing is allowed and occurs before any data record scan.
    with RAW_L2_PATH.open("rb", buffering=0) as stream:
        header_bytes = stream.readline()
        if not header_bytes:
            raise P2DVError("Raw L2 source has no header")
        header = _parse_header_bytes(header_bytes)

        required_names = (*KEY_COLUMNS, *SELECTED_SOURCE_FIELDS)
        if any(name not in header for name in required_names):
            raise P2DVError("Raw L2 header is missing a required source column")
        key_indexes = {name: header.index(name) for name in KEY_COLUMNS}
        source_indexes = {name: header.index(name) for name in SELECTED_SOURCE_FIELDS}
        expected_field_count = len(header)
        if expected_field_count <= max((*key_indexes.values(), *source_indexes.values())):
            raise P2DVError("Raw L2 header field count does not cover required source columns")
        if max(key_indexes.values()) >= min(source_indexes.values()):
            raise P2DVError("CSV layout does not place all key fields before selected categories")

        reader = OpaqueByteReader(stream)
        found: dict[str, dict[str, tuple[str, ...]]] = {
            "DISCOVERY": {},
            "VALIDATION": {},
        }
        levels = _phase1_levels()
        membership_counts = {"DISCOVERY": 0, "VALIDATION": 0}

        while True:
            if reader.peek_byte() is None:
                break
            record = CSVRecordReader(reader, expected_field_count)
            components = _read_key_prefix(record, key_indexes)
            if components is None:
                break
            matched = _extract_matching_categories(
                record,
                components,
                discovery_keys,
                validation_keys,
                source_indexes,
                first_field_index=max(key_indexes.values()) + 1,
            )
            if matched is None:
                # The unmatched key tuple was used only for this membership
                # check; do not carry it into the next record iteration.
                del components
                continue
            split, composite_key, mapped = matched
            if composite_key in found[split]:
                raise P2DVError(f"Duplicate key matched the approved {split} allowlist")
            membership_counts[split] += 1
            for feature, value in zip(OUTPUT_CATEGORICAL_ORDER, mapped):
                if value not in levels[feature]:
                    raise P2DVError(
                        f"Phase 1 mapping produced an unapproved D/V category: "
                        f"feature={feature}, category={value!r}"
                    )
            found[split][composite_key] = mapped

        if membership_counts != EXPECTED_ROWS:
            raise P2DVError(
                "Approved D/V key reconciliation failed: "
                f"Discovery matched {membership_counts['DISCOVERY']:,}/"
                f"{EXPECTED_ROWS['DISCOVERY']:,}; Validation matched "
                f"{membership_counts['VALIDATION']:,}/{EXPECTED_ROWS['VALIDATION']:,}"
            )
        return found["DISCOVERY"], found["VALIDATION"], membership_counts


def _load_split_matrix(split: str) -> tuple[pd.DataFrame, list[str]]:
    path = MATRIX_PATHS[split]
    columns = [*KEY_COLUMNS, *NUMERICAL_FEATURES]
    try:
        frame = pq.read_table(path, columns=columns).to_pandas()
    except Exception as exc:
        raise P2DVError(f"Could not read approved {split} CORE6 matrix columns") from exc
    if list(frame.columns) != columns:
        raise P2DVError(f"{split} CORE6 matrix does not have the required selected columns")
    if len(frame) != EXPECTED_ROWS[split]:
        raise P2DVError(
            f"{split} CORE6 matrix row count mismatch: {len(frame)} != {EXPECTED_ROWS[split]}"
        )
    for key_name in KEY_COLUMNS:
        if any(type(value) is not str for value in frame[key_name].array):
            raise P2DVError(f"{split} matrix key component is not an exact string: {key_name}")
        for value in frame[key_name].array:
            _validate_key_component(value, f"{split} matrix {key_name}")
    for feature in NUMERICAL_FEATURES:
        if frame[feature].dtype != np.dtype("float64"):
            raise P2DVError(
                f"{split} numerical input dtype mismatch for {feature}: {frame[feature].dtype}"
            )
        if not np.isfinite(frame[feature].to_numpy(copy=False)).all():
            raise P2DVError(f"{split} numerical input contains non-finite values: {feature}")
    keys = [phase1.key_string(tuple(row)) for row in frame[list(KEY_COLUMNS)].itertuples(index=False, name=None)]
    if len(set(keys)) != len(keys):
        raise P2DVError(f"{split} numerical matrix contains duplicate composite keys")
    return frame, keys


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while block := stream.read(8 * 1024 * 1024):
            digest.update(block)
    return digest.hexdigest()


def _write_parquet(frame: pd.DataFrame, path: Path) -> None:
    table = pa.Table.from_pandas(frame, preserve_index=False)
    pq.write_table(table, path, compression="zstd")


def _distribution_rows(
    frame: pd.DataFrame,
    vocabulary: dict[str, list[str]],
    split: str,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    total = len(frame)
    for feature in CATEGORICAL_FEATURES:
        counts = Counter(frame[feature].tolist())
        for category in vocabulary[feature]:
            count = counts.get(category, 0)
            rows.append({
                "split": split,
                "feature": feature,
                "category": category,
                "count": count,
                "percentage": (100.0 * count / total) if total else 0.0,
            })
    return rows


def _file_inventory_checksums(paths: dict[str, Path]) -> dict[str, str]:
    return {name: _sha256(path) for name, path in paths.items()}


def _access_boundary_report(configuration: OutputConfiguration) -> str:
    return f"""# P2-DV {configuration.version.upper()} Access-Boundary Amendment Execution Record

**Output version:** `{configuration.version}`. **Parser:** `{PARSER_IMPLEMENTATION_ID}`.

**Authorization:** The user amended the prior restriction and approved Approach B for this P2-DV extraction only: sequential raw L2 scanning may inspect key prefixes solely to identify approved Discovery and Validation rows. This does not authorize Holdout feature access or model evaluation.

## Access boundary recorded for this extraction run

- The raw `asuseL2.csv` source was scanned sequentially as bytes after parsing its header.
- For each logical CSV record, only the four composite-key components `fsu`, `segno`, `sss`, and `estno` were captured/decoded for membership checks. Header positions were recorded from the header: `fsu` 0, `segno` 9, `sss` 10, `estno` 11.
- Bytes in intervening non-key prefix fields were traversed only to locate key-field delimiters; their values were not decoded, captured, logged, or retained.
- The key was serialized using the established Phase 1 U+001F separator logic and checked only against the independent Discovery and Validation key allowlists.
- For an allowlist match, only `b2i204`, `b2i202a`, `b2i227`, `b2i222`, and `b2i223` were captured and mapped. Other matched-row field values were not retained.
- For every unmatched record, the key string and component tuple were discarded immediately; the remaining record bytes were advanced through to the next logical CSV record boundary as opaque bytes. Quote bytes were tracked only for boundary detection; unmatched fields were not decoded, tokenized into values, captured, or retained. Unmatched records were not counted, classified, logged, or reported.
- The Stage 1A split manifest was not opened or queried.

- The selected v2 data destination is `{configuration.data_output}` and the report destination is `{configuration.report_output}`.

## Boundary distinction

This narrowly authorized key-prefix scan is the only exception to the previous prohibition on inspecting Holdout key prefixes, and is limited to D/V membership identification. No Holdout categorical or numerical feature values were parsed, retained, summarized, or used. No Holdout keys or assignments were retained, reported, hashed, joined, or evaluated. No Holdout model fitting or evaluation occurred.
"""


def _self_test() -> None:
    """Exercise the byte-prefix and selected-cell parser with synthetic rows."""
    from io import BytesIO

    headers = [f"c{i}" for i in range(60)]
    headers[0], headers[9], headers[10], headers[11] = "fsu", "segno", "sss", "estno"
    for index, name in {14: "b2i202a", 18: "b2i204", 36: "b2i222", 37: "b2i223", 41: "b2i227"}.items():
        headers[index] = name
    row = [b"opaque" for _ in headers]
    row[0], row[9], row[10], row[11] = b"12345", b"1", b"02", b"003"
    row[14], row[18], row[36], row[37], row[41] = b"01", b"1", b"1", b"2", b"1"
    row[59] = b"\xffopaque-tail"
    raw_row = b",".join(row) + b"\n"
    reader = CSVRecordReader(OpaqueByteReader(BytesIO(raw_row)), len(headers))
    indexes = {name: headers.index(name) for name in KEY_COLUMNS}
    components = _read_key_prefix(reader, indexes)
    assert components == ("12345", "1", "02", "003")
    expected_key = phase1.key_string(components)
    assert expected_key == "12345\x1f1\x1f02\x1f003"
    selected_indexes = {name: headers.index(name) for name in SELECTED_SOURCE_FIELDS}
    selected = _read_selected_source_cells(reader, selected_indexes, 12)
    assert selected == {
        "b2i202a": "01", "b2i204": "1", "b2i222": "1", "b2i223": "2", "b2i227": "1"
    }

    unmatched = CSVRecordReader(OpaqueByteReader(BytesIO(raw_row)), len(headers))
    components = _read_key_prefix(unmatched, indexes)
    assert phase1.key_string(components) not in {"NOT-A-SYNTHETIC-ALLOWLIST-KEY"}
    unmatched.discard_to_record_end()
    assert unmatched.reader.read_byte() is None

    multiline_tail = CSVRecordReader(
        OpaqueByteReader(
            BytesIO(b'opaque,"unmatched tail\nwith a quoted newline",still opaque\nnext')
        ),
        3,
    )
    multiline_tail.discard_to_record_end()
    assert multiline_tail.reader.read_byte() == ord("n")
    print("P2-DV synthetic byte-parser self-test: PASS")


def _create_outputs(configuration: OutputConfiguration) -> None:
    # Refuse all destination collisions before reading matrices or raw source.
    assert_output_destinations_absent(configuration)
    report_names = tuple(configuration.report_artifacts.values())

    discovery_matrix, discovery_keys = _load_split_matrix("DISCOVERY")
    validation_matrix, validation_keys = _load_split_matrix("VALIDATION")
    if set(discovery_keys).intersection(validation_keys):
        raise P2DVError("Discovery and Validation matrix allowlists overlap")

    # Verify only the approved D/V numerical matrix artifacts. No other source
    # or protected artifact is hashed.
    input_checksums = {
        split.lower() + "_core6_matrix": _sha256(path)
        for split, path in MATRIX_PATHS.items()
    }
    print("D/V CORE6 matrices loaded and verified; no manifest or master opened.")
    print("Beginning authorized raw L2 key-prefix scan; unmatched tails remain opaque.")
    discovery_rows, validation_rows, matched_counts = _scan_raw_l2(
        set(discovery_keys), set(validation_keys)
    )

    discovery_vocab: dict[str, list[str]] = {}
    approved_levels = _phase1_levels()
    for feature in CATEGORICAL_FEATURES:
        observed = {values[CATEGORICAL_FEATURES.index(feature)] for values in discovery_rows.values()}
        discovery_vocab[feature] = [label for label in approved_levels[feature] if label in observed]
    validate_category_mapping(discovery_vocab)

    unknown: dict[str, list[str]] = {}
    for feature_index, feature in enumerate(CATEGORICAL_FEATURES):
        vocab = set(discovery_vocab[feature])
        values = {
            row[feature_index]
            for row in validation_rows.values()
            if row[feature_index] not in vocab
        }
        if values:
            unknown[feature] = sorted(values)
    if unknown:
        raise UnseenValidationCategory(unknown)

    # Reorder categorical rows exactly to their own numerical matrix sidecar.
    discovery_categorical = pd.DataFrame({
        "establishment_key": discovery_keys,
        **{
            feature: [discovery_rows[key][i] for key in discovery_keys]
            for i, feature in enumerate(CATEGORICAL_FEATURES)
        },
    })
    validation_categorical = pd.DataFrame({
        "establishment_key": validation_keys,
        **{
            feature: [validation_rows[key][i] for key in validation_keys]
            for i, feature in enumerate(CATEGORICAL_FEATURES)
        },
    })
    categorical_columns = ["establishment_key", *CATEGORICAL_FEATURES]
    if list(discovery_categorical.columns) != categorical_columns or list(validation_categorical.columns) != categorical_columns:
        raise P2DVError("Categorical extract column order is incorrect")
    if len(discovery_categorical) != EXPECTED_ROWS["DISCOVERY"] or len(validation_categorical) != EXPECTED_ROWS["VALIDATION"]:
        raise P2DVError("Categorical extract row count mismatch")

    def make_mixed(matrix: pd.DataFrame, categorical: pd.DataFrame) -> pd.DataFrame:
        mixed = pd.DataFrame({
            feature: matrix[feature].to_numpy(copy=True)
            for feature in NUMERICAL_FEATURES
        })
        for feature in CATEGORICAL_FEATURES:
            mixed[feature] = categorical[feature].to_numpy(dtype=object, copy=True)
        mixed = mixed.loc[:, list(FEATURE_ORDER)]
        return mixed

    discovery_mixed = make_mixed(discovery_matrix, discovery_categorical)
    validation_mixed = make_mixed(validation_matrix, validation_categorical)
    validate_mixed_frame(discovery_mixed, discovery_vocab, categorical_indices=CATEGORICAL_INDICES)
    validate_mixed_frame(validation_mixed, discovery_vocab, categorical_indices=CATEGORICAL_INDICES)
    if not np.array_equal(
        discovery_mixed[list(NUMERICAL_FEATURES)].to_numpy(),
        discovery_matrix[list(NUMERICAL_FEATURES)].to_numpy(),
    ):
        raise P2DVError("Discovery numerical values changed during representation construction")
    if not np.array_equal(
        validation_mixed[list(NUMERICAL_FEATURES)].to_numpy(),
        validation_matrix[list(NUMERICAL_FEATURES)].to_numpy(),
    ):
        raise P2DVError("Validation numerical values changed during representation construction")
    validate_key_alignment(
        discovery_keys,
        discovery_categorical["establishment_key"].tolist(),
        discovery_mixed,
        require_same_order=True,
    )
    validate_key_alignment(
        validation_keys,
        validation_categorical["establishment_key"].tolist(),
        validation_mixed,
        require_same_order=True,
    )

    transformation_metadata = {
        "transformation_metadata_id": TRANSFORMATION_METADATA_ID,
        "scaler_metadata_id": SCALER_METADATA_ID,
        "numerical_features": list(NUMERICAL_FEATURES),
        "transforms": APPROVED_TRANSFORMS,
        "scaler_definition": APPROVED_SCALER_DEFINITION,
        "gva_transform": "signed_log1p",
    }
    validate_transformation_metadata(transformation_metadata)

    stage_root = ROOT / ".tmp" / f"p2_dv_{configuration.version}_stage_{uuid.uuid4().hex}"
    stage_data = stage_root / "data"
    stage_reports = stage_root / "reports"
    stage_data.mkdir(parents=True)
    stage_reports.mkdir(parents=True)

    data_frames = {
        configuration.data_artifacts["discovery_categorical"]: discovery_categorical,
        configuration.data_artifacts["validation_categorical"]: validation_categorical,
        configuration.data_artifacts["discovery_mixed"]: discovery_mixed,
        configuration.data_artifacts["validation_mixed"]: validation_mixed,
        configuration.data_artifacts["discovery_keys"]: pd.DataFrame({"establishment_key": discovery_keys}),
        configuration.data_artifacts["validation_keys"]: pd.DataFrame({"establishment_key": validation_keys}),
    }
    for name, frame in data_frames.items():
        _write_parquet(frame, stage_data / name)

    mapping_doc = {
        "mapping_id": configuration.mapping_id,
        "output_version": configuration.version,
        "source_manifest": "reports/general_clustering/stage4b_phase1/stage4b_categorical_feature_manifest_v1.csv",
        "source_mapping_code": "scripts/experiments/general_clustering/audit_stage4b_categoricals.py",
        "nic_crosswalk": "src/schememmatch/nic_sections.py",
        "fit_split": "DISCOVERY",
        "categories": discovery_vocab,
        "validation_policy": "Frozen Discovery vocabulary; unseen Validation categories are rejected",
    }
    mapping_path = stage_reports / configuration.report_artifacts["mapping"]
    mapping_path.write_text(json.dumps(mapping_doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    discovery_dist = _distribution_rows(discovery_categorical, discovery_vocab, "DISCOVERY")
    validation_dist = _distribution_rows(validation_categorical, discovery_vocab, "VALIDATION")
    dist_columns = ["split", "feature", "category", "count", "percentage"]
    pd.DataFrame(discovery_dist, columns=dist_columns).to_csv(
        stage_reports / configuration.report_artifacts["discovery_distributions"], index=False
    )
    pd.DataFrame(validation_dist, columns=dist_columns).to_csv(
        stage_reports / configuration.report_artifacts["validation_distributions"], index=False
    )

    staged_artifact_paths = {
        f"data/{name}": stage_data / name for name in data_frames
    }
    staged_artifact_paths.update({
        f"reports/{name}": stage_reports / name
        for name in report_names[:3]
    })
    output_checksums = _file_inventory_checksums(staged_artifact_paths)
    manifest = {
        "manifest_id": configuration.manifest_id,
        "output_version": configuration.version,
        "parser_implementation_id": PARSER_IMPLEMENTATION_ID,
        "status": "validated",
        "authorized_splits": {
            "DISCOVERY": {"expected_rows": EXPECTED_ROWS["DISCOVERY"], "actual_rows": len(discovery_mixed)},
            "VALIDATION": {"expected_rows": EXPECTED_ROWS["VALIDATION"], "actual_rows": len(validation_mixed)},
        },
        "categorical_extract_columns": categorical_columns,
        "mixed_feature_order": list(FEATURE_ORDER),
        "categorical_indices": list(CATEGORICAL_INDICES),
        "categorical_vocabulary_source": "Observed valid Discovery categories under the approved Phase 1 mapping",
        "input_artifacts": {
            f"{split.lower()}_core6_matrix": {
                "path": str(MATRIX_PATHS[split].relative_to(ROOT)),
                "sha256": input_checksums[f"{split.lower()}_core6_matrix"],
                "rows": EXPECTED_ROWS[split],
                "selected_columns": [*KEY_COLUMNS, *NUMERICAL_FEATURES],
            }
            for split in MATRIX_PATHS
        },
        "source_access": {
            "categorical_source": "CSV_ASUSE2025/CSV_ASUSE2025/asuseL2.csv",
            "method": "Sequential byte scan; allowlist membership from separate D/V CORE6 matrices",
            "key_components": list(KEY_COLUMNS),
            "manifest_opened": False,
            "unmatched_payload": "opaque discard; no unmatched record, key, or count retained/reported",
            "feature_access": "Five approved categorical source columns only, after D/V key match",
        },
        "transformations": transformation_metadata,
        "environment": {
            "python": platform.python_version(),
            "executable": sys.executable,
            "numpy": importlib.metadata.version("numpy"),
            "pandas": importlib.metadata.version("pandas"),
            "pyarrow": importlib.metadata.version("pyarrow"),
            "kmodes": importlib.metadata.version("kmodes"),
        },
        "validation": {
            "categorical_extract_schema": "exact six columns; exact order",
            "mixed_schema": "exact eleven features; committed P2-REP validator passed",
            "key_alignment": "exact string keys; unique, complete, same order, split-specific",
            "numeric_values": "float64, finite, bitwise-value equality to approved input columns",
            "validation_vocabulary": "all Validation values belong to frozen Discovery vocabulary",
            "gamma_or_model_fit": False,
            "record_width_validation": "strict header-derived field count; fail closed",
        },
        "sha256_approved_discovery_validation_outputs_only": output_checksums,
    }
    manifest_path = stage_reports / configuration.report_artifacts["manifest"]
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    report_lines = [
        f"# P2-DV {configuration.version.upper()} Mixed-Data Representation Validation Report",
        "",
        f"**Outcome: PASS.** Output version `{configuration.version}` was constructed and validated under the amended P2-DV access policy using parser `{PARSER_IMPLEMENTATION_ID}`.",
        "",
        "## Split results",
        "",
        f"- Discovery: {len(discovery_mixed):,} rows; categorical extract 6 columns; mixed representation 11 columns.",
        f"- Validation: {len(validation_mixed):,} rows; categorical extract 6 columns; mixed representation 11 columns.",
        "- Both split-specific row counts matched their authorized expected counts.",
        "- Both key sidecars were unique, complete against their own D/V matrix allowlists, and in the same row order. Discovery and Validation allowlists had no overlap.",
        "",
        "## Feature and validation checks",
        "",
        "- Exact mixed feature order and categorical indices `[6, 7, 8, 9, 10]` matched the committed P2-REP schema.",
        "- Six numerical columns were `float64` and finite. Their values were unchanged from the selected Stage 1B CORE6 matrix columns.",
        "- Five categorical columns were non-empty string-valued nominal categories with no missing values.",
        "- Discovery vocabulary was derived from observed valid Discovery categories using Phase 1 mappings, then frozen. Validation contained no category outside that vocabulary.",
        "- `validate_mixed_frame`, `validate_key_alignment`, and transformation metadata validation passed independently for both splits.",
        "- No gamma calculation, estimator operation, clustering, or optimization was performed.",
        "",
        "## Categorical distributions",
        "",
        f"Separate split distributions are in `{configuration.report_artifacts['discovery_distributions']}` and `{configuration.report_artifacts['validation_distributions']}`. Percentages are unweighted sample proportions within each authorized split.",
        "",
        "## Provenance and checksums",
        "",
        f"Input matrix checksums and approved D/V output checksums are recorded in `{configuration.report_artifacts['manifest']}`. No raw full-population source checksum or Holdout-derived checksum was calculated.",
        "",
        f"The sequential raw L2 scan and no-Holdout-feature boundary are documented separately in `{configuration.report_artifacts['access_boundary']}`.",
        "",
        "## Stop boundary",
        "",
        "P2-DV is complete. P2-BENCH and all model fitting remain unauthorized and were not started.",
        "",
    ]
    validation_report = stage_reports / configuration.report_artifacts["validation_report"]
    validation_report.write_text("\n".join(report_lines), encoding="utf-8")
    (stage_reports / configuration.report_artifacts["access_boundary"]).write_text(
        _access_boundary_report(configuration), encoding="utf-8"
    )

    # Publish both versioned directories together, rolling back our own first
    # rename if the second destination cannot be published.
    publish_staged_outputs(configuration, stage_data, stage_reports)
    try:
        stage_root.rmdir()
    except OSError:
        pass

    print(f"PASS: Discovery rows={len(discovery_mixed):,}; Validation rows={len(validation_mixed):,}")
    print("PASS: 6-column categorical extracts and 11-column mixed representations validated")
    print("PASS: numerical values unchanged; Validation vocabulary accepted")
    print(f"D/V matched counts only: Discovery={matched_counts['DISCOVERY']:,}; Validation={matched_counts['VALIDATION']:,}")
    print(f"Data outputs: {configuration.data_output.relative_to(ROOT)}")
    print(f"Reports: {configuration.report_output.relative_to(ROOT)}")


def main(argv: list[str] | None = None) -> None:
    try:
        args = parse_cli_args(argv)
    except P2DVError as exc:
        raise SystemExit(str(exc)) from exc
    if args.self_test:
        _self_test()
        return

    configuration = get_output_configuration(args.output_version)
    try:
        _create_outputs(configuration)
    except UnseenValidationCategory as exc:
        try:
            publish_validation_rejection_report(configuration, exc.unknown)
        except P2DVError as publication_error:
            raise SystemExit(
                f"P2-DV stopped safely: Validation was rejected and its report was not published: {publication_error}"
            ) from exc
        raise SystemExit(str(exc)) from exc
    except Exception as exc:
        # Error messages are deliberately generic with respect to unmatched data.
        raise SystemExit(f"P2-DV stopped safely: {exc}") from exc


if __name__ == "__main__":
    main()
