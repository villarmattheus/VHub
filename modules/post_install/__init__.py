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

MODULE_NAME = "post_install"
MODULE_VERSION = "0.4.0"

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
]
