"""Módulo isolado de Gerenciador de Inicialização do Windows."""

from modules.startup.startup import (
    list_autoruns_extra,
    list_startup_items,
    set_startup_item_enabled,
)

__all__ = [
    "list_startup_items",
    "set_startup_item_enabled",
    "list_autoruns_extra",
]
