"""API exclusiva da janela separada de Otimização (requer privilégio de Admin)."""

from __future__ import annotations

import json
import logging
import uuid
from typing import Any

from core.config import ConfigManager
from core.environment import get_environment_report
from core.paths import get_app_data_dir, get_logs_dir
from core.privileges import is_admin
from modules.diagnostics import run_integrity_check
from modules.optimizer import (
    OptimizerEngine,
    disable_legacy_features,
    get_edge_status,
    get_hibernation_status,
    get_pagefile_status,
    get_trim_status,
    get_windows_update_pause_status,
    install_browser,
    list_appx_packages,
    list_browsers,
    list_managed_services,
    list_msi_devices,
    list_power_plans,
    list_scheduled_tasks,
    pause_windows_updates,
    reinstall_edge_browser,
    remove_appx_package,
    remove_legacy_capabilities,
    remove_provisioned_bloatware,
    resume_windows_updates,
    run_component_cleanup,
    run_drive_retrim,
    run_full_services_audit,
    set_active_power_plan,
    set_hibernation,
    set_msi_supported,
    set_scheduled_task_enabled,
    set_service_start_type,
    uninstall_edge_browser,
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

    def set_hibernation(self, enabled: bool, dry_run: bool = False) -> dict[str, Any]:
        """Ativa ou desativa a hibernação (somente em modo Administrador) com rollback."""
        if not dry_run and not is_admin():
            return {"ok": False, "error": "Esta ação precisa estar em modo Administrador."}
        return set_hibernation(enabled=bool(enabled), dry_run=bool(dry_run), rollback_store=self._rollback)

    def run_drive_retrim(self, drive_letter: str = "C", dry_run: bool = True) -> dict[str, Any]:
        """Executa ReTRIM seguro em SSD/NVMe (somente em modo Administrador)."""
        if not dry_run and not is_admin():
            return {"ok": False, "error": "Esta ação precisa estar em modo Administrador."}
        return run_drive_retrim(drive_letter=drive_letter, dry_run=bool(dry_run))

    def list_msi_devices(self) -> list[dict[str, Any]]:
        """Enumera dispositivos PCI relevantes e seu estado atual de MSI Mode (somente leitura)."""
        return list_msi_devices()

    def list_browsers(self) -> list[dict[str, str]]:
        """Lista os navegadores oficiais disponíveis para instalação via WinGet."""
        return list_browsers()

    def install_browser(self, browser_id: str, dry_run: bool = True) -> dict[str, Any]:
        """Instala (ou simula) um navegador oficial silenciosamente via WinGet."""
        if not dry_run and not is_admin():
            return {"ok": False, "error": "Esta ação precisa estar em modo Administrador."}
        return install_browser(browser_id=browser_id, dry_run=bool(dry_run))

    def get_edge_status(self) -> dict[str, Any]:
        """Verifica separadamente se o navegador Edge e o WebView2 Runtime estão presentes."""
        return get_edge_status()

    def uninstall_edge_browser(self, dry_run: bool = True) -> dict[str, Any]:
        """Remove apenas o navegador Microsoft Edge (preserva WebView2 Runtime)."""
        if not dry_run and not is_admin():
            return {"ok": False, "error": "Esta ação precisa estar em modo Administrador."}
        return uninstall_edge_browser(dry_run=bool(dry_run))

    def reinstall_edge_browser(self, dry_run: bool = True) -> dict[str, Any]:
        """Reinstala o navegador Microsoft Edge oficialmente via WinGet."""
        if not dry_run and not is_admin():
            return {"ok": False, "error": "Esta ação precisa estar em modo Administrador."}
        return reinstall_edge_browser(dry_run=bool(dry_run))

    def run_full_services_audit(self, include_drivers: bool = False) -> dict[str, Any]:
        """Audita todos os serviços Win32 da máquina e classifica nas Categorias A–F."""
        return run_full_services_audit(include_drivers=bool(include_drivers))

    def list_scheduled_tasks(self, only_relevant: bool = True) -> dict[str, Any]:
        """Lista tarefas agendadas de telemetria/protegidas via schtasks."""
        return list_scheduled_tasks(only_relevant=bool(only_relevant))

    def set_scheduled_task_enabled(
        self,
        task_name: str,
        enabled: bool,
        dry_run: bool = False,
    ) -> dict[str, Any]:
        """Ativa/desativa uma tarefa de telemetria (bloqueia tarefas protegidas) com rollback."""
        if not dry_run and not is_admin():
            return {"ok": False, "error": "Esta ação precisa estar em modo Administrador."}
        return set_scheduled_task_enabled(
            task_name=task_name,
            enabled=bool(enabled),
            dry_run=bool(dry_run),
            rollback_store=self._rollback,
        )

    def export_audit_report(self) -> dict[str, Any]:
        """Salva relatório técnico de auditoria em %APPDATA%\\VHub\\logs\\optimizer_audit.json."""
        report = {
            "environment": get_environment_report(),
            "rollback": self._rollback.get_status(),
            "rollback_sessions": self._optimizer.list_rollback_sessions(),
            "services_audit": run_full_services_audit(include_drivers=False).get("summary", {}),
            "power": list_power_plans(),
            "hibernation": get_hibernation_status(),
            "trim": get_trim_status(),
            "pagefile": get_pagefile_status(),
            "edge": get_edge_status(),
        }
        out_path = get_logs_dir() / "optimizer_audit.json"
        out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        return {"ok": True, "path": str(out_path)}

    def set_msi_supported(self, hw_id: str, instance_id: str, enabled: bool) -> dict[str, Any]:
        """Ativa ou desativa MSI Mode individualmente em um dispositivo PCI elegível."""
        if not is_admin():
            return {"ok": False, "error": "Esta ação precisa estar em modo Administrador."}
        return set_msi_supported(
            hw_id=hw_id,
            instance_id=instance_id,
            enabled=bool(enabled),
            rollback_store=self._rollback,
        )

    def get_windows_update_pause_status(self) -> dict[str, Any]:
        """Retorna se as atualizações do Windows estão pausadas oficialmente."""
        return get_windows_update_pause_status()

    def pause_windows_updates(self, days: int = 35) -> dict[str, Any]:
        """Pausa atualizações do Windows de 1 a 35 dias (limite nativo)."""
        if not is_admin():
            return {"ok": False, "error": "Esta ação precisa estar em modo Administrador."}
        return pause_windows_updates(days=int(days))

    def resume_windows_updates(self) -> dict[str, Any]:
        """Retoma atualizações do Windows."""
        if not is_admin():
            return {"ok": False, "error": "Esta ação precisa estar em modo Administrador."}
        return resume_windows_updates()

    def export_preset_json(self, preset: dict[str, Any] | None = None) -> dict[str, Any]:
        """Salva preset de otimização em %APPDATA%\\VHub\\optimizer_preset.json."""
        data = preset if isinstance(preset, dict) else {"schema_version": 1, "deep_cleanup": True, "disable_edge_bg": True}
        out_path = get_app_data_dir() / "optimizer_preset.json"
        out_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        return {"ok": True, "path": str(out_path)}

    def import_preset_json(self) -> dict[str, Any]:
        """Lê preset salvo em %APPDATA%\\VHub\\optimizer_preset.json."""
        in_path = get_app_data_dir() / "optimizer_preset.json"
        if not in_path.exists():
            return {"ok": False, "error": "Nenhum preset salvo encontrado."}
        try:
            data = json.loads(in_path.read_text(encoding="utf-8"))
            return {"ok": True, "preset": data, "path": str(in_path)}
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def list_appx_packages(self) -> dict[str, Any]:
        """Lista aplicativos UWP/Appx com proteção de frameworks e Store."""
        return list_appx_packages()

    def remove_appx_package(self, package_full_name: str, dry_run: bool = True) -> dict[str, Any]:
        """Remove (ou simula) apenas pacotes UWP/Appx candidatos seguros."""
        if not dry_run and not is_admin():
            return {"ok": False, "error": "Esta ação precisa estar em modo Administrador."}
        return remove_appx_package(package_full_name=package_full_name, dry_run=bool(dry_run))

    def remove_provisioned_bloatware(self, dry_run: bool = False) -> dict[str, Any]:
        """Remove pacotes Appx provisionados (bloatware para todos os usuários)."""
        if not dry_run and not is_admin():
            return {"ok": False, "error": "Esta ação precisa estar em modo Administrador."}
        return remove_provisioned_bloatware(dry_run=bool(dry_run))

    def disable_legacy_features(self, dry_run: bool = False) -> dict[str, Any]:
        """Desativa recursos legados do Windows via DISM."""
        if not dry_run and not is_admin():
            return {"ok": False, "error": "Esta ação precisa estar em modo Administrador."}
        return disable_legacy_features(dry_run=bool(dry_run))

    def remove_legacy_capabilities(self, dry_run: bool = False) -> dict[str, Any]:
        """Remove Capabilities legadas opcionais via DISM."""
        if not dry_run and not is_admin():
            return {"ok": False, "error": "Esta ação precisa estar em modo Administrador."}
        return remove_legacy_capabilities(dry_run=bool(dry_run))

    def run_component_cleanup(self, dry_run: bool = False) -> dict[str, Any]:
        """Executa DISM StartComponentCleanup (limpeza profunda WinSxS)."""
        if not dry_run and not is_admin():
            return {"ok": False, "error": "Esta ação precisa estar em modo Administrador."}
        return run_component_cleanup(dry_run=bool(dry_run))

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
