"""Desinstalador Limpo seguro da Central Windows (Fase 6 — extensão).

Regras absolutas:
- Lista apenas programas desktop reais (ignora SystemComponent=1 e entradas sem UninstallString).
- Usa o desinstalador OFICIAL do próprio programa (nunca mata serviços nem apaga à força).
- Varredura de sobras é 100% somente leitura primeiro e bloqueia pastas protegidas do Windows.
- Só apaga pastas de sobras que o usuário confirmar explicitamente.
"""

from __future__ import annotations

import logging
import os
import re
import shlex
import shutil
import subprocess
from pathlib import Path
from typing import Any

logger = logging.getLogger("vhub.post_install.uninstaller")

# Pastas / prefixos que NUNCA podem ser sugeridos como sobra
_PROTECTED_NAMES = frozenset(
    {
        "microsoft",
        "windows",
        "windowsapps",
        "system32",
        "syswow64",
        "program files",
        "program files (x86)",
        "common files",
        "vhub",
        "packages",
        "temp",
        "local",
        "roaming",
        "appdata",
        "users",
        "intel",
        "amd",
        "nvidia",
        "nvidia corporation",
        "google",
        "mozilla",
        "apple",
        "adobe",
        "python",
        "dotnet",
        "steam",
    }
)


def _format_size_mb(size_kb: Any) -> float:
    try:
        kb = int(size_kb)
        if kb > 0:
            return round(kb / 1024.0, 1)
    except (ValueError, TypeError):
        pass
    return 0.0


def list_installed_programs() -> list[dict[str, Any]]:
    """Lista programas desktop instalados via Registro oficial do Windows."""
    try:
        import winreg
    except ImportError:
        return []

    locations = [
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall", "machine"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall", "machine32"),
        (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall", "user"),
    ]

    seen_keys: set[str] = set()
    programs: list[dict[str, Any]] = []

    for hive, subkey, scope in locations:
        try:
            with winreg.OpenKey(hive, subkey) as root:
                count = winreg.QueryInfoKey(root)[0]
                for idx in range(count):
                    try:
                        child_name = winreg.EnumKey(root, idx)
                        with winreg.OpenKey(root, child_name) as k:
                            # Ignora componentes internos do sistema
                            try:
                                sys_comp, _ = winreg.QueryValueEx(k, "SystemComponent")
                                if int(sys_comp) == 1:
                                    continue
                            except (OSError, ValueError, TypeError):
                                pass

                            try:
                                release_type, _ = winreg.QueryValueEx(k, "ReleaseType")
                                if str(release_type).lower() in ("update", "hotfix", "security update"):
                                    continue
                            except OSError:
                                pass

                            try:
                                name, _ = winreg.QueryValueEx(k, "DisplayName")
                            except OSError:
                                continue
                            clean_name = str(name or "").strip()
                            if not clean_name:
                                continue

                            try:
                                uninst, _ = winreg.QueryValueEx(k, "UninstallString")
                            except OSError:
                                continue
                            clean_uninst = str(uninst or "").strip()
                            if not clean_uninst:
                                continue

                            dedup_key = clean_name.lower()
                            if dedup_key in seen_keys:
                                continue
                            seen_keys.add(dedup_key)

                            def _read_opt(val_name: str) -> str:
                                try:
                                    v, _ = winreg.QueryValueEx(k, val_name)
                                    return str(v or "").strip()
                                except OSError:
                                    return ""

                            size_kb = None
                            try:
                                size_kb, _ = winreg.QueryValueEx(k, "EstimatedSize")
                            except OSError:
                                pass

                            programs.append(
                                {
                                    "id": f"{scope}:{child_name}",
                                    "name": clean_name,
                                    "publisher": _read_opt("Publisher"),
                                    "version": _read_opt("DisplayVersion"),
                                    "size_mb": _format_size_mb(size_kb),
                                    "uninstall_string": clean_uninst,
                                    "scope": scope,
                                }
                            )
                    except OSError:
                        continue
        except OSError:
            continue

    programs.sort(key=lambda p: p["name"].lower())
    return programs


def _launch_elevated_shell_execute(exe_path: str, args: list[str]) -> bool:
    """Dispara o UAC oficial do Windows (ShellExecuteW 'runas') quando o desinstalador exige Admin."""
    try:
        import ctypes

        params = subprocess.list2cmdline(args) if args else None
        rc = ctypes.windll.shell32.ShellExecuteW(None, "runas", exe_path, params, None, 1)
        return int(rc) > 32
    except Exception:
        return False


def run_official_uninstaller(program_id: str) -> dict[str, Any]:
    """Inicia o desinstalador oficial do programa escolhido (sem shell=True)."""
    target = next((p for p in list_installed_programs() if p["id"] == program_id), None)
    if not target:
        return {"ok": False, "error": "Programa não encontrado (talvez já tenha sido desinstalado)."}

    raw_cmd = target["uninstall_string"]
    try:
        # Trata comandos MSIEXEC e executáveis normais sem shell=True
        args = shlex.split(raw_cmd, posix=False)
        if not args:
            return {"ok": False, "error": "Comando de desinstalação inválido."}
        # Remove aspas externas de cada argumento para Popen com lista
        clean_args = [a.strip('"') for a in args if a.strip()]
        # Converte /I{GUID} para /X{GUID} apenas se for msiexec
        if "msiexec" in clean_args[0].lower():
            clean_args = [re.sub(r"^/I", "/X", a, flags=re.IGNORECASE) for a in clean_args]
        try:
            subprocess.Popen(clean_args)
        except OSError as exc:
            if getattr(exc, "winerror", None) == 740:
                ok_uac = _launch_elevated_shell_execute(clean_args[0], clean_args[1:])
                if not ok_uac:
                    return {
                        "ok": False,
                        "error": f"Permissão de Administrador cancelada ou negada para desinstalar '{target['name']}'.",
                    }
            else:
                raise
        return {
            "ok": True,
            "name": target["name"],
            "publisher": target.get("publisher") or "",
            "message": f"Desinstalador oficial de '{target['name']}' aberto. Conclua a desinstalação e depois clique em 'Buscar sobras'.",
        }
    except Exception as exc:
        logger.warning("Erro ao abrir desinstalador de %s: %s", target["name"], exc)
        return {"ok": False, "error": f"Não foi possível abrir o desinstalador oficial: {exc}"}


def _dir_size_mb(folder: Path, max_files: int = 2000) -> float:
    total = 0
    count = 0
    try:
        for root, _dirs, files in os.walk(folder):
            for fname in files:
                count += 1
                if count > max_files:
                    return round(total / (1024 * 1024), 2)
                try:
                    total += (Path(root) / fname).stat().st_size
                except OSError:
                    continue
    except OSError:
        pass
    return round(total / (1024 * 1024), 2)


def _get_allowed_leftover_roots() -> list[Path]:
    roots: list[Path] = []
    for env_key in ("LOCALAPPDATA", "APPDATA", "PROGRAMDATA"):
        val = os.environ.get(env_key)
        if val:
            p = Path(val)
            if p.exists():
                roots.append(p.resolve())
    return roots


def scan_leftovers(program_name: str, publisher: str = "") -> dict[str, Any]:
    """Busca pastas de sobras em AppData/ProgramData (somente leitura, conservador)."""
    clean_base = re.sub(r"\s*\(.*?\)\s*", " ", program_name or "").strip()
    clean_base = re.sub(r"\s+\d+(\.\d+)*.*$", "", clean_base).strip()
    if len(clean_base) < 4:
        return {"ok": True, "leftovers": [], "note": "Nome muito curto para busca segura automática de sobras."}

    norm_target = re.sub(r"[^a-z0-9]", "", clean_base.lower())
    if len(norm_target) < 4 or clean_base.lower() in _PROTECTED_NAMES:
        return {"ok": True, "leftovers": [], "note": "Busca bloqueada por segurança para evitar pastas compartilhadas."}

    found: list[dict[str, Any]] = []
    seen: set[str] = set()
    for root in _get_allowed_leftover_roots():
        try:
            for child in root.iterdir():
                if not child.is_dir():
                    continue
                cname = child.name.strip()
                clow = cname.lower()
                if clow in _PROTECTED_NAMES:
                    continue
                cnorm = re.sub(r"[^a-z0-9]", "", clow)
                if not cnorm or len(cnorm) < 4:
                    continue
                if cnorm == norm_target or (len(norm_target) >= 6 and norm_target in cnorm):
                    resolved = str(child.resolve())
                    if resolved in seen:
                        continue
                    seen.add(resolved)
                    found.append(
                        {
                            "path": resolved,
                            "name": cname,
                            "root": root.name,
                            "size_mb": _dir_size_mb(child),
                        }
                    )
        except OSError:
            continue

    return {"ok": True, "leftovers": found}


def _is_safe_leftover_path(raw_path: str) -> Path | None:
    try:
        target = Path(raw_path).resolve()
    except OSError:
        return None
    if not target.exists() or not target.is_dir():
        return None
    if target.name.strip().lower() in _PROTECTED_NAMES:
        return None
    allowed_roots = _get_allowed_leftover_roots()
    for root in allowed_roots:
        if target == root:
            return None
        try:
            rel = target.relative_to(root)
            # Permite apenas pastas filhas diretas de AppData/Local, AppData/Roaming ou ProgramData
            if len(rel.parts) == 1:
                return target
        except ValueError:
            continue
    return None


def delete_leftovers(paths: list[str]) -> dict[str, Any]:
    """Apaga apenas pastas de sobras validadas e confirmadas pelo usuário."""
    if not isinstance(paths, list) or not paths:
        return {"ok": False, "error": "Selecione ao menos uma pasta para remover."}

    deleted: list[str] = []
    failed: list[dict[str, str]] = []

    for raw in paths:
        safe = _is_safe_leftover_path(str(raw))
        if safe is None:
            failed.append({"path": str(raw), "error": "Caminho bloqueado por segurança ou inexistente."})
            continue
        try:
            shutil.rmtree(safe)
            deleted.append(str(safe))
        except Exception as exc:
            failed.append({"path": str(safe), "error": str(exc)})

    return {
        "ok": True,
        "deleted_count": len(deleted),
        "failed_count": len(failed),
        "deleted": deleted,
        "failed": failed,
    }
