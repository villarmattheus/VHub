"""API segura exposta APENAS para o Hub principal (sem privilégios de Admin)."""

from __future__ import annotations

import logging
from typing import Any
from modules.music import MusicManager

from core.config import ConfigManager
from core.environment import get_environment_report
from core.privileges import launch_optimizer_elevated

logger = logging.getLogger("vhub.api.hub")


class HubAPI:
    """Contrato público da janela principal do VHub."""

    def __init__(self, config: ConfigManager, music_manager: MusicManager | None = None) -> None:
        self._config = config
        self._music = music_manager

    def get_bootstrap_info(self) -> dict[str, Any]:
        """Retorna estado inicial do ambiente e configurações locais."""
        return {
            "app_name": "VHub",
            "phase": "Fase 1 — Fundação",
            "environment": get_environment_report(),
            "settings": self._config.get_all(),
        }

    def open_optimizer_window(self) -> dict[str, Any]:
        """Dispara o UAC do Windows para abrir a janela separada de Otimização."""
        logger.info("Solicitação para abrir janela separada de Otimização.")
        return launch_optimizer_elevated()

    def open_music_provider(self, provider_id: str) -> dict[str, Any]:
        if not self._music:
            return {"ok": False, "error": "Módulo de música indisponível."}
        return self._music.open_provider(provider_id)

    def close_music_provider(self) -> dict[str, Any]:
        if not self._music:
            return {"ok": False}
        return self._music.close_active()

    def get_music_state(self) -> dict[str, Any]:
        if not self._music:
            return {"provider": "default", "connected": False, "is_playing": False}
        return self._music.get_state()

    def music_control(self, action: str, value: Any = None) -> dict[str, Any]:
        if not self._music:
            return {"ok": False, "error": "Módulo de música indisponível."}
        return self._music.control(action, value)
