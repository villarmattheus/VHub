"""Auditoria de Tarefas Agendadas (telemetria, opcionais e sistema)."""

from __future__ import annotations

import csv
import io
import json
import logging
import sys
import uuid
from typing import Any

from core.privileges import is_admin
from modules.optimizer_db import RollbackStore
from modules.system_actions import run_silent

logger = logging.getLogger("vhub.optimizer.tasks_audit")

_TELEMETRY_KEYWORDS = (
    "application experience",
    "customer experience improvement",
    "ceip",
    "compatibility appraiser",
    "consolidator",
    "usbceip",
    "autochk\\proxy",
    "diskdiagnostic",
    "feedback\\siuf",
    "maps",
)

_PROTECTED_KEYWORDS = (
    "windows defender",
    "windowsupdate",
    "updateorchestrator",
    "bitlocker",
    "defrag",
    "systemrestore",
    "recovery",
)


def _classify_task(task_name: str) -> str:
    low = task_name.lower()
    if any(k in low for k in _PROTECTED_KEYWORDS):
        return "protected"
    if any(k in low for k in _TELEMETRY_KEYWORDS):
        return "telemetry"
    return "optional"


def list_scheduled_tasks(only_relevant: bool = True) -> dict[str, Any]:
    """Enumera tarefas agendadas reais via schtasks.exe (sem shell=True e sem janela preta)."""
    if sys.platform != "win32":
        return {"ok": False, "tasks": [], "summary": {}}

    res = run_silent(["schtasks.exe", "/query", "/fo", "CSV", "/v"], timeout=20.0)
    if not res.ok or not res.stdout:
        return {"ok": False, "error": res.error or res.stderr, "tasks": [], "summary": {}}

    tasks: list[dict[str, Any]] = []
    seen: set[str] = set()
    reader = csv.reader(io.StringIO(res.stdout))
    header = next(reader, None)
    if not header:
        return {"ok": True, "tasks": [], "summary": {"total": 0}}

    for row in reader:
        if len(row) < 4:
            continue
        task_name = row[1].strip()
        if not task_name or task_name == "TaskName" or task_name in seen:
            continue
        seen.add(task_name)
        status = row[3].strip()
        classification = _classify_task(task_name)
        if only_relevant and classification == "optional":
            continue
        tasks.append(
            {
                "name": task_name,
                "status": status,
                "classification": classification,
                "can_disable": classification == "telemetry",
            }
        )

    counts = {
        "telemetry": sum(1 for t in tasks if t["classification"] == "telemetry"),
        "protected": sum(1 for t in tasks if t["classification"] == "protected"),
        "optional": sum(1 for t in tasks if t["classification"] == "optional"),
    }
    return {
        "ok": True,
        "summary": {"total": len(tasks), **counts},
        "tasks": tasks,
    }


def set_scheduled_task_enabled(
    task_name: str,
    enabled: bool,
    dry_run: bool = True,
    rollback_store: RollbackStore | None = None,
) -> dict[str, Any]:
    """Ativa/desativa uma tarefa de telemetria (bloqueia tarefas protegidas) com backup SQLite."""
    if _classify_task(task_name) == "protected" and not enabled:
        return {"ok": False, "error": "Tarefa protegida de segurança/manutenção não pode ser desativada."}
    if dry_run:
        return {"ok": True, "dry_run": True, "task_name": task_name, "enabled": bool(enabled)}
    if not is_admin():
        return {"ok": False, "error": "Alterar tarefas agendadas exige privilégio de Administrador."}
    flag = "/enable" if enabled else "/disable"
    res = run_silent(["schtasks.exe", "/change", "/tn", task_name, flag], timeout=15.0)
    if res.ok and rollback_store is not None:
        session_id = f"task-{uuid.uuid4().hex[:8]}"
        rollback_store.record_change(
            session_id=session_id,
            category="task",
            target=f"TASK:{task_name}",
            previous_value=json.dumps({"task_name": task_name, "enabled": not enabled}, ensure_ascii=False),
            applied_value=json.dumps({"task_name": task_name, "enabled": bool(enabled)}, ensure_ascii=False),
            dry_run=False,
        )
    return res.to_dict()
