"""Verificação inicial do ambiente para a Central de Pós-Formatação e Drivers.

Reutiliza `core.environment.check_winget_available` e `modules.scanner` (sem duplicar
scanners). Complementa placa-mãe/BIOS diretamente via Registro nativo (sem WMIC legado).
"""

from __future__ import annotations

import logging
import shutil
import socket
import sys
from typing import Any

from core.environment import check_winget_available
from core.privileges import is_admin
from modules.scanner import get_or_scan_pc_profile
from modules.system_actions import run_silent

if sys.platform == "win32":
    import winreg

logger = logging.getLogger("vhub.post_install.env")

OFFLINE_MESSAGE = (
    "Não foi possível detectar uma conexão com a internet. Caso o Windows tenha "
    "acabado de ser formatado, pode ser necessário instalar primeiro o driver de "
    "rede utilizando outro dispositivo e o site oficial do fabricante."
)

WINGET_MISSING_MESSAGE = (
    "WinGet não encontrado neste computador. Instale ou atualize o "
    "Instalador de Aplicativos (App Installer) pela página oficial da Microsoft."
)

WINGET_OFFICIAL_URL = "https://learn.microsoft.com/en-us/windows/package-manager/winget/"


def check_internet_connection(timeout: float = 2.0) -> dict[str, Any]:
    """Verifica conectividade TCP leve sem baixar nenhum arquivo."""
    targets = (("1.1.1.1", 443), ("8.8.8.8", 443))
    for host, port in targets:
        try:
            with socket.create_connection((host, port), timeout=timeout):
                return {"online": True, "message": "Conexão com a internet disponível."}
        except OSError:
            continue
    return {"online": False, "message": OFFLINE_MESSAGE}


def get_winget_status() -> dict[str, Any]:
    """Reutiliza check_winget_available() e consulta a versão quando disponível."""
    available = check_winget_available()
    version = ""
    if available:
        winget_path = shutil.which("winget")
        if winget_path:
            res = run_silent([winget_path, "--version"], timeout=5.0)
            if res.ok and res.stdout:
                version = res.stdout.strip().splitlines()[0].strip()
    return {
        "available": available,
        "version": version,
        "message": f"WinGet disponível ({version})." if available and version else (
            "WinGet disponível." if available else WINGET_MISSING_MESSAGE
        ),
        "official_url": WINGET_OFFICIAL_URL,
    }


def detect_motherboard_and_bios() -> dict[str, Any]:
    """Lê fabricante/modelo da placa-mãe e versão da BIOS direto do Registro (sem WMIC)."""
    if sys.platform != "win32":
        return {"manufacturer": "", "product": "", "bios_version": "", "bios_date": ""}
    data = {"manufacturer": "", "product": "", "bios_version": "", "bios_date": ""}
    try:
        with winreg.OpenKey(
            winreg.HKEY_LOCAL_MACHINE,
            r"HARDWARE\DESCRIPTION\System\BIOS",
            0,
            winreg.KEY_READ,
        ) as key:
            field_map = {
                "BaseBoardManufacturer": "manufacturer",
                "BaseBoardProduct": "product",
                "BIOSVersion": "bios_version",
                "BIOSReleaseDate": "bios_date",
            }
            for reg_name, out_key in field_map.items():
                try:
                    val, _ = winreg.QueryValueEx(key, reg_name)
                    if val:
                        data[out_key] = str(val).strip()
                except OSError:
                    continue
    except OSError as exc:
        logger.debug("Registro BIOS indisponível: %s", exc)
    return data


def detect_hardware_drivers_summary() -> dict[str, list[dict[str, str]]]:
    """Lê resumo de drivers de rede, áudio e Bluetooth via Registro PnP (sem WMIC)."""
    result: dict[str, list[dict[str, str]]] = {
        "network": [],
        "audio": [],
        "bluetooth": [],
    }
    if sys.platform != "win32":
        return result

    class_guids = {
        "network": r"SYSTEM\CurrentControlSet\Control\Class\{4d36e972-e325-11ce-bfc1-08002be10318}",
        "audio": r"SYSTEM\CurrentControlSet\Control\Class\{4d36e96c-e325-11ce-bfc1-08002be10318}",
        "bluetooth": r"SYSTEM\CurrentControlSet\Control\Class\{e0cbf06c-cd8b-4647-bb8a-263b43f0f974}",
    }
    for bucket, base_path in class_guids.items():
        seen: set[str] = set()
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, base_path, 0, winreg.KEY_READ) as base:
                idx = 0
                while True:
                    try:
                        sub_name = winreg.EnumKey(base, idx)
                        idx += 1
                    except OSError:
                        break
                    if not sub_name.isdigit():
                        continue
                    try:
                        with winreg.OpenKey(base, sub_name, 0, winreg.KEY_READ) as sk:
                            desc = ""
                            ver = ""
                            try:
                                d, _ = winreg.QueryValueEx(sk, "DriverDesc")
                                desc = str(d or "").strip()
                            except OSError:
                                continue
                            if not desc or desc in seen:
                                continue
                            seen.add(desc)
                            try:
                                v, _ = winreg.QueryValueEx(sk, "DriverVersion")
                                ver = str(v or "").strip()
                            except OSError:
                                pass
                            result[bucket].append({"name": desc, "driver_version": ver})
                    except OSError:
                        continue
        except OSError:
            continue
    return result


def run_initial_environment_check(force_rescan: bool = False) -> dict[str, Any]:
    """Executa a verificação inicial completa da Fase 6."""
    pc_profile = get_or_scan_pc_profile(force_rescan=force_rescan)
    internet = check_internet_connection()
    winget = get_winget_status()
    mobo = detect_motherboard_and_bios()
    periph = detect_hardware_drivers_summary()

    return {
        "os": pc_profile.get("os", {}),
        "cpu": pc_profile.get("cpu", {}),
        "gpus": pc_profile.get("gpus", []),
        "memory": pc_profile.get("memory", {}),
        "disks": pc_profile.get("disks", {}),
        "motherboard": mobo,
        "devices": periph,
        "internet": internet,
        "winget": winget,
        "is_admin": is_admin(),
        "can_create_restore_point": is_admin(),
    }
