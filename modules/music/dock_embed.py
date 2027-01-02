"""Ancoragem nativa Win32 (SetParent + SetWindowRgn) para Web Players reais dentro do VHub."""

from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import json
import logging
import threading
import time
from typing import Any

logger = logging.getLogger("vhub.music.dock_embed")

# Constantes Win32
_GWL_STYLE = -16
_WS_CHILD = 0x40000000
_WS_POPUP = 0x80000000
_WS_CAPTION = 0x00C00000
_WS_THICKFRAME = 0x00040000
_WS_SYSMENU = 0x00080000
_SWP_NOZORDER = 0x0004
_SWP_FRAMECHANGED = 0x0020
_SWP_SHOWWINDOW = 0x0040
_SWP_NOACTIVATE = 0x0010

_GAP = 20
_SIDE_W = 210
_BAR_H = 84
_FULL_LEFT = _GAP + _SIDE_W + _GAP   # 250px
_FULL_RIGHT = _GAP + _SIDE_W + _GAP  # 250px
_RADIUS = 6
_NARROW_BREAKPOINT = 1280

# Helper JS universal (zero innerHTML — compatível com TrustedHTML do Google/YouTube Music)
_JS_COMMON_HANDLE = r"""
  const ensureHandle = () => {
    if (!document.body) return false;
    let h = document.getElementById('vhub-dock-handle');
    if (!h) {
      h = document.createElement('button');
      h.id = 'vhub-dock-handle';
      h.type = 'button';
      h.title = 'Minimizar para só o player';
      h.setAttribute('aria-label', 'Minimizar para só o player');
      const ns = 'http://www.w3.org/2000/svg';
      const svg = document.createElementNS(ns, 'svg');
      svg.setAttribute('viewBox', '0 0 16 16');
      svg.setAttribute('width', '14');
      svg.setAttribute('height', '14');
      svg.setAttribute('fill', 'none');
      svg.setAttribute('stroke', 'currentColor');
      svg.setAttribute('stroke-width', '2');
      svg.setAttribute('stroke-linecap', 'round');
      svg.setAttribute('stroke-linejoin', 'round');
      const poly = document.createElementNS(ns, 'polyline');
      poly.setAttribute('points', '4 6 8 10 12 6');
      svg.appendChild(poly);
      h.appendChild(svg);
      h.addEventListener('click', (e) => {
        e.preventDefault();
        e.stopPropagation();
        window.__vhubWantCollapse = true;
      });
      document.body.appendChild(h);
    }
    return true;
  };
  ensureHandle();
"""

_JS_HANDLE_CSS = r"""
      #vhub-dock-handle {
        position: fixed;
        top: 0;
        left: 50%;
        transform: translateX(-50%);
        width: 56px;
        height: 16px;
        padding: 0;
        margin: 0;
        border: 1px solid rgba(255, 255, 255, 0.16);
        border-top: 0;
        border-radius: 0 0 8px 8px;
        background: rgba(18, 24, 33, 0.88);
        color: #cbd5e1;
        display: inline-flex;
        align-items: center;
        justify-content: center;
        cursor: pointer;
        z-index: 2147483647;
        transition: background 0.14s ease, color 0.14s ease, height 0.14s ease;
      }
      #vhub-dock-handle:hover {
        height: 20px;
        background: rgba(30, 41, 59, 0.96);
        color: #ffffff;
      }
      html.vhub-mini #vhub-dock-handle {
        display: none;
      }
"""

_JS_SPOTIFY_DOCK = (
    r"""
(() => {
  if (!document.getElementById('vhub-dock-style')) {
    const st = document.createElement('style');
    st.id = 'vhub-dock-style';
    st.textContent = `
      html.vhub-mini [role="tooltip"],
      html.vhub-mini [data-tippy-root],
      html.vhub-mini .tippy-box {
        visibility: hidden !important;
        opacity: 0 !important;
      }
      div:has(> [data-testid="now-playing-bar"]) {
        box-sizing: border-box !important;
        padding: 0 !important;
        margin: 0 !important;
        height: 84px !important;
        min-height: 84px !important;
        background: #000000 !important;
        display: flex !important;
        align-items: center !important;
      }
      [data-testid="now-playing-bar"] {
        box-sizing: border-box !important;
        height: 72px !important;
        min-height: 72px !important;
        padding: 0 !important;
        margin: 0 !important;
        width: 100% !important;
        background: #000000 !important;
        transform: translateY(6px) !important;
      }
"""
    + _JS_HANDLE_CSS
    + r"""
    `;
    (document.head || document.documentElement).appendChild(st);
  }
"""
    + _JS_COMMON_HANDLE
    + r"""
  if (window.__vhubDockBound) return true;
  window.__vhubDockBound = true;
  window.__vhubEnsureBtn = ensureHandle;
  window.__vhubWantExpand = false;
  window.__vhubWantCollapse = false;
  window.__vhubHoverTip = { text: '', x: 0, visible: false };

  document.addEventListener('pointerover', (e) => {
    if (!document.documentElement.classList.contains('vhub-mini')) return;
    const btn = e.target && e.target.closest ? e.target.closest('[data-testid="now-playing-bar"] button, [data-testid="now-playing-bar"] [role="slider"]') : null;
    if (!btn) return;
    const txt = (btn.getAttribute('aria-label') || btn.getAttribute('title') || '').trim();
    if (!txt) return;
    const r = btn.getBoundingClientRect();
    window.__vhubHoverTip = { text: txt, x: Math.round(r.left + r.width / 2), visible: true };
  }, true);

  document.addEventListener('pointerout', (e) => {
    if (!document.documentElement.classList.contains('vhub-mini')) return;
    const btn = e.target && e.target.closest ? e.target.closest('[data-testid="now-playing-bar"] button, [data-testid="now-playing-bar"] [role="slider"]') : null;
    if (!btn) return;
    const rel = e.relatedTarget && e.relatedTarget.closest ? e.relatedTarget.closest('[data-testid="now-playing-bar"] button') : null;
    if (rel === btn) return;
    window.__vhubHoverTip = { text: '', x: 0, visible: false };
  }, true);

  document.addEventListener('click', (e) => {
    const btn = e.target && e.target.closest ? e.target.closest('button') : null;
    if (!btn || btn.id === 'vhub-dock-handle') return;
    const tid = (btn.getAttribute('data-testid') || '').toLowerCase();
    const aria = (btn.getAttribute('aria-label') || '').toLowerCase();
    const needsFullView = (
      tid === 'lyrics-button' ||
      tid === 'control-button-queue' ||
      tid === 'cover-art-button' ||
      tid === 'pip-toggle-button' ||
      tid === 'fullscreen-mode-button' ||
      aria.includes('letra') ||
      aria.includes('lyrics') ||
      aria.includes('fila') ||
      aria.includes('queue') ||
      aria.includes('dispositivo') ||
      aria.includes('device') ||
      aria.includes('playlist') ||
      aria.includes('tocando agora') ||
      aria.includes('now playing')
    );
    if (needsFullView) {
      window.__vhubWantExpand = true;
    }
  }, true);
  return true;
})()
"""
)

_JS_YOUTUBE_DOCK = (
    r"""
(() => {
  if (!document.getElementById('vhub-yt-dock-style')) {
    const st = document.createElement('style');
    st.id = 'vhub-yt-dock-style';
    st.textContent = `
      html.vhub-mini tp-yt-paper-tooltip,
      html.vhub-mini [role="tooltip"] {
        visibility: hidden !important;
        opacity: 0 !important;
      }
      /* Mantém a barra do YouTube Music 100% ORIGINAL (igual maximizado — Foto 1!) */
      ytmusic-player-bar,
      #player-bar-background {
        height: 84px !important;
        min-height: 84px !important;
        background: #212121 !important;
      }
      /* No modo minimizado:
         - NÃO mexe na posição/largura da barra vermelha nem da bolinha
         - esconde o conteúdo acima e pinta de #0b0f14 (fundo do VHub) para os 8px extras do recorte
           mostrarem só a metade superior da bolinha vermelha limpa, sem nada vazando atrás */
      html.vhub-mini,
      html.vhub-mini body,
      html.vhub-mini ytmusic-app {
        overflow: hidden !important;
        scrollbar-width: none !important;
        background: #0b0f14 !important;
      }
      html.vhub-mini::-webkit-scrollbar,
      html.vhub-mini body::-webkit-scrollbar,
      html.vhub-mini ytmusic-app::-webkit-scrollbar {
        display: none !important;
        width: 0 !important;
        height: 0 !important;
      }
      html.vhub-mini tp-yt-app-drawer,
      html.vhub-mini ytmusic-guide-renderer,
      html.vhub-mini ytmusic-nav-bar,
      html.vhub-mini ytmusic-app-layout > *:not(ytmusic-player-bar):not(#player-bar-background) {
        visibility: hidden !important;
        opacity: 0 !important;
        pointer-events: none !important;
      }
"""
    + _JS_HANDLE_CSS
    + r"""
    `;
    (document.head || document.documentElement).appendChild(st);
  }
"""
    + _JS_COMMON_HANDLE
    + r"""
  if (window.__vhubDockBound) return true;
  window.__vhubDockBound = true;
  window.__vhubEnsureBtn = ensureHandle;
  window.__vhubWantExpand = false;
  window.__vhubWantCollapse = false;
  window.__vhubHoverTip = { text: '', x: 0, visible: false };

  document.addEventListener('pointerover', (e) => {
    if (!document.documentElement.classList.contains('vhub-mini')) return;
    const el = e.target && e.target.closest ? e.target.closest('ytmusic-player-bar button, ytmusic-player-bar tp-yt-paper-icon-button') : null;
    if (!el) return;
    const txt = (el.getAttribute('aria-label') || el.getAttribute('title') || '').trim();
    if (!txt) return;
    const r = el.getBoundingClientRect();
    window.__vhubHoverTip = { text: txt, x: Math.round(r.left + r.width / 2), visible: true };
  }, true);

  document.addEventListener('pointerout', (e) => {
    if (!document.documentElement.classList.contains('vhub-mini')) return;
    const el = e.target && e.target.closest ? e.target.closest('ytmusic-player-bar button, ytmusic-player-bar tp-yt-paper-icon-button') : null;
    if (!el) return;
    const rel = e.relatedTarget && e.relatedTarget.closest ? e.relatedTarget.closest('ytmusic-player-bar button, ytmusic-player-bar tp-yt-paper-icon-button') : null;
    if (rel === el) return;
    window.__vhubHoverTip = { text: '', x: 0, visible: false };
  }, true);

  document.addEventListener('click', (e) => {
    if (window.__vhubClosingOverlays) return;
    if (!document.documentElement.classList.contains('vhub-mini')) return;
    const raw = e.target;
    if (!raw || !raw.closest) return;
    // Ignora controles que funcionam direto na barra minimizada
    const stayMini = raw.closest(
      '#play-pause-button, .previous-button, .next-button, .shuffle, .repeat, ' +
      '#progress-bar, #volume-slider, .volume, ytmusic-like-button-renderer, #vhub-dock-handle'
    );
    if (stayMini) return;
    // Auto-expande para qualquer ação que abre página, álbum, artista, menu (⋮) ou painel superior
    const target = raw.closest(
      'ytmusic-player-bar .toggle-player-page-button, ' +
      'ytmusic-player-bar .thumbnail-image-wrapper, ' +
      'ytmusic-player-bar .thumbnail, ' +
      'ytmusic-player-bar .title, ' +
      'ytmusic-player-bar .byline, ' +
      'ytmusic-player-bar .content-info-wrapper, ' +
      'ytmusic-player-bar a[href], ' +
      'ytmusic-player-bar .menu, ' +
      'ytmusic-player-bar ytmusic-menu-renderer, ' +
      'ytmusic-player-bar button[aria-label*="página do player" i], ' +
      'ytmusic-player-bar button[aria-label*="player page" i], ' +
      'ytmusic-player-bar button[aria-label*="menu" i], ' +
      'ytmusic-player-bar button[aria-label*="mais aç" i], ' +
      'ytmusic-player-bar button[aria-label*="more" i], ' +
      'ytmusic-player-bar button[aria-label*="abrir" i], ' +
      'ytmusic-player-bar button[aria-label*="expand" i]'
    );
    if (target) {
      window.__vhubWantExpand = true;
    }
  }, true);
  return true;
})()
"""
)

_JS_GENERIC_DOCK = (
    r"""
(() => {
  if (!document.getElementById('vhub-dock-style')) {
    const st = document.createElement('style');
    st.id = 'vhub-dock-style';
    st.textContent = `
"""
    + _JS_HANDLE_CSS
    + r"""
    `;
    (document.head || document.documentElement).appendChild(st);
  }
"""
    + _JS_COMMON_HANDLE
    + r"""
  if (window.__vhubDockBound) return true;
  window.__vhubDockBound = true;
  window.__vhubEnsureBtn = ensureHandle;
  window.__vhubWantExpand = false;
  window.__vhubWantCollapse = false;
  window.__vhubHoverTip = { text: '', x: 0, visible: false };
  return true;
})()
"""
)

_JS_DEEZER_DOCK = (
    r"""
(() => {
  if (!document.getElementById('vhub-dz-dock-style')) {
    const st = document.createElement('style');
    st.id = 'vhub-dz-dock-style';
    st.textContent = `
      html.vhub-mini [role="tooltip"]:not([data-testid="volume_menu"]) {
        visibility: hidden !important;
        opacity: 0 !important;
      }
      /* Mantém SOMENTE a barra raiz do Deezer (.css-es9l8n) em 84px exatos,
         sem atingir o bloco central de botões e sem a linha clara no topo */
      .css-es9l8n {
        box-sizing: border-box !important;
        height: 84px !important;
        min-height: 84px !important;
        background: rgb(20, 18, 22) !important;
        border: 0 !important;
        border-top-color: rgb(20, 18, 22) !important;
      }
      /* No modo minimizado, isola a barra inferior e esconde scrollbar */
      html.vhub-mini,
      html.vhub-mini body {
        overflow: hidden !important;
        scrollbar-width: none !important;
        background: #0b0f14 !important;
      }
      html.vhub-mini::-webkit-scrollbar,
      html.vhub-mini body::-webkit-scrollbar {
        display: none !important;
        width: 0 !important;
        height: 0 !important;
      }
      /* Garante que o popup de volume fique sempre acima */
      [data-testid="volume_menu"] {
        z-index: 2147483640 !important;
      }
"""
    + _JS_HANDLE_CSS
    + r"""
    `;
    (document.head || document.documentElement).appendChild(st);
  }
"""
    + _JS_COMMON_HANDLE
    + r"""
  if (window.__vhubDockBound) return true;
  window.__vhubDockBound = true;
  window.__vhubEnsureBtn = ensureHandle;
  window.__vhubWantExpand = false;
  window.__vhubWantCollapse = false;
  window.__vhubHoverTip = { text: '', x: 0, visible: false };

  document.addEventListener('pointerover', (e) => {
    if (!document.documentElement.classList.contains('vhub-mini')) return;
    const btn = e.target && e.target.closest ? e.target.closest('button') : null;
    if (!btn) return;
    const txt = (btn.getAttribute('aria-label') || btn.getAttribute('title') || '').trim();
    if (!txt) return;
    const r = btn.getBoundingClientRect();
    window.__vhubHoverTip = { text: txt, x: Math.round(r.left + r.width / 2), visible: true };
  }, true);

  document.addEventListener('pointerout', (e) => {
    if (!document.documentElement.classList.contains('vhub-mini')) return;
    const btn = e.target && e.target.closest ? e.target.closest('button') : null;
    if (!btn) return;
    const rel = e.relatedTarget && e.relatedTarget.closest ? e.relatedTarget.closest('button') : null;
    if (rel === btn) return;
    window.__vhubHoverTip = { text: '', x: 0, visible: false };
  }, true);

  document.addEventListener('click', (e) => {
    if (window.__vhubClosingOverlays) return;
    if (!document.documentElement.classList.contains('vhub-mini')) return;
    const raw = e.target;
    if (!raw || !raw.closest) return;
    const stayMini = raw.closest(
      '[data-testid="play_button_play"], [data-testid="play_button_pause"], ' +
      '[data-testid="previous_track_button"], [data-testid="next_track_button"], ' +
      '[data-testid="shuffle_play_button_off"], [data-testid="shuffle_play_button_on"], ' +
      '[data-testid="repeat_button_off"], [data-testid="repeat_button_all"], [data-testid="repeat_button_single"], ' +
      '[data-testid="add_to_favorite_button_off"], [data-testid="add_to_favorite_button_on"], ' +
      '[data-testid="progress_bar"], [data-testid="volume_button_default"], [data-testid="volume_button_mute"], ' +
      '[data-testid="volume_menu"], #vhub-dock-handle'
    );
    if (stayMini) return;
    const target = raw.closest(
      '[data-testid="item_cover"], [data-testid="item_title"], [data-testid="item_subtitle"], ' +
      '[data-testid="add_to_playlist_button"], [data-testid="queue_list_button"], ' +
      '[data-testid="chromecast_button"], [data-testid="audio_settings_button"], a[href]'
    );
    if (target) {
      window.__vhubWantExpand = true;
    }
  }, true);
  return true;
})()
"""
)

_JS_AMAZON_DOCK = (
    r"""
(() => {
  if (!document.getElementById('vhub-amz-dock-style')) {
    const st = document.createElement('style');
    st.id = 'vhub-amz-dock-style';
    st.textContent = `
      html.vhub-mini,
      html.vhub-mini body {
        overflow: hidden !important;
        scrollbar-width: none !important;
        background: #0b0f14 !important;
      }
      html.vhub-mini::-webkit-scrollbar,
      html.vhub-mini body::-webkit-scrollbar {
        display: none !important;
        width: 0 !important;
        height: 0 !important;
      }
      /* No modo minimizado, cobre a faixa acima da barra com o fundo do VHub (#0b0f14)
         para a barra de progresso e a bolinha branca aparecerem inteiras sem conteúdo da página vazando atrás */
      html.vhub-mini .RwnDra_miniPlayer {
        z-index: 2147483630 !important;
      }
      html.vhub-mini .RwnDra_miniPlayer::before {
        content: "" !important;
        position: absolute !important;
        left: 0 !important;
        right: 0 !important;
        top: -14px !important;
        height: 14px !important;
        background: #0b0f14 !important;
        pointer-events: none !important;
        z-index: 0 !important;
      }
      html.vhub-mini .tQmW5q_playbackProgressBar,
      html.vhub-mini [data-testid="Slider,MiniPlayer_ProgressSlider"] {
        position: relative !important;
        z-index: 2 !important;
      }
"""
    + _JS_HANDLE_CSS
    + r"""
    `;
    (document.head || document.documentElement).appendChild(st);
  }
"""
    + _JS_COMMON_HANDLE
    + r"""
  if (window.__vhubDockBound) return true;
  window.__vhubDockBound = true;
  window.__vhubWantExpand = false;
  window.__vhubWantCollapse = false;
  window.__vhubHoverTip = { text: '', x: 0, visible: false };
  window.__vhubHoverProgress = false;

  // Detecta automaticamente qualquer modal/aviso/upsell (ex.: limite de plano não-Premium)
  // ou menu/portal que abra sobre a tela enquanto o Amazon Music está minimizado.
  const seenModals = new WeakSet();
  const isVisibleOverlay = (el, minW, minH) => {
    if (!el || el.id === 'vhub-dock-handle') return false;
    if (el.closest && el.closest('.RwnDra_miniPlayer')) return false;
    const tid = (el.getAttribute && el.getAttribute('data-testid')) || '';
    if (/ColorOverlay/i.test(tid)) return false;
    const role = (el.getAttribute && el.getAttribute('role')) || '';
    if (role === 'tooltip') return false;
    const s = getComputedStyle(el);
    if (s.display === 'none' || s.visibility === 'hidden' || parseFloat(s.opacity || '1') <= 0.05) return false;
    const r = el.getBoundingClientRect();
    return r.width >= minW && r.height >= minH;
  };
  const MODAL_SEL = [
    '[role="dialog"]',
    '[role="alertdialog"]',
    '[aria-modal="true"]',
    '[role="menu"]',
    '[role="listbox"]',
    '[data-testid*="Modal" i]',
    '[data-testid*="Dialog" i]',
    '[data-testid*="Upsell" i]',
    '[data-testid*="Paywall" i]',
    '[data-testid*="Prompt" i]',
    '[data-testid*="Popover" i]',
    '[data-testid*="FreeTier" i]',
    '[data-testid*="Unlimited" i]',
    '[data-testid*="Subscription" i]',
    '[data-testid*="Alert" i]'
  ].join(', ');

  const checkAmazonModal = () => {
    if (!document.documentElement.classList.contains('vhub-mini')) return;
    if (window.__vhubWantExpand) return;
    const candidates = document.querySelectorAll(MODAL_SEL);
    for (const el of candidates) {
      if (seenModals.has(el)) continue;
      if (isVisibleOverlay(el, 120, 60)) {
        seenModals.add(el);
        window.__vhubWantExpand = true;
        return;
      }
    }
    // Toast / snackbar (ex.: aviso ao curtir/descurtir ou plano gratuito).
    // Usa o texto atual para detectar também quando o mesmo nó é reutilizado com nova mensagem.
    const toast = document.querySelector('[data-testid="Toast"], [data-testid="toastAnimatedContainer"]');
    if (toast && isVisibleOverlay(toast, 80, 24)) {
      const txt = (toast.textContent || '').trim();
      if (txt && txt !== window.__vhubLastToastText) {
        window.__vhubLastToastText = txt;
        window.__vhubWantExpand = true;
        return;
      }
    }
    // Portais diretos sob document.body (fora de #root)
    if (document.body) {
      for (const el of document.body.children) {
        if (el.id === 'root' || el.id === 'vhub-dock-handle' || el.id === 'logo') continue;
        if (el.tagName !== 'DIV' && el.tagName !== 'SECTION') continue;
        if (seenModals.has(el)) continue;
        const s = getComputedStyle(el);
        const z = parseInt(s.zIndex || '0', 10);
        if (z >= 1 && isVisibleOverlay(el, 140, 80)) {
          seenModals.add(el);
          window.__vhubWantExpand = true;
          return;
        }
      }
    }
  };

  window.__vhubEnsureBtn = () => {
    ensureHandle();
    checkAmazonModal();
  };

  if (document.body && typeof MutationObserver !== 'undefined') {
    const obs = new MutationObserver(() => {
      if (document.documentElement.classList.contains('vhub-mini')) {
        checkAmazonModal();
      }
    });
    obs.observe(document.body, {
      childList: true,
      subtree: true,
      attributes: true,
      attributeFilter: ['style', 'class', 'hidden', 'aria-modal']
    });
  }

  const updateProgressHover = (clientX, clientY) => {
    if (!document.documentElement.classList.contains('vhub-mini')) {
      window.__vhubHoverProgress = false;
      return;
    }
    const pb = document.querySelector('.tQmW5q_playbackProgressBar, [data-testid="Slider,MiniPlayer_ProgressSlider"]');
    if (!pb) {
      window.__vhubHoverProgress = false;
      return;
    }
    const r = pb.getBoundingClientRect();
    window.__vhubHoverProgress = (
      clientX >= r.left &&
      clientX <= r.right &&
      clientY >= r.top - 4 &&
      clientY <= r.bottom + 8
    );
  };
  document.addEventListener('pointermove', (e) => {
    updateProgressHover(e.clientX, e.clientY);
  }, true);
  document.addEventListener('mousemove', (e) => {
    updateProgressHover(e.clientX, e.clientY);
  }, true);
  document.addEventListener('pointerleave', () => {
    window.__vhubHoverProgress = false;
  }, true);
  document.documentElement.addEventListener('mouseleave', () => {
    window.__vhubHoverProgress = false;
  }, true);

  document.addEventListener('pointerover', (e) => {
    if (!document.documentElement.classList.contains('vhub-mini')) return;
    const btn = e.target && e.target.closest ? e.target.closest('button') : null;
    if (!btn) return;
    const txt = (btn.getAttribute('aria-label') || btn.getAttribute('title') || '').trim();
    if (!txt) return;
    const r = btn.getBoundingClientRect();
    window.__vhubHoverTip = { text: txt, x: Math.round(r.left + r.width / 2), visible: true };
  }, true);

  document.addEventListener('pointerout', (e) => {
    if (!document.documentElement.classList.contains('vhub-mini')) return;
    const btn = e.target && e.target.closest ? e.target.closest('button') : null;
    if (!btn) return;
    const rel = e.relatedTarget && e.relatedTarget.closest ? e.relatedTarget.closest('button') : null;
    if (rel === btn) return;
    window.__vhubHoverTip = { text: '', x: 0, visible: false };
  }, true);

  document.addEventListener('click', (e) => {
    if (window.__vhubClosingOverlays) return;
    if (!document.documentElement.classList.contains('vhub-mini')) return;
    const raw = e.target;
    if (!raw || !raw.closest) return;
    const stayMini = raw.closest(
      '[data-testid="IconButton,MiniPlayer_Pause"], [data-testid="IconButton,MiniPlayer_Play"], ' +
      '[data-testid="IconButton,MiniPlayer_PreviousButton"], [data-testid="IconButton,MiniPlayer_NextButton"], ' +
      '[data-testid="IconButton,MiniPlayer_Follow_Follow"], [data-testid="IconButton,MiniPlayer_Follow_Unfollow"], ' +
      '[data-testid="IconButton,VolumeSliderIconButton"], [data-testid="Slider,MiniPlayer_ProgressSlider"], ' +
      'input.RPf8Hq_seekInput, #vhub-dock-handle'
    );
    if (stayMini) return;
    // Menu de três pontinhos: expande primeiro e só então re-clica no botão,
    // pois o resize da janela fechava o popover antes do usuário ver as opções.
    const menuBtn = raw.closest('[data-testid="IconButton,MiniPlayer_ContextMenu"]');
    if (menuBtn) {
      e.preventDefault();
      e.stopPropagation();
      window.__vhubPendingReclick = '[data-testid="IconButton,MiniPlayer_ContextMenu"]';
      window.__vhubWantExpand = true;
      return;
    }
    const target = raw.closest(
      '[data-testid="MiniPlayer_Title"], ' +
      '[data-testid="Box,BadgeGroup"], [data-testid="Badge"][aria-label*="letra" i], [aria-label*="letra" i], ' +
      'button[aria-label*="Entrar em tela cheia" i], button[aria-label*="Abre o menu" i], ' +
      'a[href], button[aria-label*="tela cheia" i], button[aria-label*="fila" i], button[aria-label*="letra" i]'
    );
    if (target) {
      window.__vhubWantExpand = true;
    }
  }, true);
  return true;
})()
"""
)

_JS_APPLE_DOCK = (
    r"""
(() => {
  if (!document.getElementById('vhub-apple-dock-style')) {
    const st = document.createElement('style');
    st.id = 'vhub-apple-dock-style';
    st.textContent = `
      /* No modo expandido, o Apple Music fica 100% original (pílula flutuante 668x56).
         No modo minimizado, expande a própria barra oficial do Apple Music para preencher
         os 84px exatos do dock do VHub, sem perder nenhum ícone, fonte ou controle. */
      html.vhub-mini,
      html.vhub-mini body {
        overflow: hidden !important;
        scrollbar-width: none !important;
        background: #1f1f1f !important;
      }
      html.vhub-mini::-webkit-scrollbar,
      html.vhub-mini body::-webkit-scrollbar {
        display: none !important;
        width: 0 !important;
        height: 0 !important;
      }
      html.vhub-mini [data-testid="player-bar"] {
        position: fixed !important;
        left: 0 !important;
        right: 0 !important;
        bottom: 0 !important;
        width: 100% !important;
        height: 84px !important;
        min-height: 84px !important;
        margin: 0 !important;
        padding: 0 !important;
        background: transparent !important;
        display: flex !important;
        align-items: center !important;
        justify-content: center !important;
        z-index: 2147483630 !important;
      }
      html.vhub-mini [data-testid="player-bar"] > .wrapper {
        width: 100% !important;
        height: 84px !important;
        margin: 0 !important;
        padding: 0 !important;
        display: flex !important;
        align-items: center !important;
        justify-content: center !important;
      }
      html.vhub-mini [data-testid="chrome-player"] {
        width: 100% !important;
        max-width: none !important;
        height: 84px !important;
        margin: 0 !important;
        padding: 0 24px !important;
        box-sizing: border-box !important;
        grid-template-columns: 152px minmax(0, 1fr) 58px !important;
        column-gap: 20px !important;
        align-items: center !important;
        border-radius: 6px !important;
      }
      html.vhub-mini [data-testid="chrome-player"]::before {
        background: var(--vhub-apple-bg, rgba(38, 38, 40, 0.88)) !important;
        backdrop-filter: saturate(1.8) blur(22px) !important;
        -webkit-backdrop-filter: saturate(1.8) blur(22px) !important;
        border-radius: 6px !important;
        inset: 0 !important;
        width: 100% !important;
        height: 100% !important;
        transition: background 0.55s ease !important;
      }
      html.vhub-mini [data-testid="player-lcd"] {
        width: 100% !important;
        height: 64px !important;
        box-sizing: border-box !important;
        align-items: center !important;
      }
      html.vhub-mini [data-testid="player-lcd-progress"],
      html.vhub-mini [data-testid="player-progress-container"],
      html.vhub-mini [data-testid="player-progress"] {
        width: 100% !important;
      }
      html.vhub-mini .chrome-volume__slider {
        z-index: 2147483640 !important;
      }
"""
    + _JS_HANDLE_CSS
    + r"""
    `;
    (document.head || document.documentElement).appendChild(st);
  }
"""
    + _JS_COMMON_HANDLE
    + r"""
  if (window.__vhubDockBound) return true;
  window.__vhubDockBound = true;
  window.__vhubWantExpand = false;
  window.__vhubWantCollapse = false;
  window.__vhubHoverTip = { text: '', x: 0, visible: false };

  const seenModals = new WeakSet();
  const isVisibleOverlay = (el, minW, minH) => {
    if (!el || el.id === 'vhub-dock-handle') return false;
    if (el.closest && el.closest('[data-testid="player-bar"]')) return false;
    // Ignora o banner fixo promocional (upsell-banner) e o seletor de idioma fechado
    // que estavam disparando auto-expansão logo ao minimizar.
    const tid = (el.getAttribute && el.getAttribute('data-testid')) || '';
    if (/upsell-banner|locale-switcher/i.test(tid)) return false;
    if (el.closest && el.closest('[data-testid="upsell-banner"]')) return false;
    const role = (el.getAttribute && el.getAttribute('role')) || '';
    if (role === 'tooltip') return false;
    const s = getComputedStyle(el);
    if (s.display === 'none' || s.visibility === 'hidden' || parseFloat(s.opacity || '1') <= 0.05) return false;
    const r = el.getBoundingClientRect();
    return r.width >= minW && r.height >= minH;
  };
  const MODAL_SEL = [
    'dialog[open]',
    '[role="dialog"]',
    '[role="alertdialog"]',
    '[aria-modal="true"]',
    '[role="menu"]',
    '[data-testid*="modal" i]:not([data-testid*="locale-switcher" i])',
    '[data-testid*="drawer" i]',
    '[data-testid*="queue" i]:not([data-testid="up-next-button"])'
  ].join(', ');

  const checkAppleModal = () => {
    if (!document.documentElement.classList.contains('vhub-mini')) return;
    if (window.__vhubWantExpand) return;
    if (Date.now() < (window.__vhubSuppressExpandUntil || 0)) return;
    const candidates = document.querySelectorAll(MODAL_SEL);
    for (const el of candidates) {
      if (seenModals.has(el)) continue;
      if (isVisibleOverlay(el, 120, 60)) {
        seenModals.add(el);
        window.__vhubWantExpand = true;
        return;
      }
    }
  };

  let lastBgHex = '';
  const updateAppleTint = () => {
    try {
      const inst = window.MusicKit && typeof window.MusicKit.getInstance === 'function'
        ? window.MusicKit.getInstance()
        : null;
      const hex = (inst && inst.nowPlayingItem && inst.nowPlayingItem.attributes && inst.nowPlayingItem.attributes.artwork && inst.nowPlayingItem.attributes.artwork.bgColor) || '';
      const clean = String(hex).replace(/^#/, '').trim();
      if (!/^[0-9a-f]{6}$/i.test(clean) || clean === lastBgHex) return;
      lastBgHex = clean;
      const r = parseInt(clean.slice(0, 2), 16);
      const g = parseInt(clean.slice(2, 4), 16);
      const b = parseInt(clean.slice(4, 6), 16);
      // Mantém boa leitura dos textos/ícones brancos mesmo em capas muito claras (ex.: f0f0f0)
      const lum = (0.299 * r + 0.587 * g + 0.114 * b) / 255;
      const factor = lum > 0.65 ? 0.34 : (lum > 0.45 ? 0.52 : 0.72);
      const dr = Math.round(r * factor + 18 * (1 - factor));
      const dg = Math.round(g * factor + 18 * (1 - factor));
      const db = Math.round(b * factor + 22 * (1 - factor));
      const dr2 = Math.round(dr * 0.55 + 22 * 0.45);
      const dg2 = Math.round(dg * 0.55 + 22 * 0.45);
      const db2 = Math.round(db * 0.55 + 26 * 0.45);
      document.documentElement.style.setProperty(
        '--vhub-apple-bg',
        `linear-gradient(110deg, rgba(${dr}, ${dg}, ${db}, 0.90) 0%, rgba(${dr2}, ${dg2}, ${db2}, 0.92) 100%)`
      );
    } catch (_) {}
  };

  window.__vhubEnsureBtn = () => {
    ensureHandle();
    checkAppleModal();
    updateAppleTint();
  };

  // Fecha automaticamente tela cheia, modais, menus e fila ao minimizar pela lingueta ⌄
  window.__vhubCloseOverlays = () => {
    window.__vhubClosingOverlays = true;
    try {
      // 1) Fecha <dialog open> nativos
      document.querySelectorAll('dialog[open]').forEach((d) => {
        try { d.close(); } catch (_) {}
      });
      // 2) Tenta botão de sair/fechar do player em tela cheia (inclusive Shadow DOM)
      const exitHost = document.querySelector('amp-playback-controls-exit');
      if (exitHost && exitHost.shadowRoot) {
        const eb = exitHost.shadowRoot.querySelector('button');
        if (eb) eb.click();
      }
      // 3) Botões de fechar visíveis dentro de overlays/takeovers (ignora banners fixos e locale)
      document.querySelectorAll(
        'button[aria-label*="fechar" i], button[aria-label*="close" i], button[aria-label*="sair da tela cheia" i], button[aria-label*="exit fullscreen" i]'
      ).forEach((b) => {
        const tid = (b.getAttribute('data-testid') || '');
        if (/upsell-banner|locale-switcher/i.test(tid)) return;
        const r = b.getBoundingClientRect();
        if (r.width > 0 && r.height > 0) b.click();
      });
      // 4) Fecha drawer de Seguintes se estiver aberto
      const upNext = document.querySelector('[data-testid="up-next-button"][aria-expanded="true"]');
      if (upNext) upNext.click();
      // 5) Escape fecha menus contextuais, popovers e player em tela cheia nativamente
      const evInit = { key: 'Escape', code: 'Escape', keyCode: 27, which: 27, bubbles: true, cancelable: true };
      (document.activeElement || document.body).dispatchEvent(new KeyboardEvent('keydown', evInit));
      document.dispatchEvent(new KeyboardEvent('keydown', evInit));
    } catch (_) {}
    setTimeout(() => { window.__vhubClosingOverlays = false; }, 120);
  };

  if (document.body && typeof MutationObserver !== 'undefined') {
    const obs = new MutationObserver(() => {
      if (document.documentElement.classList.contains('vhub-mini')) {
        checkAppleModal();
      }
    });
    obs.observe(document.body, {
      childList: true,
      subtree: true,
      attributes: true,
      attributeFilter: ['style', 'class', 'hidden', 'open', 'aria-modal']
    });
  }

  document.addEventListener('pointerover', (e) => {
    if (!document.documentElement.classList.contains('vhub-mini')) return;
    const btn = e.target && e.target.closest ? e.target.closest('[data-testid="chrome-player"] button, [data-testid="chrome-player"] [role="button"]') : null;
    if (!btn) return;
    const txt = (btn.getAttribute('aria-label') || btn.getAttribute('title') || '').trim();
    if (!txt) return;
    const r = btn.getBoundingClientRect();
    window.__vhubHoverTip = { text: txt, x: Math.round(r.left + r.width / 2), visible: true };
  }, true);

  document.addEventListener('pointerout', (e) => {
    if (!document.documentElement.classList.contains('vhub-mini')) return;
    const btn = e.target && e.target.closest ? e.target.closest('[data-testid="chrome-player"] button, [data-testid="chrome-player"] [role="button"]') : null;
    if (!btn) return;
    const rel = e.relatedTarget && e.relatedTarget.closest ? e.relatedTarget.closest('[data-testid="chrome-player"] button, [data-testid="chrome-player"] [role="button"]') : null;
    if (rel === btn) return;
    window.__vhubHoverTip = { text: '', x: 0, visible: false };
  }, true);

  document.addEventListener('click', (e) => {
    if (window.__vhubClosingOverlays) return;
    if (!document.documentElement.classList.contains('vhub-mini')) return;
    const raw = e.target;
    if (!raw || !raw.closest) return;
    const stayMini = raw.closest(
      'amp-playback-controls-play, amp-playback-controls-shuffle, amp-playback-controls-repeat, ' +
      '.skip, [data-testid="player-lcd-progress"], [data-testid="chrome-volume"], #vhub-dock-handle'
    );
    if (stayMini) return;
    // Botões de painel/menu (Seguintes / ...): expande primeiro e re-clica após o resize
    const queueBtn = raw.closest('[data-testid="up-next-button"]');
    if (queueBtn) {
      e.preventDefault();
      e.stopPropagation();
      window.__vhubSuppressExpandUntil = 0;
      window.__vhubPendingReclick = '[data-testid="up-next-button"]';
      window.__vhubWantExpand = true;
      return;
    }
    const moreBtn = raw.closest('[data-testid="chrome-player"] .contextual-menu__trigger, [data-testid="chrome-player"] [data-testid="more-button"]');
    if (moreBtn) {
      e.preventDefault();
      e.stopPropagation();
      window.__vhubSuppressExpandUntil = 0;
      window.__vhubPendingReclick = '[data-testid="chrome-player"] .contextual-menu__trigger';
      window.__vhubWantExpand = true;
      return;
    }
    const target = raw.closest(
      '[data-testid="player-lcd-artwork-overlay"], [data-testid="marquee-text-item-button"], a[href]'
    );
    if (target) {
      window.__vhubSuppressExpandUntil = 0;
      window.__vhubWantExpand = true;
    }
  }, true);
  return true;
})()
"""
)

_JS_BY_PROVIDER: dict[str, str] = {
    "spotify": _JS_SPOTIFY_DOCK,
    "youtube": _JS_YOUTUBE_DOCK,
    "deezer": _JS_DEEZER_DOCK,
    "amazon": _JS_AMAZON_DOCK,
    "apple": _JS_APPLE_DOCK,
}


class EmbeddedPlayerDock:
    """Gerencia uma janela filha WebView2 real ancorada no espaço do mini player do VHub."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._user32 = ctypes.WinDLL("user32", use_last_error=True)
        self._gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
        self._setup_win32()

        self._parent_win: Any = None
        self._parent_title = "VHub"
        self._child_win: Any = None
        self._child_title = ""
        self._provider_id = ""
        self._child_loaded = False
        self._attached = False
        self._expanded = False
        self._parent_hwnd = 0
        self._child_hwnd = 0
        self._last_sig: tuple[int, int, bool] = (0, 0, False)
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def _setup_win32(self) -> None:
        self._user32.FindWindowW.argtypes = [wt.LPCWSTR, wt.LPCWSTR]
        self._user32.FindWindowW.restype = wt.HWND
        self._user32.SetParent.argtypes = [wt.HWND, wt.HWND]
        self._user32.SetParent.restype = wt.HWND
        self._user32.GetWindowLongW.argtypes = [wt.HWND, ctypes.c_int]
        self._user32.GetWindowLongW.restype = ctypes.c_long
        self._user32.SetWindowLongW.argtypes = [wt.HWND, ctypes.c_int, ctypes.c_long]
        self._user32.SetWindowLongW.restype = ctypes.c_long
        self._user32.GetClientRect.argtypes = [wt.HWND, ctypes.POINTER(wt.RECT)]
        self._user32.GetClientRect.restype = wt.BOOL
        self._user32.SetWindowPos.argtypes = [
            wt.HWND, wt.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wt.UINT
        ]
        self._user32.SetWindowPos.restype = wt.BOOL
        self._user32.SetWindowRgn.argtypes = [wt.HWND, wt.HRGN, wt.BOOL]
        self._user32.SetWindowRgn.restype = wt.BOOL
        self._user32.GetDpiForWindow.argtypes = [wt.HWND]
        self._user32.GetDpiForWindow.restype = wt.UINT
        self._gdi32.CreateRoundRectRgn.argtypes = [
            ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int
        ]
        self._gdi32.CreateRoundRectRgn.restype = wt.HRGN

    def set_parent_window(self, window: Any, title: str = "VHub") -> None:
        with self._lock:
            self._parent_win = window
            self._parent_title = title

    def is_attached_for(self, provider_id: str) -> bool:
        with self._lock:
            return self._child_win is not None and self._provider_id == provider_id

    def is_expanded(self) -> bool:
        with self._lock:
            return self._expanded

    def attach(self, provider_id: str, child_win: Any, child_title: str, start_expanded: bool = False) -> None:
        with self._lock:
            self._stop.clear()
            self._provider_id = provider_id
            self._child_win = child_win
            self._child_title = child_title
            self._child_loaded = False
            self._attached = False
            self._expanded = bool(start_expanded)
            self._last_sig = (0, 0, False)
            if self._thread is None or not self._thread.is_alive():
                self._thread = threading.Thread(
                    target=self._loop, name="vhub-dock-embed", daemon=True
                )
                self._thread.start()
        self._set_sidebar_toggle(visible=True, expanded=bool(start_expanded))

    def mark_loaded(self) -> None:
        with self._lock:
            self._child_loaded = True
            win = self._child_win
            is_mini = not self._expanded
            pid = self._provider_id
        script = _JS_BY_PROVIDER.get(pid, _JS_GENERIC_DOCK)
        if win is not None:
            try:
                win.evaluate_js(script)
                op = "add" if is_mini else "remove"
                win.evaluate_js(f"document.documentElement.classList.{op}('vhub-mini');")
            except Exception:
                pass
        self._set_sidebar_toggle(visible=True, expanded=not is_mini)

    def toggle_expand(self) -> dict[str, bool]:
        with self._lock:
            if self._child_win is None:
                return {"expanded": False}
            self._expanded = not self._expanded
            exp = self._expanded
        self._sync_bounds(force=True)
        self._apply_mini_state(not exp)
        self._set_sidebar_toggle(visible=True, expanded=exp)
        return {"expanded": exp}

    def set_expanded(self, expanded: bool) -> None:
        with self._lock:
            if self._child_win is None or self._expanded == expanded:
                return
            self._expanded = expanded
        self._sync_bounds(force=True)
        self._apply_mini_state(not expanded)
        self._set_sidebar_toggle(visible=True, expanded=expanded)

    def detach(self) -> None:
        with self._lock:
            self._stop.set()
            self._child_win = None
            self._child_title = ""
            self._provider_id = ""
            self._child_loaded = False
            self._attached = False
            self._expanded = False
            self._child_hwnd = 0
            self._last_sig = (0, 0, False)
        self._set_sidebar_toggle(visible=False, expanded=False)
        self._hide_tip()

    def _apply_mini_state(self, is_mini: bool) -> None:
        with self._lock:
            win = self._child_win
            loaded = self._child_loaded
        if win is None or not loaded:
            return
        try:
            op = "add" if is_mini else "remove"
            win.evaluate_js(f"document.documentElement.classList.{op}('vhub-mini');")
            if is_mini:
                win.evaluate_js(
                    "(() => {"
                    " window.__vhubSuppressExpandUntil = Date.now() + 1200;"
                    " if (typeof window.__vhubCloseOverlays === 'function') window.__vhubCloseOverlays();"
                    "})()"
                )
            else:
                win.evaluate_js(
                    "(() => {"
                    " const sel = window.__vhubPendingReclick;"
                    " if (!sel) return;"
                    " window.__vhubPendingReclick = null;"
                    " setTimeout(() => { const el = document.querySelector(sel); if (el) el.click(); }, 180);"
                    "})()"
                )
        except Exception:
            pass
        if not is_mini:
            self._hide_tip()

    def _set_sidebar_toggle(self, visible: bool, expanded: bool) -> None:
        """Atualiza a seta da linha 'Música' e a lingueta central ⌃ da barra minimizada."""
        with self._lock:
            shell = self._parent_win
        if shell is None:
            return
        vis_js = "true" if visible else "false"
        exp_js = "true" if expanded else "false"
        show_mini_handle = "true" if (visible and not expanded) else "false"
        try:
            shell.evaluate_js(
                "(() => {"
                " const b = document.getElementById('btn-nav-music-toggle');"
                " if (b) {"
                f"   if ({vis_js}) b.removeAttribute('hidden'); else b.setAttribute('hidden', '');"
                f"   b.dataset.expanded = '{exp_js}';"
                f"   b.setAttribute('aria-label', {exp_js} ? 'Minimizar player' : 'Expandir player');"
                f"   b.title = {exp_js} ? 'Minimizar player' : 'Expandir player';"
                " }"
                " const mh = document.getElementById('vh-dock-handle-mini');"
                f" if (mh) {{ if ({show_mini_handle}) mh.removeAttribute('hidden'); else mh.setAttribute('hidden', ''); }}"
                " const old = document.getElementById('vh-dock-toggle');"
                " if (old) old.setAttribute('hidden', '');"
                "})()"
            )
        except Exception:
            pass

    def _hide_tip(self) -> None:
        self._last_amz_hover = None
        with self._lock:
            shell = self._parent_win
        if shell is None:
            return
        try:
            shell.evaluate_js(
                "(() => {"
                " const t = document.getElementById('vh-dock-tip'); if (t) t.dataset.show = 'false';"
                " const l = document.getElementById('vh-amz-time-left'); if (l) l.dataset.show = 'false';"
                " const r = document.getElementById('vh-amz-time-right'); if (r) r.dataset.show = 'false';"
                "})()"
            )
        except Exception:
            pass

    def _set_amz_time_hover(self, visible: bool) -> None:
        with self._lock:
            shell = self._parent_win
            pid = self._provider_id
        if shell is None or pid != "amazon":
            return
        if getattr(self, "_last_amz_hover", None) == visible:
            return
        self._last_amz_hover = visible
        val = "true" if visible else "false"
        try:
            shell.evaluate_js(
                "(() => {"
                f" const l = document.getElementById('vh-amz-time-left'); if (l) l.dataset.show = '{val}';"
                f" const r = document.getElementById('vh-amz-time-right'); if (r) r.dataset.show = '{val}';"
                "})()"
            )
        except Exception:
            pass

    def _loop(self) -> None:
        last_poll = 0.0
        while not self._stop.is_set():
            with self._lock:
                child_win = self._child_win
                child_title = self._child_title
                parent_title = self._parent_title
                attached = self._attached
                loaded = self._child_loaded
                expanded = self._expanded
            if child_win is None:
                break

            if not attached:
                p = self._user32.FindWindowW(None, parent_title)
                c = self._user32.FindWindowW(None, child_title)
                if p and c:
                    style = self._user32.GetWindowLongW(c, _GWL_STYLE)
                    style = (style & ~(_WS_POPUP | _WS_CAPTION | _WS_THICKFRAME | _WS_SYSMENU)) | _WS_CHILD
                    self._user32.SetWindowLongW(c, _GWL_STYLE, style)
                    self._user32.SetParent(c, p)
                    with self._lock:
                        self._parent_hwnd = p
                        self._child_hwnd = c
                        self._attached = True
                    self._sync_bounds(force=True)
                    logger.info("Janela real ancorada dentro do VHub: %s", child_title)
            else:
                self._sync_bounds(force=False)
                now = time.monotonic()
                if loaded and (now - last_poll) >= 0.14:
                    last_poll = now
                    try:
                        data = child_win.evaluate_js(
                            "(() => {"
                            " if (window.__vhubEnsureBtn) window.__vhubEnsureBtn();"
                            " const exp = Boolean(window.__vhubWantExpand); window.__vhubWantExpand = false;"
                            " const col = Boolean(window.__vhubWantCollapse); window.__vhubWantCollapse = false;"
                            " return { expand: exp, collapse: col, hover_progress: Boolean(window.__vhubHoverProgress), tip: window.__vhubHoverTip || { text: '', x: 0, visible: false } };"
                            "})()"
                        )
                    except Exception:
                        data = None
                    if isinstance(data, dict):
                        if data.get("collapse") and expanded:
                            self.set_expanded(False)
                        elif data.get("expand") and not expanded:
                            self.set_expanded(True)
                        elif not expanded:
                            tip = data.get("tip") or {}
                            self._update_tip(tip)
                            self._set_amz_time_hover(bool(data.get("hover_progress")))
            time.sleep(0.08)

    def _update_tip(self, tip: dict[str, Any]) -> None:
        with self._lock:
            shell = self._parent_win
            parent_hwnd = self._parent_hwnd
        if shell is None:
            return
        if tip.get("visible") and tip.get("text"):
            rect = wt.RECT()
            cw = 1360
            if parent_hwnd and self._user32.GetClientRect(parent_hwnd, ctypes.byref(rect)):
                dpi = self._user32.GetDpiForWindow(parent_hwnd) or 96
                cw = int(round((rect.right - rect.left) / (dpi / 96.0)))
            left_offset = _GAP if cw <= _NARROW_BREAKPOINT else _FULL_LEFT
            txt_js = json.dumps(str(tip.get("text")))
            x_px = left_offset + int(tip.get("x") or 0)
            try:
                shell.evaluate_js(
                    f"(() => {{ const t = document.getElementById('vh-dock-tip'); "
                    f"if (t) {{ t.textContent = {txt_js}; t.style.left = '{x_px}px'; t.dataset.show = 'true'; }} }})()"
                )
            except Exception:
                pass
        else:
            self._hide_tip()

    def _sync_bounds(self, force: bool = False) -> None:
        with self._lock:
            if not self._attached or not self._parent_hwnd or not self._child_hwnd:
                return
            parent_hwnd = self._parent_hwnd
            child_hwnd = self._child_hwnd
            expanded = self._expanded

        rect = wt.RECT()
        if not self._user32.GetClientRect(parent_hwnd, ctypes.byref(rect)):
            return
        cw = rect.right - rect.left
        ch = rect.bottom - rect.top
        if not force and (cw, ch, expanded) == self._last_sig:
            return
        self._last_sig = (cw, ch, expanded)

        dpi = self._user32.GetDpiForWindow(parent_hwnd) or 96
        scale = dpi / 96.0
        px = lambda v: int(round(v * scale))

        logical_w = cw / scale
        narrow = logical_w <= _NARROW_BREAKPOINT

        gap_px = px(_GAP)
        bar_h = px(_BAR_H)
        top_y = gap_px

        if expanded:
            left = gap_px if narrow else px(_FULL_LEFT)
            right_margin = gap_px
        else:
            left = gap_px if narrow else px(_FULL_LEFT)
            right_margin = gap_px if narrow else px(_FULL_RIGHT)

        win_w = max(px(480), cw - left - right_margin)
        win_h = max(px(300), ch - top_y - gap_px)

        self._user32.SetWindowPos(
            child_hwnd,
            None,
            left,
            top_y,
            win_w,
            win_h,
            _SWP_NOZORDER | _SWP_FRAMECHANGED | _SWP_SHOWWINDOW | _SWP_NOACTIVATE,
        )

        rad = px(_RADIUS * 2)
        if expanded:
            rgn = self._gdi32.CreateRoundRectRgn(0, 0, win_w + 1, win_h + 1, rad, rad)
        else:
            # No YouTube Music, reserva +8px acima da barra para a bolinha vermelha inteira sair para fora
            # exatamente como no site original (Foto 1), sem cortar nenhum pixel.
            # No Deezer, reserva +44px quando o popup de volume está visível acima da barra.
            with self._lock:
                pid = self._provider_id
            if pid == "youtube":
                extra_top = px(8)
            elif pid == "amazon":
                extra_top = px(8)
            else:
                extra_top = 0
            rgn = self._gdi32.CreateRoundRectRgn(0, win_h - bar_h - extra_top, win_w + 1, win_h + 1, rad, rad)
        self._user32.SetWindowRgn(child_hwnd, rgn, True)
