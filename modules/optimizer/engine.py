"""Optimization Core — VHub PC Optimization Engine.

Orquestra módulos separados de Windows 10 / Windows 11, Capability Detector,
leitura do estado atual real, Ponto de Restauração e RollbackEngine LIFO.
"""

from __future__ import annotations

import logging
import uuid
from typing import Any

from core.privileges import is_admin
from modules.optimizer.capabilities import get_system_capabilities
from modules.optimizer.tweaks import OPTIMIZATION_BY_ID, get_tweaks_for_os
from modules.optimizer_db import RollbackStore
from modules.system_actions import (
    RollbackEngine,
    create_restore_point,
    read_registry_value,
    run_silent,
)

logger = logging.getLogger("vhub.optimizer.engine")

VALID_PROFILES = ("balanced", "gamer", "competitive", "productivity", "low_end")


def _check_tweak_compatibility(
    tweak: dict[str, Any],
    caps: dict[str, Any],
) -> tuple[bool, str]:
    win = caps.get("windows", {})
    build = int(win.get("build") or 0)
    min_build = int(tweak.get("min_build") or 0)
    if min_build and build < min_build:
        return False, f"Requer build {min_build}+ (atual: {build})."

    req_cap = tweak.get("requires_capability")
    if req_cap == "hags":
        hags = caps.get("hags", {})
        if hags.get("supported") is not True:
            return False, "HAGS não confirmado para esta GPU/driver (bloqueado por segurança)."

    return True, ""


def _read_tweak_applied(tweak: dict[str, Any]) -> bool | None:
    """Verifica se todas as alterações do tweak já estão aplicadas no Registro."""
    try:
        for ch in tweak["changes"]:
            cur = read_registry_value(ch["root"], ch["subkey"], ch["name"])
            if not cur.get("exists"):
                return False
            if str(cur.get("value")) != str(ch["value"]):
                return False
        return True
    except Exception:
        return None


class OptimizerEngine:
    """Coordena plano adaptativo, capacidades, aplicação segura e rollback."""

    def __init__(self, rollback_store: RollbackStore) -> None:
        self._store = rollback_store
        self._rollback = RollbackEngine(store=rollback_store)

    def get_plan(self, profile: str = "gamer") -> dict[str, Any]:
        caps = get_system_capabilities()
        win = caps["windows"]
        os_key = str(win.get("os_key") or "unknown")
        os_family = str(win.get("os_family") or "Windows")
        clean_profile = profile if profile in VALID_PROFILES else "gamer"

        items: list[dict[str, Any]] = []
        for tweak in get_tweaks_for_os(os_key):
            compatible, blocked_reason = _check_tweak_compatibility(tweak, caps)
            is_applied = _read_tweak_applied(tweak) if compatible else None
            items.append(
                {
                    "id": tweak["id"],
                    "name": tweak["name"],
                    "description": tweak["description"],
                    "category": tweak["category"],
                    "risk": tweak.get("risk", "low"),
                    "evidence": tweak.get("evidence", "documented"),
                    "requires_reboot": bool(tweak.get("requires_reboot", False)),
                    "source": tweak.get("source", ""),
                    "compatible": compatible,
                    "blocked_reason": blocked_reason,
                    "is_applied": is_applied,
                    "recommended": compatible and (
                        ("low_end" in tweak.get("profiles", []) or "gamer" in tweak.get("profiles", []))
                        if clean_profile == "low_end"
                        else (clean_profile in tweak.get("profiles", []))
                    ),
                    "change_count": len(tweak["changes"]),
                }
            )

        return {
            "os_key": os_key,
            "os_family": os_family,
            "full_build": win.get("full_build", ""),
            "form_factor": caps.get("form_factor", {}).get("form_factor", "unknown"),
            "pc_tier": caps.get("pc_tier", "unknown"),
            "capabilities": caps,
            "profile": clean_profile,
            "tweaks": items,
        }

    def apply(
        self,
        tweak_ids: list[str],
        dry_run: bool = True,
        create_rp: bool = True,
    ) -> dict[str, Any]:
        caps = get_system_capabilities()
        os_key = str(caps["windows"].get("os_key") or "unknown")
        allowed_ids = {t["id"] for t in get_tweaks_for_os(os_key)}

        selected = [
            OPTIMIZATION_BY_ID[tid]
            for tid in (tweak_ids or [])
            if tid in OPTIMIZATION_BY_ID and tid in allowed_ids
        ]
        if not selected:
            return {"ok": False, "error": "Nenhum ajuste compatível selecionado para esta versão do Windows."}

        if not dry_run and not is_admin():
            return {
                "ok": False,
                "error": "Aplicar otimizações reais exige privilégio de Administrador.",
            }

        session_id = f"{'dryrun' if dry_run else 'opt'}-{uuid.uuid4().hex[:8]}"
        restore_point: dict[str, Any] = {"attempted": False, "ok": True, "skipped": True}

        if not dry_run and create_rp:
            rp_res = create_restore_point(f"VHub - Antes da otimizacao ({session_id})")
            restore_point = {
                "attempted": True,
                "ok": rp_res.ok,
                "skipped": False,
                "error": rp_res.error or rp_res.stderr,
            }

        applied = 0
        failed = 0
        blocked = 0
        results: list[dict[str, Any]] = []

        for tweak in selected:
            compatible, blocked_reason = _check_tweak_compatibility(tweak, caps)
            if not compatible:
                blocked += 1
                results.append(
                    {
                        "id": tweak["id"],
                        "name": tweak["name"],
                        "ok": False,
                        "blocked": True,
                        "errors": [blocked_reason],
                    }
                )
                continue

            tweak_ok = True
            tweak_errors: list[str] = []
            for change in tweak["changes"]:
                res = self._rollback.apply_registry_change(
                    session_id=session_id,
                    root=change["root"],
                    subkey=change["subkey"],
                    name=change["name"],
                    new_value=change["value"],
                    reg_type=change.get("reg_type", "REG_DWORD"),
                    dry_run=dry_run,
                )
                if not res.get("ok"):
                    tweak_ok = False
                    tweak_errors.append(str(res.get("error") or "Falha ao aplicar"))
            if tweak_ok:
                applied += 1
            else:
                failed += 1
            results.append(
                {
                    "id": tweak["id"],
                    "name": tweak["name"],
                    "ok": tweak_ok,
                    "errors": tweak_errors,
                }
            )

        return {
            "ok": failed == 0,
            "session_id": session_id,
            "dry_run": bool(dry_run),
            "restore_point": restore_point,
            "applied": applied,
            "failed": failed,
            "blocked": blocked,
            "total_entries": self._store.count_entries(),
            "results": results,
        }

    def list_rollback_sessions(self) -> list[dict[str, Any]]:
        pending = self._store.get_pending_rollback()
        grouped: dict[str, dict[str, Any]] = {}
        for entry in pending:
            sid = str(entry["session_id"])
            if sid not in grouped:
                grouped[sid] = {
                    "session_id": sid,
                    "created_at": str(entry["created_at"]),
                    "count": 0,
                }
            grouped[sid]["count"] += 1
        return list(grouped.values())

    def revert_session(self, session_id: str) -> dict[str, Any]:
        if not is_admin():
            return {"ok": False, "error": "Reverter alterações exige privilégio de Administrador."}
        return self._rollback.revert_session(session_id)

    def restart_computer(self) -> dict[str, Any]:
        if not is_admin():
            return {"ok": False, "error": "Reiniciar exige privilégio de Administrador."}
        res = run_silent(
            ["shutdown.exe", "/r", "/t", "5", "/c", "VHub: reiniciando para aplicar otimizacoes."],
            timeout=10.0,
        )
        return res.to_dict()
