"""API segura exposta APENAS para o Hub principal (sem privilégios de Admin)."""

from __future__ import annotations

import logging
from typing import Any

from core.config import ConfigManager
from core.environment import get_environment_report
from core.privileges import launch_optimizer_elevated

logger = logging.getLogger("vhub.api.hub")


class HubAPI:
    """Contrato público da janela principal do VHub."""

    def __init__(self, config: ConfigManager) -> None:
        self._config = config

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
