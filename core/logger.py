r"""Sistema de logs rotativos do VHub em %APPDATA%\VHub\logs\."""

from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler

from core.paths import get_logs_dir

_LOGGER_INITIALIZED = False


def setup_logging(mode: str = "hub") -> logging.Logger:
    """Configura log rotativo (máx. 2 MB x 3 arquivos) sem expor dados sensíveis."""
    global _LOGGER_INITIALIZED
    logger = logging.getLogger("vhub")
    if _LOGGER_INITIALIZED:
        return logger

    logger.setLevel(logging.INFO)
    log_file = get_logs_dir() / f"vhub_{mode}.log"

    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    file_handler = RotatingFileHandler(
        filename=log_file,
        maxBytes=2 * 1024 * 1024,
        backupCount=3,
        encoding="utf-8",
    )
    file_handler.setFormatter(formatter)

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)

    logger.addHandler(file_handler)
    logger.addHandler(console_handler)
    _LOGGER_INITIALIZED = True
    logger.info("Logger inicializado em %s (modo=%s)", log_file, mode)
    return logger
