"""Suporte seguro a popups OAuth legítimos (Google/Apple/Spotify/Deezer) no WebView2."""

from __future__ import annotations

import logging
import webbrowser
from urllib.parse import urlparse

logger = logging.getLogger("vhub.music.oauth")

# Apenas origens HTTPS oficiais de login/autenticação de serviços de música.
# Popups fora desta lista continuam abrindo no navegador padrão do Windows.
_ALLOWED_OAUTH_HOSTS = (
    "accounts.google.com",
    "accounts.youtube.com",
    "myaccount.google.com",
    "deezer.com",
    "www.deezer.com",
    "connect.deezer.com",
    "accounts.spotify.com",
    "appleid.apple.com",
    "login.live.com",
    "login.microsoftonline.com",
    "www.amazon.com",
    "www.amazon.com.br",
    "music.amazon.com",
    "music.amazon.com.br",
)

_INSTALLED = False


def _is_allowed_oauth_url(raw_url: str) -> bool:
    if not raw_url:
        return False
    try:
        parsed = urlparse(raw_url)
    except Exception:
        return False
    if parsed.scheme.lower() != "https":
        return False
    host = (parsed.hostname or "").lower()
    if not host:
        return False
    return any(host == allowed or host.endswith("." + allowed) for allowed in _ALLOWED_OAUTH_HOSTS)


def install_oauth_popup_support() -> None:
    """Permite que o WebView2 abra popups OAuth nativos (preservando window.opener e cookies)."""
    global _INSTALLED
    if _INSTALLED:
        return

    try:
        from webview.platforms import edgechromium
        from webview.window import Window as _Window  # noqa: F401
    except Exception as exc:
        logger.debug("WebView2 EdgeChromium indisponível para hook OAuth: %s", exc)
        return

    original = edgechromium.EdgeChrome.on_new_window_request

    def _patched_on_new_window_request(self, sender, args):  # type: ignore[no-untyped-def]
        try:
            uri = str(args.get_Uri() or "")
        except Exception:
            uri = ""

        # Não altera links abertos pelo Hub principal (index.html)
        try:
            current_url = str(self.url or "")
        except Exception:
            current_url = ""

        if _is_allowed_oauth_url(uri) and current_url.startswith("https://"):
            logger.info("Permitindo popup OAuth nativo no WebView2: %s", urlparse(uri).hostname)
            args.set_Handled(False)
            return

        if uri and uri.startswith("https://") and current_url.startswith("http"):
            # Mantém comportamento seguro original para links externos
            return original(self, sender, args)

        args.set_Handled(True)
        if uri:
            webbrowser.open(uri)

    edgechromium.EdgeChrome.on_new_window_request = _patched_on_new_window_request
    _INSTALLED = True
    logger.info("Suporte a popups OAuth nativos ativado no WebView2.")
