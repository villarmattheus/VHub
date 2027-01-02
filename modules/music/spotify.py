"""Provedor isolado do Spotify Web Player (open.spotify.com) via PyWebView/WebView2."""

from __future__ import annotations

import json
import logging
import threading
from typing import Any, Callable

import webview

from modules.music.base import BaseMusicProvider, TrackState

logger = logging.getLogger("vhub.music.spotify")

SPOTIFY_URL = "https://open.spotify.com"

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

    const isSpotifyGreen = (el) => {
      if (!el) return false;
      const targets = [el, el.querySelector('svg'), el.querySelector('svg path')].filter(Boolean);
      for (const t of targets) {
        const cs = window.getComputedStyle(t);
        for (const prop of [cs.color, cs.fill]) {
          const m = (prop || '').match(/rgba?\((\d+),\s*(\d+),\s*(\d+)/);
          if (m) {
            const r = parseInt(m[1], 10);
            const g = parseInt(m[2], 10);
            const b = parseInt(m[3], 10);
            if (g >= 140 && r <= 95 && b <= 135) return true;
          }
        }
      }
      return false;
    };

    const footer =
      document.querySelector('[data-testid="now-playing-bar"]') ||
      document.querySelector('footer[data-testid="now-playing-bar"]') ||
      document.querySelector('footer') ||
      document;

    const widget =
      footer.querySelector('[data-testid="now-playing-widget"]') ||
      document.querySelector('[data-testid="now-playing-widget"]') ||
      footer;

    const ms = navigator.mediaSession;
    const msMeta = ms && ms.metadata ? ms.metadata : null;

    // 1. Título
    const titleEl =
      widget.querySelector('[data-testid="context-item-info-title"] a') ||
      widget.querySelector('[data-testid="context-item-info-title"]') ||
      widget.querySelector('[data-testid="context-item-link"]') ||
      widget.querySelector('a[href*="/track/"]') ||
      widget.querySelector('a[href*="/album/"]');
    let title = titleEl ? (titleEl.textContent || '').trim() : '';
    if (!title && msMeta && msMeta.title) title = String(msMeta.title).trim();

    // 2. Artista
    let artistEls = widget.querySelectorAll('[data-testid="context-item-info-subtitles"] a');
    if (!artistEls.length) {
      artistEls = widget.querySelectorAll('[data-testid="context-item-info-artist"]');
    }
    if (!artistEls.length) {
      artistEls = widget.querySelectorAll('a[href*="/artist/"]');
    }
    let artist = artistEls.length
      ? Array.from(artistEls).map((el) => (el.textContent || '').trim()).filter(Boolean).join(', ')
      : '';
    if (!artist) {
      const subEl = widget.querySelector('[data-testid="context-item-info-subtitles"]');
      if (subEl) artist = (subEl.textContent || '').trim();
    }
    if (!artist && msMeta && msMeta.artist) artist = String(msMeta.artist).trim();

    // 3. Capa do álbum
    const coverEl =
      widget.querySelector('[data-testid="cover-art-image"]') ||
      widget.querySelector('img[src*="scdn.co"]') ||
      footer.querySelector('img[src*="scdn.co"]') ||
      widget.querySelector('img');
    let coverUrl = coverEl ? (coverEl.getAttribute('src') || '') : '';
    if (!coverUrl && msMeta && Array.isArray(msMeta.artwork) && msMeta.artwork.length) {
      coverUrl = msMeta.artwork[msMeta.artwork.length - 1].src || msMeta.artwork[0].src || '';
    }

    // 4. Play / Pause
    const playBtn = footer.querySelector('[data-testid="control-button-playpause"]');
    let isPlaying = false;
    if (playBtn) {
      const pathD = (playBtn.querySelector('svg path')?.getAttribute('d') || '').trim();
      const lbl = (playBtn.getAttribute('aria-label') || '').toLowerCase();
      if (pathD.startsWith('M2.7') || lbl.includes('paus')) {
        isPlaying = true;
      } else if (pathD.startsWith('M3 ') || lbl.includes('reproduz') || lbl.includes('play') || lbl.includes('tocar')) {
        isPlaying = false;
      } else if (ms && ms.playbackState) {
        isPlaying = ms.playbackState === 'playing';
      }
    } else if (ms && ms.playbackState) {
      isPlaying = ms.playbackState === 'playing';
    }

    // 5. Tempo decorrido e total
    const posEl = footer.querySelector('[data-testid="playback-position"]');
    const durEl = footer.querySelector('[data-testid="playback-duration"]');

    // 6. Aleatório (off | normal | smart)
    const shufBtn =
      footer.querySelector('[data-testid="control-button-shuffle"]') ||
      footer.querySelector('button[aria-label*="aleat" i]') ||
      footer.querySelector('button[aria-label*="shuffle" i]');
    let shuffleMode = 'off';
    if (shufBtn) {
      const checked = shufBtn.getAttribute('aria-checked') || '';
      const lbl = (shufBtn.getAttribute('aria-label') || '').toLowerCase();
      const green = isSpotifyGreen(shufBtn);
      const firstPathD = (shufBtn.querySelector('svg path')?.getAttribute('d') || '').trim();
      const pathCount = shufBtn.querySelectorAll('svg path').length;
      const isStandardSvg = firstPathD.startsWith('M13.151') && pathCount <= 2;

      if (checked === 'mixed') {
        shuffleMode = 'smart';
      } else if (green) {
        if ((lbl.includes('desativar') || lbl.includes('disable')) && (lbl.includes('inteligente') || lbl.includes('smart'))) {
          shuffleMode = 'smart';
        } else if (!isStandardSvg && firstPathD.length > 0) {
          shuffleMode = 'smart';
        } else {
          shuffleMode = 'normal';
        }
      } else if (checked === 'true') {
        shuffleMode = isStandardSvg ? 'normal' : 'smart';
      }
    }

    // 7. Repetir (off | context | track)
    const repBtn =
      footer.querySelector('[data-testid="control-button-repeat"]') ||
      footer.querySelector('button[aria-label*="repetir" i]') ||
      footer.querySelector('button[aria-label*="repeat" i]');
    let repeatMode = 'off';
    if (repBtn) {
      const checked = repBtn.getAttribute('aria-checked') || '';
      const green = isSpotifyGreen(repBtn);
      const firstPathD = (repBtn.querySelector('svg path')?.getAttribute('d') || '').trim();
      const pathCount = repBtn.querySelectorAll('svg path').length;
      const isRepeatAllSvg = firstPathD.startsWith('M0 4.75A3.75 3.75 0 0 1 3.75 1h8.5') && pathCount === 1;

      if (checked === 'mixed') {
        repeatMode = 'track';
      } else if (checked === 'true') {
        repeatMode = 'context';
      } else if (green) {
        repeatMode = isRepeatAllSvg ? 'context' : 'track';
      }
    }

    // 8. Curtida ("+" / check verde — isolado no lado esquerdo, bloqueando controles centrais)
    const isPlaybackControl = (b) => {
      const tid = (b.getAttribute('data-testid') || '').toLowerCase();
      const lbl = (b.getAttribute('aria-label') || '').toLowerCase();
      return (
        tid.startsWith('control-button-') ||
        tid.includes('volume') ||
        tid.includes('fullscreen') ||
        lbl.includes('aleat') ||
        lbl.includes('shuffle') ||
        lbl.includes('repetir') ||
        lbl.includes('repeat') ||
        lbl.includes('paus') ||
        lbl.includes('reproduz') ||
        lbl.includes('avanç') ||
        lbl.includes('voltar') ||
        lbl.includes('mudo') ||
        lbl.includes('fila') ||
        lbl.includes('dispositivo') ||
        lbl.includes('tela cheia')
      );
    };

    const findLikeButton = () => {
      const direct =
        footer.querySelector('[data-testid="add-button"]') ||
        footer.querySelector('button[aria-label*="curtidas" i]') ||
        footer.querySelector('button[aria-label*="biblioteca" i]') ||
        footer.querySelector('button[aria-label*="playlist" i]') ||
        footer.querySelector('button[aria-label*="salvar" i]') ||
        footer.querySelector('button[aria-label*="adicionar" i]') ||
        footer.querySelector('button[aria-label*="liked" i]') ||
        footer.querySelector('button[aria-label*="library" i]');
      if (direct && !isPlaybackControl(direct)) return direct;

      const playRect = playBtn ? playBtn.getBoundingClientRect() : null;
      const btns = Array.from(footer.querySelectorAll('button'));
      return btns.find((b) => {
        if (isPlaybackControl(b) || !b.querySelector('svg') || b.querySelector('img')) return false;
        if (playRect) {
          const r = b.getBoundingClientRect();
          if (r.width === 0 || r.right >= playRect.left) return false;
        }
        return true;
      }) || null;
    };

    const likeBtn = findLikeButton();
    let isLiked = false;
    if (likeBtn) {
      const checked = likeBtn.getAttribute('aria-checked') || '';
      const lbl = (likeBtn.getAttribute('aria-label') || '').toLowerCase();
      isLiked =
        checked === 'true' ||
        isSpotifyGreen(likeBtn) ||
        lbl.includes('remover') ||
        lbl.includes('remove') ||
        lbl.includes('salvo') ||
        lbl.includes('editar em') ||
        lbl.includes('adicionar à playlist');
    }

    // 9. Mudo + Volume reais do Spotify
    const muteBtn = footer.querySelector('[data-testid="volume-bar-toggle-mute-button"]');
    let isMuted = false;
    if (muteBtn) {
      const mPath = (muteBtn.querySelector('svg path')?.getAttribute('d') || '').trim();
      const mLbl = (muteBtn.getAttribute('aria-label') || '').toLowerCase();
      isMuted =
        mPath.startsWith('M13.86') ||
        mLbl.includes('com som') ||
        mLbl.includes('ativar som') ||
        mLbl.includes('ativar o som') ||
        mLbl.includes('desativar mudo') ||
        mLbl.includes('unmute');
    }

    let volume = isMuted ? 0 : 75;
    const volInput = footer.querySelector('[data-testid="volume-bar"] input[type="range"]');
    if (volInput) {
      const val = parseFloat(volInput.value);
      const max = parseFloat(volInput.max || '1');
      if (!Number.isNaN(val) && max > 0) {
        volume = Math.round((val / max) * 100);
      }
    } else {
      const volBar = footer.querySelector('[data-testid="volume-bar"] [data-testid="progress-bar"]');
      if (volBar) {
        const rawPct = volBar.style.getPropertyValue('--progress-bar-transform') || '';
        const m = rawPct.match(/(-?\d+(?:\.\d+)?)%/);
        if (m) {
          volume = Math.max(0, Math.min(100, Math.round(parseFloat(m[1]))));
        }
      }
    }
    if (volume === 0) isMuted = true;

    const prevBtn = footer.querySelector('[data-testid="control-button-skip-back"]');
    const nextBtn = footer.querySelector('[data-testid="control-button-skip-forward"]');
    const canPrev = prevBtn ? !prevBtn.hasAttribute('disabled') && prevBtn.getAttribute('aria-disabled') !== 'true' : true;
    const canNext = nextBtn ? !nextBtn.hasAttribute('disabled') && nextBtn.getAttribute('aria-disabled') !== 'true' : true;

    const loggedIn = Boolean(playBtn || titleEl);
    return JSON.stringify({
      logged_in: loggedIn,
      is_playing: isPlaying,
      title: title,
      artist: artist,
      cover_url: coverUrl,
      elapsed: parseSec(posEl ? posEl.textContent : ''),
      duration: parseSec(durEl ? durEl.textContent : ''),
      shuffle_mode: shuffleMode,
      repeat_mode: repeatMode,
      is_liked: isLiked,
      is_muted: isMuted,
      volume: volume,
      can_prev: canPrev,
      can_next: canNext
    });
  } catch (e) {
    return null;
  }
})()
"""


class SpotifyProvider(BaseMusicProvider):
    """Gerencia a janela isolada do Spotify Web Player com sessão persistente."""

    provider_id = "spotify"
    display_name = "Spotify"

    def __init__(self, dock_embed: Any = None) -> None:
        self._lock = threading.Lock()
        self._window: Any = None
        self._loaded = False
        self._dock_embed = dock_embed
        self._on_closed_cb: Callable[[str], None] | None = None

    def is_open(self) -> bool:
        with self._lock:
            return self._window is not None

    def open_or_focus(self, on_closed_callback: Callable[[str], None] | None = None) -> dict[str, Any]:
        with self._lock:
            if on_closed_callback is not None:
                self._on_closed_cb = on_closed_callback

            if self._window is not None:
                if self._dock_embed is not None:
                    self._dock_embed.toggle_expand()
                    return {"ok": True, "status": "toggled"}
                try:
                    self._window.show()
                    self._window.restore()
                    return {"ok": True, "status": "focused"}
                except Exception:
                    self._window = None
                    self._loaded = False

            self._loaded = False
            title = "VHub — Spotify Embed Real" if self._dock_embed is not None else "VHub — Spotify Web Player"
            win = webview.create_window(
                title=title,
                url=SPOTIFY_URL,
                width=920,
                height=680,
                min_size=(640, 480),
                frameless=(self._dock_embed is not None),
                background_color="#000000",
            )
            win.events.loaded += self._handle_loaded
            win.events.closed += self._handle_closed
            self._window = win
            if self._dock_embed is not None:
                self._dock_embed.attach(self.provider_id, win, title, start_expanded=True)
            logger.info("Janela do Spotify Web Player criada.")
            return {"ok": True, "status": "opened"}

    def _handle_loaded(self) -> None:
        with self._lock:
            self._loaded = True
        if self._dock_embed is not None:
            self._dock_embed.mark_loaded()
        logger.info("Spotify Web Player carregado.")

    def _handle_closed(self) -> None:
        cb = None
        with self._lock:
            self._window = None
            self._loaded = False
            cb = self._on_closed_cb
        if self._dock_embed is not None:
            self._dock_embed.detach()
        logger.info("Janela do Spotify Web Player fechada.")
        if cb:
            try:
                cb(self.provider_id)
            except Exception as exc:
                logger.warning("Erro no callback de fechamento do Spotify: %s", exc)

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
                logger.debug("Janela do Spotify já encerrada: %s", exc)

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
                    title="Carregando Spotify...",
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

        logged_in = bool(data.get("logged_in"))
        title = str(data.get("title") or "")
        artist = str(data.get("artist") or "")
        if not logged_in:
            title = "Spotify — Aguardando login"
            artist = "Entre na sua conta na janela do Spotify"
        elif not title:
            title = "Spotify pronto"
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
            is_muted=bool(data.get("is_muted")),
            volume=max(0, min(100, int(data.get("volume") if data.get("volume") is not None else 75))),
            can_prev=bool(data.get("can_prev", True)),
            can_next=bool(data.get("can_next", True)),
        )

    def _click_any(self, selectors: list[str]) -> bool:
        sel_json = json.dumps(selectors)
        js = f"""
        (() => {{
          const footer =
            document.querySelector('[data-testid="now-playing-bar"]') ||
            document.querySelector('footer') ||
            document;
          const selectors = {sel_json};
          for (const sel of selectors) {{
            const btn = footer.querySelector(sel) || document.querySelector(sel);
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
        return self._click_any(['[data-testid="control-button-playpause"]'])

    def pause_only(self) -> bool:
        js = """
        (() => {
          const btn = document.querySelector('[data-testid="control-button-playpause"]');
          if (!btn) return false;
          const pathD = (btn.querySelector('svg path')?.getAttribute('d') || '').trim();
          const lbl = (btn.getAttribute('aria-label') || '').toLowerCase();
          if (pathD.startsWith('M2.7') || lbl.includes('paus')) {
            btn.click();
            return true;
          }
          return false;
        })()
        """
        return bool(self._eval(js))

    def next_track(self) -> bool:
        return self._click_any(['[data-testid="control-button-skip-forward"]'])

    def prev_track(self) -> bool:
        return self._click_any(['[data-testid="control-button-skip-back"]'])

    def toggle_shuffle(self) -> bool:
        return self._click_any([
            '[data-testid="control-button-shuffle"]',
            'button[aria-label*="aleat" i]',
            'button[aria-label*="shuffle" i]',
        ])

    def toggle_repeat(self) -> bool:
        return self._click_any([
            '[data-testid="control-button-repeat"]',
            'button[aria-label*="repetir" i]',
            'button[aria-label*="repeat" i]',
        ])

    def toggle_like(self) -> bool:
        js = """
        (() => {
          const footer =
            document.querySelector('[data-testid="now-playing-bar"]') ||
            document.querySelector('footer');
          if (!footer) return false;
          const playBtn = footer.querySelector('[data-testid="control-button-playpause"]');
          const isPlaybackControl = (b) => {
            const tid = (b.getAttribute('data-testid') || '').toLowerCase();
            const lbl = (b.getAttribute('aria-label') || '').toLowerCase();
            return (
              tid.startsWith('control-button-') ||
              tid.includes('volume') ||
              tid.includes('fullscreen') ||
              lbl.includes('aleat') ||
              lbl.includes('shuffle') ||
              lbl.includes('repetir') ||
              lbl.includes('repeat') ||
              lbl.includes('paus') ||
              lbl.includes('reproduz') ||
              lbl.includes('avanç') ||
              lbl.includes('voltar') ||
              lbl.includes('mudo') ||
              lbl.includes('fila') ||
              lbl.includes('dispositivo') ||
              lbl.includes('tela cheia')
            );
          };

          let btn =
            footer.querySelector('[data-testid="add-button"]') ||
            footer.querySelector('button[aria-label*="curtidas" i]') ||
            footer.querySelector('button[aria-label*="biblioteca" i]') ||
            footer.querySelector('button[aria-label*="playlist" i]') ||
            footer.querySelector('button[aria-label*="salvar" i]') ||
            footer.querySelector('button[aria-label*="adicionar" i]') ||
            footer.querySelector('button[aria-label*="liked" i]') ||
            footer.querySelector('button[aria-label*="library" i]');

          if (btn && isPlaybackControl(btn)) btn = null;

          if (!btn) {
            const playRect = playBtn ? playBtn.getBoundingClientRect() : null;
            const btns = Array.from(footer.querySelectorAll('button'));
            btn = btns.find((b) => {
              if (isPlaybackControl(b) || !b.querySelector('svg') || b.querySelector('img')) return false;
              if (playRect) {
                const r = b.getBoundingClientRect();
                if (r.width === 0 || r.right >= playRect.left) return false;
              }
              return true;
            }) || null;
          }

          if (!btn) return false;
          btn.focus();
          btn.click();
          return true;
        })()
        """
        return bool(self._eval(js))

    def toggle_mute(self) -> bool:
        return self._click_any([
            '[data-testid="volume-bar-toggle-mute-button"]',
            'button[aria-label*="mudo" i]',
            'button[aria-label*="mute" i]',
            'button[aria-label*="som" i]',
        ])

    def _drag_bar(self, primary_selector: str, fallback_selector: str, ratio: float) -> bool:
        clamped = max(0.0, min(1.0, float(ratio)))
        js = f"""
        (() => {{
          const bar =
            document.querySelector('{primary_selector}') ||
            document.querySelector('{fallback_selector}');
          if (!bar) return false;
          const rect = bar.getBoundingClientRect();
          if (!rect.width) return false;
          const x = rect.left + rect.width * {clamped:.6f};
          const y = rect.top + rect.height / 2;
          const mOpts = {{ bubbles: true, cancelable: true, clientX: x, clientY: y, button: 0 }};
          if (typeof PointerEvent !== 'undefined') {{
            bar.dispatchEvent(new PointerEvent('pointerdown', {{ ...mOpts, pointerId: 1, pointerType: 'mouse' }}));
            bar.dispatchEvent(new PointerEvent('pointerup', {{ ...mOpts, pointerId: 1, pointerType: 'mouse' }}));
          }}
          bar.dispatchEvent(new MouseEvent('mousedown', mOpts));
          bar.dispatchEvent(new MouseEvent('mouseup', mOpts));
          bar.dispatchEvent(new MouseEvent('click', mOpts));
          return true;
        }})()
        """
        return bool(self._eval(js))

    def seek_ratio(self, ratio: float) -> bool:
        return self._drag_bar(
            '[data-testid="playback-progressbar"] [data-testid="progress-bar"]',
            '[data-testid="playback-progressbar"]',
            ratio,
        )

    def set_volume(self, volume: int) -> bool:
        clamped = max(0, min(100, int(volume)))
        return self._drag_bar(
            '[data-testid="volume-bar"] [data-testid="progress-bar"]',
            '[data-testid="volume-bar"]',
            clamped / 100.0,
        )
