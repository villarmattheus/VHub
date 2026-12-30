"""API exclusiva da janela separada de Otimização (requer privilégio de Admin)."""

from __future__ import annotations

import logging
import uuid
from typing import Any

from core.config import ConfigManager
from core.environment import get_environment_report
from core.privileges import is_admin
from modules.optimizer_db import RollbackStore

logger = logging.getLogger("vhub.api.optimizer")


class OptimizerAPI:
    """Contrato público da janela administrativa de Otimização."""

    def __init__(self, config: ConfigManager, rollback_store: RollbackStore) -> None:
        self._config = config
        self._rollback = rollback_store

    def get_bootstrap_info(self) -> dict[str, Any]:
        settings = self._config.get_all()
        dry_run = bool(settings.get("optimizer", {}).get("dry_run", True))
        return {
            "app_name": "VHub — Otimização",
            "is_admin": is_admin(),
            "dry_run": dry_run,
            "environment": get_environment_report(),
            "rollback": self._rollback.get_status(),
        }

    def run_dry_run_check(self) -> dict[str, Any]:
        """Testa o fluxo completo de registro no SQLite sem alterar nada no Windows."""
        if not is_admin():
            return {"ok": False, "error": "Esta janela precisa estar em modo Administrador."}

        session_id = f"dryrun-{uuid.uuid4().hex[:8]}"
        self._rollback.record_change(
            session_id=session_id,
            category="dry_run_test",
            target="Verificação de banco de rollback",
            previous_value="original",
            applied_value="simulado",
            dry_run=True,
        )
        logger.info("Simulação DRY_RUN registrada com sucesso (%s).", session_id)
        return {
            "ok": True,
            "session_id": session_id,
            "total_entries": self._rollback.count_entries(),
            "message": "Simulação concluída! Nenhuma configuração do Windows foi alterada.",
        }
