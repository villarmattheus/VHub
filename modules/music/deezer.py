"""Provedor isolado do Deezer Web Player (deezer.com) via PyWebView/WebView2."""

from __future__ import annotations

import json
import logging
import threading
from typing import Any, Callable

import webview

from modules.music.base import BaseMusicProvider, TrackState

logger = logging.getLogger("vhub.music.deezer")

DEEZER_URL = "https://www.deezer.com/br/"

_JS_READ_STATE = r"""
(() => {
  try {
    const parseSec = (txt) => {
      if (!txt) return 0;
      const parts = txt.trim().split(':').map((n) => parseInt(n, 10));
      if (parts.some((n) => Number.isNaN(n))) return 0;
      if (parts.length === 2) return parts[0] * 60 + parts[1];
      if (parts.length === 3) return parts[0] * 3600 + parts[1] * 60 + parts[2];
      return 0;
    };

    const titleEl = document.querySelector('[data-testid="item_title"]');
    const subEl = document.querySelector('[data-testid="item_subtitle"]');
    const coverEl = document.querySelector('[data-testid="item_cover"] img')
      || document.querySelector('[data-testid="item_cover"] source')
      || document.querySelector('img[src*="dzcdn.net/images/cover/"]');
    const ms = navigator.mediaSession;
    const msMeta = ms && ms.metadata ? ms.metadata : null;

    let title = titleEl ? (titleEl.textContent || '').trim() : '';
    if (!title && msMeta && msMeta.title) title = String(msMeta.title).trim();

    let artist = '';
    if (subEl) {
      const links = subEl.querySelectorAll('a');
      artist = links.length
        ? Array.from(links).map((a) => (a.textContent || '').trim()).filter(Boolean).join(', ')
        : (subEl.textContent || '').trim();
    }
    if (!artist && msMeta && msMeta.artist) artist = String(msMeta.artist).trim();

    let coverUrl = '';
    try {
      const song = window.dzPlayer && typeof window.dzPlayer.getCurrentSong === 'function'
        ? window.dzPlayer.getCurrentSong()
        : null;
      if (song && song.ALB_PICTURE) {
        coverUrl = `https://cdn-images.dzcdn.net/images/cover/${song.ALB_PICTURE}/120x120.jpg`;
      }
    } catch (_) {}
    if (!coverUrl) {
      coverUrl = coverEl ? (coverEl.currentSrc || coverEl.getAttribute('src') || coverEl.getAttribute('srcset') || '') : '';
    }
    if (coverUrl && coverUrl.includes(' ')) coverUrl = coverUrl.split(' ')[0];
    if (coverUrl && coverUrl.startsWith('//')) coverUrl = 'https:' + coverUrl;
    if (!coverUrl && msMeta && Array.isArray(msMeta.artwork) && msMeta.artwork.length) {
      coverUrl = msMeta.artwork[msMeta.artwork.length - 1].src || msMeta.artwork[0].src || '';
    }

    const pauseBtn = document.querySelector('[data-testid="play_button_pause"]');
    const playBtn = document.querySelector('[data-testid="play_button_play"]');
    const audioEl = document.querySelector('audio');
    let isPlaying = false;
    if (pauseBtn) {
      isPlaying = true;
    } else if (playBtn) {
      isPlaying = false;
    } else if (audioEl) {
      isPlaying = !audioEl.paused && !audioEl.ended;
    } else if (ms && ms.playbackState) {
      isPlaying = ms.playbackState === 'playing';
    }

    let elapsed = 0;
    let duration = 0;
    const prog = document.querySelector('[data-testid="progress_bar"]');
    if (prog) {
      const maxVal = parseFloat(prog.getAttribute('aria-valuemax') || prog.max || '0');
      const nowVal = parseFloat(prog.getAttribute('aria-valuenow') || prog.value || '0');
      if (!Number.isNaN(maxVal) && maxVal > 0) duration = Math.round(maxVal);
      if (!Number.isNaN(nowVal) && nowVal >= 0) elapsed = Math.round(nowVal);
    }
    if (duration === 0 && audioEl && Number.isFinite(audioEl.duration) && audioEl.duration > 0) {
      duration = Math.round(audioEl.duration);
      elapsed = Math.round(audioEl.currentTime || 0);
    }
    if (elapsed === 0) {
      const elTxt = document.querySelector('[data-testid="elapsed_time"]');
      if (elTxt) elapsed = parseSec(elTxt.textContent || '');
    }
    if (duration === 0) {
      const remTxt = document.querySelector('[data-testid="remaining_time"]');
      if (remTxt) duration = parseSec(remTxt.textContent || '');
    }

    let shuffleMode = 'off';
    const shufOn = document.querySelector('[data-testid="shuffle_play_button_on"]');
    const shufOff = document.querySelector('[data-testid="shuffle_play_button_off"]');
    if (shufOn) shuffleMode = 'normal';
    else if (shufOff) shuffleMode = 'off';

    let repeatMode = 'off';
    if (document.querySelector('[data-testid="repeat_button_single"]') || document.querySelector('[data-testid="repeat_button_one"]')) repeatMode = 'track';
    else if (document.querySelector('[data-testid="repeat_button_all"]')) repeatMode = 'context';
    else if (document.querySelector('[data-testid="repeat_button_off"]')) repeatMode = 'off';

    let isLiked = false;
    if (document.querySelector('[data-testid="add_to_favorite_button_on"]')) isLiked = true;
    else if (document.querySelector('[data-testid="add_to_favorite_button_off"]')) isLiked = false;

    let volume = 75;
    let isMuted = false;
    const dz = window.dzPlayer;
    const muteBtn = document.querySelector('[data-testid="volume_button_mute"]');
    const volBar = document.querySelector('[data-testid="volume_menu_bar"]');
    if (dz && typeof dz.volume === 'number') {
      volume = Math.max(0, Math.min(100, Math.round(dz.volume * 100)));
      isMuted = Boolean((typeof dz.isMuted === 'function' ? dz.isMuted() : dz.muted) || muteBtn || volume === 0);
    } else if (volBar) {
      const parsedVol = parseFloat(volBar.getAttribute('aria-valuenow') || volBar.value || '75');
      if (!Number.isNaN(parsedVol)) volume = Math.max(0, Math.min(100, Math.round(parsedVol)));
      isMuted = Boolean(muteBtn) || volume === 0;
    } else if (audioEl) {
      volume = Math.max(0, Math.min(100, Math.round((audioEl.volume ?? 0.75) * 100)));
      isMuted = Boolean(audioEl.muted) || Boolean(muteBtn);
    } else {
      isMuted = Boolean(muteBtn);
    }

    const prevBtn = document.querySelector('[data-testid="previous_track_button"]');
    const nextBtn = document.querySelector('[data-testid="next_track_button"]');
    const canPrev = prevBtn ? !prevBtn.hasAttribute('disabled') && prevBtn.getAttribute('aria-disabled') !== 'true' : true;
    const canNext = nextBtn ? !nextBtn.hasAttribute('disabled') && nextBtn.getAttribute('aria-disabled') !== 'true' : true;

    const hasPlayer = Boolean(playBtn || pauseBtn || prog || titleEl);
    return {
      ok: true,
      has_player: hasPlayer,
      title,
      artist,
      cover_url: coverUrl,
      is_playing: isPlaying,
      elapsed,
      duration,
      shuffle_mode: shuffleMode,
      repeat_mode: repeatMode,
      is_liked: isLiked,
      is_muted: isMuted,
      volume,
      can_prev: canPrev,
      can_next: canNext,
    };
  } catch (e) {
    return null;
  }
})()
"""


class DeezerMusicProvider(BaseMusicProvider):
    """Controla o Deezer Web Player em janela WebView2 isolada."""

    provider_id = "deezer"
    display_name = "Deezer"

    def __init__(self, dock_embed: Any = None) -> None:
        self._lock = threading.Lock()
        self._window: Any = None
        self._loaded = False
        self._last_volume: int = 75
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
            title = "VHub — Deezer Embed Real" if self._dock_embed is not None else "VHub — Deezer"
            win = webview.create_window(
                title=title,
                url=DEEZER_URL,
                width=920,
                height=680,
                min_size=(640, 480),
                frameless=(self._dock_embed is not None),
                background_color="#141216",
            )
            win.events.loaded += self._handle_loaded
            win.events.closed += self._handle_closed
            self._window = win
            if self._dock_embed is not None:
                self._dock_embed.attach(self.provider_id, win, title, start_expanded=True)
            logger.info("Janela do Deezer criada.")
            return {"ok": True, "status": "opened"}

    def _handle_loaded(self) -> None:
        with self._lock:
            self._loaded = True
        if self._dock_embed is not None:
            self._dock_embed.mark_loaded()
        logger.info("Deezer carregado.")

    def _handle_closed(self) -> None:
        cb = None
        with self._lock:
            self._window = None
            self._loaded = False
            cb = self._on_closed_cb
        if self._dock_embed is not None:
            self._dock_embed.detach()
        logger.info("Janela do Deezer fechada.")
        if cb:
            try:
                cb(self.provider_id)
            except Exception as exc:
                logger.warning("Erro no callback de fechamento do Deezer: %s", exc)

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
                logger.debug("Janela do Deezer já encerrada: %s", exc)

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
                    title="Carregando Deezer...",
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
            title = "Deezer pronto"
            artist = "Escolha uma música para tocar"

        vol = max(0, min(100, int(data.get("volume") if data.get("volume") is not None else 75)))
        if vol > 0:
            self._last_volume = vol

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
            is_liked=bool(data.get("is_liked")),
            is_muted=bool(data.get("is_muted")),
            volume=vol,
            can_prev=bool(data.get("can_prev", True)),
            can_next=bool(data.get("can_next", True)),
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
            '[data-testid="play_button_pause"]',
            '[data-testid="play_button_play"]',
        ])

    def pause_only(self) -> bool:
        js = """
        (() => {
          const dz = window.dzPlayer;
          if (dz && dz.control && typeof dz.control.pause === 'function') {
            dz.control.pause();
            return true;
          }
          const btn = document.querySelector('[data-testid="play_button_pause"]');
          if (btn) { btn.click(); return true; }
          return false;
        })()
        """
        return bool(self._eval(js))

    def next_track(self) -> bool:
        return self._click_any(['[data-testid="next_track_button"]'])

    def prev_track(self) -> bool:
        return self._click_any(['[data-testid="previous_track_button"]'])

    def toggle_shuffle(self) -> bool:
        return self._click_any([
            '[data-testid="shuffle_play_button_on"]',
            '[data-testid="shuffle_play_button_off"]',
        ])

    def toggle_repeat(self) -> bool:
        return self._click_any([
            '[data-testid="repeat_button_off"]',
            '[data-testid="repeat_button_all"]',
            '[data-testid="repeat_button_single"]',
            '[data-testid="repeat_button_one"]',
        ])

    def toggle_like(self) -> bool:
        return self._click_any([
            '[data-testid="add_to_favorite_button_on"]',
            '[data-testid="add_to_favorite_button_off"]',
        ])

    def toggle_mute(self) -> bool:
        # Deezer não expõe <audio> no DOM: muta/desmuta via [data-testid="volume_menu_bar"]
        current = self.read_state()
        if current is not None:
            if current.is_muted or current.volume == 0:
                target = self._last_volume if self._last_volume > 0 else 75
                return self.set_volume(target)
            if current.volume > 0:
                self._last_volume = current.volume
            return self.set_volume(0)
        return self.set_volume(0)

    def seek_ratio(self, ratio: float) -> bool:
        clamped = max(0.0, min(1.0, float(ratio)))
        js = f"""
        (() => {{
          const dz = window.dzPlayer;
          if (dz && dz.control && typeof dz.control.seek === 'function') {{
            dz.control.seek({clamped:.6f});
            return true;
          }}
          const inp = document.querySelector('[data-testid="progress_bar"]');
          if (inp) {{
            const maxVal = parseFloat(inp.getAttribute('aria-valuemax') || inp.max || '0');
            if (!Number.isNaN(maxVal) && maxVal > 0) {{
              const target = maxVal * {clamped:.6f};
              const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value')?.set;
              if (setter) setter.call(inp, String(target));
              else inp.value = String(target);
              inp.dispatchEvent(new Event('input', {{ bubbles: true }}));
              inp.dispatchEvent(new Event('change', {{ bubbles: true }}));
              return true;
            }}
          }}
          const a = document.querySelector('audio');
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
        if clamped > 0:
            self._last_volume = clamped
        js = f"""
        (() => {{
          const dz = window.dzPlayer;
          if (dz && dz.control && typeof dz.control.setVolume === 'function') {{
            dz.control.setVolume({clamped / 100.0:.4f}, true);
            return true;
          }}
          const inp = document.querySelector('[data-testid="volume_menu_bar"]');
          if (inp) {{
            const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value')?.set;
            if (setter) setter.call(inp, '{clamped}');
            else inp.value = '{clamped}';
            inp.setAttribute('aria-valuenow', '{clamped}');
            inp.dispatchEvent(new Event('input', {{ bubbles: true }}));
            inp.dispatchEvent(new Event('change', {{ bubbles: true }}));
            return true;
          }}
          const a = document.querySelector('audio');
          if (a) {{
            a.volume = {clamped / 100.0:.4f};
            a.muted = ({clamped} === 0);
            return true;
          }}
          return false;
        }})()
        """
        return bool(self._eval(js))
