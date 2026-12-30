"""Gerenciamento centralizado de caminhos do VHub (código vs. %APPDATA%)."""

from __future__ import annotations

import os
from pathlib import Path

APP_NAME = "VHub"

# Diretório raiz do código-fonte
PROJECT_ROOT = Path(__file__).resolve().parent.parent
UI_DIR = PROJECT_ROOT / "ui"
SKINS_DIR = UI_DIR / "skins"


def get_app_data_dir() -> Path:
    r"""Retorna %APPDATA%\VHub (criando a pasta se ainda não existir)."""
    base = os.environ.get("APPDATA")
    if base:
        data_dir = Path(base) / APP_NAME
    else:
        data_dir = Path.home() / f".{APP_NAME.lower()}"
    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir


def get_logs_dir() -> Path:
    logs_dir = get_app_data_dir() / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    return logs_dir


def get_settings_path() -> Path:
    return get_app_data_dir() / "settings.json"


def get_rollback_db_path() -> Path:
    return get_app_data_dir() / "rollback.db"


def get_pc_profile_path() -> Path:
    return get_app_data_dir() / "pc_profile.json"


def get_sensors_live_path() -> Path:
    return get_app_data_dir() / "sensors_live.json"


def get_post_install_catalog_path() -> Path:
    return get_app_data_dir() / "post_install_catalog.json"


def get_post_install_favorites_path() -> Path:
    return get_app_data_dir() / "post_install_favorites.json"


def get_webview_profile_dir() -> Path:
    profile_dir = get_app_data_dir() / "webview_profile"
    profile_dir.mkdir(parents=True, exist_ok=True)
    return profile_dir
