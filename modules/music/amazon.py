"""Provedor isolado do Amazon Music Web Player (music.amazon.com.br) via PyWebView/WebView2."""

from __future__ import annotations

import json
import logging
import threading
from typing import Any, Callable

import webview

from modules.music.base import BaseMusicProvider, TrackState

logger = logging.getLogger("vhub.music.amazon")

AMAZON_MUSIC_URL = "https://music.amazon.com.br"

_JS_READ_STATE = r"""
(() => {
  try {
    const titleEl = document.querySelector('[data-testid="MiniPlayer_Title"]');
    const ms = navigator.mediaSession;
    const msMeta = ms && ms.metadata ? ms.metadata : null;

    let title = titleEl ? (titleEl.textContent || '').trim() : '';
    if (!title && msMeta && msMeta.title) title = String(msMeta.title).trim();

    let artist = '';
    const slider = document.querySelector('[data-testid="Slider,MiniPlayer_ProgressSlider"]');
    const bar = slider && slider.parentElement ? slider.parentElement.parentElement : null;
    if (bar) {
      const artistLinks = bar.querySelectorAll('a[href*="/artists/"]');
      if (artistLinks.length) {
        artist = Array.from(artistLinks).map((a) => (a.textContent || '').trim()).filter(Boolean).join(', ');
      }
    }
    if (!artist && msMeta && msMeta.artist) artist = String(msMeta.artist).trim();

    let coverUrl = '';
    if (bar) {
      const img = bar.querySelector('img');
      if (img) coverUrl = img.currentSrc || img.getAttribute('src') || '';
    }
    if (!coverUrl && msMeta && Array.isArray(msMeta.artwork) && msMeta.artwork.length) {
      coverUrl = msMeta.artwork[msMeta.artwork.length - 1].src || msMeta.artwork[0].src || '';
    }

    const v = document.querySelector('video') || document.querySelector('audio');
    const pauseBtn = document.querySelector('[data-testid="IconButton,MiniPlayer_Pause"]');
    const playBtn = document.querySelector('[data-testid="IconButton,MiniPlayer_Play"]');
    let isPlaying = false;
    if (pauseBtn) isPlaying = true;
    else if (playBtn) isPlaying = false;
    else if (v) isPlaying = !v.paused && !v.ended;
    else if (ms && ms.playbackState) isPlaying = ms.playbackState === 'playing';

    let elapsed = 0;
    let duration = 0;
    if (v && Number.isFinite(v.duration) && v.duration > 0) {
      duration = Math.round(v.duration);
      elapsed = Math.round(v.currentTime || 0);
    }

    let isLiked = false;
    if (document.querySelector('[data-testid="IconButton,MiniPlayer_Follow_Follow"]')) isLiked = true;
    else if (document.querySelector('[data-testid="IconButton,MiniPlayer_Follow_Unfollow"]')) isLiked = false;

    let volume = 75;
    let isMuted = false;
    if (v) {
      volume = Math.max(0, Math.min(100, Math.round((v.volume ?? 0.75) * 100)));
      isMuted = Boolean(v.muted) || volume === 0;
    }

    return {
      ok: true,
      title,
      artist,
      cover_url: coverUrl,
      is_playing: isPlaying,
      elapsed,
      duration,
      is_liked: isLiked,
      is_muted: isMuted,
      volume,
    };
  } catch (e) {
    return null;
  }
})()
"""


class AmazonMusicProvider(BaseMusicProvider):
    """Controla o Amazon Music Web Player ancorado nativamente dentro do VHub."""

    provider_id = "amazon"
    display_name = "Amazon Music"

    def __init__(self, dock_embed: Any = None) -> None:
        self._lock = threading.Lock()
        self._window: Any = None
        self._loaded = False
        self._dock_embed = dock_embed
        self._on_closed_cb: Callable[[str], None] | None = None

    def is_open(self) -> bool:
        with self._lock:
            return self._window is not None

    def open_or_focus(self, on_closed_callback: Any = None) -> dict[str, Any]:
        with self._lock:
            self._on_closed_cb = on_closed_callback
            if self._window is not None:
                if self._dock_embed is not None:
                    self._dock_embed.toggle_expand()
                    return {"ok": True, "status": "toggled"}
                try:
                    self._window.restore()
                    return {"ok": True, "status": "focused"}
                except Exception:
                    self._window = None
                    self._loaded = False

            self._loaded = False
            title = "VHub — Amazon Music Embed Real" if self._dock_embed is not None else "VHub — Amazon Music"
            win = webview.create_window(
                title=title,
                url=AMAZON_MUSIC_URL,
                width=920,
                height=680,
                min_size=(640, 480),
                frameless=(self._dock_embed is not None),
                background_color="#0f1111",
            )
            win.events.loaded += self._handle_loaded
            win.events.closed += self._handle_closed
            self._window = win
            if self._dock_embed is not None:
                self._dock_embed.attach(self.provider_id, win, title, start_expanded=True)
            logger.info("Janela do Amazon Music criada.")
            return {"ok": True, "status": "opened"}

    def _handle_loaded(self) -> None:
        with self._lock:
            self._loaded = True
        if self._dock_embed is not None:
            self._dock_embed.mark_loaded()
        logger.info("Amazon Music carregado.")

    def _handle_closed(self) -> None:
        cb = None
        with self._lock:
            self._window = None
            self._loaded = False
            cb = self._on_closed_cb
        if self._dock_embed is not None:
            self._dock_embed.detach()
        logger.info("Janela do Amazon Music fechada.")
        if cb:
            try:
                cb(self.provider_id)
            except Exception as exc:
                logger.warning("Erro no callback de fechamento do Amazon Music: %s", exc)

    def close(self) -> None:
        win = None
        with self._lock:
            win = self._window
            self._window = None
            self._loaded = False
        if self._dock_embed is not None:
            self._dock_embed.detach()
        if win is not None:
            try:
                win.destroy()
            except Exception as exc:
                logger.debug("Janela do Amazon Music já encerrada: %s", exc)

    def _eval(self, script: str) -> Any:
        with self._lock:
            win = self._window
            loaded = self._loaded
        if win is None or not loaded:
            return None
        try:
            return win.evaluate_js(script)
        except Exception:
            return None

    def read_state(self) -> TrackState | None:
        raw = self._eval(_JS_READ_STATE)
        if raw is None:
            if self.is_open():
                return TrackState(
                    provider=self.provider_id,
                    connected=True,
                    title="Carregando Amazon Music...",
                    artist="Faça login se for o primeiro acesso",
                )
            return None

        data: dict[str, Any] | None = None
        if isinstance(raw, dict):
            data = raw
        elif isinstance(raw, str):
            try:
                parsed = json.loads(raw)
                if isinstance(parsed, dict):
                    data = parsed
            except Exception:
                return None

        if not data:
            return None

        title = str(data.get("title") or "")
        artist = str(data.get("artist") or "")
        if not title:
            title = "Amazon Music pronto"
            artist = "Escolha uma música para tocar"

        return TrackState(
            provider=self.provider_id,
            connected=True,
            is_playing=bool(data.get("is_playing")),
            title=title,
            artist=artist,
            cover_url=str(data.get("cover_url") or ""),
            elapsed=max(0, int(data.get("elapsed") or 0)),
            duration=max(0, int(data.get("duration") or 0)),
            is_liked=bool(data.get("is_liked")),
            is_muted=bool(data.get("is_muted")),
            volume=max(0, min(100, int(data.get("volume") if data.get("volume") is not None else 75))),
        )

    def _click_any(self, selectors: list[str]) -> bool:
        sel_json = json.dumps(selectors)
        js = f"""
        (() => {{
          const selectors = {sel_json};
          for (const sel of selectors) {{
            const btn = document.querySelector(sel);
            if (btn) {{
              btn.click();
              return true;
            }}
          }}
          return false;
        }})()
        """
        return bool(self._eval(js))

    def play_pause(self) -> bool:
        return self._click_any([
            '[data-testid="IconButton,MiniPlayer_Pause"]',
            '[data-testid="IconButton,MiniPlayer_Play"]',
        ])

    def pause_only(self) -> bool:
        js = """
        (() => {
          const btn = document.querySelector('[data-testid="IconButton,MiniPlayer_Pause"]');
          if (btn) { btn.click(); return true; }
          const v = document.querySelector('video') || document.querySelector('audio');
          if (v && !v.paused) { v.pause(); return true; }
          return false;
        })()
        """
        return bool(self._eval(js))

    def next_track(self) -> bool:
        return self._click_any(['[data-testid="IconButton,MiniPlayer_NextButton"]'])

    def prev_track(self) -> bool:
        return self._click_any(['[data-testid="IconButton,MiniPlayer_PreviousButton"]'])

    def toggle_shuffle(self) -> bool:
        return self._click_any([
            'button[aria-label*="aleat" i]',
            'button[aria-label*="shuffle" i]',
        ])

    def toggle_repeat(self) -> bool:
        return self._click_any([
            'button[aria-label*="repet" i]',
            'button[aria-label*="repeat" i]',
        ])

    def toggle_like(self) -> bool:
        return self._click_any([
            '[data-testid="IconButton,MiniPlayer_Follow_Follow"]',
            '[data-testid="IconButton,MiniPlayer_Follow_Unfollow"]',
        ])

    def toggle_mute(self) -> bool:
        js = """
        (() => {
          const v = document.querySelector('video') || document.querySelector('audio');
          if (v) { v.muted = !v.muted; return true; }
          const btn = document.querySelector('[data-testid="IconButton,VolumeSliderIconButton"]');
          if (btn) { btn.click(); return true; }
          return false;
        })()
        """
        return bool(self._eval(js))

    def seek_ratio(self, ratio: float) -> bool:
        clamped = max(0.0, min(1.0, float(ratio)))
        js = f"""
        (() => {{
          const v = document.querySelector('video') || document.querySelector('audio');
          if (v && Number.isFinite(v.duration) && v.duration > 0) {{
            v.currentTime = v.duration * {clamped:.6f};
            return true;
          }}
          return false;
        }})()
        """
        return bool(self._eval(js))

    def set_volume(self, volume: int) -> bool:
        clamped = max(0, min(100, int(volume)))
        js = f"""
        (() => {{
          const v = document.querySelector('video') || document.querySelector('audio');
          if (v) {{
            v.volume = {clamped / 100.0:.4f};
            v.muted = ({clamped} === 0);
            return true;
          }}
          return false;
        }})()
        """
        return bool(self._eval(js))
