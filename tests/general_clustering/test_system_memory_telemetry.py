"""Synthetic Windows system-memory API tests; no live system or project data."""
from __future__ import annotations

import ctypes
from datetime import datetime, timezone
from pathlib import Path
import sys
from ctypes import wintypes

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from schememmatch.process_telemetry import (  # noqa: E402
    PERFORMANCE_INFORMATION,
    SYSTEM_MEMORYSTATUSEX,
    WindowsSystemMemoryReader,
    evaluate_system_memory_reading,
)


def _apis(*, available=6_000, load=40, commit_pages=60, limit_pages=100,
          page_size=4096, fail_physical=False, fail_commit=False):
    def physical(pointer):
        if fail_physical:
            return 0
        item = ctypes.cast(pointer, ctypes.POINTER(SYSTEM_MEMORYSTATUSEX)).contents
        item.ullTotalPhys = 10_000
        item.ullAvailPhys = available
        item.dwMemoryLoad = load
        return 1

    def performance(pointer, _size):
        if fail_commit:
            return 0
        item = ctypes.cast(pointer, ctypes.POINTER(PERFORMANCE_INFORMATION)).contents
        item.PageSize = page_size
        item.CommitTotal = commit_pages
        item.CommitLimit = limit_pages
        return 1
    return physical, performance


def test_performance_information_matches_documented_windows_layout():
    expected_names = [
        "cb", "CommitTotal", "CommitLimit", "CommitPeak", "PhysicalTotal",
        "PhysicalAvailable", "SystemCache", "KernelTotal", "KernelPaged",
        "KernelNonpaged", "PageSize", "HandleCount", "ProcessCount", "ThreadCount",
    ]
    assert [name for name, _field_type in PERFORMANCE_INFORMATION._fields_] == expected_names
    fields = dict(PERFORMANCE_INFORMATION._fields_)
    assert fields["cb"] is wintypes.DWORD
    assert ctypes.sizeof(wintypes.DWORD) == 4
    size_type = ctypes.c_size_t
    assert all(fields[name] is size_type for name in (
        "CommitTotal", "CommitLimit", "CommitPeak", "PhysicalTotal",
        "PhysicalAvailable", "SystemCache", "KernelTotal", "KernelPaged",
        "KernelNonpaged", "PageSize",
    ))
    assert all(fields[name] is wintypes.DWORD for name in (
        "HandleCount", "ProcessCount", "ThreadCount",
    ))

    size_alignment = ctypes.alignment(size_type)
    dword_size = ctypes.sizeof(wintypes.DWORD)
    first_size_type = (dword_size + size_alignment - 1) // size_alignment * size_alignment
    assert PERFORMANCE_INFORMATION.cb.offset == 0
    assert PERFORMANCE_INFORMATION.CommitTotal.offset == first_size_type
    assert PERFORMANCE_INFORMATION.PageSize.offset == first_size_type + 9 * ctypes.sizeof(size_type)
    assert PERFORMANCE_INFORMATION.HandleCount.offset == first_size_type + 10 * ctypes.sizeof(size_type)
    assert PERFORMANCE_INFORMATION.ProcessCount.offset == PERFORMANCE_INFORMATION.HandleCount.offset + dword_size
    assert PERFORMANCE_INFORMATION.ThreadCount.offset == PERFORMANCE_INFORMATION.ProcessCount.offset + dword_size
    expected_size = PERFORMANCE_INFORMATION.ThreadCount.offset + dword_size
    expected_size = (expected_size + size_alignment - 1) // size_alignment * size_alignment
    assert ctypes.sizeof(PERFORMANCE_INFORMATION) == expected_size
    expected_windows_size = 104 if ctypes.sizeof(ctypes.c_void_p) == 8 else 56
    assert ctypes.sizeof(PERFORMANCE_INFORMATION) == expected_windows_size


def test_get_performance_info_receives_full_corrected_structure_size():
    physical, performance = _apis()
    observed = {}

    def capture(pointer, size):
        observed["size"] = size
        item = ctypes.cast(pointer, ctypes.POINTER(PERFORMANCE_INFORMATION)).contents
        observed["cb"] = item.cb
        return performance(pointer, size)

    result = WindowsSystemMemoryReader(
        global_status=physical, performance_info=capture,
        clock=lambda: "2026-11-21T00:00:00Z",
    ).read()
    assert result["measurement_status"] == "complete"
    assert observed == {"size": ctypes.sizeof(PERFORMANCE_INFORMATION),
                       "cb": ctypes.sizeof(PERFORMANCE_INFORMATION)}


def test_system_reading_collects_timestamped_physical_and_commit_metrics():
    physical, performance = _apis()
    result = WindowsSystemMemoryReader(
        global_status=physical, performance_info=performance,
        clock=lambda: "2026-11-21T00:00:00Z",
    ).read()
    assert result["scope"] == "system"
    assert result["timestamp_utc"] == "2026-11-21T00:00:00Z"
    assert isinstance(result["observed_monotonic"], float)
    assert result["measurement_status"] == "complete"
    assert {
        key: result[key] for key in (
            "total_physical_bytes", "available_physical_bytes",
            "physical_memory_load_percent", "system_commit_bytes",
            "system_commit_limit_bytes", "system_commit_utilization",
            "measurement_error",
        )
    } == {
        "total_physical_bytes": 10_000,
        "available_physical_bytes": 6_000, "physical_memory_load_percent": 40,
        "system_commit_bytes": 60 * 4096, "system_commit_limit_bytes": 100 * 4096,
        "system_commit_utilization": 0.6, "measurement_error": None,
    }


def test_low_available_ram_is_reported_as_pressure():
    physical, performance = _apis(available=1_000)
    reading = WindowsSystemMemoryReader(global_status=physical, performance_info=performance).read()
    status = evaluate_system_memory_reading(
        reading, min_available_fraction=0.2, max_commit_utilization=0.9,
    )
    assert status["measurement_status"] == "complete"
    assert status["resource_status"] == "pressure"
    assert status["available_fraction"] == 0.1


def test_high_commit_utilization_is_reported_as_pressure():
    physical, performance = _apis(commit_pages=96, limit_pages=100)
    reading = WindowsSystemMemoryReader(global_status=physical, performance_info=performance).read()
    status = evaluate_system_memory_reading(
        reading, min_available_fraction=0.2, max_commit_utilization=0.9,
    )
    assert status["resource_status"] == "pressure"
    assert status["commit_utilization"] == 0.96


@pytest.mark.parametrize("kwargs", [{"fail_physical": True}, {"fail_commit": True}])
def test_failed_windows_api_is_timestamped_unavailable_without_zero_substitution(kwargs):
    physical, performance = _apis(**kwargs)
    result = WindowsSystemMemoryReader(
        global_status=physical, performance_info=performance,
        last_error=lambda: 123,
    ).read()
    assert result["measurement_status"] == "failed"
    assert result["timestamp_utc"]
    assert result["measurement_error"]
    assert result["total_physical_bytes"] is None
    assert result["system_commit_bytes"] is None
    evaluated = evaluate_system_memory_reading(
        result, min_available_fraction=0.2, max_commit_utilization=0.9,
    )
    assert evaluated["measurement_status"] == "invalid"
    assert evaluated["resource_status"] == "unavailable"


def test_get_performance_info_winerror_24_fails_closed():
    physical, performance = _apis(fail_commit=True)
    result = WindowsSystemMemoryReader(
        global_status=physical, performance_info=performance,
        last_error=lambda: 24,
        clock=lambda: "2026-11-21T00:00:00Z",
    ).read()
    assert result["measurement_status"] == "failed"
    assert "GetPerformanceInfo failed (WinError 24)" in result["measurement_error"]
    assert result["total_physical_bytes"] is None
    assert result["available_physical_bytes"] is None
    assert result["system_commit_bytes"] is None
    status = evaluate_system_memory_reading(
        result, min_available_fraction=0.2, max_commit_utilization=0.9,
    )
    assert status["measurement_status"] == "invalid"
    assert status["resource_status"] == "unavailable"


@pytest.mark.parametrize("mutate", [
    lambda x: x.update(measurement_status="failed"),
    lambda x: x.update(available_physical_bytes=None),
    lambda x: x.update(system_commit_utilization=0.1),
    lambda x: x.update(scope="worker"),
])
def test_invalid_or_incomplete_telemetry_is_not_accepted(mutate):
    physical, performance = _apis()
    reading = WindowsSystemMemoryReader(global_status=physical, performance_info=performance).read()
    mutate(reading)
    result = evaluate_system_memory_reading(
        reading, min_available_fraction=0.2, max_commit_utilization=0.9,
    )
    assert result["measurement_status"] == "invalid"
    assert result["resource_status"] == "unavailable"
    assert result["reason"]


@pytest.mark.parametrize("value", [None, [], "not a mapping", 7, object()])
def test_non_mapping_evaluator_input_returns_invalid_status(value):
    result = evaluate_system_memory_reading(
        value, min_available_fraction=0.2, max_commit_utilization=0.9,
    )
    assert result["measurement_status"] == "invalid"
    assert result["resource_status"] == "unavailable"
    assert result["reason"]


def test_system_memory_measurement_is_distinct_from_worker_working_set():
    physical, performance = _apis()
    result = WindowsSystemMemoryReader(global_status=physical, performance_info=performance).read()
    assert result["scope"] == "system"
    assert "peak_working_set_bytes" not in result
    assert "current_working_set_bytes" not in result


def _reading_at(timestamp):
    physical, performance = _apis()
    return WindowsSystemMemoryReader(
        global_status=physical, performance_info=performance,
        clock=lambda: timestamp,
    ).read()


def test_freshness_accepts_valid_recent_utc_reading():
    now = datetime(2026, 11, 21, 0, 0, 5, tzinfo=timezone.utc)
    status = evaluate_system_memory_reading(
        _reading_at("2026-11-21T00:00:04Z"), min_available_fraction=0.2,
        max_commit_utilization=0.9, max_age_seconds=5, now_utc=now,
    )
    assert status["measurement_status"] == "complete"
    assert status["resource_status"] == "within_thresholds"


@pytest.mark.parametrize("timestamp", [None, "", "not-a-time", "2026-11-21T00:00:00"])
def test_missing_or_malformed_or_non_utc_timestamp_fails_closed(timestamp):
    reading = _reading_at("2026-11-21T00:00:00Z")
    reading["timestamp_utc"] = timestamp
    status = evaluate_system_memory_reading(
        reading, min_available_fraction=0.2, max_commit_utilization=0.9,
        now_utc=datetime(2026, 11, 21, tzinfo=timezone.utc),
    )
    assert status["measurement_status"] == "invalid"
    assert status["resource_status"] == "unavailable"
    assert status["reason"]


@pytest.mark.parametrize(("timestamp", "message"), [
    ("2026-11-20T23:59:50Z", "stale"),
    ("2026-11-21T00:00:01Z", "future-dated"),
])
def test_stale_and_future_readings_are_rejected(timestamp, message):
    status = evaluate_system_memory_reading(
        _reading_at(timestamp), min_available_fraction=0.2,
        max_commit_utilization=0.9, max_age_seconds=5,
        now_utc=datetime(2026, 11, 21, tzinfo=timezone.utc),
    )
    assert status["measurement_status"] == "invalid"
    assert message in status["reason"]


@pytest.mark.parametrize("max_age", [-1, float("nan"), float("inf"), True])
def test_invalid_maximum_age_is_rejected(max_age):
    status = evaluate_system_memory_reading(
        _reading_at("2026-11-21T00:00:00Z"), min_available_fraction=0.2,
        max_commit_utilization=0.9, max_age_seconds=max_age,
        now_utc=datetime(2026, 11, 21, tzinfo=timezone.utc),
    )
    assert status["measurement_status"] == "invalid"
    assert "max_age_seconds" in status["reason"]


def test_valid_zero_offset_timestamp_is_accepted():
    status = evaluate_system_memory_reading(
        _reading_at("2026-11-21T00:00:00+00:00"),
        min_available_fraction=0.2, max_commit_utilization=0.9,
        now_utc=datetime(2026, 11, 21, tzinfo=timezone.utc),
    )
    assert status["measurement_status"] == "complete"


@pytest.mark.parametrize("kwargs", [
    {"commit_pages": -1},
    {"commit_pages": 101, "limit_pages": 100}, {"page_size": 0},
])
def test_reader_rejects_negative_inconsistent_commit_counters_and_zero_page_size(kwargs):
    physical, performance = _apis(**kwargs)
    result = WindowsSystemMemoryReader(
        global_status=physical, performance_info=performance,
        clock=lambda: "2026-11-21T00:00:00Z",
    ).read()
    assert result["measurement_status"] == "failed"
    assert result["system_commit_bytes"] is None
    assert result["measurement_error"]


@pytest.mark.parametrize("thresholds", [
    {"min_available_fraction": float("nan"), "max_commit_utilization": 0.9},
    {"min_available_fraction": float("inf"), "max_commit_utilization": 0.9},
    {"min_available_fraction": True, "max_commit_utilization": 0.9},
    {"min_available_fraction": 0.2, "max_commit_utilization": float("nan")},
    {"min_available_fraction": 0.2, "max_commit_utilization": float("inf")},
    {"min_available_fraction": 0.2, "max_commit_utilization": False},
])
def test_nan_infinite_and_boolean_thresholds_fail_closed(thresholds):
    status = evaluate_system_memory_reading(
        _reading_at("2026-11-21T00:00:00Z"), **thresholds,
        now_utc=datetime(2026, 11, 21, tzinfo=timezone.utc),
    )
    assert status["measurement_status"] == "invalid"
    assert status["resource_status"] == "unavailable"
    assert status["reason"]
