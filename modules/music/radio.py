"""VHub Radio — catálogo público Radio Browser + favoritas + estações manuais."""

from __future__ import annotations

import json
import logging
import ssl
import threading
import time
from typing import Any
from urllib.parse import quote, urlencode, urlparse
from urllib.request import Request, urlopen

from core.paths import get_app_data_dir

logger = logging.getLogger("vhub.music.radio")

_API_HOSTS = (
    "https://de1.api.radio-browser.info",
    "https://at1.api.radio-browser.info",
    "https://nl1.api.radio-browser.info",
)
_USER_AGENT = "VHub-MusicCenter/2.0"
_SSL_CTX = ssl.create_default_context()
_SSL_CTX.load_default_certs()

RADIO_GENRES: list[str] = [
    "Pop",
    "Rock",
    "Eletrônica",
    "House",
    "Techno",
    "Trance",
    "Jazz",
    "Clássica",
    "Sertanejo",
    "Funk",
    "Rap",
    "Trap",
    "MPB",
    "Lo-fi",
    "Relaxamento",
]

_GENRE_QUERY_MAP: dict[str, str] = {
    "Eletrônica": "electronic",
    "Clássica": "classical",
    "Relaxamento": "ambient",
    "Lo-fi": "lofi",
}


def _safe_url(raw: str) -> str:
    val = (raw or "").strip()
    if not val:
        return ""
    parsed = urlparse(val)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return ""
    return val


def _normalize_station(raw: dict[str, Any]) -> dict[str, Any]:
    stream_url = _safe_url(str(raw.get("url_resolved") or raw.get("url") or ""))
    uuid = str(raw.get("stationuuid") or stream_url)
    return {
        "id": uuid,
        "name": str(raw.get("name") or "Estação sem nome").strip()[:100],
        "url": stream_url,
        "country": str(raw.get("country") or "").strip()[:60],
        "state": str(raw.get("state") or "").strip()[:60],
        "language": str(raw.get("language") or "").strip()[:40],
        "tags": str(raw.get("tags") or "").strip()[:120],
        "favicon": _safe_url(str(raw.get("favicon") or "")),
        "bitrate": int(raw.get("bitrate") or 0),
        "codec": str(raw.get("codec") or "").strip()[:16],
        "votes": int(raw.get("votes") or 0),
        "custom": bool(raw.get("custom", False)),
    }


class RadioManager:
    """Gerencia busca, favoritas, histórico e validação de rádios online."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._fav_path = get_app_data_dir() / "radio_favorites.json"
        self._hist_path = get_app_data_dir() / "radio_history.json"
        self._favorites: list[dict[str, Any]] = []
        self._history: list[dict[str, Any]] = []
        self._load()

    def _load(self) -> None:
        try:
            if self._fav_path.exists():
                raw = json.loads(self._fav_path.read_text(encoding="utf-8"))
                if isinstance(raw, list):
                    self._favorites = [x for x in raw if isinstance(x, dict) and x.get("url")]
        except Exception as exc:
            logger.debug("Falha ao carregar rádios favoritas: %s", exc)
        try:
            if self._hist_path.exists():
                raw = json.loads(self._hist_path.read_text(encoding="utf-8"))
                if isinstance(raw, list):
                    self._history = [x for x in raw if isinstance(x, dict) and x.get("url")][:50]
        except Exception as exc:
            logger.debug("Falha ao carregar histórico de rádios: %s", exc)

    def _save_json(self, path: Any, data: list[dict[str, Any]]) -> None:
        try:
            tmp = path.with_suffix(".tmp")
            tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
            tmp.replace(path)
        except Exception as exc:
            logger.debug("Falha ao salvar %s: %s", path, exc)

    def _fetch_api(self, endpoint: str, params: dict[str, Any]) -> list[dict[str, Any]]:
        qs = urlencode({k: v for k, v in params.items() if v not in ("", None)})
        last_err = ""
        for host in _API_HOSTS:
            url = f"{host}{endpoint}?{qs}" if qs else f"{host}{endpoint}"
            try:
                req = Request(url, headers={"User-Agent": _USER_AGENT})
                with urlopen(req, timeout=6.0, context=_SSL_CTX) as resp:
                    payload = json.loads(resp.read().decode("utf-8", errors="replace"))
                    if isinstance(payload, list):
                        return [
                            _normalize_station(item)
                            for item in payload
                            if isinstance(item, dict) and _safe_url(str(item.get("url_resolved") or item.get("url") or ""))
                        ]
            except Exception as exc:
                last_err = str(exc)
        logger.warning("Radio Browser indisponível: %s", last_err)
        return []

    def search_stations(
        self,
        query: str = "",
        mode: str = "popular",
        genre: str = "",
        country: str = "",
        language: str = "",
        limit: int = 30,
    ) -> dict[str, Any]:
        lim = max(5, min(60, int(limit or 30)))
        if mode == "favorites":
            return {"ok": True, "stations": self.get_favorites(), "genres": RADIO_GENRES, "source": "local"}
        if mode == "history":
            with self._lock:
                return {"ok": True, "stations": list(self._history), "genres": RADIO_GENRES, "source": "local"}

        tag = _GENRE_QUERY_MAP.get(genre, genre).lower().strip()
        params: dict[str, Any] = {
            "limit": lim,
            "hidebroken": "true",
            "order": "votes",
            "reverse": "true",
        }
        q = (query or "").strip()
        c = (country or "").strip()
        lang = (language or "").strip()

        if q:
            params["name"] = q
        if tag:
            params["tag"] = tag
        if c:
            params["country"] = c
        if lang:
            params["language"] = lang

        if mode == "brazil" and not c:
            params["countrycode"] = "BR"
        elif mode == "international" and not c:
            params["order"] = "clickcount"

        stations = self._fetch_api("/json/stations/search", params)
        fav_ids = {f.get("id") for f in self.get_favorites()}
        for st in stations:
            st["is_favorite"] = st["id"] in fav_ids

        if not stations and not q and mode in ("popular", "brazil", "international"):
            return {
                "ok": False,
                "error": "Não foi possível consultar o catálogo Radio Browser no momento. Verifique sua conexão.",
                "stations": [],
                "genres": RADIO_GENRES,
            }
        return {"ok": True, "stations": stations, "genres": RADIO_GENRES, "source": "radio-browser"}

    def get_favorites(self) -> list[dict[str, Any]]:
        with self._lock:
            out = []
            for st in self._favorites:
                copy = dict(st)
                copy["is_favorite"] = True
                out.append(copy)
            return out

    def toggle_favorite(self, station: dict[str, Any]) -> dict[str, Any]:
        norm = _normalize_station(station)
        if not norm["url"]:
            return {"ok": False, "error": "URL de transmissão inválida."}
        with self._lock:
            idx = next((i for i, s in enumerate(self._favorites) if s.get("id") == norm["id"] or s.get("url") == norm["url"]), -1)
            if idx >= 0:
                self._favorites.pop(idx)
                is_fav = False
            else:
                norm["is_favorite"] = True
                self._favorites.insert(0, norm)
                is_fav = True
            self._save_json(self._fav_path, self._favorites)
        return {"ok": True, "is_favorite": is_fav, "favorites": self.get_favorites()}

    def add_custom_station(self, name: str, url: str, country: str = "", genre: str = "") -> dict[str, Any]:
        safe = _safe_url(url)
        if not safe:
            return {"ok": False, "error": "Informe uma URL válida começando com http:// ou https://."}
        clean_name = (name or "").strip()[:100]
        if not clean_name:
            clean_name = urlparse(safe).netloc or "Estação personalizada"
        station = {
            "id": f"custom:{safe}",
            "name": clean_name,
            "url": safe,
            "country": (country or "Personalizada").strip()[:60],
            "state": "",
            "language": "",
            "tags": (genre or "").strip()[:80],
            "favicon": "",
            "bitrate": 0,
            "codec": "",
            "votes": 0,
            "custom": True,
            "is_favorite": True,
        }
        with self._lock:
            exists = any(s.get("url") == safe for s in self._favorites)
            if not exists:
                self._favorites.insert(0, station)
                self._save_json(self._fav_path, self._favorites)
        return {"ok": True, "station": station, "favorites": self.get_favorites()}

    def record_play(self, station: dict[str, Any]) -> None:
        norm = _normalize_station(station)
        if not norm["url"]:
            return
        norm["played_at"] = int(time.time())
        with self._lock:
            self._history = [s for s in self._history if s.get("url") != norm["url"]]
            self._history.insert(0, norm)
            self._history = self._history[:50]
            self._save_json(self._hist_path, self._history)

    def check_stream(self, url: str) -> dict[str, Any]:
        safe = _safe_url(url)
        if not safe:
            return {"ok": False, "error": "URL inválida."}
        try:
            req = Request(safe, method="HEAD", headers={"User-Agent": _USER_AGENT})
            with urlopen(req, timeout=4.0, context=_SSL_CTX) as resp:
                return {"ok": True, "status": int(getattr(resp, "status", 200)), "content_type": str(resp.headers.get("Content-Type") or "")}
        except Exception as exc:
            # Alguns servidores Icecast/Shoutcast bloqueiam HEAD — tenta GET curto
            try:
                req = Request(safe, method="GET", headers={"User-Agent": _USER_AGENT, "Range": "bytes=0-1"})
                with urlopen(req, timeout=4.0, context=_SSL_CTX) as resp:
                    return {"ok": True, "status": int(getattr(resp, "status", 200)), "content_type": str(resp.headers.get("Content-Type") or "")}
            except Exception:
                return {"ok": False, "error": f"Transmissão indisponível no momento ({exc})."}
