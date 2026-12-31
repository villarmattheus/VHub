"""Central de Drivers e Atualizações (Fase 6 — Etapa 7).

Regras absolutas:
- Nunca inventa versões disponíveis de drivers. Quando não há confirmação oficial
  confiável, retorna 'Verificar no site oficial' (UpdateStatus.CHECK_OFFICIAL_SITE).
- Nunca atualiza BIOS automaticamente (apenas identifica e avisa).
- Separa claramente atualizações de programas (WinGet) de drivers de hardware.
- Já inclui `vendor_theme` ('amd', 'intel', 'nvidia', etc.) para a futura passada visual.
"""

from __future__ import annotations

import logging
import re
import subprocess
from typing import Any

from core.environment import check_winget_available
from modules.post_install.contracts import UpdateStatus
from modules.post_install.environment_check import (
    detect_hardware_drivers_summary,
    detect_motherboard_and_bios,
)
from modules.post_install.winget_client import CREATE_NO_WINDOW, is_valid_winget_id
from modules.scanner import get_or_scan_pc_profile

logger = logging.getLogger("vhub.post_install.drivers")

_VENDOR_URLS: dict[str, str] = {
    "amd": "https://www.amd.com/en/support",
    "nvidia": "https://www.nvidia.com/en-us/drivers/",
    "intel": "https://www.intel.com/content/www/us/en/support/detect.html",
    "gigabyte": "https://www.gigabyte.com/Support",
    "asus": "https://www.asus.com/support/",
    "msi": "https://www.msi.com/support",
    "asrock": "https://www.asrock.com/support/",
    "dell": "https://www.dell.com/support/home/",
    "lenovo": "https://pcsupport.lenovo.com/",
    "hp": "https://support.hp.com/",
    "acer": "https://www.acer.com/support",
    "realtek": "https://www.realtek.com/Download/Index?cate_id=193",
}


def _detect_vendor(text: str) -> str:
    low = (text or "").lower()
    if "amd" in low or "radeon" in low or "ryzen" in low:
        return "amd"
    if "nvidia" in low or "geforce" in low or "rtx" in low or "gtx" in low:
        return "nvidia"
    if "intel" in low or "core(" in low or "arc " in low:
        return "intel"
    for key in ("gigabyte", "asus", "msi", "asrock", "dell", "lenovo", "hp", "acer", "realtek"):
        if key in low:
            return key
    return "generic"


def get_drivers_overview(force_rescan: bool = False) -> dict[str, Any]:
    """Reúne hardware detectado e links oficiais (sem inventar versões novas)."""
    profile = get_or_scan_pc_profile(force_rescan=bool(force_rescan))
    mobo = detect_motherboard_and_bios()
    hw_summary = detect_hardware_drivers_summary()

    entries: list[dict[str, Any]] = []

    # 1. CPU / Chipset
    cpu = profile.get("cpu") or {}
    cpu_name = str(cpu.get("name") or "Processador não identificado")
    cpu_vendor = _detect_vendor(cpu_name)
    entries.append(
        {
            "id": "cpu_chipset",
            "group": "CPU / Chipset",
            "name": cpu_name,
            "vendor_theme": cpu_vendor,
            "current_version": "Gerenciado pelo chipset/OS",
            "available_version": "—",
            "status": UpdateStatus.CHECK_OFFICIAL_SITE.value,
            "status_label": "Verificar no site oficial",
            "official_url": _VENDOR_URLS.get(cpu_vendor, "https://support.microsoft.com/windows"),
            "warning": "",
        }
    )

    # 2. GPU(s)
    gpus = profile.get("gpus") if isinstance(profile.get("gpus"), list) else []
    if gpus:
        for idx, gpu in enumerate(gpus):
            if not isinstance(gpu, dict):
                continue
            g_name = str(gpu.get("name") or f"GPU #{idx + 1}")
            g_vendor = _detect_vendor(f"{gpu.get('vendor') or ''} {g_name}")
            g_ver = str(gpu.get("driver_version") or "Versão não informada")
            entries.append(
                {
                    "id": f"gpu_{idx}",
                    "group": "Placa de Vídeo (GPU)",
                    "name": g_name,
                    "vendor_theme": g_vendor,
                    "current_version": g_ver,
                    "available_version": "—",
                    "status": UpdateStatus.CHECK_OFFICIAL_SITE.value,
                    "status_label": "Verificar no site oficial",
                    "official_url": _VENDOR_URLS.get(g_vendor, "https://support.microsoft.com/windows"),
                    "warning": "",
                }
            )
    else:
        entries.append(
            {
                "id": "gpu_none",
                "group": "Placa de Vídeo (GPU)",
                "name": "GPU não identificada",
                "vendor_theme": "generic",
                "current_version": "—",
                "available_version": "—",
                "status": UpdateStatus.DEVICE_NOT_IDENTIFIED.value,
                "status_label": "Dispositivo não identificado",
                "official_url": "",
                "warning": "",
            }
        )

    # 3. Placa-mãe / BIOS (nunca atualiza BIOS automaticamente!)
    mobo_man = str(mobo.get("manufacturer") or "").strip()
    mobo_prod = str(mobo.get("product") or "").strip()
    mobo_name = f"{mobo_man} {mobo_prod}".strip() or "Placa-mãe não identificada"
    mobo_vendor = _detect_vendor(mobo_name)
    bios_ver = str(mobo.get("bios_version") or "—")
    bios_date = str(mobo.get("bios_date") or "").strip()
    bios_label = f"BIOS {bios_ver}" + (f" ({bios_date})" if bios_date else "")
    entries.append(
        {
            "id": "motherboard_bios",
            "group": "Placa-mãe / BIOS",
            "name": mobo_name,
            "vendor_theme": mobo_vendor,
            "current_version": bios_label,
            "available_version": "—",
            "status": UpdateStatus.CHECK_OFFICIAL_SITE.value,
            "status_label": "Verificar no site oficial",
            "official_url": _VENDOR_URLS.get(mobo_vendor, ""),
            "warning": "Nunca atualize a BIOS automaticamente pelo VHub. Use apenas o site oficial do fabricante.",
        }
    )

    # 4. Rede / Áudio / Bluetooth (contagem e orientação oficial)
    net_raw = hw_summary.get("network")
    aud_raw = hw_summary.get("audio")
    bt_raw = hw_summary.get("bluetooth")
    net_count = len(net_raw) if isinstance(net_raw, list) else int((net_raw or {}).get("count") or 0)
    aud_count = len(aud_raw) if isinstance(aud_raw, list) else int((aud_raw or {}).get("count") or 0)
    bt_count = len(bt_raw) if isinstance(bt_raw, list) else int((bt_raw or {}).get("count") or 0)
    entries.append(
        {
            "id": "network_audio_bt",
            "group": "Rede, Áudio e Bluetooth",
            "name": f"{net_count} adaptador(es) de rede • {aud_count} dispositivo(s) de áudio • {bt_count} Bluetooth",
            "vendor_theme": mobo_vendor if mobo_vendor != "generic" else "realtek",
            "current_version": "Drivers do fabricante / Windows Update",
            "available_version": "—",
            "status": UpdateStatus.CHECK_OFFICIAL_SITE.value,
            "status_label": "Verificar no site oficial",
            "official_url": _VENDOR_URLS.get(mobo_vendor, _VENDOR_URLS["realtek"]),
            "warning": "",
        }
    )

    return {
        "ok": True,
        "windows_update_note": "Para drivers genéricos e de sistema, você também pode conferir o Windows Update.",
        "entries": entries,
    }


def check_winget_upgrades(timeout: int = 35) -> dict[str, Any]:
    """Consulta atualizações disponíveis para aplicativos instalados via WinGet."""
    if not check_winget_available():
        return {
            "ok": False,
            "status": UpdateStatus.QUERY_UNAVAILABLE.value,
            "error": "WinGet não está disponível neste computador.",
            "upgrades": [],
        }

    try:
        proc = subprocess.run(
            [
                "winget",
                "upgrade",
                "--source",
                "winget",
                "--accept-source-agreements",
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            creationflags=CREATE_NO_WINDOW,
        )
    except Exception as exc:
        return {
            "ok": False,
            "status": UpdateStatus.QUERY_UNAVAILABLE.value,
            "error": f"Falha ao consultar WinGet: {exc}",
            "upgrades": [],
        }

    lines = (proc.stdout or "").splitlines()
    sep_idx = -1
    for i, line in enumerate(lines):
        if line.strip().startswith("---") and len(line.strip()) >= 10:
            sep_idx = i
            break

    if sep_idx == -1:
        return {
            "ok": True,
            "status": UpdateStatus.UP_TO_DATE.value,
            "upgrades": [],
        }

    header = lines[sep_idx - 1] if sep_idx > 0 else ""
    id_pos = header.find("Id")
    ver_pos = header.find("Version")
    avail_pos = header.find("Available")
    if id_pos < 0 or ver_pos < 0 or avail_pos < 0:
        # Fallback simples caso idioma do cabeçalho varie
        upgrades: list[dict[str, str]] = []
        for line in lines[sep_idx + 1 :]:
            s = line.strip()
            if not s or "upgrades available" in s.lower() or "atualiza" in s.lower():
                continue
            parts = re.split(r"\s{2,}", s)
            if len(parts) >= 4 and is_valid_winget_id(parts[1]):
                upgrades.append(
                    {
                        "name": parts[0].strip(),
                        "id": parts[1].strip(),
                        "current_version": parts[2].strip(),
                        "available_version": parts[3].strip(),
                        "source": "winget",
                    }
                )
        return {"ok": True, "status": UpdateStatus.UPDATE_AVAILABLE.value if upgrades else UpdateStatus.UP_TO_DATE.value, "upgrades": upgrades}

    upgrades = []
    for line in lines[sep_idx + 1 :]:
        if not line.strip() or len(line) < avail_pos:
            continue
        name = line[:id_pos].strip()
        pkg_id = line[id_pos:ver_pos].strip().split()[0] if line[id_pos:ver_pos].strip() else ""
        cur_ver = line[ver_pos:avail_pos].strip()
        rest = line[avail_pos:].strip().split()
        avail_ver = rest[0] if rest else ""
        if pkg_id and is_valid_winget_id(pkg_id):
            upgrades.append(
                {
                    "name": name or pkg_id,
                    "id": pkg_id,
                    "current_version": cur_ver or "—",
                    "available_version": avail_ver or "—",
                    "source": "winget",
                }
            )

    return {
        "ok": True,
        "status": UpdateStatus.UPDATE_AVAILABLE.value if upgrades else UpdateStatus.UP_TO_DATE.value,
        "upgrades": upgrades,
    }
