"""Gerenciador de Armazenamento (TRIM e Pagefile) — somente leitura + ReTRIM seguro."""

from __future__ import annotations

import logging
import re
import sys
from typing import Any

from core.privileges import is_admin
from modules.system_actions import run_powershell_silent, run_silent

if sys.platform == "win32":
    import winreg

logger = logging.getLogger("vhub.optimizer.storage")


def get_trim_status() -> dict[str, Any]:
    """Consulta o status do TRIM via fsutil (0=ativo, 1=desativado)."""
    if sys.platform != "win32":
        return {"ok": False, "enabled": None, "raw": ""}
    res = run_silent(["fsutil.exe", "behavior", "query", "DisableDeleteNotify"], timeout=10.0)
    raw = (res.stdout or "").strip()
    m = re.search(r"NTFS DisableDeleteNotify\s*=\s*(\d)", raw, re.IGNORECASE)
    if not m:
        m = re.search(r"=\s*(\d)", raw)
    if not m:
        return {"ok": res.ok, "enabled": None, "raw": raw}
    code = int(m.group(1))
    return {
        "ok": True,
        "enabled": code == 0,
        "raw": raw,
    }


def get_pagefile_status() -> dict[str, Any]:
    """Lê a configuração atual do Pagefile (preservando gerenciamento automático como padrão)."""
    if sys.platform != "win32":
        return {"auto_managed": None, "entries": []}
    try:
        with winreg.OpenKey(
            winreg.HKEY_LOCAL_MACHINE,
            r"SYSTEM\CurrentControlSet\Control\Session Manager\Memory Management",
            0,
            winreg.KEY_READ,
        ) as key:
            val, _ = winreg.QueryValueEx(key, "PagingFiles")
            entries = list(val) if isinstance(val, list) else ([str(val)] if val else [])
            auto = any("?:\\pagefile.sys" in str(e).lower() for e in entries)
            return {
                "auto_managed": auto,
                "entries": [str(e) for e in entries],
            }
    except OSError:
        return {"auto_managed": None, "entries": []}


def run_drive_retrim(drive_letter: str = "C", dry_run: bool = True) -> dict[str, Any]:
    """Executa ReTRIM seguro em um volume SSD/NVMe (nunca desfragmenta SSD)."""
    letter = (drive_letter or "C").strip().upper().rstrip(":\\")
    if len(letter) != 1 or not letter.isalpha():
        return {"ok": False, "error": f"Letra de unidade inválida: {drive_letter}"}
    if not dry_run and not is_admin():
        return {"ok": False, "error": "Executar ReTRIM exige privilégio de Administrador."}
    if dry_run:
        return {"ok": True, "dry_run": True, "message": f"Simulação: Optimize-Volume -DriveLetter {letter} -ReTrim"}
    res = run_powershell_silent(f"Optimize-Volume -DriveLetter '{letter}' -ReTrim", timeout=120.0)
    data = res.to_dict()
    data["drive_letter"] = letter
    return data
