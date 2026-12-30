r"""Configurações locais em %APPDATA%\VHub\settings.json com gravação atômica."""

from __future__ import annotations

import json
import logging
import os
import sys
import threading
from contextlib import contextmanager
from copy import deepcopy
from typing import Any, Iterator

from core.paths import get_settings_path

if sys.platform == "win32":
    import msvcrt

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
    """Gerencia leitura, migração e gravação atômica do settings.json com lock entre processos."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._path = get_settings_path()
        self._lock_path = self._path.with_suffix(".json.lock")
        self._data: dict[str, Any] = self._load()

    @contextmanager
    def _cross_process_lock(self) -> Iterator[None]:
        """Serializa acesso ao settings.json entre processos (Hub e Otimizador)."""
        if sys.platform != "win32":
            yield
            return
        self._lock_path.parent.mkdir(parents=True, exist_ok=True)
        with self._lock_path.open("a+b") as lock_fp:
            lock_fp.seek(0, os.SEEK_END)
            if lock_fp.tell() == 0:
                lock_fp.write(b"\0")
                lock_fp.flush()
            lock_fp.seek(0)
            msvcrt.locking(lock_fp.fileno(), msvcrt.LK_LOCK, 1)
            try:
                yield
            finally:
                lock_fp.seek(0)
                msvcrt.locking(lock_fp.fileno(), msvcrt.LK_UNLCK, 1)

    def _merge_defaults(self, loaded: dict[str, Any]) -> dict[str, Any]:
        merged = deepcopy(DEFAULT_SETTINGS)
        for key, value in loaded.items():
            if isinstance(value, dict) and isinstance(merged.get(key), dict):
                merged[key].update(value)
            else:
                merged[key] = value
        merged["config_version"] = CURRENT_CONFIG_VERSION
        return merged

    def _read_disk_locked(self) -> dict[str, Any]:
        if not self._path.exists():
            return deepcopy(DEFAULT_SETTINGS)
        with self._path.open("r", encoding="utf-8") as fp:
            raw = json.load(fp)
        if not isinstance(raw, dict):
            raise ValueError("Conteúdo de settings.json inválido.")
        return self._merge_defaults(raw)

    def _load(self) -> dict[str, Any]:
        with self._lock, self._cross_process_lock():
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
        tmp_path = self._path.with_suffix(f".{os.getpid()}.json.tmp")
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
        with self._lock, self._cross_process_lock():
            try:
                current = self._read_disk_locked()
            except Exception as exc:
                logger.warning("Erro ao reler settings.json antes de salvar (%s). Usando cache em memória.", exc)
                current = deepcopy(self._data)
            for key, value in patch.items():
                if key == "config_version":
                    continue
                if isinstance(value, dict) and isinstance(current.get(key), dict):
                    current[key].update(value)
                else:
                    current[key] = value
            self._write_atomic(current)
            self._data = current
            return deepcopy(self._data)
