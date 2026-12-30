"""Motor real de aplicação e reversão LIFO conectado ao RollbackStore (SQLite)."""

from __future__ import annotations

import json
import logging
from typing import Any

from core.privileges import is_admin
from modules.optimizer_db import RollbackStore
from modules.system_actions.registry_ops import (
    delete_registry_value,
    normalize_root_name,
    read_registry_value,
    write_registry_value,
)

logger = logging.getLogger("vhub.system_actions.rollback_engine")

from modules.system_actions.runner import run_silent

SUPPORTED_CATEGORIES = ("registry", "service", "power_plan", "task", "hibernation")


class RollbackEngine:
    """Aplica alterações rastreáveis no Windows e executa reversão real em ordem LIFO."""

    def __init__(self, store: RollbackStore) -> None:
        self._store = store

    def get_capabilities(self) -> dict[str, Any]:
        return {
            "real_rollback_ready": True,
            "supported_categories": list(SUPPORTED_CATEGORIES),
        }

    def apply_registry_change(
        self,
        session_id: str,
        root: str,
        subkey: str,
        name: str,
        new_value: Any,
        reg_type: str = "REG_DWORD",
        dry_run: bool = True,
    ) -> dict[str, Any]:
        """Aplica (ou simula) uma alteração de Registro salvando o estado original no SQLite."""
        norm_root = normalize_root_name(root)
        target = f"{norm_root}\\{subkey}\\{name}"

        if not dry_run and norm_root == "HKLM" and not is_admin():
            return {
                "ok": False,
                "target": target,
                "error": "Alterações em HKLM exigem privilégio de Administrador.",
            }

        previous_state = read_registry_value(norm_root, subkey, name)
        applied_state = {
            "exists": True,
            "root": norm_root,
            "subkey": subkey,
            "name": name,
            "value": new_value,
            "reg_type": reg_type.strip().upper(),
        }

        if dry_run:
            entry_id = self._store.record_change(
                session_id=session_id,
                category="registry",
                target=target,
                previous_value=json.dumps(previous_state, ensure_ascii=False),
                applied_value=json.dumps(applied_state, ensure_ascii=False),
                dry_run=True,
            )
            return {
                "ok": True,
                "dry_run": True,
                "entry_id": entry_id,
                "target": target,
                "previous": previous_state,
                "applied": applied_state,
            }

        try:
            write_registry_value(norm_root, subkey, name, new_value, reg_type=reg_type)
        except Exception as exc:
            logger.exception("Falha ao aplicar alteração de Registro (%s): %s", target, exc)
            return {
                "ok": False,
                "dry_run": False,
                "target": target,
                "error": str(exc),
            }

        entry_id = self._store.record_change(
            session_id=session_id,
            category="registry",
            target=target,
            previous_value=json.dumps(previous_state, ensure_ascii=False),
            applied_value=json.dumps(applied_state, ensure_ascii=False),
            dry_run=False,
        )
        logger.info("Alteração de Registro aplicada com rollback (#%s): %s", entry_id, target)
        return {
            "ok": True,
            "dry_run": False,
            "entry_id": entry_id,
            "target": target,
            "previous": previous_state,
            "applied": applied_state,
        }

    def revert_entry(self, entry: dict[str, Any]) -> bool:
        """Reverte uma única entrada registrada no RollbackStore."""
        category = str(entry.get("category") or "").strip().lower()
        raw_prev = entry.get("previous_value")
        if not raw_prev:
            logger.warning("Entrada #%s sem previous_value válido.", entry.get("id"))
            return False

        prev = json.loads(raw_prev)

        if category == "hibernation":
            if not is_admin():
                logger.warning("Sem privilégio de Administrador para reverter hibernação.")
                return False
            prev_enabled = prev.get("enabled")
            if not isinstance(prev_enabled, bool):
                return False
            flag = "on" if prev_enabled else "off"
            res = run_silent(["powercfg.exe", "/h", flag], timeout=15.0)
            if res.ok:
                logger.info("Rollback restaurou hibernação: %s", flag)
            return res.ok

        if category == "task":
            if not is_admin():
                logger.warning("Sem privilégio de Administrador para reverter tarefa agendada.")
                return False
            task_name = str(prev.get("task_name") or "").strip()
            prev_enabled = prev.get("enabled")
            if not task_name or not isinstance(prev_enabled, bool):
                return False
            flag = "/enable" if prev_enabled else "/disable"
            res = run_silent(["schtasks.exe", "/change", "/tn", task_name, flag], timeout=15.0)
            if res.ok:
                logger.info("Rollback restaurou tarefa %s -> %s", task_name, flag)
            return res.ok

        if category == "power_plan":
            if not is_admin():
                logger.warning("Sem privilégio de Administrador para reverter plano de energia.")
                return False
            guid = str(prev.get("guid") or "").strip().lower()
            if not guid:
                return False
            res = run_silent(["powercfg.exe", "/setactive", guid], timeout=10.0)
            if res.ok:
                logger.info("Rollback restaurou plano de energia: %s", guid)
            return res.ok

        if category == "service":
            if not is_admin():
                logger.warning("Sem privilégio de Administrador para reverter serviço %s", entry.get("target"))
                return False
            svc_name = str(prev.get("service_name") or "").strip()
            start_type = prev.get("start_type")
            if not svc_name or not isinstance(start_type, int):
                return False
            write_registry_value(
                "HKLM",
                rf"SYSTEM\CurrentControlSet\Services\{svc_name}",
                "Start",
                int(start_type),
                reg_type="REG_DWORD",
            )
            logger.info("Rollback restaurou serviço %s -> Start=%s", svc_name, start_type)
            return True

        if category != "registry":
            logger.warning("Categoria de rollback ainda não suportada: %s", category)
            return False

        norm_root = normalize_root_name(str(prev["root"]))
        subkey = str(prev["subkey"])
        name = str(prev["name"])

        if norm_root == "HKLM" and not is_admin():
            logger.warning("Sem privilégio de Administrador para reverter %s", entry.get("target"))
            return False

        if not prev.get("exists"):
            delete_registry_value(norm_root, subkey, name)
            logger.info("Rollback removeu valor criado anteriormente: %s", entry.get("target"))
            return True

        reg_type = str(prev.get("reg_type") or "REG_DWORD")
        write_registry_value(norm_root, subkey, name, prev["value"], reg_type=reg_type)
        logger.info("Rollback restaurou valor original: %s", entry.get("target"))
        return True

    def revert_session(self, session_id: str) -> dict[str, Any]:
        """Reverte todas as alterações reais de uma sessão em ordem LIFO."""
        return self._store.revert_session(session_id=session_id, reverter=self.revert_entry)
