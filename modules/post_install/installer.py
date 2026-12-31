"""Fila sequencial de instalação silenciosa via WinGet (thread em segundo plano)."""

from __future__ import annotations

import logging
import threading
import time
from typing import Any, Callable

from core.privileges import is_admin
from modules.post_install.catalog import load_catalog
from modules.post_install.contracts import QueueItemReport, QueueItemState
from modules.post_install.winget_client import (
    get_winget_ready,
    install_package_silent,
)
from modules.system_actions import create_restore_point

logger = logging.getLogger("vhub.post_install.installer")

InstallFn = Callable[[str], dict[str, Any]]
RestorePointFn = Callable[[str], dict[str, Any]]


def _default_restore_point(description: str) -> dict[str, Any]:
    res = create_restore_point(description=description)
    return res.to_dict()


class PostInstallQueue:
    """Executa instalações WinGet uma por vez, com progresso, cancelamento e retry."""

    def __init__(
        self,
        install_fn: InstallFn | None = None,
        restore_point_fn: RestorePointFn | None = None,
    ) -> None:
        self._lock = threading.Lock()
        self._cancel_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._install_fn: InstallFn = install_fn or install_package_silent
        self._restore_point_fn: RestorePointFn = restore_point_fn or _default_restore_point
        self._running = False
        self._started_at: float | None = None
        self._finished_at: float | None = None
        self._restore_point_status: dict[str, Any] = {"requested": False, "ok": None, "message": ""}
        self._items: list[QueueItemReport] = []
        self._item_meta: dict[str, dict[str, Any]] = {}
        self._current_index = -1

    def _build_reports(self, item_ids: list[str], catalog: dict[str, Any] | None = None) -> tuple[list[QueueItemReport], dict[str, dict[str, Any]]]:
        cat = catalog if catalog is not None else load_catalog()
        by_id = {str(i["id"]): i for i in cat.get("items", []) if isinstance(i, dict) and i.get("id")}
        reports: list[QueueItemReport] = []
        meta: dict[str, dict[str, Any]] = {}
        seen: set[str] = set()

        for raw_id in item_ids:
            item_id = str(raw_id or "").strip()
            if not item_id or item_id in seen:
                continue
            seen.add(item_id)
            entry = by_id.get(item_id)
            if not entry:
                reports.append(
                    QueueItemReport(
                        item_id=item_id,
                        name=item_id,
                        state=QueueItemState.SKIPPED,
                        message="Item não encontrado no catálogo validado.",
                    )
                )
                continue
            wg_id = str(entry.get("winget_id_candidate") or "").strip()
            if entry.get("install_method") != "winget" or not entry.get("winget_validated") or not wg_id:
                reports.append(
                    QueueItemReport(
                        item_id=item_id,
                        name=str(entry.get("name") or item_id),
                        state=QueueItemState.SKIPPED,
                        source=str(entry.get("source") or ""),
                        message="Pacote ainda não validado para instalação automática via WinGet.",
                    )
                )
                continue
            reports.append(
                QueueItemReport(
                    item_id=item_id,
                    name=str(entry.get("name") or item_id),
                    state=QueueItemState.QUEUED,
                    source=wg_id,
                    message="Na fila",
                )
            )
            meta[item_id] = entry
        return reports, meta

    def start(
        self,
        item_ids: list[str],
        create_rp: bool = False,
        catalog: dict[str, Any] | None = None,
        check_winget: bool = True,
    ) -> dict[str, Any]:
        """Inicia uma nova fila de instalação em segundo plano."""
        if not isinstance(item_ids, list) or not item_ids:
            return {"ok": False, "error": "Selecione ao menos um aplicativo para instalar."}

        with self._lock:
            if self._running:
                return {"ok": False, "error": "Já existe uma fila de instalação em andamento."}

        if check_winget and not get_winget_ready():
            return {"ok": False, "error": "WinGet não está disponível neste computador."}

        reports, meta = self._build_reports(item_ids, catalog=catalog)
        if not any(r.state == QueueItemState.QUEUED for r in reports):
            return {"ok": False, "error": "Nenhum item validado para instalação via WinGet na seleção."}

        with self._lock:
            self._cancel_event.clear()
            self._items = reports
            self._item_meta = meta
            self._running = True
            self._started_at = time.time()
            self._finished_at = None
            self._current_index = -1
            self._restore_point_status = {
                "requested": bool(create_rp),
                "ok": None,
                "message": "Aguardando..." if create_rp else "Não solicitado.",
            }
            self._thread = threading.Thread(
                target=self._run_worker,
                args=(bool(create_rp),),
                name="vhub-post-install-queue",
                daemon=True,
            )
            self._thread.start()

        return {"ok": True, "total": len(reports), "status": self.get_status()}

    def retry_failed(self) -> dict[str, Any]:
        """Reexecuta apenas os itens que falharam ou foram cancelados na última fila."""
        with self._lock:
            if self._running:
                return {"ok": False, "error": "Aguarde a fila atual terminar."}
            retry_targets = [
                r
                for r in self._items
                if r.state in (QueueItemState.FAILED, QueueItemState.CANCELLED) and r.item_id in self._item_meta
            ]
            if not retry_targets:
                return {"ok": False, "error": "Não há itens com falha ou cancelados para tentar novamente."}
            for r in retry_targets:
                r.state = QueueItemState.QUEUED
                r.message = "Na fila (nova tentativa)"
            self._cancel_event.clear()
            self._running = True
            self._started_at = time.time()
            self._finished_at = None
            self._current_index = -1
            self._thread = threading.Thread(
                target=self._run_worker,
                args=(False,),
                name="vhub-post-install-retry",
                daemon=True,
            )
            self._thread.start()
        return {"ok": True, "retried": len(retry_targets), "status": self.get_status()}

    def cancel(self) -> dict[str, Any]:
        """Solicita cancelamento seguro após concluir o item atual."""
        with self._lock:
            if not self._running:
                return {"ok": False, "error": "Nenhuma fila ativa no momento."}
            self._cancel_event.set()
        return {"ok": True, "message": "Cancelamento solicitado — será encerrado após o item atual."}

    def _run_worker(self, create_rp: bool) -> None:
        try:
            if create_rp:
                if not is_admin():
                    with self._lock:
                        self._restore_point_status = {
                            "requested": True,
                            "ok": False,
                            "message": "Ponto de restauração não criado: requer Administrador (a fila prosseguirá).",
                        }
                else:
                    try:
                        rp = self._restore_point_fn("VHub - Pos-Formatacao")
                        with self._lock:
                            self._restore_point_status = {
                                "requested": True,
                                "ok": bool(rp.get("ok")),
                                "message": "Ponto de restauração criado com sucesso."
                                if rp.get("ok")
                                else str(rp.get("error") or "Não foi possível criar o ponto de restauração."),
                            }
                    except Exception as exc:
                        with self._lock:
                            self._restore_point_status = {
                                "requested": True,
                                "ok": False,
                                "message": f"Falha ao criar ponto de restauração: {exc}",
                            }

            total = len(self._items)
            for idx in range(total):
                with self._lock:
                    report = self._items[idx]
                    if report.state != QueueItemState.QUEUED:
                        continue
                    if self._cancel_event.is_set():
                        report.state = QueueItemState.CANCELLED
                        report.message = "Cancelado pelo usuário."
                        continue
                    self._current_index = idx
                    report.state = QueueItemState.INSTALLING
                    report.attempts += 1
                    report.message = f"Instalando via WinGet ({report.source})..."
                    wg_id = report.source

                result = self._install_fn(wg_id)
                with self._lock:
                    report.returncode = result.get("returncode")
                    if result.get("stdout_tail"):
                        report.logs.append(str(result["stdout_tail"]))
                    if result.get("stderr_tail"):
                        report.logs.append(str(result["stderr_tail"]))
                    if result.get("ok"):
                        if result.get("requires_reboot"):
                            report.state = QueueItemState.REQUIRES_REBOOT
                            report.requires_reboot = True
                            report.message = "Instalado (reinicialização recomendada)."
                        elif result.get("already_installed"):
                            report.state = QueueItemState.COMPLETED
                            report.message = "Já estava instalado / atualizado."
                        else:
                            report.state = QueueItemState.COMPLETED
                            report.message = "Instalado com sucesso."
                    else:
                        report.state = QueueItemState.FAILED
                        report.message = str(result.get("error") or "Falha desconhecida na instalação.")
        finally:
            with self._lock:
                self._running = False
                self._current_index = -1
                self._finished_at = time.time()

    def get_status(self) -> dict[str, Any]:
        """Retorna snapshot serializável do estado atual da fila."""
        with self._lock:
            items_data = [r.to_dict() for r in self._items]
            total = len(self._items)
            terminal = {
                QueueItemState.COMPLETED,
                QueueItemState.FAILED,
                QueueItemState.SKIPPED,
                QueueItemState.CANCELLED,
                QueueItemState.REQUIRES_REBOOT,
            }
            done = sum(1 for r in self._items if r.state in terminal)
            pct = int(round((done / total) * 100)) if total else 0
            summary = {
                "completed": sum(1 for r in self._items if r.state == QueueItemState.COMPLETED),
                "requires_reboot": sum(1 for r in self._items if r.state == QueueItemState.REQUIRES_REBOOT),
                "failed": sum(1 for r in self._items if r.state == QueueItemState.FAILED),
                "skipped": sum(1 for r in self._items if r.state == QueueItemState.SKIPPED),
                "cancelled": sum(1 for r in self._items if r.state == QueueItemState.CANCELLED),
                "pending": sum(
                    1 for r in self._items if r.state in (QueueItemState.QUEUED, QueueItemState.INSTALLING)
                ),
            }
            return {
                "running": self._running,
                "cancel_requested": self._cancel_event.is_set(),
                "restore_point": dict(self._restore_point_status),
                "current_index": self._current_index,
                "total": total,
                "done": done,
                "progress_pct": pct,
                "requires_reboot": summary["requires_reboot"] > 0,
                "started_at": self._started_at,
                "finished_at": self._finished_at,
                "summary": summary,
                "items": items_data,
            }


_default_queue = PostInstallQueue()


def get_default_install_queue() -> PostInstallQueue:
    return _default_queue
