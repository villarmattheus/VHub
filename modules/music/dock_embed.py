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

# SVG oficial capturado do Spotify ("Expandir a tela Tocando agora")
_SPOTIFY_EXPAND_SVG = (
    '<svg viewBox="0 0 16 16" width="14" height="14" fill="currentColor" aria-hidden="true">'
    '<path d="M6.53 9.47a.75.75 0 0 1 0 1.06l-2.72 2.72h1.018a.75.75 0 0 1 0 1.5H1.25v-3.579'
    'a.75.75 0 0 1 1.5 0v1.018l2.72-2.72a.75.75 0 0 1 1.06 0zm2.94-2.94a.75.75 0 0 1 0-1.06'
    'l2.72-2.72h-1.018a.75.75 0 1 1 0-1.5h3.578v3.579a.75.75 0 0 1-1.5 0V3.81l-2.72 2.72'
    'a.75.75 0 0 1-1.06 0"/></svg>'
)

_JS_SPOTIFY_DOCK = r"""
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
      /* Botão oficial de expandir/minimizar integrado DENTRO da barra do Spotify, logo à esquerda do microfone (Letra) */
      #vhub-sp-min-btn {
        width: 32px;
        height: 32px;
        min-width: 32px;
        padding: 0;
        border: 0;
        border-radius: 999px;
        background: transparent;
        color: rgba(255, 255, 255, 0.7);
        display: inline-flex;
        align-items: center;
        justify-content: center;
        cursor: pointer;
        flex-shrink: 0;
        transition: color 0.14s ease, transform 0.12s ease;
      }
      #vhub-sp-min-btn:hover {
        color: #ffffff;
        transform: scale(1.04);
      }
      #vhub-sp-min-btn svg {
        width: 16px;
        height: 16px;
        display: block;
      }
      #vhub-sp-min-btn[data-expanded="true"] {
        color: #1db954;
      }
      #vhub-sp-min-btn[data-expanded="true"]:hover {
        color: #1ed760;
      }
    `;
    (document.head || document.documentElement).appendChild(st);
  }

  const ensureDockBtn = () => {
    const lyricsBtn = document.querySelector('[data-testid="lyrics-button"]');
    if (!lyricsBtn || !lyricsBtn.parentElement) return false;
    let btn = document.getElementById('vhub-sp-min-btn');
    if (!btn) {
      btn = document.createElement('button');
      btn.id = 'vhub-sp-min-btn';
      btn.type = 'button';
      btn.title = 'Expandir Spotify';
      btn.setAttribute('aria-label', 'Expandir Spotify');
      btn.innerHTML = __EXPAND_SVG__;
      btn.addEventListener('click', (e) => {
        e.preventDefault();
        e.stopPropagation();
        window.__vhubWantToggle = true;
      });
    }
    btn.dataset.expanded = document.documentElement.classList.contains('vhub-mini') ? 'false' : 'true';
    btn.setAttribute('aria-label', btn.dataset.expanded === 'true' ? 'Minimizar Spotify' : 'Expandir Spotify');
    if (btn.parentElement !== lyricsBtn.parentElement || btn.nextElementSibling !== lyricsBtn) {
      lyricsBtn.parentElement.insertBefore(btn, lyricsBtn);
    }
    return true;
  };
  ensureDockBtn();

  if (window.__vhubDockBound) return true;
  window.__vhubDockBound = true;
  window.__vhubEnsureBtn = ensureDockBtn;
  window.__vhubWantExpand = false;
  window.__vhubWantCollapse = false;
  window.__vhubWantToggle = false;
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
    if (!btn || btn.id === 'vhub-sp-min-btn') return;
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
""".replace("__EXPAND_SVG__", json.dumps(_SPOTIFY_EXPAND_SVG))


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

    def attach(self, provider_id: str, child_win: Any, child_title: str) -> None:
        with self._lock:
            self._stop.clear()
            self._provider_id = provider_id
            self._child_win = child_win
            self._child_title = child_title
            self._child_loaded = False
            self._attached = False
            self._expanded = False
            self._last_sig = (0, 0, False)
            if self._thread is None or not self._thread.is_alive():
                self._thread = threading.Thread(
                    target=self._loop, name="vhub-dock-embed", daemon=True
                )
                self._thread.start()
        self._set_shell_toggle(visible=True, expanded=False)

    def mark_loaded(self) -> None:
        with self._lock:
            self._child_loaded = True
            win = self._child_win
            is_mini = not self._expanded
        if win is not None:
            try:
                win.evaluate_js(_JS_SPOTIFY_DOCK)
                op = "add" if is_mini else "remove"
                win.evaluate_js(f"document.documentElement.classList.{op}('vhub-mini');")
            except Exception:
                pass

    def toggle_expand(self) -> dict[str, bool]:
        with self._lock:
            if self._child_win is None:
                return {"expanded": False}
            self._expanded = not self._expanded
            exp = self._expanded
        self._sync_bounds(force=True)
        self._apply_mini_state(not exp)
        self._set_shell_toggle(visible=True, expanded=exp)
        return {"expanded": exp}

    def set_expanded(self, expanded: bool) -> None:
        with self._lock:
            if self._child_win is None or self._expanded == expanded:
                return
            self._expanded = expanded
        self._sync_bounds(force=True)
        self._apply_mini_state(not expanded)
        self._set_shell_toggle(visible=True, expanded=expanded)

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
        self._set_shell_toggle(visible=False, expanded=False)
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
        except Exception:
            pass
        if not is_mini:
            self._hide_tip()

    def _set_shell_toggle(self, visible: bool, expanded: bool) -> None:
        # O botão agora vive integrado dentro da barra do Spotify (à esquerda do microfone/Letra).
        # Mantemos o botão externo do VHub sempre oculto.
        with self._lock:
            shell = self._parent_win
        if shell is None:
            return
        try:
            shell.evaluate_js(
                "(() => { const b = document.getElementById('vh-dock-toggle'); if (b) b.setAttribute('hidden', ''); })()"
            )
        except Exception:
            pass

    def _hide_tip(self) -> None:
        with self._lock:
            shell = self._parent_win
        if shell is None:
            return
        try:
            shell.evaluate_js(
                "(() => { const t = document.getElementById('vh-dock-tip'); if (t) t.dataset.show = 'false'; })()"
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
                if loaded and (now - last_poll) >= 0.12:
                    last_poll = now
                    try:
                        data = child_win.evaluate_js(
                            "(() => {"
                            " if (window.__vhubEnsureBtn) window.__vhubEnsureBtn();"
                            " const tog = Boolean(window.__vhubWantToggle); window.__vhubWantToggle = false;"
                            " const exp = Boolean(window.__vhubWantExpand); window.__vhubWantExpand = false;"
                            " const col = Boolean(window.__vhubWantCollapse); window.__vhubWantCollapse = false;"
                            " return { toggle: tog, expand: exp, collapse: col, tip: window.__vhubHoverTip || { text: '', x: 0, visible: false } };"
                            "})()"
                        )
                    except Exception:
                        data = None
                    if isinstance(data, dict):
                        if data.get("toggle"):
                            self.toggle_expand()
                        elif data.get("collapse") and expanded:
                            self.set_expanded(False)
                        elif data.get("expand") and not expanded:
                            self.set_expanded(True)
                        elif not expanded:
                            tip = data.get("tip") or {}
                            self._update_tip(tip)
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
            # Alternativa 1: ocupa toda a área principal (zero card cortado pela metade!)
            left = gap_px if narrow else px(_FULL_LEFT)
            right_margin = gap_px
        else:
            # Minimizado: exatamente na largura do mini player (entre Clima e Jogos ao Vivo)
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

        # Compensa +1px do CreateRoundRectRgn no Win32 (mesma altura 84px e 20px da base de Clima/Jogos)
        rad = px(_RADIUS * 2)
        if expanded:
            rgn = self._gdi32.CreateRoundRectRgn(0, 0, win_w + 1, win_h + 1, rad, rad)
        else:
            rgn = self._gdi32.CreateRoundRectRgn(0, win_h - bar_h, win_w + 1, win_h + 1, rad, rad)
        self._user32.SetWindowRgn(child_hwnd, rgn, True)
