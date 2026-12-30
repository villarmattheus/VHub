"""Módulo isolado de Limpeza Inteligente do VHub."""

from modules.cleaner.advanced_scan import (
    find_duplicate_files,
    find_large_files,
    get_browser_cache_paths,
    get_windows_update_cache_target,
)
from modules.cleaner.cleaner import clean_targets, scan_cleanup_targets

__all__ = [
    "scan_cleanup_targets",
    "clean_targets",
    "get_browser_cache_paths",
    "get_windows_update_cache_target",
    "find_large_files",
    "find_duplicate_files",
]
