"""Verificação e instalação silenciosa do driver PawnIO (necessário para CPU °C)."""

from __future__ import annotations

import logging
import shutil
import subprocess
import sys
from typing import Any

from core.privileges import is_admin

if sys.platform == "win32":
    import winreg

logger = logging.getLogger("vhub.scanner.driver_setup")

CREATE_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0
PAWNIO_WINGET_ID = "namazso.PawnIO"


def is_pawnio_installed() -> bool:
    """Verifica se o driver PawnIO está registrado nos serviços do Windows."""
    if sys.platform != "win32":
        return False
    try:
        with winreg.OpenKey(
            winreg.HKEY_LOCAL_MACHINE,
            r"SYSTEM\CurrentControlSet\Services\PawnIO",
            0,
            winreg.KEY_READ,
        ):
            return True
    except OSError:
        return False


def ensure_pawnio_installed() -> dict[str, Any]:
    """Garante que o driver PawnIO esteja instalado (instala via WinGet se Admin)."""
    if sys.platform != "win32":
        return {"ok": False, "installed": False, "error": "Disponível apenas no Windows."}

    if is_pawnio_installed():
        return {"ok": True, "installed": True, "already_installed": True}

    if not is_admin():
        return {
            "ok": False,
            "installed": False,
            "error": "Privilégio de Administrador necessário para instalar o driver PawnIO.",
        }

    winget_path = shutil.which("winget")
    if not winget_path:
        return {
            "ok": False,
            "installed": False,
            "error": "WinGet não encontrado para instalar o driver PawnIO.",
        }

    logger.info("Instalando driver PawnIO silenciosamente via WinGet...")
    try:
        proc = subprocess.run(
            [
                winget_path,
                "install",
                "--id",
                PAWNIO_WINGET_ID,
                "-e",
                "--silent",
                "--accept-package-agreements",
                "--accept-source-agreements",
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=120,
            shell=False,
            creationflags=CREATE_NO_WINDOW,
        )
        installed_now = is_pawnio_installed()
        if proc.returncode == 0 or installed_now:
            logger.info("Driver PawnIO instalado com sucesso.")
            return {"ok": True, "installed": True, "already_installed": False}
        return {
            "ok": False,
            "installed": False,
            "error": (proc.stderr or proc.stdout or f"WinGet retornou código {proc.returncode}").strip(),
        }
    except Exception as exc:
        logger.exception("Falha ao instalar PawnIO: %s", exc)
        return {"ok": False, "installed": False, "error": str(exc)}
