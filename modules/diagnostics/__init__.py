"""Módulo isolado de Diagnóstico & Integridade do VHub."""

from modules.diagnostics.diagnostics import (
    get_system_health_summary,
    get_top_memory_processes,
    run_integrity_check,
)

__all__ = [
    "get_system_health_summary",
    "get_top_memory_processes",
    "run_integrity_check",
]
