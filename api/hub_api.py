"""API segura exposta APENAS para o Hub principal (sem privilégios de Admin)."""

from __future__ import annotations

import logging
import re
import webbrowser
from pathlib import Path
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
    check_windows_update_drivers,
    check_winget_upgrades,
    delete_leftovers,
    delete_named_list,
    detect_installed_catalog_ids,
    export_list_json,
    get_default_install_queue,
    get_drivers_overview,
    get_favorites_summary,
    get_usb_boot_guide,
    import_list_json,
    install_windows_update_item,
    list_installed_programs,
    load_catalog,
    open_gpu_vendor_app,
    open_windows_update_settings,
    run_initial_environment_check,
    run_official_uninstaller,
    save_favorites,
    save_last_selection,
    save_named_list,
    scan_leftovers,
    upgrade_package_silent,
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
        self._window: Any = None

    def set_window(self, window: Any) -> None:
        """Associa a janela principal para diálogos nativos de abrir/salvar arquivo."""
        self._window = window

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
        """Exporta seleção para JSON via seletor nativo do Windows (com fallback local)."""
        try:
            dest_path: Path | None = None
            if self._window is not None:
                import webview

                safe_name = re.sub(r'[<>:"/\\|?*]+', "_", str(name or "MinhaLista").strip()) or "MinhaLista"
                if not safe_name.lower().endswith(".json"):
                    safe_name = f"{safe_name}.json"
                dlg_type = getattr(webview, "SAVE_DIALOG", 30)
                picked = self._window.create_file_dialog(
                    dlg_type,
                    save_filename=safe_name,
                    file_types=("Listas JSON (*.json)", "Todos os arquivos (*.*)"),
                )
                chosen = picked[0] if isinstance(picked, (list, tuple)) and picked else picked
                if not chosen:
                    return {"ok": False, "cancelled": True, "error": "Exportação cancelada."}
                dest_path = Path(str(chosen))
            return export_list_json(name=name, item_ids=item_ids, dest_path=dest_path)
        except ValueError as exc:
            return {"ok": False, "error": str(exc)}

    def import_post_install_list(self) -> dict[str, Any]:
        """Importa seleção validada via seletor nativo do Windows (com fallback local)."""
        src_path: Path | None = None
        if self._window is not None:
            import webview

            dlg_type = getattr(webview, "OPEN_DIALOG", 10)
            picked = self._window.create_file_dialog(
                dlg_type,
                allow_multiple=False,
                file_types=("Listas JSON (*.json)", "Todos os arquivos (*.*)"),
            )
            chosen = picked[0] if isinstance(picked, (list, tuple)) and picked else picked
            if not chosen:
                return {"ok": False, "cancelled": True, "error": "Importação cancelada."}
            src_path = Path(str(chosen))
        return import_list_json(src_path=src_path)

    def start_post_install_queue(self, item_ids: list[str], create_rp: bool = False) -> dict[str, Any]:
        """Inicia fila sequencial de instalação silenciosa via WinGet."""
        return get_default_install_queue().start(item_ids=item_ids, create_rp=bool(create_rp))

    def cancel_post_install_queue(self) -> dict[str, Any]:
        """Solicita cancelamento seguro após o item atual."""
        return get_default_install_queue().cancel()

    def retry_failed_post_install_queue(self) -> dict[str, Any]:
        """Reexecuta apenas os itens que falharam ou foram cancelados."""
        return get_default_install_queue().retry_failed()

    def get_post_install_queue_status(self) -> dict[str, Any]:
        """Retorna estado ao vivo da fila de instalação."""
        return get_default_install_queue().get_status()

    def get_post_install_installed_ids(self) -> list[str]:
        """Detecta quais aplicativos do catálogo já estão instalados neste PC."""
        return detect_installed_catalog_ids()

    def get_drivers_overview(self, force_rescan: bool = False) -> dict[str, Any]:
        """Retorna hardware detectado e links oficiais (sem inventar versões novas)."""
        return get_drivers_overview(force_rescan=bool(force_rescan))

    def check_app_upgrades(self) -> dict[str, Any]:
        """Consulta atualizações reais de aplicativos instalados via WinGet."""
        return check_winget_upgrades()

    def upgrade_winget_app(self, winget_id: str) -> dict[str, Any]:
        """Atualiza um aplicativo oficial instalado via WinGet."""
        return upgrade_package_silent(winget_id=winget_id)

    def check_windows_update_drivers(self) -> dict[str, Any]:
        """Consulta TODOS os itens pendentes do Windows Update (Drivers + Sistema)."""
        return check_windows_update_drivers()

    def install_windows_update_item(self, update_id: str) -> dict[str, Any]:
        """Baixa e instala um item do Windows Update diretamente (requer Admin)."""
        return install_windows_update_item(update_id=update_id)

    def open_windows_update_settings(self) -> dict[str, Any]:
        """Abre as Configurações → Windows Update."""
        return open_windows_update_settings()

    def open_gpu_vendor_app(self, vendor: str) -> dict[str, Any]:
        """Abre o aplicativo oficial da GPU (AMD Software, NVIDIA App ou Intel)."""
        return open_gpu_vendor_app(vendor=vendor)

    def get_usb_boot_guide(self) -> dict[str, Any]:
        """Retorna guia seguro de USB Bootável (Windows 10 e Windows 11)."""
        return get_usb_boot_guide()

    def list_installed_programs(self) -> list[dict[str, Any]]:
        """Lista programas desktop instalados para o Desinstalador Limpo."""
        return list_installed_programs()

    def run_official_uninstaller(self, program_id: str) -> dict[str, Any]:
        """Inicia o desinstalador oficial de um programa."""
        return run_official_uninstaller(program_id=program_id)

    def scan_program_leftovers(self, program_name: str, publisher: str = "") -> dict[str, Any]:
        """Busca pastas de sobras em AppData/ProgramData (somente leitura)."""
        return scan_leftovers(program_name=program_name, publisher=publisher)

    def delete_program_leftovers(self, paths: list[str]) -> dict[str, Any]:
        """Remove apenas pastas de sobras validadas e confirmadas pelo usuário."""
        return delete_leftovers(paths=paths)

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

    def toggle_music_dock_expand(self) -> dict[str, Any]:
        if not self._music:
            return {"expanded": False}
        return self._music.toggle_dock_expand()

    def get_music_center_state(self) -> dict[str, Any]:
        if not self._music:
            return {"services": [], "recent_history": [], "history_count": 0, "integrated_count": 0, "planned_count": 0}
        return self._music.get_music_center_state()

    def clear_music_history(self) -> dict[str, Any]:
        if not self._music:
            return {"ok": False}
        return self._music.clear_music_history()

    # ── Etapa 2: VHub Radio ─────────────────────────────────────────────────
    def radio_search(self, query: str = "", mode: str = "popular", genre: str = "", country: str = "", language: str = "") -> dict[str, Any]:
        if not self._music:
            return {"ok": False, "stations": [], "genres": []}
        return self._music.radio.search_stations(query=query, mode=mode, genre=genre, country=country, language=language)

    def radio_toggle_favorite(self, station: dict[str, Any]) -> dict[str, Any]:
        if not self._music:
            return {"ok": False}
        return self._music.radio.toggle_favorite(station)

    def radio_add_custom(self, name: str, url: str, country: str = "", genre: str = "") -> dict[str, Any]:
        if not self._music:
            return {"ok": False}
        return self._music.radio.add_custom_station(name=name, url=url, country=country, genre=genre)

    def radio_record_play(self, station: dict[str, Any]) -> dict[str, Any]:
        if not self._music:
            return {"ok": False}
        self._music.pause_streaming_for_local()
        self._music.radio.record_play(station)
        return {"ok": True}

    def radio_check_stream(self, url: str) -> dict[str, Any]:
        if not self._music:
            return {"ok": False}
        return self._music.radio.check_stream(url)

    # ── Etapa 2: Biblioteca Musical Local ───────────────────────────────────
    def library_get_state(self, query: str = "", filter_mode: str = "all") -> dict[str, Any]:
        if not self._music:
            return {"ok": False, "tracks": [], "folders": [], "playlists": []}
        return self._music.library.get_state(query=query, filter_mode=filter_mode)

    def library_pick_and_add_folder(self) -> dict[str, Any]:
        if not self._music or not self._window:
            return {"ok": False, "error": "Janela indisponível."}
        try:
            import webview
            sel = self._window.create_file_dialog(webview.FOLDER_DIALOG)
            if not sel:
                return {"ok": False, "cancelled": True}
            folder = sel[0] if isinstance(sel, (list, tuple)) else str(sel)
            return self._music.library.add_folder(str(folder))
        except Exception as exc:
            return {"ok": False, "error": f"Falha ao selecionar pasta: {exc}"}

    def library_remove_folder(self, folder_path: str) -> dict[str, Any]:
        if not self._music:
            return {"ok": False}
        return self._music.library.remove_folder(folder_path)

    def library_scan(self) -> dict[str, Any]:
        if not self._music:
            return {"ok": False}
        return self._music.library.scan_folders()

    def library_get_stream_url(self, track_id: str) -> dict[str, Any]:
        if not self._music:
            return {"ok": False}
        self._music.pause_streaming_for_local()
        return self._music.library.get_stream_url(track_id)

    def library_toggle_favorite(self, track_id: str) -> dict[str, Any]:
        if not self._music:
            return {"ok": False}
        return self._music.library.toggle_favorite(track_id)

    def library_analyze(self) -> dict[str, Any]:
        if not self._music:
            return {"ok": False}
        return self._music.library.analyze_library()

    def library_create_playlist(self, name: str, track_ids: list[str] | None = None) -> dict[str, Any]:
        if not self._music:
            return {"ok": False}
        return self._music.library.create_playlist(name=name, track_ids=track_ids)

    def library_add_to_playlist(self, playlist_id: str, track_id: str) -> dict[str, Any]:
        if not self._music:
            return {"ok": False}
        return self._music.library.add_to_playlist(playlist_id=playlist_id, track_id=track_id)

    def library_delete_playlist(self, playlist_id: str) -> dict[str, Any]:
        if not self._music:
            return {"ok": False}
        return self._music.library.delete_playlist(playlist_id=playlist_id)

    def library_export_m3u(self, playlist_id: str) -> dict[str, Any]:
        if not self._music or not self._window:
            return {"ok": False}
        try:
            import webview
            sel = self._window.create_file_dialog(
                webview.SAVE_DIALOG,
                save_filename="playlist_vhub.m3u",
                file_types=("Playlists M3U (*.m3u)",),
            )
            if not sel:
                return {"ok": False, "cancelled": True}
            target = sel[0] if isinstance(sel, (list, tuple)) else str(sel)
            return self._music.library.export_m3u(playlist_id=playlist_id, target_path=str(target))
        except Exception as exc:
            return {"ok": False, "error": f"Falha ao exportar M3U: {exc}"}

    # ── Etapa 2: Minha Fila ─────────────────────────────────────────────────
    def queue_get(self) -> dict[str, Any]:
        if not self._music:
            return {"ok": False, "items": []}
        return {"ok": True, "items": self._music.queue.get_items()}

    def queue_add(self, item: dict[str, Any], play_next: bool = False) -> dict[str, Any]:
        if not self._music:
            return {"ok": False}
        return self._music.queue.add(item=item, play_next=play_next)

    def queue_remove(self, qid: str) -> dict[str, Any]:
        if not self._music:
            return {"ok": False}
        return self._music.queue.remove(qid=qid)

    def queue_move(self, from_idx: int, to_idx: int) -> dict[str, Any]:
        if not self._music:
            return {"ok": False}
        return self._music.queue.move(from_idx=int(from_idx), to_idx=int(to_idx))

    def queue_clear(self) -> dict[str, Any]:
        if not self._music:
            return {"ok": False}
        return self._music.queue.clear()

    def queue_save_playlist(self, name: str) -> dict[str, Any]:
        if not self._music:
            return {"ok": False}
        items = self._music.queue.get_items()
        local_ids = [str(i.get("ref_id") or "") for i in items if i.get("source") == "local" and i.get("ref_id")]
        if not local_ids:
            return {"ok": False, "error": "A fila não contém músicas locais para salvar em playlist."}
        return self._music.library.create_playlist(name=name, track_ids=local_ids)
