"""Módulo isolado de Scanner de Hardware e Perfil do PC do VHub."""

from modules.scanner.driver_setup import (
    ensure_pawnio_installed,
    is_pawnio_installed,
)
from modules.scanner.scanner import (
    get_live_metrics,
    get_or_scan_pc_profile,
    load_pc_profile,
    scan_pc_profile,
)

__all__ = [
    "scan_pc_profile",
    "load_pc_profile",
    "get_or_scan_pc_profile",
    "get_live_metrics",
    "is_pawnio_installed",
    "ensure_pawnio_installed",
]
