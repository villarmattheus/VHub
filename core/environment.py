"""Verificação segura do ambiente Windows (versão, Admin, Winget, WebView2)."""

from __future__ import annotations

import logging
import platform
import shutil
import subprocess
import sys
from typing import Any

from core.paths import get_app_data_dir, get_logs_dir
from core.privileges import is_admin

logger = logging.getLogger("vhub.env")

CREATE_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0


def detect_windows_edition() -> dict[str, Any]:
    """Identifica se o sistema é Windows 10 ou Windows 11 pelo número de build."""
    build = 0
    if sys.platform == "win32":
        try:
            build = sys.getwindowsversion().build
        except Exception:
            build = 0
    os_label = "Windows 11" if build >= 22000 else ("Windows 10" if build >= 10240 else platform.system())
    return {
        "os_label": os_label,
        "build": build,
        "release": platform.release(),
        "arch": platform.machine(),
    }


def check_winget_available() -> bool:
    """Verifica se o Winget oficial está disponível (sem shell=True)."""
    winget_path = shutil.which("winget")
    if not winget_path:
        return False
    try:
        proc = subprocess.run(
            [winget_path, "--version"],
            capture_output=True,
            text=True,
            timeout=5,
            shell=False,
            creationflags=CREATE_NO_WINDOW,
        )
        return proc.returncode == 0
    except Exception as exc:
        logger.warning("Winget indisponível na verificação: %s", exc)
        return False


def get_environment_report() -> dict[str, Any]:
    win = detect_windows_edition()
    return {
        "os_label": win["os_label"],
        "build": win["build"],
        "arch": win["arch"],
        "python": platform.python_version(),
        "is_admin": is_admin(),
        "winget_available": check_winget_available(),
        "data_dir": str(get_app_data_dir()),
        "logs_dir": str(get_logs_dir()),
    }
