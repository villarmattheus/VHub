"""Minha Fila — fila de reprodução persistente para Biblioteca local, Rádio e itens marcados."""

from __future__ import annotations

import json
import logging
import secrets
import threading
from typing import Any

from core.paths import get_app_data_dir

logger = logging.getLogger("vhub.music.queue")


class QueueManager:
    """Gerencia fila local unificada identificando claramente a origem de cada item."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._path = get_app_data_dir() / "music_queue.json"
        self._items: list[dict[str, Any]] = []
        self._load()

    def _load(self) -> None:
        try:
            if self._path.exists():
                raw = json.loads(self._path.read_text(encoding="utf-8"))
                if isinstance(raw, list):
                    self._items = [x for x in raw if isinstance(x, dict) and x.get("qid")]
        except Exception as exc:
            logger.debug("Falha ao carregar fila: %s", exc)

    def _save_locked(self) -> None:
        try:
            tmp = self._path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self._items[:300], ensure_ascii=False, indent=2), encoding="utf-8")
            tmp.replace(self._path)
        except Exception as exc:
            logger.debug("Falha ao salvar fila: %s", exc)

    def get_items(self) -> list[dict[str, Any]]:
        with self._lock:
            return list(self._items)

    def add(self, item: dict[str, Any], play_next: bool = False) -> dict[str, Any]:
        entry = {
            "qid": secrets.token_hex(5),
            "source": str(item.get("source") or "local"),
            "ref_id": str(item.get("ref_id") or ""),
            "title": str(item.get("title") or "Faixa")[:120],
            "artist": str(item.get("artist") or "")[:120],
            "url": str(item.get("url") or ""),
        }
        with self._lock:
            if play_next:
                self._items.insert(0, entry)
            else:
                self._items.append(entry)
            self._save_locked()
            return {"ok": True, "item": entry, "items": list(self._items)}

    def remove(self, qid: str) -> dict[str, Any]:
        with self._lock:
            self._items = [x for x in self._items if x.get("qid") != qid]
            self._save_locked()
            return {"ok": True, "items": list(self._items)}

    def move(self, from_idx: int, to_idx: int) -> dict[str, Any]:
        with self._lock:
            n = len(self._items)
            if 0 <= from_idx < n and 0 <= to_idx < n and from_idx != to_idx:
                item = self._items.pop(from_idx)
                self._items.insert(to_idx, item)
                self._save_locked()
            return {"ok": True, "items": list(self._items)}

    def clear(self) -> dict[str, Any]:
        with self._lock:
            self._items = []
            self._save_locked()
            return {"ok": True, "items": []}
