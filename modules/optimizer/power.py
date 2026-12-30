"""Central de Energia do VHub PC Optimization Engine (via powercfg.exe)."""

from __future__ import annotations

import json
import logging
import re
import sys
import uuid
from typing import Any

from core.privileges import is_admin
from modules.optimizer.capabilities import detect_form_factor
from modules.optimizer_db import RollbackStore
from modules.system_actions import run_silent

logger = logging.getLogger("vhub.optimizer.power")

_GUID_RE = re.compile(r"([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})")


def list_power_plans() -> dict[str, Any]:
    """Lista os planos de energia reais do Windows via powercfg /list."""
    if sys.platform != "win32":
        return {"ok": False, "plans": [], "active_guid": None, "form_factor": "unknown"}

    res = run_silent(["powercfg.exe", "/list"], timeout=10.0)
    plans: list[dict[str, Any]] = []
    active_guid: str | None = None

    for line in (res.stdout or "").splitlines():
        m = _GUID_RE.search(line)
        if not m:
            continue
        guid = m.group(1).lower()
        active = line.strip().endswith("*")
        name_match = re.search(r"\(([^)]+)\)", line)
        name = name_match.group(1).strip() if name_match else guid
        if active:
            active_guid = guid
        plans.append({"guid": guid, "name": name, "active": active})

    form = detect_form_factor()
    return {
        "ok": res.ok,
        "plans": plans,
        "active_guid": active_guid,
        "form_factor": form.get("form_factor", "unknown"),
        "has_battery": form.get("has_battery"),
    }


def set_active_power_plan(
    guid: str,
    rollback_store: RollbackStore | None = None,
    dry_run: bool = True,
) -> dict[str, Any]:
    """Ativa (ou simula) um plano de energia válido, registrando o anterior no SQLite."""
    clean_guid = (guid or "").strip().lower()
    if not _GUID_RE.fullmatch(clean_guid):
        return {"ok": False, "error": "GUID de plano de energia inválido."}

    if not dry_run and not is_admin():
        return {"ok": False, "error": "Alterar plano de energia exige privilégio de Administrador."}

    current = list_power_plans()
    prev_guid = current.get("active_guid")
    session_id = f"{'dryrun-pwr' if dry_run else 'pwr'}-{uuid.uuid4().hex[:8]}"

    if not dry_run:
        res = run_silent(["powercfg.exe", "/setactive", clean_guid], timeout=10.0)
        if not res.ok:
            return {"ok": False, "error": res.error or res.stderr or "Falha ao ativar plano."}

    entry_id = None
    if rollback_store is not None and prev_guid:
        entry_id = rollback_store.record_change(
            session_id=session_id,
            category="power_plan",
            target=f"POWER_PLAN:{clean_guid}",
            previous_value=json.dumps({"guid": prev_guid}, ensure_ascii=False),
            applied_value=json.dumps({"guid": clean_guid}, ensure_ascii=False),
            dry_run=dry_run,
        )

    return {
        "ok": True,
        "dry_run": bool(dry_run),
        "session_id": session_id,
        "entry_id": entry_id,
        "previous_guid": prev_guid,
        "applied_guid": clean_guid,
    }


def get_hibernation_status() -> dict[str, Any]:
    """Verifica se a hibernação está ativa (somente leitura)."""
    if sys.platform != "win32":
        return {"enabled": None, "form_factor": "unknown"}
    from pathlib import Path

    hiber_exists = Path(r"C:\hiberfil.sys").exists()
    form = detect_form_factor()
    return {
        "enabled": hiber_exists,
        "form_factor": form.get("form_factor", "unknown"),
        "warning": "Em notebooks, desativar hibernação afeta economia de bateria e Inicialização Rápida."
        if form.get("has_battery")
        else "Desativar libera espaço ocupado por hiberfil.sys e desliga Inicialização Rápida.",
    }


def set_hibernation(
    enabled: bool,
    dry_run: bool = True,
    rollback_store: RollbackStore | None = None,
) -> dict[str, Any]:
    """Ativa ou desativa a hibernação via powercfg /h on|off com backup no SQLite."""
    if not dry_run and not is_admin():
        return {"ok": False, "error": "Alterar hibernação exige privilégio de Administrador."}
    flag = "on" if enabled else "off"
    if dry_run:
        return {"ok": True, "dry_run": True, "target": f"powercfg /h {flag}"}
    prev_enabled = get_hibernation_status().get("enabled")
    res = run_silent(["powercfg.exe", "/h", flag], timeout=15.0)
    if res.ok and rollback_store is not None and isinstance(prev_enabled, bool):
        session_id = f"hib-{uuid.uuid4().hex[:8]}"
        rollback_store.record_change(
            session_id=session_id,
            category="hibernation",
            target="HIBERNATION",
            previous_value=json.dumps({"enabled": prev_enabled}, ensure_ascii=False),
            applied_value=json.dumps({"enabled": bool(enabled)}, ensure_ascii=False),
            dry_run=False,
        )
    return res.to_dict()
