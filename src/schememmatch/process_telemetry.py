"""Process supervision with fail-closed Windows working-set telemetry.

This module does not import SchemeMatch datasets or estimators. It is for
future, separately authorized worker processes only.
"""
from __future__ import annotations

import ctypes
from ctypes import wintypes
from dataclasses import asdict, dataclass
import math
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from typing import Any, Callable, Mapping, Sequence


class ProcessTelemetryError(RuntimeError):
    """A requested process telemetry measurement could not be obtained."""


class PERFORMANCE_INFORMATION(ctypes.Structure):
    """Windows psapi.GetPerformanceInfo counters (counts are in pages)."""

    _fields_ = [
        ("cb", wintypes.DWORD), ("CommitTotal", ctypes.c_size_t),
        ("CommitLimit", ctypes.c_size_t), ("CommitPeak", ctypes.c_size_t),
        ("PhysicalTotal", ctypes.c_size_t), ("PhysicalAvailable", ctypes.c_size_t),
        ("SystemCache", ctypes.c_size_t), ("KernelTotal", ctypes.c_size_t),
        ("KernelPaged", ctypes.c_size_t), ("KernelNonpaged", ctypes.c_size_t),
        ("PageSize", ctypes.c_size_t),
        ("HandleCount", wintypes.DWORD), ("ProcessCount", wintypes.DWORD),
        ("ThreadCount", wintypes.DWORD),
    ]


class SYSTEM_MEMORYSTATUSEX(ctypes.Structure):
    _fields_ = [
        ("dwLength", wintypes.DWORD), ("dwMemoryLoad", wintypes.DWORD),
        ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
        ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
        ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
        ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
    ]


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


class WindowsSystemMemoryReader:
    """Read system-wide physical and commit telemetry using Windows APIs.

    GlobalMemoryStatusEx supplies physical totals/availability/load. PSAPI
    GetPerformanceInfo supplies system commit counts in pages; PageSize
    converts them to bytes. The returned values are system-wide, not worker
    working-set measurements.
    """

    def __init__(self, *, global_status: Callable[..., Any] | None = None,
                 performance_info: Callable[..., Any] | None = None,
                 last_error: Callable[[], int] | None = None,
                 clock: Callable[[], str] = _utc_now) -> None:
        self._clock = clock
        self._last_error = last_error or (lambda: ctypes.get_last_error())
        if global_status is not None and performance_info is not None:
            self._global_status = global_status
            self._performance_info = performance_info
            return
        if global_status is not None or performance_info is not None:
            raise ValueError("Inject both Windows system-memory API functions or neither")
        if os.name != "nt":
            raise ProcessTelemetryError("Windows system-memory telemetry is unavailable on this platform")
        kernel32 = ctypes.WinDLL("kernel32.dll", use_last_error=True)
        psapi = ctypes.WinDLL("Psapi.dll", use_last_error=True)
        kernel32.GlobalMemoryStatusEx.argtypes = [ctypes.POINTER(SYSTEM_MEMORYSTATUSEX)]
        kernel32.GlobalMemoryStatusEx.restype = wintypes.BOOL
        psapi.GetPerformanceInfo.argtypes = [ctypes.POINTER(PERFORMANCE_INFORMATION), wintypes.DWORD]
        psapi.GetPerformanceInfo.restype = wintypes.BOOL
        self._global_status = kernel32.GlobalMemoryStatusEx
        self._performance_info = psapi.GetPerformanceInfo

    def read(self) -> dict[str, Any]:
        stamp = self._clock()
        # Pair the audit timestamp with a monotonic instant so live freshness
        # checks do not depend on later wall-clock adjustments.
        observed_monotonic = time.monotonic()
        result: dict[str, Any] = {
            "scope": "system", "timestamp_utc": stamp,
            "observed_monotonic": observed_monotonic,
            "measurement_status": "failed",
            "total_physical_bytes": None, "available_physical_bytes": None,
            "physical_memory_load_percent": None, "system_commit_bytes": None,
            "system_commit_limit_bytes": None, "system_commit_utilization": None,
            "measurement_error": None,
        }
        try:
            physical = SYSTEM_MEMORYSTATUSEX()
            physical.dwLength = ctypes.sizeof(physical)
            if not self._global_status(ctypes.byref(physical)):
                raise ProcessTelemetryError(f"GlobalMemoryStatusEx failed (WinError {self._last_error()})")
            perf = PERFORMANCE_INFORMATION()
            perf.cb = ctypes.sizeof(perf)
            if not self._performance_info(ctypes.byref(perf), perf.cb):
                raise ProcessTelemetryError(f"GetPerformanceInfo failed (WinError {self._last_error()})")
            page_size = int(perf.PageSize)
            total, available = int(physical.ullTotalPhys), int(physical.ullAvailPhys)
            commit_pages, limit_pages = int(perf.CommitTotal), int(perf.CommitLimit)
            load = int(physical.dwMemoryLoad)
            if (total <= 0 or available < 0 or available > total or not 0 <= load <= 100
                    or page_size <= 0 or commit_pages < 0 or limit_pages <= 0
                    or commit_pages > limit_pages):
                raise ProcessTelemetryError("Windows returned invalid or inconsistent system-memory counters")
            commit, limit = commit_pages * page_size, limit_pages * page_size
            result.update({
                "measurement_status": "complete", "total_physical_bytes": total,
                "available_physical_bytes": available, "physical_memory_load_percent": load,
                "system_commit_bytes": commit, "system_commit_limit_bytes": limit,
                "system_commit_utilization": commit / limit,
            })
        except Exception as exc:
            result["measurement_error"] = f"{type(exc).__name__}: {exc}"
        return result


def evaluate_system_memory_reading(reading: Mapping[str, Any], *,
                                   min_available_fraction: float,
                                   max_commit_utilization: float,
                                   max_age_seconds: float = 5.0,
                                   now_utc: datetime | None = None) -> dict[str, Any]:
    """Validate one fresh system reading against caller-selected policy limits."""
    status = {"scope": "system", "timestamp_utc": None,
              "measurement_status": "invalid", "resource_status": "unavailable",
              "available_fraction": None, "commit_utilization": None,
              "reason": None}
    try:
        if not isinstance(reading, Mapping):
            raise ValueError("system telemetry must be a mapping")
        stamp = reading.get("timestamp_utc")
        status["timestamp_utc"] = stamp
        if type(stamp) is not str:
            raise ValueError("timestamp_utc must be an ISO-8601 UTC string")
        parsed = datetime.fromisoformat(stamp[:-1] + "+00:00" if stamp.endswith("Z") else stamp)
        if parsed.tzinfo is None or parsed.utcoffset() != timezone.utc.utcoffset(parsed):
            raise ValueError("timestamp_utc must specify UTC")
        now = now_utc or datetime.now(timezone.utc)
        if now.tzinfo is None or now.utcoffset() != timezone.utc.utcoffset(now):
            raise ValueError("now_utc must be timezone-aware UTC")
        if isinstance(max_age_seconds, bool) or not isinstance(max_age_seconds, (int, float)) or not math.isfinite(max_age_seconds) or max_age_seconds < 0:
            raise ValueError("max_age_seconds must be a finite non-negative number")
        age = (now - parsed).total_seconds()
        if age < 0:
            raise ValueError("system telemetry timestamp is future-dated")
        if age > max_age_seconds:
            raise ValueError("system telemetry reading is stale")
        if reading.get("scope") != "system" or reading.get("measurement_status") != "complete":
            raise ValueError("complete system-scoped telemetry is required")
        total = reading.get("total_physical_bytes")
        available = reading.get("available_physical_bytes")
        load = reading.get("physical_memory_load_percent")
        commit = reading.get("system_commit_bytes")
        limit = reading.get("system_commit_limit_bytes")
        utilization = reading.get("system_commit_utilization")
        ints = (total, available, load, commit, limit)
        if any(type(v) is not int for v in ints) or total <= 0 or not 0 <= available <= total:
            raise ValueError("physical or commit byte counters have invalid types or ranges")
        if not 0 <= load <= 100 or limit <= 0 or not 0 <= commit <= limit:
            raise ValueError("memory load or commit counters are outside valid ranges")
        if isinstance(utilization, bool) or not isinstance(utilization, (int, float)):
            raise ValueError("commit utilization is missing or invalid")
        if not math.isclose(float(utilization), commit / limit, rel_tol=1e-9, abs_tol=1e-12):
            raise ValueError("commit utilization does not match commit usage and limit")
        for name, value in (("minimum available fraction", min_available_fraction),
                            ("maximum commit utilization", max_commit_utilization)):
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not 0 <= value <= 1:
                raise ValueError(f"{name} must be a finite fraction in [0, 1]")
        status.update(measurement_status="complete", available_fraction=available / total,
                      commit_utilization=float(utilization))
        if available / total < min_available_fraction:
            status.update(resource_status="pressure", reason="available physical memory below configured minimum")
        elif float(utilization) > max_commit_utilization:
            status.update(resource_status="pressure", reason="system commit utilization above configured maximum")
        else:
            status.update(resource_status="within_thresholds")
    except Exception as exc:
        status["reason"] = f"{type(exc).__name__}: {exc}"
    return status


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
            self._is_native_windows_api = False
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
        self._is_native_windows_api = True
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


class IO_COUNTERS(ctypes.Structure):
    _fields_ = [
        ("ReadOperationCount", ctypes.c_ulonglong),
        ("WriteOperationCount", ctypes.c_ulonglong),
        ("OtherOperationCount", ctypes.c_ulonglong),
        ("ReadTransferCount", ctypes.c_ulonglong),
        ("WriteTransferCount", ctypes.c_ulonglong),
        ("OtherTransferCount", ctypes.c_ulonglong),
    ]


class JOBOBJECT_BASIC_LIMIT_INFORMATION(ctypes.Structure):
    _fields_ = [
        ("PerProcessUserTimeLimit", ctypes.c_longlong),
        ("PerJobUserTimeLimit", ctypes.c_longlong),
        ("LimitFlags", wintypes.DWORD),
        ("MinimumWorkingSetSize", ctypes.c_size_t),
        ("MaximumWorkingSetSize", ctypes.c_size_t),
        ("ActiveProcessLimit", wintypes.DWORD),
        ("Affinity", ctypes.c_size_t),
        ("PriorityClass", wintypes.DWORD),
        ("SchedulingClass", wintypes.DWORD),
    ]


class JOBOBJECT_EXTENDED_LIMIT_INFORMATION(ctypes.Structure):
    _fields_ = [
        ("BasicLimitInformation", JOBOBJECT_BASIC_LIMIT_INFORMATION),
        ("IoInfo", IO_COUNTERS),
        ("ProcessMemoryLimit", ctypes.c_size_t),
        ("JobMemoryLimit", ctypes.c_size_t),
        ("PeakProcessMemoryUsed", ctypes.c_size_t),
        ("PeakJobMemoryUsed", ctypes.c_size_t),
    ]


class JOBOBJECT_BASIC_ACCOUNTING_INFORMATION(ctypes.Structure):
    _fields_ = [
        ("TotalUserTime", ctypes.c_longlong),
        ("TotalKernelTime", ctypes.c_longlong),
        ("ThisPeriodTotalUserTime", ctypes.c_longlong),
        ("ThisPeriodTotalKernelTime", ctypes.c_longlong),
        ("TotalPageFaultCount", wintypes.DWORD),
        ("TotalProcesses", wintypes.DWORD),
        ("ActiveProcesses", wintypes.DWORD),
        ("TotalTerminatedProcesses", wintypes.DWORD),
    ]


class PROCESSENTRY32W(ctypes.Structure):
    _fields_ = [
        ("dwSize", wintypes.DWORD),
        ("cntUsage", wintypes.DWORD),
        ("th32ProcessID", wintypes.DWORD),
        ("th32DefaultHeapID", ctypes.c_size_t),
        ("th32ModuleID", wintypes.DWORD),
        ("cntThreads", wintypes.DWORD),
        ("th32ParentProcessID", wintypes.DWORD),
        ("pcPriClassBase", wintypes.LONG),
        ("dwFlags", wintypes.DWORD),
        ("szExeFile", wintypes.WCHAR * 260),
    ]


def _make_job_pid_list_type(capacity: int):
    class _JOBOBJECT_BASIC_PROCESS_ID_LIST(ctypes.Structure):
        _fields_ = [
            ("NumberOfAssignedProcesses", wintypes.DWORD),
            ("NumberOfProcessIdsInList", wintypes.DWORD),
            ("ProcessIdList", ctypes.c_size_t * capacity),
        ]

    return _JOBOBJECT_BASIC_PROCESS_ID_LIST


class WindowsJobObject:
    """Windows Job Object wrapper for process-tree containment, memory backstop, and telemetry."""

    JOB_OBJECT_BASIC_ACCOUNTING_INFORMATION = 1
    JOB_OBJECT_BASIC_PROCESS_ID_LIST = 3
    JOB_OBJECT_EXTENDED_LIMIT_INFORMATION = 9

    JOB_OBJECT_LIMIT_JOB_MEMORY = 0x00000200
    JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x00002000

    TH32CS_SNAPPROCESS = 0x00000002
    PROCESS_SET_QUOTA = 0x0100
    PROCESS_TERMINATE = 0x0001
    PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
    ERROR_MORE_DATA = 234

    def __init__(self, *, job_memory_limit_bytes: int | None = None) -> None:
        if os.name != "nt":
            raise ProcessTelemetryError("Windows Job Objects are unavailable on this platform")
        kernel32 = ctypes.WinDLL("kernel32.dll", use_last_error=True)
        kernel32.CreateJobObjectW.argtypes = [wintypes.LPVOID, wintypes.LPCWSTR]
        kernel32.CreateJobObjectW.restype = wintypes.HANDLE
        kernel32.SetInformationJobObject.argtypes = [
            wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID, wintypes.DWORD,
        ]
        kernel32.SetInformationJobObject.restype = wintypes.BOOL
        kernel32.QueryInformationJobObject.argtypes = [
            wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID, wintypes.DWORD,
            ctypes.POINTER(wintypes.DWORD),
        ]
        kernel32.QueryInformationJobObject.restype = wintypes.BOOL
        kernel32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
        kernel32.AssignProcessToJobObject.restype = wintypes.BOOL
        kernel32.TerminateJobObject.argtypes = [wintypes.HANDLE, wintypes.UINT]
        kernel32.TerminateJobObject.restype = wintypes.BOOL
        kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        kernel32.OpenProcess.restype = wintypes.HANDLE
        kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
        kernel32.CloseHandle.restype = wintypes.BOOL
        kernel32.QueryFullProcessImageNameW.argtypes = [
            wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD),
        ]
        kernel32.QueryFullProcessImageNameW.restype = wintypes.BOOL
        kernel32.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
        kernel32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
        kernel32.Process32FirstW.argtypes = [wintypes.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
        kernel32.Process32FirstW.restype = wintypes.BOOL
        kernel32.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
        kernel32.Process32NextW.restype = wintypes.BOOL
        self._k32 = kernel32
        self._closed = False

        handle = kernel32.CreateJobObjectW(None, None)
        if not handle:
            raise ProcessTelemetryError(f"CreateJobObjectW failed (WinError {ctypes.get_last_error()})")
        self._handle = handle

        try:
            ext = JOBOBJECT_EXTENDED_LIMIT_INFORMATION()
            flags = self.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
            if job_memory_limit_bytes is not None:
                flags |= self.JOB_OBJECT_LIMIT_JOB_MEMORY
                ext.JobMemoryLimit = int(job_memory_limit_bytes)
            ext.BasicLimitInformation.LimitFlags = flags
            if not kernel32.SetInformationJobObject(
                self._handle,
                self.JOB_OBJECT_EXTENDED_LIMIT_INFORMATION,
                ctypes.byref(ext),
                ctypes.sizeof(ext),
            ):
                raise ProcessTelemetryError(
                    f"SetInformationJobObject failed (WinError {ctypes.get_last_error()})"
                )
        except Exception:
            self.close()
            raise

    def assign_process_handle(self, process_handle: int) -> None:
        if self._closed:
            raise ProcessTelemetryError("Windows Job Object is already closed")
        if not self._k32.AssignProcessToJobObject(self._handle, wintypes.HANDLE(int(process_handle))):
            raise ProcessTelemetryError(
                f"AssignProcessToJobObject failed (WinError {ctypes.get_last_error()})"
            )

    def assign_pid(self, pid: int) -> None:
        h = self._k32.OpenProcess(
            self.PROCESS_SET_QUOTA | self.PROCESS_TERMINATE, False, int(pid)
        )
        if not h:
            raise ProcessTelemetryError(f"OpenProcess for job assignment failed on PID {pid} (WinError {ctypes.get_last_error()})")
        try:
            self.assign_process_handle(int(h))
        finally:
            self._k32.CloseHandle(h)

    def assign_existing_descendants(self, root_pid: int) -> list[int]:
        """Assign any descendants of root_pid created before initial job assignment."""
        snap = self._k32.CreateToolhelp32Snapshot(self.TH32CS_SNAPPROCESS, 0)
        if not snap or int(snap) == -1:
            return []
        children_by_parent: dict[int, list[int]] = {}
        try:
            entry = PROCESSENTRY32W()
            entry.dwSize = ctypes.sizeof(PROCESSENTRY32W)
            ok = self._k32.Process32FirstW(snap, ctypes.byref(entry))
            while ok:
                ppid = int(entry.th32ParentProcessID)
                cpid = int(entry.th32ProcessID)
                children_by_parent.setdefault(ppid, []).append(cpid)
                ok = self._k32.Process32NextW(snap, ctypes.byref(entry))
        finally:
            self._k32.CloseHandle(snap)

        assigned: list[int] = []
        queue = list(children_by_parent.get(root_pid, []))
        seen: set[int] = {root_pid}
        existing_in_job = set(self.list_pids())
        while queue:
            pid = queue.pop(0)
            if pid in seen:
                continue
            seen.add(pid)
            queue.extend(children_by_parent.get(pid, []))
            if pid not in existing_in_job:
                try:
                    self.assign_pid(pid)
                    assigned.append(pid)
                except Exception:
                    pass
        return assigned

    def list_pids(self) -> list[int]:
        if self._closed:
            raise ProcessTelemetryError("Windows Job Object is already closed")
        capacity = 64
        while True:
            struct_cls = _make_job_pid_list_type(capacity)
            buf = struct_cls()
            ret_len = wintypes.DWORD(0)
            ok = self._k32.QueryInformationJobObject(
                self._handle,
                self.JOB_OBJECT_BASIC_PROCESS_ID_LIST,
                ctypes.byref(buf),
                ctypes.sizeof(buf),
                ctypes.byref(ret_len),
            )
            err = ctypes.get_last_error()
            if ok:
                count = int(buf.NumberOfProcessIdsInList)
                return [int(buf.ProcessIdList[i]) for i in range(count)]
            if err == self.ERROR_MORE_DATA and buf.NumberOfAssignedProcesses > capacity:
                capacity = int(buf.NumberOfAssignedProcesses) + 16
                continue
            raise ProcessTelemetryError(
                f"QueryInformationJobObject(ProcessIdList) failed (WinError {err})"
            )

    def query_memory_and_accounting(self) -> dict[str, int]:
        if self._closed:
            raise ProcessTelemetryError("Windows Job Object is already closed")
        ext = JOBOBJECT_EXTENDED_LIMIT_INFORMATION()
        ret_len = wintypes.DWORD(0)
        if not self._k32.QueryInformationJobObject(
            self._handle,
            self.JOB_OBJECT_EXTENDED_LIMIT_INFORMATION,
            ctypes.byref(ext),
            ctypes.sizeof(ext),
            ctypes.byref(ret_len),
        ):
            raise ProcessTelemetryError(
                f"QueryInformationJobObject(ExtendedLimit) failed (WinError {ctypes.get_last_error()})"
            )
        acct = JOBOBJECT_BASIC_ACCOUNTING_INFORMATION()
        if not self._k32.QueryInformationJobObject(
            self._handle,
            self.JOB_OBJECT_BASIC_ACCOUNTING_INFORMATION,
            ctypes.byref(acct),
            ctypes.sizeof(acct),
            ctypes.byref(ret_len),
        ):
            raise ProcessTelemetryError(
                f"QueryInformationJobObject(BasicAccounting) failed (WinError {ctypes.get_last_error()})"
            )
        return {
            "job_peak_memory_bytes": int(ext.PeakJobMemoryUsed),
            "job_peak_process_memory_bytes": int(ext.PeakProcessMemoryUsed),
            "job_total_processes": int(acct.TotalProcesses),
            "job_active_processes": int(acct.ActiveProcesses),
            "job_terminated_processes": int(acct.TotalTerminatedProcesses),
        }

    def query_executable_path(self, pid: int) -> str | None:
        h = self._k32.OpenProcess(self.PROCESS_QUERY_LIMITED_INFORMATION, False, int(pid))
        if not h:
            return None
        try:
            buf = ctypes.create_unicode_buffer(1024)
            size = wintypes.DWORD(1024)
            if self._k32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
                return str(buf.value)
            return None
        finally:
            self._k32.CloseHandle(h)

    def terminate(self, exit_code: int = 1) -> None:
        if self._closed:
            return
        if not self._k32.TerminateJobObject(self._handle, int(exit_code)):
            raise ProcessTelemetryError(
                f"TerminateJobObject failed (WinError {ctypes.get_last_error()})"
            )

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        if not self._k32.CloseHandle(self._handle):
            raise ProcessTelemetryError(
                f"CloseHandle(JobObject) failed (WinError {ctypes.get_last_error()})"
            )


class WindowsProcessTreeSession:
    """Retains Job Object and per-PID PSAPI handles across the worker process tree."""

    def __init__(
        self,
        launcher_pid: int,
        job: WindowsJobObject,
        memory_reader: WindowsProcessMemoryReader,
    ) -> None:
        self.launcher_pid = launcher_pid
        self.job = job
        self.memory_reader = memory_reader
        self.sessions: dict[int, WindowsProcessMemorySession] = {}
        self.executable_paths: dict[int, str] = {}
        self.process_peaks: dict[int, int] = {}
        self.process_order: list[int] = []

    def sample(self) -> dict[str, Any]:
        live_pids = self.job.list_pids()
        acct = self.job.query_memory_and_accounting()
        live_set = set(live_pids)
        current_ws_total = 0
        missing_pid_errors: list[str] = []

        for pid in live_pids:
            if pid not in self.sessions:
                try:
                    self.sessions[pid] = self.memory_reader.open_pid(pid)
                    self.process_order.append(pid)
                except Exception as exc:
                    missing_pid_errors.append(f"PID {pid} open_pid failed: {exc}")
                    continue
                exe = self.job.query_executable_path(pid)
                if exe:
                    self.executable_paths[pid] = exe

        # Sample all retained sessions (live ones contribute to current_ws_total;
        # exited ones still retain their cumulative PeakWorkingSetSize).
        for pid, sess in self.sessions.items():
            try:
                vals = sess.sample()
                self.process_peaks[pid] = max(
                    self.process_peaks.get(pid, 0),
                    int(vals["peak_working_set_bytes"]),
                )
                if pid in live_set:
                    current_ws_total += int(vals["current_working_set_bytes"])
            except Exception as exc:
                missing_pid_errors.append(f"PID {pid} sample failed: {exc}")

        if missing_pid_errors:
            raise ProcessTelemetryError("; ".join(missing_pid_errors))
        if not self.sessions:
            raise ProcessTelemetryError("No processes were observed in the Windows Job Object")

        unobserved_short_lived = max(0, int(acct["job_total_processes"]) - len(self.sessions))
        tree_peak_ws = sum(self.process_peaks.values())
        return {
            "current_working_set_bytes": int(current_ws_total),
            "peak_working_set_bytes": int(tree_peak_ws),
            "job_peak_memory_bytes": acct["job_peak_memory_bytes"],
            "job_total_processes": acct["job_total_processes"],
            "job_active_processes": acct["job_active_processes"],
            "unobserved_short_lived_process_count": unobserved_short_lived,
            "observed_pids": list(self.process_order),
        }

    def close(self) -> None:
        errors: list[str] = []
        for pid, sess in list(self.sessions.items()):
            try:
                sess.close()
            except Exception as exc:
                errors.append(f"PID {pid} close failed: {exc}")
        try:
            self.job.close()
        except Exception as exc:
            errors.append(f"JobObject close failed: {exc}")
        if errors:
            raise ProcessTelemetryError("; ".join(errors))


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
    system_memory_status: str = "not_configured"
    system_memory_samples: list[dict[str, Any]] | None = None
    system_memory_termination_reason: str | None = None
    system_memory_error: str | None = None
    system_memory_warning: bool = False
    system_memory_preflight_status: str = "not_configured"
    system_memory_preflight_reason: str | None = None
    actual_worker_pid: int | None = None
    descendant_pids: list[int] | None = None
    process_executable_paths: dict[str, str] | None = None
    observed_process_peaks_bytes: dict[str, int] | None = None
    job_object_enforced: bool = False
    job_peak_memory_bytes: int | None = None
    job_total_processes: int | None = None
    job_active_processes: int | None = None
    process_tree_telemetry_complete: bool | None = None
    unobserved_short_lived_process_count: int | None = None
    termination_reason: str | None = None
    last_tree_sample_utc: str | None = None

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


def utc_datetime(timestamp: str) -> datetime:
    return datetime.fromisoformat(timestamp[:-1] + "+00:00" if timestamp.endswith("Z") else timestamp)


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
    system_memory_reader: Any | None = None,
    system_memory_reader_factory: Callable[[], Any] | None = None,
    min_available_fraction: float = 0.20,
    commit_warning_fraction: float = 0.85,
    commit_hard_stop_fraction: float = 0.90,
    system_memory_max_age_seconds: float = 5.0,
    inherit_stdin: bool = False,
    job_object_factory: Callable[..., Any] | None = None,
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
    if type(inherit_stdin) is not bool:
        raise ValueError("inherit_stdin must be a bool")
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
    system_samples: list[dict[str, Any]] = []
    system_status = "not_configured"
    system_reason = None
    system_error = None
    system_warning = False
    system_preflight_status = "not_configured"
    system_preflight_reason = None
    system_policy = system_memory_reader is not None or system_memory_reader_factory is not None
    if system_memory_reader is None and system_memory_reader_factory is not None:
        try:
            system_memory_reader = system_memory_reader_factory()
        except Exception as exc:
            system_error = f"{type(exc).__name__}: {exc}"
    if system_policy:
        if system_memory_reader is None:
            system_preflight_status = "unavailable"
            system_preflight_reason = "preflight_system_memory_telemetry_unavailable"
        else:
            preflight_started = monotonic()
            try:
                reading = system_memory_reader.read()
                read_completed = monotonic()
                observed_monotonic = reading.get("observed_monotonic") if isinstance(reading, Mapping) else None
                if (isinstance(observed_monotonic, bool)
                        or not isinstance(observed_monotonic, (int, float))
                        or not math.isfinite(observed_monotonic)):
                    raise ProcessTelemetryError("system telemetry lacks a valid monotonic observation instant")
                timestamp = reading.get("timestamp_utc") if isinstance(reading, Mapping) else None
                evaluated = evaluate_system_memory_reading(
                    reading, min_available_fraction=min_available_fraction,
                    max_commit_utilization=commit_hard_stop_fraction,
                    max_age_seconds=system_memory_max_age_seconds,
                    now_utc=utc_datetime(timestamp) if type(timestamp) is str else None,
                )
                age = read_completed - observed_monotonic
                read_duration = read_completed - preflight_started
                item = {**dict(reading), "stage": "preflight",
                        "monotonic_read_duration_seconds": read_duration,
                        "monotonic_observation_age_seconds": age,
                        "freshness_status": "fresh" if 0 <= age <= system_memory_max_age_seconds else "stale",
                        "evaluation": evaluated}
                system_samples.append(item)
                if item["freshness_status"] != "fresh":
                    evaluated = {**evaluated, "resource_status": "unavailable", "measurement_status": "invalid",
                                 "reason": ("monotonic observation is future-dated" if age < 0
                                            else "stale system telemetry: monotonic freshness interval exceeded")}
                    item["evaluation"] = evaluated
                if evaluated["measurement_status"] != "complete":
                    system_preflight_status = "invalid"
                    system_preflight_reason = "preflight_system_memory_telemetry_stale" if "stale" in str(evaluated["reason"]) else "preflight_system_memory_telemetry_invalid"
                else:
                    system_warning = evaluated["commit_utilization"] >= commit_warning_fraction
                if evaluated["measurement_status"] == "complete" and evaluated["available_fraction"] < min_available_fraction:
                    system_preflight_status = "pressure"
                    system_preflight_reason = "preflight_physical_memory_pressure"
                elif evaluated["measurement_status"] == "complete" and evaluated["commit_utilization"] >= commit_hard_stop_fraction:
                    system_preflight_status = "pressure"
                    system_preflight_reason = "preflight_system_commit_pressure"
                elif evaluated["measurement_status"] == "complete":
                    system_preflight_status = "passed"
                    system_status = "within_thresholds"
            except Exception as exc:
                system_error = f"{type(exc).__name__}: {exc}"
                system_preflight_status = "unavailable"
                system_preflight_reason = "preflight_system_memory_telemetry_unavailable"
                system_samples.append({"stage": "preflight", "timestamp_utc": utc_now(),
                                       "measurement_status": "failed", "measurement_error": system_error})
        if system_preflight_status != "passed":
            return _controlled_prelaunch_failure(
                memory_cap_bytes=memory_cap_bytes, platform=platform,
                error=system_error or system_preflight_reason or "system memory preflight refused",
                utc_now=utc_now, poll_interval_seconds=poll_interval_seconds,
                elapsed_seconds=max(0.0, monotonic() - execution_start),
                worker_exit_status=system_preflight_reason or "preflight_system_memory_telemetry_invalid",
                memory_cap_status="incomplete" if memory_cap_bytes is not None else "not_configured",
            ).__class__(**{
                **_controlled_prelaunch_failure(
                    memory_cap_bytes=memory_cap_bytes, platform=platform,
                    error=system_error or system_preflight_reason or "system memory preflight refused",
                    utc_now=utc_now, poll_interval_seconds=poll_interval_seconds,
                    elapsed_seconds=max(0.0, monotonic() - execution_start),
                    worker_exit_status=system_preflight_reason or "preflight_system_memory_telemetry_invalid",
                    memory_cap_status="incomplete" if memory_cap_bytes is not None else "not_configured",
                ).__dict__,
                "system_memory_status": "incomplete" if system_preflight_status in {"invalid", "unavailable"} else "pressure",
                "system_memory_samples": system_samples,
                "system_memory_termination_reason": system_preflight_reason,
                "system_memory_error": system_error,
                "system_memory_warning": system_warning,
                "system_memory_preflight_status": system_preflight_status,
                "system_memory_preflight_reason": system_preflight_reason,
            })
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
    job_obj = None
    use_job_object = (
        platform == "win32"
        and popen_factory is subprocess.Popen
        and getattr(memory_reader, "_is_native_windows_api", False) is True
    ) or (job_object_factory is not None)
    peak_seen = None
    current_seen = None
    job_peak_seen = None
    job_total_procs = None
    job_active_procs = None
    unobserved_short_lived_seen = None
    last_tree_sample_utc = None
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
        nonlocal job_peak_seen, job_total_procs, job_active_procs, unobserved_short_lived_seen, last_tree_sample_utc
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
            if "job_peak_memory_bytes" in values:
                job_peak_seen = max(job_peak_seen or 0, int(values["job_peak_memory_bytes"]))
                job_total_procs = int(values["job_total_processes"])
                job_active_procs = int(values["job_active_processes"])
                unobserved_short_lived_seen = int(values.get("unobserved_short_lived_process_count", 0))
                last_tree_sample_utc = utc_now()
            any_sample_succeeded = True
            if memory_cap_bytes is not None and peak_seen > memory_cap_bytes:
                cap_breached = True
            return True
        except Exception as exc:
            record_sample_error(stage, exc)
            return False

    last_system_sample_monotonic: float | None = None

    def take_system_sample(stage: str) -> str:
        nonlocal last_system_sample_monotonic, system_status, system_reason
        nonlocal system_error, system_warning
        started = monotonic()
        try:
            reading = system_memory_reader.read()
            completed = monotonic()
            stamp = reading.get("timestamp_utc") if isinstance(reading, Mapping) else None
            observed_monotonic = reading.get("observed_monotonic") if isinstance(reading, Mapping) else None
            if (isinstance(observed_monotonic, bool)
                    or not isinstance(observed_monotonic, (int, float))
                    or not math.isfinite(observed_monotonic)):
                raise ProcessTelemetryError("system telemetry lacks a valid monotonic observation instant")
            # Validate timestamp syntax/UTC through the evaluator, but calculate
            # live age exclusively from the reader's paired monotonic instant.
            timestamp_now = utc_datetime(stamp) if type(stamp) is str else None
            evaluated = evaluate_system_memory_reading(
                reading, min_available_fraction=min_available_fraction,
                max_commit_utilization=commit_hard_stop_fraction,
                max_age_seconds=system_memory_max_age_seconds,
                now_utc=timestamp_now,
            )
            age = completed - observed_monotonic
            read_duration = completed - started
            freshness = "fresh" if 0 <= age <= system_memory_max_age_seconds else "stale"
            record = {**dict(reading), "stage": stage,
                      "monotonic_read_duration_seconds": read_duration,
                      "monotonic_observation_age_seconds": age,
                      "freshness_status": freshness, "evaluation": evaluated}
            if freshness != "fresh":
                evaluated = {**evaluated, "measurement_status": "invalid",
                             "resource_status": "unavailable",
                             "reason": ("monotonic observation is future-dated" if age < 0
                                        else "stale system telemetry: monotonic freshness interval exceeded")}
                record["evaluation"] = evaluated
            system_samples.append(record)
            last_system_sample_monotonic = completed
            if evaluated["measurement_status"] != "complete":
                system_status = "incomplete"
                system_error = str(evaluated.get("reason") or "invalid system telemetry")
                system_reason = "system_memory_telemetry_failure"
                return "failure"
            available = evaluated["available_fraction"]
            commit = evaluated["commit_utilization"]
            if commit >= commit_warning_fraction:
                system_warning = True
            if commit >= commit_hard_stop_fraction:
                system_status = "pressure"
                system_reason = "system_commit_pressure"
                return "commit_pressure"
            if available < min_available_fraction:
                system_status = "pressure"
                system_reason = "system_available_memory_pressure"
                return "physical_pressure"
            system_status = "within_thresholds"
            return "warning" if commit >= commit_warning_fraction else "healthy"
        except Exception as exc:
            completed = monotonic()
            system_status = "incomplete"
            system_error = f"{type(exc).__name__}: {exc}"
            system_reason = "system_memory_telemetry_failure"
            system_samples.append({"stage": stage, "timestamp_utc": utc_now(),
                                   "measurement_status": "failed", "measurement_error": system_error,
                                   "monotonic_read_duration_seconds": max(0.0, completed-started),
                                   "freshness_status": "unavailable"})
            last_system_sample_monotonic = completed
            return "failure"
    worker_reaped: bool | None = None
    termination_requested = False

    def set_cleanup_outcome(reason: str) -> None:
        nonlocal worker_exit_code, worker_exit_status, worker_exit_error
        nonlocal worker_reaped, termination_requested
        if job_obj is not None:
            try:
                job_obj.terminate(1)
                termination_requested = True
            except Exception as exc:
                cleanup_errors.append(f"job_termination_error: {type(exc).__name__}: {exc}")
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

    if use_job_object:
        factory_fn = job_object_factory or WindowsJobObject
        job_limit = (
            memory_cap_bytes + max(64 * 1024 * 1024, int(memory_cap_bytes * 0.10))
            if memory_cap_bytes is not None
            else None
        )
        try:
            job_obj = factory_fn(job_memory_limit_bytes=job_limit)
        except Exception as exc:
            return _controlled_prelaunch_failure(
                memory_cap_bytes=memory_cap_bytes,
                platform=platform,
                error=f"{type(exc).__name__}: {exc}",
                utc_now=utc_now,
                poll_interval_seconds=poll_interval_seconds,
                elapsed_seconds=monotonic() - execution_start,
            )

    try:
        # Own Popen explicitly. Its context manager calls an unbounded wait on
        # exit, which would defeat bounded cleanup if the OS refuses termination.
        try:
            popen_options = {"shell": False}
            if not inherit_stdin:
                popen_options["stdin"] = subprocess.DEVNULL
            worker = popen_factory(list(command), **popen_options)
            process_start = utc_now()
            pid_value = getattr(worker, "pid", None)
            if isinstance(pid_value, int) and not isinstance(pid_value, bool):
                worker_pid = pid_value

            if job_obj is not None and memory_reader is not None:
                try:
                    if worker_pid is None:
                        raise ProcessTelemetryError(
                            "Worker PID unavailable; cannot assign to Windows Job Object"
                        )
                    proc_handle = getattr(worker, "_handle", None)
                    if proc_handle is not None:
                        job_obj.assign_process_handle(int(proc_handle))
                    else:
                        job_obj.assign_pid(worker_pid)
                    job_obj.assign_existing_descendants(worker_pid)
                    session = WindowsProcessTreeSession(worker_pid, job_obj, memory_reader)
                except Exception as exc:
                    record_sample_error("initialization", exc)
            elif memory_reader is not None:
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
                    system_outcome = "healthy"
                    if system_policy:
                        system_outcome = take_system_sample("periodic")
                    worker_sample_ok = True
                    if session is not None and not take_sample("periodic"):
                        worker_sample_ok = False
                        if memory_cap_bytes is not None:
                            termination_reason = "telemetry_failure"
                    if cap_breached:
                        termination_reason = "memory_cap_exceeded"
                    if system_policy and system_outcome in {"failure", "commit_pressure", "physical_pressure"}:
                        if termination_reason is None or termination_reason == "telemetry_failure":
                            termination_reason = system_reason or "system_memory_telemetry_failure"
                    if termination_reason is not None:
                        set_cleanup_outcome(termination_reason)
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

    if session is None and job_obj is not None:
        try:
            job_obj.close()
        except Exception as exc:
            cleanup_errors.append(f"job_close_error: {type(exc).__name__}: {exc}")

    tree_session = session if isinstance(session, WindowsProcessTreeSession) else None
    actual_worker_pid = None
    descendant_pids = None
    exe_paths = None
    proc_peaks = None
    tree_complete = None
    if tree_session is not None:
        order = tree_session.process_order
        descendant_pids = [p for p in order if p != worker_pid]
        actual_worker_pid = descendant_pids[0] if descendant_pids else (order[0] if order else worker_pid)
        exe_paths = {str(k): v for k, v in tree_session.executable_paths.items()}
        proc_peaks = {str(k): v for k, v in tree_session.process_peaks.items()}
        tree_complete = (
            final_sample_succeeded
            and worker_reaped is True
            and not sampling_errors
            and len(tree_session.sessions) >= 1
        )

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
            (
                "Windows JobObject + PSAPI GetProcessMemoryInfo(PROCESS_MEMORY_COUNTERS_EX.PeakWorkingSetSize) process tree"
                if tree_session is not None
                else "Windows PSAPI GetProcessMemoryInfo(PROCESS_MEMORY_COUNTERS_EX.PeakWorkingSetSize)"
            )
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
        system_memory_status=(system_status if system_policy else "not_configured"),
        system_memory_samples=(system_samples if system_policy else None),
        system_memory_termination_reason=system_reason,
        system_memory_error=system_error,
        system_memory_warning=system_warning,
        system_memory_preflight_status=system_preflight_status,
        system_memory_preflight_reason=system_preflight_reason,
        actual_worker_pid=actual_worker_pid,
        descendant_pids=descendant_pids,
        process_executable_paths=exe_paths,
        observed_process_peaks_bytes=proc_peaks,
        job_object_enforced=(job_obj is not None and tree_session is not None),
        job_peak_memory_bytes=job_peak_seen,
        job_total_processes=job_total_procs,
        job_active_processes=job_active_procs,
        process_tree_telemetry_complete=tree_complete,
        unobserved_short_lived_process_count=unobserved_short_lived_seen,
        termination_reason=termination_reason,
        last_tree_sample_utc=last_tree_sample_utc,
    )
