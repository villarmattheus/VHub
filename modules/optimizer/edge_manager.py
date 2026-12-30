"""Gerenciador do navegador Microsoft Edge — preserva o WebView2 Runtime intacto.

Importante:
- Apenas o navegador (`Microsoft\\Edge\\Application`) é inspecionado/removido.
- `Microsoft\\EdgeWebView\\Application` (WebView2 Runtime) NUNCA é tocado,
  pois o próprio VHub e outros aplicativos dependem dele.
"""

from __future__ import annotations

import logging
import os
import shutil
import sys
from pathlib import Path
from typing import Any

from core.privileges import is_admin
from modules.system_actions import run_silent

logger = logging.getLogger("vhub.optimizer.edge")


def _find_edge_browser_installer() -> tuple[Path | None, str]:
    """Localiza o setup.exe oficial do navegador Edge (NÃO do WebView2)."""
    if sys.platform != "win32":
        return None, ""

    candidates = [
        Path(os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)")) / "Microsoft" / "Edge" / "Application",
        Path(os.environ.get("PROGRAMFILES", r"C:\Program Files")) / "Microsoft" / "Edge" / "Application",
    ]
    for app_dir in candidates:
        if not app_dir.exists():
            continue
        versions = [d for d in app_dir.iterdir() if d.is_dir() and d.name[0].isdigit()]
        versions.sort(key=lambda p: p.name, reverse=True)
        for ver_dir in versions:
            setup_exe = ver_dir / "Installer" / "setup.exe"
            if setup_exe.exists():
                return setup_exe, ver_dir.name
    return None, ""


def get_edge_status() -> dict[str, Any]:
    """Verifica separadamente se o navegador Edge e o WebView2 Runtime estão instalados."""
    setup_exe, version = _find_edge_browser_installer()
    wv_dir = Path(os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)")) / "Microsoft" / "EdgeWebView" / "Application"
    webview2_present = wv_dir.exists()
    return {
        "browser_installed": setup_exe is not None,
        "browser_version": version,
        "installer_path": str(setup_exe) if setup_exe else "",
        "webview2_installed": webview2_present,
    }


def uninstall_edge_browser(dry_run: bool = True) -> dict[str, Any]:
    """Desinstala APENAS o navegador Microsoft Edge (preserva WebView2 Runtime)."""
    status = get_edge_status()
    if not status["browser_installed"]:
        return {
            "ok": True,
            "already_removed": True,
            "webview2_installed": status["webview2_installed"],
            "message": "Navegador Microsoft Edge já não está instalado.",
        }

    if dry_run:
        return {
            "ok": True,
            "dry_run": True,
            "browser_version": status["browser_version"],
            "webview2_installed": status["webview2_installed"],
            "message": (
                f"Simulação: remover Edge {status['browser_version']} via setup.exe "
                "(WebView2 Runtime será mantido intacto)."
            ),
        }

    if not is_admin():
        return {"ok": False, "error": "Remover o Microsoft Edge exige privilégio de Administrador."}

    setup_exe = Path(status["installer_path"])
    # Garante que nunca aponte para EdgeWebView
    if "edgewebview" in str(setup_exe).lower():
        return {"ok": False, "error": "Bloqueado por segurança: caminho aponta para WebView2."}

    logger.info("Removendo apenas o navegador Microsoft Edge (%s)...", status["browser_version"])
    res = run_silent(
        [
            str(setup_exe),
            "--uninstall",
            "--system-level",
            "--verbose-logging",
            "--force-uninstall",
        ],
        timeout=180.0,
    )
    after = get_edge_status()
    ok = (not after["browser_installed"]) or res.ok
    return {
        "ok": ok,
        "dry_run": False,
        "removed": not after["browser_installed"],
        "webview2_installed": after["webview2_installed"],
        "returncode": res.returncode,
        "error": "" if ok else (res.error or res.stderr or "Falha ao remover Edge."),
    }


def reinstall_edge_browser(dry_run: bool = True) -> dict[str, Any]:
    """Reinstala o navegador Microsoft Edge oficialmente via WinGet."""
    if dry_run:
        return {
            "ok": True,
            "dry_run": True,
            "message": "Simulação: winget install --id Microsoft.Edge -e --silent",
        }
    if not is_admin():
        return {"ok": False, "error": "Reinstalar o Microsoft Edge exige privilégio de Administrador."}
    winget = shutil.which("winget")
    if not winget:
        return {"ok": False, "error": "WinGet não encontrado."}
    res = run_silent(
        [
            winget,
            "install",
            "--id",
            "Microsoft.Edge",
            "-e",
            "--silent",
            "--accept-package-agreements",
            "--accept-source-agreements",
        ],
        timeout=300.0,
    )
    return res.to_dict()
