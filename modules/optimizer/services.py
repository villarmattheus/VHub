"""Central de Serviços dedicada do VHub PC Optimization Engine.

Lê o estado real diretamente de HKLM\\SYSTEM\\CurrentControlSet\\Services\\<nome>,
verifica existência na build atual, preserva serviços críticos e registra o Start
anterior no SQLite para reversão individual real.
"""

from __future__ import annotations

import json
import logging
import sys
import uuid
from typing import Any

from core.privileges import is_admin
from modules.optimizer_db import RollbackStore

if sys.platform == "win32":
    import winreg

logger = logging.getLogger("vhub.optimizer.services")

START_LABELS: dict[int, str] = {
    0: "Boot",
    1: "System",
    2: "Automático",
    3: "Manual",
    4: "Desativado",
}

MANAGED_SERVICES_CATALOG: list[dict[str, Any]] = [
    {
        "name": "DiagTrack",
        "label": "Experiências do Usuário Conectado e Telemetria",
        "classification": "safe",
        "recommended_start": 4,
        "warning": "Reduz envio opcional de telemetria.",
    },
    {
        "name": "dmwappushservice",
        "label": "Roteamento Push WAP",
        "classification": "safe",
        "recommended_start": 4,
        "warning": "Serviço auxiliar de telemetria.",
    },
    {
        "name": "RetailDemo",
        "label": "Serviço de Demonstração de Loja",
        "classification": "safe",
        "recommended_start": 4,
        "warning": "Usado apenas em PCs de vitrine.",
    },
    {
        "name": "MapsBroker",
        "label": "Gerenciador de Mapas Baixados",
        "classification": "safe",
        "recommended_start": 4,
        "warning": "Afeta apenas mapas offline do app Mapas.",
    },
    {
        "name": "Fax",
        "label": "Serviço de Fax",
        "classification": "gaming",
        "recommended_start": 3,
        "warning": "Desnecessário sem modem de fax.",
    },
    {
        "name": "WerSvc",
        "label": "Relatório de Erros do Windows",
        "classification": "gaming",
        "recommended_start": 3,
        "warning": "Use Manual se quiser manter relatórios sob demanda.",
    },
    {
        "name": "Spooler",
        "label": "Spooler de Impressão",
        "classification": "gaming",
        "recommended_start": None,
        "warning": "NÃO desative se você usa impressora ou imprimir em PDF.",
    },
    {
        "name": "XblAuthManager",
        "label": "Gerenciador de Autenticação Xbox Live",
        "classification": "gaming",
        "recommended_start": None,
        "warning": "NÃO desative se você usa Xbox App / Game Pass.",
    },
    {
        "name": "XblGameSave",
        "label": "Salvamento de Jogos Xbox Live",
        "classification": "gaming",
        "recommended_start": None,
        "warning": "NÃO desative se você usa jogos da Microsoft Store.",
    },
    {
        "name": "XboxNetApiSvc",
        "label": "Serviço de Rede Xbox Live",
        "classification": "gaming",
        "recommended_start": None,
        "warning": "NÃO desative se você joga títulos Xbox Live.",
    },
    {
        "name": "WSearch",
        "label": "Windows Search (Indexação)",
        "classification": "gaming",
        "recommended_start": None,
        "warning": "Desativar deixa a busca do Explorador/Outlook mais lenta.",
    },
    {
        "name": "SysMain",
        "label": "SysMain (Superfetch)",
        "classification": "gaming",
        "recommended_start": None,
        "warning": "Preservado por padrão. Só altere após avaliar uso real (especialmente em HDD).",
    },
    {
        "name": "DPS",
        "label": "Diagnostic Policy Service",
        "classification": "gaming",
        "recommended_start": None,
        "warning": "Usado pelo solucionador de problemas do Windows.",
    },
    {
        "name": "WdiServiceHost",
        "label": "Diagnostic Service Host",
        "classification": "gaming",
        "recommended_start": 3,
        "warning": "Auxiliar do serviço de diagnóstico.",
    },
    {
        "name": "WdiSystemHost",
        "label": "Diagnostic System Host",
        "classification": "gaming",
        "recommended_start": 3,
        "warning": "Auxiliar do serviço de diagnóstico.",
    },
    {
        "name": "PcaSvc",
        "label": "Program Compatibility Assistant",
        "classification": "gaming",
        "recommended_start": 3,
        "warning": "Mantém avisos de compatibilidade de apps antigos.",
    },
    {
        "name": "TrkWks",
        "label": "Distributed Link Tracking Client",
        "classification": "safe",
        "recommended_start": 4,
        "warning": "Rastreia atalhos NTFS entre máquinas em rede corporativa.",
    },
    {
        "name": "RemoteRegistry",
        "label": "Registro Remoto",
        "classification": "safe",
        "recommended_start": 4,
        "warning": "Desnecessário e mais seguro manter desativado em PCs pessoais.",
    },
    {
        "name": "WalletService",
        "label": "Serviço de Carteira",
        "classification": "safe",
        "recommended_start": 4,
        "warning": "Usado apenas pela Carteira da Microsoft.",
    },
    {
        "name": "wisvc",
        "label": "Windows Insider Service",
        "classification": "safe",
        "recommended_start": 4,
        "warning": "Desnecessário se você não participa do programa Windows Insider.",
    },
]

_SERVICES_BY_NAME: dict[str, dict[str, Any]] = {s["name"]: s for s in MANAGED_SERVICES_CATALOG}
_BASE_KEY = r"SYSTEM\CurrentControlSet\Services"


def _read_service_state(service_name: str) -> dict[str, Any]:
    if sys.platform != "win32":
        return {"exists": False, "start_type": None, "delayed_auto": False, "depend_on": []}
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, f"{_BASE_KEY}\\{service_name}", 0, winreg.KEY_READ) as key:
            start_type = None
            delayed = False
            depends: list[str] = []
            try:
                val, _ = winreg.QueryValueEx(key, "Start")
                if isinstance(val, int):
                    start_type = val
            except OSError:
                pass
            try:
                dval, _ = winreg.QueryValueEx(key, "DelayedAutostart")
                delayed = bool(dval)
            except OSError:
                pass
            try:
                dep_val, _ = winreg.QueryValueEx(key, "DependOnService")
                if isinstance(dep_val, list):
                    depends = [str(d) for d in dep_val if d]
            except OSError:
                pass
            return {
                "exists": True,
                "start_type": start_type,
                "delayed_auto": delayed,
                "depend_on": depends,
            }
    except OSError:
        return {"exists": False, "start_type": None, "delayed_auto": False, "depend_on": []}


def list_managed_services() -> list[dict[str, Any]]:
    """Lista os serviços auditados com seu estado real atual e dependências."""
    items: list[dict[str, Any]] = []
    for meta in MANAGED_SERVICES_CATALOG:
        st = _read_service_state(meta["name"])
        start_val = st["start_type"]
        items.append(
            {
                "name": meta["name"],
                "label": meta["label"],
                "classification": meta["classification"],
                "recommended_start": meta["recommended_start"],
                "warning": meta["warning"],
                "exists": st["exists"],
                "start_type": start_val,
                "start_label": START_LABELS.get(start_val, "Desconhecido") if isinstance(start_val, int) else "Ausente",
                "delayed_auto": st["delayed_auto"],
                "depend_on": st["depend_on"],
            }
        )
    return items


def set_service_start_type(
    service_name: str,
    target_start: int,
    rollback_store: RollbackStore | None = None,
    dry_run: bool = True,
) -> dict[str, Any]:
    """Altera (ou simula) o StartType de um serviço auditado, gravando backup no SQLite."""
    if service_name not in _SERVICES_BY_NAME:
        return {"ok": False, "error": f"Serviço não permitido pela lista auditada: {service_name}"}

    if target_start not in (2, 3, 4):
        return {"ok": False, "error": "Tipo de inicialização inválido (use 2=Auto, 3=Manual, 4=Desativado)."}

    if not dry_run and not is_admin():
        return {"ok": False, "error": "Alterar serviços do Windows exige privilégio de Administrador."}

    current = _read_service_state(service_name)
    if not current["exists"]:
        return {"ok": False, "error": f"Serviço não existe nesta versão do Windows: {service_name}"}

    prev_payload = {
        "service_name": service_name,
        "start_type": current["start_type"],
        "delayed_auto": current["delayed_auto"],
    }
    applied_payload = {
        "service_name": service_name,
        "start_type": int(target_start),
    }

    session_id = f"{'dryrun-svc' if dry_run else 'svc'}-{uuid.uuid4().hex[:8]}"

    if not dry_run:
        try:
            with winreg.OpenKey(
                winreg.HKEY_LOCAL_MACHINE,
                f"{_BASE_KEY}\\{service_name}",
                0,
                winreg.KEY_SET_VALUE,
            ) as key:
                winreg.SetValueEx(key, "Start", 0, winreg.REG_DWORD, int(target_start))
        except OSError as exc:
            logger.warning("Falha ao alterar serviço %s: %s", service_name, exc)
            return {"ok": False, "error": str(exc)}

    entry_id = None
    if rollback_store is not None:
        entry_id = rollback_store.record_change(
            session_id=session_id,
            category="service",
            target=f"SERVICE:{service_name}",
            previous_value=json.dumps(prev_payload, ensure_ascii=False),
            applied_value=json.dumps(applied_payload, ensure_ascii=False),
            dry_run=dry_run,
        )

    return {
        "ok": True,
        "dry_run": bool(dry_run),
        "session_id": session_id,
        "entry_id": entry_id,
        "service_name": service_name,
        "previous_start": current["start_type"],
        "applied_start": int(target_start),
        "requires_reboot": True,
    }
