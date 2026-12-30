"""API segura exposta APENAS para o Hub principal (sem privilégios de Admin)."""

from __future__ import annotations

import logging
import webbrowser
from typing import Any
from urllib.parse import urlparse

from modules.cleaner import (
    clean_targets,
    find_duplicate_files,
    find_large_files,
    scan_cleanup_targets,
)
from modules.diagnostics import get_system_health_summary
from modules.music import MusicManager
from modules.post_install import (
    delete_named_list,
    export_list_json,
    get_favorites_summary,
    import_list_json,
    load_catalog,
    run_initial_environment_check,
    save_favorites,
    save_last_selection,
    save_named_list,
)
from modules.scanner import get_live_metrics, get_or_scan_pc_profile
from modules.startup import (
    list_autoruns_extra,
    list_startup_items,
    set_startup_item_enabled,
)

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
            "phase": "Fase 2 — Fundação e Scanner",
            "environment": get_environment_report(),
            "settings": self._config.get_all(),
        }

    def get_pc_profile(self, force_rescan: bool = False) -> dict[str, Any]:
        """Retorna o perfil completo de hardware/SO salvo (ou reescaneia se solicitado)."""
        return get_or_scan_pc_profile(force_rescan=bool(force_rescan))

    def get_live_metrics(self) -> dict[str, Any]:
        """Retorna leitura rápida em tempo real de CPU, RAM e discos."""
        return get_live_metrics()

    def get_diagnostics_summary(self) -> dict[str, Any]:
        """Retorna resumo de saúde, uptime, top processos e recomendações."""
        return get_system_health_summary()

    def scan_cleanup(self) -> dict[str, Any]:
        """Analisa o espaço seguro que pode ser liberado (somente leitura)."""
        return scan_cleanup_targets()

    def run_cleanup(self, target_ids: list[str], dry_run: bool = False) -> dict[str, Any]:
        """Limpa apenas as categorias selecionadas, ignorando arquivos em uso."""
        return clean_targets(target_ids=target_ids, dry_run=bool(dry_run))

    def scan_large_files(self, folder: str | None = None, min_mb: float = 200.0) -> list[dict[str, Any]]:
        """Localiza arquivos grandes em Downloads (ou pasta informada) — somente leitura."""
        return find_large_files(root_folder=folder, min_mb=float(min_mb))

    def scan_duplicate_files(self, folder: str | None = None, min_mb: float = 1.0) -> list[dict[str, Any]]:
        """Localiza arquivos duplicados por hash SHA-256 — somente leitura."""
        return find_duplicate_files(root_folder=folder, min_mb=float(min_mb))

    def list_startup_items(self) -> list[dict[str, Any]]:
        """Lista programas configurados para iniciar com o Windows."""
        return list_startup_items()

    def set_startup_enabled(self, scope: str, name: str, enabled: bool) -> dict[str, Any]:
        """Ativa ou desativa um item de inicialização via StartupApproved."""
        return set_startup_item_enabled(scope=scope, name=name, enabled=bool(enabled))

    def list_autoruns_extra(self) -> list[dict[str, Any]]:
        """Auditoria somente leitura de RunOnce e Winlogon (estilo Autoruns)."""
        return list_autoruns_extra()

    def get_post_install_bootstrap(self) -> dict[str, Any]:
        """Retorna ambiente detectado e catálogo validado da Central de Pós-Formatação."""
        return {
            "environment": run_initial_environment_check(force_rescan=False),
            "catalog": load_catalog(),
            "favorites": get_favorites_summary(),
        }

    def save_post_install_favorites(self, item_ids: list[str]) -> dict[str, Any]:
        """Salva os aplicativos favoritos selecionados."""
        return save_favorites(item_ids=item_ids)

    def save_post_install_last_selection(self, item_ids: list[str]) -> dict[str, Any]:
        """Registra a última seleção de aplicativos."""
        return save_last_selection(item_ids=item_ids)

    def save_post_install_list(self, name: str, item_ids: list[str], overwrite: bool = False) -> dict[str, Any]:
        """Salva uma lista personalizada nomeada."""
        try:
            return save_named_list(name=name, item_ids=item_ids, overwrite=bool(overwrite))
        except ValueError as exc:
            return {"ok": False, "error": str(exc)}

    def delete_post_install_list(self, name: str) -> dict[str, Any]:
        """Remove uma lista personalizada salva."""
        try:
            return delete_named_list(name=name)
        except ValueError as exc:
            return {"ok": False, "error": str(exc)}

    def export_post_install_list(self, name: str, item_ids: list[str]) -> dict[str, Any]:
        """Exporta seleção para JSON em %APPDATA%\\VHub\\post_install_list_export.json."""
        try:
            return export_list_json(name=name, item_ids=item_ids)
        except ValueError as exc:
            return {"ok": False, "error": str(exc)}

    def import_post_install_list(self) -> dict[str, Any]:
        """Importa seleção validada de %APPDATA%\\VHub\\post_install_list_export.json."""
        return import_list_json()

    def open_official_url(self, url: str) -> dict[str, Any]:
        """Abre apenas URLs HTTPS oficiais no navegador padrão (sem shell)."""
        raw = str(url or "").strip()
        parsed = urlparse(raw)
        if parsed.scheme != "https" or not parsed.netloc:
            return {"ok": False, "error": "URL inválida ou não HTTPS bloqueada."}
        webbrowser.open(raw)
        return {"ok": True, "url": raw}

    def mark_first_run_completed(self) -> dict[str, Any]:
        """Registra que a varredura inicial de boas-vindas foi concluída."""
        return self._config.update({"first_run_completed": True})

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
