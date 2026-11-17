"""Synthetic-only tests for the P2-DV byte parser and key contracts."""
from __future__ import annotations

import io
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/experiments/general_clustering"))
import build_stage4b_p2_dv_representations as p2dv  # noqa: E402


def parse_cell(data: bytes, *, chunk_size: int = 64, allow_multiline: bool = True):
    reader = p2dv.OpaqueByteReader(io.BytesIO(data), chunk_size=chunk_size)
    return reader, p2dv._read_csv_cell(
        reader, capture=True, allow_multiline=allow_multiline
    )


def parse_record(data: bytes, expected_field_count: int, *, chunk_size: int = 64):
    byte_reader = p2dv.OpaqueByteReader(io.BytesIO(data), chunk_size=chunk_size)
    return p2dv.CSVRecordReader(byte_reader, expected_field_count)


def test_quoted_comma_is_cell_content():
    _, (value, delimiter, quoted) = parse_cell(b'"a,b",tail\n')
    assert (value, delimiter, quoted) == (b"a,b", "comma", True)


def test_doubled_quote_escape_is_unescaped_once():
    _, (value, delimiter, quoted) = parse_cell(b'"a""b",tail\n')
    assert (value, delimiter, quoted) == (b'a"b', "comma", True)


@pytest.mark.parametrize("ending", [b"\n", b"\r\n"])
def test_lf_and_crlf_record_endings(ending):
    _, (value, delimiter, _) = parse_cell(b"field" + ending + b"next")
    assert (value, delimiter) == (b"field", "record_end")


def test_quoted_multiline_field_preserves_newline_bytes():
    _, (value, delimiter, quoted) = parse_cell(b'"first\r\nsecond\nthird",tail\n')
    assert value == b"first\r\nsecond\nthird"
    assert delimiter == "comma"
    assert quoted is True


@pytest.mark.parametrize(
    "data, message",
    [
        (b'"never closes', "unclosed quoted field"),
        (b'unquoted"quote,next\n', "quote inside an unquoted field"),
        (b'"closed"x,next\n', "only a delimiter or record ending"),
        (b'"closed"\rX,next\n', "only a delimiter or record ending"),
        (b"bare\rreturn,next\n", "bare carriage return"),
    ],
)
def test_malformed_quote_or_record_structure_fails_closed(data, message):
    with pytest.raises(p2dv.P2DVError, match=message):
        parse_cell(data)


def test_empty_fields_are_permitted_at_delimiters():
    reader = p2dv.OpaqueByteReader(io.BytesIO(b",value\n"), chunk_size=1)
    value, delimiter, quoted = p2dv._read_csv_cell(
        reader, capture=True, allow_multiline=True
    )
    assert (value, delimiter, quoted) == (b"", "comma", False)


def test_multiple_consecutive_records_parse_in_order():
    reader = p2dv.OpaqueByteReader(io.BytesIO(b'"first,cell"\nsecond\r\nthird'), chunk_size=2)
    values = []
    for _ in range(3):
        value, delimiter, _ = p2dv._read_csv_cell(
            reader, capture=True, allow_multiline=True
        )
        values.append((value, delimiter))
    assert values == [
        (b"first,cell", "record_end"),
        (b"second", "record_end"),
        (b"third", "eof"),
    ]


def test_doubled_quote_split_across_reader_chunks():
    _, (value, delimiter, _) = parse_cell(b'"x""y",z\n', chunk_size=3)
    assert (value, delimiter) == (b'x"y', "comma")


def test_crlf_split_across_reader_chunks():
    _, (value, delimiter, _) = parse_cell(b"value\r\nnext", chunk_size=1)
    assert (value, delimiter) == (b"value", "record_end")


def test_quoted_field_split_across_reader_chunks():
    _, (value, delimiter, _) = parse_cell(b'"a,b\ncontinued",next', chunk_size=1)
    assert (value, delimiter) == (b"a,b\ncontinued", "comma")


def test_valid_quoted_record_parses_next_record_correctly():
    reader = p2dv.OpaqueByteReader(io.BytesIO(b'"one,two"\nthree\n'), chunk_size=2)
    first = p2dv._read_csv_cell(reader, capture=True, allow_multiline=True)
    second = p2dv._read_csv_cell(reader, capture=True, allow_multiline=True)
    assert first[:2] == (b"one,two", "record_end")
    assert second[:2] == (b"three", "record_end")


def test_malformed_unmatched_record_is_rejected_without_newline_recovery(monkeypatch):
    reader = parse_record(b'unmatched"quote,secret\nnext\n', 3, chunk_size=2)
    monkeypatch.setattr(
        p2dv.phase1,
        "normalize",
        lambda *_args: pytest.fail("category decoder called for unmatched key"),
    )
    with pytest.raises(p2dv.P2DVError, match="quote inside an unquoted field"):
        p2dv._extract_matching_categories(
            reader,
            ("SYN-FSU", "01", "02", "003"),
            set(),
            set(),
            {"b2i204": 0, "b2i202a": 1, "b2i227": 2, "b2i222": 3, "b2i223": 4},
            0,
        )


def test_unmatched_payload_is_not_decoded_or_returned(monkeypatch):
    reader = parse_record(
        b'category-looking,"opaque,\xff line1\nline2",more\nNEXT\n', 3, chunk_size=1
    )
    monkeypatch.setattr(
        p2dv.phase1,
        "normalize",
        lambda *_args: pytest.fail("category decoder called for unmatched key"),
    )
    result = p2dv._extract_matching_categories(
        reader,
        ("SYN-FSU", "01", "02", "003"),
        set(),
        set(),
        {"b2i204": 0, "b2i202a": 1, "b2i227": 2, "b2i222": 3, "b2i223": 4},
        0,
    )
    assert result is None
    assert reader.reader.read_byte() == ord("N")


def test_matched_row_extracts_only_selected_cells_and_maps_them():
    reader = parse_record(b"1,01,1,2,1,\xffopaque-tail\n", 6, chunk_size=2)
    match = p2dv._extract_matching_categories(
        reader,
        ("SYN-FSU", "01", "02", "003"),
        {"SYN-FSU\x1f01\x1f02\x1f003"},
        set(),
        {"b2i204": 0, "b2i202a": 1, "b2i227": 2, "b2i222": 3, "b2i223": 4},
        0,
    )
    assert match is not None
    split, key, categories = match
    assert split == "DISCOVERY"
    assert key == "SYN-FSU\x1f01\x1f02\x1f003"
    assert len(categories) == 5


@pytest.mark.parametrize("value", ["", " ", "\t", "\u2003", " \t\u2003"])
def test_source_and_matrix_key_policies_reject_empty_or_whitespace(value):
    raw = value.encode("utf-8")
    with pytest.raises(p2dv.P2DVError, match="empty or whitespace-only"):
        p2dv._decode_key_component(raw, was_quoted=False)
    with pytest.raises(p2dv.P2DVError, match="empty or whitespace-only"):
        p2dv._validate_key_component(value, "matrix")


@pytest.mark.parametrize("value", [None, 5, 5.0, True, bytearray(b"key")])
def test_source_key_decoder_rejects_non_bytes_cleanly(value):
    with pytest.raises(p2dv.P2DVError, match="raw bytes"):
        p2dv._decode_key_component(value, was_quoted=False)


@pytest.mark.parametrize("value", [None, 5, 5.0, True, b"bytes"])
def test_matrix_key_component_rejects_non_string_values(value):
    with pytest.raises(p2dv.P2DVError, match="must be a string"):
        p2dv._validate_key_component(value, "matrix")


def test_valid_key_components_preserve_exact_string_identity():
    component = " 001\t"
    assert p2dv._validate_key_component(component, "matrix") == component
    assert p2dv._decode_key_component(component.encode(), was_quoted=False) == component


def test_key_serialization_order_and_separator_remain_unchanged():
    components = ("FSU-09", "SEG-02", "SSS-01", "EST-007")
    assert p2dv.phase1.key_string(components) == "FSU-09\x1fSEG-02\x1fSSS-01\x1fEST-007"


def test_strict_header_parser_returns_header_width():
    assert p2dv._parse_header_bytes(b'key,"column, two",last\r\n') == [
        "key",
        "column, two",
        "last",
    ]


@pytest.mark.parametrize("header", [b'key,"bad"tail,last\n', b'key,"unclosed\n'])
def test_malformed_header_quoting_is_rejected(header):
    with pytest.raises(p2dv.P2DVError, match="CSV syntax error"):
        p2dv._parse_header_bytes(header)


def test_exact_header_width_record_is_counted_structurally():
    record = parse_record(b'"a,b",c,\n', 3, chunk_size=2)
    record.discard_to_record_end()
    assert record.fields_seen == 3
    assert record.finished is True


def test_missing_trailing_column_fails_without_consuming_next_record():
    byte_reader = p2dv.OpaqueByteReader(io.BytesIO(b"a,b\nNEXT,row,ok\n"), chunk_size=1)
    record = p2dv.CSVRecordReader(byte_reader, 3)
    with pytest.raises(p2dv.P2DVError, match="expected 3 fields, found 2"):
        record.discard_to_record_end()
    assert byte_reader.read_byte() == ord("N")


def test_additional_column_fails_before_parser_can_reach_next_record():
    byte_reader = p2dv.OpaqueByteReader(io.BytesIO(b"a,b,c,d\nNEXT,row,ok\n"), chunk_size=2)
    record = p2dv.CSVRecordReader(byte_reader, 3)
    with pytest.raises(p2dv.P2DVError, match="more than 3 fields"):
        record.discard_to_record_end()
    assert byte_reader.read_byte() == ord("d")


@pytest.mark.parametrize(
    "data, expected, message",
    [
        (b"a,b\n", 3, "expected 3 fields, found 2"),
        (b"a,b,c,d\n", 3, "more than 3 fields"),
    ],
)
def test_wrong_width_unmatched_record_is_rejected(data, expected, message):
    record = parse_record(data, expected, chunk_size=1)
    with pytest.raises(p2dv.P2DVError, match=message):
        record.discard_to_record_end()


def test_early_termination_at_last_selected_categorical_field_is_rejected():
    record = parse_record(b"1,01,1,2,1\nNEXT,row,ok,yes,no,tail\n", 6, chunk_size=1)
    with pytest.raises(p2dv.P2DVError, match="expected 6 fields, found 5"):
        p2dv._read_selected_source_cells(
            record,
            {"b2i204": 0, "b2i202a": 1, "b2i227": 2, "b2i222": 3, "b2i223": 4},
            0,
        )


def test_empty_trailing_fields_are_counted_as_valid_columns():
    record = parse_record(b"a,b,,\r\n", 4, chunk_size=1)
    record.discard_to_record_end()
    assert record.fields_seen == 4


def test_unmatched_field_counting_handles_chunk_boundaries_without_capture():
    record = parse_record(b'"a,\nb",c,,\r\nNEXT,row,x,y\n', 4, chunk_size=1)
    record.discard_to_record_end()
    assert record.fields_seen == 4
    assert record.finished is True
    assert record.reader.read_byte() == ord("N")
