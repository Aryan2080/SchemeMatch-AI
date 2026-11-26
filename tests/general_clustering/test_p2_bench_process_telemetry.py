"""Synthetic process and mocked-API tests for P2-BENCH telemetry helpers."""
from __future__ import annotations

import ctypes
import os
from pathlib import Path
import subprocess
import sys
import time

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from schememmatch.process_telemetry import (  # noqa: E402
    PROCESS_MEMORY_COUNTERS_EX,
    ProcessTelemetryError,
    WindowsProcessMemoryReader,
    classify_worker_exit_code,
    supervise_process,
)
from schememmatch.process_telemetry import _utc_timestamp


def _python_worker(source: str) -> list[str]:
    """A tiny child process that neither loads data nor invokes an estimator."""
    return [sys.executable, "-c", source]


class _MockPopen:
    pid = 4242
    def __init__(self, *, exit_after=2, events=None):
        self.calls = 0
        self.exit_after = exit_after
        self.events = events if events is not None else []
    def poll(self):
        self.calls += 1
        return 0 if self.calls >= self.exit_after else None
    def wait(self, timeout=None):
        return 0
    def terminate(self):
        self.events.append("terminate")
    def kill(self):
        self.events.append("kill")


class _MockSystemReader:
    def __init__(self, readings):
        self.readings = list(readings)
        self.calls = 0
    def read(self):
        self.calls += 1
        value = self.readings.pop(0) if self.readings else self.readings_fallback
        if isinstance(value, Exception):
            raise value
        return value
    @property
    def readings_fallback(self):
        return _system_reading()


def _system_reading(*, available=80, total=100, commit=80, limit=100, status="complete",
                    observed_monotonic=None):
    if observed_monotonic is None:
        observed_monotonic = time.monotonic()
    return {"scope": "system", "timestamp_utc": _utc_timestamp(),
            "observed_monotonic": observed_monotonic,
            "measurement_status": status, "total_physical_bytes": total,
            "available_physical_bytes": available, "physical_memory_load_percent": 20,
            "system_commit_bytes": commit, "system_commit_limit_bytes": limit,
            "system_commit_utilization": commit / limit,
            "measurement_error": None if status == "complete" else "mock unavailable"}


def _supervise_mocked_system(readings, *, popen=None, monotonic=time.monotonic,
                             sleep=lambda _s: None, utc_now=_utc_timestamp):
    reader = _MockSystemReader(readings)
    process = popen or _MockPopen()
    result = supervise_process(
        ["synthetic-only"], popen_factory=lambda *_a, **_k: process,
        system_memory_reader=reader, monotonic=monotonic, sleep=sleep,
        utc_now=utc_now,
        poll_interval_seconds=0.001, termination_grace_seconds=0,
    )
    return result, reader, process


@pytest.mark.parametrize("inherit_stdin, expected", [(False, subprocess.DEVNULL), (True, None)])
def test_supervisor_stdin_is_inherited_only_when_explicitly_enabled(inherit_stdin, expected):
    captured = {}
    def fake_popen(command, **kwargs):
        captured["command"] = list(command)
        captured["kwargs"] = dict(kwargs)
        return _MockPopen(exit_after=1)

    telemetry = supervise_process(
        ["synthetic-only"], popen_factory=fake_popen, inherit_stdin=inherit_stdin,
        poll_interval_seconds=0.001,
    )
    assert telemetry.worker_exit_status == "success"
    assert captured["kwargs"].get("stdin") is expected
    assert captured["kwargs"]["shell"] is False


class _SequenceSession:
    def __init__(self, values):
        self.values = list(values)
        self.closed = False
        self.sample_count = 0
        self._last = None

    def sample(self):
        self.sample_count += 1
        if self.sample_count <= len(self.values):
            item = self.values[self.sample_count - 1]
            self._last = item
        else:
            item = self._last
        if isinstance(item, Exception):
            raise item
        return {
            "peak_working_set_bytes": item[0],
            "current_working_set_bytes": item[1],
        }

    def close(self):
        self.closed = True


class _SequenceReader:
    def __init__(self, values):
        self.values = values
        self.opened_pids = []
        self.session = None

    def open_pid(self, pid):
        self.opened_pids.append(pid)
        self.session = _SequenceSession(self.values)
        return self.session


def _set_counters(pointer, peak, current):
    counters = ctypes.cast(
        pointer, ctypes.POINTER(PROCESS_MEMORY_COUNTERS_EX)
    ).contents
    counters.PeakWorkingSetSize = peak
    counters.WorkingSetSize = current


def _mock_windows_reader(*, samples, calls=None, open_result=0x1234, fail_at=()):
    calls = calls if calls is not None else []
    count = {"samples": 0}

    def open_process(access, inherit, pid):
        calls.append(("open", pid))
        return open_result

    def get_memory(handle, pointer, size):
        calls.append(("sample", handle))
        assert size == ctypes.sizeof(PROCESS_MEMORY_COUNTERS_EX)
        count["samples"] += 1
        if count["samples"] in fail_at:
            return 0
        peak, current = samples[min(count["samples"] - 1, len(samples) - 1)]
        _set_counters(pointer, peak, current)
        return 1

    def close_handle(handle):
        calls.append(("close", handle))
        return 1

    return WindowsProcessMemoryReader(
        open_process=open_process,
        get_process_memory_info=get_memory,
        close_handle=close_handle,
        last_error=lambda: 5,
    )


def test_synthetic_worker_success_returns_exact_zero_exit_code():
    reader = _SequenceReader([(1000, 800), (1100, 700)])
    result = supervise_process(
        _python_worker("pass"), memory_reader=reader, poll_interval_seconds=0.01
    )
    assert result.worker_exit_code == 0
    assert result.worker_exit_status == "success"
    assert result.worker_exit_code_error is None
    assert result.memory_measurement_status == "complete"
    assert result.memory_cap_status == "not_configured"


def test_system_preflight_and_repeated_healthy_samples_allow_mocked_worker():
    result, reader, _ = _supervise_mocked_system([_system_reading(), _system_reading()])
    assert result.worker_exit_status == "success"
    assert result.system_memory_preflight_status == "passed"
    assert result.system_memory_status == "within_thresholds"
    assert [x["stage"] for x in result.system_memory_samples] == ["preflight", "periodic"]
    assert reader.calls == 2


@pytest.mark.parametrize(("available", "expected"), [(20, "passed"), (19, "pressure"), (21, "passed")])
def test_system_preflight_physical_threshold_boundaries_do_not_launch_when_low(available, expected):
    launched = []
    reader = _MockSystemReader([_system_reading(available=available, observed_monotonic=1.0)])
    result = supervise_process(["synthetic-only"], system_memory_reader=reader,
                               popen_factory=lambda *_a, **_k: launched.append(True),
                               monotonic=lambda: 1.0)
    assert result.system_memory_preflight_status == expected
    assert bool(launched) is (available >= 20)
    if available < 20:
        assert result.worker_exit_status == "preflight_physical_memory_pressure"
        assert result.worker_cleanup_status == "not_started"


@pytest.mark.parametrize(("commit", "warning", "allowed"), [
    (84, False, True), (85, True, True), (89, True, True),
    (90, True, False), (91, True, False),
])
def test_system_preflight_commit_boundaries(commit, warning, allowed):
    launched = []
    reader = _MockSystemReader([_system_reading(commit=commit, observed_monotonic=1.0)])
    result = supervise_process(["synthetic-only"], system_memory_reader=reader,
                               popen_factory=lambda *_a, **_k: launched.append(True) or _MockPopen(),
                               monotonic=lambda: 1.0, sleep=lambda _s: None)
    assert result.system_memory_warning is warning
    assert bool(launched) is allowed
    if not allowed:
        assert result.worker_exit_status == "preflight_system_commit_pressure"


@pytest.mark.parametrize("bad", [None, {"scope": "system"}, RuntimeError("reader failed")])
def test_preflight_invalid_unavailable_and_exception_never_launch(bad):
    launched = []
    reader = _MockSystemReader([bad])
    result = supervise_process(["synthetic-only"], system_memory_reader=reader,
                               popen_factory=lambda *_a, **_k: launched.append(True),
                               monotonic=lambda: 1.0)
    assert not launched
    assert result.system_memory_preflight_status in {"invalid", "unavailable"}
    assert result.worker_cleanup_status == "not_started"


def test_preflight_stale_monotonic_observation_never_launches():
    launched = []
    stale = _system_reading(observed_monotonic=time.monotonic() - 10.0)
    result = supervise_process(
        ["synthetic-only"], system_memory_reader=_MockSystemReader([stale]),
        popen_factory=lambda *_a, **_k: launched.append(True),
    )
    assert not launched
    assert result.system_memory_preflight_status == "invalid"
    assert result.system_memory_preflight_reason == "preflight_system_memory_telemetry_stale"
    assert result.worker_cleanup_status == "not_started"


def test_in_run_physical_pressure_uses_single_bounded_cleanup():
    events = []
    process = _MockPopen(exit_after=100, events=events)
    result, _, _ = _supervise_mocked_system([_system_reading(), _system_reading(available=19)], popen=process)
    assert result.system_memory_termination_reason == "system_available_memory_pressure"
    assert result.worker_reaped is True
    assert events == ["terminate"]


def test_in_run_physical_availability_exactly_twenty_percent_continues_without_termination():
    events = []
    process = _MockPopen(exit_after=2, events=events)
    result, _, _ = _supervise_mocked_system(
        [_system_reading(), _system_reading(available=20)], popen=process,
    )
    assert result.worker_exit_status == "success"
    assert result.system_memory_status == "within_thresholds"
    assert result.system_memory_termination_reason is None
    assert result.system_memory_samples[-1]["evaluation"]["available_fraction"] == pytest.approx(0.20)
    assert result.termination_requested is False
    assert events == []


def test_in_run_commit_warning_continues_and_is_recorded():
    result, _, _ = _supervise_mocked_system([_system_reading(), _system_reading(commit=85)])
    assert result.worker_exit_status == "success"
    assert result.system_memory_warning is True
    assert len(result.system_memory_samples) == 2


def test_in_run_commit_at_eighty_nine_percent_warns_without_termination():
    events = []
    result, _, _ = _supervise_mocked_system(
        [_system_reading(), _system_reading(commit=89)],
        popen=_MockPopen(exit_after=2, events=events),
    )
    assert result.worker_exit_status == "success"
    assert result.system_memory_warning is True
    assert result.system_memory_status == "within_thresholds"
    assert result.system_memory_termination_reason is None
    assert result.system_memory_samples[-1]["evaluation"]["commit_utilization"] == pytest.approx(0.89)
    assert result.termination_requested is False
    assert events == []


def test_in_run_commit_hard_stop_terminates():
    events = []
    process = _MockPopen(exit_after=100, events=events)
    result, _, _ = _supervise_mocked_system([_system_reading(), _system_reading(commit=90)], popen=process)
    assert result.system_memory_termination_reason == "system_commit_pressure"
    assert result.worker_reaped is True
    assert events == ["terminate"]


def test_simultaneous_worker_and_system_pressure_preserves_precedence_and_single_cleanup():
    events = []
    process = _MockPopen(exit_after=100, events=events)
    process_reader = _SequenceReader([(500, 400), (1500, 1200), (1500, 1200)])
    system_reader = _MockSystemReader([
        _system_reading(), _system_reading(commit=90),
    ])
    result = supervise_process(
        ["synthetic-only"], popen_factory=lambda *_a, **_k: process,
        memory_cap_bytes=1000, memory_reader=process_reader,
        system_memory_reader=system_reader,
        poll_interval_seconds=0.001, termination_grace_seconds=0,
    )
    # Existing precedence is worker working-set breach first; system commit
    # pressure remains separately available as secondary diagnostic evidence.
    assert result.worker_exit_status == "memory_cap_exceeded"
    assert result.memory_cap_status == "exceeded"
    assert result.system_memory_termination_reason == "system_commit_pressure"
    assert result.system_memory_status == "pressure"
    assert result.worker_reaped is True
    assert events == ["terminate"]


@pytest.mark.parametrize("bad", [{"scope": "system"}, RuntimeError("poll failure")])
def test_in_run_invalid_or_exceptional_reading_fails_closed_without_reuse(bad):
    events = []
    result, reader, _ = _supervise_mocked_system([_system_reading(), bad], popen=_MockPopen(exit_after=100, events=events))
    assert result.system_memory_status == "incomplete"
    assert result.system_memory_termination_reason == "system_memory_telemetry_failure"
    assert len(result.system_memory_samples) == 2
    assert events == ["terminate"]
    assert reader.calls == 2


def test_in_run_explicit_unavailable_measurement_fails_closed_without_reuse():
    events = []
    result, reader, _ = _supervise_mocked_system(
        [_system_reading(), _system_reading(status="unavailable")],
        popen=_MockPopen(exit_after=100, events=events),
    )
    assert len(result.system_memory_samples) == 2
    assert result.system_memory_samples[0]["evaluation"]["measurement_status"] == "complete"
    assert result.system_memory_samples[1]["measurement_status"] == "unavailable"
    assert result.system_memory_status == "incomplete"
    assert result.system_memory_termination_reason == "system_memory_telemetry_failure"
    assert result.worker_exit_status == "system_memory_telemetry_failure"
    assert reader.calls == 2
    assert result.worker_reaped is True
    assert events == ["terminate"]


@pytest.mark.parametrize(("advance_seconds", "expected_freshness"), [
    (4.9, "fresh"),
    (5.1, "stale"),
])
def test_monotonic_clock_advancement_controls_periodic_freshness(
    advance_seconds, expected_freshness,
):
    class FakeClock:
        value = 100.0

        def monotonic(self):
            return self.value

        def sleep(self, _duration):
            self.value += advance_seconds

    clock = FakeClock()
    events = []
    # The synthetic observations are paired with monotonic time 100. The
    # periodic reading is deliberately timestamped before the simulated delay,
    # modeling a cached/slow observation. UTC is held fixed and cannot affect
    # the monotonic freshness decision.
    readings = [
        _system_reading(observed_monotonic=100.0),
        _system_reading(observed_monotonic=100.0),
    ]
    result, reader, _ = _supervise_mocked_system(
        readings,
        popen=_MockPopen(exit_after=2 if expected_freshness == "fresh" else 100, events=events),
        monotonic=clock.monotonic,
        sleep=clock.sleep,
        utc_now=lambda: "2000-01-01T00:00:00Z",
    )
    periodic = result.system_memory_samples[-1]
    assert periodic["freshness_status"] == expected_freshness
    assert reader.calls == 2
    if expected_freshness == "fresh":
        assert result.worker_exit_status == "success"
        assert result.system_memory_status == "within_thresholds"
        assert result.system_memory_termination_reason is None
        assert events == []
    else:
        assert result.system_memory_status == "incomplete"
        assert result.system_memory_termination_reason == "system_memory_telemetry_failure"
        assert result.worker_exit_status == "system_memory_telemetry_failure"
        assert events == ["terminate"]


def test_in_run_stale_monotonic_observation_fails_closed_without_reusing_preflight():
    events = []
    stale = _system_reading()
    stale["observed_monotonic"] = time.monotonic() - 10.0
    result, reader, _ = _supervise_mocked_system(
        [_system_reading(), stale],
        popen=_MockPopen(exit_after=100, events=events),
    )
    assert result.system_memory_status == "incomplete"
    assert result.system_memory_termination_reason == "system_memory_telemetry_failure"
    assert result.system_memory_samples[1]["freshness_status"] == "stale"
    assert "freshness interval" in result.system_memory_samples[1]["evaluation"]["reason"]
    assert reader.calls == 2
    assert events == ["terminate"]


def test_utc_wall_clock_adjustment_does_not_override_fresh_monotonic_observation():
    result, _, _ = _supervise_mocked_system(
        [_system_reading(), _system_reading()],
        utc_now=lambda: "2000-01-01T00:00:00Z",
    )
    assert result.system_memory_preflight_status == "passed"
    assert result.system_memory_status == "within_thresholds"
    assert len(result.system_memory_samples) == 2


def test_synthetic_worker_nonzero_exit_code_is_preserved():
    reader = _SequenceReader([(1000, 800), (1000, 800)])
    result = supervise_process(
        _python_worker("raise SystemExit(23)"),
        memory_reader=reader,
        poll_interval_seconds=0.01,
    )
    assert result.worker_exit_code == 23
    assert result.worker_exit_status == "nonzero_exit"


def test_worker_timeout_is_distinct_from_normal_exit():
    reader = _SequenceReader([(1000, 800)] * 20)
    result = supervise_process(
        _python_worker("import time; time.sleep(10)"),
        memory_reader=reader,
        timeout_seconds=0.1,
        termination_grace_seconds=0.2,
        poll_interval_seconds=0.01,
    )
    assert result.worker_timed_out is True
    assert result.worker_exit_status == "timeout"
    assert result.worker_exit_code is not None


def test_null_exit_status_is_never_classified_as_success():
    assert classify_worker_exit_code(None) == "exit_status_unavailable"


def test_known_external_termination_status_is_distinct():
    assert classify_worker_exit_code(0xC000013A, platform="win32") == "external_termination"


def test_psapi_peak_and_current_fields_are_extracted_and_handle_is_retained():
    calls = []
    reader = _mock_windows_reader(samples=[(987654, 654321), (1200000, 800000)], calls=calls)
    session = reader.open_pid(501)
    first = session.sample()
    second = session.sample()
    assert first == {"current_working_set_bytes": 654321, "peak_working_set_bytes": 987654}
    assert second == {"current_working_set_bytes": 800000, "peak_working_set_bytes": 1200000}
    assert calls == [("open", 501), ("sample", 0x1234), ("sample", 0x1234)]
    session.close()
    assert calls[-1] == ("close", 0x1234)
    assert calls.count(("open", 501)) == 1


def test_worker_and_supervisor_pids_are_recorded_separately():
    reader = _SequenceReader([(1000, 800), (1000, 700)])
    result = supervise_process(
        _python_worker("pass"), memory_reader=reader, poll_interval_seconds=0.01
    )
    assert result.worker_pid is not None
    assert result.supervisor_pid == os.getpid()
    assert result.worker_pid != result.supervisor_pid
    assert result.process_start_utc.endswith("Z")
    assert result.process_end_utc.endswith("Z")
    assert result.measurement_completed_utc.endswith("Z")
    assert reader.opened_pids == [result.worker_pid]
    assert reader.session.closed is True


def test_capped_reader_initialization_failure_prevents_worker_launch():
    launched = []

    def fail_reader_initialization():
        raise OSError("synthetic PSAPI initialization failure")

    def forbidden_popen(*args, **kwargs):
        launched.append(True)
        raise AssertionError("capped worker must not launch")

    result = supervise_process(
        ["synthetic-worker"],
        memory_cap_bytes=4096,
        memory_reader_factory=fail_reader_initialization,
        popen_factory=forbidden_popen,
    )
    assert launched == []
    assert result.worker_pid is None
    assert result.worker_exit_code is None
    assert result.worker_exit_status == "telemetry_failure"
    assert result.memory_cap_status == "incomplete"
    assert result.memory_cap_exceeded is None
    assert result.peak_working_set_bytes is None
    assert "initialization failure" in result.peak_working_set_error


def test_initial_sample_failure_terminates_and_reaps_capped_worker():
    reader = _SequenceReader([OSError("initial sample unavailable"), (3000, 2500)])
    result = supervise_process(
        _python_worker("import time; time.sleep(10)"),
        memory_cap_bytes=10000,
        memory_reader=reader,
        termination_grace_seconds=0.5,
        poll_interval_seconds=0.01,
    )
    assert result.worker_exit_status == "telemetry_failure"
    assert result.worker_exit_code == 1  # Windows Popen.terminate uses TerminateProcess(..., 1).
    assert result.telemetry_sampling_errors[0]["stage"] == "initial"
    assert result.memory_cap_status == "incomplete"
    assert result.memory_cap_exceeded is None
    assert reader.session.closed


def test_subsequent_sampling_failure_reaps_worker_and_preserves_last_peak_and_error():
    reader = _SequenceReader([
        (1200, 1000),
        OSError("periodic sample unavailable"),
        OSError("final sample unavailable"),
    ])
    result = supervise_process(
        _python_worker("import time; time.sleep(10)"),
        memory_cap_bytes=5000,
        memory_reader=reader,
        termination_grace_seconds=0.5,
        poll_interval_seconds=0.01,
    )
    assert result.worker_exit_status == "telemetry_failure"
    assert result.worker_exit_code == 1  # actual worker status from Windows termination
    assert result.memory_cap_status == "incomplete"
    assert result.memory_cap_exceeded is None
    assert result.last_observed_peak_working_set_bytes == 1200
    assert result.peak_working_set_bytes == 1200
    assert result.peak_working_set_error == "OSError: final sample unavailable"
    assert [x["stage"] for x in result.telemetry_sampling_errors] == ["periodic", "final"]
    assert result.memory_measurement_status == "partial"
    assert result.peak_working_set_is_lifetime_complete is False
    assert reader.session.closed


def test_final_measurement_completes_lifetime_peak_on_retained_handle():
    calls = []
    reader = _mock_windows_reader(samples=[(1000, 900), (1400, 1000)], calls=calls)
    result = supervise_process(
        _python_worker("pass"),
        memory_cap_bytes=2000,
        memory_reader=reader,
        poll_interval_seconds=0.01,
    )
    assert result.memory_measurement_status == "complete"
    assert result.peak_working_set_is_lifetime_complete is True
    assert result.peak_working_set_bytes == 1400
    assert result.memory_cap_status == "enforced"
    assert result.memory_cap_exceeded is False
    assert calls[0][0] == "open"
    assert calls[-1][0] == "close"
    assert calls.count(("open", result.worker_pid)) == 1
    assert sum(call[0] == "sample" for call in calls) >= 2


def test_measured_memory_cap_breach_triggers_worker_termination():
    reader = _SequenceReader([(5000, 4500), (5200, 4000)])
    result = supervise_process(
        _python_worker("import time; time.sleep(10)"),
        memory_cap_bytes=4096,
        memory_reader=reader,
        termination_grace_seconds=0.5,
        poll_interval_seconds=0.01,
    )
    assert result.worker_exit_status == "memory_cap_exceeded"
    assert result.worker_exit_code == 1  # actual worker status from Windows termination
    assert result.memory_cap_status == "exceeded"
    assert result.memory_cap_exceeded is True
    assert result.peak_working_set_bytes == 5200


def test_unavailable_uncapped_telemetry_runs_without_fabricating_memory():
    def fail_reader_initialization():
        raise OSError("optional telemetry initialization failed")

    result = supervise_process(
        _python_worker("pass"),
        memory_reader_factory=fail_reader_initialization,
        poll_interval_seconds=0.01,
    )
    assert result.worker_exit_code == 0
    assert result.worker_exit_status == "success"
    assert result.memory_cap_status == "not_configured"
    assert result.memory_measurement_status == "unavailable"
    assert result.peak_working_set_bytes is None
    assert result.peak_working_set_error == "OSError: optional telemetry initialization failed"
    assert result.telemetry_sampling_errors[0]["stage"] == "initialization"


def test_native_api_failure_keeps_measurement_null_and_closes_handle():
    closed = []
    reader = WindowsProcessMemoryReader(
        open_process=lambda access, inherit, pid: 44,
        get_process_memory_info=lambda *args: 0,
        close_handle=lambda handle: closed.append(handle) or 1,
        last_error=lambda: 5,
    )
    with pytest.raises(ProcessTelemetryError, match="GetProcessMemoryInfo failed"):
        reader.read_pid(901)
    assert closed == [44]


def test_missing_process_handle_raises_without_synthetic_memory_value():
    reader = WindowsProcessMemoryReader(
        open_process=lambda access, inherit, pid: None,
        get_process_memory_info=lambda *args: 1,
        close_handle=lambda handle: 1,
        last_error=lambda: 6,
    )
    with pytest.raises(ProcessTelemetryError, match="OpenProcess failed"):
        reader.open_pid(902)


@pytest.mark.parametrize(
    "kwargs,expected",
    [
        ({}, "not_configured"),
        ({"memory_cap_bytes": 2000}, "enforced"),
        ({"memory_cap_bytes": 500}, "exceeded"),
        ({"memory_cap_bytes": 2000, "fail_final": True}, "incomplete"),
    ],
)
def test_memory_cap_status_serializes_each_state(kwargs, expected):
    fail_final = kwargs.pop("fail_final", False)
    values = [(1000, 800), (1000, 700)]
    if expected == "exceeded":
        values = [(1000, 800), (1000, 700)]
        kwargs["memory_cap_bytes"] = 500
    if fail_final:
        values = [(1000, 800), OSError("final read failed")]
    reader = _SequenceReader(values)
    result = supervise_process(
        _python_worker("pass"),
        memory_reader=reader,
        poll_interval_seconds=0.01,
        **kwargs,
    )
    serialized = result.to_dict()
    assert serialized["memory_cap_status"] == expected
    assert serialized["worker_exit_code"] == serialized["exit_code"]
    if expected in {"incomplete", "not_configured"}:
        assert serialized["memory_cap_exceeded"] is None


def test_legacy_monitor_field_names_remain_available():
    reader = _SequenceReader([(1000, 800), (1100, 700)])
    result = supervise_process(
        _python_worker("pass"), memory_reader=reader, poll_interval_seconds=0.01
    )
    serialized = result.to_dict()
    assert serialized["worker_exit_code"] == serialized["exit_code"] == 0
    assert serialized["worker_pid"] == serialized["process_id"]
    assert serialized["peak_working_set_bytes"] == serialized["peak_process_working_set_bytes"]
    assert "parent_observed_wall_seconds" in serialized
    assert "peak_working_set_source" in serialized
    assert serialized["memory_cap_status"] == "not_configured"


def test_poll_failure_is_telemetry_failure_and_preserves_reaped_exit_code():
    class PollFailureProcess:
        pid = 704

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def poll(self):
            raise OSError("synthetic poll failure")

        def terminate(self):
            pass

        def wait(self, timeout=None):
            return 9

    result = supervise_process(
        ["synthetic-worker"], popen_factory=lambda *args, **kwargs: PollFailureProcess()
    )
    assert result.worker_exit_status == "telemetry_failure"
    assert result.worker_exit_code == 9
    assert "synthetic poll failure" in result.supervisor_exception


def test_popen_factory_error_remains_launch_failure_without_worker_state():
    def fail_to_launch(*_args, **_kwargs):
        raise OSError("synthetic process creation failure")

    result = supervise_process(["synthetic-worker"], popen_factory=fail_to_launch)

    assert result.worker_exit_status == "launch_failure"
    assert result.worker_pid is None
    assert result.worker_exit_code is None
    assert result.worker_cleanup_status == "not_started"
    assert result.worker_reaped is None
    assert result.termination_requested is False
    assert result.supervisor_exception == "OSError: synthetic process creation failure"


def test_null_exit_after_timeout_is_not_coerced_to_zero():
    class MissingExitCodeProcess:
        pid = 703

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def poll(self):
            return None

        def terminate(self):
            pass

        def kill(self):
            pass

        def wait(self, timeout=None):
            if timeout is not None:
                raise subprocess.TimeoutExpired("synthetic-worker", timeout)
            return None

    result = supervise_process(
        ["synthetic-worker"],
        popen_factory=lambda *args, **kwargs: MissingExitCodeProcess(),
        timeout_seconds=0.02,
        termination_grace_seconds=0.01,
        poll_interval_seconds=0.01,
    )
    assert result.worker_exit_code is None
    assert result.worker_exit_status == "timeout_cleanup_unresolved"
    assert result.worker_reaped is False
    assert result.worker_cleanup_status == "running_unresolved"
    assert result.to_dict()["exit_code"] is None


def test_post_cleanup_confirmation_replaces_stale_unresolved_timeout_status():
    class EventuallyObservedExitProcess:
        pid = 711

        def __init__(self):
            self.poll_calls = 0

        def poll(self):
            self.poll_calls += 1
            if self.poll_calls == 1:
                return None  # confirmed running before terminate
            if self.poll_calls == 2:
                raise OSError("first cleanup status query failed")
            return 37  # post-cleanup query confirms and reaps the child

        def terminate(self):
            pass

        def wait(self, timeout=None):
            if timeout == 0:
                raise OSError("nonblocking status fallback unavailable")
            raise subprocess.TimeoutExpired("synthetic-worker", timeout)

        def kill(self):
            raise AssertionError("kill is not attempted when post-grace state is unknown")

    clock_values = iter([0.0, 0.0, 1.0, 1.1])
    result = supervise_process(
        ["synthetic-worker"],
        popen_factory=lambda *args, **kwargs: EventuallyObservedExitProcess(),
        timeout_seconds=0.5,
        termination_grace_seconds=0.01,
        poll_interval_seconds=0.01,
        monotonic=lambda: next(clock_values),
    )
    assert result.worker_timed_out is True
    assert result.worker_reaped is True
    assert result.worker_cleanup_status == "reaped"
    assert result.worker_exit_code == 37
    assert result.worker_exit_status == "timeout"


def test_unexpected_callback_exception_terminates_and_reaps_live_worker():
    created = []

    def capture_popen(*args, **kwargs):
        worker = subprocess.Popen(*args, **kwargs)
        created.append(worker)
        return worker

    def fail_during_supervision(_seconds):
        raise RuntimeError("synthetic supervisor callback failure")

    reader = _SequenceReader([(1200, 1000)])
    result = supervise_process(
        _python_worker("import time; time.sleep(10)"),
        memory_reader=reader,
        popen_factory=capture_popen,
        sleep=fail_during_supervision,
        termination_grace_seconds=0.5,
    )
    assert result.worker_exit_status == "telemetry_failure"
    assert result.supervisor_exception == "RuntimeError: synthetic supervisor callback failure"
    assert result.worker_exit_code == 1
    assert created[0].poll() == result.worker_exit_code  # explicitly reaped before supervisor return
    assert result.peak_working_set_bytes == 1200


def test_termination_failure_and_kill_fallback_are_reported_and_reaped():
    state = {"terminated": False, "killed": False, "reaped": False}

    class CleanupFailureProcess:
        pid = 705

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            assert state["reaped"]
            return False

        def poll(self):
            return None if not state["reaped"] else 41

        def terminate(self):
            state["terminated"] = True
            raise OSError("synthetic terminate failure")

        def wait(self, timeout=None):
            if timeout is not None:
                if state["killed"]:
                    state["reaped"] = True
                    return 41
                raise subprocess.TimeoutExpired("synthetic-worker", timeout)
            raise AssertionError("an unbounded wait is prohibited")

        def kill(self):
            state["killed"] = True

    def fail_callback(_seconds):
        raise RuntimeError("trigger cleanup")

    reader = _SequenceReader([(1000, 800)])
    result = supervise_process(
        ["synthetic-worker"],
        memory_reader=reader,
        popen_factory=lambda *args, **kwargs: CleanupFailureProcess(),
        sleep=fail_callback,
        termination_grace_seconds=0.01,
    )
    assert state == {"terminated": True, "killed": True, "reaped": True}
    assert result.worker_exit_status == "telemetry_failure"
    assert result.supervisor_exception == "RuntimeError: trigger cleanup"
    assert result.worker_exit_code == 41
    assert result.termination_requested is True  # kill() succeeded despite terminate() failure
    assert any("termination_error" in item for item in result.cleanup_errors)


def test_terminate_and_kill_double_failure_returns_unresolved_without_blocking():
    events = []

    class UnkillableProcess:
        pid = 706

        def poll(self):
            events.append("poll")
            return None

        def terminate(self):
            events.append("terminate")
            raise OSError("terminate denied")

        def kill(self):
            events.append("kill")
            raise OSError("kill denied")

        def wait(self, timeout=None):
            events.append(("wait", timeout))
            assert timeout is not None
            raise subprocess.TimeoutExpired("synthetic-worker", timeout)

    def fail_callback(_seconds):
        raise RuntimeError("original callback failure")

    started = time.monotonic()
    result = supervise_process(
        ["synthetic-worker"],
        popen_factory=lambda *args, **kwargs: UnkillableProcess(),
        sleep=fail_callback,
        termination_grace_seconds=0.02,
    )
    assert time.monotonic() - started < 1.0
    assert result.worker_reaped is False
    assert result.worker_cleanup_status == "running_unresolved"
    assert result.worker_exit_code is None
    assert result.worker_exit_status == "telemetry_failure"
    assert result.termination_requested is False
    assert result.supervisor_exception == "RuntimeError: original callback failure"
    assert any("termination_error" in item and "terminate denied" in item for item in result.cleanup_errors)
    assert any("kill_error" in item and "kill denied" in item for item in result.cleanup_errors)
    assert any("worker_still_running" in item for item in result.cleanup_errors)
    assert all(isinstance(item, tuple) and item[0] == "wait" and item[1] is not None
               for item in events if isinstance(item, tuple))


def test_kill_failure_can_still_preserve_independently_observed_exit_code():
    state = {"exit_code": None}

    class ExitsDuringKillProcess:
        pid = 707

        def poll(self):
            return state["exit_code"]

        def terminate(self):
            pass

        def wait(self, timeout=None):
            raise subprocess.TimeoutExpired("synthetic-worker", timeout)

        def kill(self):
            state["exit_code"] = 17
            raise OSError("kill raced with independent exit")

    result = supervise_process(
        ["synthetic-worker"],
        popen_factory=lambda *args, **kwargs: ExitsDuringKillProcess(),
        sleep=lambda _seconds: (_ for _ in ()).throw(RuntimeError("trigger cleanup")),
        termination_grace_seconds=0.01,
    )
    assert result.worker_reaped is True
    assert result.worker_cleanup_status == "reaped"
    assert result.worker_exit_code == 17
    assert result.worker_exit_status == "telemetry_failure"
    assert any("kill_error" in item for item in result.cleanup_errors)
    assert result.termination_requested is True  # terminate() successfully submitted


def test_successful_kill_uses_bounded_wait_and_records_reaped_code():
    state = {"killed": False, "wait_timeouts": []}

    class KillableProcess:
        pid = 708

        def poll(self):
            return 0 if state["killed"] else None

        def terminate(self):
            pass

        def wait(self, timeout=None):
            state["wait_timeouts"].append(timeout)
            if not state["killed"]:
                raise subprocess.TimeoutExpired("synthetic-worker", timeout)
            return 23

        def kill(self):
            state["killed"] = True

    result = supervise_process(
        ["synthetic-worker"],
        popen_factory=lambda *args, **kwargs: KillableProcess(),
        sleep=lambda _seconds: (_ for _ in ()).throw(RuntimeError("trigger cleanup")),
        termination_grace_seconds=0.01,
    )
    assert result.worker_reaped is True
    assert result.worker_exit_code == 23
    assert result.worker_cleanup_status == "reaped"
    assert result.termination_requested is True
    assert len(state["wait_timeouts"]) == 2
    assert all(timeout is not None for timeout in state["wait_timeouts"])


def test_cleanup_does_not_call_popen_context_manager_exit():
    state = {"terminated": False, "exit_code": None, "context_exit_called": False}

    class ContextTrapProcess:
        pid = 709

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            state["context_exit_called"] = True
            raise AssertionError("Popen context exit must not own unresolved cleanup")

        def poll(self):
            return state["exit_code"]

        def terminate(self):
            state["terminated"] = True
            state["exit_code"] = 1

        def wait(self, timeout=None):
            assert timeout is not None
            return state["exit_code"]

    result = supervise_process(
        ["synthetic-worker"],
        popen_factory=lambda *args, **kwargs: ContextTrapProcess(),
        sleep=lambda _seconds: (_ for _ in ()).throw(RuntimeError("trigger cleanup")),
        termination_grace_seconds=0.01,
    )
    assert state["terminated"] is True
    assert state["context_exit_called"] is False
    assert result.worker_reaped is True
    assert result.worker_exit_code == 1


def test_unresolved_worker_keeps_partial_memory_and_closes_after_final_sample():
    events = []

    class OrderedSession(_SequenceSession):
        def sample(self):
            events.append("sample")
            return super().sample()

        def close(self):
            events.append("close")
            super().close()

    class OrderedReader:
        def __init__(self):
            self.session = OrderedSession([(3210, 3000)])

        def open_pid(self, _pid):
            return self.session

    class UnkillableProcess:
        pid = 710

        def poll(self):
            return None

        def terminate(self):
            raise OSError("terminate denied")

        def kill(self):
            raise OSError("kill denied")

        def wait(self, timeout=None):
            raise subprocess.TimeoutExpired("synthetic-worker", timeout)

    result = supervise_process(
        ["synthetic-worker"],
        memory_cap_bytes=10000,
        memory_reader=OrderedReader(),
        popen_factory=lambda *args, **kwargs: UnkillableProcess(),
        sleep=lambda _seconds: (_ for _ in ()).throw(RuntimeError("trigger cleanup")),
        termination_grace_seconds=0.01,
    )
    assert result.worker_reaped is False
    assert result.worker_exit_code is None
    assert result.peak_working_set_bytes == 3210
    assert result.last_observed_peak_working_set_bytes == 3210
    assert result.peak_working_set_is_lifetime_complete is False
    assert result.memory_measurement_status == "partial"
    assert result.memory_cap_status == "incomplete"
    assert result.memory_cap_exceeded is None
    assert result.final_memory_sample_stage == "unresolved_final"
    assert events[-2:] == ["sample", "close"]


def test_timeout_includes_launch_and_initial_monitoring_setup():
    launched = []

    def delayed_popen(*args, **kwargs):
        time.sleep(0.03)
        worker = subprocess.Popen(*args, **kwargs)
        launched.append(worker)
        return worker

    class DelayedReader(_SequenceReader):
        def open_pid(self, pid):
            time.sleep(0.04)
            return super().open_pid(pid)

    reader = DelayedReader([(1000, 800)])
    result = supervise_process(
        _python_worker("import time; time.sleep(10)"),
        timeout_seconds=0.05,
        memory_cap_bytes=4096,
        memory_reader=reader,
        popen_factory=delayed_popen,
        poll_interval_seconds=0.01,
        termination_grace_seconds=0.5,
    )
    assert result.worker_timed_out is True
    assert result.worker_exit_status == "timeout"
    assert result.parent_observed_wall_seconds >= 0.05
    assert result.process_start_utc is not None
    assert result.worker_exit_code == 1
    assert launched[0].poll() == result.worker_exit_code
