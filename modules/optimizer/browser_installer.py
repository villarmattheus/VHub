"""Instalador silencioso de navegadores via WinGet oficial (pós-formatação)."""

from __future__ import annotations

import logging
import shutil
import sys
from typing import Any

from core.privileges import is_admin
from modules.system_actions import run_silent

logger = logging.getLogger("vhub.optimizer.browsers")

BROWSER_CATALOG: list[dict[str, str]] = [
    {
        "id": "none",
        "name": "Não instalar navegador agora",
        "winget_id": "",
        "short": "—",
    },
    {
        "id": "chrome",
        "name": "Google Chrome",
        "winget_id": "Google.Chrome",
        "short": "C",
    },
    {
        "id": "firefox",
        "name": "Mozilla Firefox",
        "winget_id": "Mozilla.Firefox",
        "short": "F",
    },
    {
        "id": "brave",
        "name": "Brave Browser",
        "winget_id": "Brave.Brave",
        "short": "B",
    },
    {
        "id": "operagx",
        "name": "Opera GX",
        "winget_id": "Opera.OperaGX",
        "short": "GX",
    },
]

_BROWSERS_BY_ID: dict[str, dict[str, str]] = {b["id"]: b for b in BROWSER_CATALOG}


def list_browsers() -> list[dict[str, str]]:
    return list(BROWSER_CATALOG)


def install_browser(browser_id: str, dry_run: bool = True) -> dict[str, Any]:
    """Instala (ou simula) um navegador oficial silenciosamente via WinGet."""
    clean_id = (browser_id or "none").strip().lower()
    if clean_id == "none":
        return {"ok": True, "skipped": True, "browser_id": "none"}

    browser = _BROWSERS_BY_ID.get(clean_id)
    if not browser:
        return {"ok": False, "error": f"Navegador desconhecido: {browser_id}"}

    if sys.platform != "win32":
        return {"ok": False, "error": "Instalação disponível apenas no Windows."}

    if dry_run:
        return {
            "ok": True,
            "dry_run": True,
            "browser_id": clean_id,
            "name": browser["name"],
            "message": f"Simulação: winget install --id {browser['winget_id']} -e --silent",
        }

    if not is_admin():
        return {"ok": False, "error": "Instalar navegador exige privilégio de Administrador."}

    winget_path = shutil.which("winget")
    if not winget_path:
        return {"ok": False, "error": "WinGet não encontrado neste computador."}

    logger.info("Instalando navegador %s (%s) silenciosamente...", browser["name"], browser["winget_id"])
    res = run_silent(
        [
            winget_path,
            "install",
            "--id",
            browser["winget_id"],
            "-e",
            "--silent",
            "--accept-package-agreements",
            "--accept-source-agreements",
        ],
        timeout=300.0,
    )
    data = res.to_dict()
    data["browser_id"] = clean_id
    data["name"] = browser["name"]
    return data
