"""Execução silenciosa de comandos do Windows (sem shell=True e sem janela preta)."""

from __future__ import annotations

import logging
import shutil
import subprocess
import sys
import time
from dataclasses import asdict, dataclass
from typing import Any

from core.privileges import is_admin

logger = logging.getLogger("vhub.system_actions.runner")

CREATE_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0


@dataclass
class CommandResult:
    ok: bool
    returncode: int
    stdout: str
    stderr: str
    timed_out: bool = False
    duration_ms: int = 0
    error: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def run_silent(
    args: list[str],
    timeout: float = 30.0,
) -> CommandResult:
    """Executa um comando nativo sem abrir console preto e sem shell=True."""
    if not args or not args[0]:
        return CommandResult(ok=False, returncode=-1, stdout="", stderr="", error="Comando vazio.")

    started = time.perf_counter()
    try:
        proc = subprocess.run(
            args,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            shell=False,
            creationflags=CREATE_NO_WINDOW,
        )
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        return CommandResult(
            ok=proc.returncode == 0,
            returncode=proc.returncode,
            stdout=(proc.stdout or "").strip(),
            stderr=(proc.stderr or "").strip(),
            duration_ms=elapsed_ms,
        )
    except subprocess.TimeoutExpired:
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        logger.warning("Comando excedeu tempo limite (%.1fs): %s", timeout, args[0])
        return CommandResult(
            ok=False,
            returncode=-1,
            stdout="",
            stderr="",
            timed_out=True,
            duration_ms=elapsed_ms,
            error=f"Tempo limite excedido ({timeout}s).",
        )
    except FileNotFoundError:
        return CommandResult(
            ok=False,
            returncode=-1,
            stdout="",
            stderr="",
            error=f"Executável não encontrado: {args[0]}",
        )
    except Exception as exc:
        logger.exception("Falha ao executar comando silencioso (%s): %s", args[0], exc)
        return CommandResult(
            ok=False,
            returncode=-1,
            stdout="",
            stderr="",
            error=str(exc),
        )


def run_powershell_silent(script: str, timeout: float = 60.0) -> CommandResult:
    """Executa um script PowerShell de forma silenciosa e não interativa."""
    if sys.platform != "win32":
        return CommandResult(
            ok=False,
            returncode=-1,
            stdout="",
            stderr="",
            error="PowerShell disponível apenas no Windows.",
        )
    pwsh = shutil.which("powershell.exe") or shutil.which("powershell")
    if not pwsh:
        return CommandResult(
            ok=False,
            returncode=-1,
            stdout="",
            stderr="",
            error="powershell.exe não encontrado.",
        )
    return run_silent(
        [pwsh, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", script],
        timeout=timeout,
    )


def create_restore_point(description: str = "VHub - Ponto de seguranca") -> CommandResult:
    """Cria um Ponto de Restauração do Windows (requer privilégio de Administrador)."""
    if sys.platform != "win32":
        return CommandResult(
            ok=False,
            returncode=-1,
            stdout="",
            stderr="",
            error="Ponto de Restauração disponível apenas no Windows.",
        )
    if not is_admin():
        return CommandResult(
            ok=False,
            returncode=-1,
            stdout="",
            stderr="",
            error="É necessário privilégio de Administrador para criar Ponto de Restauração.",
        )
    safe_desc = description.replace("'", "''").strip()[:120] or "VHub - Ponto de seguranca"
    script = (
        f"Checkpoint-Computer -Description '{safe_desc}' "
        "-RestorePointType 'MODIFY_SETTINGS' -ErrorAction Stop"
    )
    logger.info("Criando Ponto de Restauração do Windows: %s", safe_desc)
    return run_powershell_silent(script, timeout=120.0)
