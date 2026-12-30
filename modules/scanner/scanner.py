"""Scanner de hardware e perfil do Windows (somente leitura, sem exigir Admin)."""

from __future__ import annotations

import json
import logging
import os
import platform
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from typing import Any

import psutil

from core.paths import get_pc_profile_path
from modules.scanner.driver_setup import is_pawnio_installed
from modules.scanner.lhm_reader import is_lhm_dll_present
from modules.scanner.sensors import get_cached_sensors

if sys.platform == "win32":
    import winreg

logger = logging.getLogger("vhub.scanner")

PROFILE_SCHEMA_VERSION = 1
CREATE_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0
_CPU_WARMED_UP = False
_NET_LAST_TIME: float = 0.0
_NET_LAST_SENT: int = 0
_NET_LAST_RECV: int = 0


def _read_net_speeds() -> dict[str, float]:
    """Calcula velocidade instantânea de download/upload em KB/s (sem Admin)."""
    global _NET_LAST_TIME, _NET_LAST_SENT, _NET_LAST_RECV
    try:
        counters = psutil.net_io_counters()
        now = time.monotonic()
        if _NET_LAST_TIME == 0.0:
            _NET_LAST_TIME = now
            _NET_LAST_SENT = int(counters.bytes_sent)
            _NET_LAST_RECV = int(counters.bytes_recv)
            return {"net_down_kbps": 0.0, "net_up_kbps": 0.0}

        dt = now - _NET_LAST_TIME
        if dt <= 0.05:
            return {"net_down_kbps": 0.0, "net_up_kbps": 0.0}

        down_bytes = max(0, int(counters.bytes_recv) - _NET_LAST_RECV)
        up_bytes = max(0, int(counters.bytes_sent) - _NET_LAST_SENT)
        _NET_LAST_TIME = now
        _NET_LAST_SENT = int(counters.bytes_sent)
        _NET_LAST_RECV = int(counters.bytes_recv)
        return {
            "net_down_kbps": round((down_bytes / dt) / 1024.0, 1),
            "net_up_kbps": round((up_bytes / dt) / 1024.0, 1),
        }
    except Exception:
        return {"net_down_kbps": 0.0, "net_up_kbps": 0.0}


def _bytes_to_gb(value: int | float) -> float:
    return round(float(value) / (1024 ** 3), 2)


def _run_powershell_json(command: str, timeout: float = 6.0) -> Any:
    """Executa consulta PowerShell somente leitura sem abrir janela preta e sem shell=True."""
    if sys.platform != "win32":
        return None
    pwsh = shutil.which("powershell.exe") or shutil.which("powershell")
    if not pwsh:
        return None
    script = f"{command} | ConvertTo-Json -Compress -Depth 3"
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
    except Exception as exc:
        logger.debug("Consulta PowerShell indisponível (%s): %s", command, exc)
        return None


def _as_list(value: Any) -> list[dict[str, Any]]:
    if value is None:
        return []
    if isinstance(value, list):
        return [item for item in value if isinstance(item, dict)]
    if isinstance(value, dict):
        return [value]
    return []


def detect_os_info() -> dict[str, Any]:
    """Detecta Windows 10/11, build, versão (ex.: 24H2) e edição (Home, Pro etc.)."""
    build = 0
    if sys.platform == "win32":
        try:
            build = int(sys.getwindowsversion().build)
        except Exception:
            build = 0

    os_family = (
        "Windows 11"
        if build >= 22000
        else ("Windows 10" if build >= 10240 else platform.system())
    )
    edition_id = ""
    product_name = ""
    display_version = ""
    ubr = 0

    if sys.platform == "win32":
        key_path = r"SOFTWARE\Microsoft\Windows NT\CurrentVersion"
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key_path) as key:
                for field in ("EditionID", "ProductName", "DisplayVersion", "ReleaseId", "UBR"):
                    try:
                        val, _ = winreg.QueryValueEx(key, field)
                    except OSError:
                        val = ""
                    if field == "EditionID":
                        edition_id = str(val).strip()
                    elif field == "ProductName":
                        product_name = str(val).strip()
                    elif field == "DisplayVersion" and val:
                        display_version = str(val).strip()
                    elif field == "ReleaseId" and not display_version and val:
                        display_version = str(val).strip()
                    elif field == "UBR" and isinstance(val, int):
                        ubr = val
        except OSError as exc:
            logger.debug("Não foi possível ler registro do Windows: %s", exc)

    # Normaliza nomes de edição mais comuns (Core -> Home, Professional -> Pro)
    edition_map = {
        "Core": "Home",
        "CoreSingleLanguage": "Home Single Language",
        "CoreN": "Home N",
        "Professional": "Pro",
        "ProfessionalN": "Pro N",
        "Enterprise": "Enterprise",
        "Education": "Education",
    }
    edition = edition_map.get(edition_id, edition_id or "Desconhecida")

    return {
        "family": os_family,
        "edition": edition,
        "edition_id": edition_id,
        "display_version": display_version,
        "build": build,
        "ubr": ubr,
        "full_build": f"{build}.{ubr}" if ubr else str(build),
        "arch": platform.machine(),
        "product_name": product_name,
    }


def detect_cpu_info() -> dict[str, Any]:
    """Detecta modelo da CPU, núcleos físicos/lógicos e frequência."""
    name = ""
    if sys.platform == "win32":
        try:
            key_path = r"HARDWARE\DESCRIPTION\System\CentralProcessor\0"
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key_path) as key:
                val, _ = winreg.QueryValueEx(key, "ProcessorNameString")
                name = str(val).strip()
        except OSError:
            name = ""
    if not name:
        name = platform.processor().strip() or "CPU desconhecida"

    freq = None
    try:
        freq_obj = psutil.cpu_freq()
        if freq_obj:
            freq = {
                "current_mhz": round(float(freq_obj.current), 0),
                "max_mhz": round(float(freq_obj.max), 0) if freq_obj.max else None,
            }
    except Exception:
        freq = None

    return {
        "name": name,
        "physical_cores": psutil.cpu_count(logical=False) or 0,
        "logical_threads": psutil.cpu_count(logical=True) or 0,
        "frequency": freq,
    }


def _classify_gpu_vendor_and_codec(name: str) -> tuple[str, str]:
    upper = name.upper()
    if any(tag in upper for tag in ("NVIDIA", "GEFORCE", "RTX", "GTX", "QUADRO")):
        return "NVIDIA", "NVENC"
    if any(tag in upper for tag in ("AMD", "RADEON", "RX ")):
        return "AMD", "AMF"
    if any(tag in upper for tag in ("INTEL", "ARC ", "UHD", "IRIS")):
        return "Intel", "QSV"
    return "Desconhecido", "Software"


def _detect_gpus_via_registry() -> list[dict[str, Any]]:
    """Lê GPUs diretamente do registro (instantâneo, sem WMI/subprocess e sem limite de 4GB VRAM)."""
    if sys.platform != "win32":
        return []
    gpus: list[dict[str, Any]] = []
    seen_names: set[str] = set()
    base_key_path = r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}"
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, base_key_path) as base_key:
            index = 0
            while True:
                try:
                    sub_name = winreg.EnumKey(base_key, index)
                    index += 1
                except OSError:
                    break
                if not sub_name.isdigit():
                    continue
                try:
                    with winreg.OpenKey(base_key, sub_name) as sub_key:
                        name, _ = winreg.QueryValueEx(sub_key, "DriverDesc")
                        name = str(name or "").strip()
                        if not name or name in seen_names:
                            continue
                        seen_names.add(name)

                        driver_version = None
                        try:
                            dv, _ = winreg.QueryValueEx(sub_key, "DriverVersion")
                            driver_version = str(dv or "").strip() or None
                        except OSError:
                            pass

                        vram_bytes: int | None = None
                        for vram_field in ("HardwareInformation.qwMemorySize", "HardwareInformation.MemorySize"):
                            try:
                                raw_vram, _ = winreg.QueryValueEx(sub_key, vram_field)
                                if isinstance(raw_vram, int) and raw_vram > 0:
                                    vram_bytes = raw_vram
                                    break
                                if isinstance(raw_vram, (bytes, bytearray)) and len(raw_vram) in (4, 8):
                                    parsed = int.from_bytes(raw_vram, byteorder="little", signed=False)
                                    if parsed > 0:
                                        vram_bytes = parsed
                                        break
                            except OSError:
                                continue

                        vendor, codec = _classify_gpu_vendor_and_codec(name)
                        gpus.append(
                            {
                                "name": name,
                                "vendor": vendor,
                                "recommended_codec": codec,
                                "vram_gb": _bytes_to_gb(vram_bytes) if vram_bytes else None,
                                "driver_version": driver_version,
                            }
                        )
                except OSError:
                    continue
    except OSError as exc:
        logger.debug("Registro de GPUs indisponível: %s", exc)
    return gpus


def detect_gpu_info() -> list[dict[str, Any]]:
    """Detecta GPUs instaladas, fabricante e codec de hardware recomendado."""
    reg_gpus = _detect_gpus_via_registry()
    if reg_gpus:
        return reg_gpus

    raw = _run_powershell_json(
        "Get-CimInstance Win32_VideoController | Select-Object Name,AdapterRAM,DriverVersion"
    )
    gpus: list[dict[str, Any]] = []
    for item in _as_list(raw):
        name = str(item.get("Name") or "").strip()
        if not name:
            continue
        vendor, codec = _classify_gpu_vendor_and_codec(name)
        ram_bytes = item.get("AdapterRAM")
        vram_gb = _bytes_to_gb(ram_bytes) if isinstance(ram_bytes, (int, float)) and ram_bytes > 0 else None
        gpus.append(
            {
                "name": name,
                "vendor": vendor,
                "recommended_codec": codec,
                "vram_gb": vram_gb,
                "driver_version": str(item.get("DriverVersion") or "").strip() or None,
            }
        )
    return gpus


def detect_memory_info() -> dict[str, Any]:
    """Lê capacidade e uso atual de memória RAM."""
    vm = psutil.virtual_memory()
    return {
        "total_gb": _bytes_to_gb(vm.total),
        "available_gb": _bytes_to_gb(vm.available),
        "used_gb": _bytes_to_gb(vm.used),
        "percent": round(float(vm.percent), 1),
    }


def _detect_physical_disks_via_registry() -> list[dict[str, Any]]:
    """Lê discos físicos direto do Registro (sem WMI/subprocess)."""
    if sys.platform != "win32":
        return []
    disks: list[dict[str, Any]] = []
    try:
        with winreg.OpenKey(
            winreg.HKEY_LOCAL_MACHINE,
            r"SYSTEM\CurrentControlSet\Services\disk\Enum",
            0,
            winreg.KEY_READ,
        ) as key:
            count, _ = winreg.QueryValueEx(key, "Count")
            for idx in range(int(count)):
                try:
                    raw, _ = winreg.QueryValueEx(key, str(idx))
                except OSError:
                    continue
                txt = str(raw or "").strip()
                if not txt:
                    continue
                upper = txt.upper()
                # Extrai modelo limpo de SCSI\Disk&Ven_NVMe&Prod_KINGSTON_SNV3S10\...
                prod = txt
                if "Prod_" in txt:
                    prod = txt.split("Prod_", 1)[1].split("\\", 1)[0].replace("_", " ").strip()
                if "NVME" in upper:
                    kind = "NVMe SSD"
                    bus = "NVMe"
                elif any(k in upper for k in ("SSD", "SNV", "WDS", "EVO", "QVO", "NVME")):
                    kind = "SSD"
                    bus = "SATA"
                elif any(k in upper for k in ("HDD", "ST1000", "ST2000", "WD10", "WD20", "TOSHIBA_DT")):
                    kind = "HDD"
                    bus = "SATA"
                else:
                    kind = "Disco"
                    bus = "SCSI/SATA"
                disks.append(
                    {
                        "name": prod or f"Disco {idx}",
                        "type": kind,
                        "bus_type": bus,
                        "size_gb": None,
                    }
                )
    except OSError as exc:
        logger.debug("Registro disk\\Enum indisponível: %s", exc)
    return disks


def detect_disks_info() -> dict[str, Any]:
    """Detecta partições lógicas e tipos de disco físico (SSD/HDD/NVMe)."""
    partitions: list[dict[str, Any]] = []
    for part in psutil.disk_partitions(all=False):
        if "cdrom" in (part.opts or "").lower() or not part.fstype:
            continue
        try:
            usage = psutil.disk_usage(part.mountpoint)
        except OSError:
            continue
        partitions.append(
            {
                "device": part.device,
                "mountpoint": part.mountpoint,
                "fstype": part.fstype,
                "total_gb": _bytes_to_gb(usage.total),
                "used_gb": _bytes_to_gb(usage.used),
                "free_gb": _bytes_to_gb(usage.free),
                "percent": round(float(usage.percent), 1),
            }
        )

    physical_disks: list[dict[str, Any]] = []
    raw_phys = _run_powershell_json(
        "Get-PhysicalDisk | Select-Object FriendlyName,MediaType,BusType,Size"
    )
    for item in _as_list(raw_phys):
        size_val = item.get("Size")
        bus_type = str(item.get("BusType") or "").strip()
        media_type = str(item.get("MediaType") or "").strip()
        if bus_type.upper() == "NVME":
            disk_kind = "NVMe SSD"
        elif media_type.upper() == "SSD":
            disk_kind = "SSD"
        elif media_type.upper() == "HDD":
            disk_kind = "HDD"
        else:
            disk_kind = media_type or "Desconhecido"
        physical_disks.append(
            {
                "name": str(item.get("FriendlyName") or "").strip() or "Disco desconhecido",
                "type": disk_kind,
                "bus_type": bus_type or None,
                "size_gb": _bytes_to_gb(size_val) if isinstance(size_val, (int, float)) and size_val > 0 else None,
            }
        )

    if not physical_disks:
        physical_disks = _detect_physical_disks_via_registry()

    return {
        "partitions": partitions,
        "physical_disks": physical_disks,
    }


def _classify_pc_tier(cpu: dict[str, Any], memory: dict[str, Any], disks: dict[str, Any]) -> str:
    """Classificação simples para sugerir perfil de otimização (PC fraco/intermediário/forte)."""
    threads = int(cpu.get("logical_threads") or 0)
    ram_gb = float(memory.get("total_gb") or 0)
    has_ssd = any("SSD" in str(d.get("type") or "").upper() for d in disks.get("physical_disks", []))
    if ram_gb < 10 or threads <= 4 or (not has_ssd and disks.get("physical_disks")):
        return "low_end"
    if ram_gb >= 16 and threads >= 8 and (has_ssd or not disks.get("physical_disks")):
        return "high_end"
    return "mid_range"


def _write_profile_atomic(profile: dict[str, Any]) -> None:
    path = get_pc_profile_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(f".{os.getpid()}.json.tmp")
    payload = json.dumps(profile, ensure_ascii=False, indent=2)
    with tmp_path.open("w", encoding="utf-8") as fp:
        fp.write(payload)
        fp.flush()
        os.fsync(fp.fileno())
    os.replace(tmp_path, path)


def scan_pc_profile(save: bool = True) -> dict[str, Any]:
    """Executa a varredura completa do PC e opcionalmente salva em pc_profile.json."""
    os_info = detect_os_info()
    cpu_info = detect_cpu_info()
    gpu_info = detect_gpu_info()
    mem_info = detect_memory_info()
    disks_info = detect_disks_info()

    profile: dict[str, Any] = {
        "schema_version": PROFILE_SCHEMA_VERSION,
        "scanned_at": datetime.now(timezone.utc).isoformat(),
        "os": os_info,
        "cpu": cpu_info,
        "gpus": gpu_info,
        "memory": mem_info,
        "disks": disks_info,
        "pc_tier": _classify_pc_tier(cpu_info, mem_info, disks_info),
        "sensors": {
            "provider": "lhm-native" if is_lhm_dll_present() else "none",
            "pawnio_installed": is_pawnio_installed(),
            "temperatures_available": is_lhm_dll_present() and is_pawnio_installed(),
        },
    }

    if save:
        _write_profile_atomic(profile)
        logger.info("Perfil do PC salvo em %s", get_pc_profile_path())
    return profile


def load_pc_profile() -> dict[str, Any] | None:
    """Lê o perfil salvo em disco, se existir e for válido."""
    path = get_pc_profile_path()
    if not path.exists():
        return None
    try:
        with path.open("r", encoding="utf-8") as fp:
            data = json.load(fp)
        return data if isinstance(data, dict) else None
    except Exception as exc:
        logger.warning("Falha ao ler pc_profile.json (%s).", exc)
        return None


def get_or_scan_pc_profile(force_rescan: bool = False) -> dict[str, Any]:
    """Retorna o perfil salvo ou executa nova varredura se necessário."""
    if not force_rescan:
        cached = load_pc_profile()
        if cached and cached.get("schema_version") == PROFILE_SCHEMA_VERSION:
            return cached
    return scan_pc_profile(save=True)


def get_live_metrics() -> dict[str, Any]:
    """Leitura rápida em tempo real (CPU, GPU, RAM, temperaturas e discos)."""
    global _CPU_WARMED_UP
    sensors = get_cached_sensors()

    lhm_cpu = sensors.get("cpu_percent")
    if isinstance(lhm_cpu, (int, float)):
        cpu_percent = round(float(lhm_cpu), 1)
    else:
        if not _CPU_WARMED_UP:
            psutil.cpu_percent(interval=None)
            _CPU_WARMED_UP = True
            cpu_percent = round(float(psutil.cpu_percent(interval=0.1)), 1)
        else:
            cpu_percent = round(float(psutil.cpu_percent(interval=None)), 1)

    vm = psutil.virtual_memory()
    net = _read_net_speeds()
    disks = []
    for part in psutil.disk_partitions(all=False):
        if "cdrom" in (part.opts or "").lower() or not part.fstype:
            continue
        try:
            usage = psutil.disk_usage(part.mountpoint)
        except OSError:
            continue
        disks.append(
            {
                "mountpoint": part.mountpoint,
                "used_gb": _bytes_to_gb(usage.used),
                "free_gb": _bytes_to_gb(usage.free),
                "total_gb": _bytes_to_gb(usage.total),
                "percent": round(float(usage.percent), 1),
            }
        )
    return {
        "cpu_percent": cpu_percent,
        "cpu_temp_c": sensors.get("cpu_temp_c"),
        "cpu_temp_sensor": sensors.get("cpu_temp_sensor", "CPU Package"),
        "cpu_temp_sensors": sensors.get("cpu_temp_sensors", []),
        "gpu_percent": sensors.get("gpu_percent"),
        "gpu_temp_c": sensors.get("gpu_temp_c"),
        "storage_temp_c": sensors.get("storage_temp_c"),
        "sensors_source": sensors.get("source", "none"),
        "ram_percent": round(float(vm.percent), 1),
        "ram_used_gb": _bytes_to_gb(vm.used),
        "ram_total_gb": _bytes_to_gb(vm.total),
        "net_down_kbps": net["net_down_kbps"],
        "net_up_kbps": net["net_up_kbps"],
        "disks": disks,
    }
