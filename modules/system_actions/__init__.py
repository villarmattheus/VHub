"""Módulo isolado de execução silenciosa e rollback real do Windows."""

from modules.system_actions.registry_ops import (
    delete_registry_value,
    read_registry_value,
    write_registry_value,
)
from modules.system_actions.rollback_engine import RollbackEngine
from modules.system_actions.runner import (
    CommandResult,
    create_restore_point,
    run_powershell_silent,
    run_silent,
)

__all__ = [
    "CommandResult",
    "run_silent",
    "run_powershell_silent",
    "create_restore_point",
    "read_registry_value",
    "write_registry_value",
    "delete_registry_value",
    "RollbackEngine",
]
