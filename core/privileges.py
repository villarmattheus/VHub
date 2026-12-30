"""Controle de privilégios UAC (Hub sem Admin vs. Otimizador elevado)."""

from __future__ import annotations

import ctypes
import logging
import sys
from pathlib import Path

from core.paths import PROJECT_ROOT

logger = logging.getLogger("vhub.privileges")


def is_admin() -> bool:
    """Retorna True se o processo atual estiver rodando como Administrador."""
    if sys.platform != "win32":
        return False
    try:
        shell32 = ctypes.WinDLL("shell32", use_last_error=True)
        shell32.IsUserAnAdmin.argtypes = []
        shell32.IsUserAnAdmin.restype = ctypes.c_bool
        return bool(shell32.IsUserAnAdmin())
    except Exception:
        return False


def launch_optimizer_elevated() -> dict[str, object]:
    """Abre a janela separada de Otimização solicitando elevação UAC do Windows."""
    if sys.platform != "win32":
        return {"ok": False, "error": "Elevação UAC disponível apenas no Windows."}

    if getattr(sys, "frozen", False):
        # Executável empacotado (ex.: PyInstaller): eleva o próprio .exe com --optimizer
        exe_path = Path(sys.executable)
        executable = str(exe_path)
        params = "--optimizer"
        work_dir = str(exe_path.parent)
    else:
        main_script = Path(PROJECT_ROOT) / "main.py"
        if not main_script.exists():
            return {"ok": False, "error": "Arquivo main.py não encontrado."}

        # Usa pythonw.exe se existir ao lado do python.exe para evitar abrir console preto extra
        python_exe = Path(sys.executable)
        pythonw_exe = python_exe.with_name("pythonw.exe")
        executable = str(pythonw_exe if pythonw_exe.exists() else python_exe)
        params = f'"{main_script}" --optimizer'
        work_dir = str(PROJECT_ROOT)

    try:
        shell32 = ctypes.WinDLL("shell32", use_last_error=True)
        shell32.ShellExecuteW.argtypes = [
            ctypes.c_void_p,
            ctypes.c_wchar_p,
            ctypes.c_wchar_p,
            ctypes.c_wchar_p,
            ctypes.c_wchar_p,
            ctypes.c_int,
        ]
        shell32.ShellExecuteW.restype = ctypes.c_void_p

        result = shell32.ShellExecuteW(
            None,
            "runas",
            executable,
            params,
            work_dir,
            1,
        )
        # ShellExecuteW retorna > 32 em caso de sucesso
        if not result or int(result) <= 32:
            logger.warning("Elevação UAC cancelada ou recusada (código=%s)", result)
            return {
                "ok": False,
                "error": "Permissão de Administrador cancelada pelo usuário.",
            }
        logger.info("Processo separado de Otimização iniciado com UAC.")
        return {"ok": True}
    except Exception as exc:
        logger.exception("Erro ao abrir Otimização elevada: %s", exc)
        return {"ok": False, "error": f"Erro ao solicitar UAC: {exc}"}
