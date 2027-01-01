"""Leitor nativo embutido via LibreHardwareMonitorLib.dll (sem depender de HWiNFO/apps externos).

Carrega a DLL open-source (MPL-2.0) a partir de:
  modules/scanner/vendor/lhm/LibreHardwareMonitorLib.dll

Nota sobre Windows:
  - A leitura de temperatura da CPU requer privilégio de Administrador (acesso a sensores de kernel).
  - Quando a DLL ainda não estiver presente em vendor/lhm/, este módulo retorna None de forma segura.
"""

from __future__ import annotations

import logging
import sys
import threading
from pathlib import Path
from typing import Any

logger = logging.getLogger("vhub.scanner.lhm")

LHM_DIR = Path(__file__).resolve().parent / "vendor" / "lhm"
LHM_DLL_PATH = LHM_DIR / "LibreHardwareMonitorLib.dll"


def is_lhm_dll_present() -> bool:
    return LHM_DLL_PATH.exists()


class NativeLHMReader:
    """Mantém uma instância aberta de LibreHardwareMonitor.Hardware.Computer."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._initialized = False
        self._available = False
        self._computer: Any = None
        self._visitor: Any = None
        self._error: str = ""

    @property
    def available(self) -> bool:
        return self._available

    @property
    def last_error(self) -> str:
        return self._error

    def _init_locked(self) -> bool:
        if self._initialized:
            return self._available
        self._initialized = True

        if sys.platform != "win32":
            self._error = "Disponível apenas no Windows."
            return False

        if not LHM_DLL_PATH.exists():
            self._error = f"DLL não encontrada em {LHM_DLL_PATH}"
            return False

        try:
            import clr  # type: ignore[import-not-found]

            dll_dir = str(LHM_DIR)
            if dll_dir not in sys.path:
                sys.path.insert(0, dll_dir)

            clr.AddReference(str(LHM_DLL_PATH))
            from LibreHardwareMonitor.Hardware import (  # type: ignore[import-not-found]
                Computer,
                HardwareType,
                IVisitor,
                SensorType,
            )

            class _UpdateVisitor(IVisitor):  # type: ignore[misc,valid-type]
                __namespace__ = "VHub.Scanner"

                def VisitComputer(self, computer: Any) -> None:
                    computer.Traverse(self)

                def VisitHardware(self, hardware: Any) -> None:
                    hardware.Update()
                    for sub in hardware.SubHardware:
                        sub.Accept(self)

                def VisitSensor(self, sensor: Any) -> None:
                    pass

                def VisitParameter(self, parameter: Any) -> None:
                    pass

            computer = Computer()
            computer.IsCpuEnabled = True
            computer.IsGpuEnabled = True
            computer.IsMemoryEnabled = False
            computer.IsMotherboardEnabled = False
            computer.IsControllerEnabled = False
            computer.IsNetworkEnabled = False
            computer.IsStorageEnabled = True
            computer.Open()

            self._computer = computer
            self._visitor = _UpdateVisitor()
            self._hw_type = HardwareType
            self._sensor_type = SensorType
            self._available = True
            self._error = ""
            logger.info("Leitor nativo LibreHardwareMonitorLib inicializado com sucesso.")
            return True
        except Exception as exc:
            self._error = str(exc)
            self._available = False
            logger.warning("Não foi possível iniciar LibreHardwareMonitorLib: %s", exc)
            return False

    def read(self, preferred_cpu_sensor: str = "CPU Package") -> dict[str, Any] | None:
        with self._lock:
            if not self._init_locked():
                return None
            try:
                self._computer.Accept(self._visitor)
            except Exception as exc:
                self._error = str(exc)
                logger.debug("Erro ao atualizar sensores LHM: %s", exc)
                return None

            cpu_load: float | None = None
            cpu_temp_map: dict[str, float | None] = {}
            cpu_temp: float | None = None
            cpu_temp_fallback: float | None = None
            gpu_load: float | None = None
            gpu_temp: float | None = None
            gpu_temp_hotspot: float | None = None
            storage_temp: float | None = None

            pref_low = (preferred_cpu_sensor or "CPU Package").strip().lower()
            ht = self._hw_type
            st = self._sensor_type

            for hw in self._computer.Hardware:
                h_type = hw.HardwareType
                if h_type == ht.Cpu:
                    for sensor in hw.Sensors:
                        val = sensor.Value
                        name = str(sensor.Name or "")
                        lname = name.lower()
                        if sensor.SensorType == st.Load and lname == "cpu total" and val is not None:
                            cpu_load = round(max(0.0, min(100.0, float(val))), 1)
                        elif sensor.SensorType == st.Temperature:
                            if "distance to tjmax" in lname:
                                continue
                            fval = round(float(val), 1) if val is not None else None
                            cpu_temp_map[name] = fval
                            if fval is not None:
                                if lname == pref_low:
                                    cpu_temp = fval
                                elif cpu_temp is None and any(k in lname for k in ("cpu package", "package", "tctl/tdie", "tdie", "tctl")):
                                    cpu_temp = fval
                                elif cpu_temp_fallback is None and "core" in lname:
                                    cpu_temp_fallback = fval

                elif h_type in (ht.GpuAmd, ht.GpuNvidia, ht.GpuIntel):
                    for sensor in hw.Sensors:
                        val = sensor.Value
                        if val is None:
                            continue
                        fval = float(val)
                        name = str(sensor.Name or "")
                        lname = name.lower()
                        if sensor.SensorType == st.Load and lname in ("gpu core", "d3d 3d"):
                            val_pct = round(max(0.0, min(100.0, fval)), 1)
                            gpu_load = val_pct if gpu_load is None else max(gpu_load, val_pct)
                        elif sensor.SensorType == st.Temperature:
                            if "gpu core" in lname or lname == "gpu":
                                gpu_temp = round(fval, 1)
                            elif "hot spot" in lname or "hotspot" in lname:
                                gpu_temp_hotspot = round(fval, 1)

                elif h_type == ht.Storage:
                    primary_temp: float | None = None
                    fallback_temp: float | None = None
                    for sensor in hw.Sensors:
                        if sensor.SensorType != st.Temperature or sensor.Value is None:
                            continue
                        sname = str(sensor.Name or "").strip().lower()
                        # Ignora limites/alertas SMART (ex.: Warning Temperature = 84°C no NVMe)
                        if any(bad in sname for bad in ("warning", "critical", "threshold", "limit", "max", "min")):
                            continue
                        tval = round(float(sensor.Value), 1)
                        if not (1.0 <= tval <= 105.0):
                            continue
                        if sname in ("temperature", "composite temperature", "temperature 1", "temperature #1"):
                            if primary_temp is None or tval < primary_temp:
                                primary_temp = tval
                        elif fallback_temp is None or tval < fallback_temp:
                            fallback_temp = tval
                    chosen = primary_temp if primary_temp is not None else fallback_temp
                    if chosen is not None and (storage_temp is None or chosen < storage_temp):
                        storage_temp = chosen

            final_cpu_temp = cpu_temp if cpu_temp is not None else cpu_temp_fallback
            final_gpu_temp = gpu_temp if gpu_temp is not None else gpu_temp_hotspot

            if cpu_load is None and final_cpu_temp is None and gpu_load is None and final_gpu_temp is None and storage_temp is None:
                return None

            return {
                "cpu_percent": cpu_load,
                "cpu_temp_c": final_cpu_temp,
                "cpu_temp_sensor": preferred_cpu_sensor or "CPU Package",
                "cpu_temp_sensors": sorted(cpu_temp_map.keys()),
                "gpu_percent": gpu_load,
                "gpu_temp_c": final_gpu_temp,
                "storage_temp_c": storage_temp,
                "source": "lhm-native",
            }

    def close(self) -> None:
        with self._lock:
            if self._computer is not None:
                try:
                    self._computer.Close()
                except Exception:
                    pass
                self._computer = None
            self._available = False
            self._initialized = False
