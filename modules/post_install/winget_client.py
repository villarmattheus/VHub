"""Wrapper seguro e isolado para chamadas oficiais ao WinGet (sem shell=True)."""

from __future__ import annotations

import logging
import re
import subprocess
from typing import Any

from core.environment import check_winget_available

logger = logging.getLogger("vhub.post_install.winget_client")

CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

# Códigos de saída documentados do Windows Installer / WinGet
RC_SUCCESS = 0
RC_REBOOT_REQUIRED = 3010
RC_REBOOT_INITIATED = 1641
RC_WINGET_ALREADY_INSTALLED = -1978335189  # 0x8A15002B
RC_WINGET_NO_MATCH = -1978335212  # 0x8A150014

_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._+-]{1,127}$")


def is_valid_winget_id(winget_id: str) -> bool:
    """Garante formato estrito de ID WinGet antes de montar argumentos."""
    return bool(winget_id and _ID_PATTERN.match(winget_id))


def _tail(text: str | None, max_chars: int = 500) -> str:
    clean = (text or "").strip()
    if len(clean) <= max_chars:
        return clean
    return clean[-max_chars:]


def get_winget_ready() -> bool:
    return bool(check_winget_available())


def list_installed_winget_ids(timeout: int = 30) -> set[str]:
    """Consulta rápida dos IDs instalados via fonte oficial 'winget'."""
    if not get_winget_ready():
        return set()
    try:
        proc = subprocess.run(
            [
                "winget",
                "list",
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
        if proc.returncode != 0:
            return set()
        found: set[str] = set()
        for line in (proc.stdout or "").splitlines():
            # Extrai tokens com cara de ID (Publisher.Package) presentes na linha
            for match in re.findall(r"\b[A-Za-z0-9][A-Za-z0-9_-]*\.[A-Za-z0-9._+-]+\b", line):
                found.add(match)
        return found
    except Exception as exc:
        logger.debug("Não foi possível listar pacotes WinGet instalados: %s", exc)
        return set()


def _list_registry_display_names() -> set[str]:
    """Lê DisplayName das chaves nativas de desinstalação do Windows (rápido e offline)."""
    names: set[str] = set()
    try:
        import winreg
    except ImportError:
        return names

    locations = [
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
    ]
    for hive, subkey in locations:
        try:
            with winreg.OpenKey(hive, subkey) as root:
                count = winreg.QueryInfoKey(root)[0]
                for idx in range(count):
                    try:
                        child_name = winreg.EnumKey(root, idx)
                        with winreg.OpenKey(root, child_name) as child:
                            val, _ = winreg.QueryValueEx(child, "DisplayName")
                            if isinstance(val, str) and val.strip():
                                names.add(val.strip().lower())
                    except OSError:
                        continue
        except OSError:
            continue
    return names


def _matches_display_name(app_name: str, registry_names: set[str]) -> bool:
    """Verifica correspondência conservadora do nome do catálogo no Registro."""
    base = re.sub(r"\s*\(.*?\)\s*", " ", app_name).strip().lower()
    if len(base) < 3:
        return False
    # Correspondência exata ou prefixo seguido de espaço/versão (evita falso positivo tipo 'Git' vs 'Logitech')
    pattern = re.compile(rf"^{re.escape(base)}(?:$|[\s\-_v\d])")
    return any(pattern.match(rn) for rn in registry_names)


def detect_installed_catalog_ids(catalog: dict[str, Any] | None = None) -> list[str]:
    """Retorna os IDs internos do catálogo que já estão instalados neste PC."""
    from modules.post_install.catalog import load_catalog

    cat = catalog if catalog is not None else load_catalog()
    items = cat.get("items", []) if isinstance(cat, dict) else []
    winget_ids = {w.lower() for w in list_installed_winget_ids(timeout=25)}
    reg_names = _list_registry_display_names()

    installed: list[str] = []
    for entry in items:
        if not isinstance(entry, dict):
            continue
        item_id = str(entry.get("id") or "").strip()
        if not item_id:
            continue
        wg_id = str(entry.get("winget_id_candidate") or "").strip().lower()
        name = str(entry.get("name") or "").strip()
        if (wg_id and wg_id in winget_ids) or (name and _matches_display_name(name, reg_names)):
            installed.append(item_id)

    # Detecta também os apps oficiais de GPU (AMD / NVIDIA / Intel) pelos executáveis reais
    try:
        from modules.post_install.drivers import _find_gpu_vendor_app

        gpu_app_map = {
            "amd": "amd_software",
            "nvidia": "nvidia_app",
            "intel": "intel_graphics_app",
        }
        for vendor, item_id in gpu_app_map.items():
            _, exe_path = _find_gpu_vendor_app(vendor)
            if exe_path and item_id not in installed:
                installed.append(item_id)
    except Exception:
        pass

    return sorted(installed)


def install_package_silent(winget_id: str, timeout: int = 300) -> dict[str, Any]:
    """Instala um pacote oficial pelo ID exato do WinGet em modo silencioso."""
    clean_id = str(winget_id or "").strip()
    if not is_valid_winget_id(clean_id):
        return {
            "ok": False,
            "returncode": None,
            "already_installed": False,
            "requires_reboot": False,
            "stdout_tail": "",
            "stderr_tail": "",
            "error": f"ID WinGet inválido bloqueado: '{clean_id}'.",
        }

    if not get_winget_ready():
        return {
            "ok": False,
            "returncode": None,
            "already_installed": False,
            "requires_reboot": False,
            "stdout_tail": "",
            "stderr_tail": "",
            "error": "WinGet não está disponível neste computador.",
        }

    cmd = [
        "winget",
        "install",
        "--id",
        clean_id,
        "--exact",
        "--source",
        "winget",
        "--silent",
        "--accept-package-agreements",
        "--accept-source-agreements",
        "--disable-interactivity",
    ]
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            creationflags=CREATE_NO_WINDOW,
        )
        rc = proc.returncode
        out_tail = _tail(proc.stdout)
        err_tail = _tail(proc.stderr)
        combined = f"{out_tail}\n{err_tail}".lower()

        if rc == RC_SUCCESS:
            return {
                "ok": True,
                "returncode": rc,
                "already_installed": "already installed" in combined or "já instalado" in combined,
                "requires_reboot": False,
                "stdout_tail": out_tail,
                "stderr_tail": err_tail,
                "error": "",
            }
        if rc in (RC_REBOOT_REQUIRED, RC_REBOOT_INITIATED):
            return {
                "ok": True,
                "returncode": rc,
                "already_installed": False,
                "requires_reboot": True,
                "stdout_tail": out_tail,
                "stderr_tail": err_tail,
                "error": "",
            }
        if rc == RC_WINGET_ALREADY_INSTALLED or "no applicable upgrade" in combined or "already installed" in combined:
            return {
                "ok": True,
                "returncode": rc,
                "already_installed": True,
                "requires_reboot": False,
                "stdout_tail": out_tail,
                "stderr_tail": err_tail,
                "error": "",
            }
        if rc == RC_WINGET_NO_MATCH:
            return {
                "ok": False,
                "returncode": rc,
                "already_installed": False,
                "requires_reboot": False,
                "stdout_tail": out_tail,
                "stderr_tail": err_tail,
                "error": f"Pacote '{clean_id}' não encontrado na fonte oficial WinGet.",
            }
        return {
            "ok": False,
            "returncode": rc,
            "already_installed": False,
            "requires_reboot": False,
            "stdout_tail": out_tail,
            "stderr_tail": err_tail,
            "error": err_tail or out_tail or f"WinGet retornou código {rc}.",
        }
    except subprocess.TimeoutExpired:
        return {
            "ok": False,
            "returncode": None,
            "already_installed": False,
            "requires_reboot": False,
            "stdout_tail": "",
            "stderr_tail": "",
            "error": f"Tempo limite ({timeout}s) excedido ao instalar '{clean_id}'.",
        }
    except Exception as exc:
        return {
            "ok": False,
            "returncode": None,
            "already_installed": False,
            "requires_reboot": False,
            "stdout_tail": "",
            "stderr_tail": "",
            "error": str(exc),
        }


def upgrade_package_silent(winget_id: str, timeout: int = 300) -> dict[str, Any]:
    """Atualiza um pacote oficial pelo ID exato do WinGet em modo silencioso."""
    clean_id = str(winget_id or "").strip()
    if not is_valid_winget_id(clean_id):
        return {"ok": False, "returncode": None, "error": f"ID WinGet inválido bloqueado: '{clean_id}'."}
    if not get_winget_ready():
        return {"ok": False, "returncode": None, "error": "WinGet não está disponível neste computador."}

    cmd = [
        "winget",
        "upgrade",
        "--id",
        clean_id,
        "--exact",
        "--source",
        "winget",
        "--silent",
        "--accept-package-agreements",
        "--accept-source-agreements",
        "--disable-interactivity",
    ]
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            creationflags=CREATE_NO_WINDOW,
        )
        rc = proc.returncode
        out_tail = _tail(proc.stdout)
        err_tail = _tail(proc.stderr)
        if rc in (RC_SUCCESS, RC_REBOOT_REQUIRED, RC_REBOOT_INITIATED, RC_WINGET_ALREADY_INSTALLED):
            return {
                "ok": True,
                "returncode": rc,
                "requires_reboot": rc in (RC_REBOOT_REQUIRED, RC_REBOOT_INITIATED),
                "message": "Atualizado (reinicialização recomendada)."
                if rc in (RC_REBOOT_REQUIRED, RC_REBOOT_INITIATED)
                else "Atualização concluída!",
            }
        return {
            "ok": False,
            "returncode": rc,
            "error": err_tail or out_tail or f"WinGet retornou código {rc}.",
        }
    except subprocess.TimeoutExpired:
        return {"ok": False, "returncode": None, "error": f"Tempo limite ({timeout}s) excedido ao atualizar '{clean_id}'."}
    except Exception as exc:
        return {"ok": False, "returncode": None, "error": str(exc)}
