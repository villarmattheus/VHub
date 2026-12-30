"""Módulo isolado de Limpeza Inteligente do VHub."""

from modules.cleaner.cleaner import clean_targets, scan_cleanup_targets

__all__ = [
    "scan_cleanup_targets",
    "clean_targets",
]
