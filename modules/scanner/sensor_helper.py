"""Helper leve e isolado de leitura de sensores (--sensor-helper).

Roda elevado (instalado como Tarefa Agendada pelo futuro VHub-Setup.exe) e
grava apenas dados de leitura em %APPDATA%\\VHub\\sensors_live.json a cada 1s,
permitindo que o Hub principal exiba CPU °C ao vivo SEM precisar de Admin.
"""

from __future__ import annotations

import json
import logging
import os
import threading
import time
from typing import Any

from core.paths import get_sensors_live_path
from modules.scanner.lhm_reader import NativeLHMReader

logger = logging.getLogger("vhub.scanner.sensor_helper")


def _write_sensors_atomic(payload: dict[str, Any]) -> None:
    path = get_sensors_live_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(f".{os.getpid()}.json.tmp")
    raw = json.dumps(payload, ensure_ascii=False)
    with tmp_path.open("w", encoding="utf-8") as fp:
        fp.write(raw)
        fp.flush()
    os.replace(tmp_path, path)


def read_helper_snapshot(max_age_sec: float = 5.0) -> dict[str, Any] | None:
    """Lê o arquivo gerado pelo --sensor-helper se estiver recente."""
    path = get_sensors_live_path()
    if not path.exists():
        return None
    try:
        with path.open("r", encoding="utf-8") as fp:
            data = json.load(fp)
        if not isinstance(data, dict):
            return None
        updated_at = float(data.get("updated_at") or 0.0)
        if (time.time() - updated_at) > max_age_sec:
            return None
        return data
    except Exception:
        return None


def run_sensor_helper(
    stop_event: threading.Event | None = None,
    interval_sec: float = 1.0,
) -> int:
    """Loop contínuo de leitura nativa de sensores (CPU/GPU % e °C)."""
    stopper = stop_event or threading.Event()
    reader = NativeLHMReader()
    logger.info("Iniciando helper de sensores VHub (intervalo=%.1fs)...", interval_sec)
    try:
        while not stopper.is_set():
            started = time.monotonic()
            data = reader.read()
            if data:
                data["source"] = "lhm-helper"
                data["updated_at"] = time.time()
                try:
                    _write_sensors_atomic(data)
                except OSError as exc:
                    logger.debug("Falha ao gravar sensors_live.json: %s", exc)
            elapsed = time.monotonic() - started
            stopper.wait(max(0.25, interval_sec - elapsed))
    except KeyboardInterrupt:
        pass
    finally:
        reader.close()
        logger.info("Helper de sensores VHub encerrado.")
    return 0
