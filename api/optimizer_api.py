"""API exclusiva da janela separada de Otimização (requer privilégio de Admin)."""

from __future__ import annotations

import logging
import uuid
from typing import Any

from core.config import ConfigManager
from core.environment import get_environment_report
from core.privileges import is_admin
from modules.diagnostics import run_integrity_check
from modules.optimizer_db import RollbackStore
from modules.system_actions import RollbackEngine, create_restore_point

logger = logging.getLogger("vhub.api.optimizer")


class OptimizerAPI:
    """Contrato público da janela administrativa de Otimização."""

    def __init__(self, config: ConfigManager, rollback_store: RollbackStore) -> None:
        self._config = config
        self._rollback = rollback_store
        self._engine = RollbackEngine(store=rollback_store)

    def get_bootstrap_info(self) -> dict[str, Any]:
        settings = self._config.get_all()
        dry_run = bool(settings.get("optimizer", {}).get("dry_run", True))
        return {
            "app_name": "VHub — Otimização",
            "is_admin": is_admin(),
            "dry_run": dry_run,
            "environment": get_environment_report(),
            "rollback": self._rollback.get_status(),
            "rollback_engine": self._engine.get_capabilities(),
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

    def create_restore_point(self, description: str = "VHub - Ponto de seguranca") -> dict[str, Any]:
        """Cria um Ponto de Restauração do Windows (somente em modo Administrador)."""
        if not is_admin():
            return {"ok": False, "error": "Esta ação precisa estar em modo Administrador."}
        res = create_restore_point(description=description)
        return res.to_dict()

    def revert_session(self, session_id: str) -> dict[str, Any]:
        """Reverte todas as alterações reais de uma sessão em ordem LIFO."""
        if not is_admin():
            return {"ok": False, "error": "Esta ação precisa estar em modo Administrador."}
        return self._engine.revert_session(session_id=session_id)

    def run_integrity_check(self, check_type: str) -> dict[str, Any]:
        """Executa verificação silenciosa SFC/DISM (somente em modo Administrador)."""
        if not is_admin():
            return {"ok": False, "error": "Esta ação precisa estar em modo Administrador."}
        return run_integrity_check(check_type=check_type)
