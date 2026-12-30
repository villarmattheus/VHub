"""Gerenciador de Inicialização completo (compatível com o Gerenciador de Tarefas).

Fontes suportadas:
- HKCU / HKLM Run
- HKLM WOW6432Node Run (32-bit -> StartupApproved\\Run32)
- Pastas Startup do Usuário e de Todos os Usuários (StartupApproved\\StartupFolder)
- Aplicativos da Microsoft Store / UWP (SystemAppData\\*\\*\\State)
"""

from __future__ import annotations

import logging
import os
import sys
from pathlib import Path
from typing import Any

from core.privileges import is_admin

if sys.platform == "win32":
    import winreg

logger = logging.getLogger("vhub.startup")

_RUN_SUBKEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
_RUN32_SUBKEY = r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Run"
_APPROVED_RUN = r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run"
_APPROVED_RUN32 = r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run32"
_APPROVED_FOLDER = r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\StartupFolder"
_UWP_BASE = r"Software\Classes\Local Settings\Software\Microsoft\Windows\CurrentVersion\AppModel\SystemAppData"

# Padrão nativo do Windows Task Manager:
# byte[0] par (0x02, 0x06...) = ativado; ímpar (0x03, 0x01...) = desativado.
_ENABLED_BYTES = bytes([0x02] + [0x00] * 11)
_DISABLED_BYTES = bytes([0x03] + [0x00] * 11)


def _read_approved_map(root: Any, subkey: str) -> dict[str, bool]:
    result: dict[str, bool] = {}
    try:
        with winreg.OpenKey(root, subkey, 0, winreg.KEY_READ) as key:
            idx = 0
            while True:
                try:
                    name, raw_val, _reg_type = winreg.EnumValue(key, idx)
                    idx += 1
                except OSError:
                    break
                if isinstance(raw_val, (bytes, bytearray)) and len(raw_val) >= 1:
                    result[name] = (raw_val[0] % 2) == 0
    except OSError:
        pass
    return result


def _collect_run_entries(
    items: list[dict[str, Any]],
    root: Any,
    scope: str,
    run_subkey: str,
    approved_subkey: str,
    requires_admin: bool,
    admin: bool,
) -> None:
    approved = _read_approved_map(root, approved_subkey)
    try:
        with winreg.OpenKey(root, run_subkey, 0, winreg.KEY_READ) as key:
            idx = 0
            while True:
                try:
                    name, cmd, _reg_type = winreg.EnumValue(key, idx)
                    idx += 1
                except OSError:
                    break
                if not name:
                    continue
                items.append(
                    {
                        "id": f"{scope}:{name}",
                        "name": str(name),
                        "command": str(cmd or ""),
                        "scope": scope,
                        "source_label": _source_label(scope),
                        "enabled": approved.get(name, True),
                        "requires_admin": requires_admin,
                        "can_toggle": (not requires_admin) or admin,
                    }
                )
    except OSError:
        pass


def _collect_startup_folder(
    items: list[dict[str, Any]],
    folder: Path,
    root: Any,
    scope: str,
    requires_admin: bool,
    admin: bool,
) -> None:
    try:
        if not folder.exists():
            return
    except OSError:
        return

    approved = _read_approved_map(root, _APPROVED_FOLDER)
    try:
        for entry in folder.iterdir():
            if not entry.is_file() or entry.name.lower() == "desktop.ini":
                continue
            fname = entry.name
            display_name = entry.stem
            items.append(
                {
                    "id": f"{scope}:{fname}",
                    "name": display_name,
                    "registry_name": fname,
                    "command": str(entry),
                    "scope": scope,
                    "source_label": _source_label(scope),
                    "enabled": approved.get(fname, True),
                    "requires_admin": requires_admin,
                    "can_toggle": (not requires_admin) or admin,
                }
            )
    except OSError:
        pass


def _collect_uwp_startup_tasks(items: list[dict[str, Any]]) -> None:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _UWP_BASE, 0, winreg.KEY_READ) as base:
            p_idx = 0
            while True:
                try:
                    pkg_name = winreg.EnumKey(base, p_idx)
                    p_idx += 1
                except OSError:
                    break
                try:
                    with winreg.OpenKey(base, pkg_name, 0, winreg.KEY_READ) as pkg_key:
                        t_idx = 0
                        while True:
                            try:
                                task_name = winreg.EnumKey(pkg_key, t_idx)
                                t_idx += 1
                            except OSError:
                                break
                            try:
                                with winreg.OpenKey(pkg_key, task_name, 0, winreg.KEY_READ) as task_key:
                                    state, _ = winreg.QueryValueEx(task_key, "State")
                                    if not isinstance(state, int):
                                        continue
                                    # Apenas tarefas que o usuário pode alternar ou já configuradas
                                    if state not in (0, 1, 2):
                                        continue
                                    friendly = pkg_name.split("_", 1)[0]
                                    items.append(
                                        {
                                            "id": f"UWP:{pkg_name}|{task_name}",
                                            "name": friendly,
                                            "registry_name": f"{pkg_name}|{task_name}",
                                            "command": f"App Store ({task_name})",
                                            "scope": "UWP",
                                            "source_label": _source_label("UWP"),
                                            "enabled": state == 2,
                                            "requires_admin": False,
                                            "can_toggle": True,
                                        }
                                    )
                            except OSError:
                                continue
                except OSError:
                    continue
    except OSError:
        pass


def _source_label(scope: str) -> str:
    return {
        "HKCU": "Usuário",
        "HKLM": "Sistema",
        "HKLM_WOW64": "Sistema 32-bit",
        "STARTUP_USER": "Pasta Usuário",
        "STARTUP_ALL": "Pasta Sistema",
        "UWP": "Microsoft Store",
    }.get(scope, scope)


def list_startup_items() -> list[dict[str, Any]]:
    """Lista programas de inicialização das mesmas fontes do Gerenciador de Tarefas."""
    if sys.platform != "win32":
        return []

    admin = is_admin()
    items: list[dict[str, Any]] = []

    _collect_run_entries(
        items, winreg.HKEY_CURRENT_USER, "HKCU", _RUN_SUBKEY, _APPROVED_RUN, False, admin
    )
    _collect_run_entries(
        items, winreg.HKEY_LOCAL_MACHINE, "HKLM", _RUN_SUBKEY, _APPROVED_RUN, True, admin
    )
    _collect_run_entries(
        items, winreg.HKEY_LOCAL_MACHINE, "HKLM_WOW64", _RUN32_SUBKEY, _APPROVED_RUN32, True, admin
    )

    appdata = os.environ.get("APPDATA") or ""
    if appdata:
        _collect_startup_folder(
            items,
            Path(appdata) / r"Microsoft\Windows\Start Menu\Programs\Startup",
            winreg.HKEY_CURRENT_USER,
            "STARTUP_USER",
            False,
            admin,
        )

    progdata = os.environ.get("PROGRAMDATA") or r"C:\ProgramData"
    _collect_startup_folder(
        items,
        Path(progdata) / r"Microsoft\Windows\Start Menu\Programs\Startup",
        winreg.HKEY_LOCAL_MACHINE,
        "STARTUP_ALL",
        True,
        admin,
    )

    _collect_uwp_startup_tasks(items)

    items.sort(key=lambda item: (item["requires_admin"], item["name"].lower()))
    return items


def set_startup_item_enabled(scope: str, name: str, enabled: bool) -> dict[str, Any]:
    """Ativa ou desativa um item de inicialização no mesmo padrão do Gerenciador de Tarefas."""
    if sys.platform != "win32":
        return {"ok": False, "error": "Disponível apenas no Windows."}

    clean_scope = scope.strip().upper()
    if not name or not name.strip():
        return {"ok": False, "error": "Nome do programa inválido."}

    if clean_scope in ("HKLM", "HKLM_WOW64", "STARTUP_ALL") and not is_admin():
        return {
            "ok": False,
            "error": "Este item é do sistema e exige privilégio de Administrador.",
        }

    payload = _ENABLED_BYTES if enabled else _DISABLED_BYTES

    try:
        if clean_scope == "HKCU":
            with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, _APPROVED_RUN, 0, winreg.KEY_SET_VALUE) as key:
                winreg.SetValueEx(key, name, 0, winreg.REG_BINARY, payload)
        elif clean_scope == "HKLM":
            with winreg.CreateKeyEx(winreg.HKEY_LOCAL_MACHINE, _APPROVED_RUN, 0, winreg.KEY_SET_VALUE) as key:
                winreg.SetValueEx(key, name, 0, winreg.REG_BINARY, payload)
        elif clean_scope == "HKLM_WOW64":
            with winreg.CreateKeyEx(winreg.HKEY_LOCAL_MACHINE, _APPROVED_RUN32, 0, winreg.KEY_SET_VALUE) as key:
                winreg.SetValueEx(key, name, 0, winreg.REG_BINARY, payload)
        elif clean_scope == "STARTUP_USER":
            with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, _APPROVED_FOLDER, 0, winreg.KEY_SET_VALUE) as key:
                winreg.SetValueEx(key, name, 0, winreg.REG_BINARY, payload)
        elif clean_scope == "STARTUP_ALL":
            with winreg.CreateKeyEx(winreg.HKEY_LOCAL_MACHINE, _APPROVED_FOLDER, 0, winreg.KEY_SET_VALUE) as key:
                winreg.SetValueEx(key, name, 0, winreg.REG_BINARY, payload)
        elif clean_scope == "UWP":
            if "|" not in name:
                return {"ok": False, "error": "Identificador UWP inválido."}
            pkg_name, task_name = name.split("|", 1)
            key_path = f"{_UWP_BASE}\\{pkg_name}\\{task_name}"
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_SET_VALUE) as key:
                winreg.SetValueEx(key, "State", 0, winreg.REG_DWORD, 2 if enabled else 1)
        else:
            return {"ok": False, "error": f"Escopo inválido: {scope}"}

        logger.info("Inicialização %s/%s -> %s", clean_scope, name, "ativada" if enabled else "desativada")
        return {
            "ok": True,
            "scope": clean_scope,
            "name": name,
            "enabled": bool(enabled),
        }
    except OSError as exc:
        logger.warning("Erro ao alterar inicialização %s/%s: %s", clean_scope, name, exc)
        return {"ok": False, "error": str(exc)}


def list_autoruns_extra() -> list[dict[str, Any]]:
    """Auditoria somente leitura de pontos extras de inicialização (RunOnce e Winlogon)."""
    if sys.platform != "win32":
        return []

    entries: list[dict[str, Any]] = []
    for scope, root, path in (
        ("RunOnce Usuário", winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\RunOnce"),
        ("RunOnce Sistema", winreg.HKEY_LOCAL_MACHINE, r"Software\Microsoft\Windows\CurrentVersion\RunOnce"),
    ):
        try:
            with winreg.OpenKey(root, path, 0, winreg.KEY_READ) as key:
                idx = 0
                while True:
                    try:
                        name, val, _ = winreg.EnumValue(key, idx)
                        idx += 1
                    except OSError:
                        break
                    if name:
                        entries.append(
                            {
                                "source": scope,
                                "name": str(name),
                                "value": str(val or ""),
                                "protected": False,
                            }
                        )
        except OSError:
            continue

    try:
        with winreg.OpenKey(
            winreg.HKEY_LOCAL_MACHINE,
            r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Winlogon",
            0,
            winreg.KEY_READ,
        ) as key:
            for field in ("Shell", "Userinit"):
                try:
                    val, _ = winreg.QueryValueEx(key, field)
                    if val:
                        entries.append(
                            {
                                "source": "Winlogon (Protegido)",
                                "name": field,
                                "value": str(val).strip(),
                                "protected": True,
                            }
                        )
                except OSError:
                    continue
    except OSError:
        pass

    return entries
