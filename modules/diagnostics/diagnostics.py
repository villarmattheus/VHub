"""Diagnóstico de saúde do sistema e verificações silenciosas de integridade."""

from __future__ import annotations

import logging
import time
from typing import Any

import psutil

from core.environment import check_winget_available
from core.privileges import is_admin
from modules.scanner import get_live_metrics, get_or_scan_pc_profile
from modules.system_actions import run_silent

logger = logging.getLogger("vhub.diagnostics")

_ALLOWED_CHECKS: dict[str, list[str]] = {
    "sfc_verify": ["sfc.exe", "/verifyonly"],
    "sfc_scannow": ["sfc.exe", "/scannow"],
    "dism_check": ["dism.exe", "/Online", "/Cleanup-Image", "/CheckHealth"],
    "dism_scan": ["dism.exe", "/Online", "/Cleanup-Image", "/ScanHealth"],
}


def _format_uptime(seconds: float) -> str:
    total_sec = max(0, int(seconds))
    days, rem = divmod(total_sec, 86400)
    hours, rem = divmod(rem, 3600)
    minutes, _ = divmod(rem, 60)
    if days > 0:
        return f"{days}d {hours}h {minutes}min"
    if hours > 0:
        return f"{hours}h {minutes}min"
    return f"{minutes}min"


def get_top_memory_processes(limit: int = 5) -> list[dict[str, Any]]:
    """Retorna os processos com maior consumo de memória RAM."""
    procs: list[dict[str, Any]] = []
    for proc in psutil.process_iter(attrs=["pid", "name", "memory_info"]):
        try:
            info = proc.info
            mem = info.get("memory_info")
            rss_mb = round((mem.rss / (1024 ** 2)), 1) if mem else 0.0
            name = str(info.get("name") or "").strip()
            if not name or rss_mb <= 0:
                continue
            procs.append(
                {
                    "pid": int(info["pid"]),
                    "name": name,
                    "ram_mb": rss_mb,
                }
            )
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            continue
    procs.sort(key=lambda item: item["ram_mb"], reverse=True)
    return procs[:limit]


def get_system_health_summary() -> dict[str, Any]:
    """Gera um resumo objetivo da saúde do PC (somente leitura, sem exigir Admin)."""
    profile = get_or_scan_pc_profile(force_rescan=False)
    live = get_live_metrics()
    winget_ok = check_winget_available()

    try:
        uptime_seconds = max(0.0, time.time() - float(psutil.boot_time()))
    except Exception:
        uptime_seconds = 0.0

    recommendations: list[dict[str, str]] = []
    if live["ram_percent"] >= 85.0:
        recommendations.append(
            {
                "level": "warn",
                "title": "Uso de memória RAM elevado",
                "detail": f"RAM em {live['ram_percent']}% ({live['ram_used_gb']} / {live['ram_total_gb']} GB).",
            }
        )

    for disk in live.get("disks", []):
        pct = float(disk.get("percent") or 0.0)
        mount = disk.get("mountpoint") or "?"
        if pct >= 90.0:
            recommendations.append(
                {
                    "level": "warn",
                    "title": f"Disco {mount} quase cheio",
                    "detail": f"{pct}% ocupado ({disk.get('free_gb')} GB livres). Recomendada limpeza inteligente.",
                }
            )
        elif pct >= 80.0:
            recommendations.append(
                {
                    "level": "info",
                    "title": f"Atenção ao espaço em {mount}",
                    "detail": f"{pct}% ocupado ({disk.get('free_gb')} GB livres).",
                }
            )

    if not winget_ok:
        recommendations.append(
            {
                "level": "info",
                "title": "WinGet indisponível",
                "detail": "Será necessário para o módulo Pós-Formatação e atualizações automáticas.",
            }
        )

    if not recommendations:
        recommendations.append(
            {
                "level": "ok",
                "title": "Sistema saudável",
                "detail": "Nenhum alerta crítico de memória ou espaço em disco detectado agora.",
            }
        )

    return {
        "os": profile.get("os", {}),
        "pc_tier": profile.get("pc_tier", "unknown"),
        "uptime": _format_uptime(uptime_seconds),
        "winget_available": winget_ok,
        "live": live,
        "top_processes": get_top_memory_processes(limit=5),
        "recommendations": recommendations,
    }


def run_integrity_check(check_type: str) -> dict[str, Any]:
    """Executa SFC/DISM de forma silenciosa (somente em modo Administrador)."""
    if not is_admin():
        return {
            "ok": False,
            "error": "Verificações SFC/DISM exigem privilégio de Administrador.",
        }
    cmd = _ALLOWED_CHECKS.get(check_type)
    if not cmd:
        return {
            "ok": False,
            "error": f"Tipo de verificação inválido: {check_type}",
        }
    logger.info("Executando verificação de integridade silenciosa: %s", check_type)
    res = run_silent(cmd, timeout=300.0)
    data = res.to_dict()
    data["check_type"] = check_type
    return data
