"""Controle oficial e seguro de pausa do Windows Update (limite nativo de até 35 dias).

Usa exclusivamente HKLM\\SOFTWARE\\Microsoft\\WindowsUpdate\\UX\\Settings —
o mesmo mecanismo do botão "Pausar atualizações" das Configurações do Windows.
Não desativa o serviço wuauserv nem quebra atualizações de segurança do Defender.
"""

from __future__ import annotations

import logging
import sys
from datetime import datetime, timedelta, timezone
from typing import Any

from core.privileges import is_admin

if sys.platform == "win32":
    import winreg

logger = logging.getLogger("vhub.optimizer.update_control")

_UX_KEY = r"SOFTWARE\Microsoft\WindowsUpdate\UX\Settings"
_PAUSE_FIELDS = (
    "PauseUpdatesStartTime",
    "PauseUpdatesExpiryTime",
    "PauseFeatureUpdatesStartTime",
    "PauseFeatureUpdatesEndTime",
    "PauseQualityUpdatesStartTime",
    "PauseQualityUpdatesEndTime",
)


def get_windows_update_pause_status() -> dict[str, Any]:
    if sys.platform != "win32":
        return {"paused": False, "expiry": ""}
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, _UX_KEY, 0, winreg.KEY_READ) as key:
            expiry, _ = winreg.QueryValueEx(key, "PauseUpdatesExpiryTime")
            exp_str = str(expiry or "").strip()
            paused = False
            if exp_str:
                try:
                    exp_dt = datetime.fromisoformat(exp_str.replace("Z", "+00:00"))
                    paused = exp_dt > datetime.now(timezone.utc)
                except ValueError:
                    paused = True
            return {"paused": paused, "expiry": exp_str}
    except OSError:
        return {"paused": False, "expiry": ""}


def pause_windows_updates(days: int = 35) -> dict[str, Any]:
    """Pausa atualizações de 1 a 35 dias (mesmo limite oficial do Windows)."""
    if sys.platform != "win32":
        return {"ok": False, "error": "Disponível apenas no Windows."}
    if not is_admin():
        return {"ok": False, "error": "Pausar atualizações exige privilégio de Administrador."}

    clamped = max(1, min(35, int(days)))
    now = datetime.now(timezone.utc)
    end = now + timedelta(days=clamped)
    now_iso = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    end_iso = end.strftime("%Y-%m-%dT%H:%M:%SZ")

    try:
        with winreg.CreateKeyEx(winreg.HKEY_LOCAL_MACHINE, _UX_KEY, 0, winreg.KEY_SET_VALUE) as key:
            winreg.SetValueEx(key, "PauseUpdatesStartTime", 0, winreg.REG_SZ, now_iso)
            winreg.SetValueEx(key, "PauseUpdatesExpiryTime", 0, winreg.REG_SZ, end_iso)
            winreg.SetValueEx(key, "PauseFeatureUpdatesStartTime", 0, winreg.REG_SZ, now_iso)
            winreg.SetValueEx(key, "PauseFeatureUpdatesEndTime", 0, winreg.REG_SZ, end_iso)
            winreg.SetValueEx(key, "PauseQualityUpdatesStartTime", 0, winreg.REG_SZ, now_iso)
            winreg.SetValueEx(key, "PauseQualityUpdatesEndTime", 0, winreg.REG_SZ, end_iso)
        return {"ok": True, "paused": True, "days": clamped, "expiry": end_iso}
    except OSError as exc:
        logger.warning("Erro ao pausar Windows Update: %s", exc)
        return {"ok": False, "error": str(exc)}


def resume_windows_updates() -> dict[str, Any]:
    """Retoma as atualizações do Windows removendo as chaves de pausa."""
    if sys.platform != "win32":
        return {"ok": False, "error": "Disponível apenas no Windows."}
    if not is_admin():
        return {"ok": False, "error": "Retomar atualizações exige privilégio de Administrador."}

    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, _UX_KEY, 0, winreg.KEY_SET_VALUE) as key:
            for field in _PAUSE_FIELDS:
                try:
                    winreg.DeleteValue(key, field)
                except FileNotFoundError:
                    continue
        return {"ok": True, "paused": False}
    except FileNotFoundError:
        return {"ok": True, "paused": False}
    except OSError as exc:
        logger.warning("Erro ao retomar Windows Update: %s", exc)
        return {"ok": False, "error": str(exc)}
