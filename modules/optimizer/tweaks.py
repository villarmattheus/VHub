"""Unificador dos catálogos independentes do Windows 10 e Windows 11."""

from __future__ import annotations

from typing import Any

from modules.optimizer.win10_profile import WIN10_TWEAKS
from modules.optimizer.win11_profile import WIN11_TWEAKS

OPTIMIZATION_TWEAKS: list[dict[str, Any]] = [*WIN10_TWEAKS, *WIN11_TWEAKS]
OPTIMIZATION_BY_ID: dict[str, dict[str, Any]] = {t["id"]: t for t in OPTIMIZATION_TWEAKS}


def get_tweaks_for_os(os_key: str) -> list[dict[str, Any]]:
    """Retorna apenas o catálogo específico da versão detectada do Windows."""
    if os_key == "win11":
        return list(WIN11_TWEAKS)
    if os_key == "win10":
        return list(WIN10_TWEAKS)
    return []
