"""Limpeza avançada e análise de armazenamento (somente leitura + cache seguro)."""

from __future__ import annotations

import hashlib
import logging
import os
from collections import defaultdict
from pathlib import Path
from typing import Any

logger = logging.getLogger("vhub.cleaner.advanced")


def _bytes_to_mb(value: int) -> float:
    return round(float(value) / (1024 ** 2), 2)


def get_browser_cache_paths() -> list[dict[str, str]]:
    """Retorna apenas pastas de cache temporário (nunca senhas, histórico ou favoritos)."""
    local_app = Path(os.environ.get("LOCALAPPDATA") or "")
    if not local_app.exists():
        return []
    candidates = [
        ("chrome_cache", "Cache do Google Chrome", local_app / r"Google\Chrome\User Data\Default\Cache\Cache_Data"),
        ("edge_cache", "Cache do Microsoft Edge", local_app / r"Microsoft\Edge\User Data\Default\Cache\Cache_Data"),
        ("brave_cache", "Cache do Brave", local_app / r"BraveSoftware\Brave-Browser\User Data\Default\Cache\Cache_Data"),
        ("operagx_cache", "Cache do Opera GX", local_app / r"Opera Software\Opera GX Stable\Cache\Cache_Data"),
    ]
    return [
        {"id": cid, "label": label, "path": str(path)}
        for cid, label, path in candidates
        if path.exists()
    ]


def get_windows_update_cache_target() -> dict[str, str]:
    win_dir = Path(os.environ.get("WINDIR") or r"C:\Windows")
    return {
        "id": "wu_cache",
        "label": "Cache de downloads do Windows Update",
        "path": str(win_dir / r"SoftwareDistribution\Download"),
    }


def find_large_files(
    root_folder: str | None = None,
    min_mb: float = 200.0,
    limit: int = 30,
) -> list[dict[str, Any]]:
    """Localiza arquivos grandes (somente leitura)."""
    base = Path(root_folder) if root_folder else (Path.home() / "Downloads")
    if not base.exists():
        return []

    min_bytes = int(max(1.0, float(min_mb)) * (1024 ** 2))
    found: list[dict[str, Any]] = []

    for dirpath, _dirnames, filenames in os.walk(base, onerror=lambda _e: None):
        for fname in filenames:
            fpath = Path(dirpath) / fname
            try:
                sz = fpath.stat().st_size
                if sz >= min_bytes:
                    found.append(
                        {
                            "name": fname,
                            "path": str(fpath),
                            "size_bytes": sz,
                            "size_mb": _bytes_to_mb(sz),
                        }
                    )
            except OSError:
                continue

    found.sort(key=lambda item: item["size_bytes"], reverse=True)
    return found[:limit]


def _sha256_file(path: Path, chunk_size: int = 1024 * 1024) -> str | None:
    digest = hashlib.sha256()
    try:
        with path.open("rb") as fp:
            while True:
                chunk = fp.read(chunk_size)
                if not chunk:
                    break
                digest.update(chunk)
        return digest.hexdigest()
    except OSError:
        return None


def find_duplicate_files(
    root_folder: str | None = None,
    min_mb: float = 1.0,
    limit_groups: int = 20,
) -> list[dict[str, Any]]:
    """Agrupa arquivos duplicados por tamanho e confirma com hash SHA-256 (somente leitura)."""
    base = Path(root_folder) if root_folder else (Path.home() / "Downloads")
    if not base.exists():
        return []

    min_bytes = int(max(0.1, float(min_mb)) * (1024 ** 2))
    by_size: dict[int, list[Path]] = defaultdict(list)

    for dirpath, _dirnames, filenames in os.walk(base, onerror=lambda _e: None):
        for fname in filenames:
            fpath = Path(dirpath) / fname
            try:
                sz = fpath.stat().st_size
                if sz >= min_bytes:
                    by_size[sz].append(fpath)
            except OSError:
                continue

    groups: list[dict[str, Any]] = []
    for sz, paths in by_size.items():
        if len(paths) < 2:
            continue
        by_hash: dict[str, list[str]] = defaultdict(list)
        for p in paths:
            h = _sha256_file(p)
            if h:
                by_hash[h].append(str(p))
        for h, dup_paths in by_hash.items():
            if len(dup_paths) >= 2:
                wasted = sz * (len(dup_paths) - 1)
                groups.append(
                    {
                        "sha256": h[:16],
                        "size_mb": _bytes_to_mb(sz),
                        "wasted_mb": _bytes_to_mb(wasted),
                        "files": dup_paths,
                    }
                )

    groups.sort(key=lambda g: g["wasted_mb"], reverse=True)
    return groups[:limit_groups]
