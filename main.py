"""Ponto de entrada oficial do VHub (Hub normal + janela separada --optimizer)."""

from __future__ import annotations

import argparse
import ctypes
import sys

import webview

from api.hub_api import HubAPI
from api.optimizer_api import OptimizerAPI
from core.config import ConfigManager
from core.lifecycle import LifecycleManager
from core.logger import setup_logging
from core.paths import UI_DIR, get_webview_profile_dir
from modules.music import MusicManager
from modules.music.oauth_popup import install_oauth_popup_support
from modules.scanner.sensor_helper import run_sensor_helper
from core.privileges import is_admin
from core.single_instance import SingleInstanceLock
from modules.optimizer_db import RollbackStore


def _show_native_alert(title: str, message: str) -> None:
    if sys.platform == "win32":
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        user32.MessageBoxW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_uint]
        user32.MessageBoxW.restype = ctypes.c_int
        user32.MessageBoxW(None, message, title, 0x40)
    else:
        print(f"[{title}] {message}")


def run_hub() -> int:
    logger = setup_logging(mode="hub")
    lock = SingleInstanceLock("VHub_Main_Instance")
    if not lock.acquire():
        if lock.acquire_failed:
            _show_native_alert(
                "VHub — Erro de Inicialização",
                f"Não foi possível criar a trava de instância única (erro {lock.last_error}).",
            )
            return 1
        _show_native_alert("VHub", "O VHub já está aberto no seu computador.")
        return 0

    lifecycle = LifecycleManager()
    lifecycle.register_cleanup(lock.release)

    config = ConfigManager()
    music_manager = MusicManager(stop_event=lifecycle.stop_event)
    lifecycle.register_cleanup(music_manager.shutdown)
    hub_api = HubAPI(config=config, music_manager=music_manager)
    entry_html = str((UI_DIR / "index.html").resolve())

    logger.info("Abrindo janela principal do VHub (Admin=%s)", is_admin())
    install_oauth_popup_support()
    window = webview.create_window(
        title="VHub",
        url=entry_html,
        js_api=hub_api,
        width=1220,
        height=760,
        min_size=(960, 620),
        background_color="#0d1117",
    )
    hub_api.set_window(window)
    music_manager.set_parent_window(window, "VHub")
    window.events.closing += music_manager.shutdown
    window.events.closed += lifecycle.shutdown

    try:
        webview.start(
            http_server=True,
            private_mode=False,
            storage_path=str(get_webview_profile_dir()),
            debug=False,
        )
    finally:
        lifecycle.shutdown()
    return 0


def run_optimizer() -> int:
    logger = setup_logging(mode="optimizer")
    if not is_admin():
        logger.warning("Tentativa de abrir --optimizer sem privilégio de Administrador.")
        _show_native_alert(
            "VHub — Otimização",
            "A janela de Otimização deve ser aberta pelo botão dentro do VHub (requer Administrador).",
        )
        return 1

    lock = SingleInstanceLock("VHub_Optimizer_Instance")
    if not lock.acquire():
        if lock.acquire_failed:
            _show_native_alert(
                "VHub — Otimização",
                f"Não foi possível criar a trava de instância única (erro {lock.last_error}).",
            )
            return 1
        _show_native_alert("VHub — Otimização", "A janela de Otimização já está aberta.")
        return 0

    lifecycle = LifecycleManager()
    # Registra o lock antes do banco: no shutdown LIFO o SQLite fecha antes de liberar o mutex.
    lifecycle.register_cleanup(lock.release)
    rollback_store = RollbackStore()
    lifecycle.register_cleanup(rollback_store.close)

    config = ConfigManager()
    opt_api = OptimizerAPI(config=config, rollback_store=rollback_store)
    entry_html = str((UI_DIR / "optimizer.html").resolve())

    logger.info("Abrindo janela separada de Otimização (Admin=True).")
    window = webview.create_window(
        title="VHub — Otimização do Sistema (Administrador)",
        url=entry_html,
        js_api=opt_api,
        width=920,
        height=640,
        min_size=(760, 520),
        background_color="#0d1117",
    )
    window.events.closed += lifecycle.shutdown

    try:
        webview.start(http_server=True, debug=False)
    finally:
        lifecycle.shutdown()
    return 0


def run_helper() -> int:
    logger = setup_logging(mode="sensor_helper")
    if not is_admin():
        logger.warning("Helper de sensores iniciado sem Admin (CPU °C pode ficar indisponível).")
    lock = SingleInstanceLock("VHub_Sensor_Helper")
    if not lock.acquire():
        return 0
    try:
        return run_sensor_helper()
    finally:
        lock.release()


def main() -> int:
    parser = argparse.ArgumentParser(description="VHub — Hub modular para Windows")
    parser.add_argument(
        "--optimizer",
        action="store_true",
        help="Abre a janela isolada de Otimização (processo elevado).",
    )
    parser.add_argument(
        "--sensor-helper",
        action="store_true",
        help="Executa apenas o leitor de sensores em segundo plano (somente leitura).",
    )
    args = parser.parse_args()
    if args.optimizer:
        return run_optimizer()
    if args.sensor_helper:
        return run_helper()
    return run_hub()


if __name__ == "__main__":
    raise SystemExit(main())
