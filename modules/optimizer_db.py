"""Base de Rollback em SQLite e modo DRY_RUN para o motor de otimização."""

from __future__ import annotations

import logging
import sqlite3
from datetime import datetime, timezone
from typing import Any

from core.paths import get_rollback_db_path

logger = logging.getLogger("vhub.optimizer_db")


class RollbackStore:
    """Armazena o estado original de cada alteração para reversão segura."""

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

    def count_entries(self) -> int:
        row = self._conn.execute("SELECT COUNT(*) AS total FROM rollback_entries").fetchone()
        return int(row["total"]) if row else 0

    def get_status(self) -> dict[str, Any]:
        return {
            "db_path": str(self._db_path),
            "total_entries": self.count_entries(),
        }

    def close(self) -> None:
        try:
            self._conn.close()
            logger.info("Conexão SQLite de rollback encerrada.")
        except Exception as exc:
            logger.warning("Erro ao fechar SQLite de rollback: %s", exc)
