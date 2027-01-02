"""Biblioteca Musical Local do VHub Music Center (Etapa 2).

Usa apenas stdlib Python 3.12 + servidor loopback seguro (127.0.0.1 + token)
com suporte a HTTP Range para seek real em MP3/FLAC/WAV/AAC/M4A/OGG/Opus.
Nunca altera ou apaga arquivos originais do usuário sem autorização explícita.
"""

from __future__ import annotations

import hashlib
import http.server
import json
import logging
import mimetypes
import os
import re
import secrets
import threading
import time
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from core.paths import get_app_data_dir

logger = logging.getLogger("vhub.music.local")

SUPPORTED_EXTS = {".mp3", ".flac", ".wav", ".aac", ".m4a", ".alac", ".ogg", ".opus"}

_MIME_MAP = {
    ".mp3": "audio/mpeg",
    ".flac": "audio/flac",
    ".wav": "audio/wav",
    ".aac": "audio/aac",
    ".m4a": "audio/mp4",
    ".alac": "audio/mp4",
    ".ogg": "audio/ogg",
    ".opus": "audio/opus",
}


def _clean_title_artist(path: Path) -> tuple[str, str]:
    stem = path.stem.strip()
    stem = re.sub(r"^\d{1,3}[\s._-]+", "", stem).strip() or path.stem.strip()
    if " - " in stem:
        left, right = stem.split(" - ", 1)
        return right.strip(), left.strip()
    return stem, ""


def _fast_hash(path: Path) -> str:
    h = hashlib.sha256()
    size = path.stat().st_size
    h.update(str(size).encode("ascii"))
    with path.open("rb") as f:
        h.update(f.read(512 * 1024))
    return h.hexdigest()[:20]


class _LocalMediaServer:
    """Servidor HTTP local restrito a 127.0.0.1 + token, apenas leitura de faixas indexadas."""

    def __init__(self, get_path_fn: Any) -> None:
        self._get_path = get_path_fn
        self._token = secrets.token_urlsafe(16)
        self._server: http.server.ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None
        self.port = 0

    def start(self) -> None:
        if self._server is not None:
            return
        get_path_fn = self._get_path
        expected_token = self._token

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: Any) -> None:
                return

            def do_GET(self) -> None:
                parsed = urlparse(self.path)
                if parsed.path != "/track":
                    self.send_error(404)
                    return
                qs = parse_qs(parsed.query)
                if (qs.get("token") or [""])[0] != expected_token:
                    self.send_error(403)
                    return
                track_id = (qs.get("id") or [""])[0]
                file_path = get_path_fn(track_id)
                if not file_path or not file_path.is_file():
                    self.send_error(404)
                    return

                ext = file_path.suffix.lower()
                mime = _MIME_MAP.get(ext) or mimetypes.guess_type(str(file_path))[0] or "application/octet-stream"
                size = file_path.stat().st_size
                range_hdr = self.headers.get("Range")

                start = 0
                end = max(0, size - 1)
                status = 200
                if range_hdr and range_hdr.startswith("bytes=") and size > 0:
                    m = re.match(r"bytes=(\d*)-(\d*)", range_hdr)
                    if m:
                        s_raw, e_raw = m.groups()
                        if s_raw:
                            start = int(s_raw)
                        if e_raw:
                            end = int(e_raw)
                        if start >= size:
                            self.send_response(416)
                            self.send_header("Content-Range", f"bytes */{size}")
                            self.end_headers()
                            return
                        end = min(end, size - 1)
                        status = 206

                length = max(0, end - start + 1) if size > 0 else 0
                try:
                    self.send_response(status)
                    self.send_header("Content-Type", mime)
                    self.send_header("Accept-Ranges", "bytes")
                    self.send_header("Content-Length", str(length))
                    self.send_header("Cache-Control", "no-store")
                    if status == 206:
                        self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
                    self.end_headers()
                    with file_path.open("rb") as f:
                        f.seek(start)
                        remaining = length
                        while remaining > 0:
                            chunk = f.read(min(65536, remaining))
                            if not chunk:
                                break
                            self.wfile.write(chunk)
                            remaining -= len(chunk)
                except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                    return

        self._server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self._server.daemon_threads = True
        self.port = int(self._server.server_address[1])
        self._thread = threading.Thread(target=self._server.serve_forever, name="vhub-local-audio", daemon=True)
        self._thread.start()
        logger.info("Servidor loopback de áudio local iniciado em 127.0.0.1:%d", self.port)

    def stream_url(self, track_id: str) -> str:
        self.start()
        return f"http://127.0.0.1:{self.port}/track?id={track_id}&token={self._token}"

    def stop(self) -> None:
        srv = self._server
        self._server = None
        if srv is not None:
            try:
                srv.shutdown()
                srv.server_close()
            except Exception:
                pass


class LocalLibraryManager:
    """Indexa pastas locais, gerencia playlists (incl. M3U) e analisa problemas."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        base = get_app_data_dir()
        self._cfg_path = base / "music_library_config.json"
        self._idx_path = base / "music_library.json"
        self._pl_path = base / "music_playlists.json"
        self._folders: list[str] = []
        self._tracks: list[dict[str, Any]] = []
        self._favorites: set[str] = set()
        self._playlists: list[dict[str, Any]] = []
        self._id_to_path: dict[str, Path] = {}
        self._server = _LocalMediaServer(self._resolve_track_path)
        self._load()

    def _resolve_track_path(self, track_id: str) -> Path | None:
        with self._lock:
            return self._id_to_path.get(track_id)

    def _load(self) -> None:
        try:
            if self._cfg_path.exists():
                cfg = json.loads(self._cfg_path.read_text(encoding="utf-8"))
                if isinstance(cfg, dict):
                    self._folders = [str(p) for p in cfg.get("folders", []) if p]
                    self._favorites = {str(x) for x in cfg.get("favorites", []) if x}
        except Exception as exc:
            logger.debug("Falha ao carregar config biblioteca local: %s", exc)
        try:
            if self._idx_path.exists():
                raw = json.loads(self._idx_path.read_text(encoding="utf-8"))
                if isinstance(raw, list):
                    self._tracks = [t for t in raw if isinstance(t, dict) and t.get("id") and t.get("path")]
                    self._id_to_path = {str(t["id"]): Path(str(t["path"])) for t in self._tracks}
        except Exception as exc:
            logger.debug("Falha ao carregar índice biblioteca local: %s", exc)
        try:
            if self._pl_path.exists():
                raw = json.loads(self._pl_path.read_text(encoding="utf-8"))
                if isinstance(raw, list):
                    self._playlists = [p for p in raw if isinstance(p, dict) and p.get("id")]
        except Exception as exc:
            logger.debug("Falha ao carregar playlists locais: %s", exc)

    def _save_json(self, path: Path, payload: Any) -> None:
        try:
            tmp = path.with_suffix(".tmp")
            tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
            tmp.replace(path)
        except Exception as exc:
            logger.debug("Falha ao salvar %s: %s", path, exc)

    def _save_cfg(self) -> None:
        with self._lock:
            self._save_json(self._cfg_path, {"folders": self._folders, "favorites": sorted(self._favorites)})

    def get_state(self, query: str = "", filter_mode: str = "all") -> dict[str, Any]:
        q = (query or "").strip().lower()
        with self._lock:
            hash_counts: dict[str, int] = {}
            for t in self._tracks:
                hv = str(t.get("hash") or "")
                if hv:
                    hash_counts[hv] = hash_counts.get(hv, 0) + 1

            tracks_out: list[dict[str, Any]] = []
            for t in self._tracks:
                tid = str(t["id"])
                is_fav = tid in self._favorites
                is_dup = hash_counts.get(str(t.get("hash") or ""), 0) > 1
                if filter_mode == "favorites" and not is_fav:
                    continue
                if filter_mode == "duplicates" and not is_dup:
                    continue
                if q:
                    blob = f"{t.get('title','')} {t.get('artist','')} {t.get('album','')} {t.get('filename','')}".lower()
                    if q not in blob:
                        continue
                tracks_out.append({
                    **t,
                    "is_favorite": is_fav,
                    "is_duplicate": is_dup,
                })

            return {
                "ok": True,
                "folders": list(self._folders),
                "total_tracks": len(self._tracks),
                "tracks": tracks_out[:500],
                "playlists": list(self._playlists),
                "supported_formats": sorted(SUPPORTED_EXTS),
            }

    def add_folder(self, folder_path: str) -> dict[str, Any]:
        raw = (folder_path or "").strip()
        if not raw:
            return {"ok": False, "error": "Caminho de pasta inválido."}
        p = Path(raw).expanduser()
        if not p.exists() or not p.is_dir():
            return {"ok": False, "error": "A pasta informada não existe."}
        norm = str(p.resolve())
        with self._lock:
            if norm not in self._folders:
                self._folders.append(norm)
        self._save_cfg()
        return self.scan_folders()

    def remove_folder(self, folder_path: str) -> dict[str, Any]:
        norm = (folder_path or "").strip()
        with self._lock:
            self._folders = [f for f in self._folders if f != norm]
        self._save_cfg()
        return self.scan_folders()

    def scan_folders(self) -> dict[str, Any]:
        with self._lock:
            folders = list(self._folders)
        found: list[dict[str, Any]] = []
        id_map: dict[str, Path] = {}
        seen_paths: set[str] = set()

        for folder_str in folders:
            root = Path(folder_str)
            if not root.is_dir():
                continue
            for dirpath, _dirnames, filenames in os.walk(root):
                dp = Path(dirpath)
                for fname in filenames:
                    fp = dp / fname
                    ext = fp.suffix.lower()
                    if ext not in SUPPORTED_EXTS:
                        continue
                    try:
                        resolved = str(fp.resolve())
                        if resolved in seen_paths:
                            continue
                        seen_paths.add(resolved)
                        stat = fp.stat()
                        tid = hashlib.sha1(resolved.encode("utf-8", errors="ignore")).hexdigest()[:16]
                        title, artist = _clean_title_artist(fp)
                        album = dp.name if dp != root else ""
                        fhash = _fast_hash(fp)
                        found.append({
                            "id": tid,
                            "title": title,
                            "artist": artist,
                            "album": album,
                            "folder": folder_str,
                            "filename": fp.name,
                            "ext": ext,
                            "size_bytes": int(stat.st_size),
                            "hash": fhash,
                            "path": resolved,
                        })
                        id_map[tid] = Path(resolved)
                    except Exception:
                        continue

        found.sort(key=lambda x: (str(x.get("artist") or "zzz").lower(), str(x.get("title") or "").lower()))
        with self._lock:
            self._tracks = found
            self._id_to_path = id_map
            self._save_json(self._idx_path, self._tracks)
        res = self.get_state()
        res["scanned_count"] = len(found)
        return res

    def get_stream_url(self, track_id: str) -> dict[str, Any]:
        with self._lock:
            track = next((t for t in self._tracks if t["id"] == track_id), None)
            fp = self._id_to_path.get(track_id)
        if not track or not fp or not fp.is_file():
            return {"ok": False, "error": "Arquivo não encontrado. Reescanear biblioteca pode resolver."}
        return {"ok": True, "url": self._server.stream_url(track_id), "track": track}

    def toggle_favorite(self, track_id: str) -> dict[str, Any]:
        with self._lock:
            if track_id in self._favorites:
                self._favorites.remove(track_id)
                is_fav = False
            else:
                self._favorites.add(track_id)
                is_fav = True
        self._save_cfg()
        return {"ok": True, "is_favorite": is_fav}

    def analyze_library(self) -> dict[str, Any]:
        """Organizar minha biblioteca — somente leitura/diagnóstico, nunca altera arquivos."""
        with self._lock:
            tracks = list(self._tracks)
        by_hash: dict[str, list[dict[str, Any]]] = {}
        missing_artist: list[str] = []
        missing_album: list[str] = []
        inconsistent_names: list[str] = []

        for t in tracks:
            hv = str(t.get("hash") or "")
            if hv:
                by_hash.setdefault(hv, []).append(t)
            if not (t.get("artist") or "").strip():
                missing_artist.append(str(t.get("filename") or ""))
            if not (t.get("album") or "").strip():
                missing_album.append(str(t.get("filename") or ""))
            fn = str(t.get("filename") or "")
            if "_" in fn or "  " in fn or re.search(r"^(track|audio|faixa)\s*\d+", fn, re.I):
                inconsistent_names.append(fn)

        dup_groups = [
            [{"id": x["id"], "filename": x["filename"], "path": x["path"]} for x in grp]
            for grp in by_hash.values()
            if len(grp) > 1
        ]
        return {
            "ok": True,
            "total_tracks": len(tracks),
            "duplicate_groups": dup_groups,
            "duplicate_files_count": sum(len(g) - 1 for g in dup_groups),
            "missing_artist_count": len(missing_artist),
            "missing_artist_sample": missing_artist[:15],
            "missing_album_count": len(missing_album),
            "missing_album_sample": missing_album[:15],
            "inconsistent_names_count": len(inconsistent_names),
            "inconsistent_names_sample": inconsistent_names[:15],
            "note": "Diagnóstico somente leitura. Nenhum arquivo original foi alterado ou removido.",
        }

    def create_playlist(self, name: str, track_ids: list[str] | None = None) -> dict[str, Any]:
        clean = (name or "").strip()[:80]
        if not clean:
            return {"ok": False, "error": "Informe um nome para a playlist."}
        pid = secrets.token_hex(6)
        pl = {
            "id": pid,
            "name": clean,
            "track_ids": [str(x) for x in (track_ids or []) if x],
            "created_at": int(time.time()),
        }
        with self._lock:
            self._playlists.insert(0, pl)
            self._save_json(self._pl_path, self._playlists)
        return {"ok": True, "playlist": pl, "playlists": list(self._playlists)}

    def add_to_playlist(self, playlist_id: str, track_id: str) -> dict[str, Any]:
        with self._lock:
            pl = next((p for p in self._playlists if p["id"] == playlist_id), None)
            if not pl:
                return {"ok": False, "error": "Playlist não encontrada."}
            if track_id not in pl["track_ids"]:
                pl["track_ids"].append(track_id)
                self._save_json(self._pl_path, self._playlists)
        return {"ok": True, "playlists": list(self._playlists)}

    def delete_playlist(self, playlist_id: str) -> dict[str, Any]:
        with self._lock:
            self._playlists = [p for p in self._playlists if p["id"] != playlist_id]
            self._save_json(self._pl_path, self._playlists)
        return {"ok": True, "playlists": list(self._playlists)}

    def export_m3u(self, playlist_id: str, target_path: str) -> dict[str, Any]:
        with self._lock:
            pl = next((p for p in self._playlists if p["id"] == playlist_id), None)
            tmap = {str(t["id"]): t for t in self._tracks}
        if not pl:
            return {"ok": False, "error": "Playlist não encontrada."}
        lines = ["#EXTM3U"]
        for tid in pl.get("track_ids", []):
            tr = tmap.get(str(tid))
            if not tr:
                continue
            label = f"{tr.get('artist','') + ' - ' if tr.get('artist') else ''}{tr.get('title','')}"
            lines.append(f"#EXTINF:-1,{label}")
            lines.append(str(tr.get("path") or ""))
        try:
            out = Path(target_path)
            out.write_text("\n".join(lines) + "\n", encoding="utf-8")
            return {"ok": True, "path": str(out), "count": len(pl.get("track_ids", []))}
        except Exception as exc:
            return {"ok": False, "error": f"Falha ao salvar M3U: {exc}"}

    def shutdown(self) -> None:
        self._server.stop()
