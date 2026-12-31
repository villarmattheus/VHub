"""Módulo isolado da Fase 6 do VHub: Pós-Formatação, Drivers/Atualizações e Guia USB."""

from modules.post_install.catalog import (
    DEFAULT_CATALOG_PATH,
    CatalogValidationError,
    load_catalog,
    validate_catalog_data,
)
from modules.post_install.contracts import (
    ALLOWED_INSTALL_METHODS,
    ALLOWED_SOURCES,
    CATEGORY_IDS,
    PROFILE_IDS,
    QueueItemReport,
    QueueItemState,
    UpdateStatus,
)
from modules.post_install.drivers import (
    check_windows_update_drivers,
    check_winget_upgrades,
    get_drivers_overview,
    install_windows_update_item,
    open_gpu_vendor_app,
    open_windows_update_settings,
)
from modules.post_install.usb_guide import get_usb_boot_guide
from modules.post_install.uninstaller import (
    delete_leftovers,
    list_installed_programs,
    run_official_uninstaller,
    scan_leftovers,
)
from modules.post_install.environment_check import (
    check_internet_connection,
    detect_hardware_drivers_summary,
    detect_motherboard_and_bios,
    get_winget_status,
    run_initial_environment_check,
)
from modules.post_install.favorites import (
    FavoritesValidationError,
    delete_named_list,
    export_list_json,
    get_favorites_summary,
    import_list_json,
    load_favorites_store,
    save_favorites,
    save_last_selection,
    save_named_list,
)
from modules.post_install.installer import PostInstallQueue, get_default_install_queue
from modules.post_install.winget_client import (
    detect_installed_catalog_ids,
    get_winget_ready,
    install_package_silent,
    list_installed_winget_ids,
    upgrade_package_silent,
)

MODULE_NAME = "post_install"
MODULE_VERSION = "0.8.0"

__all__ = [
    "MODULE_NAME",
    "MODULE_VERSION",
    "QueueItemState",
    "UpdateStatus",
    "QueueItemReport",
    "CATEGORY_IDS",
    "PROFILE_IDS",
    "ALLOWED_INSTALL_METHODS",
    "ALLOWED_SOURCES",
    "DEFAULT_CATALOG_PATH",
    "CatalogValidationError",
    "load_catalog",
    "validate_catalog_data",
    "check_internet_connection",
    "get_winget_status",
    "detect_motherboard_and_bios",
    "detect_hardware_drivers_summary",
    "run_initial_environment_check",
    "FavoritesValidationError",
    "load_favorites_store",
    "get_favorites_summary",
    "save_favorites",
    "save_last_selection",
    "save_named_list",
    "delete_named_list",
    "export_list_json",
    "import_list_json",
    "get_winget_ready",
    "list_installed_winget_ids",
    "detect_installed_catalog_ids",
    "install_package_silent",
    "upgrade_package_silent",
    "get_drivers_overview",
    "check_winget_upgrades",
    "check_windows_update_drivers",
    "install_windows_update_item",
    "open_gpu_vendor_app",
    "open_windows_update_settings",
    "get_usb_boot_guide",
    "list_installed_programs",
    "run_official_uninstaller",
    "scan_leftovers",
    "delete_leftovers",
    "PostInstallQueue",
    "get_default_install_queue",
]
