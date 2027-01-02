"""Gerenciador Central de Música do VHub (exclusividade + polling + cache de capa CSP-safe)."""

from __future__ import annotations

import base64
import logging
import ssl
import threading
from typing import Any
from urllib.request import Request, urlopen

from modules.music.base import BaseMusicProvider, TrackState
from modules.music.dock_embed import EmbeddedPlayerDock
from modules.music.spotify import SpotifyProvider
from modules.music.youtube import YouTubeMusicProvider
from modules.music.deezer import DeezerMusicProvider
from modules.music.amazon import AmazonMusicProvider
from modules.music.apple import AppleMusicProvider
from modules.music.engine import MusicCenterEngine
from modules.music.local_library import LocalLibraryManager
from modules.music.queue_manager import QueueManager
from modules.music.radio import RadioManager

logger = logging.getLogger("vhub.music.manager")

MAX_COVER_BYTES = 2 * 1024 * 1024  # 2 MB
_SSL_CTX = ssl.create_default_context()
_SSL_CTX.load_default_certs()


class MusicManager:
    """Coordena todos os provedores de música e garante apenas 1 ativo por vez."""

    def __init__(self, stop_event: threading.Event | None = None) -> None:
        self._lock = threading.Lock()
        self._stop_event = stop_event or threading.Event()
        self._wake_event = threading.Event()
        self._dock_embed = EmbeddedPlayerDock()
        self._providers: dict[str, BaseMusicProvider] = {
            "spotify": SpotifyProvider(dock_embed=self._dock_embed),
            "youtube": YouTubeMusicProvider(dock_embed=self._dock_embed),
            "deezer": DeezerMusicProvider(dock_embed=self._dock_embed),
            "amazon": AmazonMusicProvider(dock_embed=self._dock_embed),
            "apple": AppleMusicProvider(dock_embed=self._dock_embed),
        }
        self._active_id: str | None = None
        self._state = TrackState()
        self._engine = MusicCenterEngine()
        self.radio = RadioManager()
        self.library = LocalLibraryManager()
        self.queue = QueueManager()
        self._cover_cache_url: str = ""
        self._cover_cache_data: str = ""
        self._thread = threading.Thread(target=self._poll_loop, name="vhub-music-poll", daemon=True)
        self._thread.start()

    def set_parent_window(self, window: Any, title: str = "VHub") -> None:
        self._dock_embed.set_parent_window(window, title)

    def toggle_dock_expand(self) -> dict[str, bool]:
        return self._dock_embed.toggle_expand()

    def list_providers(self) -> list[dict[str, Any]]:
        with self._lock:
            return [
                {
                    "id": pid,
                    "name": prov.display_name,
                    "active": pid == self._active_id and prov.is_open(),
                }
                for pid, prov in self._providers.items()
            ]

    def open_provider(self, provider_id: str) -> dict[str, Any]:
        with self._lock:
            target = self._providers.get(provider_id)
            if target is None:
                return {"ok": False, "error": f"Provedor desconhecido: {provider_id}"}

            to_close = [
                (pid, prov)
                for pid, prov in self._providers.items()
                if pid != provider_id and prov.is_open()
            ]
            self._active_id = provider_id

        # Fecha outros provedores fora do lock para evitar deadlock caso
        # o fechamento da janela dispare _on_provider_closed sincronamente.
        for pid, prov in to_close:
            logger.info("Exclusividade: encerrando %s para priorizar %s.", pid, provider_id)
            try:
                prov.close()
            except Exception as exc:
                logger.warning("Erro ao encerrar provedor %s: %s", pid, exc)

        res = target.open_or_focus(on_closed_callback=self._on_provider_closed)
        with self._lock:
            if res.get("ok"):
                if self._active_id == provider_id:
                    self._state = TrackState(
                        provider=provider_id,
                        connected=True,
                        title=f"Abrindo {target.display_name}...",
                        artist="Conectando ao Web Player",
                    )
            elif self._active_id == provider_id:
                self._active_id = None
        return res

    def close_active(self) -> dict[str, Any]:
        with self._lock:
            pid = self._active_id
            prov = self._providers.get(pid) if pid else None
            self._active_id = None
            self._state = TrackState()
        if prov:
            prov.close()
        return {"ok": True}

    def _on_provider_closed(self, provider_id: str) -> None:
        with self._lock:
            if self._active_id == provider_id:
                self._active_id = None
                self._state = TrackState()

    def _fetch_cover_data_uri(self, url: str) -> str:
        if not url or not url.startswith("https://"):
            return ""
        # Capas 500x500 do Deezer ficam nítidas em 50x50 usando 120x120 (~10x mais rápido)
        if "cdn-images.dzcdn.net/images/cover/" in url and "/500x500.jpg" in url:
            url = url.replace("/500x500.jpg", "/120x120.jpg")
        if url == self._cover_cache_url and self._cover_cache_data:
            return self._cover_cache_data
        try:
            req = Request(url, headers={"User-Agent": "VHub-Desktop/2.0"})
            with urlopen(req, timeout=4.0, context=_SSL_CTX) as resp:
                ctype = (resp.headers.get("Content-Type") or "image/jpeg").split(";")[0].strip()
                if not ctype.startswith("image/"):
                    return ""
                raw = resp.read(MAX_COVER_BYTES + 1)
                if len(raw) > MAX_COVER_BYTES:
                    return ""
            encoded = base64.b64encode(raw).decode("ascii")
            data_uri = f"data:{ctype};base64,{encoded}"
            self._cover_cache_url = url
            self._cover_cache_data = data_uri
            return data_uri
        except Exception as exc:
            logger.debug("Falha ao baixar capa (%s): %s", url, exc)
            return ""

    def _poll_loop(self) -> None:
        while not self._stop_event.is_set():
            prov = None
            with self._lock:
                if self._active_id:
                    prov = self._providers.get(self._active_id)

            if prov is not None and prov.is_open():
                new_state = prov.read_state()
                if new_state is not None:
                    if new_state.cover_url:
                        new_state.cover_data = self._fetch_cover_data_uri(new_state.cover_url)
                    with self._lock:
                        if self._active_id == prov.provider_id:
                            self._state = new_state
                    self._engine.record_track(new_state)
            if self._stop_event.is_set():
                break
            self._wake_event.wait(0.22)
            self._wake_event.clear()

    def get_state(self) -> dict[str, Any]:
        with self._lock:
            return self._state.to_dict()

    def get_music_center_state(self) -> dict[str, Any]:
        with self._lock:
            active_id = self._active_id
            cur = self._state
            open_map = {pid: prov.is_open() for pid, prov in self._providers.items()}
        return self._engine.build_state(active_id, cur, open_map)

    def clear_music_history(self) -> dict[str, Any]:
        return self._engine.clear_history()

    def pause_streaming_for_local(self) -> None:
        with self._lock:
            prov = self._providers.get(self._active_id) if self._active_id else None
        if prov is not None and prov.is_open():
            try:
                prov.pause_only()
            except Exception:
                pass

    def control(self, action: str, value: Any = None) -> dict[str, Any]:
        with self._lock:
            prov = self._providers.get(self._active_id) if self._active_id else None
        if prov is None or not prov.is_open():
            return {"ok": False, "error": "Nenhum serviço de música aberto."}

        ok = False
        if action == "play_pause":
            ok = prov.play_pause()
        elif action == "next":
            ok = prov.next_track()
        elif action == "prev":
            ok = prov.prev_track()
        elif action == "shuffle":
            ok = prov.toggle_shuffle()
        elif action == "repeat":
            ok = prov.toggle_repeat()
        elif action == "like":
            ok = prov.toggle_like()
        elif action == "dislike":
            ok = prov.toggle_dislike()
        elif action == "mute":
            ok = prov.toggle_mute()
        elif action == "seek" and value is not None:
            ok = prov.seek_ratio(float(value))
        elif action == "volume" and value is not None:
            ok = prov.set_volume(int(value))
        else:
            return {"ok": False, "error": f"Ação inválida: {action}"}

        if ok:
            self._wake_event.set()
        return {"ok": ok}

    def shutdown(self) -> None:
        self._stop_event.set()
        self._wake_event.set()
        with self._lock:
            provs = list(self._providers.values())
            self._active_id = None
            self._state = TrackState()
        for prov in provs:
            try:
                if prov.is_open():
                    prov.pause_only()
            except Exception as exc:
                logger.debug("Falha ao pausar provedor %s no shutdown: %s", prov.provider_id, exc)
            try:
                prov.close()
            except Exception as exc:
                logger.warning("Erro ao fechar provedor %s no shutdown: %s", prov.provider_id, exc)
        self.library.shutdown()
        if self._thread.is_alive() and threading.current_thread() is not self._thread:
            self._thread.join(timeout=2.0)
            if self._thread.is_alive():
                logger.warning("Thread de monitoramento de música não finalizou dentro do tempo limite.")
        logger.info("MusicManager encerrado com segurança.")
