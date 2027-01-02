"""VHub Music Engine — núcleo estrutural do VHub Music Center (Etapa 1).

Centraliza catálogo de serviços, matriz real de capacidades e histórico local
observado pelo próprio VHub, sem alterar nenhum dos Web Players existentes
e sem misturar configurações técnicas da Central de Áudio.
"""

from __future__ import annotations

import json
import logging
import threading
import time
from typing import Any

from core.paths import get_app_data_dir
from modules.music.base import TrackState

logger = logging.getLogger("vhub.music.engine")

_MAX_HISTORY = 200

_PLACEHOLDER_PREFIXES = (
    "nenhuma faixa",
    "abrindo ",
    "carregando ",
    "spotify pronto",
    "youtube music pronto",
    "deezer pronto",
    "amazon music pronto",
    "apple music pronto",
)

# Catálogo oficial e honesto dos serviços (5 integrados + 4 planejados).
SERVICE_CATALOG: list[dict[str, Any]] = [
    {
        "id": "spotify",
        "name": "Spotify",
        "status": "integrated",
        "integration_type": "Player incorporado",
        "availability": "Disponível",
        "description": "Web Player oficial do Spotify ancorado nativamente no VHub.",
        "capabilities": {
            "play_pause": True,
            "next_prev": True,
            "shuffle": True,
            "repeat": True,
            "seek": True,
            "volume_mute": True,
            "like": True,
            "auto_expand": True,
            "dynamic_tint": False,
        },
        "notes": "Remover curtida via botão verde abre o menu de playlists no Web Player atual.",
    },
    {
        "id": "youtube",
        "name": "YouTube Music",
        "status": "integrated",
        "integration_type": "Player incorporado",
        "availability": "Disponível",
        "description": "Web Player oficial do YouTube Music ancorado nativamente no VHub.",
        "capabilities": {
            "play_pause": True,
            "next_prev": True,
            "shuffle": True,
            "repeat": True,
            "seek": True,
            "volume_mute": True,
            "like": True,
            "auto_expand": True,
            "dynamic_tint": False,
        },
        "notes": "Inclui controle de Gostei/Não gostei e barra de progresso vermelha original.",
    },
    {
        "id": "deezer",
        "name": "Deezer",
        "status": "integrated",
        "integration_type": "Player incorporado",
        "availability": "Disponível",
        "description": "Web Player oficial do Deezer ancorado nativamente no VHub.",
        "capabilities": {
            "play_pause": True,
            "next_prev": True,
            "shuffle": True,
            "repeat": True,
            "seek": True,
            "volume_mute": True,
            "like": True,
            "auto_expand": True,
            "dynamic_tint": False,
        },
        "notes": "Controle real de volume e seek via API nativa window.dzPlayer.",
    },
    {
        "id": "amazon",
        "name": "Amazon Music",
        "status": "integrated",
        "integration_type": "Player incorporado",
        "availability": "Disponível",
        "description": "Web Player oficial do Amazon Music ancorado nativamente no VHub.",
        "capabilities": {
            "play_pause": True,
            "next_prev": True,
            "shuffle": True,
            "repeat": True,
            "seek": True,
            "volume_mute": True,
            "like": True,
            "auto_expand": True,
            "dynamic_tint": False,
        },
        "notes": "Auto-expansão para avisos, letra e menu de três pontinhos; tempo visível no hover da barra.",
    },
    {
        "id": "apple",
        "name": "Apple Music",
        "status": "integrated",
        "integration_type": "Player incorporado",
        "availability": "Disponível",
        "description": "Web Player oficial (MusicKit) ancorado com cor dinâmica da capa.",
        "capabilities": {
            "play_pause": True,
            "next_prev": True,
            "shuffle": True,
            "repeat": True,
            "seek": True,
            "volume_mute": True,
            "like": False,
            "auto_expand": True,
            "dynamic_tint": True,
        },
        "notes": "Curtir fica dentro do menu contextual (...). Cor de fundo acompanha a capa via MusicKit.",
    },
    {
        "id": "soundcloud",
        "name": "SoundCloud",
        "status": "planned",
        "integration_type": "Planejado",
        "availability": "Etapa 6",
        "description": "Integração planejada para a Etapa 6 (Expansão) após validar API/player oficial.",
        "capabilities": {},
        "notes": "Ainda não implementado.",
    },
    {
        "id": "tidal",
        "name": "TIDAL",
        "status": "planned",
        "integration_type": "Planejado",
        "availability": "Etapa 6",
        "description": "Integração planejada para a Etapa 6 (Expansão) conforme disponibilidade oficial.",
        "capabilities": {},
        "notes": "Ainda não implementado.",
    },
    {
        "id": "qobuz",
        "name": "Qobuz",
        "status": "planned",
        "integration_type": "Planejado",
        "availability": "Etapa 6",
        "description": "Integração planejada para a Etapa 6 (Expansão) conforme disponibilidade oficial.",
        "capabilities": {},
        "notes": "Ainda não implementado.",
    },
    {
        "id": "bandcamp",
        "name": "Bandcamp",
        "status": "planned",
        "integration_type": "Planejado",
        "availability": "Etapa 6",
        "description": "Integração planejada para a Etapa 6 (Expansão) conforme disponibilidade oficial.",
        "capabilities": {},
        "notes": "Ainda não implementado.",
    },
]

_CAPABILITY_LABELS: list[tuple[str, str]] = [
    ("play_pause", "Play/Pause"),
    ("next_prev", "Próxima/Anterior"),
    ("shuffle", "Aleatório"),
    ("repeat", "Repetir"),
    ("seek", "Seek"),
    ("volume_mute", "Volume/Mudo"),
    ("like", "Curtir"),
    ("auto_expand", "Auto-expansão"),
    ("dynamic_tint", "Cor da capa"),
]


class MusicHistoryStore:
    """Armazena localmente (%APPDATA%\\VHub\\music_history.json) apenas reproduções reais."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._path = get_app_data_dir() / "music_history.json"
        self._items: list[dict[str, Any]] = []
        self._last_key = ""
        self._load()

    def _load(self) -> None:
        try:
            if not self._path.exists():
                return
            raw = json.loads(self._path.read_text(encoding="utf-8"))
            if isinstance(raw, list):
                self._items = [x for x in raw if isinstance(x, dict)][:_MAX_HISTORY]
                if self._items:
                    top = self._items[0]
                    self._last_key = f"{top.get('provider','')}|{top.get('title','')}|{top.get('artist','')}"
        except Exception as exc:
            logger.debug("Falha ao carregar histórico musical: %s", exc)

    def _save_locked(self) -> None:
        try:
            tmp = self._path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self._items[:_MAX_HISTORY], ensure_ascii=False, indent=2), encoding="utf-8")
            tmp.replace(self._path)
        except Exception as exc:
            logger.debug("Falha ao salvar histórico musical: %s", exc)

    def record(self, state: TrackState) -> None:
        title = (state.title or "").strip()
        artist = (state.artist or "").strip()
        provider = (state.provider or "").strip()
        if not title or not provider or provider == "default":
            return
        low = title.lower()
        if any(low.startswith(p) for p in _PLACEHOLDER_PREFIXES):
            return
        key = f"{provider}|{title}|{artist}"
        with self._lock:
            if key == self._last_key:
                return
            self._last_key = key
            entry = {
                "provider": provider,
                "title": title,
                "artist": artist,
                "duration": max(0, int(state.duration or 0)),
                "played_at": int(time.time()),
            }
            self._items.insert(0, entry)
            self._items = self._items[:_MAX_HISTORY]
            self._save_locked()

    def recent(self, limit: int = 12) -> list[dict[str, Any]]:
        with self._lock:
            return list(self._items[:max(1, min(limit, _MAX_HISTORY))])

    def count(self) -> int:
        with self._lock:
            return len(self._items)

    def clear(self) -> dict[str, Any]:
        with self._lock:
            self._items = []
            self._last_key = ""
            self._save_locked()
        return {"ok": True}


class MusicCenterEngine:
    """Fornece dados reais consolidados para as áreas do VHub Music Center."""

    def __init__(self) -> None:
        self._history = MusicHistoryStore()

    def record_track(self, state: TrackState) -> None:
        if state.connected and state.is_playing:
            self._history.record(state)

    def clear_history(self) -> dict[str, Any]:
        return self._history.clear()

    def build_state(self, active_id: str | None, current_state: TrackState, open_map: dict[str, bool]) -> dict[str, Any]:
        services = []
        for entry in SERVICE_CATALOG:
            sid = entry["id"]
            is_open = bool(open_map.get(sid, False))
            is_active = sid == active_id and is_open
            services.append({
                **entry,
                "connected": is_active,
                "is_open": is_open,
            })
        return {
            "active_provider": active_id or "",
            "now_playing": current_state.to_dict(),
            "services": services,
            "capability_labels": [{"key": k, "label": lbl} for k, lbl in _CAPABILITY_LABELS],
            "recent_history": self._history.recent(12),
            "history_count": self._history.count(),
            "integrated_count": sum(1 for s in SERVICE_CATALOG if s["status"] == "integrated"),
            "planned_count": sum(1 for s in SERVICE_CATALOG if s["status"] == "planned"),
        }
