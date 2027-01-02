"""Protótipo ISOLADO: Spotify Web Player real ancorado dentro do espaço do mini player.

NÃO altera main.py nem nenhum módulo existente.
Executar com:
    .venv\\Scripts\\python.exe test_spotify_dock.py
"""

from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import threading
import time
import webview

from core.paths import get_webview_profile_dir

# Constantes Win32
GWL_STYLE = -16
WS_CHILD = 0x40000000
WS_POPUP = 0x80000000
WS_CAPTION = 0x00C00000
WS_THICKFRAME = 0x00040000
WS_SYSMENU = 0x00080000
SWP_NOZORDER = 0x0004
SWP_FRAMECHANGED = 0x0020
SWP_SHOWWINDOW = 0x0040
SWP_NOACTIVATE = 0x0010

user32 = ctypes.WinDLL("user32", use_last_error=True)
gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)

user32.FindWindowW.argtypes = [wt.LPCWSTR, wt.LPCWSTR]
user32.FindWindowW.restype = wt.HWND
user32.SetParent.argtypes = [wt.HWND, wt.HWND]
user32.SetParent.restype = wt.HWND
user32.GetWindowLongW.argtypes = [wt.HWND, ctypes.c_int]
user32.GetWindowLongW.restype = ctypes.c_long
user32.SetWindowLongW.argtypes = [wt.HWND, ctypes.c_int, ctypes.c_long]
user32.SetWindowLongW.restype = ctypes.c_long
user32.GetClientRect.argtypes = [wt.HWND, ctypes.POINTER(wt.RECT)]
user32.GetClientRect.restype = wt.BOOL
user32.SetWindowPos.argtypes = [wt.HWND, wt.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wt.UINT]
user32.SetWindowPos.restype = wt.BOOL
user32.SetWindowRgn.argtypes = [wt.HWND, wt.HRGN, wt.BOOL]
user32.SetWindowRgn.restype = ctypes.c_int
user32.GetDpiForWindow.argtypes = [wt.HWND]
user32.GetDpiForWindow.restype = wt.UINT
gdi32.CreateRoundRectRgn.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int]
gdi32.CreateRoundRectRgn.restype = wt.HRGN

# Dimensões lógicas (px CSS @ 96 DPI) iguais à grade do VHub
GAP = 20
SIDE_W = 210
BAR_H = 84
FULL_LEFT = GAP + SIDE_W + GAP   # 250px
FULL_RIGHT = GAP + SIDE_W + GAP  # 250px
RADIUS = 6

SHELL_HTML = """<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="UTF-8">
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  html, body {
    width: 100%; height: 100%;
    background: #0b0f14; color: #f1f5f9;
    font-family: "Segoe UI", system-ui, sans-serif;
    overflow: hidden;
  }
  .sidebar {
    position: fixed; left: 20px; top: 20px; bottom: 124px; width: 210px;
    background: #121821; border: 1px solid rgba(255,255,255,0.09); border-radius: 6px;
    padding: 18px 14px; display: flex; flex-direction: column; gap: 10px;
  }
  .brand { font-size: 16px; font-weight: 700; margin-bottom: 10px; display: flex; align-items: center; gap: 10px; }
  .mark { width: 28px; height: 28px; border-radius: 6px; background: #38bdf8; color: #05131c; display: inline-flex; align-items: center; justify-content: center; font-weight: 800; }
  .nav-item { padding: 9px 12px; border-radius: 6px; color: #94a3b8; font-size: 13px; }
  .nav-item.active { background: rgba(255,255,255,0.08); color: #f8fafc; }
  .main {
    position: fixed; left: 250px; right: 20px; top: 20px; bottom: 124px;
    display: flex; flex-direction: column; gap: 18px;
  }
  .header { display: flex; justify-content: space-between; align-items: center; }
  .header h1 { font-size: 22px; font-weight: 700; }
  .badge { font-size: 12px; color: #1db954; border: 1px solid rgba(29,185,84,0.45); padding: 4px 10px; border-radius: 6px; }
  .grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 20px; }
  .card {
    background: #131a24; border: 1px solid rgba(255,255,255,0.09); border-radius: 6px;
    padding: 18px; min-height: 150px; display: flex; flex-direction: column; justify-content: space-between;
  }
  .card .lbl { font-size: 12px; color: #94a3b8; text-transform: uppercase; }
  .card .val { font-size: 32px; font-weight: 700; }
  .card .sub { font-size: 13px; color: #94a3b8; }
  .note {
    background: #131a24; border: 1px solid rgba(255,255,255,0.09); border-radius: 6px;
    padding: 16px; font-size: 13px; color: #cbd5e1; line-height: 1.5;
  }
  .weather {
    position: fixed; left: 20px; bottom: 20px; width: 210px; height: 84px;
    background: #151b26; border: 1px solid rgba(255,255,255,0.09); border-radius: 6px;
    padding: 0 16px; display: flex; flex-direction: column; justify-content: center;
  }
  .weather .temp { font-size: 24px; font-weight: 700; color: #38bdf8; }
  .weather .city { font-size: 12.5px; color: #93a1b7; }
  .sports {
    position: fixed; right: 20px; bottom: 20px; width: 210px; height: 84px;
    background: #151b26; border: 1px solid rgba(255,255,255,0.09); border-radius: 6px;
    padding: 0 16px; display: flex; flex-direction: column; justify-content: center;
  }
  .sports .title { font-size: 16px; font-weight: 700; }
  .sports .sub { font-size: 12px; color: #93a1b7; }

  /* Setinha minimalista (sem texto) — fora da área dos tooltips centrais */
  .dock-toggle {
    position: fixed;
    right: 262px;
    bottom: 108px;
    width: 30px;
    height: 18px;
    padding: 0;
    border-radius: 999px;
    border: 1px solid rgba(255,255,255,0.16);
    background: #121821;
    color: #94a3b8;
    font-size: 12px;
    line-height: 1;
    cursor: pointer;
    z-index: 990;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    transition: color 0.14s ease, border-color 0.14s ease, background 0.14s ease;
  }
  .dock-toggle:hover {
    color: #ffffff;
    border-color: #1db954;
    background: #18222e;
  }
  .dock-toggle[data-expanded="true"] {
    bottom: auto;
    top: 26px;
    color: #1db954;
    border-color: rgba(29,185,84,0.55);
  }

  /* Opção B: Tooltip inteiro desenhado na janela do VHub (sempre acima de tudo, nunca corta!) */
  .dock-tip {
    position: fixed;
    bottom: 112px;
    transform: translateX(-50%);
    padding: 5px 10px;
    border-radius: 6px;
    background: #282828;
    color: #ffffff;
    font-size: 12px;
    font-weight: 500;
    white-space: nowrap;
    pointer-events: none;
    box-shadow: 0 6px 18px rgba(0, 0, 0, 0.55);
    border: 1px solid rgba(255, 255, 255, 0.08);
    z-index: 9999;
    opacity: 0;
    transition: opacity 0.12s ease;
  }
  .dock-tip[data-show="true"] { opacity: 1; }
</style>
</head>
<body>
  <aside class="sidebar">
    <div class="brand"><span class="mark">V</span>VHub</div>
    <div class="nav-item active">Início</div>
    <div class="nav-item">Limpeza</div>
    <div class="nav-item">Inicialização</div>
    <div class="nav-item">Central Windows</div>
    <div class="nav-item" style="color:#1db954;">Música (Protótipo)</div>
  </aside>

  <main class="main">
    <div class="header">
      <h1>Protótipo — Spotify Real Ancorado</h1>
      <span class="badge">Janela Única Nativa</span>
    </div>
    <div class="grid">
      <div class="card"><span class="lbl">CPU</span><span class="val">18%</span><span class="sub">49°C</span></div>
      <div class="card"><span class="lbl">GPU</span><span class="val">12%</span><span class="sub">44°C</span></div>
      <div class="card"><span class="lbl">RAM</span><span class="val">38%</span><span class="sub">12.1 / 31.8 GB</span></div>
      <div class="card"><span class="lbl">SSD / Disco</span><span class="val">77%</span><span class="sub">36°C</span></div>
    </div>
    <div class="note">
      <strong>Como testar:</strong><br>
      • O Spotify real está embutido <strong>na mesma largura do mini player</strong> (entre Clima e Jogos ao Vivo).<br>
      • Clique no botão <strong>⌃ Abrir Spotify</strong> / <strong>⌄ Minimizar</strong> para subir e descer apenas na vertical.<br>
      • Minimizado, você clica <strong>direto no player oficial do Spotify</strong> (zero delay, zero pisca-pisca, 100% original).
    </div>
  </main>

  <div class="weather"><span class="temp">26°C</span><span class="city">Resende</span></div>
  <div class="sports"><span class="title">Jogos ao Vivo</span><span class="sub">Placares em breve</span></div>

  <button type="button" class="dock-toggle" id="btn-dock-toggle" data-expanded="false" title="Expandir Spotify">
    ⌃
  </button>
  <div class="dock-tip" id="vh-dock-tip" data-show="false"></div>

  <script>
    const btn = document.getElementById('btn-dock-toggle');
    btn.addEventListener('click', async () => {
      const api = window.pywebview && window.pywebview.api;
      if (!api) return;
      const res = await api.toggle_expand();
      const exp = Boolean(res && res.expanded);
      btn.dataset.expanded = exp ? 'true' : 'false';
      btn.textContent = exp ? '⌄' : '⌃';
      btn.title = exp ? 'Minimizar para só o player' : 'Expandir Spotify';
    });
  </script>
</body>
</html>
"""


_JS_INSTALL_AUTO_EXPAND = r"""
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
      /* Zera padding:8px / margin:-8px do container pai do Spotify mesmo após renderização do React */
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
      }
      /* Posição inicial matematicamente exata: (84 - 72) / 2 = 6px — nunca pula nem começa deslocado */
      [data-testid="now-playing-bar"] {
        transform: translateY(var(--vhub-mini-shift, 6px)) !important;
      }
    `;
    (document.head || document.documentElement).appendChild(st);
  }
  if (window.__vhubAutoExpandBound) return true;
  window.__vhubAutoExpandBound = true;
  window.__vhubWantExpand = false;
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
    if (!btn) return;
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


class DockController:
    def __init__(self) -> None:
        self._expanded = False
        self._parent_hwnd = 0
        self._child_hwnd = 0
        self._attached = False
        self._stop = threading.Event()
        self._last_rect: tuple[int, int, bool] = (0, 0, False)
        self._shell_win = None
        self._child_win = None
        self._child_loaded = False

    def set_windows(self, shell_win, child_win) -> None:
        self._shell_win = shell_win
        self._child_win = child_win

    def _set_mini_class(self, is_mini: bool) -> None:
        if not self._child_loaded or self._child_win is None:
            return
        try:
            op = "add" if is_mini else "remove"
            self._child_win.evaluate_js(f"document.documentElement.classList.{op}('vhub-mini');")
            if is_mini:
                self._child_win.evaluate_js(
                    "(() => { "
                    "const npb = document.querySelector('[data-testid=\"now-playing-bar\"]'); "
                    "if (!npb) return; "
                    "if (!npb.style.getPropertyValue('--vhub-mini-shift')) { "
                    "  npb.style.setProperty('--vhub-mini-shift', '6px'); "
                    "} "
                    "})()"
                )
            elif self._shell_win is not None:
                self._shell_win.evaluate_js(
                    "(() => { const t = document.getElementById('vh-dock-tip'); if (t) t.dataset.show = 'false'; })()"
                )
        except Exception:
            pass

    def mark_child_loaded(self) -> None:
        self._child_loaded = True
        if self._child_win is not None:
            try:
                self._child_win.evaluate_js(_JS_INSTALL_AUTO_EXPAND)
            except Exception:
                pass
        self._set_mini_class(not self._expanded)

    def toggle_expand(self) -> dict[str, bool]:
        self._expanded = not self._expanded
        self._sync_bounds(force=True)
        self._set_mini_class(not self._expanded)
        return {"expanded": self._expanded}

    def expand_from_player(self) -> None:
        if self._expanded:
            return
        self._expanded = True
        self._sync_bounds(force=True)
        self._set_mini_class(False)
        if self._shell_win is not None:
            try:
                self._shell_win.evaluate_js(
                    "(() => { const b = document.getElementById('btn-dock-toggle'); "
                    "if (b) { b.dataset.expanded = 'true'; b.textContent = '⌄'; b.title = 'Minimizar para só o player'; } })()"
                )
            except Exception:
                pass

    def stop(self) -> None:
        self._stop.set()

    def attach_loop(self, parent_title: str, child_title: str) -> None:
        last_poll = 0.0
        while not self._stop.is_set():
            if not self._attached:
                p = user32.FindWindowW(None, parent_title)
                c = user32.FindWindowW(None, child_title)
                if p and c:
                    self._parent_hwnd = p
                    self._child_hwnd = c
                    style = user32.GetWindowLongW(c, GWL_STYLE)
                    style = (style & ~(WS_POPUP | WS_CAPTION | WS_THICKFRAME | WS_SYSMENU)) | WS_CHILD
                    user32.SetWindowLongW(c, GWL_STYLE, style)
                    user32.SetParent(c, p)
                    self._attached = True
                    self._sync_bounds(force=True)
            else:
                self._sync_bounds(force=False)
                now = time.monotonic()
                if self._child_loaded and not self._expanded and self._child_win is not None and (now - last_poll) >= 0.12:
                    last_poll = now
                    try:
                        data = self._child_win.evaluate_js(
                            "(() => { const w = Boolean(window.__vhubWantExpand); window.__vhubWantExpand = false; "
                            "return { expand: w, tip: window.__vhubHoverTip || { text: '', x: 0, visible: false } }; })()"
                        )
                        if isinstance(data, dict):
                            if data.get("expand"):
                                self.expand_from_player()
                            elif self._shell_win is not None:
                                tip = data.get("tip") or {}
                                if tip.get("visible") and tip.get("text"):
                                    import json as _json
                                    txt_js = _json.dumps(str(tip.get("text")))
                                    x_px = FULL_LEFT + int(tip.get("x") or 0)
                                    self._shell_win.evaluate_js(
                                        f"(() => {{ const t = document.getElementById('vh-dock-tip'); "
                                        f"if (t) {{ t.textContent = {txt_js}; t.style.left = '{x_px}px'; t.dataset.show = 'true'; }} }})()"
                                    )
                                else:
                                    self._shell_win.evaluate_js(
                                        "(() => { const t = document.getElementById('vh-dock-tip'); if (t) t.dataset.show = 'false'; })()"
                                    )
                    except Exception:
                        pass
            time.sleep(0.08)

    def _sync_bounds(self, force: bool = False) -> None:
        if not self._attached or not self._parent_hwnd or not self._child_hwnd:
            return
        rect = wt.RECT()
        if not user32.GetClientRect(self._parent_hwnd, ctypes.byref(rect)):
            return
        cw = rect.right - rect.left
        ch = rect.bottom - rect.top
        if not force and (cw, ch, self._expanded) == self._last_rect:
            return
        self._last_rect = (cw, ch, self._expanded)

        dpi = user32.GetDpiForWindow(self._parent_hwnd) or 96
        scale = dpi / 96.0
        px = lambda v: int(round(v * scale))

        # Alinha o topo do Spotify expandido EXATAMENTE ao topo da barra lateral (top: 20px)
        left = px(FULL_LEFT)
        right_margin = px(FULL_RIGHT)
        gap_px = px(GAP)
        bar_h = px(BAR_H)
        top_y = gap_px
        win_w = max(px(480), cw - left - right_margin)
        win_h = max(px(300), ch - top_y - gap_px)

        user32.SetWindowPos(
            self._child_hwnd,
            None,
            left,
            top_y,
            win_w,
            win_h,
            SWP_NOZORDER | SWP_FRAMECHANGED | SWP_SHOWWINDOW | SWP_NOACTIVATE,
        )

        # CreateRoundRectRgn exclui right/bottom em 1px no Win32: compensa +1 em win_w e win_h
        # e usa exatamente o mesmo retângulo vertical de .weather / .sports (84px, 20px da base).
        rad = px(RADIUS * 2)
        if self._expanded:
            rgn = gdi32.CreateRoundRectRgn(0, 0, win_w + 1, win_h + 1, rad, rad)
        else:
            rgn = gdi32.CreateRoundRectRgn(0, win_h - bar_h, win_w + 1, win_h + 1, rad, rad)
        user32.SetWindowRgn(self._child_hwnd, rgn, True)


def main() -> None:
    ctrl = DockController()
    parent_title = "VHub — Protótipo Spotify Dock"
    child_title = "VHub — Spotify Embed Real"

    shell = webview.create_window(
        title=parent_title,
        html=SHELL_HTML,
        js_api=ctrl,
        width=1360,
        height=780,
        min_size=(1020, 620),
        background_color="#0b0f14",
    )
    spotify = webview.create_window(
        title=child_title,
        url="https://open.spotify.com",
        width=860,
        height=660,
        frameless=True,
        background_color="#000000",
    )

    def on_closed() -> None:
        ctrl.stop()
        try:
            spotify.destroy()
        except Exception:
            pass

    ctrl.set_windows(shell, spotify)
    spotify.events.loaded += ctrl.mark_child_loaded
    shell.events.closed += on_closed
    threading.Thread(
        target=ctrl.attach_loop,
        args=(parent_title, child_title),
        daemon=True,
    ).start()

    webview.start(
        private_mode=False,
        storage_path=str(get_webview_profile_dir()),
        debug=False,
    )


if __name__ == "__main__":
    main()
