"""Process resident-memory sampling for bounded frontier evaluations."""
from __future__ import annotations

import ctypes
import os
from pathlib import Path
import threading


def _resident_bytes() -> int:
    if os.name == "nt":
        class ProcessMemoryCounters(ctypes.Structure):
            _fields_ = [
                ("cb", ctypes.c_ulong), ("PageFaultCount", ctypes.c_ulong),
                ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t),
                ("PrivateUsage", ctypes.c_size_t),
            ]

        counters = ProcessMemoryCounters()
        counters.cb = ctypes.sizeof(counters)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        psapi = ctypes.WinDLL("psapi", use_last_error=True)
        kernel32.GetCurrentProcess.restype = ctypes.c_void_p
        psapi.GetProcessMemoryInfo.argtypes = (
            ctypes.c_void_p, ctypes.POINTER(ProcessMemoryCounters), ctypes.c_ulong,
        )
        psapi.GetProcessMemoryInfo.restype = ctypes.c_int
        if not psapi.GetProcessMemoryInfo(
            kernel32.GetCurrentProcess(), ctypes.byref(counters), counters.cb,
        ):
            raise OSError(ctypes.get_last_error(), "GetProcessMemoryInfo failed")
        return int(counters.WorkingSetSize)
    statm = Path("/proc/self/statm")
    if statm.is_file():
        resident_pages = int(statm.read_text(encoding="ascii").split()[1])
        return resident_pages * int(os.sysconf("SC_PAGE_SIZE"))
    raise OSError("resident-memory sampling is unsupported on this platform")


def _process_tree_resident_bytes() -> int:
    """Sample this process and its descendants as one aggregate working set."""
    if os.name == "nt":
        class ProcessEntry32W(ctypes.Structure):
            _fields_ = [
                ("dwSize", ctypes.c_ulong), ("cntUsage", ctypes.c_ulong),
                ("th32ProcessID", ctypes.c_ulong), ("th32DefaultHeapID", ctypes.c_size_t),
                ("th32ModuleID", ctypes.c_ulong), ("cntThreads", ctypes.c_ulong),
                ("th32ParentProcessID", ctypes.c_ulong), ("pcPriClassBase", ctypes.c_long),
                ("dwFlags", ctypes.c_ulong), ("szExeFile", ctypes.c_wchar * 260),
            ]

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.CreateToolhelp32Snapshot.argtypes = (ctypes.c_ulong, ctypes.c_ulong)
        kernel32.CreateToolhelp32Snapshot.restype = ctypes.c_void_p
        kernel32.Process32FirstW.argtypes = (ctypes.c_void_p, ctypes.POINTER(ProcessEntry32W))
        kernel32.Process32FirstW.restype = ctypes.c_int
        kernel32.Process32NextW.argtypes = (ctypes.c_void_p, ctypes.POINTER(ProcessEntry32W))
        kernel32.Process32NextW.restype = ctypes.c_int
        kernel32.CloseHandle.argtypes = (ctypes.c_void_p,)
        kernel32.CloseHandle.restype = ctypes.c_int
        snapshot = kernel32.CreateToolhelp32Snapshot(0x00000002, 0)
        invalid = ctypes.c_void_p(-1).value
        if snapshot == invalid:
            raise OSError(ctypes.get_last_error(), "CreateToolhelp32Snapshot failed")
        entries: dict[int, int] = {}
        try:
            entry = ProcessEntry32W()
            entry.dwSize = ctypes.sizeof(entry)
            first = kernel32.Process32FirstW(snapshot, ctypes.byref(entry))
            while first:
                entries[int(entry.th32ProcessID)] = int(entry.th32ParentProcessID)
                entry.dwSize = ctypes.sizeof(entry)
                first = kernel32.Process32NextW(snapshot, ctypes.byref(entry))
        finally:
            kernel32.CloseHandle(snapshot)
        root = os.getpid()
        descendants = {root}
        changed = True
        while changed:
            before = len(descendants)
            descendants.update(pid for pid, parent in entries.items() if parent in descendants)
            changed = len(descendants) != before

        class ProcessMemoryCounters(ctypes.Structure):
            _fields_ = [
                ("cb", ctypes.c_ulong), ("PageFaultCount", ctypes.c_ulong),
                ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t),
                ("PrivateUsage", ctypes.c_size_t),
            ]

        psapi = ctypes.WinDLL("psapi", use_last_error=True)
        kernel32.OpenProcess.argtypes = (ctypes.c_ulong, ctypes.c_int, ctypes.c_ulong)
        kernel32.OpenProcess.restype = ctypes.c_void_p
        psapi.GetProcessMemoryInfo.argtypes = (
            ctypes.c_void_p, ctypes.POINTER(ProcessMemoryCounters), ctypes.c_ulong,
        )
        psapi.GetProcessMemoryInfo.restype = ctypes.c_int
        total = 0
        for pid in descendants:
            handle = kernel32.OpenProcess(0x0400 | 0x0010, False, pid)
            if not handle:
                if pid == root:
                    raise OSError(ctypes.get_last_error(), "OpenProcess failed for sampler root")
                continue
            try:
                counters = ProcessMemoryCounters()
                counters.cb = ctypes.sizeof(counters)
                if psapi.GetProcessMemoryInfo(handle, ctypes.byref(counters), counters.cb):
                    total += int(counters.WorkingSetSize)
                elif pid == root:
                    raise OSError(ctypes.get_last_error(), "GetProcessMemoryInfo failed for sampler root")
            finally:
                kernel32.CloseHandle(handle)
        return total
    proc = Path("/proc")
    if proc.is_dir():
        parents: dict[int, int] = {}
        rss: dict[int, int] = {}
        page_size = int(os.sysconf("SC_PAGE_SIZE"))
        for stat in proc.glob("[0-9]*/stat"):
            try:
                raw = stat.read_text(encoding="ascii")
                fields = raw[raw.rfind(")") + 2:].split()
                pid = int(stat.parent.name)
                parents[pid] = int(fields[1])
                rss[pid] = int((stat.parent / "statm").read_text(encoding="ascii").split()[1]) * page_size
            except (OSError, ValueError, IndexError):
                continue
        descendants = {os.getpid()}
        changed = True
        while changed:
            before = len(descendants)
            descendants.update(pid for pid, parent in parents.items() if parent in descendants)
            changed = len(descendants) != before
        return sum(rss.get(pid, 0) for pid in descendants)
    raise OSError("process-tree resident-memory sampling is unsupported on this platform")


class PeakRSS:
    """Sample this process's resident set during one case and retain its observed peak."""

    def __init__(self, interval_seconds: float = 0.1) -> None:
        if not 0 < interval_seconds <= 1:
            raise ValueError("memory sampling interval must be in (0, 1] seconds")
        self.interval_seconds = interval_seconds
        self.peak_bytes = 0
        self._failure: OSError | None = None
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def _sample(self) -> None:
        while not self._stop.is_set():
            try:
                self.peak_bytes = max(self.peak_bytes, _resident_bytes())
            except OSError as exc:
                self._failure = exc
                self._stop.set()
                return
            self._stop.wait(self.interval_seconds)

    def __enter__(self) -> PeakRSS:
        self.peak_bytes = _resident_bytes()
        self._failure = None
        self._stop.clear()
        self._thread = threading.Thread(target=self._sample, name="frontier-rss-sampler", daemon=True)
        self._thread.start()
        return self

    def __exit__(self, exc_type, exc_value, traceback) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=max(1.0, self.interval_seconds * 2))
            self._thread = None
        if self._failure is not None:
            raise RuntimeError(f"resident-memory sampling failed: {self._failure}") from self._failure
        self.peak_bytes = max(self.peak_bytes, _resident_bytes())


class ProcessTreePeakRSS:
    """Sample aggregate RSS for a process and all its descendants."""

    def __init__(self, interval_seconds: float = 1.0) -> None:
        if not 0 < interval_seconds <= 1:
            raise ValueError("memory sampling interval must be in (0, 1]")
        self.interval_seconds = interval_seconds
        self.peak_bytes = 0
        self._failure: OSError | None = None
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def _sample(self) -> None:
        while not self._stop.is_set():
            try:
                self.peak_bytes = max(self.peak_bytes, _process_tree_resident_bytes())
            except OSError as exc:
                self._failure = exc
                self._stop.set()
                return
            self._stop.wait(self.interval_seconds)

    def __enter__(self) -> ProcessTreePeakRSS:
        self.peak_bytes = _process_tree_resident_bytes()
        self._failure = None
        self._stop.clear()
        self._thread = threading.Thread(target=self._sample, name="frontier-process-tree-rss-sampler", daemon=True)
        self._thread.start()
        return self

    def __exit__(self, exc_type, exc_value, traceback) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=max(1.0, self.interval_seconds * 2))
            self._thread = None
        if self._failure is not None:
            raise RuntimeError(f"process-tree resident-memory sampling failed: {self._failure}") from self._failure
        self.peak_bytes = max(self.peak_bytes, _process_tree_resident_bytes())
