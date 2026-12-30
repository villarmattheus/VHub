"""Base de Rollback em SQLite e modo DRY_RUN para o motor de otimização.

Nota: o registro e o motor LIFO de reversão já estão prontos aqui.
Os handlers reais que aplicam/revertem alterações no Windows serão
plugados via `reverter` quando o módulo de Manutenção do Windows for criado.
"""

from __future__ import annotations

import logging
import sqlite3
from datetime import datetime, timezone
from typing import Any, Callable

from core.paths import get_rollback_db_path

logger = logging.getLogger("vhub.optimizer_db")


class RollbackStore:
    """Armazena o estado original de cada alteração e coordena reversão LIFO segura."""

    def __init__(self) -> None:
        self._db_path = get_rollback_db_path()
        self._conn = sqlite3.connect(self._db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self) -> None:
        with self._conn:
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS rollback_entries (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    category TEXT NOT NULL,
                    target TEXT NOT NULL,
                    previous_value TEXT,
                    applied_value TEXT,
                    dry_run INTEGER NOT NULL DEFAULT 1,
                    reverted INTEGER NOT NULL DEFAULT 0
                )
                """
            )

    def record_change(
        self,
        session_id: str,
        category: str,
        target: str,
        previous_value: str | None,
        applied_value: str | None,
        dry_run: bool = True,
    ) -> int:
        now = datetime.now(timezone.utc).isoformat()
        with self._conn:
            cur = self._conn.execute(
                """
                INSERT INTO rollback_entries
                    (session_id, created_at, category, target, previous_value, applied_value, dry_run, reverted)
                VALUES (?, ?, ?, ?, ?, ?, ?, 0)
                """,
                (session_id, now, category, target, previous_value, applied_value, int(dry_run)),
            )
            return int(cur.lastrowid)

    def list_entries(
        self,
        session_id: str | None = None,
        include_reverted: bool = True,
    ) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []
        if session_id is not None:
            clauses.append("session_id = ?")
            params.append(session_id)
        if not include_reverted:
            clauses.append("reverted = 0")
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        rows = self._conn.execute(
            f"SELECT * FROM rollback_entries {where} ORDER BY id DESC",
            params,
        ).fetchall()
        return [dict(row) for row in rows]

    def get_pending_rollback(self, session_id: str | None = None) -> list[dict[str, Any]]:
        """Retorna alterações reais (não dry-run) ainda não revertidas, em ordem LIFO."""
        clauses = ["dry_run = 0", "reverted = 0"]
        params: list[Any] = []
        if session_id is not None:
            clauses.append("session_id = ?")
            params.append(session_id)
        rows = self._conn.execute(
            f"SELECT * FROM rollback_entries WHERE {' AND '.join(clauses)} ORDER BY id DESC",
            params,
        ).fetchall()
        return [dict(row) for row in rows]

    def mark_reverted(self, entry_id: int) -> bool:
        with self._conn:
            cur = self._conn.execute(
                "UPDATE rollback_entries SET reverted = 1 WHERE id = ? AND reverted = 0",
                (entry_id,),
            )
            return cur.rowcount > 0

    def revert_session(
        self,
        session_id: str,
        reverter: Callable[[dict[str, Any]], bool] | None = None,
    ) -> dict[str, Any]:
        """Executa a reversão LIFO das alterações reais de uma sessão."""
        pending = self.get_pending_rollback(session_id=session_id)
        if not pending:
            return {
                "ok": True,
                "session_id": session_id,
                "reverted": 0,
                "failed": 0,
                "message": "Nenhuma alteração real pendente para reverter nesta sessão.",
            }

        if reverter is None:
            return {
                "ok": False,
                "session_id": session_id,
                "reverted": 0,
                "failed": len(pending),
                "error": "Executor de reversão no Windows ainda não configurado.",
            }

        reverted = 0
        failed = 0
        for entry in pending:
            try:
                if reverter(entry):
                    self.mark_reverted(int(entry["id"]))
                    reverted += 1
                else:
                    failed += 1
            except Exception as exc:
                logger.exception("Falha ao reverter entrada %s (%s): %s", entry["id"], entry["target"], exc)
                failed += 1

        return {
            "ok": failed == 0,
            "session_id": session_id,
            "reverted": reverted,
            "failed": failed,
        }

    def count_entries(self) -> int:
        row = self._conn.execute("SELECT COUNT(*) AS total FROM rollback_entries").fetchone()
        return int(row["total"]) if row else 0

    def count_pending_real_entries(self) -> int:
        row = self._conn.execute(
            "SELECT COUNT(*) AS total FROM rollback_entries WHERE dry_run = 0 AND reverted = 0"
        ).fetchone()
        return int(row["total"]) if row else 0

    def get_status(self) -> dict[str, Any]:
        return {
            "db_path": str(self._db_path),
            "total_entries": self.count_entries(),
            "pending_real_entries": self.count_pending_real_entries(),
            "real_rollback_handlers_ready": False,
        }

    def close(self) -> None:
        try:
            self._conn.close()
            logger.info("Conexão SQLite de rollback encerrada.")
        except Exception as exc:
            logger.warning("Erro ao fechar SQLite de rollback: %s", exc)
