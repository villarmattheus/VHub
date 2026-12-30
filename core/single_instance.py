"""Trava de instância única via Windows Named Mutex."""

from __future__ import annotations

import ctypes
import logging
import sys

logger = logging.getLogger("vhub.mutex")

ERROR_ALREADY_EXISTS = 183


class SingleInstanceLock:
    """Garante que apenas uma instância de cada modo (Hub ou Otimizador) rode por vez."""

    def __init__(self, name: str) -> None:
        self._name = f"Local\\{name}"
        self._handle: int | None = None
        self.last_error: int = 0
        self.acquire_failed: bool = False

    def acquire(self) -> bool:
        self.last_error = 0
        self.acquire_failed = False
        if sys.platform != "win32":
            return True
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_bool, ctypes.c_wchar_p]
        kernel32.CreateMutexW.restype = ctypes.c_void_p
        kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
        kernel32.CloseHandle.restype = ctypes.c_bool

        handle = kernel32.CreateMutexW(None, False, self._name)
        last_error = ctypes.get_last_error()
        if not handle:
            self.last_error = last_error
            self.acquire_failed = True
            logger.error("Falha segura ao criar mutex %s (erro=%s)", self._name, last_error)
            return False
        if last_error == ERROR_ALREADY_EXISTS:
            self.last_error = last_error
            kernel32.CloseHandle(handle)
            logger.info("Instância já está aberta para %s", self._name)
            return False
        self._handle = handle
        return True

    def release(self) -> None:
        if sys.platform == "win32" and self._handle:
            kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
            kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
            kernel32.CloseHandle.restype = ctypes.c_bool
            kernel32.CloseHandle(self._handle)
            self._handle = None
