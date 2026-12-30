"""Coletor leve em background de uso da GPU (%) e temperaturas de CPU/GPU no Windows.

Fontes suportadas (sem inventar valores):
1. LibreHardwareMonitorLib.dll embutida no próprio VHub (nativo, sem apps externos)
2. LibreHardwareMonitor / OpenHardwareMonitor (WMI, se estiverem abertos)
3. Windows GPU Performance Counters (nativo Win 10/11) -> GPU % (AMD/NVIDIA/Intel)
4. nvidia-smi (quando presente) -> GPU % e GPU temp
"""

from __future__ import annotations

import json
import logging
import shutil
import subprocess
import sys
import threading
import time
from typing import Any

from modules.scanner.lhm_reader import NativeLHMReader
from modules.scanner.sensor_helper import read_helper_snapshot

logger = logging.getLogger("vhub.scanner.sensors")

CREATE_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0


def _run_ps_json(script: str, timeout: float = 4.0) -> Any:
    if sys.platform != "win32":
        return None
    pwsh = shutil.which("powershell.exe") or shutil.which("powershell")
    if not pwsh:
        return None
    try:
        proc = subprocess.run(
            [pwsh, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", script],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            shell=False,
            creationflags=CREATE_NO_WINDOW,
        )
        raw = (proc.stdout or "").strip()
        if proc.returncode != 0 or not raw:
            return None
        return json.loads(raw)
    except Exception:
        return None


def _probe_ohm_lhm_wmi(namespace: str) -> dict[str, Any] | None:
    """Lê CPU/GPU temp e carga de GPU via LibreHardwareMonitor ou OpenHardwareMonitor WMI."""
    script = (
        f"Get-CimInstance -Namespace '{namespace}' -ClassName Sensor -ErrorAction Stop "
        "| Where-Object { $_.SensorType -eq 'Temperature' -or $_.SensorType -eq 'Load' } "
        "| Select-Object Name,SensorType,Value,Parent | ConvertTo-Json -Compress"
    )
    data = _run_ps_json(script, timeout=3.0)
    if not data:
        return None
    items = data if isinstance(data, list) else [data]

    cpu_temp = None
    gpu_temp = None
    gpu_load = None

    for item in items:
        name = str(item.get("Name") or "")
        stype = str(item.get("SensorType") or "")
        parent = str(item.get("Parent") or "").lower()
        val = item.get("Value")
        if not isinstance(val, (int, float)):
            continue
        lname = name.lower()

        if stype == "Temperature":
            if "cpu" in parent or "intel" in parent or "amdcpu" in parent:
                if "package" in lname or "tctl" in lname or "tdie" in lname:
                    cpu_temp = round(float(val), 1)
                elif cpu_temp is None and "core" in lname:
                    cpu_temp = round(float(val), 1)
            elif "gpu" in parent:
                if "core" in lname or "gpu" in lname:
                    gpu_temp = round(float(val), 1) if gpu_temp is None else gpu_temp
        elif stype == "Load":
            if "gpu" in parent and ("gpu core" in lname or lname == "d3d 3d"):
                gpu_load = round(max(0.0, min(100.0, float(val))), 1)

    if cpu_temp is None and gpu_temp is None and gpu_load is None:
        return None
    return {
        "cpu_temp_c": cpu_temp,
        "gpu_temp_c": gpu_temp,
        "gpu_percent": gpu_load,
        "source": namespace.split("/")[-1],
    }


def _probe_windows_gpu_counter() -> float | None:
    """Lê o uso total da engine 3D da GPU via contador nativo do Windows 10/11."""
    script = (
        "$rows = Get-CimInstance Win32_PerfFormattedData_GPUPerformanceCounters_GPUEngine "
        "-Filter \"Name LIKE '%engtype_3D%'\" -ErrorAction Stop; "
        "$sum = ($rows | Measure-Object -Property UtilizationPercentage -Sum).Sum; "
        "if ($null -eq $sum) { $sum = 0 }; "
        "[math]::Min(100, [math]::Round([double]$sum, 1)) | ConvertTo-Json -Compress"
    )
    val = _run_ps_json(script, timeout=3.5)
    if isinstance(val, (int, float)):
        return round(max(0.0, min(100.0, float(val))), 1)
    return None


def _probe_nvidia_smi() -> dict[str, Any] | None:
    exe = shutil.which("nvidia-smi")
    if not exe:
        return None
    try:
        proc = subprocess.run(
            [exe, "--query-gpu=utilization.gpu,temperature.gpu", "--format=csv,noheader,nounits"],
            capture_output=True,
            text=True,
            timeout=2.5,
            shell=False,
            creationflags=CREATE_NO_WINDOW,
        )
        if proc.returncode != 0 or not proc.stdout.strip():
            return None
        first_line = proc.stdout.strip().splitlines()[0]
        parts = [p.strip() for p in first_line.split(",")]
        return {
            "gpu_percent": round(float(parts[0]), 1) if len(parts) >= 1 and parts[0] else None,
            "gpu_temp_c": round(float(parts[1]), 1) if len(parts) >= 2 and parts[1] else None,
            "source": "nvidia-smi",
        }
    except Exception:
        return None


class SensorCollector:
    """Mantém leitura atualizada de GPU % e temperaturas em thread separada (zero travamento)."""

    def __init__(self, interval_sec: float = 1.0) -> None:
        self._interval = max(0.5, float(interval_sec))
        self._lock = threading.Lock()
        self._started = False
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._lhm = NativeLHMReader()
        self._snapshot: dict[str, Any] = {
            "cpu_percent": None,
            "gpu_percent": None,
            "cpu_temp_c": None,
            "gpu_temp_c": None,
            "source": "none",
            "updated_at": 0.0,
        }

    def start(self) -> None:
        with self._lock:
            if self._started:
                return
            self._started = True
            self._stop_event.clear()
            self._thread = threading.Thread(
                target=self._loop,
                name="vhub-sensor-collector",
                daemon=True,
            )
            self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        thread = self._thread
        if thread and thread.is_alive() and threading.current_thread() is not thread:
            thread.join(timeout=1.5)
        self._lhm.close()

    def _collect_once(self) -> dict[str, Any]:
        # 0. Helper elevado separado (--sensor-helper): entrega CPU °C ao Hub sem Admin
        helper_snap = read_helper_snapshot(max_age_sec=5.0)
        if helper_snap:
            return helper_snap

        # 1. Leitor nativo embutido no VHub (sem depender de nenhum app externo)
        native = self._lhm.read()
        if native:
            if native.get("gpu_percent") is None:
                native["gpu_percent"] = _probe_windows_gpu_counter()
            native["updated_at"] = time.time()
            return native

        # 2. Fallback: LibreHardwareMonitor / OpenHardwareMonitor via WMI
        for ns in ("root/LibreHardwareMonitor", "root/OpenHardwareMonitor"):
            res = _probe_ohm_lhm_wmi(ns)
            if res:
                if res.get("gpu_percent") is None:
                    res["gpu_percent"] = _probe_windows_gpu_counter()
                res["updated_at"] = time.time()
                return res

        gpu_pct = _probe_windows_gpu_counter()
        gpu_temp = None
        source = "win-perf-counter" if gpu_pct is not None else "none"

        nv = _probe_nvidia_smi()
        if nv:
            if nv.get("gpu_percent") is not None:
                gpu_pct = nv["gpu_percent"]
            gpu_temp = nv.get("gpu_temp_c")
            source = nv["source"]

        return {
            "gpu_percent": gpu_pct,
            "cpu_temp_c": None,
            "gpu_temp_c": gpu_temp,
            "source": source,
            "updated_at": time.time(),
        }

    def _loop(self) -> None:
        while not self._stop_event.is_set():
            started = time.monotonic()
            try:
                snap = self._collect_once()
                with self._lock:
                    self._snapshot = snap
            except Exception as exc:
                logger.debug("Erro na coleta de sensores: %s", exc)
            elapsed = time.monotonic() - started
            wait_time = max(0.25, self._interval - elapsed)
            self._stop_event.wait(wait_time)

    def get_snapshot(self) -> dict[str, Any]:
        self.start()
        with self._lock:
            return dict(self._snapshot)


_DEFAULT_COLLECTOR = SensorCollector(interval_sec=1.0)


def get_cached_sensors() -> dict[str, Any]:
    return _DEFAULT_COLLECTOR.get_snapshot()
