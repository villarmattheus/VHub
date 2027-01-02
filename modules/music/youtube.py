"""Provedor isolado do YouTube Music Web Player (music.youtube.com) via PyWebView/WebView2."""

from __future__ import annotations

import json
import logging
import threading
from typing import Any, Callable

import webview

from modules.music.base import BaseMusicProvider, TrackState

logger = logging.getLogger("vhub.music.youtube")

YOUTUBE_MUSIC_URL = "https://music.youtube.com"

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

    const bar = document.querySelector('ytmusic-player-bar');
    const ms = navigator.mediaSession;
    const msMeta = ms && ms.metadata ? ms.metadata : null;

    const titleEl = bar ? bar.querySelector('.title.ytmusic-player-bar') : null;
    let title = titleEl ? (titleEl.textContent || '').trim() : '';
    if (!title && msMeta && msMeta.title) title = String(msMeta.title).trim();

    const bylineEl = bar ? bar.querySelector('.byline.ytmusic-player-bar') : null;
    let artist = '';
    if (bylineEl) {
      const links = bylineEl.querySelectorAll('a');
      artist = links.length
        ? Array.from(links).map((a) => (a.textContent || '').trim()).filter(Boolean).slice(0, 2).join(', ')
        : (bylineEl.textContent || '').trim();
    }
    if (!artist && msMeta && msMeta.artist) artist = String(msMeta.artist).trim();

    const coverEl = bar ? bar.querySelector('img.image.ytmusic-player-bar') : null;
    let coverUrl = coverEl ? (coverEl.getAttribute('src') || '') : '';
    if (!coverUrl && msMeta && Array.isArray(msMeta.artwork) && msMeta.artwork.length) {
      coverUrl = msMeta.artwork[msMeta.artwork.length - 1].src || msMeta.artwork[0].src || '';
    }

    const playBtn = bar ? (bar.querySelector('#play-pause-button button') || bar.querySelector('#play-pause-button')) : null;
    const videoEl = document.querySelector('video');
    let isPlaying = false;
    if (videoEl) {
      isPlaying = !videoEl.paused && !videoEl.ended;
    } else if (playBtn) {
      const lbl = (playBtn.getAttribute('aria-label') || playBtn.getAttribute('title') || '').toLowerCase();
      if (lbl.includes('paus') || lbl.includes('pause')) {
        isPlaying = true;
      } else if (lbl.includes('reproduz') || lbl.includes('play') || lbl.includes('tocar')) {
        isPlaying = false;
      } else if (ms && ms.playbackState) {
        isPlaying = ms.playbackState === 'playing';
      }
    } else if (ms && ms.playbackState) {
      isPlaying = ms.playbackState === 'playing';
    }

    let elapsed = 0;
    let duration = 0;
    if (videoEl && Number.isFinite(videoEl.duration) && videoEl.duration > 0) {
      duration = Math.round(videoEl.duration);
      elapsed = Math.round(videoEl.currentTime || 0);
    }
    if (duration === 0) {
      const timeInfo = bar ? bar.querySelector('.time-info.ytmusic-player-bar') : null;
      if (timeInfo) {
        const parts = (timeInfo.textContent || '').split('/');
        if (parts.length === 2) {
          elapsed = parseSec(parts[0]);
          duration = parseSec(parts[1]);
        }
      }
    }
    if (duration === 0) {
      const prog = bar ? bar.querySelector('#progress-bar') : null;
      if (prog) {
        const maxVal = parseFloat(prog.getAttribute('aria-valuemax') || '0');
        const nowVal = parseFloat(prog.getAttribute('aria-valuenow') || '0');
        if (!Number.isNaN(maxVal) && maxVal > 0) duration = Math.round(maxVal);
        if (!Number.isNaN(nowVal) && nowVal >= 0) elapsed = Math.round(nowVal);
      }
    }

    let shuffleMode = 'off';
    const shufEl = bar ? (
      bar.querySelector('.shuffle')
      || bar.querySelector('tp-yt-paper-icon-button.shuffle')
      || bar.querySelector('yt-icon-button.shuffle')
      || bar.querySelector('button[aria-label*="aleatór" i]')
      || bar.querySelector('button[aria-label*="aleator" i]')
      || bar.querySelector('button[aria-label*="shuffle" i]')
    ) : null;
    if (shufEl) {
      const shufInner = (shufEl.shadowRoot && shufEl.shadowRoot.querySelector('button'))
        || shufEl.querySelector('button')
        || shufEl;
      const pressed = (shufInner.getAttribute('aria-pressed') || shufEl.getAttribute('aria-pressed') || '').toLowerCase();
      const checked = (shufInner.getAttribute('aria-checked') || shufEl.getAttribute('aria-checked') || '').toLowerCase();
      const lbl = (shufInner.getAttribute('aria-label') || shufEl.getAttribute('aria-label') || shufEl.getAttribute('title') || '').toLowerCase();
      const iconEl = shufEl.querySelector('yt-icon') || shufEl.querySelector('iron-icon');
      const iconName = (
        shufEl.getAttribute('icon')
        || (iconEl && (iconEl.getAttribute('icon') || iconEl.getAttribute('name')))
        || ''
      ).toLowerCase();
      const isOnByAttr = (
        pressed === 'true'
        || checked === 'true'
        || shufEl.hasAttribute('active')
        || shufInner.hasAttribute('active')
        || shufEl.classList.contains('active')
        || shufEl.classList.contains('shuffle-on')
        || (bar && (bar.hasAttribute('shuffle-on') || bar.hasAttribute('is-shuffle-on')))
        || iconName.includes('shuffle-on')
        || iconName.includes('shuffle_on')
      );
      const isOnByLabel = (
        lbl.includes('desativar')
        || lbl.includes('ativad')
        || lbl.includes('disable')
        || lbl.includes('turn off')
        || lbl.includes('shuffle is on')
        || lbl.includes('remover aleat')
      );
      const isOffByLabel = (
        lbl.includes('ativar ordem')
        || lbl.includes('ligar ordem')
        || lbl.includes('turn on shuffle')
        || lbl.includes('enable shuffle')
      );
      let isOnByStyle = false;
      if (!isOnByAttr && !isOnByLabel && !isOffByLabel && !shufEl.matches(':hover')) {
        try {
          const target = iconEl || shufInner || shufEl;
          const col = window.getComputedStyle(target).color || '';
          const m = col.match(/rgba?\((\d+),\s*(\d+),\s*(\d+)/);
          if (m) {
            const r = parseInt(m[1], 10);
            const g = parseInt(m[2], 10);
            const b = parseInt(m[3], 10);
            if (r >= 240 && g >= 240 && b >= 240) {
              isOnByStyle = true;
            }
          }
        } catch (_) {}
      }
      if (isOnByAttr || isOnByLabel || isOnByStyle) {
        shuffleMode = 'normal';
      }
    }

    let repeatMode = 'off';
    const repBtn = bar ? bar.querySelector('.repeat') : null;
    if (repBtn) {
      const repAttr = (repBtn.getAttribute('repeat-mode') || '').toUpperCase();
      const repInner = repBtn.querySelector('button') || repBtn;
      const lbl = (repInner.getAttribute('aria-label') || repBtn.getAttribute('aria-label') || repBtn.getAttribute('title') || '').toLowerCase();
      if (repAttr === 'ONE' || lbl.includes('uma') || lbl.includes('one')) repeatMode = 'track';
      else if (repAttr === 'ALL' || lbl.includes('tudo') || lbl.includes('all')) repeatMode = 'context';
    }

    let isLiked = false;
    let isDisliked = false;
    let likeCount = '';
    const likeBtn = bar ? (bar.querySelector('ytmusic-like-button-renderer #button-shape-like button') || bar.querySelector('.like')) : null;
    if (likeBtn) {
      isLiked = likeBtn.getAttribute('aria-pressed') === 'true';
      const txt = (likeBtn.textContent || '').replace(/\s+/g, ' ').trim();
      if (txt && /\d/.test(txt)) {
        likeCount = txt;
      } else {
        const aria = (likeBtn.getAttribute('aria-label') || '').trim();
        const m = aria.match(/(\d[\d.,]*\s*(?:mil|mi|k|m)?)/i);
        if (m) likeCount = m[1].trim();
      }
    }
    const dislikeBtn = bar ? (bar.querySelector('ytmusic-like-button-renderer #button-shape-dislike button') || bar.querySelector('.dislike')) : null;
    if (dislikeBtn) {
      isDisliked = dislikeBtn.getAttribute('aria-pressed') === 'true';
    }

    let volume = 75;
    let isMuted = false;
    if (videoEl) {
      volume = Math.max(0, Math.min(100, Math.round((videoEl.volume ?? 0.75) * 100)));
      isMuted = Boolean(videoEl.muted);
    } else {
      const volSlider = bar ? bar.querySelector('#volume-slider') : null;
      if (volSlider) {
        const val = parseFloat(volSlider.getAttribute('value') || volSlider.value || '75');
        if (!Number.isNaN(val)) volume = Math.max(0, Math.min(100, Math.round(val)));
      }
      const volBtn = bar ? (bar.querySelector('.volume button') || bar.querySelector('.volume')) : null;
      if (volBtn) {
        const lbl = (volBtn.getAttribute('aria-label') || volBtn.getAttribute('title') || '').toLowerCase();
        isMuted = lbl.includes('ativar') || lbl.includes('unmute') || volume === 0;
      }
    }

    return {
      ok: true,
      has_player: Boolean(bar),
      title,
      artist,
      cover_url: coverUrl,
      is_playing: isPlaying,
      elapsed,
      duration,
      shuffle_mode: shuffleMode,
      repeat_mode: repeatMode,
      is_liked: isLiked,
      is_disliked: isDisliked,
      like_count: likeCount,
      is_muted: isMuted,
      volume,
    };
  } catch (e) {
    return null;
  }
})()
"""


class YouTubeMusicProvider(BaseMusicProvider):
    """Controla o YouTube Music Web Player em janela WebView2 isolada."""

    provider_id = "youtube"
    display_name = "YouTube Music"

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
            title = "VHub — YouTube Music Embed Real" if self._dock_embed is not None else "VHub — YouTube Music"
            win = webview.create_window(
                title=title,
                url=YOUTUBE_MUSIC_URL,
                width=920,
                height=680,
                min_size=(640, 480),
                frameless=(self._dock_embed is not None),
                background_color="#030303",
            )
            win.events.loaded += self._handle_loaded
            win.events.closed += self._handle_closed
            self._window = win
            if self._dock_embed is not None:
                self._dock_embed.attach(self.provider_id, win, title, start_expanded=True)
            logger.info("Janela do YouTube Music criada.")
            return {"ok": True, "status": "opened"}

    def _handle_loaded(self) -> None:
        with self._lock:
            self._loaded = True
        if self._dock_embed is not None:
            self._dock_embed.mark_loaded()
        logger.info("YouTube Music carregado.")

    def _handle_closed(self) -> None:
        cb = None
        with self._lock:
            self._window = None
            self._loaded = False
            cb = self._on_closed_cb
        if self._dock_embed is not None:
            self._dock_embed.detach()
        logger.info("Janela do YouTube Music fechada.")
        if cb:
            try:
                cb(self.provider_id)
            except Exception as exc:
                logger.warning("Erro no callback de fechamento do YouTube Music: %s", exc)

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
                logger.debug("Janela do YouTube Music já encerrada: %s", exc)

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
                    title="Carregando YouTube Music...",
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
            title = "YouTube Music pronto"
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
            is_liked=bool(data.get("is_liked")),
            is_disliked=bool(data.get("is_disliked")),
            like_count=str(data.get("like_count") or ""),
            is_muted=bool(data.get("is_muted")),
            volume=max(0, min(100, int(data.get("volume") if data.get("volume") is not None else 75))),
        )

    def _click_any(self, selectors: list[str], key_fallback: tuple[str, bool] | None = None) -> bool:
        sel_json = json.dumps(selectors)
        kf_js = "null"
        if key_fallback is not None:
            k, shift = key_fallback
            kf_js = json.dumps({"key": k, "shift": bool(shift)})
        js = f"""
        (() => {{
          const queryDeep = (root, sel) => {{
            try {{
              const direct = root.querySelector(sel);
              if (direct) return direct;
            }} catch (_) {{}}
            const all = root.querySelectorAll ? root.querySelectorAll('*') : [];
            for (const el of all) {{
              if (el.shadowRoot) {{
                const hit = queryDeep(el.shadowRoot, sel);
                if (hit) return hit;
              }}
            }}
            return null;
          }};

          const unwrapButton = (host) => {{
            if (!host) return null;
            if (host.tagName && host.tagName.toLowerCase() === 'button') return host;
            if (host.shadowRoot) {{
              const sb = host.shadowRoot.querySelector('button');
              if (sb) return sb;
            }}
            return host.querySelector('button') || host;
          }};

          const bar = document.querySelector('ytmusic-player-bar') || document;
          const selectors = {sel_json};
          for (const sel of selectors) {{
            const host = queryDeep(bar, sel) || queryDeep(document, sel);
            const btn = unwrapButton(host);
            if (btn) {{
              btn.focus();
              btn.dispatchEvent(new MouseEvent('mousedown', {{ bubbles: true, cancelable: true, view: window }}));
              btn.dispatchEvent(new MouseEvent('mouseup', {{ bubbles: true, cancelable: true, view: window }}));
              btn.click();
              return true;
            }}
          }}

          const kf = {kf_js};
          if (kf) {{
            const target = document.body || document.documentElement;
            const opts = {{ key: kf.key, code: 'Key' + kf.key.toUpperCase(), shiftKey: kf.shift, bubbles: true, cancelable: true }};
            target.dispatchEvent(new KeyboardEvent('keydown', opts));
            target.dispatchEvent(new KeyboardEvent('keyup', opts));
            return true;
          }}
          return false;
        }})()
        """
        ok = bool(self._eval(js))
        if not ok:
            logger.debug("YouTube Music: seletor não encontrado para %s", selectors)
        return ok

    def play_pause(self) -> bool:
        js = """
        (() => {
          const v = document.querySelector('video');
          if (v) {
            if (v.paused || v.ended) { v.play().catch(() => {}); }
            else { v.pause(); }
            return true;
          }
          const btn = document.querySelector('ytmusic-player-bar #play-pause-button button')
            || document.querySelector('ytmusic-player-bar #play-pause-button');
          if (btn) { btn.click(); return true; }
          return false;
        })()
        """
        return bool(self._eval(js))

    def pause_only(self) -> bool:
        js = """
        (() => {
          const v = document.querySelector('video');
          if (v && !v.paused) { v.pause(); return true; }
          const btn = document.querySelector('ytmusic-player-bar #play-pause-button button')
            || document.querySelector('ytmusic-player-bar #play-pause-button');
          if (!btn) return false;
          const lbl = (btn.getAttribute('aria-label') || btn.getAttribute('title') || '').toLowerCase();
          if (lbl.includes('paus') || lbl.includes('pause')) {
            btn.click();
            return true;
          }
          return false;
        })()
        """
        return bool(self._eval(js))

    def next_track(self) -> bool:
        return self._click_any(
            [
                '.next-button',
                'yt-icon-button.next-button',
                'tp-yt-paper-icon-button.next-button',
                'button[aria-label*="próxima" i]',
                'button[aria-label*="proxima" i]',
                'button[aria-label*="next" i]',
                'tp-yt-paper-icon-button[title*="próxima" i]',
                'tp-yt-paper-icon-button[title*="next" i]',
            ],
            key_fallback=("N", True),
        )

    def prev_track(self) -> bool:
        return self._click_any(
            [
                '.previous-button',
                'yt-icon-button.previous-button',
                'tp-yt-paper-icon-button.previous-button',
                'button[aria-label*="anterior" i]',
                'button[aria-label*="previous" i]',
                'tp-yt-paper-icon-button[title*="anterior" i]',
                'tp-yt-paper-icon-button[title*="previous" i]',
            ],
            key_fallback=("P", True),
        )

    def toggle_shuffle(self) -> bool:
        return self._click_any([
            '.shuffle',
            'yt-icon-button.shuffle',
            'tp-yt-paper-icon-button.shuffle',
            'button[aria-label*="aleatór" i]',
            'button[aria-label*="aleator" i]',
            'button[aria-label*="shuffle" i]',
            'tp-yt-paper-icon-button[title*="aleatór" i]',
            'tp-yt-paper-icon-button[title*="shuffle" i]',
        ])

    def toggle_repeat(self) -> bool:
        return self._click_any([
            '.repeat',
            'yt-icon-button.repeat',
            'tp-yt-paper-icon-button.repeat',
            'button[aria-label*="repetir" i]',
            'button[aria-label*="repetição" i]',
            'button[aria-label*="repeat" i]',
            'tp-yt-paper-icon-button[title*="repetir" i]',
            'tp-yt-paper-icon-button[title*="repeat" i]',
        ])

    def toggle_like(self) -> bool:
        return self._click_any([
            'ytmusic-like-button-renderer #button-shape-like button',
            '.like',
        ])

    def toggle_dislike(self) -> bool:
        return self._click_any([
            'ytmusic-like-button-renderer #button-shape-dislike button',
            '.dislike',
        ])

    def toggle_mute(self) -> bool:
        js = """
        (() => {
          const volHost = document.querySelector('ytmusic-player-bar .volume');
          if (volHost) {
            const inner = (volHost.shadowRoot && volHost.shadowRoot.querySelector('button'))
              || volHost.querySelector('button')
              || volHost;
            try {
              inner.click();
              return true;
            } catch (_) {}
          }
          const v = document.querySelector('video');
          if (v) {
            v.muted = !v.muted;
            return true;
          }
          return false;
        })()
        """
        return bool(self._eval(js))

    def seek_ratio(self, ratio: float) -> bool:
        clamped = max(0.0, min(1.0, float(ratio)))
        js = f"""
        (() => {{
          const v = document.querySelector('video');
          if (v && Number.isFinite(v.duration) && v.duration > 0) {{
            v.currentTime = v.duration * {clamped:.6f};
            return true;
          }}
          const bar = document.querySelector('ytmusic-player-bar #progress-bar #progressContainer')
            || document.querySelector('ytmusic-player-bar #progress-bar');
          if (!bar) return false;
          const rect = bar.getBoundingClientRect();
          if (!rect.width) return false;
          const x = rect.left + rect.width * {clamped:.6f};
          const y = rect.top + rect.height / 2;
          const opts = {{ bubbles: true, cancelable: true, clientX: x, clientY: y, button: 0 }};
          bar.dispatchEvent(new MouseEvent('mousedown', opts));
          bar.dispatchEvent(new MouseEvent('mouseup', opts));
          bar.dispatchEvent(new MouseEvent('click', opts));
          return true;
        }})()
        """
        return bool(self._eval(js))

    def set_volume(self, volume: int) -> bool:
        clamped = max(0, min(100, int(volume)))
        js = f"""
        (() => {{
          const slider = document.querySelector('ytmusic-player-bar #volume-slider');
          if (slider) {{
            slider.value = {clamped};
            try {{ slider.immediateValue = {clamped}; }} catch (_) {{}}
            slider.setAttribute('value', '{clamped}');
            slider.setAttribute('aria-valuenow', '{clamped}');
            slider.dispatchEvent(new Event('input', {{ bubbles: true }}));
            slider.dispatchEvent(new Event('change', {{ bubbles: true }}));
            slider.dispatchEvent(new CustomEvent('immediate-value-changed', {{ bubbles: true, detail: {{ value: {clamped} }} }}));
          }}
          const v = document.querySelector('video');
          if (v) {{
            v.volume = {clamped / 100.0:.4f};
            if ({clamped} > 0 && v.muted) {{
              v.muted = false;
            }} else if ({clamped} === 0) {{
              v.muted = true;
            }}
          }}
          return Boolean(v || slider);
        }})()
        """
        return bool(self._eval(js))
