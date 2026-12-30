"""Configurações locais em %APPDATA%\VHub\settings.json com gravação atômica."""

from __future__ import annotations

import json
import logging
import os
import threading
from copy import deepcopy
from typing import Any

from core.paths import get_settings_path

logger = logging.getLogger("vhub.config")

CURRENT_CONFIG_VERSION = 1

DEFAULT_SETTINGS: dict[str, Any] = {
    "config_version": CURRENT_CONFIG_VERSION,
    "skin": "tech-minimal",
    "theme_mode": "dark",
    "optimizer": {
        "dry_run": True,
    },
    "player": {
        "last_provider": "default",
    },
}


class ConfigManager:
    """Gerencia leitura, migração e gravação atômica do settings.json."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._path = get_settings_path()
        self._data: dict[str, Any] = self._load()

    def _merge_defaults(self, loaded: dict[str, Any]) -> dict[str, Any]:
        merged = deepcopy(DEFAULT_SETTINGS)
        for key, value in loaded.items():
            if isinstance(value, dict) and isinstance(merged.get(key), dict):
                merged[key].update(value)
            else:
                merged[key] = value
        merged["config_version"] = CURRENT_CONFIG_VERSION
        return merged

    def _load(self) -> dict[str, Any]:
        if not self._path.exists():
            data = deepcopy(DEFAULT_SETTINGS)
            self._write_atomic(data)
            logger.info("settings.json criado em %s", self._path)
            return data

        try:
            with self._path.open("r", encoding="utf-8") as fp:
                raw = json.load(fp)
            if not isinstance(raw, dict):
                raise ValueError("Conteúdo de settings.json inválido.")
            merged = self._merge_defaults(raw)
            if raw.get("config_version") != CURRENT_CONFIG_VERSION:
                self._write_atomic(merged)
                logger.info("Configuração migrada para versão %s", CURRENT_CONFIG_VERSION)
            return merged
        except Exception as exc:
            logger.error("Falha ao ler settings.json (%s). Restaurando padrão.", exc)
            backup_path = self._path.with_suffix(".corrupted.bak")
            try:
                os.replace(self._path, backup_path)
            except OSError:
                pass
            data = deepcopy(DEFAULT_SETTINGS)
            self._write_atomic(data)
            return data

    def _write_atomic(self, data: dict[str, Any]) -> None:
        """Grava em arquivo temporário + fsync + replace atômico para evitar corrupção."""
        tmp_path = self._path.with_suffix(".json.tmp")
        payload = json.dumps(data, ensure_ascii=False, indent=2)
        with tmp_path.open("w", encoding="utf-8") as fp:
            fp.write(payload)
            fp.flush()
            os.fsync(fp.fileno())
        os.replace(tmp_path, self._path)

    def get_all(self) -> dict[str, Any]:
        with self._lock:
            return deepcopy(self._data)

    def update(self, patch: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            for key, value in patch.items():
                if key == "config_version":
                    continue
                if isinstance(value, dict) and isinstance(self._data.get(key), dict):
                    self._data[key].update(value)
                else:
                    self._data[key] = value
            self._write_atomic(self._data)
            return deepcopy(self._data)
