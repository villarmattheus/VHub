"""Provedor isolado do Apple Music Web Player (music.apple.com/br) via PyWebView/WebView2."""

from __future__ import annotations

import json
import logging
import threading
from typing import Any, Callable

import webview

from modules.music.base import BaseMusicProvider, TrackState

logger = logging.getLogger("vhub.music.apple")

APPLE_MUSIC_URL = "https://music.apple.com/br/"

_JS_READ_STATE = r"""
(() => {
  try {
    const inst = window.MusicKit && typeof window.MusicKit.getInstance === 'function'
      ? window.MusicKit.getInstance()
      : null;
    const audio = document.querySelector('#apple-music-player') || document.querySelector('audio');

    let title = '';
    let artist = '';
    let coverUrl = '';
    let isPlaying = false;
    let elapsed = 0;
    let duration = 0;
    let shuffleMode = 'off';
    let repeatMode = 'off';
    let volume = 75;
    let isMuted = false;

    if (inst) {
      const item = inst.nowPlayingItem;
      if (item) {
        title = String(item.title || (item.attributes && item.attributes.name) || '').trim();
        artist = String(item.artistName || (item.attributes && item.attributes.artistName) || '').trim();
        const art = item.attributes && item.attributes.artwork && item.attributes.artwork.url;
        if (art) {
          coverUrl = String(art).replace('{w}', '120').replace('{h}', '120');
        }
      }
      isPlaying = Boolean(inst.isPlaying);
      if (Number.isFinite(inst.currentPlaybackTime)) {
        elapsed = Math.max(0, Math.round(inst.currentPlaybackTime));
      }
      if (Number.isFinite(inst.currentPlaybackDuration) && inst.currentPlaybackDuration > 0) {
        duration = Math.max(0, Math.round(inst.currentPlaybackDuration));
      }
      if (Number(inst.shuffleMode) === 1) shuffleMode = 'normal';
      if (Number(inst.repeatMode) === 2) repeatMode = 'context';
      else if (Number(inst.repeatMode) === 1) repeatMode = 'track';
      if (Number.isFinite(inst.volume)) {
        volume = Math.max(0, Math.min(100, Math.round(inst.volume * 100)));
      }
    }

    if (!title) {
      const tEl = document.querySelector('[data-testid="lcd-metadata"] [data-testid="marquee-text-item"]');
      if (tEl) title = (tEl.textContent || '').trim();
    }
    if (!artist) {
      const aEl = document.querySelector('[data-testid="marquee-text-item-button"]');
      if (aEl) artist = (aEl.textContent || '').trim();
    }
    if (!coverUrl) {
      const img = document.querySelector('[data-testid="player-lcd-artwork"] img');
      if (img) coverUrl = img.currentSrc || img.getAttribute('src') || '';
    }

    if (audio) {
      if (!duration && Number.isFinite(audio.duration) && audio.duration > 0) {
        duration = Math.round(audio.duration);
      }
      if (!elapsed && Number.isFinite(audio.currentTime) && audio.currentTime > 0) {
        elapsed = Math.round(audio.currentTime);
      }
      if (!inst) {
        isPlaying = !audio.paused && !audio.ended;
        volume = Math.max(0, Math.min(100, Math.round((audio.volume ?? 0.75) * 100)));
      }
      isMuted = Boolean(audio.muted) || volume === 0;
    } else {
      isMuted = volume === 0;
    }

    return {
      ok: true,
      title,
      artist,
      cover_url: coverUrl,
      is_playing: isPlaying,
      elapsed,
      duration,
      shuffle_mode: shuffleMode,
      repeat_mode: repeatMode,
      is_muted: isMuted,
      volume,
    };
  } catch (e) {
    return null;
  }
})()
"""


class AppleMusicProvider(BaseMusicProvider):
    """Controla o Apple Music Web Player ancorado nativamente dentro do VHub via MusicKit JS."""

    provider_id = "apple"
    display_name = "Apple Music"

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
            title = "VHub — Apple Music Embed Real" if self._dock_embed is not None else "VHub — Apple Music"
            win = webview.create_window(
                title=title,
                url=APPLE_MUSIC_URL,
                width=920,
                height=680,
                min_size=(640, 480),
                frameless=(self._dock_embed is not None),
                background_color="#1f1f1f",
            )
            win.events.loaded += self._handle_loaded
            win.events.closed += self._handle_closed
            self._window = win
            if self._dock_embed is not None:
                self._dock_embed.attach(self.provider_id, win, title, start_expanded=True)
            logger.info("Janela do Apple Music criada.")
            return {"ok": True, "status": "opened"}

    def _handle_loaded(self) -> None:
        with self._lock:
            self._loaded = True
        if self._dock_embed is not None:
            self._dock_embed.mark_loaded()
        logger.info("Apple Music carregado.")

    def _handle_closed(self) -> None:
        cb = None
        with self._lock:
            self._window = None
            self._loaded = False
            cb = self._on_closed_cb
        if self._dock_embed is not None:
            self._dock_embed.detach()
        logger.info("Janela do Apple Music fechada.")
        if cb:
            try:
                cb(self.provider_id)
            except Exception as exc:
                logger.warning("Erro no callback de fechamento do Apple Music: %s", exc)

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
                logger.debug("Janela do Apple Music já encerrada: %s", exc)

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
                    title="Carregando Apple Music...",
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
            title = "Apple Music pronto"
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
            shuffle_mode=str(data.get("shuffle_mode") or "off"),
            repeat_mode=str(data.get("repeat_mode") or "off"),
            is_muted=bool(data.get("is_muted")),
            volume=max(0, min(100, int(data.get("volume") if data.get("volume") is not None else 75))),
        )

    def play_pause(self) -> bool:
        js = """
        (() => {
          const inst = window.MusicKit && window.MusicKit.getInstance && window.MusicKit.getInstance();
          if (inst) {
            if (inst.isPlaying) inst.pause(); else inst.play();
            return true;
          }
          const btn = document.querySelector('amp-playback-controls-play .playback-play__pause, amp-playback-controls-play .playback-play__play');
          if (btn) { btn.click(); return true; }
          return false;
        })()
        """
        return bool(self._eval(js))

    def pause_only(self) -> bool:
        js = """
        (() => {
          const inst = window.MusicKit && window.MusicKit.getInstance && window.MusicKit.getInstance();
          if (inst && inst.isPlaying) { inst.pause(); return true; }
          const a = document.querySelector('#apple-music-player') || document.querySelector('audio');
          if (a && !a.paused) { a.pause(); return true; }
          return false;
        })()
        """
        return bool(self._eval(js))

    def next_track(self) -> bool:
        js = """
        (() => {
          const inst = window.MusicKit && window.MusicKit.getInstance && window.MusicKit.getInstance();
          if (inst && typeof inst.skipToNextItem === 'function') { inst.skipToNextItem(); return true; }
          const btn = document.querySelector('.skip.next button');
          if (btn) { btn.click(); return true; }
          return false;
        })()
        """
        return bool(self._eval(js))

    def prev_track(self) -> bool:
        js = """
        (() => {
          const inst = window.MusicKit && window.MusicKit.getInstance && window.MusicKit.getInstance();
          if (inst && typeof inst.skipToPreviousItem === 'function') { inst.skipToPreviousItem(); return true; }
          const btn = document.querySelector('.skip.previous button');
          if (btn) { btn.click(); return true; }
          return false;
        })()
        """
        return bool(self._eval(js))

    def toggle_shuffle(self) -> bool:
        js = """
        (() => {
          const inst = window.MusicKit && window.MusicKit.getInstance && window.MusicKit.getInstance();
          if (inst) {
            inst.shuffleMode = Number(inst.shuffleMode) === 1 ? 0 : 1;
            return true;
          }
          return false;
        })()
        """
        return bool(self._eval(js))

    def toggle_repeat(self) -> bool:
        js = """
        (() => {
          const inst = window.MusicKit && window.MusicKit.getInstance && window.MusicKit.getInstance();
          if (inst) {
            const cur = Number(inst.repeatMode) || 0;
            inst.repeatMode = cur === 0 ? 2 : (cur === 2 ? 1 : 0);
            return true;
          }
          return false;
        })()
        """
        return bool(self._eval(js))

    def toggle_like(self) -> bool:
        js = """
        (() => {
          const btn = document.querySelector(
            '[data-testid="chrome-player"] button[aria-label*="favorit" i], ' +
            '[data-testid="chrome-player"] button[aria-label*="favorite" i]'
          );
          if (btn) { btn.click(); return true; }
          return false;
        })()
        """
        return bool(self._eval(js))

    def toggle_mute(self) -> bool:
        js = """
        (() => {
          const a = document.querySelector('#apple-music-player') || document.querySelector('audio');
          if (a) { a.muted = !a.muted; return true; }
          const btn = document.querySelector('[data-testid="volume-button"]');
          if (btn) { btn.click(); return true; }
          return false;
        })()
        """
        return bool(self._eval(js))

    def seek_ratio(self, ratio: float) -> bool:
        clamped = max(0.0, min(1.0, float(ratio)))
        js = f"""
        (() => {{
          const inst = window.MusicKit && window.MusicKit.getInstance && window.MusicKit.getInstance();
          if (inst && Number.isFinite(inst.currentPlaybackDuration) && inst.currentPlaybackDuration > 0 && typeof inst.seekToTime === 'function') {{
            inst.seekToTime(inst.currentPlaybackDuration * {clamped:.6f});
            return true;
          }}
          const a = document.querySelector('#apple-music-player') || document.querySelector('audio');
          if (a && Number.isFinite(a.duration) && a.duration > 0) {{
            a.currentTime = a.duration * {clamped:.6f};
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
          const v = {clamped / 100.0:.4f};
          const inst = window.MusicKit && window.MusicKit.getInstance && window.MusicKit.getInstance();
          if (inst) {{
            inst.volume = v;
          }}
          const a = document.querySelector('#apple-music-player') || document.querySelector('audio');
          if (a) {{
            a.volume = v;
            a.muted = ({clamped} === 0);
            return true;
          }}
          return Boolean(inst);
        }})()
        """
        return bool(self._eval(js))
