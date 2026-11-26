"""Deterministic Windows Job Object & process-tree supervision tests (no K-Prototypes)."""
from __future__ import annotations

import ctypes
from ctypes import wintypes
import os
from pathlib import Path
import sys
import time

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from schememmatch.process_telemetry import (  # noqa: E402
    ProcessTelemetryError,
    WindowsProcessMemoryReader,
    supervise_process,
)

VENV_PYTHON = ROOT / ".venv_kprototypes" / "Scripts" / "python.exe"


def _is_pid_alive_windows(pid: int) -> bool:
    kernel32 = ctypes.WinDLL("kernel32.dll", use_last_error=True)
    PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
    STILL_ACTIVE = 259
    h = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, int(pid))
    if not h:
        return False
    try:
        code = wintypes.DWORD(0)
        if not kernel32.GetExitCodeProcess(h, ctypes.byref(code)):
            return False
        return int(code.value) == STILL_ACTIVE
    finally:
        kernel32.CloseHandle(h)


@pytest.mark.skipif(os.name != "nt", reason="Windows Job Object supervision test")
def test_01_launcher_starts_actual_python_child_and_both_observed():
    cmd = [str(VENV_PYTHON), "-c", "import time; time.sleep(0.4)"]
    tel = supervise_process(
        cmd,
        memory_cap_bytes=512 * 1024 * 1024,
        memory_reader_factory=WindowsProcessMemoryReader,
        poll_interval_seconds=0.05,
    )
    assert tel.worker_exit_status == "success"
    assert tel.worker_exit_code == 0
    assert tel.job_object_enforced is True
    assert tel.process_tree_telemetry_complete is True
    assert tel.memory_cap_status == "enforced"
    assert tel.worker_pid is not None
    assert tel.actual_worker_pid is not None
    assert tel.process_executable_paths is not None
    # Venv launcher spawns the real Python interpreter as a child
    if tel.actual_worker_pid != tel.worker_pid:
        assert tel.descendant_pids is not None
        assert tel.actual_worker_pid in tel.descendant_pids
        assert "python.exe" in tel.process_executable_paths[str(tel.worker_pid)].lower()
        assert "python.exe" in tel.process_executable_paths[str(tel.actual_worker_pid)].lower()


@pytest.mark.skipif(os.name != "nt", reason="Windows Job Object supervision test")
def test_02_and_03_child_allocates_memory_while_launcher_stays_small():
    script = (
        "import time\n"
        "buf = bytearray(48 * 1024 * 1024)\n"
        "for i in range(0, len(buf), 4096):\n"
        "    buf[i] = 1\n"
        "time.sleep(0.35)\n"
    )
    tel = supervise_process(
        [str(VENV_PYTHON), "-c", script],
        memory_cap_bytes=512 * 1024 * 1024,
        memory_reader_factory=WindowsProcessMemoryReader,
        poll_interval_seconds=0.05,
    )
    assert tel.worker_exit_status == "success"
    assert tel.memory_measurement_status == "complete"
    assert tel.peak_working_set_bytes is not None
    assert tel.peak_working_set_bytes >= 40 * 1024 * 1024
    assert tel.job_peak_memory_bytes is not None
    assert tel.job_peak_memory_bytes >= 40 * 1024 * 1024
    assert tel.observed_process_peaks_bytes is not None
    if tel.actual_worker_pid != tel.worker_pid:
        launcher_peak = tel.observed_process_peaks_bytes[str(tel.worker_pid)]
        child_peak = tel.observed_process_peaks_bytes[str(tel.actual_worker_pid)]
        assert launcher_peak < 15 * 1024 * 1024
        assert child_peak >= 40 * 1024 * 1024


@pytest.mark.skipif(os.name != "nt", reason="Windows Job Object supervision test")
def test_04_aggregate_memory_includes_grandchild_descendant():
    child_code = (
        "import time\n"
        "b = bytearray(30 * 1024 * 1024)\n"
        "for i in range(0, len(b), 4096): b[i] = 2\n"
        "time.sleep(0.45)\n"
    )
    parent_code = (
        "import subprocess, sys, time\n"
        "b = bytearray(25 * 1024 * 1024)\n"
        "for i in range(0, len(b), 4096): b[i] = 1\n"
        f"p = subprocess.Popen([sys.executable, '-c', {child_code!r}])\n"
        "p.wait()\n"
    )
    tel = supervise_process(
        [str(VENV_PYTHON), "-c", parent_code],
        memory_cap_bytes=512 * 1024 * 1024,
        memory_reader_factory=WindowsProcessMemoryReader,
        poll_interval_seconds=0.05,
    )
    assert tel.worker_exit_status == "success"
    assert tel.job_total_processes is not None and tel.job_total_processes >= 2
    assert tel.peak_working_set_bytes is not None
    assert tel.peak_working_set_bytes >= 50 * 1024 * 1024


@pytest.mark.skipif(os.name != "nt", reason="Windows Job Object supervision test")
def test_05_delayed_child_created_after_startup_is_monitored():
    child_code = (
        "import time\n"
        "b = bytearray(28 * 1024 * 1024)\n"
        "for i in range(0, len(b), 4096): b[i] = 3\n"
        "time.sleep(0.35)\n"
    )
    parent_code = (
        "import subprocess, sys, time\n"
        "time.sleep(0.25)\n"
        f"p = subprocess.Popen([sys.executable, '-c', {child_code!r}])\n"
        "p.wait()\n"
    )
    tel = supervise_process(
        [str(VENV_PYTHON), "-c", parent_code],
        memory_cap_bytes=512 * 1024 * 1024,
        memory_reader_factory=WindowsProcessMemoryReader,
        poll_interval_seconds=0.05,
    )
    assert tel.worker_exit_status == "success"
    assert tel.peak_working_set_bytes is not None
    assert tel.peak_working_set_bytes >= 25 * 1024 * 1024
    assert tel.observed_process_peaks_bytes is not None
    assert len(tel.observed_process_peaks_bytes) >= 2


@pytest.mark.skipif(os.name != "nt", reason="Windows Job Object supervision test")
def test_06_memory_threshold_breach_triggers_stop_procedure():
    script = (
        "import time\n"
        "buf = bytearray(55 * 1024 * 1024)\n"
        "for i in range(0, len(buf), 4096):\n"
        "    buf[i] = 1\n"
        "time.sleep(5.0)\n"
    )
    tel = supervise_process(
        [str(VENV_PYTHON), "-c", script],
        memory_cap_bytes=25 * 1024 * 1024,
        memory_reader_factory=WindowsProcessMemoryReader,
        poll_interval_seconds=0.05,
    )
    assert tel.worker_exit_status == "memory_cap_exceeded"
    assert tel.memory_cap_status == "exceeded"
    assert tel.memory_cap_exceeded is True
    assert tel.termination_requested is True
    assert tel.termination_reason == "memory_cap_exceeded"
    assert tel.worker_reaped is True
    assert tel.peak_working_set_bytes is not None
    assert tel.peak_working_set_bytes > 25 * 1024 * 1024


@pytest.mark.skipif(os.name != "nt", reason="Windows Job Object supervision test")
def test_07_worker_exit_codes_detected_correctly():
    ok_tel = supervise_process(
        [str(VENV_PYTHON), "-c", "import sys; sys.exit(0)"],
        memory_cap_bytes=256 * 1024 * 1024,
        memory_reader_factory=WindowsProcessMemoryReader,
        poll_interval_seconds=0.05,
    )
    assert ok_tel.worker_exit_status == "success"
    assert ok_tel.worker_exit_code == 0
    assert ok_tel.worker_reaped is True

    err_tel = supervise_process(
        [str(VENV_PYTHON), "-c", "import sys; sys.exit(7)"],
        memory_cap_bytes=256 * 1024 * 1024,
        memory_reader_factory=WindowsProcessMemoryReader,
        poll_interval_seconds=0.05,
    )
    assert err_tel.worker_exit_status == "nonzero_exit"
    assert err_tel.worker_exit_code == 7
    assert err_tel.worker_reaped is True


@pytest.mark.skipif(os.name != "nt", reason="Windows Job Object supervision test")
def test_08_child_and_descendant_termination_and_cleanup_verified(tmp_path: Path):
    pid_file = tmp_path / "grandchild.pid"
    child_code = (
        f"from pathlib import Path; import os, time\n"
        f"Path({str(pid_file)!r}).write_text(str(os.getpid()))\n"
        "time.sleep(30.0)\n"
    )
    parent_code = (
        "import subprocess, sys, time\n"
        f"p = subprocess.Popen([sys.executable, '-c', {child_code!r}])\n"
        "time.sleep(30.0)\n"
    )
    tel = supervise_process(
        [str(VENV_PYTHON), "-c", parent_code],
        timeout_seconds=0.8,
        memory_cap_bytes=256 * 1024 * 1024,
        memory_reader_factory=WindowsProcessMemoryReader,
        poll_interval_seconds=0.05,
    )
    assert tel.worker_timed_out is True
    assert tel.termination_requested is True
    assert tel.worker_reaped is True
    assert tel.job_active_processes == 0
    if pid_file.exists():
        gpid = int(pid_file.read_text().strip())
        # Give OS a brief moment to finalize process object teardown
        time.sleep(0.05)
        assert _is_pid_alive_windows(gpid) is False


def test_09_missing_telemetry_blocks_successful_supervision():
    class _FailingReader:
        def open_pid(self, pid: int):
            raise ProcessTelemetryError("simulated PSAPI access denied")

    tel = supervise_process(
        [sys.executable, "-c", "import time; time.sleep(0.1)"],
        memory_cap_bytes=256 * 1024 * 1024,
        memory_reader=_FailingReader(),
        poll_interval_seconds=0.05,
    )
    assert tel.memory_cap_status == "incomplete"
    assert tel.memory_measurement_status != "complete"
    assert tel.peak_working_set_is_lifetime_complete is False
    assert tel.worker_exit_status == "telemetry_failure"


def test_10_process_creation_and_windows_api_failures_handled_safely():
    # Launch failure (non-existent executable)
    launch_tel = supervise_process(
        [r"Z:\nonexistent_dir_schememmatch\missing_python.exe", "-c", "pass"],
        memory_cap_bytes=256 * 1024 * 1024,
        memory_reader_factory=WindowsProcessMemoryReader,
        poll_interval_seconds=0.05,
    )
    assert launch_tel.worker_exit_status == "launch_failure"
    assert launch_tel.worker_cleanup_status == "not_started"
    assert launch_tel.memory_cap_status == "incomplete"

    # Job Object creation API failure
    def _failing_job_factory(**_kwargs):
        raise ProcessTelemetryError("CreateJobObjectW failed (WinError 5)")

    api_tel = supervise_process(
        [sys.executable, "-c", "pass"],
        memory_cap_bytes=256 * 1024 * 1024,
        memory_reader_factory=WindowsProcessMemoryReader,
        job_object_factory=_failing_job_factory,
        poll_interval_seconds=0.05,
    )
    assert api_tel.worker_exit_status == "telemetry_failure"
    assert api_tel.worker_pid is None
    assert api_tel.memory_cap_status == "incomplete"
