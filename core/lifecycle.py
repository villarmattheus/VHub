"""Gerenciamento de encerramento limpo (Graceful Shutdown) do VHub."""

from __future__ import annotations

import logging
import threading
from typing import Callable

logger = logging.getLogger("vhub.lifecycle")


class LifecycleManager:
    """Centraliza o evento de parada e os callbacks de limpeza ao fechar a janela."""

    def __init__(self) -> None:
        self.stop_event = threading.Event()
        self._callbacks: list[Callable[[], None]] = []
        self._lock = threading.Lock()
        self._closed = False

    def register_cleanup(self, callback: Callable[[], None]) -> None:
        with self._lock:
            self._callbacks.append(callback)

    def shutdown(self) -> None:
        with self._lock:
            if self._closed:
                return
            self._closed = True
            callbacks = list(reversed(self._callbacks))

        logger.info("Iniciando encerramento limpo do VHub...")
        self.stop_event.set()
        for cb in callbacks:
            try:
                cb()
            except Exception as exc:
                logger.warning("Erro durante limpeza de encerramento: %s", exc)
        logger.info("Encerramento limpo concluído.")
