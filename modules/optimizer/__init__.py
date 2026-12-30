"""Módulo isolado de Otimização do Windows (Win 10 / Win 11 / PC fraco) e Recuperação."""

from modules.optimizer.appx_audit import list_appx_packages, remove_appx_package
from modules.optimizer.browser_installer import install_browser, list_browsers
from modules.optimizer.deep_cleanup import (
    disable_legacy_features,
    remove_legacy_capabilities,
    remove_provisioned_bloatware,
    run_component_cleanup,
)
from modules.optimizer.edge_manager import (
    get_edge_status,
    reinstall_edge_browser,
    uninstall_edge_browser,
)
from modules.optimizer.engine import OptimizerEngine
from modules.optimizer.msi_mode import list_msi_devices, set_msi_supported
from modules.optimizer.power import (
    get_hibernation_status,
    list_power_plans,
    set_active_power_plan,
    set_hibernation,
)
from modules.optimizer.services import list_managed_services, set_service_start_type
from modules.optimizer.services_audit import run_full_services_audit
from modules.optimizer.storage import get_pagefile_status, get_trim_status, run_drive_retrim
from modules.optimizer.tasks_audit import list_scheduled_tasks, set_scheduled_task_enabled
from modules.optimizer.tweaks import OPTIMIZATION_TWEAKS
from modules.optimizer.update_control import (
    get_windows_update_pause_status,
    pause_windows_updates,
    resume_windows_updates,
)

__all__ = [
    "OptimizerEngine",
    "OPTIMIZATION_TWEAKS",
    "list_managed_services",
    "set_service_start_type",
    "list_power_plans",
    "set_active_power_plan",
    "get_hibernation_status",
    "set_hibernation",
    "get_trim_status",
    "get_pagefile_status",
    "run_drive_retrim",
    "list_msi_devices",
    "set_msi_supported",
    "get_windows_update_pause_status",
    "pause_windows_updates",
    "resume_windows_updates",
    "list_browsers",
    "install_browser",
    "get_edge_status",
    "uninstall_edge_browser",
    "reinstall_edge_browser",
    "run_full_services_audit",
    "list_scheduled_tasks",
    "set_scheduled_task_enabled",
    "list_appx_packages",
    "remove_appx_package",
    "remove_provisioned_bloatware",
    "disable_legacy_features",
    "remove_legacy_capabilities",
    "run_component_cleanup",
]
