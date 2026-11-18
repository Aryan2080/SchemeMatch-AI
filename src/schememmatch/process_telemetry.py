"""Process supervision with fail-closed Windows working-set telemetry.

This module does not import SchemeMatch datasets or estimators. It is for
future, separately authorized worker processes only.
"""
from __future__ import annotations

import ctypes
from ctypes import wintypes
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import math
import os
import subprocess
import sys
import time
from typing import Any, Callable, Sequence


class ProcessTelemetryError(RuntimeError):
    """A requested process telemetry measurement could not be obtained."""


class PROCESS_MEMORY_COUNTERS_EX(ctypes.Structure):
    """Windows PSAPI counters; working-set values are measured in bytes."""

    _fields_ = [
        ("cb", wintypes.DWORD),
        ("PageFaultCount", wintypes.DWORD),
        ("PeakWorkingSetSize", ctypes.c_size_t),
        ("WorkingSetSize", ctypes.c_size_t),
        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
        ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
        ("PagefileUsage", ctypes.c_size_t),
        ("PeakPagefileUsage", ctypes.c_size_t),
        ("PrivateUsage", ctypes.c_size_t),
    ]


class WindowsProcessMemorySession:
    """One retained OpenProcess handle used for all samples of one worker."""

    def __init__(self, pid: int, handle: Any, api: Any) -> None:
        self.pid = pid
        self._handle = handle
        self._api = api
        self._closed = False

    def sample(self) -> dict[str, int]:
        if self._closed:
            raise ProcessTelemetryError("Windows process memory session is already closed")
        counters = PROCESS_MEMORY_COUNTERS_EX()
        counters.cb = ctypes.sizeof(counters)
        if not self._api.get_process_memory_info(
            self._handle, ctypes.byref(counters), counters.cb
        ):
            raise ProcessTelemetryError(
                "GetProcessMemoryInfo failed for worker PID "
                f"{self.pid} (WinError {self._api.last_error()})"
            )
        return {
            "current_working_set_bytes": int(counters.WorkingSetSize),
            "peak_working_set_bytes": int(counters.PeakWorkingSetSize),
        }

    def close(self) -> None:
        """Attempt CloseHandle once; do not retry an ambiguous failed close."""
        if self._closed:
            return
        # A false return may not establish whether Windows consumed the handle.
        # Treat the attempt as terminal so an idempotent call cannot double-close.
        self._closed = True
        if not self._api.close_handle(self._handle):
            raise ProcessTelemetryError(
                f"CloseHandle failed for worker PID {self.pid} "
                f"(WinError {self._api.last_error()})"
            )


class WindowsProcessMemoryReader:
    """Open a Windows process once and retain its handle through worker exit.

    A successful final ``sample()`` is taken after the worker terminates and
    before ``close()``. PSAPI's peak counter is cumulative for the process. If
    the process exits before its handle can be opened, the caller records an
    unavailable measurement rather than substituting a system-wide value.
    """

    PROCESS_QUERY_INFORMATION = 0x0400
    PROCESS_VM_READ = 0x0010

    def __init__(
        self,
        *,
        open_process: Callable[..., Any] | None = None,
        get_process_memory_info: Callable[..., Any] | None = None,
        close_handle: Callable[..., Any] | None = None,
        last_error: Callable[[], int] | None = None,
    ) -> None:
        injected = (open_process, get_process_memory_info, close_handle, last_error)
        if all(item is not None for item in injected):
            self._api = _WindowsApi(
                open_process, get_process_memory_info, close_handle, last_error
            )
            return
        if any(item is not None for item in injected):
            raise ValueError("Inject all four Windows API functions or none")
        if os.name != "nt":
            raise ProcessTelemetryError(
                "Windows PSAPI working-set telemetry is unavailable on this platform"
            )

        kernel32 = ctypes.WinDLL("kernel32.dll", use_last_error=True)
        psapi = ctypes.WinDLL("Psapi.dll", use_last_error=True)
        kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        kernel32.OpenProcess.restype = wintypes.HANDLE
        kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
        kernel32.CloseHandle.restype = wintypes.BOOL
        psapi.GetProcessMemoryInfo.argtypes = [
            wintypes.HANDLE,
            ctypes.POINTER(PROCESS_MEMORY_COUNTERS_EX),
            wintypes.DWORD,
        ]
        psapi.GetProcessMemoryInfo.restype = wintypes.BOOL
        self._api = _WindowsApi(
            kernel32.OpenProcess,
            psapi.GetProcessMemoryInfo,
            kernel32.CloseHandle,
            ctypes.get_last_error,
        )

    def open_pid(self, pid: int) -> WindowsProcessMemorySession:
        if isinstance(pid, bool) or not isinstance(pid, int) or pid <= 0:
            raise ProcessTelemetryError("A positive integer worker PID is required")
        handle = self._api.open_process(
            self.PROCESS_QUERY_INFORMATION | self.PROCESS_VM_READ,
            False,
            pid,
        )
        if not handle:
            raise ProcessTelemetryError(
                f"OpenProcess failed for worker PID {pid} "
                f"(WinError {self._api.last_error()})"
            )
        return WindowsProcessMemorySession(pid, handle, self._api)

    def read_pid(self, pid: int) -> dict[str, int]:
        """Compatibility one-shot reader; supervision uses ``open_pid``."""
        session = self.open_pid(pid)
        try:
            return session.sample()
        finally:
            session.close()


@dataclass(frozen=True)
class _WindowsApi:
    open_process: Callable[..., Any]
    get_process_memory_info: Callable[..., Any]
    close_handle: Callable[..., Any]
    last_error: Callable[[], int]


@dataclass(frozen=True)
class ProcessTelemetry:
    worker_exit_code: int | None
    worker_exit_status: str
    worker_pid: int | None
    supervisor_pid: int
    worker_reaped: bool | None
    worker_cleanup_status: str
    termination_requested: bool
    process_start_utc: str | None
    process_end_utc: str | None
    measurement_completed_utc: str
    parent_observed_wall_seconds: float | None
    peak_working_set_bytes: int | None
    last_observed_peak_working_set_bytes: int | None
    current_working_set_bytes: int | None
    peak_working_set_is_lifetime_complete: bool
    final_memory_sample_stage: str | None
    memory_measurement_status: str
    memory_cap_status: str
    peak_working_set_source: str | None
    peak_working_set_error: str | None
    telemetry_sampling_errors: list[dict[str, str]]
    worker_exit_code_error: str | None
    supervisor_exception: str | None
    cleanup_errors: list[str]
    worker_timed_out: bool
    memory_cap_bytes: int | None
    memory_cap_exceeded: bool | None
    platform: str
    measurement_poll_interval_seconds: float

    def to_dict(self) -> dict[str, Any]:
        """Serialize the explicit schema and compatible historical field aliases."""
        data = asdict(self)
        data.update(
            {
                "exit_code": self.worker_exit_code,
                "process_id": self.worker_pid,
                "peak_process_working_set_bytes": self.peak_working_set_bytes,
            }
        )
        return data


def classify_worker_exit_code(exit_code: int | None, *, platform: str | None = None) -> str:
    """Classify observed status; a missing status can never mean success."""
    platform = sys.platform if platform is None else platform
    if exit_code is None:
        return "exit_status_unavailable"
    if isinstance(exit_code, bool) or not isinstance(exit_code, int):
        return "exit_status_invalid"
    if exit_code == 0:
        return "success"
    if platform == "win32" and (exit_code & 0xFFFFFFFF) == 0xC000013A:
        return "external_termination"
    if platform != "win32" and exit_code < 0:
        return "external_termination"
    return "nonzero_exit"


def _utc_timestamp() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _validate_timeout(name: str, value: float | None) -> None:
    if value is not None and (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(value)
        or value < 0
    ):
        raise ValueError(f"{name} must be a finite non-negative number")


def _check_worker_state(
    worker: Any, stage: str, errors: list[str]
) -> tuple[bool | None, int | None]:
    """Return (reaped, exit_code); invalid poll values are never treated as running."""
    try:
        value = worker.poll()
    except Exception as exc:
        errors.append(f"{stage}_status_check_error: poll raised {type(exc).__name__}: {exc}")
        value = _INVALID_POLL

    if isinstance(value, int) and not isinstance(value, bool):
        return True, value
    if value is None:
        return False, None
    if value is not _INVALID_POLL:
        errors.append(f"{stage}_status_check_error: poll returned invalid value {value!r}")

    # An invalid/failed poll does not prove the process is running. A zero-time
    # public wait can either confirm completion or raise TimeoutExpired if live.
    try:
        value = worker.wait(timeout=0)
    except subprocess.TimeoutExpired:
        return False, None
    except Exception as exc:
        errors.append(f"{stage}_status_check_error: nonblocking wait raised {type(exc).__name__}: {exc}")
        return None, None
    if isinstance(value, int) and not isinstance(value, bool):
        return True, value
    errors.append(f"{stage}_status_check_error: nonblocking wait returned invalid value {value!r}")
    return None, None


_INVALID_POLL = object()


def _terminate_and_reap(
    worker: Any, grace_seconds: float
) -> tuple[int | None, bool | None, list[str], bool]:
    """Try bounded termination; never call an unbounded wait."""
    errors: list[str] = []
    reaped, code = _check_worker_state(worker, "before_termination", errors)
    if reaped is True:
        return code, True, errors, False
    if reaped is None:
        errors.append("termination_not_requested: worker state could not be established")
        return None, None, errors, False

    termination_requested = False
    try:
        worker.terminate()
        termination_requested = True
    except Exception as exc:
        errors.append(f"termination_error: {type(exc).__name__}: {exc}")

    try:
        code = worker.wait(timeout=grace_seconds)
    except subprocess.TimeoutExpired:
        errors.append("grace_wait_error: grace period expired before worker exit")
        code = None
    except Exception as exc:
        errors.append(f"grace_wait_error: {type(exc).__name__}: {exc}")
        code = None
    if isinstance(code, int) and not isinstance(code, bool):
        return code, True, errors, termination_requested

    state, code = _check_worker_state(worker, "after_grace_wait", errors)
    if state is True:
        return code, True, errors, termination_requested
    if state is None:
        errors.append("kill_not_requested: worker state after grace wait is unknown")
        return None, None, errors, termination_requested

    try:
        worker.kill()
        termination_requested = True
    except Exception as exc:
        errors.append(f"kill_error: {type(exc).__name__}: {exc}")

    try:
        code = worker.wait(timeout=grace_seconds)
    except subprocess.TimeoutExpired:
        errors.append("final_wait_error: bounded wait after kill expired")
        code = None
    except Exception as exc:
        errors.append(f"final_wait_error: {type(exc).__name__}: {exc}")
        code = None
    if isinstance(code, int) and not isinstance(code, bool):
        return code, True, errors, termination_requested

    state, code = _check_worker_state(worker, "final", errors)
    if state is True:
        return code, True, errors, termination_requested
    if state is False:
        errors.append("worker_still_running: termination and kill did not confirm exit")
        return None, False, errors, termination_requested
    errors.append("worker_state_unresolved: final nonblocking status check was inconclusive")
    return None, None, errors, termination_requested


def _controlled_prelaunch_failure(
    *, memory_cap_bytes: int | None,
    platform: str,
    error: str,
    utc_now: Callable[[], str],
    poll_interval_seconds: float,
    elapsed_seconds: float = 0.0,
    worker_exit_status: str = "telemetry_failure",
    timed_out: bool = False,
    memory_cap_status: str = "incomplete",
    exit_code_error: str = "Worker was not launched because required telemetry initialization failed",
) -> ProcessTelemetry:
    now = utc_now()
    return ProcessTelemetry(
        worker_exit_code=None,
        worker_exit_status=worker_exit_status,
        worker_pid=None,
        supervisor_pid=os.getpid(),
        worker_reaped=None,
        worker_cleanup_status="not_started",
        termination_requested=False,
        process_start_utc=None,
        process_end_utc=None,
        measurement_completed_utc=now,
        parent_observed_wall_seconds=max(0.0, elapsed_seconds),
        peak_working_set_bytes=None,
        last_observed_peak_working_set_bytes=None,
        current_working_set_bytes=None,
        peak_working_set_is_lifetime_complete=False,
        final_memory_sample_stage=None,
        memory_measurement_status="unavailable",
        memory_cap_status=memory_cap_status,
        peak_working_set_source=None,
        peak_working_set_error=error,
        telemetry_sampling_errors=[{"stage": "initialization", "at_utc": now, "error": error}],
        worker_exit_code_error=exit_code_error,
        supervisor_exception=None,
        cleanup_errors=[],
        worker_timed_out=timed_out,
        memory_cap_bytes=memory_cap_bytes,
        memory_cap_exceeded=None,
        platform=platform,
        measurement_poll_interval_seconds=float(poll_interval_seconds),
    )


def supervise_process(
    command: Sequence[str],
    *,
    timeout_seconds: float | None = None,
    poll_interval_seconds: float = 0.25,
    memory_cap_bytes: int | None = None,
    termination_grace_seconds: float = 2.0,
    memory_reader: Any | None = None,
    memory_reader_factory: Callable[[], Any] | None = None,
    popen_factory: Callable[..., Any] = subprocess.Popen,
    platform: str | None = None,
    monotonic: Callable[[], float] = time.monotonic,
    sleep: Callable[[float], None] = time.sleep,
    utc_now: Callable[[], str] = _utc_timestamp,
) -> ProcessTelemetry:
    """Run a worker with a total timeout and fail-closed capped telemetry.

    ``timeout_seconds`` is measured from entry into this supervisor, before
    telemetry-reader initialization and process launch. It therefore includes
    initialization, launch, initial sampling, and worker execution. The Windows
    reader retains one process handle through a final post-exit sample.
    """
    if not command or any(not isinstance(part, str) or not part for part in command):
        raise ValueError("command must be a non-empty sequence of non-empty strings")
    _validate_timeout("timeout_seconds", timeout_seconds)
    _validate_timeout("poll_interval_seconds", poll_interval_seconds)
    _validate_timeout("termination_grace_seconds", termination_grace_seconds)
    if poll_interval_seconds == 0:
        raise ValueError("poll_interval_seconds must be greater than zero")
    if memory_cap_bytes is not None and (
        isinstance(memory_cap_bytes, bool)
        or not isinstance(memory_cap_bytes, int)
        or memory_cap_bytes <= 0
    ):
        raise ValueError("memory_cap_bytes must be a positive integer or None")

    platform = sys.platform if platform is None else platform
    execution_start = monotonic()
    deadline = execution_start + timeout_seconds if timeout_seconds is not None else None
    reader_error = None
    if memory_reader is None:
        factory = memory_reader_factory
        if factory is None and platform == "win32":
            factory = WindowsProcessMemoryReader
        if factory is not None:
            try:
                memory_reader = factory()
            except Exception as exc:
                reader_error = f"{type(exc).__name__}: {exc}"
        else:
            reader_error = f"Windows PSAPI working-set telemetry unavailable on platform {platform}"

    # Fail before process creation whenever a configured cap has no telemetry API.
    if memory_cap_bytes is not None and memory_reader is None:
        return _controlled_prelaunch_failure(
            memory_cap_bytes=memory_cap_bytes,
            platform=platform,
            error=reader_error or "Memory telemetry reader is unavailable",
            utc_now=utc_now,
            poll_interval_seconds=poll_interval_seconds,
            elapsed_seconds=monotonic() - execution_start,
        )

    if deadline is not None and monotonic() >= deadline:
        return _controlled_prelaunch_failure(
            memory_cap_bytes=memory_cap_bytes,
            platform=platform,
            error=reader_error or "Timeout expired before worker launch",
            utc_now=utc_now,
            poll_interval_seconds=poll_interval_seconds,
            elapsed_seconds=monotonic() - execution_start,
            worker_exit_status="timeout",
            timed_out=True,
            memory_cap_status=("incomplete" if memory_cap_bytes is not None else "not_configured"),
            exit_code_error="Worker was not launched because the total supervisor timeout expired",
        )

    process_start = None
    process_end = None
    worker_pid = None
    worker_exit_code = None
    worker_exit_error = None
    worker_exit_status = "launch_failure"
    worker_timed_out = False
    session = None
    peak_seen = None
    current_seen = None
    final_sample_succeeded = False
    final_memory_sample_stage = None
    any_sample_succeeded = False
    cap_breached = False
    sampling_errors: list[dict[str, str]] = []
    latest_sampling_error = reader_error
    termination_reason: str | None = None
    supervisor_exception = None
    cleanup_errors: list[str] = []
    worker = None
    if reader_error:
        sampling_errors.append(
            {"stage": "initialization", "at_utc": utc_now(), "error": reader_error}
        )

    def record_sample_error(stage: str, exc: Exception | str) -> None:
        nonlocal latest_sampling_error
        message = exc if isinstance(exc, str) else f"{type(exc).__name__}: {exc}"
        latest_sampling_error = message
        sampling_errors.append({"stage": stage, "at_utc": utc_now(), "error": message})

    def take_sample(stage: str) -> bool:
        nonlocal peak_seen, current_seen, any_sample_succeeded, cap_breached
        if session is None:
            record_sample_error(stage, "Worker process memory handle is unavailable")
            return False
        try:
            values = session.sample()
            observed_peak = values.get("peak_working_set_bytes")
            observed_current = values.get("current_working_set_bytes")
            if (isinstance(observed_peak, bool) or not isinstance(observed_peak, int)
                    or observed_peak < 0):
                raise ProcessTelemetryError("PSAPI returned an invalid peak working-set value")
            if (isinstance(observed_current, bool) or not isinstance(observed_current, int)
                    or observed_current < 0):
                raise ProcessTelemetryError("PSAPI returned an invalid current working-set value")
            peak_seen = max(peak_seen or 0, observed_peak)
            current_seen = observed_current
            any_sample_succeeded = True
            if memory_cap_bytes is not None and peak_seen > memory_cap_bytes:
                cap_breached = True
            return True
        except Exception as exc:
            record_sample_error(stage, exc)
            return False

    worker_reaped: bool | None = None
    termination_requested = False

    def set_cleanup_outcome(reason: str) -> None:
        nonlocal worker_exit_code, worker_exit_status, worker_exit_error
        nonlocal worker_reaped, termination_requested
        code, reaped, errors, requested = _terminate_and_reap(
            worker, termination_grace_seconds
        )
        termination_requested = termination_requested or requested
        worker_reaped = reaped
        cleanup_errors.extend(errors)
        if code is not None:
            worker_exit_code = code
        if reaped is not True and code is None:
            worker_exit_error = "Worker exit code unavailable; exit was not confirmed"
        if reason == "timeout" and reaped is not True:
            worker_exit_status = "timeout_cleanup_unresolved"
        else:
            worker_exit_status = reason

    def observe_normal_exit() -> bool:
        nonlocal worker_exit_code, worker_exit_status, worker_exit_error, worker_reaped
        nonlocal supervisor_exception
        error_count_before = len(cleanup_errors)
        state, code = _check_worker_state(worker, "worker_poll", cleanup_errors)
        if len(cleanup_errors) > error_count_before:
            worker_exit_error = "Worker poll/status checking reported an error"
            if supervisor_exception is None:
                supervisor_exception = cleanup_errors[-1]
        if state is True:
            worker_exit_code = code
            worker_reaped = True
            worker_exit_status = (
                "telemetry_failure"
                if worker_exit_error is not None
                else classify_worker_exit_code(code, platform=platform)
            )
            return True
        if state is None:
            worker_exit_error = "Worker state could not be determined from process polling"
            return False
        return False

    try:
        # Own Popen explicitly. Its context manager calls an unbounded wait on
        # exit, which would defeat bounded cleanup if the OS refuses termination.
        try:
            worker = popen_factory(list(command), shell=False, stdin=subprocess.DEVNULL)
            process_start = utc_now()
            pid_value = getattr(worker, "pid", None)
            if isinstance(pid_value, int) and not isinstance(pid_value, bool):
                worker_pid = pid_value

            if memory_reader is not None:
                try:
                    if worker_pid is None:
                        raise ProcessTelemetryError(
                            "Worker PID unavailable; cannot open its process handle"
                        )
                    session = memory_reader.open_pid(worker_pid)
                except Exception as exc:
                    record_sample_error("initialization", exc)

            if memory_cap_bytes is not None and session is None:
                termination_reason = "telemetry_failure"
            elif session is not None and not take_sample("initial"):
                if memory_cap_bytes is not None:
                    termination_reason = "telemetry_failure"
            elif session is not None and cap_breached:
                termination_reason = "memory_cap_exceeded"

            if termination_reason is not None:
                set_cleanup_outcome(termination_reason)
            else:
                while True:
                    if deadline is not None and monotonic() >= deadline:
                        worker_timed_out = True
                        termination_reason = "timeout"
                        set_cleanup_outcome("timeout")
                        break

                    if observe_normal_exit():
                        break
                    if worker_exit_error is not None:
                        termination_reason = "telemetry_failure"
                        set_cleanup_outcome("telemetry_failure")
                        break

                    sleep_for = poll_interval_seconds
                    if deadline is not None:
                        sleep_for = min(sleep_for, max(0.0, deadline - monotonic()))
                    sleep(sleep_for)
                    if session is not None and not take_sample("periodic"):
                        if memory_cap_bytes is not None:
                            termination_reason = "telemetry_failure"
                            set_cleanup_outcome("telemetry_failure")
                            break
                    if cap_breached:
                        termination_reason = "memory_cap_exceeded"
                        set_cleanup_outcome("memory_cap_exceeded")
                        break
        except Exception as exc:
            supervisor_exception = f"{type(exc).__name__}: {exc}"
            if worker is None:
                worker_exit_status = "launch_failure"
            else:
                worker_exit_status = "telemetry_failure"
                set_cleanup_outcome("telemetry_failure")
    except Exception as exc:
        # Preserve process-launch failure separately from post-launch failures.
        if supervisor_exception is None:
            supervisor_exception = f"{type(exc).__name__}: {exc}"
        worker_exit_status = "launch_failure" if worker is None else "telemetry_failure"

    if worker is not None and worker_reaped is None:
        # A final bounded/nonblocking check recovers a status if the cleanup
        # attempt completed concurrently. It never waits without a timeout.
        state, code = _check_worker_state(worker, "post_cleanup", cleanup_errors)
        if state is True:
            worker_reaped = True
            worker_exit_code = code
            if worker_exit_status == "launch_failure":
                worker_exit_status = classify_worker_exit_code(code, platform=platform)
            elif worker_exit_status == "timeout_cleanup_unresolved":
                # Timeout remains recorded by worker_timed_out; this status
                # reflects that the later cleanup check did confirm reaping.
                worker_exit_status = "timeout"
        elif state is False:
            worker_reaped = False
        else:
            worker_reaped = None

    if worker is not None and worker_reaped is False:
        cleanup_errors.append("worker_lifecycle_unresolved: child remains running after bounded cleanup")
        if worker_exit_code is None:
            worker_exit_error = "Worker remains running; exit code is not available"
        if worker_exit_status == "timeout":
            worker_exit_status = "timeout_cleanup_unresolved"
        elif worker_exit_status == "launch_failure":
            worker_exit_status = "telemetry_failure"
    elif worker is not None and worker_reaped is None:
        cleanup_errors.append("worker_lifecycle_unresolved: child state could not be confirmed")
        if worker_exit_code is None:
            worker_exit_error = "Worker state and exit code could not be confirmed"
        if worker_exit_status == "launch_failure":
            worker_exit_status = "telemetry_failure"

    if worker_reaped is True:
        process_end = utc_now()

    if session is not None:
        final_stage = "final" if worker_reaped is True else "unresolved_final"
        final_memory_sample_stage = final_stage
        final_sample_succeeded = take_sample(final_stage)
        if not final_sample_succeeded and memory_cap_bytes is not None and not cap_breached:
            if termination_reason is None:
                termination_reason = "telemetry_failure"
            worker_exit_status = "telemetry_failure"
        elif final_sample_succeeded and cap_breached and termination_reason != "telemetry_failure":
            worker_exit_status = "memory_cap_exceeded"
        try:
            session.close()
        except Exception as exc:
            record_sample_error("handle_close", exc)
            final_sample_succeeded = False
            if memory_cap_bytes is not None and not cap_breached:
                termination_reason = "telemetry_failure"
                worker_exit_status = "telemetry_failure"

    completed_at = utc_now()
    elapsed = max(0.0, monotonic() - execution_start)
    if final_sample_succeeded and worker_reaped is True:
        measurement_status = "complete"
    elif any_sample_succeeded:
        measurement_status = "partial"
    else:
        measurement_status = "unavailable"

    if memory_cap_bytes is None:
        cap_status = "not_configured"
        cap_exceeded_value = None
    elif cap_breached:
        cap_status = "exceeded"
        cap_exceeded_value = True
    elif sampling_errors or not final_sample_succeeded or worker_reaped is not True:
        cap_status = "incomplete"
        cap_exceeded_value = None
    else:
        cap_status = "enforced"
        cap_exceeded_value = False

    return ProcessTelemetry(
        worker_exit_code=worker_exit_code,
        worker_exit_status=worker_exit_status,
        worker_pid=worker_pid,
        supervisor_pid=os.getpid(),
        worker_reaped=worker_reaped,
        worker_cleanup_status=(
            "not_started" if worker is None else
            "reaped" if worker_reaped is True else
            "running_unresolved" if worker_reaped is False else
            "state_unknown"
        ),
        termination_requested=termination_requested,
        process_start_utc=process_start,
        process_end_utc=process_end,
        measurement_completed_utc=completed_at,
        parent_observed_wall_seconds=elapsed,
        peak_working_set_bytes=peak_seen,
        last_observed_peak_working_set_bytes=peak_seen,
        current_working_set_bytes=current_seen,
        peak_working_set_is_lifetime_complete=(final_sample_succeeded and worker_reaped is True),
        final_memory_sample_stage=final_memory_sample_stage,
        memory_measurement_status=measurement_status,
        memory_cap_status=cap_status,
        peak_working_set_source=(
            "Windows PSAPI GetProcessMemoryInfo(PROCESS_MEMORY_COUNTERS_EX.PeakWorkingSetSize)"
            if any_sample_succeeded else None
        ),
        peak_working_set_error=latest_sampling_error,
        telemetry_sampling_errors=sampling_errors,
        worker_exit_code_error=worker_exit_error,
        supervisor_exception=supervisor_exception,
        cleanup_errors=cleanup_errors,
        worker_timed_out=worker_timed_out,
        memory_cap_bytes=memory_cap_bytes,
        memory_cap_exceeded=cap_exceeded_value,
        platform=platform,
        measurement_poll_interval_seconds=float(poll_interval_seconds),
    )
