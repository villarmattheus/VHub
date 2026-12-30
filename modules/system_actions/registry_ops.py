"""Operações tipadas e reversíveis no Registro do Windows (winreg)."""

from __future__ import annotations

import sys
from typing import Any

if sys.platform == "win32":
    import winreg

    _ROOT_MAP = {
        "HKCU": winreg.HKEY_CURRENT_USER,
        "HKEY_CURRENT_USER": winreg.HKEY_CURRENT_USER,
        "HKLM": winreg.HKEY_LOCAL_MACHINE,
        "HKEY_LOCAL_MACHINE": winreg.HKEY_LOCAL_MACHINE,
    }
    _TYPE_NAME_TO_ID = {
        "REG_DWORD": winreg.REG_DWORD,
        "REG_QWORD": winreg.REG_QWORD,
        "REG_SZ": winreg.REG_SZ,
        "REG_EXPAND_SZ": winreg.REG_EXPAND_SZ,
        "REG_MULTI_SZ": winreg.REG_MULTI_SZ,
    }
    _TYPE_ID_TO_NAME = {v: k for k, v in _TYPE_NAME_TO_ID.items()}
else:
    _ROOT_MAP = {}
    _TYPE_NAME_TO_ID = {}
    _TYPE_ID_TO_NAME = {}


def normalize_root_name(root_name: str) -> str:
    upper = root_name.strip().upper()
    if upper in ("HKCU", "HKEY_CURRENT_USER"):
        return "HKCU"
    if upper in ("HKLM", "HKEY_LOCAL_MACHINE"):
        return "HKLM"
    raise ValueError(f"Chave raiz não suportada: {root_name}")


def _resolve_root(root_name: str) -> Any:
    if sys.platform != "win32":
        raise RuntimeError("Operações de registro disponíveis apenas no Windows.")
    norm = normalize_root_name(root_name)
    return _ROOT_MAP[norm]


def read_registry_value(root_name: str, subkey: str, name: str) -> dict[str, Any]:
    """Lê o estado exato de um valor no Registro para permitir reversão fiel."""
    root = _resolve_root(root_name)
    norm_root = normalize_root_name(root_name)
    try:
        with winreg.OpenKey(root, subkey, 0, winreg.KEY_READ) as key:
            value, reg_type_id = winreg.QueryValueEx(key, name)
            reg_type = _TYPE_ID_TO_NAME.get(reg_type_id, f"UNKNOWN_{reg_type_id}")
            return {
                "exists": True,
                "root": norm_root,
                "subkey": subkey,
                "name": name,
                "value": value,
                "reg_type": reg_type,
            }
    except FileNotFoundError:
        return {
            "exists": False,
            "root": norm_root,
            "subkey": subkey,
            "name": name,
            "value": None,
            "reg_type": None,
        }


def write_registry_value(
    root_name: str,
    subkey: str,
    name: str,
    value: Any,
    reg_type: str = "REG_DWORD",
) -> None:
    """Cria/atualiza um valor no Registro do Windows."""
    root = _resolve_root(root_name)
    type_upper = reg_type.strip().upper()
    if type_upper not in _TYPE_NAME_TO_ID:
        raise ValueError(f"Tipo de registro não suportado: {reg_type}")
    reg_type_id = _TYPE_NAME_TO_ID[type_upper]
    with winreg.CreateKeyEx(root, subkey, 0, winreg.KEY_SET_VALUE) as key:
        winreg.SetValueEx(key, name, 0, reg_type_id, value)


def delete_registry_value(root_name: str, subkey: str, name: str) -> bool:
    """Remove um valor do Registro (retorna False se já não existia)."""
    root = _resolve_root(root_name)
    try:
        with winreg.OpenKey(root, subkey, 0, winreg.KEY_SET_VALUE) as key:
            winreg.DeleteValue(key, name)
        return True
    except FileNotFoundError:
        return False
