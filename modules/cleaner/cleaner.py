"""Limpeza inteligente e segura de arquivos temporários e Lixeira do Windows."""

from __future__ import annotations

import ctypes
import logging
import os
import shutil
import sys
from pathlib import Path
from typing import Any

from modules.cleaner.advanced_scan import (
    get_browser_cache_paths,
    get_windows_update_cache_target,
)
from core.privileges import is_admin

logger = logging.getLogger("vhub.cleaner")


class _SHQUERYRBINFO(ctypes.Structure):
    _fields_ = [
        ("cbSize", ctypes.c_ulong),
        ("i64Size", ctypes.c_longlong),
        ("i64NumItems", ctypes.c_longlong),
    ]


def _get_targets_meta() -> list[dict[str, Any]]:
    targets: list[dict[str, Any]] = []
    user_temp = os.environ.get("TEMP") or os.environ.get("TMP") or ""
    if user_temp:
        targets.append(
            {
                "id": "user_temp",
                "label": "Arquivos Temporários do Usuário",
                "path": user_temp,
                "kind": "folder",
                "requires_admin": False,
            }
        )
    win_dir = os.environ.get("WINDIR") or r"C:\Windows"
    targets.append(
        {
            "id": "windows_temp",
            "label": "Arquivos Temporários do Windows",
            "path": str(Path(win_dir) / "Temp"),
            "kind": "folder",
            "requires_admin": True,
        }
    )
    targets.append(
        {
            "id": "recycle_bin",
            "label": "Lixeira do Windows",
            "path": "Lixeira",
            "kind": "recycle_bin",
            "requires_admin": False,
        }
    )
    wu = get_windows_update_cache_target()
    targets.append(
        {
            "id": wu["id"],
            "label": wu["label"],
            "path": wu["path"],
            "kind": "folder",
            "requires_admin": True,
        }
    )
    for bcache in get_browser_cache_paths():
        targets.append(
            {
                "id": bcache["id"],
                "label": bcache["label"],
                "path": bcache["path"],
                "kind": "folder",
                "requires_admin": False,
            }
        )
    return targets


def _bytes_to_mb(size: int) -> float:
    return round(float(size) / (1024 ** 2), 2)


def _scan_folder(path_str: str) -> tuple[int, int]:
    root = Path(path_str)
    if not root.exists():
        return 0, 0
    total_size = 0
    file_count = 0
    try:
        for dirpath, _dirnames, filenames in os.walk(root, onerror=lambda _e: None):
            for fname in filenames:
                fpath = Path(dirpath) / fname
                try:
                    total_size += fpath.stat().st_size
                    file_count += 1
                except OSError:
                    continue
    except OSError:
        pass
    return total_size, file_count


def _query_recycle_bin() -> tuple[int, int]:
    if sys.platform != "win32":
        return 0, 0
    try:
        info = _SHQUERYRBINFO()
        info.cbSize = ctypes.sizeof(_SHQUERYRBINFO)
        shell32 = ctypes.WinDLL("shell32", use_last_error=True)
        res = shell32.SHQueryRecycleBinW(None, ctypes.byref(info))
        if res == 0:
            return max(0, int(info.i64Size)), max(0, int(info.i64NumItems))
    except Exception as exc:
        logger.debug("Falha ao consultar Lixeira: %s", exc)
    return 0, 0


def _empty_recycle_bin() -> bool:
    if sys.platform != "win32":
        return False
    # SHERB_NOCONFIRMATION (1) | SHERB_NOPROGRESSUI (2) | SHERB_NOSOUND (4)
    try:
        shell32 = ctypes.WinDLL("shell32", use_last_error=True)
        res = shell32.SHEmptyRecycleBinW(None, None, 0x00000007)
        # S_OK (0) ou E_UNEXPECTED quando já está vazia (-2147418113)
        return res in (0, -2147418113)
    except Exception as exc:
        logger.warning("Erro ao esvaziar Lixeira: %s", exc)
        return False


def _clean_folder(path_str: str) -> tuple[int, int, int]:
    """Remove arquivos/pastas não travados. Retorna (bytes_liberados, removidos, ignorados)."""
    root = Path(path_str)
    if not root.exists():
        return 0, 0, 0

    freed = 0
    removed = 0
    skipped = 0

    for entry in list(root.iterdir()):
        try:
            if entry.is_symlink() or entry.is_file():
                sz = 0
                try:
                    sz = entry.stat().st_size
                except OSError:
                    pass
                entry.unlink()
                freed += sz
                removed += 1
            elif entry.is_dir():
                dir_size, _ = _scan_folder(str(entry))
                shutil.rmtree(entry, ignore_errors=False)
                freed += dir_size
                removed += 1
        except OSError:
            skipped += 1
            continue
    return freed, removed, skipped


def scan_cleanup_targets() -> dict[str, Any]:
    """Analisa o espaço que pode ser liberado com segurança (somente leitura)."""
    admin = is_admin()
    items: list[dict[str, Any]] = []
    total_bytes = 0

    for target in _get_targets_meta():
        if target["kind"] == "recycle_bin":
            size_b, count = _query_recycle_bin()
        else:
            size_b, count = _scan_folder(target["path"])

        total_bytes += size_b
        items.append(
            {
                "id": target["id"],
                "label": target["label"],
                "path": target["path"],
                "kind": target["kind"],
                "file_count": count,
                "size_bytes": size_b,
                "size_mb": _bytes_to_mb(size_b),
                "requires_admin": target["requires_admin"],
                "can_clean": (not target["requires_admin"]) or admin,
            }
        )

    return {
        "is_admin": admin,
        "total_bytes": total_bytes,
        "total_mb": _bytes_to_mb(total_bytes),
        "items": items,
    }


def clean_targets(target_ids: list[str], dry_run: bool = False) -> dict[str, Any]:
    """Limpa apenas as categorias selecionadas, ignorando arquivos em uso."""
    selected = set(target_ids or [])
    if not selected:
        return {"ok": False, "error": "Nenhuma categoria selecionada."}

    admin = is_admin()
    total_freed = 0
    total_removed = 0
    total_skipped = 0
    results: list[dict[str, Any]] = []

    for target in _get_targets_meta():
        tid = target["id"]
        if tid not in selected:
            continue

        if target["requires_admin"] and not admin and not dry_run:
            results.append(
                {
                    "id": tid,
                    "ok": False,
                    "freed_mb": 0.0,
                    "error": "Requer modo Administrador.",
                }
            )
            continue

        if dry_run:
            if target["kind"] == "recycle_bin":
                size_b, count = _query_recycle_bin()
            else:
                size_b, count = _scan_folder(target["path"])
            total_freed += size_b
            total_removed += count
            results.append(
                {
                    "id": tid,
                    "ok": True,
                    "dry_run": True,
                    "freed_mb": _bytes_to_mb(size_b),
                    "removed": count,
                    "skipped": 0,
                }
            )
            continue

        if target["kind"] == "recycle_bin":
            size_b, count = _query_recycle_bin()
            ok = _empty_recycle_bin()
            if ok:
                total_freed += size_b
                total_removed += count
            results.append(
                {
                    "id": tid,
                    "ok": ok,
                    "freed_mb": _bytes_to_mb(size_b) if ok else 0.0,
                    "removed": count if ok else 0,
                    "skipped": 0,
                }
            )
        else:
            freed, removed, skipped = _clean_folder(target["path"])
            total_freed += freed
            total_removed += removed
            total_skipped += skipped
            results.append(
                {
                    "id": tid,
                    "ok": True,
                    "freed_mb": _bytes_to_mb(freed),
                    "removed": removed,
                    "skipped": skipped,
                }
            )

    return {
        "ok": True,
        "dry_run": bool(dry_run),
        "total_freed_bytes": total_freed,
        "total_freed_mb": _bytes_to_mb(total_freed),
        "removed": total_removed,
        "skipped": total_skipped,
        "results": results,
    }
