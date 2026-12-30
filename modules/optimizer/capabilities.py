"""Capability Detector real do Windows (SO, build, UBR, energia, segurança e hardware).

Regra de segurança:
  Quando uma capacidade não puder ser confirmada com segurança, retorna `None`
  ("desconhecido"), para que o Optimization Core bloqueie a operação automática.
"""

from __future__ import annotations

import logging
import platform
import sys
from typing import Any

import psutil

from modules.scanner import get_or_scan_pc_profile

if sys.platform == "win32":
    import winreg

logger = logging.getLogger("vhub.optimizer.capabilities")


def _read_reg_value(root: Any, subkey: str, name: str) -> Any:
    if sys.platform != "win32":
        return None
    try:
        with winreg.OpenKey(root, subkey, 0, winreg.KEY_READ) as key:
            val, _ = winreg.QueryValueEx(key, name)
            return val
    except OSError:
        return None


def detect_windows_identity() -> dict[str, Any]:
    """Identifica versão real do Windows, build, UBR, edição e arquitetura."""
    build = 0
    ubr = 0
    if sys.platform == "win32":
        try:
            build = int(sys.getwindowsversion().build)
        except Exception:
            build = 0
        raw_ubr = _read_reg_value(
            winreg.HKEY_LOCAL_MACHINE,
            r"SOFTWARE\Microsoft\Windows NT\CurrentVersion",
            "UBR",
        )
        if isinstance(raw_ubr, int):
            ubr = raw_ubr

    os_key = "win11" if build >= 22000 else ("win10" if build >= 10240 else "unknown")
    os_family = "Windows 11" if os_key == "win11" else ("Windows 10" if os_key == "win10" else platform.system())

    edition_id = str(
        _read_reg_value(
            winreg.HKEY_LOCAL_MACHINE,
            r"SOFTWARE\Microsoft\Windows NT\CurrentVersion",
            "EditionID",
        )
        or ""
    ).strip()
    display_version = str(
        _read_reg_value(
            winreg.HKEY_LOCAL_MACHINE,
            r"SOFTWARE\Microsoft\Windows NT\CurrentVersion",
            "DisplayVersion",
        )
        or ""
    ).strip()

    is_ltsc = "LTSC" in edition_id.upper() or "LTSB" in edition_id.upper()
    win10_eol_notice = (
        os_key == "win10" and not is_ltsc
    )

    return {
        "os_key": os_key,
        "os_family": os_family,
        "build": build,
        "ubr": ubr,
        "full_build": f"{build}.{ubr}" if ubr else str(build),
        "edition_id": edition_id,
        "display_version": display_version,
        "arch": platform.machine(),
        "is_ltsc": is_ltsc,
        "win10_eol_notice": win10_eol_notice,
    }


def detect_form_factor() -> dict[str, Any]:
    """Detecta se é notebook ou desktop com base na presença real de bateria."""
    try:
        battery = psutil.sensors_battery()
        has_battery = battery is not None
        return {
            "has_battery": has_battery,
            "form_factor": "laptop" if has_battery else "desktop",
            "on_ac_power": bool(battery.power_plugged) if battery is not None else True,
        }
    except Exception:
        return {
            "has_battery": None,
            "form_factor": "unknown",
            "on_ac_power": None,
        }


def detect_security_features() -> dict[str, Any]:
    """Verifica (somente leitura) estado básico de Secure Boot, VBS e HVCI."""
    if sys.platform != "win32":
        return {"secure_boot": None, "vbs_configured": None, "hvci_enabled": None}

    sb = _read_reg_value(
        winreg.HKEY_LOCAL_MACHINE,
        r"SYSTEM\CurrentControlSet\Control\SecureBoot\State",
        "UEFISecureBootEnabled",
    )
    vbs = _read_reg_value(
        winreg.HKEY_LOCAL_MACHINE,
        r"SYSTEM\CurrentControlSet\Control\DeviceGuard",
        "EnableVirtualizationBasedSecurity",
    )
    hvci = _read_reg_value(
        winreg.HKEY_LOCAL_MACHINE,
        r"SYSTEM\CurrentControlSet\Control\DeviceGuard\Scenarios\HypervisorEnforcedCodeIntegrity",
        "Enabled",
    )
    return {
        "secure_boot": bool(sb) if isinstance(sb, int) else None,
        "vbs_configured": bool(vbs) if isinstance(vbs, int) else None,
        "hvci_enabled": bool(hvci) if isinstance(hvci, int) else None,
    }


def detect_hags_support() -> dict[str, Any]:
    """Consulta o estado atual do HAGS (somente leitura)."""
    if sys.platform != "win32":
        return {"supported": None, "enabled": None}
    val = _read_reg_value(
        winreg.HKEY_LOCAL_MACHINE,
        r"SYSTEM\CurrentControlSet\Control\GraphicsDrivers",
        "HwSchMode",
    )
    if val is None:
        return {"supported": None, "enabled": None}
    return {"supported": True, "enabled": val == 2, "raw_value": val}


def get_system_capabilities() -> dict[str, Any]:
    """Retorna o relatório completo de capacidades reais do computador."""
    win_id = detect_windows_identity()
    form = detect_form_factor()
    sec = detect_security_features()
    hags = detect_hags_support()
    pc_profile = get_or_scan_pc_profile(force_rescan=False)

    return {
        "windows": win_id,
        "form_factor": form,
        "security": sec,
        "hags": hags,
        "pc_tier": pc_profile.get("pc_tier", "unknown"),
        "gpus": pc_profile.get("gpus", []),
        "ram_total_gb": pc_profile.get("memory", {}).get("total_gb"),
    }
