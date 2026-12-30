"""API exclusiva da janela separada de Otimização (requer privilégio de Admin)."""

from __future__ import annotations

import logging
import uuid
from typing import Any

from core.config import ConfigManager
from core.environment import get_environment_report
from core.privileges import is_admin
from modules.diagnostics import run_integrity_check
from modules.optimizer import (
    OptimizerEngine,
    get_hibernation_status,
    get_pagefile_status,
    get_trim_status,
    list_managed_services,
    list_msi_devices,
    list_power_plans,
    run_drive_retrim,
    set_active_power_plan,
    set_hibernation,
    set_service_start_type,
)
from modules.optimizer_db import RollbackStore
from modules.system_actions import RollbackEngine, create_restore_point

logger = logging.getLogger("vhub.api.optimizer")


class OptimizerAPI:
    """Contrato público da janela administrativa de Otimização."""

    def __init__(self, config: ConfigManager, rollback_store: RollbackStore) -> None:
        self._config = config
        self._rollback = rollback_store
        self._engine = RollbackEngine(store=rollback_store)
        self._optimizer = OptimizerEngine(rollback_store=rollback_store)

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

    def get_optimizer_plan(self, profile: str = "gamer") -> dict[str, Any]:
        """Retorna os ajustes compatíveis com o Windows detectado e o perfil escolhido."""
        return self._optimizer.get_plan(profile=profile)

    def apply_optimization(
        self,
        tweak_ids: list[str],
        dry_run: bool = True,
        create_rp: bool = True,
    ) -> dict[str, Any]:
        """Aplica (ou simula) otimizações selecionadas com Ponto de Restauração e rollback."""
        if not dry_run and not is_admin():
            return {"ok": False, "error": "Esta ação precisa estar em modo Administrador."}
        return self._optimizer.apply(
            tweak_ids=tweak_ids,
            dry_run=bool(dry_run),
            create_rp=bool(create_rp),
        )

    def list_rollback_sessions(self) -> list[dict[str, Any]]:
        """Lista sessões reais com alterações pendentes para reversão."""
        return self._optimizer.list_rollback_sessions()

    def restart_computer(self) -> dict[str, Any]:
        """Agenda reinicialização do Windows (somente em modo Administrador)."""
        if not is_admin():
            return {"ok": False, "error": "Esta ação precisa estar em modo Administrador."}
        return self._optimizer.restart_computer()

    def list_managed_services(self) -> list[dict[str, Any]]:
        """Lista os serviços auditados com seu estado real e dependências."""
        return list_managed_services()

    def set_service_start_type(
        self,
        service_name: str,
        target_start: int,
        dry_run: bool = True,
    ) -> dict[str, Any]:
        """Altera (ou simula) o StartType de um serviço auditado com backup no SQLite."""
        if not dry_run and not is_admin():
            return {"ok": False, "error": "Esta ação precisa estar em modo Administrador."}
        return set_service_start_type(
            service_name=service_name,
            target_start=int(target_start),
            rollback_store=self._rollback,
            dry_run=bool(dry_run),
        )

    def get_power_and_storage_status(self) -> dict[str, Any]:
        """Retorna planos de energia, hibernação, TRIM e configuração do Pagefile."""
        return {
            "power": list_power_plans(),
            "hibernation": get_hibernation_status(),
            "trim": get_trim_status(),
            "pagefile": get_pagefile_status(),
        }

    def set_active_power_plan(self, guid: str, dry_run: bool = True) -> dict[str, Any]:
        """Ativa (ou simula) um plano de energia válido com backup no SQLite."""
        if not dry_run and not is_admin():
            return {"ok": False, "error": "Esta ação precisa estar em modo Administrador."}
        return set_active_power_plan(
            guid=guid,
            rollback_store=self._rollback,
            dry_run=bool(dry_run),
        )

    def set_hibernation(self, enabled: bool, dry_run: bool = True) -> dict[str, Any]:
        """Ativa ou desativa a hibernação (somente em modo Administrador)."""
        if not dry_run and not is_admin():
            return {"ok": False, "error": "Esta ação precisa estar em modo Administrador."}
        return set_hibernation(enabled=bool(enabled), dry_run=bool(dry_run))

    def run_drive_retrim(self, drive_letter: str = "C", dry_run: bool = True) -> dict[str, Any]:
        """Executa ReTRIM seguro em SSD/NVMe (somente em modo Administrador)."""
        if not dry_run and not is_admin():
            return {"ok": False, "error": "Esta ação precisa estar em modo Administrador."}
        return run_drive_retrim(drive_letter=drive_letter, dry_run=bool(dry_run))

    def list_msi_devices(self) -> list[dict[str, Any]]:
        """Enumera dispositivos PCI relevantes e seu estado atual de MSI Mode (somente leitura)."""
        return list_msi_devices()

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
